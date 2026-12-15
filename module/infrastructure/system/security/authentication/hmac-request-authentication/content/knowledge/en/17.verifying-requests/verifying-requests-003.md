# Loading the Shared Secret When Verifying an HTTP Request with HMAC

## 1. Why Is "Loading the Shared Secret" an Authentication Step, Not a Simple Config Read?

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, the client generates an HMAC signature from a **shared secret** and a **canonical request** containing fields such as HTTP method, raw URI/query, signed headers, timestamp, nonce, and SHA-256 of the raw body. The server receives the request, reconstructs the canonical bytes, computes the expected MAC using the **exact secret of the client authorized to be verified**, and compares it against the received signature. Afterward, the server must also enforce replay protection and authorization.

On the server side, the first question is usually: **"Which key does this request claim to use, and where do I fetch its corresponding secret?"** This is the topic of **"Loading the Shared Secret"**, belonging to the **"Verifying Requests"** chapter.

A deceptively simple yet dangerous approach is reading `X-HMAC-Key-Id` and grabbing an arbitrary environment variable, using a default secret, or trying all secrets until a MAC matches. That approach can cause identity confusion, bypass revoked keys, allow algorithm downgrades, create cross-tenant replay risks, or leak secrets via configs/logs.

**Proper design requires two distinct types of data:**

- **Key metadata / policy:** key identifier, assigned principal/tenant, audience/environment, HMAC algorithm, canonical format version, key state, validity period, secret reference, and metadata revision. Metadata is a **server-side source of truth** and must never be dictated by client-supplied headers.
- **Secret material:** the secret key bytes used to compute `HMAC(secretBytes, canonicalBytes)`. These are provisioned over a secure channel and stored in a secret manager/vault/HSM or equivalent mechanism; never placed in requests, URLs, responses, logs, or source repositories.

The authentication contract can be viewed as:

```text
HTTP request
  X-HMAC-Key-Id: merchant-42:k2026b      (UNTRUSTED data)
  X-HMAC-Timestamp: 1795838400
  X-HMAC-Nonce: 9fc41749ac56ccfd4589b032779f6aee
  X-HMAC-Signature: <base64-tag>
            |
            v
  Validate + exact keyId lookup in server's registry
            |
            v
  Is key metadata allowed to VERIFY? audience/version/algorithm?
            |
            v
  Load secret via trusted secretRef from metadata
            |
            v
  Server builds canonical bytes from actual HTTP request
            |
            v
  HMAC and compare MAC --> check timestamp/nonce --> emit principal
            |
            v
  Authorization by action/resource/tenant
```

> **Principle:** `keyId` is merely a **caller-declared lookup pointer**, not proof of identity. Only after a valid HMAC, the key is still permitted to verify, and anti-replay succeeds may the system bind the request to the corresponding principal. An authenticated request may still **lack permission** to perform the action.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish `keyId`, **shared secret**, **secret reference**, **key metadata**, **principal**, and **audience**.
2. Build a secure key lookup and secret-loading sequence without trusting the client to choose key path/algorithm/version.
3. Choose among **secret manager, encrypted configuration, KMS/HSM, remote MAC service**, and caching based on security requirements.
4. Design the `ACTIVE → VERIFY_ONLY → REVOKED/EXPIRED` lifecycle alongside key rotation and cache handling upon revocation.
5. Write Java 17+ code modeling registry/provider/loader and using the key to verify HMAC against server-built canonical data.
6. Handle secret store and cache errors according to the **fail-closed** principle without leaking secrets or key states.
7. Independently test proxy/gateway behavior, timestamp/nonce, cross-tenant isolation, downgrades, concurrency, and authorization.

## 2. Four Identifiers to Keep Separate

Suppose a partner is provisioned with signing configuration:

```text
Principal (partner)     = merchant-42
Public keyId            = merchant-42:k2026b
Canonical format        = HMAC-REQUEST/VERIFY-V1
Algorithm               = HmacSHA256
Audience                = payments-api/prod
Secret reference        = vault://hmac/payments/merchant-42/k2026b
Secret material         = [32 random bytes, NOT displayed]
```

In a real system, the **secret reference is internal information**; the client typically only needs the key ID, key material, and signing contract delivered via a secure provisioning workflow.

| Concept | Is It Secret? | Who Creates or Controls It? | Can It Be Used to Conclude Identity? |
| --- | --- | --- | --- |
| `X-HMAC-Key-Id` in request | Usually not a secret | Client **declares**, server registry knows valid keys | **Not yet**; only a lookup selector. |
| Internal `secretRef` | Not a MAC key, but must be protected as internal info | Server-side registry/secret service | Not directly. |
| Raw shared secret bytes | **Yes** | Provisioning/secret manager, securely distributed to both sides | Indirectly, **after** MAC matches against trusted metadata. |
| `principalId`/`tenantId` in metadata | Not a secret, but identity-sensitive | Server-side IAM/key registry | Attached to request **only after** verification. |
| `audience` | Usually an identifier | Server policy and client configuration | Helps bind the target API, does not grant permissions. |
| Key status/expiry | Not a secret | Server-side key lifecycle management | Determines whether the key is still permitted to verify. |

A partner may have **multiple key IDs** due to ongoing rotation. A key ID must always map to one specific metadata record; do not mechanically turn a key ID into a principal. When old and new keys both represent `merchant-42`, both may verify during the transition window, yet both must map to the **same principal** and be authorized under current policy.

### 2.1 HMAC Uses a Shared Secret, Not a Public/Private Key Pair

HMAC is **symmetric-key cryptography**: both the MAC creator and the verifier must be able to compute HMAC with the same secret (or use a cryptographic service with access to that secret). This differs from asymmetric digital signatures, where the verifier only needs a public key.

If the client already knows the shared secret, storing the server's copy in an HSM **does not prevent a legitimate client from forging new arbitrary requests** at will. The HSM protects the server side; resource access control and auditing of secret provisioning remain independent responsibilities. A secret leaked to an attacker allows them to **sign brand-new requests** until the key is revoked—not merely replay old requests.

### 2.2 Select Secret by Key ID, Never Try a List of Secrets

Wrong:

```java
// DO NOT use in production:
for (byte[] secret : allSecretsForAllCustomers) {
    if (hmacMatches(secret, canonical, receivedTag)) {
        return authenticated();
    }
}
```

This makes determining principal/audience difficult, can accidentally use a revoked key or another tenant's secret, expands the timing/DoS surface, and masks out-of-sync configurations.

Right:

```text
untrustedKeyId
   -> parse + validate format/length
   -> exact lookup in server registry
   -> metadata: principal, audience, algorithm, version, status, secretRef
   -> load exact internal secretRef
   -> single canonicalizer and single HMAC algorithm
   -> compare MAC
```

The server may return the **same authentication error externally** for non-existent key IDs, revoked keys, wrong audience, or wrong MAC to reduce key probing; record internal reasons via protected logs/metrics.

## 3. Contract VERIFY-V1: What Metadata Must Pin

This document uses an illustrative contract `HMAC-REQUEST/VERIFY-V1`, not a universal HMAC standard for all APIs. An HTTP request might look like:

```http
POST /v1/payments?channel=partner HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-HMAC-Key-Id: merchant-42:k2026b
X-HMAC-Timestamp: 1795838400
X-HMAC-Nonce: 9fc41749ac56ccfd4589b032779f6aee
X-HMAC-Signature: <base64-full-hmac-sha256>

{"amountMinor":125000,"currency":"VND"}
```

The timestamp and signature above are illustrative data; when sending a real request, use the current time, a fresh nonce, and compute the tag with the actual secret. The request body is defined as the **exact UTF-8 bytes of the JSON above**, without appending a newline when computing the digest.

Server metadata for `merchant-42:k2026b`:

| Metadata Field | Illustrative Value | Role |
| --- | --- | --- |
| `keyId` | `merchant-42:k2026b` | Exact match with header. |
| `principalId` | `merchant-42` | Identity emitted **after** HMAC/replay pass. |
| `audience` | `payments-api/prod` | Prevents forwarding requests to another service/environment. |
| `algorithm` | `HmacSHA256` | Never read algorithm from client headers. |
| `canonicalVersion` | `VERIFY-V1` | Selects the right canonicalizer, no weak fallback. |
| `secretRef` | `vault://hmac/payments/merchant-42/k2026b` | Internal address decided by the trusted registry. |
| `status` | `ACTIVE` | Key is permitted to create/verify requests per policy. |
| `verifyNotBefore` | Start-of-validity Instant | Rejected before verification window opens. |
| `verifyUntil` | End-of-validity Instant | Should use exclusive upper bound; rejected after expiry. |
| `revision` | `rev-17` | Helps detect stale metadata during caching/rotation. |

### 3.1 Server Never Lets Client Dictate Policy

Headers such as the following **must never override server decisions**:

```http
X-HMAC-Algorithm: HmacSHA1
X-HMAC-Canonical-Version: legacy-v0
X-HMAC-Secret-Ref: /etc/app/default-secret
```

In the sample VERIFY-V1, the server **rejects** these control headers because they are outside the contract. `keyId` is used only for exact lookup; the metadata record already determines algorithm, canonical version, audience, and secret reference. If a protocol wishes to pass a version header, it must be signed and cross-checked against server policy—never allowing the client to switch to a weaker version.

**Never turn a key ID into a filename/path, URL, or environment variable name via unchecked string concatenation.** For example, `vaultBase + "/" + request.header("X-HMAC-Key-Id")` creates a confused-deputy/out-of-scope secret access risk without proper mapping/permissions. The secret reference must come strictly from a controlled internal registry scoped by service **least-privilege**.

### 3.2 Canonical Request Must Include Key ID to Bind the Selector

VERIFY-V1 signs:

```text
HMAC-REQUEST/VERIFY-V1
HMAC-SHA256
POST
/v1/payments?channel=partner
audience:payments-api/prod
content-type:application/json
x-hmac-key-id:merchant-42:k2026b
x-hmac-timestamp:1795838400
x-hmac-nonce:9fc41749ac56ccfd4589b032779f6aee
body-sha256:<lowercase-hex-sha256-of-raw-body>
```

This is **10 lines**, UTF-8 encoded, joined by `LF` with **no trailing LF**. The digest line must be replaced with the actual lowercase hex SHA-256 of the raw body; never send a placeholder in the signature.

The client computes:

```text
digest    = lowercase_hex(SHA256(rawBodyBytes))
canonical = UTF8(exactly_10_lines_joined_by_LF)
macBytes  = HMAC_SHA256(sharedSecretBytes, canonical)
signature = BASE64_STANDARD_PADDED(macBytes)
```

The server reconstructs these lines from the **actual received method/URI/headers/body**. Never use a client-supplied canonical string in place of the actual request. `x-hmac-key-id` is signed so the selector cannot be swapped while keeping the signature, yet **the selector itself remains untrusted before MAC verification**.

Other HTTP rules must be enforced at ingress: raw origin-form URI preserving percent-encoding/query order, singleton signed headers (reject duplicates), exact `Content-Type` `application/json`, and body hash over bytes after HTTP framing and before transforms. For example, disallow `Content-Encoding` to prevent a gateway from automatically decompressing and changing the digest.

## 4. Where Secrets Can Be Stored and Loaded

No single backend storage suits every system; the critical requirements are that **secrets originate from a trusted source, enforce tight access control, are auditable, support rotation/revocation, and do not leak operationally**.

| Approach | How the Verifier Uses the Secret | Pros | Caveats |
| --- | --- | --- | --- |
| **Secret manager / vault** | Resolve secretRef → fetch secret bytes via authenticated API | Central audit, versioning, IAM, rotation, bounded caching possible | Availability and latency dependency; secret may reside in application memory. |
| **Encrypted config / secret mount** | Secret injected over secure channel, read only at startup/refresh | Fewer runtime calls, simple for very small key counts | Rotation/revocation hard to sync; files/env may leak via dumps/process/diagnostics; unsuitable for arbitrary multi-tenant stores. |
| **KMS decrypt / envelope encryption** | Registry holds encrypted data key/secret; service authorized to decrypt via KMS | Encrypted secret-at-rest, IAM/audit on decrypt | **Decryption brings plaintext into memory** in this pattern; distinguish encryption keys from HMAC secrets. |
| **HSM / managed MAC service** | Service sends canonical bytes to MAC/verify API using a non-exportable key | Server-side key never leaves hardware/service boundary | Works only when the **API actually supports matching HMAC/MAC verify** and key provisioning contract; network/latency overhead. |
| **Self-managed database** | Store encrypted secret blob with dedicated KEK; load by internal ID | Flexible for large tenant counts | Must self-implement KMS, access controls, audit, cache, rotation, encryption, backups, and incident handling. |

### 4.1 Not Every KMS Has a "Get Secret" API

Some KMS services primarily offer **encrypt/decrypt data key** or **MAC/VerifyMac** on KMS-held keys; do not assume every KMS product supports "export HMAC key". If an HMAC key is **non-exportable**, the application may need to call a MAC/verify API instead of fetching raw bytes. If using envelope encryption, KMS can decrypt the ciphertext secret so the app computes HMAC via JCA—in which case the raw HMAC secret enters process memory.

Distinguish the two deployment models:

```text
A) Exportable symmetric secret:
   secret store -> plaintext secret bytes -> Mac.init(SecretKeySpec)
   -> HMAC(canonicalBytes) -> verify

B) Non-exportable key, supported MAC service:
   key reference -> server-side KMS/HSM verify MAC on canonicalBytes
   -> verified/not verified
   [HMAC secret never enters the JVM]
```

In **both**, a legitimate client must still be able to compute the exact same HMAC per the provisioned protocol. If a remote API supports only asymmetric signatures or a different HMAC algorithm, you cannot treat them as equivalent. The **algorithm, tag length, canonical bytes, and key material** contract must match.

### 4.2 Provisioning Secrets Safely to Clients

The provisioning process should:

1. Generate secrets using a **cryptographically secure random** generator on the provisioning side; for HMAC-SHA256, a common policy is **at least 32 random bytes** for new keys.
2. Create a random/sufficiently distinct or clearly versioned key ID; record metadata for principal, audience, scopes/quota, and expiry.
3. Deliver the secret **once or over a mutually authenticated, protected channel** to the right partner; never send via query strings, plaintext emails/logs, or public tickets.
4. Store the server copy in the secret service; client stores it in their own secure vault, never committed to source control.
5. Support emergency revocation, new key issuance, and key usage monitoring.

Some standard HMAC test vectors use keys shorter than 32 bytes for ease of verification; that does not change the **entropy policy** required by your production system.

## 5. In What Order Should the Verifier Select the Key?

Reading the secret is not the first step of every request. To protect resources and avoid being forced into constant vault lookups, you can **reject malformed data early** without trusting it as an identity.

```mermaid
flowchart TD
    A[HTTP request arrives at verifier] --> B[Enforce size, method/target, and header occurrences]
    B --> C{KeyId single-valued, valid format?}
    C -- No --> X[Reject request]
    C -- Yes --> D[Exact lookup of server-side key metadata]
    D --> E{Record exists, audience/version/status/expiry valid?}
    E -- No --> Y[Reject authentication]
    E -- Yes --> F[Load secret using secretRef from metadata]
    F --> G{Secret store OK?}
    G -- No --> Z[Fail-closed: unavailable]
    G -- Yes --> H[Independently build canonical from real HTTP]
    H --> I[Compute HMAC and compare full tag]
    I --> J{MAC valid?}
    J -- No --> Y
    J -- Yes --> K[Clock + timestamp valid, key still not revoked?]
    K -- No --> Y
    K -- Yes --> L[Reserve nonce atomically]
    L --> M{Nonce fresh and store healthy?}
    M -- No --> Y
    M -- Yes --> N[Emit principal from key metadata]
    N --> O[Authorization by action/tenant/resource]
```

**Detailed verification sequence:**

1. **Ingress:** Enforce header/URI/body size limits, reject duplicate `X-HMAC-Key-Id`/signature/timestamp/nonce, and validate framing, raw target, and signed-field consistency. Never rely on client-declared values as a principal.
2. **Key ID:** Require exactly one key ID, bounded in length and character set; disallow newlines, path separators, or control characters.
3. **Registry lookup:** Perform an **exact-match** lookup on an indexed identifier in the internal registry. Never build a secret path from raw input.
4. **Policy:** Verify `ACTIVE` or valid `VERIFY_ONLY` status within validity bounds, audience matches service, algorithm/canonical version allowed, and principal mapping exists.
5. **Load secret:** Call provider via trusted `secretRef`; check format/length and infrastructure errors. Secrets are byte arrays—never use arbitrary `String` objects as secret carriers.
6. **Verify MAC:** Build canonical request **from actual raw HTTP**, strictly Base64-decode signature to exact tag length, compute HMAC with secret, and compare bytes via `MessageDigest.isEqual`.
7. **Recheck:** For large-body requests or when key status may change while reading, recheck expiry/status/revision right before letting the request proceed.
8. **Replay:** Signed timestamp must be within window; reserve fresh nonce via atomic operation on shared storage.
9. **Principal and permissions:** Once authentication completes, attach principal from server metadata, then **authorize** the operation and resource. Business idempotency remains a separate step.

**Note on permissions:** Never check `principalId` from metadata and invoke business logic before the MAC is valid. The mere existence of a key ID does not prove the caller knows the secret.

## 6. Key States and Key Rotation

A partner needs to rotate secrets without service interruption. Model key versions and verifiable time windows explicitly.

| State | What Should the Client Do? | What Should the Verifier Do? |
| --- | --- | --- |
| `ACTIVE` | May use key to sign new requests | Allow verification if metadata, audience, time, and MAC pass. |
| `VERIFY_ONLY` | Stop signing new requests, switch to new key | **Temporarily allow verification** until an explicit transition deadline. |
| `REVOKED` | Stop using key | Reject immediately, including previously valid signatures. |
| `EXPIRED` | Stop using expired key | Reject due to expiry; never stretch the window using client timestamps. |

`VERIFY_ONLY` is an **operational policy**, not a cryptographic guarantee that the client no longer holds the old secret. As long as the client holds the secret, they can still compute MACs; thus there must be an **explicit verify cutoff** and true revocation mechanism.

### 6.1 Zero-Downtime Rotation Scenario

```text
Day A:
  merchant-42:k2026a -> ACTIVE, old key

Day B:
  merchant-42:k2026b -> ACTIVE, new key
  merchant-42:k2026a -> VERIFY_ONLY, verifyUntil = Day D

Day C:
  SDK/client switches to k2026b
  Server continues verifying both keys under distinct metadata

Day D:
  merchant-42:k2026a -> REVOKED/EXPIRED
  Server evicts from verification cache
```

The server **never tries the old secret then the new secret** for one request. It looks up only the received key ID and applies that record's own policy. When switching from `k2026a` to `k2026b`, the canonical format may stay the same; if the format also changes, each key should pin the new version explicitly.

### 6.2 Revocation vs. Expiry

- **Expiry:** scheduled termination. Metadata `verifyUntil` can apply an **exclusive** boundary `now < verifyUntil`.
- **Revocation:** immediate withdrawal due to suspected compromise, partner termination, or permission changes. Must have emergency cache/registry invalidation.
- **Principal disable:** disabling a merchant or revoking scopes must be enforced in identity/authorization policy, **independent** of whether keys have expired.
- **Key rotation:** transitioning to a new secret; **not** necessarily a security incident.

**Never use the client-signed timestamp to evaluate historical key state.** For example, if a key is revoked at 12:00, a request arriving at 12:01 with timestamp 11:59 must still be rejected; rolling back to "the key was ACTIVE at 11:59" lets someone with a compromised secret mint new requests with an older in-window timestamp.

### 6.3 Consistency Across Replicas

If one replica already sees `REVOKED` while another caches `ACTIVE`, the same request may be accepted at one node and rejected at another. Production should:

- Maintain metadata **version/revision** and consistent cache refresh mechanisms.
- Define a maximum revocation propagation delay (**revocation propagation SLO**) and measure update latency.
- When near-instant revocation is mandatory, prefer central status rechecks or short-lived caches backed by reliable push invalidation.
- **Fail-closed** whenever cache/policy freshness cannot be proven to meet the required assurance level.
- Test across regions, rolling deploys, mid-request key revocations, and long callbacks/multipart uploads.

## 7. Caching Shared Secrets: Performance Must Align with Revocation Policy

Fetching secrets over the network on every request increases latency, cost, and vault/KMS load. Caching is reasonable if **strictly bounded** and designed for revocation.

### 7.1 Three Distinct Types of Caches

| Cache | Contents | Specific Risk |
| --- | --- | --- |
| **Metadata cache** | Key ID → state, principal, algorithm, version, audience, secretRef, revision | Can become stale: key is revoked yet cache still reports ACTIVE. |
| **Secret material cache** | Secret bytes or secure key handle | Exposure via process memory/dumps, outliving necessity; rotation pressure. |
| **Negative cache** | "Not found" key ID for a very short duration | Can break newly provisioned keys; attacker can flood arbitrary key IDs to fill cache. |

**Do not cache solely by tenant ID** when a tenant has multiple key versions; cache keys should be **canonical key ID + registry revision/version** or an appropriate immutable record identifier. Never store unbounded arbitrary keyId inputs to create millions of entries; use rate limits and bounded caches.

### 7.2 Cache TTL Is Not Nonce TTL

These two TTLs are not directly coupled:

- **Key cache TTL:** limits how long a secret/metadata may be used without revalidation; directly affects **revocation and rotation** latency.
- **Nonce TTL:** must cover the entire replay window during which a timestamp remains valid; calculated from `maximum past age + maximum future allowance + safety margin`, never equated to key cache TTL.

For example, a 30-second metadata cache TTL and a 630-second nonce TTL may make sense for specific policies; **there is no single default TTL right for every system**. If the business requires key revocation to take effect within 5 seconds, a 30-second cache is **insufficient** without push invalidation or reliable central rechecks.

### 7.3 Common Caching Mistakes

- **"If Vault fails, keep using the cached secret forever":** inadvertently accepts revoked keys. Only use cached secrets when policy explicitly permits and metadata/key status is proven valid within its freshness window.
- **"Cache secrets for every key indefinitely":** increases secrets in memory and attack surface; use bounded caches, encryption-at-rest/swap policies, process permissions, and eviction.
- **"Cache secret without checking key metadata":** keeps the right bytes while applying wrong algorithm/audience or principal permissions.
- **"Use cached staging secrets in production":** cross-environment replay/audience confusion.
- **"Cache negative lookups too long":** newly issued keys fail to work immediately; never treat outage lookup misses as `NOT_FOUND`.

### 7.4 Failure Modes and Fail-Closed Decisions

| Scenario | Recommended Response |
| --- | --- |
| Key ID absent in a healthy registry | Reject authentication; public error must not disclose whether record exists. |
| Key revoked / expired / wrong audience | Reject authentication, avoid loading secret if unnecessary. |
| Registry or vault/KMS unavailable | **Never** return "key does not exist" or use a default secret; fail-closed, e.g., `503`/separate retry policy. |
| Cache holds stale metadata after revocation | Revalidate/invalidate; if freshness contract is unmet → reject/temporarily unavailable. |
| SecretRef returns empty/policy-violating bytes or revision mismatch | Configuration/infrastructure error; fail-closed and alert; never guess another key. |
| Request traverses rolling deploy with mixed policies | Ensure versioned config or reject on out-of-sync replica; monitor mismatches. |

## 8. Java 17+: Designing KeyRegistry, SecretProvider, and KeyLoader

The examples below use **plain Java 17**, focusing on **loading secrets via trusted metadata**. `KeyRegistry`/`SecretProvider` are interfaces; production needs real implementations connecting to IAM/secret stores with authenticated TLS, timeouts, rate limits, and auditing.

**No real secrets appear in this lesson.** Code snippets do not hardcode secrets, never send secrets to clients, and never construct secret paths from header inputs.

### 8.1 State and Metadata Models

```java
import java.time.Instant;
import java.util.Arrays;
import java.util.Objects;
import java.util.Optional;
import java.util.regex.Pattern;

enum KeyState {
    ACTIVE, VERIFY_ONLY, REVOKED
}

record KeyMetadata(
        String keyId,
        String principalId,
        String audience,
        String canonicalVersion,
        String algorithm,
        String secretRef, // only from server-side registry
        String revision,
        KeyState state,
        Instant verifyNotBefore,
        Instant verifyUntil) {

    boolean isVerifiableAt(Instant now) {
        return (state == KeyState.ACTIVE || state == KeyState.VERIFY_ONLY)
                && !now.isBefore(verifyNotBefore)
                && now.isBefore(verifyUntil);
    }
}

class KeyBackendUnavailableException extends RuntimeException {
    KeyBackendUnavailableException(String safeMessage, Throwable cause) {
        super(safeMessage, cause);
    }
}

interface KeyRegistry {
    // Exact lookup. Missing key = Optional.empty(); outage = exception.
    Optional<KeyMetadata> findExact(String keyId);

    // Recheck record revision/status; outage MUST throw exception.
    boolean isCurrentAndVerifiable(KeyMetadata metadata, Instant now);
}

interface SecretProvider {
    // Contract: returns a fresh byte array owned by caller.
    // Never return a shared view into an internal cache.
    byte[] loadSecretCopy(String internalSecretRef);
}
```

`KeyMetadata` is **verified information from the registry**. `isVerifiableAt` is only a local check and does not guarantee the revision has not changed; `isCurrentAndVerifiable` enables rechecking metadata before letting the request proceed.

**Never convert network/secret-store exceptions into `Optional.empty()`.** "Key missing" differs from "unable to check key"; this distinction is critical for fail-closed behavior and operations.

### 8.2 LoadedKey with Explicit Lifecycle

```java
final class LoadedKey implements AutoCloseable {
    private final KeyMetadata metadata;
    private byte[] ownedSecret;

    LoadedKey(KeyMetadata metadata, byte[] ownedSecret) {
        this.metadata = Objects.requireNonNull(metadata);
        this.ownedSecret = Objects.requireNonNull(ownedSecret);
    }

    KeyMetadata metadata() {
        return metadata;
    }

    byte[] secretCopyForCrypto() {
        if (ownedSecret == null) {
            throw new IllegalStateException("Key already closed");
        }
        return ownedSecret.clone();
    }

    @Override
    public void close() {
        if (ownedSecret != null) {
            Arrays.fill(ownedSecret, (byte) 0);
            ownedSecret = null;
        }
    }
}
```

This pattern **reduces** how long application byte arrays remain in memory: `LoadedKey` owns a copy and zeroes it on close; the HMAC calculation site also zeroes its clone after use. However, **never claim "absolute zeroization" in Java**: the JCA provider, `SecretKeySpec`, compiler/GC, or memory dumps may retain other copies. For high-assurance needs, use an HSM/remote MAC or audited crypto integration and configure memory dumps and runtime per security policy.

### 8.3 Loader Validating Metadata Before Accessing the Secret

```java
final class ServerHmacKeyLoader {
    private static final Pattern KEY_ID =
            Pattern.compile("[A-Za-z0-9._:-]{1,100}");

    private final KeyRegistry registry;
    private final SecretProvider secrets;

    ServerHmacKeyLoader(KeyRegistry registry, SecretProvider secrets) {
        this.registry = Objects.requireNonNull(registry);
        this.secrets = Objects.requireNonNull(secrets);
    }

    Optional<LoadedKey> loadForVerification(
            String untrustedKeyId, Instant now) {

        if (untrustedKeyId == null
                || !KEY_ID.matcher(untrustedKeyId).matches()) {
            return Optional.empty(); // Caller returns generic error
        }

        Optional<KeyMetadata> found = registry.findExact(untrustedKeyId);
        if (found.isEmpty()) return Optional.empty();

        KeyMetadata metadata = found.get();

        // Fixed policy of the current verifier / API:
        if (!untrustedKeyId.equals(metadata.keyId())
                || !"payments-api/prod".equals(metadata.audience())
                || !"VERIFY-V1".equals(metadata.canonicalVersion())
                || !"HmacSHA256".equals(metadata.algorithm())
                || !metadata.isVerifiableAt(now)
                || metadata.principalId() == null
                || metadata.principalId().isBlank()
                || metadata.secretRef() == null
                || metadata.secretRef().isBlank()
                || metadata.revision() == null
                || metadata.revision().isBlank()) {
            return Optional.empty();
        }

        // Load only from secretRef obtained via trusted registry.
        byte[] material = secrets.loadSecretCopy(metadata.secretRef());
        if (material == null) {
            throw new KeyBackendUnavailableException(
                    "Secret unavailable", null);
        }

        if (material.length < 32) {
            Arrays.fill(material, (byte) 0);
            throw new KeyBackendUnavailableException(
                    "Secret violates key policy", null);
        }

        return Optional.of(new LoadedKey(metadata, material));
    }
}
```

In this sample code, `loadForVerification` **accepts only VERIFY-V1/HmacSHA256/specific audience**, preventing a client from requesting a different algorithm. If supporting multiple endpoints/versions, define a **known endpoint policy** and compare metadata against it; never infer endpoint/version/algorithm arbitrarily from the request.

**Areas to add in a real implementation:** verify the **service's** identity/permissions when calling the registry and secret provider; prevent out-of-namespace secret access; timeouts; bounded retries; vault auditing; circuit breakers and quotas; secret payloads may be encrypted or contain metadata and must be decoded per a trusted schema before use. If a secret provider returns a `byte[]` from a shared cache, **never zero the shared array**; the interface here requires returning an **exclusively owned copy**.

## 9. Java 17+: Using the Loaded Secret to Verify HMAC

Successfully loading a secret **does not mean the request is valid**. The snippet below shows how to use the key for one HMAC comparison and then **close `LoadedKey`**. Canonical bytes must be **built by the server from the validated request**, never a client-supplied string.

### 9.1 Full HMAC-SHA256 Tag Verification Function

```java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

final class HmacTagVerifier {
    private HmacTagVerifier() {}

    static boolean verify(
            LoadedKey loadedKey,
            byte[] serverCanonicalBytes,
            String suppliedBase64) {

        if (serverCanonicalBytes == null
                || suppliedBase64 == null
                || suppliedBase64.length() != 44) {
            return false;
        }

        final byte[] supplied;
        try {
            supplied = Base64.getDecoder().decode(suppliedBase64);
        } catch (IllegalArgumentException invalidBase64) {
            return false;
        }
        if (supplied.length != 32
                || !Base64.getEncoder().encodeToString(supplied)
                        .equals(suppliedBase64)) {
            // Full HMAC-SHA256 tag: 32 bytes, padded standard Base64.
            return false;
        }

        byte[] secret = loadedKey.secretCopyForCrypto();
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(secret, "HmacSHA256"));
            byte[] expected = mac.doFinal(serverCanonicalBytes);
            try {
                return MessageDigest.isEqual(expected, supplied);
            } finally {
                Arrays.fill(expected, (byte) 0);
            }
        } catch (GeneralSecurityException cryptoError) {
            throw new IllegalStateException(
                    "Cryptographic provider unavailable", cryptoError);
        } finally {
            Arrays.fill(secret, (byte) 0);
            Arrays.fill(supplied, (byte) 0);
        }
    }
}
```

**Key points:**

- `MessageDigest.isEqual` is the appropriate primitive for comparing MAC bytes rather than a custom string comparison or a loop that exits on the first differing byte.
- `Base64.getDecoder` supports only standard Base64 syntax; requiring **decode followed by re-encode to match the original text** rejects non-canonical representations per contract.
- The 44-character length and 32 raw bytes are **pinned by the full-tag HmacSHA256 policy**. Never accept shortened MACs, Base64URL, or hex unless permitted by the contract.
- Zeroing the temporary secret `byte[]` in `finally` reduces the exposure window of temporary arrays, **without guaranteeing erasure of copies inside the provider**.
- Secrets/MAC arrays/raw canonical requests containing sensitive data must **not** be printed to production logs. When a provider fails, distinguish infrastructure faults from MAC mismatches in internal telemetry.

### 9.2 Verifier Pipeline with Key and Replay Policy

```java
// Pseudocode: adapter, registry, clock, nonceStore, authorization
// are infrastructure components, NOT built-in JDK APIs.
ValidatedHttpRequest request = adapter.readAndValidate(http);

String keyId = request.oneHeader("X-HMAC-Key-Id");
Instant now = clock.instant(); // take a trusted time snapshot

Optional<LoadedKey> found = loader.loadForVerification(keyId, now);
if (found.isEmpty()) {
    rejectUnauthenticatedGeneric();
    return;
}

try (LoadedKey loaded = found.get()) {
    // Do not use principal until authentication completes.
    KeyMetadata meta = loaded.metadata();

    // Canonical version is pinned by meta/endpoint.
    byte[] canonical =
            canonicalizer.buildFromRequest(request, meta);

    if (!HmacTagVerifier.verify(
            loaded, canonical, request.oneHeader("X-HMAC-Signature"))) {
        rejectUnauthenticatedGeneric();
        return;
    }

    // For long-body requests: verify time at verification moment.
    Instant verifiedAt = clock.instant();
    if (!clockHealth.isHealthy()
            || !timestampPolicy.accepts(
                    request.oneHeader("X-HMAC-Timestamp"), verifiedAt)
            || !registry.isCurrentAndVerifiable(meta, verifiedAt)) {
        rejectUnauthenticatedGeneric();
        return;
    }

    // Nonce must be inside the signed canonical request.
    // Atomic reservation on shared store; store failure => fail-closed.
    if (!nonceStore.reserve(
            meta.principalId(),
            request.oneHeader("X-HMAC-Nonce"),
            nonceTtlSeconds)) {
        rejectReplay();
        return;
    }

    AuthenticatedPrincipal principal =
            identity.fromVerifiedMetadata(meta);

    // Authorization inspects the actual resource the controller will process.
    if (!authorization.canCreatePayment(
            principal, request.tenantId(), request.paymentResource())) {
        rejectForbidden();
        return;
    }

    paymentsService.createWithIdempotency(principal, request);
}
```

In production, `nonceStore.reserve` must **distinguish "duplicate nonce" from "store outage"**; the abbreviated pseudocode here does not separate the two exceptions. The proper design is **fail-closed** on nonce storage errors—returning e.g. `503`—while duplicate nonces are rejected as replays. `registry.isCurrentAndVerifiable` must recheck live revision/status when policy requires; if the backend is unavailable, never permit by default.

**Why does the nonce namespace use `principalId`?** The example uses a shared namespace per principal to prevent replaying the same nonce across two key versions during rotation. Other systems may require scoping by audience/tenant/method; the choice of scope must align with replay boundaries and migration policy. **Idempotency** is still required separately to prevent duplicating *business intent* across two distinct nonces.

## 10. Secret Encoding, Validation, and Common Implementation Bugs

Provisioned secrets may be represented on the distribution channel as Base64/hex or returned by KMS in binary form. **HMAC operates on raw bytes, not Base64 text strings.**

For example, if the actual secret bytes are:

```text
01 02 FF
```

they may be displayed in Base64 as:

```text
AQL/
```

If the client Base64-decodes into 3 bytes and computes HMAC, while the server uses the UTF-8 encoding of the **4 characters** `AQL/` to compute HMAC, the two sides used **two different keys**. Explicitly document whether the registry's secret field is **binary**, **Base64 text**, or **encrypted payload**, and decode **exactly once** per the provisioning contract.

### 10.1 Bugs Directly Affecting the Signature

| Bug | Symptom | Fix |
| --- | --- | --- |
| Using Base64 text directly as key | MAC always differs from a client that decoded the secret. | Store/load secret bytes per explicit schema; decode exactly once. |
| Calling `String.getBytes()` without charset | Key/metadata encoding varies across environments. | Pass bytes for secrets; fix UTF-8 for canonical text. |
| Using user passwords as HMAC keys | Weak entropy, vulnerable to offline brute-force given message/MAC. | Use 32+ random bytes; separate key provisioning/management. |
| Reusing key ID for two secrets | Nodes use different secrets, verification flaps intermittently. | Key ID must map immutably to a specific key version. |
| Using a fallback secret on lookup miss | Might authenticate under wrong principal/tenant key. | No default secret; fail-closed. |
| Letting client supply secretRef | Cross-namespace secret access, confused deputy. | SecretRef comes only from server registry, tight IAM scope. |
| Building filesystem path from keyId | Traversal, wrong key, or secret leakage via errors. | Exact lookup of metadata record, validate ID. |
| Reading algorithm from `X-HMAC-Algorithm` | Downgrade to weak algorithm or mismatch. | Pin algorithm/canonical version in registry. |
| Caching secret past revocation deadline | Compromised key still accepted by a replica. | Cache TTL/invalidation and rechecks meeting SLO. |
| Logging exceptions containing secret response | Secret lands in traces/logs/APM. | Sanitized errors, never log secret bytes or full payloads. |

### 10.2 KMS Decrypt and Byte Ownership

If secrets are stored as encrypted blobs, the flow might be:

```text
registry.findExact(keyId) -> encryptedSecretRef / revision
secrets.loadSecretCopy(secretRef):
   permission-check service identity
   read encrypted blob
   KMS decrypt with allowed encryption context
   validate binary schema + key size
   return FRESH owned byte[]
loader -> HMAC -> clear temporary bytes
```

That is an **illustrative model**, not the API contract of any specific KMS. If the encryption context uses tenant/key ID, those values must come from **trusted metadata** or be verified against metadata—never pulled directly from untrusted headers. The verifier's IAM role should only be permitted to decrypt secrets belonging to the current **audience/environment**, preventing a compromised service from reading another system's secrets.

## 11. Infrastructure Failure Scenarios, Observability, and Incident Response

### 11.1 What Should and Should Not Be Logged

| Safe to Log After Data Controls | Must Never Be Logged |
| --- | --- |
| Correlation/request ID, endpoint, timestamp, internal error category | Shared secret bytes, Base64/hex secret, KMS decrypted plaintext |
| Key ID/version to the extent allowed by data policy | Full signature/HMAC if replayable within the window |
| Cache hit/miss, metadata revision, key status category | Full secretRef if it exposes internal vault structure |
| Vault latency, error class, rate limit, circuit breaker | Raw body/query containing PII/tokens or sensitive canonical requests |
| Clock health, nonce replay count, authorization denied | Stack traces from secret SDKs printing secret payloads |

Beyond MAC failures, emit metrics for:

- `key_lookup_not_found`, `key_lookup_invalid_id`, `key_lookup_wrong_audience`;
- `key_revoked`, `key_expired`, `key_revision_stale`;
- `secret_store_unavailable`, `secret_load_latency`, `secret_cache_age`;
- `signature_invalid`, `canonical_version_mismatch`;
- `timestamp_out_of_window`, `nonce_replay`, `nonce_store_error`;
- `authorization_denied` grouped by policy with bounded cardinality.

Never use arbitrary client-supplied raw `keyId` values directly as unbounded metric labels; an attacker can explode cardinality. Apply rate limiting, aggregation, and log retention protection.

### 11.2 If the Secret Manager Goes Down

Operational sequence:

1. Distinguish **registry outage** from **missing key**, and secret provider outage from MAC mismatch.
2. Stop issuing new authentications when key verifiability cannot be guaranteed; never fall back to a default secret or skip verification.
3. If the design includes an **approved cache**, use it only within its **freshness window** and with proof that key status is not revoked per policy; otherwise fail-closed.
4. Measure latency, error budget, and impacted requests; ensure external error responses do not disclose secrets/key existence.
5. Recover vault/cache per runbook; reconcile key revisions and revoked statuses before restoring full traffic.

### 11.3 If Secret Compromise Is Suspected

1. **Immediately revoke** the affected key ID in the registry and invalidate caches across all verifiers/regions.
2. Block further verification with the compromised key, even with valid timestamps or fresh nonces.
3. Provision a **new key ID + secret**, distribute over a secure channel; if needed, adjust principal permissions and reduce scope/quota.
4. Investigate vault access logs, key provisioning, anomalous requests, signature failures, nonce usage, and business actions.
5. For payments/data mutations, rely on idempotency, audits, and appropriate remediation workflows; revoking a key **does not undo** already executed requests.
6. Review logging, backups, memory dumps, IAM, and cache TTLs to prevent recurrence.

## 12. Testing Key Loading and Verification

Test **key registry**, **secret provider**, **loader**, and **HMAC verifier** independently, followed by end-to-end integration **client → gateway → verifier → nonce store → authorization**. Use `Clock.fixed` in Java and non-sensitive test secrets. Unit tests do not need a live vault; the real vault adapter should have isolated integration tests.

| Case | Data / Event | Expected |
| --- | --- | --- |
| K01 | Key ID exists, ACTIVE metadata, matching audience, 32-byte secret, valid HMAC. | Loader loads exact secret; MAC passes. |
| K02 | Missing or oversized key ID. | Early reject; secret provider is not called. |
| K03 | Key ID contains `/`, backslash, CRLF, or non-allowlisted chars. | Reject, never construct secret path. |
| K04 | Non-existent key ID with healthy registry. | Generic authentication failure; no fallback key. |
| K05 | Registry timeout/outage. | Fail-closed, distinguish internal infrastructure failure. |
| K06 | Secret store timeout/outage. | Fail-closed; never default to empty bytes or indefinitely stale secrets. |
| K07 | Metadata points secretRef to wrong namespace or unauthorized decrypt. | No cross-service secret access; fail-closed and alert. |
| K08 | Secret provider returns null or secret under 32-byte policy. | Infrastructure/config rejection, MAC is not called. |
| K09 | Client sends Base64 secret text while server decodes to exact bytes. | HMAC uses actual bytes per contract. |
| K10 | Server mistakenly uses UTF-8 of Base64 text as key. | Golden vector catches HMAC mismatch. |
| K11 | Client sends `X-HMAC-Algorithm: HmacSHA1` outside contract. | Reject; no downgrade. |
| K12 | Client requests legacy canonical version under a VERIFY-V1 key. | Policy rejection; no format fallback. |
| K13 | Key in VERIFY_ONLY and not yet expired. | Verifies per migration policy; server does not issue secret to sign new requests. |
| K14 | Key is REVOKED or past verifyUntil. | Reject even if MAC matches old secret. |
| K15 | Key before verifyNotBefore. | Reject per time boundary. |
| K16 | Revoked mid-upload before EOF. | Recheck revision/status; do not accept. |
| K17 | Metadata cache stale ACTIVE after central switch to REVOKED. | Invalidation/recheck per freshness SLO; never accept past policy. |
| K18 | Rotation keeps old VERIFY_ONLY key and new ACTIVE key side by side. | Each request looks up **exact key ID**, never tries all secrets. |
| K19 | New key ID points to wrong principal due to registry bug. | Integration test detects principal mismatch and prevents unauthorized access. |
| K20 | Staging secret accidentally used in production. | Audience/environment mismatch or MAC failure; no cross-env bleed. |
| K21 | `X-HMAC-Key-Id` header appears twice with different casing. | Ingress rejects duplicate. |
| K22 | Key ID altered after signing while keeping MAC. | MAC mismatch because key ID is in canonical request. |
| K23 | Raw URI/query/header/body altered after signing. | MAC mismatch per canonical contract. |
| K24 | Malformed Base64 tag syntax or truncated 16-byte tag. | Reject via strict encoding and full-tag length checks. |
| K25 | Server canonicalizer uses LF, client uses CRLF. | Golden vector pinpoints canonical byte divergence. |
| K26 | Valid HMAC MAC, but timestamp too old or too far in future. | Reject authentication, do not emit principal. |
| K27 | Same signed request replayed while nonce remains in store. | Replay blocked despite valid MAC/key. |
| K28 | Two replicas reserve the same nonce concurrently. | Only one atomic reservation succeeds. |
| K29 | Nonce store fails while vault and HMAC are healthy. | Fail-closed, no business side effects. |
| K30 | Key authenticates cleanly yet lacks permission to pay for tenant `t-99`. | Authorization denies; never treat keyId as permission. |
| K31 | Retried new request with new nonce but same business intent. | Idempotency handles business deduplication without relying on nonce. |
| K32 | Gateway verifies, but backend receives caller-sent `X-Verified-Principal`. | Gateway strips/overwrites and authenticates internal channel. |
| K33 | Secret material cleared when verifier finishes or throws. | Inspect ownership/cleanup in code, noting JCA may retain copies. |
| K34 | High-rate flood of random key IDs. | Rate limiting/bounded negative cache/metrics cardinality stays controlled. |
| K35 | Provider returns right secret, but metadata revision changes between lookup and verify. | Recheck revision/status, fail-closed on inconsistency. |
| K36 | Cache TTL exceeds revocation SLO. | Test flags design flaw; adjust invalidation/TTL. |
| K37 | Java client and Go/Node verifier use identical secret/canonical vector. | Exact canonical bytes, raw MAC tag, and Base64 match. |
| K38 | Server already revoked key, request carries timestamp prior to revocation. | Still rejected: current key status governs. |

### 12.1 Golden Vector to Separate Key-Loading Bugs from Canonicalization Bugs

A complete vector should contain:

- **Test key ID**, metadata version, test principal, audience, algorithm, and canonical version.
- **Test binary secret** or Base64 test string with decoding instructions.
- Method, raw target, each signed header, raw body bytes, and lowercase hex SHA-256.
- **Exact 10-line canonical request**, UTF-8, LF, no trailing newline.
- Raw **32-byte** HMAC-SHA256 tag and standard padded Base64.
- Expectations for `ACTIVE`/`VERIFY_ONLY`/`REVOKED`, and verifyNotBefore/verifyUntil boundaries.
- Tests for registry/vault failures, stale caches, nonce replay, and authorization denial.

If the HMAC mismatches, inspect in order: key ID → version-matched metadata/secret bytes → body bytes/URI/header canonicalization → algorithm/tag encoding → timestamp/nonce. **Never "fix" a mismatch by trying all secrets or all canonicalizers.**

### 12.2 Independent Vector to Test the HMAC Function

Alongside the full request vector, use a classic HMAC-SHA256 test vector (RFC 4231, test case 1):

```text
key      = 20 bytes of 0x0b  (TEST VECTOR, not production policy)
message  = ASCII("Hi There")
HMAC-SHA256 expected (hex):
b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7
```

The Java snippet below verifies that the **HMAC function** works independently of the loader and canonicalizer:

```java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

byte[] testSecret = new byte[20];
Arrays.fill(testSecret, (byte) 0x0b);
byte[] testMessage = "Hi There".getBytes(StandardCharsets.US_ASCII);

Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(testSecret, "HmacSHA256"));
String actual = HexFormat.of().formatHex(mac.doFinal(testMessage));

String expected =
        "b0344c61d8db38535ca8afceaf0bf12"
      + "b881dc200c9833da726e9376c2e32cff7";
if (!expected.equals(actual)) {
    throw new AssertionError("HMAC-SHA256 known vector mismatch");
}
Arrays.fill(testSecret, (byte) 0);
```

Do not confuse the **20-byte test key** in the RFC with the **32-byte random** requirement chosen by products for production keys. Testing the HMAC primitive and enforcing key-provisioning policy are two separate concerns.

## 13. Case Study: Rotation Succeeds Yet Verifier Still Accepts Compromised Key

An API receives `POST /v1/payments` across multiple replicas. Every request carries key ID, timestamp, nonce, and HMAC-SHA256 per canonical contract. Old key `merchant-42:k2026a` is cached for 30 minutes; new key `k2026b` has been issued. At 12:00, the security team discovers secret `k2026a` leaked and updates its status to `REVOKED` in the registry. Replica A updates immediately, while Replica B keeps using cached `ACTIVE` metadata and the old secret until 12:30. An attacker holding the old secret sends a request with a **fresh timestamp and fresh nonce** at 12:05 to Replica B. After the HMAC passes, the backend creates a payment to another tenant if resource authorization is missing.

**Analysis:**

1. **This is not an attack breaking HMAC.** The attacker holds the leaked secret and can validly sign new requests. Timestamp/nonce only block replays; they do not invalidate a leaked secret.
2. **Cache freshness/revocation failure:** Replica B used stale ACTIVE metadata and accepted a revoked key. Status/revision rechecks, invalidation, or cache TTLs meeting the revocation SLO are required; when freshness cannot be guaranteed, fail-closed.
3. **Never use default secrets or try all keys.** `keyId` maps to one metadata record and one explicit secret/version/algorithm/audience.
4. **Proper rotation:** Issue `k2026b` with appropriate principal/audience; client switches to the new key. `k2026a` must be rejected across all replicas upon revocation, not merely stopped from "signing new requests".
5. **Independent authorization:** Even a valid HMAC request under `k2026b` must not arbitrarily target tenant `t-99` if `merchant-42` lacks permission; resources must be checked against principal metadata post-authentication.
6. **Separate idempotency:** For payments, two valid requests with different nonces may share the same intent; idempotency by principal/operation/body is needed—never treat key ID or nonce as an idempotency key.
7. **Testing:** Test mid-request revocation, stale replica caches, secret store outages, cross-tenant paths, nonce replays, and confirm zero side effects whenever any control fails.

### Self-Check Questions

1. Is a client-sent key ID a credential proving identity? Why or why not?
2. Should a secret reference be constructed by concatenating a raw key ID onto a filesystem/vault path?
3. How does a registry lookup returning "not found" differ from a timeout/outage?
4. Which key metadata must be pinned on the server to prevent algorithm/canonical-version downgrades?
5. How does KMS decrypting an encrypted secret differ from an HSM VerifyMac using a non-exportable key?
6. When rotating between two keys, should the verifier try both secrets or look up the exact key ID?
7. Does `VERIFY_ONLY` cryptographically prevent a client holding the old secret from continuing to compute HMACs?
8. Why must a revoked key still be rejected even if the request timestamp precedes the revocation time?
9. What security flaw can stale key metadata caching cause even if the secret bytes remain unchanged?
10. Why does using the Base64 text of a secret as an HMAC key differ from using the Base64-decoded bytes?
11. What problem does `MessageDigest.isEqual` solve, and what does it not solve?
12. For large-body requests, why is rechecking key status needed after reading the entire body?
13. How can a leaked shared secret be exploited in a way that timestamp/nonce cannot stop?
14. At which step will a valid key lacking permission on the target resource be blocked?
15. What test would you design to prove a stale replica stops verifying a revoked key within the revocation SLO?

**Key takeaway:** **Loading the shared secret** bridges an **untrusted key ID** with **server-controlled key metadata** to retrieve the **exact secret bytes** for HMAC verification. Never use fallback keys, never let clients pick algorithms/secretRefs, never trust key ID as a principal, and never tolerate stale caches exceeding revocation policy. Emit the principal only after valid MAC, active key status, and valid timestamp/nonce; **authorization** must still verify permissions against the actual action/tenant/resource.

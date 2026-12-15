# Version algorithm — Designing algorithm versioning in HMAC request authentication

## 1. Why does an HMAC protocol need version algorithm?

In the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module, the client and server share a secret to sign and verify HTTP requests. The signature typically covers a **canonical request** consisting of the method, URI, specified headers, and the body or body digest. HMAC authenticates the party holding the secret and detects tampering on the components that are actually signed; timestamp/nonce prevents replay, while the authorization step determines what the authenticated principal is allowed to do.

A long-lived protocol may have to change the HMAC algorithm, signature encoding, body hash function, or canonical request construction rules. If these choices are implicit in code, it becomes difficult for the server to support old and new clients in parallel, and making changes easily causes widespread authentication failures.

**Version algorithm** means explicitly naming a **signature profile**. Each version maps to a fixed set of rules managed and tested by the server. The client declares the version it uses; the server only verifies using a profile permitted for that client.

For example: `v1` selects `HmacSHA256`, `v2` selects `HmacSHA512`. This is an **example of changeability**, not a claim that HMAC-SHA256 is inherently weak or that every system should upgrade to SHA-512. The decision to change algorithms must be based on security requirements, interoperability, and real operational cost.

### Learning outcomes

After this lesson, learners can:

- Describe a concrete version contract sufficient for both sides to produce the same signature.
- Distinguish **algorithm version**, **canonicalization version**, **key ID/key rotation**, and **protocol/API version**.
- Design a verifier with an allowlist that blocks unknown versions, algorithm confusion, and downgrade.
- Write tests verifying valid signatures per version, wrong-version signatures, legacy version deprecation policies, and replay protection.
- Plan a phased migration with metrics, rollback, and proxy/gateway synchronization.

## 2. What must be versioned and what must not be conflated

A version name is only useful when backed by an immutable contract with clear byte-level and algorithm rules. For example, a profile needs to specify:

| Component | Must be recorded in the contract |
| --- | --- |
| Wire version | Exact name such as `v1`, `v2`, and whether it is case-sensitive |
| HMAC | `HmacSHA256` or `HmacSHA512`, and which keys are allowed to use it |
| Canonical request | Field order, delimiter characters, line-ending notation, encoding |
| Method and URI | Normalization of method, path, query, percent-encoding, proxy handling |
| Signed headers | Field names, values, duplicates, whitespace, and canonical ordering |
| Body | Signing raw body bytes, body digest, or a canonical JSON form |
| Body digest | Digest algorithm and hex/Base64 representation |
| Wire signature | Base64url/hex, padding, length, parsing rules |
| Timestamp and nonce | Format, time unit, clock skew limits, replay policy |
| Key lookup | Relationship between client/tenant, `keyId`, version, and key material |
| Error categories | Rejection rules for wrong-version, malformed, or unauthorized input |

**Do not conflate the concepts:**

- **Algorithm version:** the profile that defines how signatures are created and verified. A change in canonicalization can also require a new version, even if the HMAC algorithm remains unchanged.
- **Key ID:** an identifier referencing a specific secret. A secret can be rotated within the same `v2` using a different `keyId` without creating `v3`.
- **API version:** the version of the endpoint, payload, or business contract (for example `/v2/payments`). The API version and signature profile can evolve independently.
- **Credential lifecycle:** issuance, revocation, expiration, key rotation, and the policy of which profiles a client may use. This is server-side configuration and must not be decided solely by a string sent by the client.

For example, during a transition period, a client may have `key-2026-a` for `v1` and `key-2026-b` for `v2`. The server may accept both during the migration window; after the cutoff deadline, only `v2` is accepted for that client. The continued presence of the old key in the key store does **not** mean the old profile is still allowed.

## 3. Illustrative v1/v2 contract

For deterministic test results in the example, assume the client sends the following five headers:

```http
POST /v1/payments?currency=VND HTTP/1.1
X-HMAC-Version: v2
X-Key-Id: key-2026-b
X-Timestamp: 1795820000
X-Nonce: c9f23d78ab4e4a0f
X-Signature: <base64url-no-padding>

{"amount":100,"currency":"VND"}
```

The timestamp value is illustrative only; integration tests must use real time according to the contract, within the acceptance window. `X-Signature` is a placeholder, **not a signature that can be sent directly**.

Sample contract for this lesson:

| Rule | Profile `v1` | Profile `v2` |
| --- | --- | --- |
| Version header | `X-HMAC-Version: v1` | `X-HMAC-Version: v2` |
| MAC algorithm | HMAC-SHA-256 (`HmacSHA256`) | HMAC-SHA-512 (`HmacSHA512`) |
| Body digest | SHA-256 over the actual received body bytes | SHA-256 over the actual received body bytes |
| Canonical schema | `HMAC-REQUEST` + 7 fields, each part on its own line | Same schema, except the version line is `v2` |
| Signature | Base64url without padding of 32 MAC bytes | Base64url without padding of 64 MAC bytes |
| Key | Secret registered for `(client, keyId, v1)` | Secret registered for `(client, keyId, v2)` |
| Acceptance policy | Only when the client is still permitted `v1` | Only when the client is permitted `v2` |

Specifically, the canonical request is the UTF-8 bytes of the following string, **using LF (`\n`) between lines and without adding a trailing LF**:

```text
HMAC-REQUEST
v2
key-2026-b
POST
/v1/payments?currency=VND
1795820000
c9f23d78ab4e4a0f
<lowercase-hex-SHA256-of-body-bytes>
```

The string `HMAC-REQUEST` acts as a **domain separator**: it helps prevent confusing a signature used for request authentication with a signature from another protocol that accidentally reuses the same secret. In practice, the preferred solution remains **separate keys per purpose and per profile**.

**Mandatory prerequisite:** before computing the signature, both sides must agree on the bytes of the method, URI with query, timestamp, nonce, and body digest. The example does not sign `Content-Type`; if the API needs to protect this header, it must be included in the signing schema and the corresponding version updated. Never assume all headers are protected by HMAC.

### Why must the version itself be signed?

Suppose a client signs under `v2`, but an attacker changes `X-HMAC-Version` to `v1` while keeping the signature intact. If the version is a field of the canonical request, the server verifies `v1` over a string containing `v1` and cannot reproduce the `v2` signature. The verifier also uses the registered key/profile and checks the signature length.

Conversely, if the version only selects a code branch outside the signed data, the implementation can easily end up allowing the same credential to be interpreted in multiple ways. **Signing the version is a cryptographic binding; blocking old versions by policy is an operational constraint. Both are required.**

## 4. Secure verification flow

```mermaid
flowchart TD
    A["Receive HTTP request"] --> B["Parse headers, check duplicates / format"]
    B -->|Malformed| X["Reject"]
    B --> C{"Is version in allowlist?"}
    C -->|No| X
    C -->|Yes| D["Resolve client, keyId, and allowed profile"]
    D -->|Policy mismatch| X
    D --> E["Validate timestamp"]
    E -->|Invalid| X
    E --> F["Build canonical request with version and keyId"]
    F --> G["Compute HMAC with the key for the right profile"]
    G --> H{"Compare signature"}
    H -->|Mismatch| X
    H -->|Match| I{"Atomically reserve nonce"}
    I -->|Already used| X
    I -->|Success| J["Create authenticated principal"]
    J --> K["Check authorization"]
    K --> L["Execute business logic"]
```

Steps with clear boundaries to maintain:

1. **Read credentials unambiguously.** Detect missing headers, duplicate headers, case differences in values, comma-merged values from proxies, oversized strings, or malformed formats. If there is no explicit policy for duplicates, reject.
2. **Parse the version against a closed allowlist.** Only published literal values such as `v1`/`v2` are accepted. Never pass a header string as an arbitrary JCA algorithm name, and never allow the client to request `none` or a weak algorithm.
3. **Enforce policy on credential identity.** Look up `keyId` scoped to the client/tenant; verify that this key is bound to the exact profile and that the profile is still permitted. If only `keyId` is present without an identified principal yet, a key registry must safely map it to the credential's subject.
4. **Ensure timestamp validity.** Parse epoch units and enforce clock skew limits; oversized or out-of-window inputs must be rejected in a controlled manner.
5. **Construct canonical bytes.** Include the domain separator, version, key ID, and all components protected by the signing contract; body bytes must be read consistently with the downstream handler.
6. **Verify the signature.** Select the right algorithm and secret, decode the signature with strict format/length checks, and compare using an appropriate primitive such as `MessageDigest.isEqual`.
7. **Prevent replay.** After the HMAC is valid, atomically reserve the nonce in the replay store before executing business logic. Key the nonce by the authenticated subject and contract-defined scope, avoiding accidental reuse of the same nonce just by switching version/key ID.
8. **Authorize.** Only after authentication succeeds, assign the principal and apply authorization rules for the specific action/resource.

Depending on the architecture, some resource-limiting or time checks may happen earlier to protect the system. However, **never complete a business action or mark the request as authenticated before both signature verification and anti-replay succeed**.

### Disallow implicit fallback

An insecure pattern is:

```text
if verifyAsV2(request) fails:
    try verifyAsV1(request)
```

This branch allows a client to be accepted under a profile different from the declared one, obscures failure reasons, and widens the downgrade surface. The correct rule is: **each request selects exactly one allowed profile; if verification under that profile fails, reject**. Supporting both versions means two explicit verification paths selected by `X-HMAC-Version`, not a list of algorithms tried sequentially.

## 5. Java 17 example: profile registry and version-bound signatures

The example below implements the core of **algorithm dispatch and cryptographic verification** in Java 17. The keys in the test are dummy fixtures only; a real system needs sufficiently strong random secrets from a key management system. The function accepts method, request-target, timestamp, nonce, and body bytes **already determined per the canonicalization contract**. The HTTP parser, timeouts, replay store, and Spring Security filter are tested separately.

```java
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Map;
import java.util.Set;

public final class VersionedHmac {
    private VersionedHmac() {}

    public enum Profile {
        V1("v1", "HmacSHA256", 32),
        V2("v2", "HmacSHA512", 64);

        final String wire;
        final String jcaAlgorithm;
        final int signatureBytes;

        Profile(String wire, String jcaAlgorithm, int signatureBytes) {
            this.wire = wire;
            this.jcaAlgorithm = jcaAlgorithm;
            this.signatureBytes = signatureBytes;
        }

        static Profile fromWire(String value) {
            for (Profile p : values()) {
                if (p.wire.equals(value)) {
                    return p;
                }
            }
            return null; // Do not default to V1 on missing/invalid version.
        }
    }

    // Production registry must include client/tenant scope and key lifecycle.
    public record KeyRef(String keyId, Profile profile) {}

    private static byte[] utf8(String s) {
        return s.getBytes(StandardCharsets.UTF_8);
    }

    private static String canonical(
            Profile profile,
            String keyId,
            String method,
            String requestTarget,
            String timestamp,
            String nonce,
            byte[] body
    ) throws GeneralSecurityException {
        String bodyHash = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(body));
        return String.join("\n",
                "HMAC-REQUEST",
                profile.wire,
                keyId,
                method,
                requestTarget,
                timestamp,
                nonce,
                bodyHash);
    }

    private static byte[] mac(
            Profile profile,
            byte[] secret,
            String keyId,
            String method,
            String requestTarget,
            String timestamp,
            String nonce,
            byte[] body
    ) throws GeneralSecurityException {
        Mac hmac = Mac.getInstance(profile.jcaAlgorithm);
        hmac.init(new SecretKeySpec(secret, profile.jcaAlgorithm));
        return hmac.doFinal(utf8(canonical(
                profile, keyId, method, requestTarget, timestamp, nonce, body)));
    }

    public static String sign(
            Profile profile,
            byte[] secret,
            String keyId,
            String method,
            String requestTarget,
            String timestamp,
            String nonce,
            byte[] body
    ) throws GeneralSecurityException {
        byte[] signature = mac(profile, secret, keyId, method,
                requestTarget, timestamp, nonce, body);
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(signature);
    }

    public static boolean verify(
            String wireVersion,
            String keyId,
            String method,
            String requestTarget,
            String timestamp,
            String nonce,
            byte[] body,
            String wireSignature,
            Map<KeyRef, byte[]> keyRegistry,
            Set<Profile> allowedProfiles
    ) throws GeneralSecurityException {
        Profile profile = Profile.fromWire(wireVersion);
        if (profile == null || keyId == null
                || method == null || requestTarget == null
                || timestamp == null || nonce == null || body == null
                || wireSignature == null || keyRegistry == null
                || allowedProfiles == null || !allowedProfiles.contains(profile)) {
            return false;
        }

        byte[] secret = keyRegistry.get(new KeyRef(keyId, profile));
        if (secret == null || secret.length == 0) {
            return false;
        }

        final byte[] supplied;
        try {
            supplied = Base64.getUrlDecoder().decode(wireSignature);
        } catch (IllegalArgumentException malformed) {
            return false;
        }
        if (supplied.length != profile.signatureBytes
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(supplied).equals(wireSignature)) {
            return false; // Reject padding or non-canonical Base64url representations.
        }

        byte[] expected = mac(profile, secret, keyId, method,
                requestTarget, timestamp, nonce, body);
        return MessageDigest.isEqual(expected, supplied);
    }
}
```

Key characteristics of the example:

- `Profile.fromWire()` is a **static allowlist**. It never executes `Mac.getInstance(request.getHeader("X-Algorithm"))`.
- `KeyRef(keyId, profile)` binds the key to a profile. In production, client/tenant and states `ACTIVE`/`VERIFY_ONLY`/`REVOKED` are also needed.
- `allowedProfiles` must be returned by **server policy** for the corresponding subject, not taken from client-chosen parameters.
- The signature is checked for unpadded Base64url and fixed length per profile. Never accept arbitrarily truncated MACs unless specified by the contract.
- `canonical()` signs both version and key ID; an attacker changing either without a valid secret cannot reuse an old signature.

**Snippet limitations:** `verify()` here only checks the cryptographic signature and the passed-in allowlist. It does not validate header grammar, input lengths, canonical URI, timestamp freshness, nonce/replay, key expiry, or authorization. Do not use it directly as a full HTTP authentication filter. Production should use a strict parser, enforce size limits before decoding, and reference secrets through a secure credential management system.

## 6. JUnit 5: testing valid profiles, tampering, and policy downgrade

These are illustrative tests running against the `VersionedHmac` class in the previous section. Fixed timestamps are only for **cryptographic unit tests**, not for bypassing time-window checks in HTTP integration tests. The key strings are dummy test data and must not be deployed in production.

```java
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.Map;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class VersionedHmacTest {
    private static final String KEY_ID = "partner-key-a";
    private static final String METHOD = "POST";
    private static final String TARGET = "/v1/payments?currency=VND";
    private static final String TS = "1700000000";
    private static final String NONCE = "unit-test-nonce-001";

    private static byte[] bytes(String input) {
        return input.getBytes(StandardCharsets.UTF_8);
    }

    private static final byte[] BODY = bytes(
            "{\"amount\":100,\"currency\":\"VND\"}");
    private static final byte[] KEY_V1 = bytes(
            "test-only-v1-secret-long-enough-for-demo");
    private static final byte[] KEY_V2 = bytes(
            "test-only-v2-secret-long-enough-for-demo");

    private static final Map<VersionedHmac.KeyRef, byte[]> KEYS =
            Map.of(
                    new VersionedHmac.KeyRef(
                            KEY_ID, VersionedHmac.Profile.V1), KEY_V1,
                    new VersionedHmac.KeyRef(
                            KEY_ID, VersionedHmac.Profile.V2), KEY_V2);

    private static String signature(
            VersionedHmac.Profile version, byte[] secret)
            throws GeneralSecurityException {
        return VersionedHmac.sign(
                version, secret, KEY_ID, METHOD, TARGET, TS, NONCE, BODY);
    }

    private static boolean verify(
            String wireVersion, byte[] body, String wireSignature,
            Set<VersionedHmac.Profile> allowlist)
            throws GeneralSecurityException {
        return VersionedHmac.verify(
                wireVersion, KEY_ID, METHOD, TARGET, TS, NONCE,
                body, wireSignature, KEYS, allowlist);
    }

    @Test
    void acceptsEachDeclaredProfileWhileBothAreAllowed()
            throws GeneralSecurityException {
        Set<VersionedHmac.Profile> both = Set.of(
                VersionedHmac.Profile.V1, VersionedHmac.Profile.V2);

        assertTrue(verify("v1", BODY,
                signature(VersionedHmac.Profile.V1, KEY_V1), both));
        assertTrue(verify("v2", BODY,
                signature(VersionedHmac.Profile.V2, KEY_V2), both));
    }

    @Test
    void changingVersionCannotReuseExistingSignature()
            throws GeneralSecurityException {
        String signedAsV2 = signature(VersionedHmac.Profile.V2, KEY_V2);
        assertFalse(verify("v1", BODY, signedAsV2,
                Set.of(VersionedHmac.Profile.V1, VersionedHmac.Profile.V2)));
    }

    @Test
    void disablingOldProfileEnforcesMigrationCutoff()
            throws GeneralSecurityException {
        String validV1Signature = signature(
                VersionedHmac.Profile.V1, KEY_V1);
        assertFalse(verify("v1", BODY, validV1Signature,
                Set.of(VersionedHmac.Profile.V2)));
    }

    @Test
    void rejectsUnknownVersionChangedBodyAndMalformedSignature()
            throws GeneralSecurityException {
        String validV2Signature = signature(
                VersionedHmac.Profile.V2, KEY_V2);
        Set<VersionedHmac.Profile> v2Only =
                Set.of(VersionedHmac.Profile.V2);

        assertFalse(verify("v999", BODY, validV2Signature, v2Only));
        assertFalse(verify("V2", BODY, validV2Signature, v2Only));
        assertFalse(verify("v2", bytes(
                "{\"amount\":900,\"currency\":\"VND\"}"),
                validV2Signature, v2Only));
        assertFalse(verify("v2", BODY, validV2Signature + "=", v2Only));
        assertFalse(verify("v2", BODY, "not-a-signature", v2Only));
    }
}
```

Integration tests must be added to cover branches outside this snippet: duplicate `X-HMAC-Version`, missing version, key ID not belonging to the client, expired timestamp, reused nonce, signature invalidated by a proxy, and requests that are authenticated but **not authorized** for the resource. Ensure the HTTP client sends the exact bytes used by the signer, especially with JSON bodies that may change whitespace or encoding.

## 7. Algorithm confusion and downgrade: two distinct failure classes

### 7.1. Algorithm confusion

**Algorithm confusion** occurs when the same authentication data can be interpreted under two different algorithms, key rules, or profiles.

Manifestations:

- The client passes `X-Algorithm: HmacSHA1` and the server passes this name straight into JCA without checking an allowlist.
- The server fetches the secret for `keyId` without verifying which profile that secret was issued for.
- The same version points to different canonical schemas across instances or between the gateway and the application.
- Base64/hex signatures are decoded loosely, leading to multiple representations of the same signature and discrepancies between layers.
- One node uses body bytes before decompression while another uses bytes after decompression.

**Prevention:** map versions to immutable profiles, bind keys to profiles, include the version/domain separator in the canonical request, use strict parsing, and run contract tests across all components.

### 7.2. Downgrade

**Downgrade** is when a connection or request is forced back to an older profile than the intended security policy, especially while the server still supports legacy profiles.

Signing the version prevents an attacker from changing `v2` to `v1` on **an already-signed request** while reusing the signature. However, **signing the version does not itself prevent a client holding a v1 secret from sending a newly signed v1 request**. Therefore, downgrade protection also requires:

- An `allowedProfiles` policy per subject/key/tenant and effective timestamp.
- No fallback to v1 when v2 verification fails.
- Genuine v1 retirement after migration: reject before creating a principal.
- Revocation of old secrets/profiles per credential policy; do not leave old keys silently able to authenticate.
- Metrics on request counts per version and rejection reasons to identify clients still using legacy profiles.

A `minVersion` field only makes sense when versions have a clearly published total order. For profile names without a linear ordering (such as `hmac-sha256-raw-v1` and `hmac-sha256-json-v1`), an explicit **set of allowed profiles** is usually safer than string comparison.

## 8. How version algorithm and key rotation work together

Key rotation changes secrets; algorithm migration may change the MAC, canonicalization, and data exchange format. They can be executed independently, but when coordinated they require explicit state management.

| Key/profile state | Client issues new signatures | Server verifies | Meaning |
| --- | --- | --- | --- |
| `ACTIVE` | Yes | Yes | Profile/key currently in active use |
| `VERIFY_ONLY` | Do not issue new signatures | Yes, during transition window | Allows valid in-flight legacy requests to complete |
| `DISABLED`/`REVOKED` | No | No | Key or profile is no longer accepted |

In **request authentication**, the client is the signer, so "verify only" is actually a server-side policy that **temporarily accepts** legacy credentials still within the window; the server cannot control whether the client continues generating new signatures. After the cutoff deadline, requests must be rejected.

Each profile should have an independent secret, a lookup-able key ID, and metadata such as owner/tenant, algorithm, activation/expiration dates, status, and revocability. When a key record is rotated, the server can verify both old and new key IDs **within the same profile** for a period, depending on policy. Never guess a profile by "trying all secrets and algorithms until one matches".

### Nonce sharing across multiple profiles

Suppose the same partner can sign requests with both v1 and v2. If the replay store only keys on `(profile, nonce)`, that partner could reuse the same nonce under the other profile. To ensure a nonce represents a fresh request according to system logic, consider keying replay by **(principal/tenant, nonce)** within the defined time and API scope; do not add version or key ID to the replay key by default. If the system requires separate namespaces, explicitly analyze the possibility of transaction duplication across profiles.

Anti-replay cannot stop a client with valid credentials from **intentionally sending a new request with a different nonce** to repeat an operation. For payments or state-changing operations, an **idempotency key**, authorization checks, and independent business validation are still required.

## 9. Controlled migration process

**Phase 1 — Preparation.** Finalize the v2 profile, test vectors, canonicalization rules, signature transport, key registry, error handling, and proxy/gateway compatibility. Ensure every instance in the cluster recognizes v2 before clients start sending it.

**Phase 2 — Dual verification.** The server temporarily accepts v1 and v2 **per client policy**, but each request is verified under only one version. Provision v2 keys/credentials and let clients adopt v2 in test environments and then in production by cohort.

**Phase 3 — Client migration.** Monitor authentication success rate, signature mismatches, clock skew, replay rejections, unknown versions, and the number of clients still sending v1. Perform canary rollouts per client/tenant and avoid switching everyone simultaneously during peak hours.

**Phase 4 — Cut off the old version.** Update each client's policy to v2-only, then disable v1 and revoke old keys as appropriate. Distinguish "no longer seeing v1 requests" from "the server genuinely rejects v1".

**Phase 5 — Cleanup.** Remove legacy-only compatibility logic and tests once conditions are met. Keep **negative tests** ensuring v1 remains rejected after cutoff and cannot be resurrected by a configuration change.

**Rollback:** If v1 acceptance must be restored after an incident, it must be a **controlled security policy change decision** with explicit client scope, expiration deadline, and monitoring. Never re-enable fallback in code simply upon seeing increased signature mismatches.

```mermaid
flowchart LR
    A["Finalize v2 and test vectors"] --> B["Deploy verifier supporting v2"]
    B --> C["Allow v1+v2 per client policy"]
    C --> D["Clients switch to signing v2"]
    D --> E["Measure errors and verify compatibility"]
    E --> F["Set client to v2-only"]
    F --> G["Revoke legacy keys / profiles"]
```

## 10. Pre-release testing matrix

| Scenario | Expected behavior |
| --- | --- |
| Properly signed v1 request, client still allowed v1 | HMAC step succeeds |
| Properly signed v2 request, client allowed v2 | HMAC step succeeds |
| Keep v2 signature but change header to v1 | Reject |
| Keep v1 signature but change header to v2 | Reject |
| Properly signed v1 but client is already v2-only | Reject per policy |
| Version header missing/duplicate/unknown | Reject, no fallback |
| Version casing differs from contract (`V2`) | Reject if contract is case-sensitive |
| Signature has invalid format or length | Reject, do not invoke business handler |
| Syntactically valid Key ID not belonging to version/client | Reject |
| Revoked legacy key even with valid signature | Reject |
| Method, URI/query, signed header, or body modified after signing | HMAC mismatch per contract |
| Timestamp expired or too far in the future | Reject due to time window; do not treat as HMAC mismatch evidence |
| Nonce reused across another key ID/profile of the same principal | Replay blocked if contract nonce namespace is shared |
| Request with valid signature lacking business permission | Authentication may succeed; authorization denies |
| Proxy rewrites URI/headers relevant to canonicalization | Consistent result matching finalized test vector |
| Mix of old/new clients during cluster rolling deploy | No node verifies with wrong profile or falls back automatically |
| Very large malformed request, many headers | Controlled rejection, avoiding 5xx/DoS |

When testing through Spring MVC `OncePerRequestFilter` or WebFlux `WebFilter`, verify that rejection logic sits in the proper filter chain, **creates no authenticated principal**, and does not invoke handlers causing side effects. Ideally, maintain an **independent test vector suite** containing: version, method, canonical URI, body bytes, timestamp, nonce, key ID, digest, canonical string, and expected signature. The same vectors must yield consistent results across client SDKs, gateway (if verifying), and backend.

For timestamps/nonces, avoid reusing a nonce previously sent by a positive test in a negative test, because replay rejection can mask an algorithm version check bug. Every request sent through the replay store should have a distinct nonce, and internal test hooks should observe the rejection reason code.

## 11. Scenario questions and exercises

**Scenario 1 — Changing algorithm without changing canonicalization.** The server already has profile v1 signing with HmacSHA256 and wants to add HmacSHA512. Design `v2` specifying the algorithm, signature encoding, tag length, key policy, and test vectors; explain why the version must still be signed in the canonical request.

**Scenario 2 — Changing canonicalization while keeping HmacSHA256.** The system adds the query string and `Content-Type` header to the signed portion. Even though the HMAC primitive does not change, the client and server are signing **two different kinds of messages**. Define a new profile specifying the canonical schema, proxy compatibility, and tests modifying the URI/headers after signing.

**Scenario 3 — Legacy client after cutoff.** A partner still sends v1 with a valid signature after being configured as v2-only. What must the server do? Analyze why a "valid v1 signature" cannot override policy and why a rollback must be approved like a security change.

**Hands-on exercise:** Extend `VersionedHmacTest` to change `keyId` while keeping the signature, attempt signing v1 with the v2 secret, and test an undeclared `v3` profile. Then add HTTP integration tests through a gateway checking duplicate `X-HMAC-Version`, invalid versions, clock skew, and reused nonces. Verify that all rejected requests cause no side effects, and distinguish **authentication** failures from **authorization** failures after a valid request.

A complete algorithm agility mechanism for HMAC goes beyond changing `HmacSHA256` to `HmacSHA512`. It requires **immutable profiles, version bound into the signature, scoped key registry, per-client allowlists, consistent anti-replay, and a verifiable legacy retirement path**. These allow changing algorithms and canonical requests over time while preserving authentication guarantees for every HTTP request.

# Algorithm Deprecation: Safely Retiring Hash and HMAC Algorithms

## 1. What Is Algorithm Deprecation?

**Algorithm deprecation** is the process of declaring a cryptographic algorithm or signing protocol version **no longer suitable for new deployments**, planning the migration of systems currently using it, and eventually stopping acceptance of it. In long-lived systems, this is not merely renaming an algorithm in source code: the algorithm may appear in keys, signature headers, canonical requests, API gateways, client SDKs, signature archives, or verification rules.

This lesson belongs to the **Hash algorithm** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module scope is **HTTP request authentication using HMAC with a shared secret and canonical request** containing method, URI, headers, or body per contract; practicing signature verification, replay protection with timestamp/nonce, key rotation, testing through proxies/gateways, and separating authentication from authorization. Within that scope, **Algorithm deprecation** focuses on selecting, monitoring, replacing, and sunsetting **hash/HMAC** algorithms in a controlled manner.

For example, a legacy system has clients sending:

```http
POST /v1/orders HTTP/1.1
X-Key-Id: merchant-legacy-01
X-Signature-Version: hmac-v1-sha1
X-Timestamp: 2026-11-28T02:05:00Z
X-Nonce: mH0M5c9vL3rT7pQ2
X-Signature: <HMAC-SHA1 in hex>
```

A new version should use a standardized signing contract and stronger algorithm, such as `HmacSHA256`. If the server continues accepting `hmac-v1-sha1` indefinitely, an outdated client or endpoint becomes a weak link; if the server drops the old version overnight without preparation, un-migrated clients lose API access. Thus, you must address **protocol security** and **deployment compatibility** together.

## 2. Distinguishing Deprecated, Disabled, Revoked, and Compromised

| State | Meaning | Operational action |
| --- | --- | --- |
| **Supported** | Version/algorithm permitted under current policy. | Accept subject to key scope, contract, and security controls. |
| **Deprecated** | No new credentials or clients may be issued using this algorithm; legacy version may be temporarily permitted. | Emit warnings, measure usage, schedule end-of-support. |
| **Sunset / disabled** | Server stops accepting signatures of that version. | Reject legacy-version requests; guide clients to upgrade. |
| **Key revoked** | A specific credential/key ID is no longer trusted. | Reject **all** signatures using that key even if the algorithm remains supported. |
| **Key compromised** | Secret is leaked or suspected leaked. | Emergency revocation/rotation, investigate and mitigate risk; do not wait for sunset. |

**Deprecation is an algorithm/protocol support policy**, whereas **rotation/revocation is a key lifecycle policy**. They are closely related but not interchangeable. A request whose MAC is validly computed with a revoked key must still be rejected. Conversely, rotating to a new key while continuing to pick the old algorithm does not complete an algorithm migration program.

### Why Are Algorithms Deprecated?

Common triggers include:

- New cryptanalysis reduces confidence in an algorithm or output size.
- Regulatory, compliance, or organizational security standards change.
- Infrastructure, SDKs, or libraries stop safely supporting an algorithm.
- Legacy signing contracts have **ambiguous canonicalization**, omit method/URI/body, lack replay protection, or let clients pick algorithms arbitrarily.
- Key sizes, truncated MAC lengths, or shared-secret distribution methods no longer fit the threat model.

Not every sunset stems from observing an active real-world exploit. Algorithms can be retired proactively before becoming an acute risk, especially for API protocols expected to live for years.

## 3. SHA-1, MD5, SHA-256, and Common Misconceptions

An HMAC system may use one **hash function** inside HMAC and another **hash function** to compute the HTTP body digest. Evaluate **both**:

```text
bodyHash       = SHA-256(bodyBytes)
canonicalBytes = UTF-8(method + URI + selectedHeaders + bodyHash + ...)
requestMac     = HMAC-SHA256(sharedSecret, canonicalBytes)
```

In this example, `SHA-256` on the first line is an **unkeyed hash**; `HMAC-SHA256` on the last line is a **keyed MAC**. Changing either algorithm changes the signing contract and must be deployed in sync by both client and server.

| Algorithm | Assessment for new HMAC request systems | Key nuance to understand |
| --- | --- | --- |
| **MD5** / `HmacMD5` | Avoid in new designs; schedule legacy removal per policy. | Collision attacks on **unkeyed MD5** do not automatically mean attackers can forge every `HmacMD5`; still a legacy choice hard to justify for new APIs. |
| **SHA-1** / `HmacSHA1` | Do not select for new HTTP HMAC protocols; move to HMAC-SHA-256 or an organizationally approved algorithm. | Practical collisions on **unkeyed SHA-1** do not directly enable forging HMAC-SHA1 with an uncompromised secret; sunset decisions also reflect long-term safety and policy. |
| **SHA-256** / `HmacSHA256` | Standard, practical choice for modern HMAC request authentication. | Full MAC is **32 bytes**; still requires strong secrets, accurate canonical input, and replay protection. |
| **SHA-512** / `HmacSHA512` | Viable if protocol, provider, and policy agree. | Full MAC is **64 bytes**; not automatically safer in every setup since key/contract issues still apply. |
| **SHA-3** / HMAC-SHA3 variants | Viable based on environment requirements and synchronized support. | Provider availability and exact JCA naming must be verified; never assume all clients support it. |

**Core point:** the impact of hash *collisions* on a plain hash and the feasibility of *MAC forgery* against HMAC are **two different security models**. Therefore, do not naively conclude "SHA-1 has collisions so every HMAC-SHA1 is already forgeable"—nor use that distinction as an excuse to keep HMAC-SHA1 indefinitely.

When setting formal policy, consult regulatory mandates, organizational cryptographic standards, current specification versions, and platform support timelines. Foundational references include **RFC 2104** (HMAC), **RFC 4231** (HMAC-SHA test vectors), **NIST SP 800-131A** (algorithm/key-length transitions), and deployed JCA provider docs. Never apply a blanket ban across every primitive based solely on a hash family name.

### MAC Length and Truncation

`HmacSHA256` normally outputs **256 bits (32 bytes)**. Some protocols permit truncating the MAC to 128 bits or another length. If done, **the length must be fixed as part of the signing contract**, never lowered at the caller's whim. Shorter MACs raise random-guessing forgery odds, particularly if the server allows many attempts; evaluation must consider verification volume, rate limits, and system security requirements.

Prefer the **full 32-byte HMAC-SHA256** for new APIs unless format constraints demand truncation. When migrating off a legacy protocol with a truncated MAC, change both expected length and encoding; never compare just the leading prefix of a new MAC against a client-supplied length.

## 4. Why "Fallback" Is a Source of Downgrade Attacks

A **downgrade attack** occurs when an attacker causes parties to use a weaker mechanism or accept lower security assurances than intended. A common anti-pattern:

```text
if (verifyWithSha256(request)) {
    accept();
} else if (verifyWithSha1(request)) {
    accept(); // silent fallback
}
```

This design flaw makes the server **automatically try the legacy algorithm** whenever a newer signature fails, regardless of whether that credential or client is permitted to sign under the old version. It is also hard to monitor because the server lacks clear rules on which version a request must follow.

A safer model:

1. The server maintains a **configured list of signing versions**; each version pins MAC algorithm, digest, canonicalization, and encoding.
2. Credentials are bound to their allowed version set and an end-of-support date; clients **cannot use headers to widen that set**.
3. Requests declare exactly **one** valid version; version/algorithm must be bound into the signed content (or protocol version derived from trusted context).
4. The server verifies **once under the determined version**; on mismatch, reject—**never try another algorithm**.
5. Past the sunset date, remove the version from the allowlist; **never fall back** simply because a legacy client breaks.

Merely signing the string `alg=HmacSHA256` **is not enough** against downgrade if the server still lets clients choose `HmacSHA1` freely. **Enforce version policies per credential/route and enforce sunset dates.** Legacy versions may stay allowed for a specific legacy key group during transition, while new keys are locked strictly to the new version.

## 5. Designing Distinct, Unambiguous Signing Versions

Suppose a service migrates from `hmac-v1-sha1` to `hmac-v2-sha256`. Treat these as **two versioned signing protocols**, not just swapping the string in `Mac.getInstance()`.

Example request in the new version:

```http
POST /v1/payments?currency=VND HTTP/1.1
Host: api.payments.example.test
Content-Type: application/json
X-Key-Id: merchant-v2-2026-11
X-Signature-Version: hmac-v2-sha256
X-Timestamp: 2026-11-28T02:05:00Z
X-Nonce: dvUQzA22XNt4R4e-Pn0EHw
X-Signature: <64 lowercase hex characters>

{"account":"A123","amount":100000}
```

Illustrative version 2 contract:

```text
HMAC-REQUEST-V2-HMAC-SHA256
POST
https://api.payments.example.test
/v1/payments?currency=VND
content-type:application/json
x-key-id:merchant-v2-2026-11
x-signature-version:hmac-v2-sha256
x-timestamp:2026-11-28T02:05:00Z
x-nonce:dvUQzA22XNt4R4e-Pn0EHw
<64 lowercase hex characters of SHA-256(bodyBytes)>
```

This is an **illustrative contract**, not a universal standard for every API. The first line pins version and algorithm, lines are joined by **LF (`0A`)**, UTF-8 encoded, **no trailing LF**, and canonical header names are lowercase. The body digest line contains a descriptive placeholder—do not include literal `<`/`>` in the signature. `bodyBytes` must match the actual payload bytes processed by the handler.

**Necessary constraints:**

| Component | Version 2 rule |
| --- | --- |
| `X-Signature-Version` | Exactly one value `hmac-v2-sha256`, included in canonical data; disallow `alg=none` or arbitrary variants. |
| MAC algorithm | Fixed `HmacSHA256`, selected server-side solely from the version. |
| Body digest | `SHA-256` over **actually received body bytes**; never trust a client-supplied digest. |
| Signature encoding | Lowercase hex, **exact 64 characters** for full 32-byte MAC. |
| Method, audience, URI | Uppercase method, service authority, and raw path/query signed; server checks audience against actual route. |
| Signed headers | `Content-Type`, key ID, version, timestamp, and nonce in this example; reject duplicate signed headers or CR/LF. |
| Key ID | Look up secret along with status, service/tenant scope, and permitted versions in trusted key store. |
| Timestamp/nonce | Must be signed **and** checked for freshness and uniqueness to stop replay. |

If the old protocol used a different signing layout, digest, or byte encoding, the v1 verifier must preserve **the exact old contract** during migration. Do not build a single "shared canonicalizer" hoping old signatures remain intact after changing fields; changing format is a protocol change.

### Domain Separation and Key Separation

The `HMAC-REQUEST-V2-HMAC-SHA256` prefix provides **domain separation** for signed payloads so identical field sets cannot be confused across contracts using different prefixes. However, prefixes/versions **do not replace key management**. When migrating, issue **new key IDs and shared secrets** for v2 and restrict new credentials to v2 only. Isolate keys across environments, services, or tenants to prevent cross-scope signature reuse.

When a request specifies `hmac-v2-sha256` but the key ID permits only `hmac-v1-sha1`, the server must **reject**. Once v1 is sunset, v1 requests—even with mathematically valid MACs and previously valid keys—must be **rejected**.

## 6. Java 17+ Example: Policy-Driven Algorithm Selection and Single-Version Verification

The example below illustrates **policy-driven deprecation via per-credential allowlists**. To show compatibility handling, it defines two versions and two algorithms: `HmacSHA1` (legacy) and `HmacSHA256` (new). **Do not pick HmacSHA1 for new protocols**; enable legacy only while un-migrated clients remain and with a firm sunset date. For simplicity, both versions in the demo share one **illustrative canonical schema** with distinct version prefixes; live systems must implement **each version's actual schema** without altering legacy formats.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.HexFormat;
import java.util.Set;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacDeprecationDemo {
    private static final HexFormat HEX = HexFormat.of();
    private static final Duration SKEW = Duration.ofMinutes(5);
    private static final Duration NONCE_TTL = Duration.ofMinutes(11);

    enum Version {
        V1("hmac-v1-sha1", "HmacSHA1", "HMAC-REQUEST-V1-HMAC-SHA1", 20),
        V2("hmac-v2-sha256", "HmacSHA256",
                "HMAC-REQUEST-V2-HMAC-SHA256", 32);

        final String wireName;
        final String macAlgorithm;
        final String canonicalPrefix;
        final int macBytes;

        Version(String wireName, String macAlgorithm,
                String canonicalPrefix, int macBytes) {
            this.wireName = wireName;
            this.macAlgorithm = macAlgorithm;
            this.canonicalPrefix = canonicalPrefix;
            this.macBytes = macBytes;
        }

        static Version parse(String wire) {
            for (Version v : values()) {
                if (v.wireName.equals(wire)) return v;
            }
            return null; // Never fall back automatically
        }
    }

    record Request(
            String version, String method, String origin, String rawTarget,
            String contentType, String keyId, String timestamp, String nonce,
            byte[] body, String signatureHex) {}

    record Credential(
            byte[] secret, boolean active, Set<Version> allowedVersions) {}

    interface CredentialStore {
        Credential find(String keyId);
    }

    interface NonceStore {
        // Implement via atomic insert-if-absent in a shared store.
        boolean claim(String keyId, String nonce, Duration ttl);
    }

    static byte[] canonicalBytes(Request r, Version version)
            throws GeneralSecurityException {
        String bodyHash = HEX.formatHex(
                MessageDigest.getInstance("SHA-256").digest(r.body()));
        // Prefix and version header bind the schema to a specific algorithm.
        String message = String.join("\n",
                version.canonicalPrefix,
                r.method(),
                r.origin(),
                r.rawTarget(),
                "content-type:" + r.contentType(),
                "x-key-id:" + r.keyId(),
                "x-signature-version:" + r.version(),
                "x-timestamp:" + r.timestamp(),
                "x-nonce:" + r.nonce(),
                bodyHash);
        return message.getBytes(StandardCharsets.UTF_8);
    }

    static byte[] mac(byte[] secret, Version version, byte[] message)
            throws GeneralSecurityException {
        Mac instance = Mac.getInstance(version.macAlgorithm);
        instance.init(new SecretKeySpec(secret, version.macAlgorithm));
        return instance.doFinal(message);
    }

    static boolean verify(
            Request r, CredentialStore credentials,
            NonceStore nonces, Clock clock)
            throws GeneralSecurityException {
        if (r == null || r.version() == null || r.method() == null
                || r.origin() == null || r.rawTarget() == null
                || r.contentType() == null || r.keyId() == null
                || r.timestamp() == null || r.nonce() == null
                || r.body() == null || r.signatureHex() == null) return false;

        Version version = Version.parse(r.version());
        if (version == null) return false;

        // Example assumes a single known service/route and single-valued headers.
        // Production HTTP adapter must block duplicate headers, CR/LF, and oversized bodies.
        if (!"POST".equals(r.method())
                || !"https://api.payments.example.test".equals(r.origin())
                || !r.rawTarget().matches("/[A-Za-z0-9/_.~%-]+(?:\\?[A-Za-z0-9=&_.~%-]*)?")
                || !"application/json".equals(r.contentType())
                || !r.keyId().matches("[A-Za-z0-9._-]{1,128}")
                || !r.nonce().matches("[A-Za-z0-9_-]{16,128}")
                || !r.signatureHex().matches(
                        "[0-9a-f]{" + (version.macBytes * 2) + "}")) {
            return false;
        }

        Instant sent;
        try {
            sent = Instant.parse(r.timestamp());
        } catch (DateTimeParseException ex) {
            return false;
        }
        if (sent.getNano() != 0
                || !sent.toString().equals(r.timestamp())
                || Duration.between(clock.instant(), sent)
                        .abs().compareTo(SKEW) > 0) {
            return false;
        }

        Credential credential = credentials.find(r.keyId());
        if (credential == null || !credential.active()
                || credential.secret() == null
                || credential.secret().length == 0
                || credential.allowedVersions() == null
                || !credential.allowedVersions().contains(version)) {
            return false; // A v2 key cannot opt into a legacy version.
        }

        byte[] expected = mac(
                credential.secret(), version, canonicalBytes(r, version));
        byte[] received = HEX.parseHex(r.signatureHex());
        if (!MessageDigest.isEqual(expected, received)) {
            return false; // Never retry with another algorithm.
        }

        // Claim nonce only after MAC passes; authorization must still follow.
        return nonces.claim(r.keyId(), r.nonce(), NONCE_TTL);
    }
}
```

**Explanation of example boundaries:**

- `Version.parse` accepts only two pre-declared values; **never** pass a caller-supplied algorithm name straight into `Mac.getInstance`.
- `allowedVersions` is a **server-side** policy. New credentials can be configured with `Set.of(Version.V2)`; migrating legacy credentials can use `Set.of(Version.V1, Version.V2)` only when truly needed. Upon sunsetting v1, remove `V1` from policies or delete support for that version.
- The demo verifies **exactly one algorithm**. On failure it returns `false`, avoiding "try SHA-256, and if it fails try SHA-1."
- `canonicalBytes` and URI checks only illustrate message framing; a **production adapter** must enforce valid percent-encoding, duplicate query rules, HTTP parser ambiguity protections, body limits, duplicate signed-header rejection, and ensure the router processes **the exact verified request**.
- The demo uses SHA-256 for body digests in both versions to avoid adding another variable. **Real legacy versions may differ** and must keep their original contract during transition.
- `verify` checks timestamp and nonce, yet does not perform **authorization**. The nonce store must use an atomic insert-if-absent shared across instances; on store failure, fail closed. `credentials.find` must also verify key scope/tenant/route from a trusted source.

This snippet serves as a foundation for an actual HTTP adapter, not complete production middleware. Never treat a valid MAC as proof a client holds arbitrary API permissions.

## 7. Phased Migration Process

There is no single switch to swap every HMAC version at once. A practical plan coordinates server, client SDKs, API gateways, key stores, and operations.

| Phase | Required work | Exit criteria |
| --- | --- | --- |
| **0. Inventory** | List active APIs/tenants/clients, key IDs, MAC algorithms, body hashes, canonical schemas, tag lengths, gateways, and Java libraries. | Exact visibility into remaining legacy paths. |
| **1. Define v2** | Publish HMAC-SHA256 contract, encoding, key scope, replay policy, version, and v1 sunset date. | Shared golden fixtures across client/server/gateway. |
| **2. Deploy verifier** | Enable v2 alongside a scoped v1 allowlist on the server; pin policy per credential with no fallback. | Valid v2 and permitted v1 requests pass end-to-end tests. |
| **3. Provision keys** | Issue new shared secrets and key IDs dedicated to v2; distribute securely without logging. | Pilot clients sign with v2 successfully in test environments. |
| **4. Migrate clients** | Update SDKs, enable v2 in cohorts, monitor `signature_version` and verification failure rates. | v1 traffic drops without disrupting critical workloads. |
| **5. Sunset legacy** | Block keys/routes still on v1, revoke legacy keys, and remove v1 from allowlists on the announced date. | Zero v1 requests accepted; alerts raised for un-migrated clients. |
| **6. Cleanup** | Remove v1 execution code, config, and active paths from production builds; keep archived test fixtures if needed for audits. | Legacy mechanisms cannot silently return on rollback. |

### Safe Multi-Node Rollout

In distributed deployments, some backends may accept v2 before other nodes update. Establish a **consistent deployment policy** before releasing v2 SDKs/clients. Similarly, proxies can alter URIs/headers and break v2 signatures even when HMAC-SHA256 itself is correct. Test both **direct integration** and **live paths through load balancers/gateways**, covering HTTP/1.1 and HTTP/2 if supported.

Never let a client automatically "fall back to v1" upon receiving `401`, timeouts, or network errors—those signals can be attacker-induced or unrelated to algorithms. A client may only use v1 under an **explicitly controlled transition configuration** tied to a valid credential and active window, never by probing algorithms until accepted.

### Tracking Adoption Without Leaking Secrets

Record metrics by `signature_version`, error category, redacted/hashed key ID or aggregate identifier, route, environment, and client SDK version. Never log shared secrets, full raw signatures, or sensitive payloads. Useful metrics include:

- Share of v1 vs. v2 requests by **day, route, tenant, and SDK**.
- Counts of "unsupported version," "invalid signature," "expired timestamp," "duplicate nonce," and "revoked key" internally; external responses can return generic auth errors.
- Clients that have not yet emitted v2 traffic, key expirations, and sunset countdowns.
- Mismatches across instances, gateways, or libraries following deployments.

Rollbacks should only revert to a **deployment still enforcing approved security policy**. A rollback must never silently re-enable HMAC-SHA1 for new credentials or bypass replay checks.

## 8. Separating Algorithm Migration from Key Rotation and Replay Protection

Manage these three concerns separately:

1. **Algorithm migration:** switching `HmacSHA1` → `HmacSHA256`, MAC formatting, canonical contract, and version acceptance policy.
2. **Key rotation:** rotating shared secrets and key IDs; replacing old secrets on schedule while linking each key to active/revoked status, tenant/service scope, and allowed versions.
3. **Replay protection:** timestamp and nonce must be **signed fields** in the canonical request, while the server enforces time windows and atomic nonce storage with an adequate TTL.

A completely valid HMAC-SHA256 request can still be replayed if the server skips timestamp/nonce checks. Likewise, a v2 request can still be **unauthorized** if the caller lacks resource authorization. Upgrading the algorithm does not solve either issue.

If a v1 key is compromised, **revoke that key immediately** and issue a new one; never rely on upgrading the algorithm while reusing **the same leaked secret**. If a system temporarily allows two versions under the same secret during transition, evaluate acceptance scope and cross-domain confusion risks; strongly prefer independent secrets to limit cross-version blast radius.

## 9. Testing Deprecation and Anti-Downgrade

For integration testing, build golden fixtures specifying `algorithm/version`, key ID, test secret bytes, canonical request bytes, body bytes, expected signature bytes, and expected verdict. Cover both supported and sunset versions; never put production secrets in fixtures.

| Scenario | Expected outcome |
| --- | --- |
| v2 key, `hmac-v2-sha256` request, valid canonical data, valid timestamp, fresh nonce. | **Accept** after authorization check. |
| v2 key, yet request declares `hmac-v1-sha1`. | **Reject** immediately because key policy forbids v1. |
| Legacy key granted temporary v1 permission, valid HMAC-SHA1, before sunset date. | May **accept** during transition if all other checks pass. |
| Same legacy request after removing v1 from allowlist. | **Reject**, even though HMAC-SHA1 computes accurately. |
| Request declares `alg=none`, `HmacMD5`, or unknown version. | **Reject**; never attempt caller-specified algorithms. |
| Invalid v2 signature, even if HMAC-SHA1 happens to match something. | **Reject**: never fall back to v1. |
| Alter `X-Signature-Version`, key ID, method, or raw URI while keeping signature. | **Reject** due to canonical byte change or key policy mismatch. |
| v2 MAC truncated to 8 or 16 bytes and sent. | **Reject** under contract requiring full 32 bytes (64 hex chars). |
| Alter body byte, reorder query params, or change `Content-Type`. | Recomputed MAC differs; old signature fails. |
| Gateway rewrites path, percent-encoding, headers, or decompresses body before verify. | Mismatch detected; align verification/canonicalization per contract without disabling verification. |
| Valid HMAC-SHA256 request with out-of-window timestamp or duplicate nonce. | Replay protection **rejects**. |
| Valid HMAC-SHA256 request with revoked key, wrong tenant/route, or missing permission. | **Reject** via key scope/authorization. |
| Rolling deploy: one node knows only v1 while another knows v2. | Tests detect inconsistency; finish server rollout before cutting clients over. |
| Secret manager or nonce store outage. | **Fail closed**; never allow requests due to "infrastructure failure." |

### Hands-On Exercise

Suppose a system has two clients:

```text
client-old:  keyId=old-17, allowedVersions={V1}, sunset=2027-01-31
client-new:  keyId=new-42, allowedVersions={V2}
```

Perform the following:

1. Sign two requests with the same body under v1 and v2 **using each version's exact contract**; compare canonical bytes, algorithm name, MAC length, and signature encoding.
2. Change the version header from v2 to v1 without re-signing; explain why the verifier must reject prior to or at verification.
3. Attempt sending a v1 signature using `new-42`; verify key policy prevents downgrade.
4. Migrate `old-17` to a new v2 key, perform key rotation, and verify nonce/replay protection still holds.
5. Simulate passing the v1 sunset date and verify `old-17` is rejected even if the signature previously matched.
6. Run golden fixtures through a URL-rewriting gateway to confirm discrepancies come from canonical inputs, not algorithm selection.

At each step, log **version, key scope, canonical bytes, computed MAC, replay result, and authorization result**. This cleanly isolates migration issues from cryptographic or business-logic errors.

## 10. Checklist for Safely Deprecating Algorithms

- [ ] Inventory active hash/HMAC algorithms, MAC lengths, canonical versions, and client SDKs.
- [ ] Select the current policy-approved algorithm; prefer HMAC-SHA256 with strong secrets for new request protocols.
- [ ] Distinguish unkeyed hash collision risk from practical HMAC security; neither equate them nor keep legacy indefinitely.
- [ ] Define signed protocol versions, fixed algorithm mappings, encoding, body hash, method/URI/headers, and clear audience.
- [ ] Eliminate arbitrary client-specified `algorithm` headers; enforce allowlist/version policies per key ID and route with no fallback after MAC mismatch.
- [ ] Issue new secrets and key IDs for new versions, with rotation/sunset/revocation deadlines and tenant/service scopes.
- [ ] Keep timestamp/nonce inside canonical data and stop replay using an atomic shared nonce store.
- [ ] Compare MACs as bytes using a safe function, reject malformed lengths/formats, and fail closed on errors.
- [ ] Test client/server/gateway with golden fixtures, downgrade attempts, version sunset, proxy rewrites, and rolling deploys.
- [ ] Announce sunset dates, track adoption, assist client upgrades, and finally delete executable legacy code paths.
- [ ] Always enforce authorization after HMAC authentication; TLS remains mandatory for server authentication and transport confidentiality.

**Key takeaway:** *Algorithm deprecation* is a **controlled change to both the signing protocol and acceptance policy**, not a one-line swap from `HmacSHA1` to `HmacSHA256` in Java. A safe transition requires explicit versions, proper key scoping, consistent canonical bytes, bounded compatibility windows, anti-downgrade controls, replay protection, and enforced sunset dates.

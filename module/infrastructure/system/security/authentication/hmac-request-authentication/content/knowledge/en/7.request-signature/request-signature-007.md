# Signature Version in HMAC HTTP Request Authentication

## 1. Why Does a Request Signature Need a Version?

In an HMAC request authentication system, the **signature version** identifies **a specific signing contract**: the MAC algorithm, canonical request structure, signed HTTP components, encoding, signature format, and verification rules. Both parties produce matching signatures only when using **the exact same version** and the exact same input data.

The **Signature version** lesson belongs to the **Request signature** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module focuses on designing HTTP request authentication with a **shared secret** and a canonical request covering **method, URI, headers, or body** per contract; learners must also verify signatures, prevent replay with timestamp/nonce, manage key rotation, test proxies/gateways, and distinguish authentication from authorization.

Suppose the first version of an API signs:

```text
HMAC-SHA256(secret, UTF8(method + "\n" + path + "\n" + bodyHash))
```

Later, the API wants to also bind `Content-Type`, `Host`/audience, timestamp, and nonce. The same HTTP request now produces **different message bytes**. If you silently change the code while keeping the same version name, un-updated clients will fail signature checks, the server will struggle to know which rules to verify against, and legacy versions may remain accepted unintentionally.

An explicit signature version enables:

- **Controlled compatibility:** client and server know which signing contract each request adheres to.
- **Protocol separation:** signatures created under one version are not mistaken for signatures of another version.
- **Downgrade resistance:** the server accepts only versions permitted by policy for the credential, service, and current time.
- **Safe migration:** release a new version, test concurrently over a bounded transition window, and retire the old version.
- **Troubleshooting:** signature mismatch errors can be tied to a specific version, canonicalizer, and test vector suite.

**Signature version is not self-authenticating proof.** Before verifying HMAC, a version-declaring header is still client-supplied data and can be spoofed. The server uses that value solely to **select an allowed rule** and verify the signature; never trust the declared version until it has been successfully bound into the MAC.

## 2. Distinguishing Signature Version from Other Version Types

| Term | Example | Meaning |
| --- | --- | --- |
| **Signature version** | `hmac-http-v2` | Specifies the **protocol for generating and verifying signatures**; may include canonical schema changes even when the MAC algorithm stays the same. |
| **MAC algorithm** | `HmacSHA256` | Algorithm taking secret and message bytes to produce a MAC; is **one part** of the signature version. |
| **Body digest algorithm** | `SHA-256(bodyBytes)` | Algorithm hashing the body to include its digest in the signed message; also part of the contract. |
| **Key ID** | `client-a-2026-11` | Identifies a credential/secret; can change during rotation **without changing signature version**. |
| **API version** | `/v1/transfers` or `/v2/transfers` | Business interface version; does not necessarily align with signature version. |
| **HTTP version** | HTTP/1.1, HTTP/2 | Transport protocol; two HTTP versions can yield the exact same canonical request when handled properly by the adapter. |
| **Credential policy version** | Internal dated policy | Governs which credentials may use which signing profiles; can change without altering signature format. |

For instance, a request sent to `/v1/transfers` over HTTP/2 can still use `hmac-http-v2` and key ID `client-a-2026-11`. Never infer signature version from the `v1` in an API path, nor tie signing version to a year inside a key ID.

**When should signature version be bumped?** Whenever a change affects **the signed message bytes or verification rules**: adding/removing fields, changing line order, delimiter, charset, URI/header normalization, body digest, MAC algorithm, signature length/encoding, or mandatory canonical rules. Rotating a secret under the same contract requires only **key rotation**. Swapping libraries while producing identical bytes does not require a new version.

## 3. Example Signing Protocol: HMAC-HTTP-V2

Consider a hypothetical transfer request:

```http
POST /v1/transfers?dryRun=false HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: client-a-2026-11
X-Signature-Version: hmac-http-v2
X-Timestamp: 2026-11-28T02:05:00Z
X-Nonce: X7yQnN9sTp5xM4zKd6bL2A
X-Signature: <64 lowercase hex characters>

{"from":"A100","to":"B200","amount":250000}
```

This is an **illustrative contract agreed upon by both sides**, not a universal format understood by default by every server or gateway. With `hmac-http-v2`, the client constructs the **canonical message**:

```text
HMAC-HTTP-REQUEST-V2
POST
https://api.example.test
/v1/transfers?dryRun=false
content-type:application/json
x-key-id:client-a-2026-11
x-signature-version:hmac-http-v2
x-timestamp:2026-11-28T02:05:00Z
x-nonce:X7yQnN9sTp5xM4zKd6bL2A
<SHA-256(bodyBytes) as 64 lowercase hex characters>
```

The last line in the diagram is a **placeholder**: the real message contains the 64 hex characters of the digest, **without** `<`/`>`. Signature computation algorithm:

```text
bodyDigest = lowercaseHex(SHA-256(bodyBytes))
message    = UTF8(canonicalMessageWithoutFinalNewline)
mac        = HMAC-SHA256(sharedSecret, message)
signature  = lowercaseHex(mac)       # 32-byte MAC => 64 hex chars
```

In the example contract, version 2 has mandatory rules:

1. **Fixed version and algorithm:** `hmac-http-v2` always maps to `HmacSHA256` with a full 32-byte MAC; body digest is always `SHA-256`; version name is **never free-form input** to `Mac.getInstance`.
2. **Fixed lines:** sign `HMAC-HTTP-REQUEST-V2`, method, origin, raw target, selected headers, and body digest in exact order. Use **UTF-8**, join lines with a single **LF** (`0A`), and append no trailing LF.
3. **Method and target:** method uppercase; raw target comprises raw path and raw query preserving agreed order/percent-encoding, without URL fragments. Never swap `%2F` for `/` or sort query parameters during verification.
4. **Origin/audience:** `https://api.example.test` is bound to the **trusted configured destination service**, not merely copied from client-sent `Host` or `X-Forwarded-Host`. If an API spans multiple hosts/ports, exact normalization must be defined.
5. **Signed headers:** `Content-Type`, `X-Key-Id`, `X-Signature-Version`, `X-Timestamp`, and `X-Nonce` must each have **exactly one value** in a defined format. Reject duplicate headers, CR/LF injection, and ambiguous values; never silently pick one of multiple values.
6. **Body:** the server **computes** `SHA-256` itself over the body bytes **actually received and actually processed by the application**. Never rely on a client-claimed body hash or canonical string. Even extra whitespace in JSON alters the digest when signing raw body bytes.
7. **Do not self-sign `X-Signature`:** the signature is the **output**, not an input component of the signed message; putting it in the message creates a circular dependency.

### Why include both a prefix and a signed version header?

`HMAC-HTTP-REQUEST-V2` acts as a **domain separator**, reducing the chance that a MAC from another protocol is misinterpreted under this schema. The `x-signature-version:hmac-http-v2` line directly binds the header used by the receiver to pick the verifier. These two rules complement one another; by themselves they are **insufficient against downgrade** if the server still allows any key to pick the old version freely. Server-side version acceptance policy is the decisive barrier.

In multi-version deployments, each profile needs **its own schema and test fixtures**. Never run `canonicalizeV2` to verify a v1 signature and hope it stays compatible. When upgrading from v1 to v2, specify the exact differences; for example, v1 omitted origin while v2 signs origin. Restrict the v1 verifier strictly to legacy credentials genuinely needing it during transition.

## 4. Version Selection Policy and Downgrade Prevention

A flawed implementation:

```java
if (verifyHmacSha256(request)) {
    accept();
} else if (verifyLegacy(request)) {
    accept();  // Fallback when new signature fails!
}
```

With this logic, the server can silently lower its security bar upon verification failure, even when the credential is disallowed from signing under the legacy contract. Similarly, `Mac.getInstance(request.getHeader("X-Algorithm"))` hands the client control over algorithm selection and undermines security policy enforcement.

The rules should be:

- **Accept only a single explicitly declared version**, registered in a fixed registry; no silent default to v1 when the header is missing.
- **Look up the credential by key ID from a trusted store**, verifying status, tenant/service/audience, and the `allowedVersions` set bound to that credential.
- **Select exactly one profile** for the valid version; the profile fixes canonical schema, MAC algorithm, body digest, MAC length, and encoding.
- **Reconstruct the canonical request** from the actually received HTTP request and compute the MAC **once under the chosen profile**. On mismatch, reject and **do not fall through** to other versions.
- **After the sunset date**, legacy versions must be blocked by policy on every node/gateway; no hidden fallback paths in SDKs or servers.

Policy example:

| Credential | Allowed versions | Notes |
| --- | --- | --- |
| `client-a-new` | `{hmac-http-v2}` | New credential; completely rejects v1. |
| `client-b-legacy` | `{hmac-http-v1, hmac-http-v2}` before cutoff | Permitted only during time-bounded migration. |
| `client-c-revoked` | None | Revoked key; rejected even if signature is valid. |

**An attacker changing `X-Signature-Version` from v2 to v1** alters the signed message if version is canonicalized as shown. When the server applies the corresponding profile, the old signature will fail to match. However, **a request validly signed under v1** would still pass if the server continues allowing v1: hence, **per-credential/route allowlists and sunset dates** are required, not merely signing the version field.

## 5. Java 17+: Fixed-Version Verifier Without Fallback

This example implements **only the `hmac-http-v2` profile**. It demonstrates version selection from a registry, credential policy checks, canonical request reconstruction, and calling JCA `Mac.doFinal`. A migrating system may add a separate v1 profile with its own canonicalizer **only when permitted by policy**; never fall back to v1 when v2 fails.

Assumptions keeping the code focused on the lesson: the HTTP adapter has already rejected duplicate signed headers and CR/LF, provided a **trusted raw request target**, and snapshotted body bytes unchanged before the handler runs. The demo accepts only one route `/v1/transfers?dryRun=false` and `Content-Type: application/json`; it is not general-purpose HTTP middleware.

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

public final class VersionedHmacRequestVerifier {
    private static final String VERSION = "hmac-http-v2";
    private static final String PREFIX = "HMAC-HTTP-REQUEST-V2";
    private static final String ALGORITHM = "HmacSHA256";
    private static final String EXPECTED_ORIGIN = "https://api.example.test";
    private static final Duration MAX_SKEW = Duration.ofMinutes(5);
    private static final Duration NONCE_TTL = Duration.ofMinutes(11);
    private static final HexFormat HEX = HexFormat.of();

    // Each field originates from a request already syntax-checked by the adapter.
    public record Request(
            String method, String origin, String rawTarget,
            String contentType, String keyId, String signatureVersion,
            String timestamp, String nonce, byte[] body, String signatureHex) {}

    // allowedVersions and scope are server-managed, never read from the request.
    public record Credential(
            byte[] secret, boolean active, String permittedOrigin,
            Set<String> allowedVersions) {}

    public interface Credentials {
        Credential findByKeyId(String keyId);
    }

    public interface Nonces {
        // Shared store; atomic insert-if-absent with real TTL.
        boolean claim(String keyId, String nonce, Duration ttl);
    }

    public static byte[] canonicalBytes(Request r)
            throws GeneralSecurityException {
        String digest = HEX.formatHex(
                MessageDigest.getInstance("SHA-256").digest(r.body()));
        String canonical = String.join("\n",
                PREFIX,
                r.method(),
                r.origin(),
                r.rawTarget(),
                "content-type:" + r.contentType(),
                "x-key-id:" + r.keyId(),
                "x-signature-version:" + r.signatureVersion(),
                "x-timestamp:" + r.timestamp(),
                "x-nonce:" + r.nonce(),
                digest);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] calculateMac(byte[] key, byte[] message)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance(ALGORITHM);
        mac.init(new SecretKeySpec(key, ALGORITHM));
        return mac.doFinal(message);
    }

    public static boolean verify(
            Request r, Credentials credentials, Nonces nonces, Clock clock)
            throws GeneralSecurityException {
        if (r == null || r.method() == null || r.origin() == null
                || r.rawTarget() == null || r.contentType() == null
                || r.keyId() == null || r.signatureVersion() == null
                || r.timestamp() == null || r.nonce() == null
                || r.body() == null || r.signatureHex() == null) {
            return false;
        }

        // v2 registry: unknown or missing version is rejected.
        if (!VERSION.equals(r.signatureVersion())
                || !"POST".equals(r.method())
                || !EXPECTED_ORIGIN.equals(r.origin())
                || !"/v1/transfers?dryRun=false".equals(r.rawTarget())
                || !"application/json".equals(r.contentType())
                || !r.keyId().matches("[A-Za-z0-9._-]{1,128}")
                || !r.nonce().matches("[A-Za-z0-9_-]{16,128}")
                || !r.signatureHex().matches("[0-9a-f]{64}")) {
            return false;
        }

        // Timestamp in UTC, accurate to the second; freshness check.
        Instant issuedAt;
        try {
            issuedAt = Instant.parse(r.timestamp());
        } catch (DateTimeParseException ex) {
            return false;
        }
        if (issuedAt.getNano() != 0
                || !issuedAt.toString().equals(r.timestamp())
                || Duration.between(clock.instant(), issuedAt)
                        .abs().compareTo(MAX_SKEW) > 0) {
            return false;
        }

        Credential credential = credentials.findByKeyId(r.keyId());
        if (credential == null || !credential.active()
                || credential.secret() == null || credential.secret().length == 0
                || !EXPECTED_ORIGIN.equals(credential.permittedOrigin())
                || credential.allowedVersions() == null
                || !credential.allowedVersions().contains(VERSION)) {
            return false;
        }

        // Same key and exact canonical bytes -> same 32-byte HMAC-SHA256.
        byte[] expected = calculateMac(credential.secret(), canonicalBytes(r));
        byte[] supplied = HEX.parseHex(r.signatureHex());
        if (!MessageDigest.isEqual(expected, supplied)) {
            return false; // Never retry under v1.
        }

        // Claim nonce only after MAC succeeds; authorization still follows.
        return nonces.claim(r.keyId(), r.nonce(), NONCE_TTL);
    }
}
```

The example can be paired with a client signing the canonical request under the exact same schema:

```java
// Client builds canonical bytes first, once actual outgoing body bytes are fixed.
// "r" has fields as above, with signatureHex not yet attached.
byte[] message = VersionedHmacRequestVerifier.canonicalBytes(r);
Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(clientSecret, "HmacSHA256"));
String signatureHex = HexFormat.of().formatHex(mac.doFinal(message));
// Send signatureHex in X-Signature along with X-Signature-Version.
```

**Limitations to understand properly:** `canonicalBytes(r)` in the demo is a message-building primitive assuming validated inputs and an exact body snapshot. Never accept `r.origin()` from an untrusted header while skipping route validation; the demo permits only `EXPECTED_ORIGIN`, while multi-origin systems must map via trusted gateway/server routing policy. The HTTP parser must block request smuggling, duplicate headers, path ambiguity, oversized bodies, and guarantee the handler consumes **the exact verified data**.

The sample code also does not return HTTP status codes, handle key store/nonce store exceptions, or decide business permissions. When the key store, JCA provider, or nonce store fails, requests must **fail closed**. After `verify` succeeds, the application must still enforce **authorization** by client identity, action, and resource.

### Why not take the algorithm directly from a header?

```java
// DO NOT DO THIS: lets caller dictate algorithm and signature strength
Mac mac = Mac.getInstance(requestAlgorithmHeader);
```

`requestAlgorithmHeader` is unauthenticated data. With a versioned profile design, the application accepts only a **registered version** and maps it to the **server-defined** algorithm and canonical schema. When a version is sunset, remove it from the allowlist/registry on schedule; never add a fallback to "rescue" requests with bad signatures.

## 6. Server-Side Verification Workflow

Key steps must run consistently:

```mermaid
flowchart TD
    A["HTTP request arrives at verifier"] --> B["Validate parser/headers/body/route"]
    B --> C{"Signature-Version valid?"}
    C -->|No| R["Reject"]
    C -->|Yes| D["Look up key ID and credential policy"]
    D --> E{"Key active, version/audience allowed?"}
    E -->|No| R
    E -->|Yes| F["Select single canonicalizer + algorithm"]
    F --> G["Recompute body digest and canonical bytes"]
    G --> H["HMAC + safe MAC comparison"]
    H --> I{"MAC matches?"}
    I -->|No| R
    I -->|Yes| J["Check timestamp + atomic nonce"]
    J --> K{"Fresh and unused?"}
    K -->|No| R
    K -->|Yes| L["Authorization + process verified request"]
```

**Check ordering may vary for implementation optimization**, yet invariants must hold: one version selects **one** verifier per policy; signature, timestamp, and nonce are all bound into the message; no business processing occurs before HMAC, replay, and authorization succeed. Key ID lookup queries based on unauthenticated input, so apply rate limiting, resource controls, and error responses that do not leak credential existence.

### Difference between a valid signature and a valid replay

An `hmac-http-v2` request preserving method, URI, body, timestamp, nonce, and MAC can be re-sent with the HMAC still valid. Therefore:

- Timestamp **must reside inside canonical bytes** and be checked against a time window, e.g., ±5 minutes on the server clock.
- Nonce **must reside inside canonical bytes**, and be claimed via an **atomic insert-if-absent** operation on shared storage, with TTL covering the request's validity duration.
- If a request is validly signed yet its nonce was already used, the server must **reject** it. If an attacker relays the exact request **before** the original arrives, the nonce store typically only catches **the second arrival**; TLS and server identity verification remain essential to reduce interception/relay risk.
- An idempotency key for actions like transfers is a **separate business control**; if used, sign the idempotency key or bind it equivalently.

## 7. Migration, Key Rotation, and Sunset Schedule

A standard migration spans multiple phases:

| Phase | Actions | Exit criteria for next phase |
| --- | --- | --- |
| **Inventory** | Catalog signature versions, canonical schemas, algorithms, key IDs, client SDKs, endpoints, and legacy traffic volume. | Full visibility into remaining legacy usage. |
| **Publish contract** | Publish new profile and golden test vectors, time/nonce policy, header/signature format, and sunset milestones. | Client and verifier produce identical bytes on frozen fixtures. |
| **Server rollout** | Deploy new verifier across all nodes/gateways; keep legacy only for allowlisted credentials. | Consistent support and monitoring across the cluster. |
| **Issue credentials** | Provision new key IDs + shared secrets for the new profile; isolate scope by environment, service, and tenant. | New keys accept only the target version. |
| **Client migration** | Upgrade SDKs and shift traffic incrementally; monitor canonicalization, key, and replay errors. | Legacy traffic drops to approved threshold. |
| **Sunset** | Past cutoff, remove legacy from policy/registry and revoke old keys per policy. | Legacy requests rejected on every node. |
| **Cleanup** | Remove unused fallback/compatibility paths; archive historical fixtures if needed for audit. | Rollbacks cannot accidentally re-enable old versions. |

**Version and key rotation are two independent axes.** You can rotate from `client-a-2026-11` to `client-a-2027-01` while keeping `hmac-http-v2`. Conversely, upgrading from v1 to v2 is often a good time to issue new credentials, though clear version policy and key scope remain paramount. If a shared secret is compromised, **revoke/rotate immediately** without waiting for a signature version change.

During a migration where **two versions are temporarily accepted**, the server must never "try all keys and versions." It looks up the exact key ID, validates allowed versions, and applies solely the designated profile. New credentials should allow only `{v2}`; legacy credentials may retain `{v1, v2}` with explicit deadlines and scope.

### SDK and gateway compatibility

Merely upgrading a Java library does not necessarily break compatibility, yet changing URI/header normalization or JSON serialization alters **canonical bytes**. Gateways may add path prefixes, decode `%2F`, sort queries, rewrite `Host`, or decompress bodies. Therefore:

- Maintain **golden fixtures** across different SDKs/languages, not just two functions inside one library.
- Run end-to-end tests through the exact ingress/gateway/load balancer used in production.
- Document whether the verifier runs **before or after** rewrites; bind the verified request to the data the handler executes.
- Never trust caller-sent `X-Forwarded-Host`; the gateway must strip untrusted headers and provide authenticated routing metadata.
- If HTTP normalization changes and signing outputs differ, treat it as a **versioned contract change**, not just a technical bug fix.

## 8. Critical Signature Version Test Cases

A fixture suite should store **version, key ID, test shared secret, UTF-8 canonical message, body bytes, and expected MAC hex**. Add negative tests for every component:

| Test | Expected result |
| --- | --- |
| v2, key allows only v2, valid request/body, valid timestamp, fresh nonce. | HMAC passes and proceeds to authorization. |
| Missing `X-Signature-Version`, two version headers, or unknown version. | Parser/verifier rejects; no default to v1. |
| Valid v2 signature yet `X-Signature-Version` header swapped to v1. | Old signature fails or blocked by key policy. |
| Cryptographically valid v1 signature yet key allows only v2. | **Rejected**, no downgrade. |
| Mismatched v2 signature with legacy code path present. | **Rejected**, do not retry v1 after v2 fails. |
| Change `X-Key-Id` while keeping MAC. | Signature no longer matches, or credential/scope mismatch. |
| Alter method, URI, query order, origin, signed header, or one body byte. | Old signature rejected per canonical v2. |
| HTTP/2 and HTTP/1.1 same logical request where adapter outputs contract raw target. | Yield identical canonical bytes and MAC. |
| Gateway rewrites path/query/header/body after client signs. | Detect mismatch and fix canonical/verify boundary; do not stop signing critical fields. |
| Client uses uppercase hex, Base64, or truncated MAC when contract expects 64 lowercase hex. | Rejected for invalid encoding/length. |
| Timestamp/nonce altered keeping MAC; expired timestamp; duplicate nonce. | Rejected by MAC or anti-replay. |
| Revoked old key, or v1 version past sunset date. | Rejected even though HMAC computes cleanly. |
| MAC valid yet client lacks permission to transfer funds. | Authorization denies. |
| Secret manager or nonce store failure. | Fail closed; do not let request proceed. |

### Hands-on exercises

1. Build two canonical messages for the same request with prefixes `HMAC-HTTP-REQUEST-V1` and `HMAC-HTTP-REQUEST-V2`; compare bytes and MACs. Explain why changing the prefix changes the signed message.
2. Create a validly signed v2 request, then alter only the version header to `hmac-http-v1` without re-signing. Observe which step in the verifier blocks the request.
3. Simulate credential `old-key` allowed to use v1 only until a cutoff time; past sunset, verify that an HMAC-valid v1 request is rejected by policy.
4. Create credential `new-key` allowing only v2; ensure it cannot fall back to v1 when a v2 signature fails or the backend hits a transient error.
5. Run the same fixture through the Java client and an API gateway that rewrites queries; compare canonical bytes before and after the gateway.
6. Send the same request with a valid MAC twice to observe how **signature verification** and **replay detection** produce two different outcomes.

## 9. Design Checklist

- [ ] Signature version has an explicit name, a fixed registry, and a **complete** signing contract document, not merely an algorithm name.
- [ ] Each profile locks MAC algorithm, body digest, canonical fields/order, UTF-8/delimiter, MAC length, and signature encoding.
- [ ] Version is placed in the **canonical message** and/or domain separator unambiguously; missing or duplicate version headers are rejected.
- [ ] Server checks **allowed versions by credential, route/audience, key state, and sunset date** before computing MAC.
- [ ] Never accept arbitrary algorithms from the client, never fall back on signature mismatch, and never silently default to a legacy version.
- [ ] Client and server sign the exact raw method/URI/headers/body consumed by the application; test across gateways and HTTP versions.
- [ ] Timestamp/nonce are signed and validated for freshness/replay via a shared nonce store with atomic operations.
- [ ] Key rotation/revocation and version migration have separate policies enforced consistently across nodes; secrets are never logged.
- [ ] A valid signature authenticates only credential and integrity; follow up with authorization, idempotency, and TLS server authentication.
- [ ] Maintain golden fixtures per version plus negative tests for downgrade, encoding, proxy rewrites, and sunset.

**Key takeaway:** *Signature version* identifies **the entire HTTP request signing contract**. In HMAC authentication, version must be bound both into the signed data and into **server-side allow policies**; each request is verified against exactly one deterministic profile. That enables planned upgrades to canonical requests, algorithms, or signature representations while preventing downgrades, managing keys cleanly, and controlling replay, proxies/gateways, and access rights.

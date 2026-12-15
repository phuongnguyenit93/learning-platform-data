# Crypto Policy for Hash Algorithms and HMAC HTTP Request Authentication

Within the **Hash algorithm** chapter, a **crypto policy** is a verifiable set of rules governing **which algorithms are allowed, which keys are accepted, what data must be signed, how MAC outputs are represented, and under what conditions a request is rejected**. For HMAC HTTP request authentication, crypto policy is part of the contract between client, server, and operations; calling `Mac.getInstance("HmacSHA256")` alone does not create a secure authentication protocol.

This lesson belongs to the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module: designing HTTP request authentication with a **shared secret** and **canonical request** covering HTTP method, URI, headers, or body per signing contract; practicing signature verification, timestamp/nonce replay protection, key rotation, proxy/gateway testing, and separating authentication from authorization. This lesson focuses on **how to establish, enforce, and verify crypto policy** across those activities.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish cryptographic policies at the **protocol/application**, **credential**, and **JDK/JCA/provider** levels.
2. Specify a clear, versioned HMAC rule set: algorithm, secret size, MAC tag, canonical request, key ID, audience, and signature encoding.
3. Inspect algorithm selection, providers, and Java 17 configuration; understand the scope limits of the JDK's `crypto.policy` setting.
4. Enforce a *fail-closed* policy: reject algorithm downgrades, weak secrets, expired keys, arbitrary tag truncation, and out-of-contract requests.
5. Plan policy changes, key rotation, FIPS/HSM operation where required, and end-to-end testing through gateways.

## 2. Crypto Policy Has Multiple Layers

In a real system, the following rule sets are related yet **do not replace one another**.

| Layer | Owner | Example decisions | Common mistake |
| --- | --- | --- | --- |
| **HTTP HMAC protocol** | API design team | Allow only HMAC-SHA256, signature version `v1`, fixed canonical request, standard Base64, full tag. | Letting clients specify any algorithm in a header. |
| **Credential / key lifecycle** | Provisioning and security teams | 256 random bits for new secrets, unique key per client/environment, unique `keyId`, expiry and revocation. | Sharing one secret across all partners. |
| **Freshness and operations** | Gateway / verifier | ±5 minute timestamp, single-use nonce, shared nonce store, time sync, and failure handling. | Allowing requests through when the nonce store is unavailable. |
| **JVM JCA/provider** | Java runtime owner | Which provider implements `HmacSHA256`, which `SecretKey` types are accepted, HSM/FIPS policy. | Treating JCA availability as satisfying all security policies. |
| **Business authorization** | Backend / policy engine | Client A holds `orders:create` but not `orders:cancel`. | Equating a valid HMAC with permission to perform any action. |

A request can pass one layer and fail another. For instance, `Mac.init` succeeding only proves the provider accepted the key for MAC computation; it **does not** guarantee the key is unexpired, the request is un-replayed, or the client is authorized to cancel orders.

**Two similarly named concepts easily confused:** `crypto.policy` in Java's security configuration file is a **runtime/JCE property**, whereas an API's "crypto policy" is the **product/protocol security specification**. Changing the JVM property does not automatically enforce audience, canonicalization, or nonce rules for your API.

## 3. Defining a Concrete HMAC-SHA256 Policy

For a machine-to-machine ordering API, the design team might establish **HMAC-SHA256-V1** as follows. This is an **illustrative contract**, not a mandatory standard for every system.

| Item | Illustrative V1 rule | Rationale |
| --- | --- | --- |
| Algorithm | `HmacSHA256` in Java; protocol name `HMAC-SHA256-V1`. | Standardized, ubiquitous, 256-bit tag, easy multi-language testing. |
| New secret | Generate at least **32 bytes (256 bits)** via CSPRNG, unique per credential. | Enforces strong entropy at provisioning; prevents guessable secrets. |
| Key ID | `X-Key-Id` is the public ID of a **key version**, never a secret. | Selects the exact registered secret and client identity. |
| Audience | Configured string `orders-api-prod` included in the canonical request. | Binds requests to the permitted target service and environment. |
| MAC output | Use the **full 32 bytes** of HMAC-SHA256; no truncation. | Avoids tag-length ambiguity and reduces forgery odds. |
| Signature header | `X-Signature: v1=<standard padded Base64>`. | Single wire format, straightforward to parse and validate. |
| Canonical data | Version, audience, method, raw path/query, selected headers, timestamp, nonce, and SHA-256 of raw body. | Binds the signature to every field affecting request behavior. |
| Encoding | UTF-8 for canonical string, LF (`\n`) line joins, no trailing LF; lowercase hex body digest. | Ensures client and server sign identical byte sequences. |
| Timestamp | Agreed UTC format, within ±300 seconds of server time. | Bounds accepted signature lifetime. |
| Nonce | At least 128 random bits, unpadded Base64URL, single-use per `keyId` within the window. | Blocks replay of signed requests. |
| Valid key | `ACTIVE` in registry, unexpired, matching audience/environment. | Rejects revoked or out-of-scope credentials. |
| Error messages | Never expose secrets, MAC details, or whether a key ID exists. | Reduces credential enumeration and sensitive leakage. |

The 32-byte secret length is a **provisioning policy requirement for this system**, not a rule that "every JCA provider rejects shorter keys." Some HMAC test vectors use shorter keys and remain algorithmically valid. Do not confuse **secret byte length**, **secret security bits**, and **MAC output length**: a 32-byte secret chosen from a guessable password has low entropy, and Base64 adds zero entropy.

### Choosing the Algorithm Family

| Algorithm | Full MAC output length | Policy guidance |
| --- | --- | --- |
| `HmacSHA256` | 32 bytes | Reasonable default for new HMAC APIs. |
| `HmacSHA384` | 48 bytes | Use only when contracts and all providers/SDKs support it; maintain separate test vectors. |
| `HmacSHA512` | 64 bytes | Also viable; not automatically necessary for every API nor able to strengthen weak keys. |
| `HmacSHA1` | 20 bytes | Avoid in new designs; if required for legacy compatibility, restrict scope and plan deprecation. |
| `HmacMD5` | 16 bytes | Do not pick for new protocols due to legacy hash foundations and modern compliance rules. |

Weakened **collision resistance** in SHA-1/MD5 for plain digital signatures does not mean every corresponding HMAC construction is broken in the same way. Still, **new-system policy** should favor modern algorithms with generous safety margins meeting organizational standards.

Never let clients send `X-Algorithm: HmacSHA1` to force the server to switch algorithms. If multiple algorithm suites are needed, the server must enforce an **allowlist** tied to **protocol version and credential**, rejecting unregistered versions—with no "retry until verification succeeds."

## 4. Policy Must Pin the Exact Signed Bytes

A strong algorithm cannot protect fields **outside the signed data**. Therefore, algorithm policy must be paired with a fixed **canonicalization contract**.

Example client request:

```http
POST /v1/orders?currency=VND&channel=partner HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: partner-a-202611
X-Timestamp: 2026-11-28T02:00:00Z
X-Nonce: L9b4CSHGfzq2NWkuUPyTqQ
X-Signature: v1=<BASE64_OF_FULL_HMAC>

{"sku":"BK-42","quantity":2}
```

Under the illustrative V1 policy, client and server construct identical canonical requests:

```text
HMAC-SHA256-V1
orders-api-prod
POST
/v1/orders?currency=VND&channel=partner
content-type:application/json
x-key-id:partner-a-202611
x-timestamp:2026-11-28T02:00:00Z
x-nonce:L9b4CSHGfzq2NWkuUPyTqQ
sha256:<LOWERCASE_HEX_SHA256_OF_RAW_BODY_BYTES>
```

Strings in `<...>` are **placeholders**, not usable signatures or digests. The policy specifies:

1. Method is uppercase and belongs to the permitted API action set; never alter method during signing.
2. URI consists of **actual received raw path and raw query**, preserving percent-encoding and parameter order per contract; never parse and re-join in a way that alters bytes.
3. Signed headers carry **one** valid value; e.g., `Content-Type` on this JSON endpoint must equal exact `application/json` without ad-hoc out-of-contract normalization.
4. The server **computes SHA-256 over the raw body bytes itself**, including empty bodies; never trust a caller-claimed digest and never parse/re-serialize JSON before hashing.
5. Timestamp, nonce, `keyId`, and audience are all signed; modifying any of them changes the expected MAC.
6. The final line has **no trailing LF**; the canonical string is UTF-8 encoded before feeding into HMAC. `X-Signature` never signs itself.

Every contract must define rules for duplicate headers, Unicode in paths, `%2F` vs. `%2f`, control characters, content encoding, and proxy-modified headers. The safe default for this V1 policy is **reject ambiguous inputs** rather than guessing intent.

`SHA-256(body)` is an **unkeyed** digest; `HMAC-SHA256(secret, canonicalBytes)` is the keyed MAC. Both outputs are 32 bytes yet serve different purposes. Never send a body digest and call it an HMAC signature.

## 5. Java 17: JDK `crypto.policy`, JCA Providers, and MAC Algorithms

Java uses JCA/JCE to locate and execute `Mac`. In modern JDKs like Java 17, "unlimited strength" policy is typically enabled by default; still, **inspect the actual target runtime/JDK image**, since vendors, providers, deployment configs, security modules, or compliance mandates vary.

Java exposes the `crypto.policy` security property in `java.security` (typically `unlimited` or `limited` on supporting runtimes). This property governs **JCE cryptographic strength restrictions**, such as key-length caps on certain cipher algorithms. It **does not** replace your API's algorithm allowlist, nor does it guarantee HMAC-SHA256 accepts every `SecretKey` type.

Distinguish three checks:

| Question to answer | How to check | What must NOT be inferred |
| --- | --- | --- |
| What `crypto.policy` is the runtime reporting? | `Security.getProperty("crypto.policy")` or inspect active Java security config. | `unlimited` does not mean every algorithm/provider is organizationally approved. |
| Can JCA obtain a `Mac` for the chosen algorithm? | `Mac.getInstance("HmacSHA256")`. | Obtaining a `Mac` instance does not mean every key initializes cleanly. |
| Does the provider accept a specific key? | `mac.init(validatedSecretKey)` and inspect the active provider. | Successful `init` does not prove the credential is `ACTIVE` or the request is authorized. |

Java 17 diagnostic snippet for a **test environment**:

```java
import java.security.Security;
import javax.crypto.Cipher;
import javax.crypto.Mac;

public class CryptoRuntimeInspection {
    public static void main(String[] args) throws Exception {
        System.out.println("crypto.policy = "
                + Security.getProperty("crypto.policy"));

        // Measures JCE policy for AES; this is NOT an HMAC key limit.
        System.out.println("Max permitted AES key bits = "
                + Cipher.getMaxAllowedKeyLength("AES"));

        // Creating a Mac checks availability, not a specific key.
        Mac mac = Mac.getInstance("HmacSHA256");
        System.out.println("HMAC algorithm = " + mac.getAlgorithm());
        System.out.println("Mac output length = " + mac.getMacLength());
    }
}
```

**Reading the output accurately:** the AES max-key value reflects JCE cipher restrictions, not a "maximum HMAC secret length." HmacSHA256 outputs 32 bytes **whether the secret is 16 or 32 bytes**; whether a secret is accepted depends on application validation, `Key` type, provider, and deployment policy. With HSMs or specialized providers, test `mac.init(key)` directly with the real key class.

### FIPS, HSM, and Providers: Verify Per Environment

Systems with FIPS requirements or HSMs need explicit policies for **approved algorithms, configured providers, key generation/storage/non-exportability rules, and device operating modes**. Merely seeing `HmacSHA256` or `crypto.policy=unlimited` **is not enough** to claim FIPS compliance.

- Standard software providers accept byte-backed `SecretKeySpec`; HSM providers may require HSM-managed `SecretKey` handles where `getEncoded() == null` is expected for non-exportable keys.
- `Mac.getInstance` may return a generic wrapper whose actual provider resolves based on key type during `init`; inspect provider/key behavior **post-initialization** in the target runtime.
- If a provider rejects a key, `Mac.init` throws `InvalidKeyException`. If an algorithm is missing, `Mac.getInstance` throws `NoSuchAlgorithmException`. Never mask these as "client sent a bad signature" without raising operational alerts.
- FIPS, HSM, and organizational policies must be tested on the real deployment; renaming an algorithm, installing a provider, or toggling one property does not prove compliance.

## 6. Java 17: Enforcing Policy with a Fixed HMAC Algorithm Suite

The example below implements the core signing and verification logic for **HMAC-SHA256-V1** under policy: requires **full 32-byte** tags, standard padded Base64, at least 32-byte secrets for new credentials, and no algorithm names taken from client-controlled headers. It checks against a public HMAC-SHA256 test vector for independent validation.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacSha256Policy {
    public static final String VERSION = "HMAC-SHA256-V1";
    private static final String JCA_ALGORITHM = "HmacSHA256";
    private static final String HEADER_PREFIX = "v1=";
    private static final int REQUIRED_SECRET_BYTES = 32;
    private static final int REQUIRED_TAG_BYTES = 32;
    private static final SecureRandom CSPRNG = new SecureRandom();

    private HmacSha256Policy() {}

    // Provisioning: generate a dedicated random secret per keyId.
    public static byte[] createSecret() {
        byte[] secret = new byte[REQUIRED_SECRET_BYTES];
        CSPRNG.nextBytes(secret);
        return secret;
    }

    // Example policy: new credentials must have at least 32 secret bytes.
    private static void requireSecret(byte[] secret) {
        if (secret == null || secret.length < REQUIRED_SECRET_BYTES) {
            throw new IllegalStateException("HMAC credential violates key policy");
        }
    }

    public static byte[] calculateMac(byte[] secret, byte[] canonicalBytes)
            throws GeneralSecurityException {
        requireSecret(secret);
        if (canonicalBytes == null) {
            throw new IllegalArgumentException("Missing canonical bytes");
        }

        Mac mac = Mac.getInstance(JCA_ALGORITHM);
        mac.init(new SecretKeySpec(secret, JCA_ALGORITHM));
        byte[] output = mac.doFinal(canonicalBytes);
        if (output.length != REQUIRED_TAG_BYTES) {
            throw new IllegalStateException("Unexpected HMAC output length");
        }
        return output;
    }

    public static String sign(byte[] activeSecret, byte[] canonicalBytes)
            throws GeneralSecurityException {
        return HEADER_PREFIX + Base64.getEncoder()
                .encodeToString(calculateMac(activeSecret, canonicalBytes));
    }

    // canonicalBytes is constructed BY THE SERVER from the received request.
    // Returns false on invalid signature; key/provider errors propagate out.
    public static boolean verify(
            byte[] activeSecret, byte[] canonicalBytes, String receivedHeader)
            throws GeneralSecurityException {
        if (receivedHeader == null
                || !receivedHeader.startsWith(HEADER_PREFIX)) {
            return false;
        }

        String suppliedBase64 =
                receivedHeader.substring(HEADER_PREFIX.length());
        byte[] suppliedTag;
        try {
            suppliedTag = Base64.getDecoder().decode(suppliedBase64);
        } catch (IllegalArgumentException ex) {
            return false;
        }
        if (suppliedTag.length != REQUIRED_TAG_BYTES
                || !Base64.getEncoder().encodeToString(suppliedTag)
                          .equals(suppliedBase64)) {
            return false;
        }

        byte[] expected = calculateMac(activeSecret, canonicalBytes);
        return MessageDigest.isEqual(expected, suppliedTag);
    }

    public static void main(String[] args) throws Exception {
        byte[] secret = createSecret();
        byte[] signedBytes = VERSION.getBytes(StandardCharsets.UTF_8);
        String signature = sign(secret, signedBytes);
        if (!verify(secret, signedBytes, signature)) {
            throw new AssertionError("Expected valid MAC");
        }
        if (verify(secret, "HMAC-SHA256-V2".getBytes(StandardCharsets.UTF_8),
                signature)) {
            throw new AssertionError("Changed bytes were accepted");
        }

        // RFC 4231 test case 1 uses a public 20-byte key, shorter than
        // this API's provisioning policy, yet valid for raw HMAC.
        byte[] rfcKey = new byte[20];
        Arrays.fill(rfcKey, (byte) 0x0b);
        Mac rawJca = Mac.getInstance("HmacSHA256");
        rawJca.init(new SecretKeySpec(rfcKey, "HmacSHA256"));
        String rfcHex = HexFormat.of().formatHex(
                rawJca.doFinal("Hi There".getBytes(StandardCharsets.US_ASCII)));
        String expectedRfcHex =
                "b0344c61d8db38535ca8afceaf0bf12b"
                + "881dc200c9833da726e9376c2e32cff7";
        if (!expectedRfcHex.equals(rfcHex)) {
            throw new AssertionError("RFC 4231 HMAC mismatch");
        }
        System.out.println("Crypto policy and RFC 4231 vector passed.");
    }
}
```

In the request pipeline, the **caller** must ensure `keyId` belongs to an ACTIVE credential matching audience/environment and `canonicalBytes` conforms to the contract. By design, this example never reads algorithm choices from requests, never regenerates secrets on the fly, never swallows `InvalidKeyException`, and never "tries other keys" to make a signature match. Replay protection and authorization live in separate layers.

**Key distinction:** requiring secrets ≥32 bytes is an explicit policy for **new credentials**. If an organization must tolerate shorter legacy credentials during transition, declare a **dedicated, controlled version/exception** with a retirement date—never silently lower `REQUIRED_SECRET_BYTES` or make the verifier relax standards when clients fail.

## 7. Designing Policy from Credential to Request

A production system should manage two configuration layers:

1. **Immutable versioned policy (V1)**: algorithm, tag format, canonical request, timestamp/nonce, and validation rules.
2. **Credential registry**: `keyId`, `clientId`, secret reference, `policyVersion`, `audience`, status, validity window, and granted permissions.

Illustrative record (containing no real secret):

```yaml
keyId: partner-a-202611
clientId: partner-a-orders
secretRef: secret-manager://prod/hmac/partner-a/202611
policyVersion: HMAC-SHA256-V1
audience: orders-api-prod
algorithm: HmacSHA256
status: ACTIVE
notBefore: "2026-11-01T00:00:00Z"
expiresAt: "2027-02-01T00:00:00Z"
```

`keyId` is a public identifier. Upon receiving a request, the server uses it to look up the record, yet **must not** attach `clientId` to the security context until both signature and auth policies pass.

```mermaid
flowchart TD
    A["HTTP request + untrusted keyId"] --> B{"Policy/version valid?"}
    B -->|No| X["Reject authentication"]
    B -->|Yes| C["Look up credential by keyId, audience, validity"]
    C --> D{"ACTIVE + secret meets policy?"}
    D -->|No| X
    D -->|Yes| E["Server builds canonical bytes from received HTTP"]
    E --> F["HMAC with keyId's secret, compare 32-byte tag"]
    F --> G{"MAC valid?"}
    G -->|No| X
    G -->|Yes| H["Check timestamp, atomically claim nonce"]
    H --> I{"Fresh, unused nonce?"}
    I -->|No| X
    I -->|Yes| J["Create authenticated clientId principal"]
    J --> K["Check permissions + business rules"]
```

A severe misconfiguration example: the registry lists `HmacSHA256`, yet a client sends `X-Algorithm: HmacSHA1` and the server obeys the header. An attacker can then actively select a disallowed algorithm. Algorithm selection must come from the **configuration-verified version/credential**, not freeform request headers. If multiple versions exist, a version prefix can locate the **permitted** policy, while still verifying the credential's `policyVersion` and prohibiting fallbacks.

## 8. Replay Protection Must Also Be Part of Crypto Policy

A valid MAC can be copied and replayed verbatim. `HmacSHA256` neither generates nonces nor checks request age. V1 requires:

- **Signed timestamp**, in an agreed UTC standard format, accepting at most e.g. ±300 seconds skew from server time. Client and server clocks must be synchronized.
- **Signed nonce**, freshly generated per request with at least 128 bits of entropy, single-use. The server stores keys like `(keyId, nonce)` using an **atomic insert-if-absent** operation in a store shared across instances, never per-pod local memory.
- Verification order: validate structure and timestamp → look up credential → compute/compare HMAC → **claim nonce** → execute business logic. Never record nonces before verifying the HMAC, as forged requests could pre-occupy nonces or exhaust storage.
- **Nonce retention period** must last until the timestamp leaves the acceptance window. With ±5 minute skew, a timestamp signed 5 minutes in the future can remain valid up to roughly **10 minutes from earliest receipt**, so a 5-minute TTL from receipt allows replay.
- **Nonce store outages must fail closed** on endpoints requiring replay protection. Valid HMAC with an already-seen nonce must still be rejected.

When a client retries after a network error, it must generate a fresh timestamp/nonce and re-sign; if retries could cause duplicate side effects such as double order creation, business policy also requires an `Idempotency-Key`. HMAC + nonce protects **signed-request** freshness, not business-level deduplication.

## 9. Key Rotation and Changing Crypto Policy

Distinguish **two kinds of transitions**:

| Change | Example | Implementation approach |
| --- | --- | --- |
| **Rotate key, keep algorithm** | `partner-a-202611` / secret A → `partner-a-202702` / secret B, both V1. | Each key ID maps to **exactly one secret**; controlled overlap then revoke old key. |
| **Change protocol/algorithm version** | `HMAC-SHA256-V1` → `HMAC-SHA512-V2` or altered canonicalization. | Create new policy version and test vectors; update SDKs/verifiers; restrict credentials/endpoints to approved versions. |

Example key rotation under V1:

1. Client uses `partner-a-202611` with secret A; server verifies via registry.
2. Provisioning creates `partner-a-202702` with an **independent secret B**, V1 policy, and validity window; both keys stay ACTIVE during the approved transition window.
3. Client switches to the new key ID and signs with secret B; the server fetches **specifically secret B** by key ID, never trying A if B fails.
4. After cutover completes and the stale-request window closes, the server retires/revokes key A; registry caches must propagate revocations promptly so revoked keys are not accepted.

When upgrading policy versions, specify **exactly which versions are allowed per key/endpoint**, set a retirement date for old versions, and monitor client migration progress. Never auto-downgrade on V2 signature failure: retrying with V1 lets legacy algorithms or weak contracts bypass policy.

If a secret is leaked, revoke the affected key, audit traffic, and issue a new secret; **changing only the key ID while keeping the leaked secret solves nothing**. Never put secrets in Git, logs, URLs, or error messages; audit logs should capture request ID, key ID, authenticated principal, sanitized error code, and timestamp.

## 10. Proxies/Gateways and Policy Exceptions

A policy sound on paper can still break if network hops alter signed data.

| Real-world behavior | Consequence for crypto policy |
| --- | --- |
| Gateway rewrites `/external/v1/orders` to `/v1/orders`. | Client signs pre-rewrite URI while backend signs post-rewrite URI → MAC mismatch. |
| CDN normalizes `%2f` to `%2F` or decodes to `/`. | Raw path bytes diverge, violating raw-URI signing contracts. |
| Proxy reorders query params or alters duplicate parameter order. | Canonical request changes; severe risk if backend executes a different meaning than verifier checked. |
| Gateway modifies `Content-Type` or merges duplicate headers. | Signed header value differs or becomes ambiguous. |
| Middleware reads, decompresses, parses, and re-serializes JSON. | Verifier's raw body hash differs from client's hash. |
| Backend accepts `X-Authenticated-Client` from the Internet. | Identity spoofing if backend trusts headers unverified by the gateway. |

**Practical architecture:** verify HMAC at a trusted point before rewrites whenever possible. If the backend verifies, intermediaries must preserve or forward raw requests via a trusted mechanism tested end-to-end. Never trust external `X-Original-URI` or `X-Forwarded-*` headers; the gateway must strip client-supplied principal headers and forward the authenticated principal to the backend over a protected internal channel.

When granting a temporary exception for a legacy proxy, never silently "try both old URI and new URI" in production. Define a versioned contract, scoped endpoints/credentials, an expiration date, and dedicated test vectors—and verify that the **executed request** matches the **signed request** in meaning.

## 11. Error Handling and Policy Change Control

Classify errors to protect data while supporting operations:

| Scenario | Security response | Typical HTTP response |
| --- | --- | --- |
| Missing signature, disallowed version, wrong tag, unknown key ID, revoked key. | Reject authentication; never try other algorithms/secrets. | `401` with generic message. |
| Out-of-window timestamp, reused nonce. | Reject freshness/replay; cause no side effects. | Appropriate auth failure response per contract. |
| Authenticated, yet lacking scope or resource permission. | Reject authorization. | `403`. |
| `Mac.getInstance` missing configured algorithm, `Mac.init` rejects ACTIVE key, or secret manager failure. | Fail closed, alert on system/credential error; do not misclassify as "client sent bad signature." | Generic `5xx` where appropriate. |
| Nonce store unavailable on replay-protected API. | Fail closed; never disable nonce validation. | Typically `5xx` / temporary service unavailable. |

**Do not treat HTTP status codes as a substitute for auditing.** While external callers see a generic failure, server telemetry needs internal reason codes (`mac_mismatch`, `stale_timestamp`, `replay`, `invalid_credential`, `provider_error`) with access controls and zero secrets.

Policy changes should follow: version + approver sign-off → exact canonical byte spec → multi-language test vectors → staging deployment through real proxy/gateway → phased rollout per client/credential → error-rate monitoring → old version retirement. A unit test confirming `Mac.getInstance` succeeds is never sufficient proof that the full policy works.

## 12. Crypto Policy Test Matrix

| Test case | Expected result |
| --- | --- |
| RFC 4231 test case 1: key `0x0b` × 20, message `Hi There`. | HMAC-SHA256 hex equals `b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7`. |
| New 32-byte random key, HmacSHA256, fixed canonical bytes. | Sign/verify succeeds; raw tag is 32 bytes. |
| New credential with 8-byte secret even if JCA accepts it. | **Application policy** rejects because it is under 32 bytes. |
| Modify method, URI/query, selected header, or one raw body byte. | Old signature fails; server never reinterprets input to force a match. |
| Reorder JSON keys or add trailing newline in raw body. | Body digest and HMAC change when raw bytes differ. |
| Send unpadded Base64URL for protocol requiring standard Base64. | V1 format validator rejects even if bytes decode equivalently. |
| Send 16-byte tag or empty tag. | Rejected because V1 mandates full 32-byte MAC. |
| Send `X-Algorithm: HmacSHA1` or unknown version prefix. | No downgrade; rejected outside allowlist/credential policy. |
| Server lacks `HmacSHA256` provider or hits `InvalidKeyException`. | Fail closed; classify as config/provider failure and alert. |
| Credential has valid key ID yet is REVOKED or wrong audience. | Rejected before business logic. |
| Two key IDs overlapping for same client. | Each key uses **its own secret** and maps to the valid client if policy permits. |
| Timestamp outside ±5 minutes. | Rejected even with valid signature. |
| Replay same nonce concurrently to two instances. | At most one claim succeeds via shared atomic nonce store. |
| Proxy rewrites path/query/headers/body between signing and verifying. | Integration tests catch divergence; align verification boundary/contract. |
| Spoofed principal header sent from Internet. | Stripped by gateway; backend trusts principal only via protected internal channel. |
| Valid HMAC yet client lacks `orders:cancel` permission. | Authentication may succeed; authorization denies `403`. |

To catch discrepancies across Java, Go, JavaScript, or other SDKs, maintain a **V1 contract test vector** containing test key, method, raw path/query, signed headers, timestamp, nonce, raw body bytes, SHA-256 body digest, UTF-8 canonical string, and raw (hex) + wire Base64 HMAC output. Never put production shared secrets into test suites.

## 13. Applied Exercises

### Exercise 1: Reviewing an Algorithm Decision

Team A configures `HmacSHA256` yet allows clients to send `X-Algorithm` and lets the server try `HmacSHA1` when a SHA-256 signature fails. Does this satisfy crypto policy V1?

**Suggested answer:** No. V1 policy pins algorithm and tag length server-side; such fallback allows out-of-policy legacy algorithms. Supporting multiple versions requires per-key/endpoint allowlists, test vectors, and a clear deprecation timeline.

### Exercise 2: Is `"unlimited"` Enough?

A Java 17 container reports `Security.getProperty("crypto.policy")` as `unlimited` and `Mac.getInstance("HmacSHA256")` succeeds. Can you skip checks on secret length, timestamp, nonce, and principal?

**Suggested answer:** No. `crypto.policy` concerns runtime limits; `Mac.getInstance` only proves algorithm availability. Applications must still enforce credential policy, canonical requests, freshness, replay protection, and authorization.

### Exercise 3: HMAC Tag vs. Key Mismatch

Client A uses a 12-byte secret chosen by a partner. Java JCA still computes a 32-byte HMAC-SHA256 tag. Should a protocol mandating 32-byte secrets accept the request because the tag is 32 bytes long?

**Suggested answer:** No. **A 32-byte tag length is not a 32-byte key policy.** The credential violates provisioning policy even though HMAC computes. Provisioning must issue a compliant secret; any temporary legacy exception requires formal approval.

### Exercise 4: Timestamp and Nonce Inside the Window

A request carries a timestamp 5 minutes ahead of the server and is accepted immediately. The nonce store deletes the nonce exactly 5 minutes after initial receipt. What can go wrong?

**Suggested answer:** A timestamp 5 minutes in the future can remain valid for another 5 minutes past initial receipt—up to 10 minutes total. Deleting the nonce at minute 5 enables replay while the request is still valid. TTL must extend past the timestamp expiration boundary (plus safety margin) or use a sufficiently long TTL.

### Exercise 5: Gateway Policy Review

Client signs `POST /public/v1/orders`, and the gateway rewrites it to `POST /v1/orders` before the backend constructs the canonical request. The server's MAC mismatches. Is this an `InvalidKeyException`, and how do you fix it?

**Suggested answer:** No. Key and algorithm may be completely valid; differing signed data causes the MAC mismatch. Verify before rewriting or preserve the raw URI per contract from a trusted source; never accept client-supplied headers claiming to be the original URI.

## 14. Key Takeaways

**Crypto policy determines which algorithms are permitted and what makes an HMAC request valid.** For HMAC-SHA256, pin the algorithm and wire format by version; provision high-entropy secrets; mandate full MAC tags; specify canonical requests precisely; validate `keyId`, audience, and key status; stop replay with timestamps/nonces; and preserve the boundary between authentication and authorization.

Java 17 provides JCA/JCE for HMAC primitives and runtime crypto configuration, yet **the JDK's `crypto.policy` does not replace your application's crypto policy**. Every change to algorithms, secrets, or canonical contracts must be versioned, rolled out safely, and tested end-to-end across client, proxy, gateway, and backend.

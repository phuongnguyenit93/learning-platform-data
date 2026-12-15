# Canonical Format Version in HMAC HTTP Request Authentication

## 1. Why Does a Canonical Request Need a Version?

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, client and server use a **shared secret** to authenticate HTTP requests with HMAC. HMAC computes only over **byte arrays**. Both parties must therefore agree on how to turn a request into a unique byte array, usually called the **canonical request**: choosing method, raw URI/query, signed headers, and/or raw body hash, plus ordering, encoding, and delimiters.

A **canonical format version** is the version of the **rules that produce those bytes**. As requirements evolve, you may need to add a header to the signature, bind requests to an audience, change query handling, change the body digest, or adjust character representation. If the server silently changes rules while clients still sign under the old rules, HMAC breaks; if the server arbitrarily tries multiple normalizations until one matches, the protocol becomes ambiguous and hard to secure.

For example:

- **CR-V1** signs method, raw request target, `Content-Type`, `keyId`, timestamp, nonce, and SHA-256 of the raw body.
- **CR-V2** retains those fields yet **adds a fixed service audience** and a mandatory `Idempotency-Key` header to the signed string. That binds requests more tightly to the intended destination and transaction intent.
- When moving to CR-V2, both client and server must apply the new rules together; server-side `keyId`/metadata dictates which version is permitted for verification.

> **Principle:** Canonical format is part of the **cryptographic contract**, not a utility helper whose output can be altered anytime. The version must define the exact signed data, be bound into the signature, and be enforced server-side.

After the **"Canonical format version"** lesson in the **"Canonical request"** chapter, you should be able to:

1. Distinguish *canonical format version*, *HMAC algorithm*, *key version*, and *API version*.
2. Define a canonical version testable with **byte-for-byte golden vectors**.
3. Introduce a new version when changing signed fields or normalization without creating downgrade/fallback paths.
4. Implement a Java canonicalizer selecting versions from server policy while protecting method/URI/headers/body, timestamp, and nonce.
5. Test across proxies/API gateways, key rotation, and verify **authentication, replay protection, and authorization** separately.

## 2. Four Commonly Confused Types of "Version"

| Version type | Examples | Question it answers |
| --- | --- | --- |
| **Canonical format version** | `cr-v1`, `cr-v2` | Which components are signed, how are they joined, and how are they serialized to bytes? |
| **HMAC algorithm / algorithm version** | `HmacSHA256`, `HmacSHA512` | Which cryptographic function computes the MAC and what is the tag size? |
| **Key version** | `merchant-42:k2026a`, `merchant-42:k2026b` | Which secret is used; is the key active, verify-only, or revoked? |
| **API version** | `/v1/payments`, `/v2/payments` | Which endpoint business behavior and schema are invoked? |

They are related yet **not identical**:

- Rotating a key from `k2026a` to `k2026b` can keep **CR-V1** and HMAC-SHA256 unchanged.
- Migrating from **CR-V1 to CR-V2** can keep HMAC-SHA256 while changing the signed content; issue a new key ID/version so policies stay clear.
- Moving an API path from `/v1` to `/v2` does not mean canonical format must change; if raw path is already signed, the new path itself yields a different MAC.
- Switching HMAC-SHA256 to HMAC-SHA512 requires updating algorithm policy and tag length; sometimes a new contract version is warranted, though it does not automatically imply changing canonicalization rules.

**The server should maintain an explicit mapping:**

```text
keyId = "merchant-42:k2026b"
  -> secretRef        = secret-manager/merchant-42/k2026b
  -> algorithm        = HmacSHA256
  -> canonicalVersion = cr-v2
  -> audience         = payments-api/prod
  -> principal        = merchant-42
  -> state            = ACTIVE
```

`keyId` is client-sent data **for lookup**, not proof of identity. Only after HMAC, timestamp, and nonce all pass does the server establish a principal. Permissions to execute transactions or access other merchants are decided independently by **authorization**.

## 3. A Canonical Contract Is More Than a Version Name

Prepending `cr-v1` without specifying the underlying bytes is insufficient. Each version needs an **immutable specification** for these aspects:

| Component | Questions the contract must answer |
| --- | --- |
| Method | Which HTTP layer provides it; is `post` allowed or only `POST`; is it distinct from the routed effective action? |
| Request target | Origin-form path + raw query? What about query ordering and percent-encoding? Are duplicate query keys, `+`, `%2F`, or path aliases permitted? |
| Authority / audience | Is `Host`/`:authority` signed, or is destination bound by a server-fixed audience? |
| Signed headers | Which names are required; is OWS trimmed; how are repeated/folded headers handled; what is the header order? |
| Body digest | Hash **raw body bytes** or a canonical JSON form; SHA-256 or SHA-512; hex or Base64 digest representation? |
| Key and algorithm | Is key ID signed; which HMAC algorithms are allowed; full tag or truncated? |
| Timestamp and nonce | Format, time unit, nonce length/charset, replay check, and TTL? |
| Canonical encoding | UTF-8? `LF` or `CRLF` separators? Trailing newline or none? Trailing spaces on lines? |
| Signature encoding | Standard padded Base64, Base64URL, or hex; tag byte count; which header carries signature? |
| Version and domain | Where does version sit in the request, is it in **signed data**, and does it map to server key policy? |
| Proxy/gateway | Verify before or after rewrite/decoding; are raw target and raw body preserved? |

Every decision must be concrete enough that **two independent programs produce the exact same byte sequence**. Phrases like "normalize query reasonably," "strip whitespace as needed," or "use normal path" are inadequate for a signing protocol.

### 3.1 Version as Domain Separation

A fixed prefix in the canonical request separates signing contexts:

```text
HMAC-REQUEST/CR-V1
...lines per CR-V1 rules...
```

When moving to a new version:

```text
HMAC-REQUEST/CR-V2
...lines per CR-V2 rules...
```

This prefix is **part of the HMAC input bytes**. With the same key, request, and remaining fields, changing the prefix produces a different MAC with overwhelming probability. Beyond the prefix, **server policy** must dictate which key may verify under which version. Merely embedding a version string in HMAC **does not force a client holding a secret to stop signing under a weaker version** if the server still permits that version.

### 3.2 A Version Header Is Not Required in Every Design

A server can derive the canonical version entirely from `keyId`, needing no version header. This lesson **intentionally adds `X-HMAC-Canonical-Version`** to illustrate two-party contract confirmation. When present, it must appear **exactly once**, match server metadata, and sit inside the signed data.

Never let a client request `cr-v1` if its key is configured exclusively for `cr-v2`. A version header is a **validated value**, not an authoritative policy source. Even without a header, a fixed version prefix from metadata can still be placed inside canonical bytes.

## 4. Concrete Example: Contract CR-V1

Suppose a client holds the secret for `merchant-42:k2026a` and uses **HMAC-SHA256**. The client sends:

```http
POST /v1/payments?ref=ab%2Fcd&tag=one&tag=two HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-HMAC-Key-Id: merchant-42:k2026a
X-HMAC-Canonical-Version: cr-v1
X-HMAC-Timestamp: 1795838400
X-HMAC-Nonce: 4b55f5b2e2fd42fb9dca65b8e6c1d902
X-HMAC-Signature: <base64-of-32-byte-mac>

{"amountMinor":125000,"currency":"VND"}
```

This is an illustrative request; timestamps must be freshly generated at runtime, and the placeholder signature is not a valid MAC.

This example's **CR-V1 contract**:

- Algorithm: HMAC-SHA256, returning a **32-byte tag**, sent as **standard padded Base64** (44 characters).
- Accept only uppercase methods matching the real HTTP request; raw request-target in **origin-form** `/path?query`, preserving query order and percent-encoding at the verification point.
- `Content-Type` is required; after stripping leading/trailing SP/HTAB per uniform HTTP adapter rules, it must be **exact** `application/json`. Every required signed header must have **exactly one value**; reject duplicates, comma-joining, and CR/LF.
- `X-HMAC-Key-Id`, `X-HMAC-Canonical-Version`, `X-HMAC-Timestamp`, and `X-HMAC-Nonce` must be signed. Version is exact `cr-v1`; timestamp is canonical decimal epoch **seconds**; nonce is lowercase hex of 16 random bytes (32 chars).
- In this payment endpoint's sample contract, **CR-V1 forbids the `Idempotency-Key` header** because it is not yet signed. If an endpoint needs idempotency in V1, define a dedicated contract protecting that field; never silently accept an unsigned business-affecting header.
- Body digest: **SHA-256 of raw body bytes**, formatted as **64 lowercase hex chars**. Never parse and re-serialize JSON before hashing.
- Canonical text is **UTF-8**, lines joined with **LF (0x0A)**, **no trailing LF**. Never insert spaces after colons or blank lines.

For the sample request, canonical text has **10 ordered lines**:

```text
HMAC-REQUEST/CR-V1
HMAC-SHA256
POST
/v1/payments?ref=ab%2Fcd&tag=one&tag=two
content-type:application/json
x-hmac-key-id:merchant-42:k2026a
x-hmac-canonical-version:cr-v1
x-hmac-timestamp:1795838400
x-hmac-nonce:4b55f5b2e2fd42fb9dca65b8e6c1d902
body-sha256:<lowercase-hex-sha256-of-raw-body>
```

Replace `<...>` on the final line with the actual SHA-256 hex digest. `X-HMAC-Signature` is omitted from this contract's canonical string because it carries the computation's result:

```text
bodyHash    = lowercase_hex(SHA256(rawBodyBytes))
canonical   = join_with_LF(10_lines_without_final_LF)
expectedMac = HMAC_SHA256(secretBytes, UTF8(canonical))
signature   = Base64_Standard_Padded(expectedMac)
```

**Key pattern:** if query `tag=one&tag=two` swaps to `tag=two&tag=one`, canonical bytes change. If `%2F` decodes to `/`, canonical bytes change. If the JSON body is rewritten with different whitespace, body digest changes. Every such mutation affects HMAC even if some parsers treat them as equivalent.

### 4.1 Headers/URIs That Look "Similar" Yet Differ in Bytes

| Signed CR-V1 data | Altered data | Consequence |
| --- | --- | --- |
| `/v1/a/%2F` | `/v1/a//` | Raw target differs, HMAC differs. |
| `?x=1&x=2` | `?x=2&x=1` | Raw query order differs, HMAC differs. |
| `?name=a%20b` | `?name=a+b` | Equivalent under some decoders, yet raw bytes differ. |
| JSON `{"a":1,"b":2}` | JSON `{"b":2,"a":1}` | Raw body hash differs. |
| Timestamp `1795838400` | `1795838401` | Signed string differs; altering timestamp without secret fails. |
| Version `cr-v1` | `cr-v2` | Prefix/headers and policy differ; signatures cannot interchange. |

HMAC protects the **integrity of signed fields**; clients can still sign new requests with their own secret, so the server must enforce authorization on resources/tenants post-authentication.

## 5. Version CR-V2: Adding Audience and Idempotency Key to the Signature

Suppose the API needs to prevent valid requests from being replayed against another service sharing config and wants to protect `Idempotency-Key` in transit. We publish **CR-V2**.

CR-V2 in this lesson is an **illustrative contract**; it differs from CR-V1 by **two newly signed fields**, while keeping existing field rules identical:

1. Add `audience:payments-api/prod` after the raw target. This value comes from **server-side service/key metadata** provided to the client beforehand for signing. Never pull it arbitrarily from a public `X-Audience` or uncanonicalized `Host`.
2. Require a single `Idempotency-Key` header in an agreed format, and add `x-idempotency-key:<value>` before the body hash. Clients cannot alter the idempotency key in a signed request without invalidating HMAC.

Example where a client uses a **new key ID** `merchant-42:k2026b` bound to CR-V2:

```http
POST /v1/payments?ref=ab%2Fcd&tag=one&tag=two HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-HMAC-Key-Id: merchant-42:k2026b
X-HMAC-Canonical-Version: cr-v2
X-HMAC-Timestamp: 1795838400
X-HMAC-Nonce: 4b55f5b2e2fd42fb9dca65b8e6c1d902
Idempotency-Key: payment-intent-2026-42
X-HMAC-Signature: <base64-of-32-byte-mac>

{"amountMinor":125000,"currency":"VND"}
```

Canonical CR-V2 has **12 lines** in order:

```text
HMAC-REQUEST/CR-V2
HMAC-SHA256
POST
/v1/payments?ref=ab%2Fcd&tag=one&tag=two
audience:payments-api/prod
content-type:application/json
x-hmac-key-id:merchant-42:k2026b
x-hmac-canonical-version:cr-v2
x-hmac-timestamp:1795838400
x-hmac-nonce:4b55f5b2e2fd42fb9dca65b8e6c1d902
x-idempotency-key:payment-intent-2026-42
body-sha256:<lowercase-hex-sha256-of-raw-body>
```

CR-V2 **does not implement idempotency on its own**. Signing `Idempotency-Key` only protects header integrity; the server must still persist business state/results so two fresh requests with different nonces yet identical intent do not create duplicate payments. Bind idempotency to principal, operation, and payload so two distinct intents reusing the same key never confuse results.

### 5.1 When Should You Create CR-V3?

Changes that require a **new version** because they alter signed bytes or security semantics:

- Switching from order-preserving raw query to sorted/normalized query rules.
- Adding `Host`/`:authority`, audience, or permission-significant headers to the signed list.
- Changing body digest from SHA-256 to SHA-512, or from raw JSON bytes to a canonical JSON scheme.
- Changing separator `LF` to `CRLF`, changing encoding, adding a trailing newline, or reordering lines.
- Changing how repeated headers, duplicate query keys, or percent-encoding are normalized.

Modifying rules under the existing `cr-v1` name breaks released clients and gives logs/test vectors under the same name two different meanings. Never make "seemingly equivalent minor tweaks" under an old version if they alter the bytes client or server compute.

**Not every change requires CR-V3:** rotating a secret to a new key while format stays identical, rewriting the server from Java to Go while producing identical bytes, or optimizing hashing without changing output can keep the current version.

## 6. Enforcing Version Server-Side to Prevent Downgrades

A weak, bug-prone design:

```text
Client sends X-HMAC-Canonical-Version: cr-v1
Server tries canonical V1; if it fails, tries V2
If still failing, drops "hard-to-normalize" headers and retries
```

This breaks contract immutability and makes it hard to prove all sensitive fields are protected. Specifically, once CR-V2 adds audience and idempotency, a client still holding a secret allowed to sign CR-V1 **could craft requests lacking protection for the new fields** if the server accepted V1 arbitrarily for any key. That is a **downgrade via permissive old-version policy**, even when HMAC itself is cryptographically unbroken.

Sound flow:

```mermaid
flowchart TD
    A[Request arrives at gateway/backend] --> B[Validate unique headers and size limits]
    B --> C[Read declared keyId + version]
    C --> D[Lookup server-managed key metadata]
    D --> E{Key active/verify-only for right audience?}
    E -- No --> X[Reject]
    E -- Yes --> F{Declared version == allowed version for key?}
    F -- No --> X
    F -- Yes --> G[Select exact immutable canonicalizer]
    G --> H[Build canonical bytes from raw request]
    H --> I[Compute expected HMAC per key metadata]
    I --> J{Tag format valid and matches?}
    J -- No --> X
    J -- Yes --> K{Timestamp valid, nonce fresh?}
    K -- No --> X
    K -- Yes --> L[Create authenticated principal]
    L --> M[Authorization by action/resource]
```

In practice, timestamps may be checked **earlier** to reject out-of-window requests without spending HMAC CPU, provided timestamps are not trusted nor permissions granted before MAC verification. Nonces must be recorded **atomically after signature validation** and before business logic.

Example policy table:

| Key ID | Algorithm | Canonical format | Status | Principal |
| --- | --- | --- | --- | --- |
| `merchant-42:k2026a` | HMAC-SHA256 | `cr-v1` | VERIFY_ONLY, with sunset deadline | `merchant-42` |
| `merchant-42:k2026b` | HMAC-SHA256 | `cr-v2` | ACTIVE | `merchant-42` |
| `merchant-99:k2026c` | HMAC-SHA512 | `cr-v2` with explicitly versioned algorithm/tag contract | `ACTIVE` | `merchant-99` |

**Note:** the code sample below supports only **HMAC-SHA256** for both CR-V1 and CR-V2. If an application supports HMAC-SHA512, that algorithm must be specified and tested per metadata and tag size, potentially requiring a distinct protocol variant. Never simply swap `HMAC-SHA256` for `HMAC-SHA512` while keeping all other assumptions fixed.

### 6.1 Policy for Retiring Old Versions

- During controlled migration, specific **old key IDs** keep CR-V1 verification until a published cutoff date.
- Clients issued a **CR-V2 key** are forbidden from using it to request CR-V1.
- Once the deadline passes, revoke CR-V1 keys; never fall back based on client-selected version.
- Key rotation, secret revocation, and **business permission revocation** are separate lifecycles. Even with valid CR-V2/HMAC, a client only holds permissions granted to its principal.

## 7. Java 17+: Immutable Versioned Canonicalizer

The canonicalizer below illustrates **CR-V1 and CR-V2**, sharing SHA-256 raw body digests, full-tag HMAC-SHA256, and UTF-8/LF bytes. In production, the HTTP adapter must enforce request size limits, supply **raw request target and body**, and verify signed headers appear exactly once. `KeyPolicy` comes from server-side metadata after looking up `keyId`.

### 7.1 Data Model and Canonical Builder

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Base64;
import java.util.HexFormat;
import java.util.List;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

record SignedInput(
        String method,
        String rawTarget,
        String contentType,
        String keyId,
        String canonicalVersion,
        String timestamp,
        String nonce,
        String idempotencyKey, // required in CR-V2; forbidden in sample CR-V1
        byte[] rawBody) {}

record KeyPolicy(
        String keyId,
        String canonicalVersion, // "cr-v1" or "cr-v2"
        String algorithm,        // "HmacSHA256" in example
        String audience,         // "payments-api/prod"
        SecretKey secret) {}

final class VersionedCanonicalRequest {
    private VersionedCanonicalRequest() {}

    static byte[] canonicalBytes(SignedInput r, KeyPolicy policy) {
        Objects.requireNonNull(r);
        Objects.requireNonNull(policy);
        Objects.requireNonNull(r.rawBody());
        if (!Objects.equals(r.keyId(), policy.keyId())
                || !Objects.equals(r.canonicalVersion(), policy.canonicalVersion())
                || !"HmacSHA256".equals(policy.algorithm())) {
            throw new IllegalArgumentException("Key/version/algorithm mismatch");
        }

        // Sample rules: Content-Type OWS already trimmed by HTTP adapter and
        // duplicate signed headers already rejected prior to this step.
        if (!"application/json".equals(r.contentType())
                || r.method() == null || !r.method().matches("[A-Z]+")
                || r.rawTarget() == null || !r.rawTarget().startsWith("/")
                || r.rawTarget().indexOf('#') >= 0
                || r.rawTarget().chars().anyMatch(ch -> ch < 0x21 || ch > 0x7e)
                || r.keyId() == null
                || !r.keyId().matches("[A-Za-z0-9._:-]{1,100}")
                || r.timestamp() == null
                || !r.timestamp().matches("(0|[1-9][0-9]{0,11})")
                || r.nonce() == null
                || !r.nonce().matches("[0-9a-f]{32}")) {
            throw new IllegalArgumentException("Invalid signed request fields");
        }

        final String hashHex;
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(r.rawBody());
            hashHex = HexFormat.of().formatHex(digest);
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException("SHA-256 unavailable", e);
        }

        boolean v1 = "cr-v1".equals(policy.canonicalVersion());
        boolean v2 = "cr-v2".equals(policy.canonicalVersion());
        if (!v1 && !v2) {
            throw new IllegalArgumentException("Unsupported version");
        }
        if (v1 && r.idempotencyKey() != null) {
            // Example chooses to forbid unsigned idempotency header in CR-V1.
            throw new IllegalArgumentException("Unexpected idempotency header");
        }
        if (v2 && (r.idempotencyKey() == null
                || !r.idempotencyKey().matches("[A-Za-z0-9._:-]{8,128}"))) {
            throw new IllegalArgumentException("Idempotency key required");
        }

        List<String> lines = new ArrayList<>();
        lines.add(v1 ? "HMAC-REQUEST/CR-V1" : "HMAC-REQUEST/CR-V2");
        lines.add("HMAC-SHA256");
        lines.add(r.method());
        lines.add(r.rawTarget());
        if (v2) {
            if (!"payments-api/prod".equals(policy.audience())) {
                throw new IllegalArgumentException("Wrong audience");
            }
            lines.add("audience:" + policy.audience());
        }
        lines.add("content-type:" + r.contentType());
        lines.add("x-hmac-key-id:" + r.keyId());
        lines.add("x-hmac-canonical-version:" + r.canonicalVersion());
        lines.add("x-hmac-timestamp:" + r.timestamp());
        lines.add("x-hmac-nonce:" + r.nonce());
        if (v2) {
            lines.add("x-idempotency-key:" + r.idempotencyKey());
        }
        lines.add("body-sha256:" + hashHex);
        return String.join("\n", lines).getBytes(StandardCharsets.UTF_8);
    }

    static byte[] expectedMac(KeyPolicy key, byte[] canonical) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(key.secret());
            return mac.doFinal(canonical); // 32 bytes
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException("HMAC provider/key error", e);
        }
    }

    static boolean verifyFullBase64(
            KeyPolicy key, byte[] canonical, String signature) {
        if (signature == null || signature.length() != 44) return false;
        final byte[] received;
        try {
            received = Base64.getDecoder().decode(signature);
        } catch (IllegalArgumentException e) {
            return false;
        }
        if (received.length != 32) return false;
        if (!Base64.getEncoder().encodeToString(received).equals(signature)) {
            return false; // Standard padded Base64, unique representation
        }
        return MessageDigest.isEqual(expectedMac(key, canonical), received);
    }
}
```

**Code limitations:**

- `KeyPolicy` must be loaded from a trusted store: active/verify-only status, expiration, audience, and principal must be checked **before** using the secret. Never build `KeyPolicy` from client headers.
- `SignedInput` assumes the HTTP adapter already checked **duplicate headers**, raw URI/query, and body size limits; otherwise proxies/frameworks can parse differently. Sample CR-V1 **forbids** `Idempotency-Key` to prevent an unsigned business header from appearing unchecked. That is a rule specific to the sample contract.
- Uses `SHA-256(raw body bytes)`, not normalized JSON. Never let a serializer alter body encoding prior to hashing. For large bodies, apply suitable streaming/buffering limits and ensure controllers can still read the body.
- `VersionedCanonicalRequest` handles only **canonicalization and MAC**. A complete verifier must also enforce timestamps, nonces, key status, rate limiting, authorization, and idempotency.

### 7.2 Production Verifier Flow

```java
// Pseudocode: interfaces depend on HTTP framework and infrastructure.
RawHttpRequest raw = adapter.readAndValidateWithinLimits(http);
String keyId = raw.singleHeader("X-HMAC-Key-Id");
String declaredVersion = raw.singleHeader("X-HMAC-Canonical-Version");

// Key metadata is the authoritative source for allowed algorithm/version.
VerificationKey key = keyStore.findVerificationKey(keyId, trustedNow);
if (key == null || !key.canVerifyAt(trustedNow)
        || !key.canonicalVersion().equals(declaredVersion)) {
    rejectUnauthenticated();
    return;
}

SignedInput input = adapter.toSignedInput(raw);
byte[] canonical = VersionedCanonicalRequest.canonicalBytes(
        input, key.canonicalPolicy());

if (!VersionedCanonicalRequest.verifyFullBase64(
        key.canonicalPolicy(), canonical, raw.singleHeader("X-HMAC-Signature"))) {
    rejectUnauthenticated();
    return;
}

// Signed timestamp must fall within trusted server-clock window.
if (!timestampPolicy.accepts(input.timestamp(), trustedNow)) {
    rejectUnauthenticated();
    return;
}

// Fresh nonce must be reserved atomically in shared store.
// Nonce store failure => fail-closed, never proceed to business logic.
if (!nonceStore.reserve(key.id(), input.nonce(), nonceTtlSeconds)) {
    rejectReplay();
    return;
}

// Authentication complete; authorization is a separate step.
AuthenticatedPrincipal principal = identity.fromVerifiedKey(key);
if (!authorization.canInvoke(principal, raw.action(), raw.resource())) {
    rejectForbidden();
    return;
}
executeWithIdempotency(principal, raw);
```

`VerificationKey`, `RawHttpRequest`, `adapter`, and the stores/services in this pseudocode are not built-in JDK APIs. Real implementations must distinguish used nonces from store outages, handle exceptions fail-closed, and create the principal **only after** all authentication checks succeed.

## 8. Migrating Between Canonical Format Versions

### 8.1 Migration Scenario: CR-V1 to CR-V2

1. **Freeze CR-V1:** lock down the active text spec and golden vectors; never silently alter V1 raw target, signed headers, or body hash generation.
2. **Specify CR-V2:** document each new line, why audience/idempotency are required, new key versions, compatibility contract, and exact test vectors.
3. **Provision new keys:** issue `merchant-42:k2026b` with a strong random secret, `cr-v2` metadata, audience, and matching permissions. Keep `k2026a` on `cr-v1` temporarily if needed for migration.
4. **Deploy server first:** enforce exact version per **key ID**; test both paths through the gateway, duplicate headers, nonces, and authorization; do not add fallbacks.
5. **Cut over client:** client uses V2 key, includes signed `Idempotency-Key` and fixed audience, and handles retries with fresh nonce/timestamp while **keeping the same idempotency key for the same business intent**.
6. **Monitor adoption:** track V1/V2 request ratios, signature errors, canonical mismatches, gateway rewrites, and key usage; record secret-free metrics.
7. **Complete transition:** revoke V1 keys, disable V1 verification after the published cutoff, and ensure every replica/gateway receives the updated policy.

There is no requirement to change HMAC-SHA256 when only the signed field set changes. If changing the algorithm simultaneously, plan tag length/encoding and test vectors separately; avoid lumping multiple compatibility bugs into a "try everything until it works" workaround.

### 8.2 When Services Do Not Upgrade Simultaneously

Suppose the gateway understands CR-V2 while the backend lacks V2 support. A CR-V2 request might verify at the gateway while the backend fails to recognize `Idempotency-Key` or audience. Two deployment options exist:

- **Verify at the gateway:** gateway performs full timestamp/nonce enforcement per contract, passing principal and required internal context over a trusted channel; backend enforces authorization and idempotency. Block direct internet calls to the backend.
- **Verify at the backend:** wait until the backend supports CR-V2 before issuing V2 keys; gateway must pass raw requests and signed headers verbatim without rewrites altering canonical bytes.

Never let the gateway verify CR-V2 while the backend executes a **different** resource URI due to mismatched interpretation. If frontends/gateways rewrite paths, ensure identical resource semantics carry through and no path-based authorization checks can be bypassed.

## 9. Proxy/Gateway Issues While Two Versions Coexist

A canonical version changes **rules**; it cannot recover original bytes already mutated by trying a different version.

| Symptom | Risk | Control |
| --- | --- | --- |
| Proxy decodes `%2F` or normalizes `//` | Raw path signed by client differs from path seen by backend; can cause route ambiguity. | Verify before rewrite or forward original raw target over trusted channel and align route/resource checks. |
| Query contains `x=1&x=2`, proxy reorders | MAC mismatch when contract preserves raw query; query parsers across layers may disagree. | Test exact raw `:path`/request-target; never parse and rebuild. |
| Gateway folds duplicate signed headers | Signer and verifier pick different values; risks request smuggling/ambiguity. | Reject duplicate and ambiguous headers at trust boundary. |
| CR-V2 adds `Idempotency-Key` yet gateway regenerates value | MAC mismatch or idempotency header goes unprotected. | Client sends single signed value; gateway preserves it. |
| HTTP/2 to HTTP/1.1 translation | `:authority`/`:path` and `Host` may serialize differently; paths may normalize. | Contract defines signed fields and where raw target/audience are read; test live stack. |
| Gzip body decompressed or JSON parsed/serialized | `SHA-256(raw body)` changes; signature fails despite identical JSON meaning. | Specify signing before/after content transforms and fix the verification point. |
| One replica still runs old CR-V1 policy | Client sees flapping results; expired version may still be accepted. | Roll out policies uniformly, monitor per-node errors, and revoke old keys across all instances. |
| Gateway alters `X-HMAC-Canonical-Version` | HMAC fails or version header mismatches key metadata. | Version header must be singleton and signed; prevent proxies from mutating it. |

If the backend relies on an internal header such as `X-Verified-Client`, the gateway must **strip any client-sent header of the same name**, generate the authenticated context itself, and secure the internal link—e.g., via mTLS or trusted internal identity assertions. Never treat an unauthenticated public header as identity proof.

## 10. Replay, Key Rotation, and Authorization Are Independent of Version Choice

A new canonical format can sign additional critical fields, yet **does not replace** other controls.

### 10.1 Timestamp + Nonce Remain Mandatory Against Replay

In either CR-V1 or CR-V2, clients must sign a timestamp (epoch seconds) and a fresh nonce. The server checks the time window (e.g., ±300 seconds), then reserves the nonce atomically in a shared store:

```redis
SET hmac:nonce:merchant-42:k2026b:4b55f5b2e2fd42fb9dca65b8e6c1d902 1 NX EX 630
```

`NX` ensures only the first request reserves the nonce; `EX` sets TTL atomically. With a symmetric ±300-second window, the interval from earliest acceptance to expiration spans up to 600 seconds; a 630-second TTL is an **illustrative margin** tuned to clock skew, latency, and node scope. The nonce store must be shared across all replicas/verifiers in the same replay domain; store failures must **fail-closed**.

If an application allows **two concurrent keys during rotation**, evaluate **nonce store scoping**. When nonces are strictly scoped per key ID, a client holding two active secrets can sign identical content twice using two keys/nonces. That does not break HMAC; to protect **business** non-duplication, you still need an idempotency key shared across principal and operation, not merely a per-key nonce cache.

### 10.2 Authentication Differs from Authorization

CR-V2 includes a signed audience and protected idempotency header, yet a valid HMAC request from `merchant-42` can still target `/v1/merchants/merchant-99/payments`. The server must **authenticate** principal `merchant-42` and then **authorize** separately: whether that principal has permissions on merchant 99, that operation, limits, and resource state. Never derive principal from a path or header tenant parameter.

### 10.3 Key Rotation vs. Format Versioning

- When **rotating only the secret**, you can issue a new key still pinned to CR-V2 with the same algorithm and tag rules.
- When **changing canonical format**, issue a new key ID pinned to CR-V2 for per-client control.
- When **revoking a key or old format**, never let a request with a "pre-revocation" timestamp restore verification rights for a revoked key.
- Permissions like `payments:create` or tenant access can be revoked **independently** of key lifetime and canonical version.

## 11. Canonical Format Version Test Matrix

Every system needs **golden vectors** per version: raw method, raw request-target, signed headers (including ordering/normalization rules), raw body bytes, body digest, canonical text bytes, HMAC tag bytes, and signature encoding. Client and server tests must assert **exact byte outputs**. Never rely solely on "client signs and verifies with the same library" because both sides can share the same deviation from the contract.

| Case | Scenario | Expectation |
| --- | --- | --- |
| V01 | Key `k2026a` for CR-V1, valid 10-line canonical, valid MAC. | Signature layer verifies while policy still permits the key. |
| V02 | Key `k2026b` for CR-V2, valid 12-line canonical and valid idempotency header. | Signature layer verifies when key/audience are valid. |
| V03 | Change header `cr-v1` to `cr-v2` keeping old key/MAC. | Rejected due to version metadata mismatch and MAC failure. |
| V04 | Key restricted to CR-V2 yet client signs CR-V1 with its own secret. | Rejected by policy; no fallback to V1. |
| V05 | Alter version prefix while keeping remaining lines. | MAC differs; old signature rejected. |
| V06 | CR-V2 missing `Idempotency-Key`. | Rejected due to missing required field. |
| V07 | CR-V2 alters `Idempotency-Key` after signing. | MAC mismatch. |
| V08 | CR-V1 receives `Idempotency-Key` though sample contract forbids it. | Rejected for unsigned/disallowed header in V1. |
| V09 | CR-V2 changes audience from `payments-api/prod` to another target. | Key policy/audience mismatch; blocks cross-service replay. |
| V10 | Reorder query `tag=one&tag=two`. | MAC fails because CR-V1/V2 preserve raw query. |
| V11 | Change `%2F` to `/`, or `+` to `%20`. | MAC fails as raw target changes. |
| V12 | JSON with identical values yet altered whitespace/key order. | Body SHA-256 differs, MAC fails. |
| V13 | Raw UTF-8 body with Vietnamese text and empty body. | All languages produce exact matching digest and UTF-8 canonical per version. |
| V14 | Append trailing LF or swap LF for CRLF. | Canonical bytes differ, MAC fails. |
| V15 | Duplicate or comma-folded `Content-Type` header. | Rejected prior to canonicalization due to ambiguity. |
| V16 | Client declares `HmacSHA1` for an HMAC-SHA256 key. | Never downgrade algorithm. |
| V17 | CR-V1 key passes transition cutoff or is revoked. | Rejected even if MAC was previously valid. |
| V18 | Request within timestamp window yet nonce already used. | Rejected as replay before business logic. |
| V19 | Two replicas receive the same nonce concurrently. | At most one atomic reservation succeeds. |
| V20 | Untrusted verifier clock or unreachable nonce store. | Fail-closed; never run business logic. |
| V21 | Valid HMAC/nonce, principal lacks permission for tenant/resource. | Authentication passes, authorization denies. |
| V22 | Two requests with distinct nonces yet identical intent and `Idempotency-Key`. | Authorization may pass; idempotency blocks duplicate side effects. |
| V23 | CR-V2 traverses gateway URI rewrite / HTTP/2 translation. | Verifier receives exact contract raw target or rejects mismatch; no permission bypass. |
| V24 | Java/Go/Node/Python construct the same CR-V2 vector. | Canonical bytes, raw HMAC tag, and Base64 match bit-for-bit. |
| V25 | Same key probed sequentially against V1 then V2 after initial MAC failure. | Test verifies **no fallback**; strictly one version from metadata. |

### Byte-by-Byte Debugging Before Checking the Signature

When a test fails, isolate the cause in order:

1. **Raw request:** identical method, target, headers (including duplicates and trimming), and raw body bytes?
2. **Version/key policy:** right key, CR-V1 vs. CR-V2, audience, and algorithm?
3. **Body digest:** SHA-256 over which bytes, exact 64 lowercase hex characters?
4. **Canonical text:** line count, ordering, UTF-8 encoding, LF separators, no trailing newline?
5. **MAC bytes:** compute HMAC with test secret, compare against independent golden vector.
6. **Signature transport:** full 32-byte tag, proper standard padded Base64?
7. **Replay and permissions:** timestamp/nonce valid, principal authorized on resource?

Never log **shared secrets**, full signatures, raw requests containing PII, or transaction payloads into production logs. You may log request IDs, controlled key IDs, canonical format version, tag length, error categories, and policy-compliant diagnostic hashes; test vectors with dummy secrets belong in test environments.

## 12. Case Study: An "Optimization" That Altered the Protocol

**Scenario:** An API deployed CR-V1 signing raw target `/v1/payments?tag=b&tag=a`. An engineer optimizes the canonicalizer library by **alphabetically sorting queries** across both V1 and V2. Meanwhile CR-V2 adds `Idempotency-Key`, yet the backend still accepts `cr-v1` requests for all keys so as "not to break old clients." Partners report MAC mismatches behind the gateway, and some requests create duplicate payments.

**Analysis:**

1. **Sorting the query changed CR-V1 signing bytes.** That is a contract change, not a harmless optimization. Keep CR-V1 frozen and, if canonical query sorting is desired, define a **separate CR-V3** with full percent-encoding, duplicate-key, and golden-vector rules.
2. **Allowing every key to fall back to CR-V1 is a downgrade policy.** CR-V2 keys must be pinned to CR-V2. Only explicitly grandfathered old keys get a bounded V1 verification window.
3. **CR-V2 signing `Idempotency-Key` only protects the header from tampering**; the server still needs idempotency keyed by principal/operation/payload to block duplicate transactions when clients retry with freshly signed requests.
4. **The gateway must preserve the raw target** or verify before rewriting. If the gateway sorts queries while the backend signs raw queries, probing multiple versions cannot fix it.
5. Valid HMAC and nonces still require **authorization** checking merchant/tenant, action, and resource, because any party holding a secret can sign new requests.

### Self-Check Questions

1. What is the difference between canonical format version, key version, and HMAC algorithm?
2. Why can adding a `CR-V2` prefix to signed bytes without server-side key/version policy still permit a downgrade?
3. CR-V1 preserves raw queries; should adding query sorting post-release be considered a backward-compatible change?
4. Why is `X-HMAC-Canonical-Version` a client-declared header that must not be trusted to choose policy?
5. Why does CR-V2 take `audience:payments-api/prod` from server metadata rather than an arbitrary internet-supplied `Host`?
6. When a client reorders JSON keys while preserving business data, does `SHA-256(raw body)` change?
7. During key rotation, when can you keep CR-V2 and change only `keyId`/secret?
8. Why is adding an idempotency key to the signature insufficient to stop two fresh requests from creating the same transaction?
9. If the gateway verifies CR-V2, what conditions must the backend enforce to trust the principal and still authorize properly?
10. Which bytes and fields must a complete golden vector contain to verify compatibility between Java and Go implementations?

**Takeaway:** A **canonical format version** defines an **immutable byte-level contract** for signing method, URI, headers, and body. Embed the version in canonical bytes, **pin the version to server-side key metadata**, maintain independent test vectors, and manage version transitions with firm cutoffs. The system still requires **timestamp/nonce replay defense, key rotation management, proxy/gateway testing, and independent authorization**; an exact version is the foundation enabling all those controls to interpret every request identically.

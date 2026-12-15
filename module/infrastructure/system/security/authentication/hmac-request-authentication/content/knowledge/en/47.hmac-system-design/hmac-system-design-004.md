# Choosing a MAC Algorithm for an HMAC Request Authentication System

## 1. Design Problem and Objectives

In an HMAC HTTP request authentication system, each client is provisioned with a **shared secret**. The client constructs a **canonical request** from the HTTP method, URI, protected headers, timestamp/nonce, and potentially the body content or body digest, then computes a *Message Authentication Code* (MAC). The server must reconstruct the exact signed bytes, retrieve the corresponding secret, recompute the MAC, and verify it before executing business logic.

Selecting a MAC algorithm is an architectural decision: it affects security margin, interoperability between Java and partner SDKs, header size, computational cost, key lifecycle, and upgradeability when standards or security policies evolve. Choosing a strong algorithm **does not** fix canonicalization bugs, nonce flaws, or broken authorization.

In this lesson, the system assumes an API gateway, multiple Java/Spring Security instances, clients integrated across multiple languages, and a credential store managing keys by `keyId`.

**Learning objectives:**

- Distinguish a MAC from plain hashes, digital signatures, and encryption.
- Evaluate HMAC-SHA-256, HMAC-SHA-384, HMAC-SHA-512, HMAC-SHA-3, and alternatives against practical requirements.
- Lock down the algorithm format, tag length, shared secret, and canonical request inside a versioned **signing profile**.
- Design policy-driven algorithm selection on the server, prevent downgrade attacks, and manage key rotation.
- Write, test, and operate HMAC verification in Java without losing control over replay, proxies/gateways, or authorization.

## 2. What Does a MAC Protect—and What Does It Not?

A **MAC** is a bounded-size value computed from a message and a secret key. When the algorithm and key are secure, anyone lacking the secret cannot feasibly forge a valid tag for a new message. In HMAC, the underlying primitive is a cryptographic hash function, yet its **keyed** construction and HMAC structure are essential.

| Mechanism | Uses Secret/Key? | Primary Function | Role in HTTP Request Authentication |
| --- | --- | --- | --- |
| `SHA-256(request)` | No | Detects data changes if digest is trusted from another source | **Not a MAC**: anyone can recompute the hash after tampering with the request |
| `HMAC-SHA-256(secret, request)` | Shared secret | Verifies integrity and possession of the secret | Fits client/server pairs sharing a symmetric key |
| Digital signatures (Ed25519, ECDSA, RSA-PSS) | Private/public key pair | Signature verifiable via public key | Fits when you do not want the server holding a shared secret capable of forging client signatures |
| AES-GCM/AEAD | Symmetric key and nonce | Authenticated encryption protecting confidentiality and integrity | Not a drop-in replacement for MACs over plaintext HTTP requests |
| `SHA-256(body)` inside an HMAC'd canonical request | Unkeyed body hash + full-request HMAC | Binds body bytes to the request signature | Appropriate when the server **recomputes** the digest from the actual received body |

HMAC does not encrypt the payload. HMAC also does not prove the signer is a specific individual: if the shared secret leaks, an attacker can generate valid MACs. Because both client and server know the secret, HMAC does not provide **non-repudiation** in the sense of digital signatures.

After authentication, you still must check whether the client is permitted to call the route, read the tenant, or perform the action. A valid signature is an input to **authentication**; the permission check is a separate **authorization** decision.

## 3. Algorithm Selection: What Is the Practical Default?

For a new HTTP HMAC protocol needing broad compatibility across Java, gateways, and SDKs, **HMAC-SHA-256 with a full 32-byte tag** is a sensible default. It is widely supported, provides strong security when paired with a high-entropy random secret, and adds modest header overhead.

| Candidate | Full MAC Length | Strengths | Considerations |
| --- | ---: | --- | --- |
| **HMAC-SHA-256** | 32 bytes / 256 bits | Broad support; convenient in Java/SDKs; strong default profile | Still requires proper canonicalization, key entropy, and nonce governance |
| **HMAC-SHA-384** | 48 bytes / 384 bits | May satisfy specific SHA-2 family policy requirements | Longer tag; verify compatibility, performance, and provider support |
| **HMAC-SHA-512** | 64 bytes / 512 bits | Available in many libraries; good throughput on some 64-bit platforms | Larger headers; does not make a system safer if secrets or protocols remain weak |
| **HMAC-SHA3-256** | 32 bytes / 256 bits | SHA-3 hash family independent of SHA-2 | Verify provider and SDK support; not an alias for HMAC-SHA-256 |
| **HMAC-SHA-1** | 20 bytes / 160 bits | May appear in legacy integrations | Do not select for new designs; plan deprecation if in use |
| **HMAC-MD5** | 16 bytes / 128 bits | Found only in very old systems | Avoid in new designs; prioritize removal |

**Note on SHA-1:** Collision attacks on SHA-1 **do not automatically** imply practical key recovery or forgery on HMAC-SHA-1 at the same cost. Nevertheless, HMAC-SHA-1 is a legacy option with narrower security margin and weaker policy acceptance; there is no good reason to introduce it in a new HMAC protocol when HMAC-SHA-256 is readily available.

HMAC-SHA-512 is not "twice as secure" simply because its output is 512 bits. Practical security is constrained by secret entropy, transmitted tag length, allowed verification attempts, hash security, and implementation flaws. Picking a larger algorithm while keeping a guessable secret or an unchecked nonce fails to address root causes.

### 3.1. Decision Criteria for a Specific System

1. **Security requirements and organizational policy:** identify target strength, algorithms approved for the deployment environment, and compliance constraints. If a FIPS provider is needed, verify the *specific provider and mode of operation*, rather than inferring compliance from the algorithm name alone.
2. **Compatibility:** verify whether Java, Node.js, Go, Python SDKs, embedded devices, API gateways, and runtimes all support the exact same MAC. Confirm exact algorithm identifiers in each library.
3. **Signing contract stability:** both sides must agree on every canonical byte and MAC encoding. In practice, this causes more outages than choosing between SHA-256 and SHA-512.
4. **Tag length and header size:** weigh Base64/hex encoding, proxy header limits, and whether intentional tag truncation is ever needed.
5. **Performance:** benchmark with realistic request sizes, signatures/sec, and CPU budgets—including canonicalization, body digests, key lookups, and nonce-store calls. Never decide from a standalone hash microbenchmark alone.
6. **Changeability:** establish `profileVersion`, key metadata, legacy algorithm retirement mechanisms, and cross-language test vectors upfront.

### 3.2. Can Other MACs Replace HMAC?

**AES-CMAC**, **KMAC**, **GMAC**, keyed **BLAKE3**, or **Poly1305** appear in purpose-built protocols. They are **not aliases for HMAC** and carry distinct assumptions, tag formats, key-usage rules, and implementation constraints. For instance, GMAC and Poly1305 impose strict nonce/key uniqueness requirements in many modes. Never swap algorithms simply by changing `Mac.getInstance` without redesigning key formats, nonces, tags, and signing profiles.

When the problem is authenticating HTTP requests with a shared secret, HMAC-SHA-256 is far easier to verify reliably than inventing a custom MAC from concatenation like `SHA256(secret || message)`. **Never invent your own MAC construction** from raw hashes, AES, or XOR.

## 4. Secrets, Tags, and Practical Security Margins

### 4.1. Shared Secret Quality

A pragmatic recommendation for new HMAC-SHA-256 deployments is **32 cryptographically random bytes (256 bits)** generated by a CSPRNG, isolated per client and environment. HMAC accepts various key lengths; 32 bytes here is a straightforward default policy, not a rigid JCA constraint.

In Java:

~~~java
import java.security.SecureRandom;

byte[] newSecret = new byte[32];
new SecureRandom().nextBytes(newSecret);
// Store in KMS/secret manager safely; never log or embed in source code.
~~~

Never use client names, human passwords, timestamps, predictable UUIDs, or hardcoded strings as secrets. Never share a secret across customers or between production and test environments. Assign a non-secret `keyId` to look up credentials while keeping the secret material confidential under clear provisioning, revocation, and rotation workflows.

In HMAC, keys longer than the hash block size are hashed down per the specification; arbitrarily lengthening a string adds zero entropy if the generation source is predictable. If keys must be derived from a master secret, use a proper KDF with **domain separation** by purpose, client, and environment; never ad-hoc hash strings to "split keys."

### 4.2. Tag Length and Encoding

HMAC-SHA-256 outputs **32 bytes**. New systems should transmit the full tag:

- Standard Base64: 44 padded characters for a 32-byte output.
- Hex: 64 characters; increases header size relative to Base64 but is easy to inspect.

Standardize on standard vs. URL-safe Base64, padding rules, hex casing, and malformed-input rejection. Never compare MACs as character `String`s: **decode to bytes**, check exact length, and compare using a constant-time-style API.

A **truncated MAC**—such as the first 16 bytes of HMAC-SHA-256—can be used if both sides agree on the profile and the threat model permits it. For a `t`-bit tag under secure MAC assumptions, the single-guess probability is roughly `2^-t`; repeated attempts and rate limits determine cumulative risk. Typical public request-authentication designs rarely need to save 16 bytes badly enough to truncate the tag.

Never perform "prefix matching up to the client-supplied length." If the profile specifies a 32-byte tag, a 1-byte or 8-byte tag must be rejected immediately. If the profile specifies 16-byte truncation, compare **exactly 16 defined bytes** and enforce profile selection via server policy.

### 4.3. Secret Rotation and Algorithm Binding

Each credential record should store `keyId`, owner/client, allowed algorithm or profile list, validity start/end timestamps, and state `active/rotating/revoked`. When migrating algorithms, prefer **issuing a new key bound to the new profile**, rather than letting one secret operate indefinitely across multiple protocols.

On secret compromise, revoke the affected key immediately even during a planned rotation overlap window. Reject requests from revoked keys, and never resurrect legacy credentials during a rollback.

## 5. Binding the MAC to Canonical Request and Signing Profile

A MAC algorithm is only secure if **all information affecting request semantics** is covered by the signing contract. The profile must specify:

| Contract Field | Illustrative Example | Purpose |
| --- | --- | --- |
| Profile/version | `HMAC-HTTP-V1` | Prevents cross-protocol signature reuse within the system |
| Algorithm | `HMAC-SHA256` (JCA `HmacSHA256`) | Selects a single MAC; stops parser guessing |
| `keyId` | `client-a-key-2026-01` | Associates the request with key metadata and client |
| HTTP method | `POST` | Prevents changing `GET` to `POST` under the same MAC |
| Canonical URI/query | `/orders?currency=VND&page=2` | Preserves path/query semantics before proxy transforms |
| Timestamp | `2026-11-28T06:00:00Z` | Bounds the request acceptance window |
| Nonce | `d4c7ae80e15b` | Detects reuse within the window |
| Signed headers | e.g., `content-type`, `x-hmac-timestamp` | Prevents tampering with meaningful headers |
| Body digest | SHA-256 of **actual received body bytes** | Binds payload to signature; verifier must recompute digest |

Suppose the system defines profile `HMAC-HTTP-V1` using HMAC-SHA-256 with an **illustrative** canonical string:

~~~text
HMAC-HTTP-V1
HMAC-SHA256
client-a-key-2026-01
POST
/orders?currency=VND&page=2
x-hmac-timestamp:2026-11-28T06:00:00Z
x-hmac-nonce:d4c7ae80e15b
content-type:application/json
body-sha256:<lowercase-hex-sha256>
~~~

This is an **application-defined format**, not a universal standard for all HMAC APIs. A real contract must nail down UTF-8, `LF` line breaks, trailing newline presence, query ordering and canonicalization, percent-encoding, duplicate headers, header whitespace, empty bodies, and post-proxy paths. Markers like `<lowercase-hex-sha256>` are placeholders.

If the body digest travels in a separate header, the verifier **must hash the received body itself** and compare it to the signed digest. Including a client-sent digest header in the MAC without re-checking the actual payload proves nothing about the received body.

### 5.1. Do Not Let a Request Header Dictate Algorithm Policy

Suppose a request carries:

~~~http
Authorization: HMAC keyId="client-a-key-2026-01",alg="HMAC-SHA256",signature="<base64>"
X-HMAC-Timestamp: 2026-11-28T06:00:00Z
X-HMAC-Nonce: d4c7ae80e15b
~~~

The scheme name and header syntax above are illustrative. The raw HTTP `alg` field is **untrusted**. The server may use it as a parser hint, yet must look up the **permitted profiles/algorithms** in the credential store and verify the requested value matches policy. Never accept arbitrary client-chosen algorithms or dynamically instantiate class/provider names from caller input.

If a profile supports only HMAC-SHA-256, the simplest choice is **omitting the `alg` header altogether**: the version fixes the algorithm. If algorithm agility is needed, design explicit versioned profiles and bind the algorithm/version identifier in the signed data or separate keys/profiles so `HMAC-SHA256` cannot be swapped to another variant and accepted.

Verification rule: **commit to a single profile before computing the MAC; if verification fails, reject rather than retrying a weaker algorithm**. Also reject duplicate, conflicting headers or two profiles sent in one request unless explicitly allowed by contract.

### 5.2. Replay Protection Is Independent of the Algorithm

HMAC-SHA-512 has a longer tag than HMAC-SHA-256, yet neither stops an attacker from **resending an identical signed request**. You must still sign timestamp/nonce in the canonical request, bound clock skew, and claim the nonce via an **atomic insert-if-absent** operation in a store shared across instances.

Scope nonces to the trusted credential/client and retain them at least for the full timestamp acceptance window plus allowed clock skew. If a credential temporarily spans old and new profiles, avoid splitting nonce namespaces by algorithm in a way that permits reusing the same nonce across profiles. Only claim nonces on requests with valid MACs so outsiders cannot exhaust or poison nonces with forged requests.

## 6. Decision Process for Choosing a MAC

An ADR (*Architecture Decision Record*) for an HMAC system might document:

| Decision | Illustrative Choice |
| --- | --- |
| Problem | Client-to-server HTTP request authentication with shared secrets |
| Default algorithm | `HMAC-SHA256`, JCA `HmacSHA256` |
| Tag | Full 32 bytes, standard padded Base64 |
| Secret | 32 CSPRNG bytes, isolated per client/environment |
| Signing contract | `HMAC-HTTP-V1`, specifying method, canonical URI/query, signed headers, body digest, timestamp, nonce |
| Replay | Bounded timestamp window; distributed nonce store with atomic insert |
| Interoperability | Golden vectors for Java + SDKs, gateway, HTTP/1.1 and HTTP/2 |
| Algorithm agility | New version + key metadata + bounded migration window |
| Revocation | Stateful `keyId`; revoked keys always rejected |
| Authorization | Permission checks derived from authenticated principal, never inferred from MAC |

Process:

1. Identify trust boundaries, secret holders, affected routes, and compliance needs.
2. Select HMAC-SHA-256 unless specific constraints mandate another MAC family; confirm all target platforms support it.
3. Publish a versioned canonical request and wire format document **before** releasing SDKs.
4. Generate secrets safely; design key metadata, revocation, and rotation.
5. Publish golden vectors with canonical bytes, test secrets, and expected MACs; test cross-language.
6. Benchmark performance on realistic requests through the gateway, including body digest and nonce store.
7. Establish a migration process for new profiles/keys, tracking adoption and sunset dates.

Never pick a MAC based on output length alone. If the bottleneck is the nonce store or canonicalizing 10 MB bodies, switching from HMAC-SHA-256 to HMAC-SHA-512 will not address the real bottleneck.

## 7. Java: Computing and Verifying Profile-Compliant HMAC-SHA-256

The example below uses Java 17 and JCA **strictly to compute/compare the MAC** over already-canonicalized `canonicalRequestBytes`. It does not infer algorithms from headers, parse URIs, or manage nonces. Those responsibilities belong to the surrounding request authenticator.

~~~java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacSha256Mac {
    private static final String JCA_NAME = "HmacSHA256";
    private static final int FULL_TAG_LENGTH = 32;

    private HmacSha256Mac() {}

    public static byte[] compute(byte[] sharedSecret, byte[] canonicalRequestBytes)
            throws GeneralSecurityException {
        if (sharedSecret == null || sharedSecret.length == 0
                || canonicalRequestBytes == null) {
            throw new IllegalArgumentException("Invalid HMAC inputs");
        }

        // Instantiate Mac per computation; never share mutable Mac
        // instances concurrently across requests or threads.
        Mac mac = Mac.getInstance(JCA_NAME);
        mac.init(new SecretKeySpec(sharedSecret, JCA_NAME));
        return mac.doFinal(canonicalRequestBytes);
    }

    public static boolean verify(
            byte[] sharedSecret,
            byte[] canonicalRequestBytes,
            String signatureBase64) throws GeneralSecurityException {

        if (signatureBase64 == null || signatureBase64.length() != 44) {
            return false; // Profile requires standard padded Base64.
        }

        byte[] provided;
        try {
            provided = Base64.getDecoder().decode(signatureBase64);
        } catch (IllegalArgumentException invalidEncoding) {
            return false;
        }
        if (provided.length != FULL_TAG_LENGTH) {
            return false;
        }

        byte[] expected = compute(sharedSecret, canonicalRequestBytes);
        return MessageDigest.isEqual(expected, provided);
    }
}
~~~

**Analysis:**

- `Mac.getInstance("HmacSHA256")` uses HMAC-SHA-256 available across Java providers. `SHA-256` is not a valid substitute name for `HmacSHA256` in the `Mac` API.
- `compute` takes finalized **canonical bytes**. If the client signs UTF-8 and the server silently converts using another charset, identical secrets produce different MACs.
- `Base64.getDecoder()` expects standard Base64. Checking 44 characters and 32 bytes reflects a padded profile; production code should also verify **exact/canonical** Base64 grammar if non-canonical encodings of the same tag must be rejected.
- `MessageDigest.isEqual` compares digest bytes to minimize position-based timing leaks; the prior fixed tag-length check is intentional.
- `Mac` is stateful: do not share one instance concurrently across requests without synchronization/thread-safe design.
- `sharedSecret` comes from a credential store after verifying `active` state, scope, owner, and allowed profile. Never take secrets or algorithms from client-supplied headers.
- JCA/secret-store exceptions must map to controlled infrastructure errors without leaking keys, internal algorithms, or signed data in HTTP responses or logs.

This snippet lacks the components required for a complete **HTTP authentication filter**: strict `Authorization` parsing, canonical path/query, body digest, timestamp window, nonce store, auditing, key revocation, client blocking, and authorization. Do not drop this snippet into a controller and treat it as complete protection.

### 7.1. Independent Golden Vector for HMAC-SHA-256

To verify the primitive and encoding before testing HTTP canonicalization, use a standard HMAC-SHA-256 test vector:

~~~text
key (hex): 0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b
message (UTF-8): Hi There
HMAC-SHA-256 (hex):
b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7
~~~

This is a **primitive test vector** (secret intentionally public for testing), never a production secret. Follow up with a second test vector for a **complete canonical HTTP request**, covering method, URI, signed headers, body bytes, timestamp, nonce, canonical string, and known MAC. Passing primitive vectors does not prove the HTTP system signs properly.

## 8. Placing the MAC Within System Architecture

~~~mermaid
flowchart TD
    A[Client with shared secret] --> B[Build canonical request & HMAC tag]
    B --> C[HTTPS + gateway/WAF]
    C --> D[HMAC request parser / profile selector]
    D --> E[Look up keyId & profile in credential store]
    E --> F{Key active & profile valid?}
    F -- No --> G[401 - generic auth error]
    F -- Yes --> H[Build canonical bytes + compute HMAC]
    H --> I{MAC valid & body digest matches?}
    I -- No --> G
    I -- Yes --> J[Timestamp + distributed nonce store]
    J --> K{Fresh & nonce unused?}
    K -- No --> G
    K -- Yes --> L[Create trusted principal]
    L --> M[Client blocks / authorization]
    M --> N{Authorized?}
    N -- No --> O[403 Forbidden]
    N -- Yes --> P[Business processing]
~~~

**Proxy/gateway:** pinpoint where the canonical URI is signed. A gateway may rewrite paths, queries, hosts, encodings, or bodies. If the verifier sits at the backend, ensure it receives the exact representation the client signed; original request-target metadata is trustworthy only when forwarded by the gateway over a protected internal channel after stripping external caller headers. If the gateway authenticates centrally and forwards a principal, downstream services must trust only verified gateway-issued identities and reject forged headers arriving directly from the Internet.

**Body:** for large payloads, computing the body digest can cost more than computing the HMAC over the short canonical string. The verifier must compute the body hash from actual payload bytes per contract, using bounded streaming/buffering so memory is not exhausted and the body remains intact for the controller.

**Security ordering:** verify signature, timestamp/nonce, credential state, and block policies before executing side effects; only then make authorization decisions. A valid HMAC request can still receive `403` due to missing permissions. Requests using revoked keys must be rejected even if the MAC computes cleanly.

**HTTP statuses/observability:** `401` typically covers invalid credentials/MACs, `403` covers valid principals lacking permissions or blocked, and `429` covers rate limits. Return generic errors externally; internal audits/metrics should distinguish `BAD_PROFILE`, `KEY_REVOKED`, `INVALID_MAC`, `REPLAY`, and `AUTHORIZATION_DENIED` without logging secrets or full signatures.

## 9. Algorithm Agility: Changing Algorithms Without Downgrade

Choosing HMAC-SHA-256 today does not lock the system to one algorithm forever. However, "supporting every algorithm via a request header" is an anti-pattern.

### 9.1. Controlled Migration Pattern

1. Define a new profile, such as `HMAC-HTTP-V2`, specifying the new algorithm, signature format, and explicit canonical request.
2. Provision new `keyId`/shared secrets for upgraded clients. Bind credential metadata to allowed profiles; old keys do not automatically gain rights to the new algorithm.
3. Deploy servers supporting both `V1` and `V2`, selecting **exactly one profile** per request under policy without falling back when a MAC fails.
4. Canary selected clients, comparing golden vectors and outcomes across all gateways and regions.
5. Switch clients/keys to `V2-only`, monitor V1 share, and publish a sunset date.
6. Revoke V1 keys on schedule and remove legacy code/credentials after the support window closes. On key leak, revoke immediately regardless of migration timelines.

While two profiles temporarily share a credential, guard against **cross-profile replay** and bind profile/algorithm inside signed data. Prevent `V1` and `V2` from interpreting the same byte sequence with two different business meanings.

### 9.2. When an Algorithm Is Unavailable

A Java provider or SDK might lack `HmacSHA3-256` even when supporting `HmacSHA256`. That is a compatibility failure to catch at startup/canary, never a reason to silently fall back to `HmacSHA1` or skip MAC verification. The server permits only configured profiles, and if the required profile cannot be verified, it must **reject requests or refuse startup** by design.

Switching providers also requires re-checking test vectors and environment limits: matching algorithm names are insufficient if canonical bytes, encodings, or tag truncation differ.

## 10. Testing to Validate Algorithm Choices

| Test Case | Condition | Expected Outcome |
| --- | --- | --- |
| Primitive vector | Key and message from Section 7.1 | HMAC-SHA-256 hex matches exactly |
| Valid MAC | Active key, valid canonical bytes, full 32-byte Base64 tag | Authentication passes, proceeds to anti-replay & authorization |
| Wrong secret | Use secret from another client | `401`; no principal issued |
| Wrong method | Change `POST` to `GET` after signing | MAC mismatch |
| Wrong URI/query | Alter a query param or path | MAC mismatch |
| Wrong signed header | Alter timestamp, nonce, or signed header | MAC mismatch |
| Wrong body | Alter body bytes while keeping old body digest | Rejected due to body digest mismatch |
| Short tag | Send only a MAC prefix when profile mandates 32 bytes | Rejected, no prefix comparison |
| Malformed tag encoding | Invalid Base64 or variant disallowed by profile | Rejected |
| Spoofed profile | Client sends `alg=HMAC-SHA512` when key allows only V1/SHA256 | Rejected per policy |
| Downgrade | Invalid V2 MAC then retry as V1 | No V1 fallback |
| Revoked key | Valid MAC computed with revoked secret | `401`, no principal issued |
| Stale timestamp | Valid HMAC, timestamp outside window | Rejected |
| Replay | Valid MAC, already-claimed nonce | Reuse rejected |
| Multi-instance | Nonce claimed on node A, duplicate sent to node B | Node B also rejects |
| Gateway rewrite | Path/query/body differ pre- and post-proxy | Verify exact contracted representation; detect mismatches |
| Missing permissions | Valid HMAC, client lacks tenant/route access | `403` from authorization |
| Key rotation | Old/new keys co-allowed during overlap window | Follows policy; revoked keys always rejected |
| Provider/SDK | Same golden vectors on Java and partner SDKs | Identical MAC bytes for identical key/canonical message |
| Performance | Benchmark small/large requests at target load | Meets SLOs; understand MAC, digest, key lookup, nonce store costs |

Add adversarial tests for duplicate queries/headers, variant percent-encodings, empty bodies, malformed UTF-8, spoofed proxy forwarding headers, and varying MAC lengths. Also assert **side effects**: requests failing MAC or replay must never create transactions, export data, or enqueue jobs.

### Issues Often Misattributed to the Algorithm

- **Mass signature errors after a proxy update:** likely caused by URI/query/body rewrites, not because HMAC-SHA-256 is "flaky."
- **Validly signed client calling unauthorized APIs:** an authorization bug, not solved by switching to SHA-512.
- **Repeated requests still accepted:** fix timestamp/nonce store/idempotency, not MAC length.
- **Secret leaked:** must revoke/rotate credentials and investigate; upgrading tags from 256 to 512 bits does not restore secrecy.
- **CPU spike after adding HMAC:** profile body digesting, JSON serialization, cache misses, secret manager calls, and replay store RTT before changing algorithms.

## 11. Implementation Checklist and Final Decision

- [ ] Goal is HTTP request authentication with a shared secret, so MAC fits the threat model.
- [ ] Profile algorithm is explicitly finalized, preferring **HMAC-SHA-256** absent special requirements.
- [ ] Secrets come from a CSPRNG, isolated per client/environment, stored safely with lifecycle/rotation/revocation.
- [ ] Full 32-byte tag or **approved fixed truncated length**, with encoding strictly defined.
- [ ] Signing profile is versioned with algorithm binding, canonical method/URI/query/headers/body, and domain separation.
- [ ] Key metadata governs permitted profiles; client `alg` headers never dictate algorithm policy.
- [ ] No MAC fallback on verification failure; reject conflicting headers, duplicates, and unsupported profiles.
- [ ] Compare MACs at byte level using an appropriate API; never log secrets, raw signatures, or sensitive data.
- [ ] Timestamp and nonce are signed; replay store is atomic and shared across instances/regions.
- [ ] Gateway/proxy/SDK share golden vectors and end-to-end tests covering raw URI, signed headers, and body bytes.
- [ ] Revoked keys are rejected; client blocks and authorization operate independently.
- [ ] Realistic load benchmarks, algorithm agility plan, canary, sunset, and safe rollback are established.

**Design conclusion:** For most shared-secret HMAC APIs, start with **HMAC-SHA-256, 32-byte random secrets, full 32-byte tags, and a fixed versioned signing profile**. Ensure both sides produce identical canonical bytes, enforce nonces/timestamps, manage keys properly, and authorize after authentication. When new requirements force an algorithm change, execute it via explicit profile and credential policies tested across systems without silent downgrades.

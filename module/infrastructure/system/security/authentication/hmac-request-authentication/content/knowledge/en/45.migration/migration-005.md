# Dual Signing: Concurrent HMAC Signing During Migration

## 1. What Problem Does Dual Signing Solve?

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, the client uses a **shared secret** to compute an HMAC over a **canonical request** consisting of HTTP method, URI, headers, and/or body per the signing contract. The server looks up the key, reconstructs the exact canonical bytes, and verifies the signature. The system also uses timestamp/nonce anti-replay, manages key rotation, traverses proxies/gateways, and separates **authentication** from **authorization**.

When changing **keys**, **HMAC algorithms**, **signature formats**, **canonicalization**, or the set of signed headers, clients and servers usually cannot switch simultaneously. Partners run multiple SDK versions, multiple regions, and gateway infrastructure; an abrupt cutover can cause legitimate requests to be rejected. Conversely, if the server accepts both old and new protocols indefinitely, attackers can choose the weaker protocol.

**Dual signing** is a technique where the client generates **two independent signatures for the same request** during migration: one per the legacy contract (V1) and one per the new contract (V2). The server verifies each signature against its corresponding key/version/canonical contract, then decides acceptance based on a **server-side migration policy**. *Shadow verification* can be used beforehand to measure compatibility before actually enforcing V2.

Three goals:

1. **Controlled compatibility:** legacy clients are supported for a bounded window while upgraded clients prove they can sign V2.
2. **No downgrade:** once the server requires V2, stripping V2 headers, altering versions, or sending only V1 **cannot** get a request accepted.
3. **No duplicate execution:** two signatures are **two proofs on one request**, not two business requests; replay protection and idempotency must behave consistently.

Dual signing is typically suited to migrations changing keys or canonical request structure. It is not a default requirement of HMAC, nor is it a way to "patch" a compromised legacy protocol: if a V1 shared secret is leaked, **revoke it immediately** rather than maintaining a V1 acceptance window solely to avoid disruption.

## 2. Distinguishing Commonly Confused Concepts

| Term | Behavior | Risk if misapplied |
|---|---|---|
| **Dual signing** | Client sends both V1 and V2 HMACs for the **same** method, URI, headers/body. | If the server accepts either unconditionally, weak V1 remains an entry vector. |
| **Dual verification** | Server can verify V1 and V2; client may send only one version. | Requires per-client/phase policy, never global `verify(v1) OR verify(v2)`. |
| **Shadow verification** | Server still decides on V1 while measuring V2 results when sent. | `shadow V2 PASS` grants no authority; this phase **still** relies on V1 security. |
| **Dual-required** | Upgraded clients must present **both** valid signatures. | Increases availability dependency on both keys; use only briefly for clear purpose. |
| **New-only** | Server authenticates solely via V2; V1 is no longer valid for acceptance. | If rollback automatically reopens V1, migration fails its anti-downgrade goal. |
| **Key rotation** | Transitions secrets/key versions, potentially keeping algorithm/canonical contract unchanged. | Overlap grace periods must never apply to keys `REVOKED` for suspected compromise. |

A system can **read** two signatures while **requiring** only one, or it can **require** both; those are distinct decisions. This lesson uses explicitly named phases to avoid confusing "server understands V2" with "client is protected by V2."

## 3. Threat Model and Mandatory Invariants

### 3.1. How migrations are exploited

- **Signature stripping:** an intermediary removes `X-Hmac-V2-Signature` while leaving a still-valid V1 signature.
- **Metadata downgrade:** modifying `X-Hmac-Contract` from `dual-v1-v2` to `v1`, or swapping key/version to trigger a legacy branch.
- **Cross-client/key confusion:** using tenant A's secret or a different key version to verify a request claiming tenant B.
- **Canonicalization mismatch:** client signs raw URI while proxy decodes/rewrites path or alters `Content-Type`/body; each verifier checks different bytes.
- **Cross-branch replay:** the same request/nonce is accepted once via V1 and a second time via V2 if each verifier keeps a separate nonce store.
- **Policy race:** node A is already `NEW_ONLY` while node B is still `LEGACY_ONLY`; attackers target node B or an older gateway.
- **Silent algorithm fallback:** verifier tries every secret or algorithm until one MAC matches, inadvertently accepting a weaker path.

### 3.2. Invariant rules

1. **Server determines phase:** never let client-supplied headers pick the authentication mode. Phase must come from an authoritative configuration/registry per tenant, client, and endpoint, with controlled revisions/rollouts.
2. **V2 is an independent proof:** use new key material, algorithms, and explicitly identified canonical contracts; do not merely rename headers while reusing the same secret and claiming two independent layers.
3. **One request, one identity:** both signatures must bind the same method, raw target, body bytes, client, timestamp, and nonce per contract. Fields omitted by V1 must be protected by V2 and trusted only when the phase requires V2.
4. **No mixing principals:** a valid V1 signature from client A and a valid V2 signature from client B must never combine into one authentication. Key lookup must verify ownership and key state.
5. **Shared replay guard:** nonces are marked **once atomically** at the appropriate client/scope level after all required signatures validate; never trigger duplicate business processing.
6. **Revocation overrides migration:** a `REVOKED` key must never be retried during grace periods, rollbacks, or fallbacks, even if its HMAC computes correctly.
7. **Independent authorization:** V1 and V2 prove only possession of secrets. The authenticated principal must still pass role/scope/tenant/resource authorization.

## 4. Illustrative Contract: Signing the Same Request with V1 and V2

This example uses a hypothetical API `POST /v1/orders`, not a universal HMAC standard. Header names, canonical strings, and versions below are an **illustrative training contract**. Production systems must use the existing policy agreed among client, server, and gateway.

### 4.1. Request transmitted

```http
POST /v1/orders?store=vn&order=A-42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 34
X-Client-Id: merchant-01
X-Hmac-Contract: dual-v1-v2
X-Hmac-V1-Key-Id: key-old-001
X-Hmac-V1-Signature: hmac-sha256=ae3955ed0b353ec68ab9c7661e23eeb5fb19b359753ff75b4341cf5f28a7e82a
X-Hmac-V2-Key-Id: key-new-002
X-Hmac-V2-Signature: hmac-sha256=92d051419d9ecbeb06ffcee4b0036e975fb259002fb775963581a5a407a35b45
X-Timestamp: 1735689600
X-Nonce: n-dual-0001

{"orderId":"A-42","amount":150000}
```

In this example:

- The body is **34 ASCII/UTF-8 bytes**, no BOM, no trailing newline: `{"orderId":"A-42","amount":150000}`.
- The raw request target is `/v1/orders?store=vn&order=A-42`. Do not reorder query params, percent-decode, or normalize.
- Timestamp `1735689600` = **2025-01-01 00:00:00 UTC**, fixed as a golden vector. HTTP integration tests checking freshness require a **fake clock** or freshly generated timestamp/nonce and re-signing; never reuse old fixtures in production.
- V1 and V2 use **two distinct secrets**, both owned by `merchant-01`, each with its own version/ownership/state. Test secrets must not be used in production.
- `Host` and the two signature headers are **excluded** from the sample signed inputs. Avoid putting a signature header into its own canonical text, which creates circularity. Real contracts may sign `Host` if formatting and proxy behavior are explicitly defined.

### 4.2. Canonical V1 contract

V1 is an illustrative legacy format: it signs method, raw path/query, client ID, timestamp, nonce, and body SHA-256, but **does not sign `Content-Type` or key identifiers**.

```text
HMAC-LEGACY-1
POST
/v1/orders?store=vn&order=A-42
client:merchant-01
timestamp:1735689600
nonce:n-dual-0001
body-sha256:c1943e1e11399b431ce00a8c991dd346cf656f38998b845e96c8447ba2c25846
```

### 4.3. Canonical V2 contract

V2 adds a distinct domain/version marker and signs the exact headers defined in the contract. Header lines use lowercase names sorted in ASCII order as shown below, retaining only contract-allowed ASCII values; this example has no OWS requiring trimming.

```text
HMAC-NEW-2
POST
/v1/orders?store=vn&order=A-42
content-type:application/json
x-client-id:merchant-01
x-hmac-contract:dual-v1-v2
x-hmac-v1-key-id:key-old-001
x-hmac-v2-key-id:key-new-002
x-nonce:n-dual-0001
x-timestamp:1735689600
body-sha256:c1943e1e11399b431ce00a8c991dd346cf656f38998b845e96c8447ba2c25846
```

V2 signs `X-Hmac-Contract` and **both key IDs** to lock migration semantics at the request level. V1 omits `Content-Type`, so accepting V1 alone provides **no** protection for that header. Under `DUAL_REQUIRED`, altering `Content-Type` causes V2 to mismatch; requiring both signatures blocks the request. Under `SHADOW_V2`, while the server still decides via V1, legacy risks remain unmitigated: shadow only measures and is not an attack prevention control.

When moving to `NEW_ONLY`, the new contract might require `X-Hmac-Contract: v2-only` and **re-signing V2** with that value, dropping `X-Hmac-V1-Key-Id` from canonical V2 if the new contract omits it. That is **a distinct canonical V2 variant requiring its own fixture**, not reusing the `dual-v1-v2` signature above. Contract variations must be explicitly versioned to avoid canonical ambiguity.

### 4.4. Byte-level golden vectors

All values below are computed over **BOM-free** UTF-8 canonical bytes joined with LF (`\n`), with **no trailing LF**.

| Component | Golden value |
|---|---|
| Body Base64 | `eyJvcmRlcklkIjoiQS00MiIsImFtb3VudCI6MTUwMDAwfQ==` |
| Body bytes | `34` |
| Body SHA-256 hex | `c1943e1e11399b431ce00a8c991dd346cf656f38998b845e96c8447ba2c25846` |
| Secret V1 (test UTF-8) | `test-v1-migration-only-2026` |
| Secret V1 Base64 | `dGVzdC12MS1taWdyYXRpb24tb25seS0yMDI2` |
| Secret V2 (test UTF-8) | `test-v2-migration-only-2026` |
| Secret V2 Base64 | `dGVzdC12Mi1taWdyYXRpb24tb25seS0yMDI2` |
| Canonical V1 bytes | `184` |
| Canonical V1 SHA-256 | `58e6f66e14a491e657b6b383457cc9417350b711474e246fcd6663ba6d4c4e2c` |
| HMAC-SHA256 V1 | `ae3955ed0b353ec68ab9c7661e23eeb5fb19b359753ff75b4341cf5f28a7e82a` |
| Canonical V2 bytes | `305` |
| Canonical V2 SHA-256 | `c1cbc0b61bf65046481d48ca133742a0c8267ed11b31ad024b4e4261bf250a68` |
| HMAC-SHA256 V2 | `92d051419d9ecbeb06ffcee4b0036e975fb259002fb775963581a5a407a35b45` |

Golden vectors help isolate failure classes:

1. **Wrong body hash:** client/server disagree on raw body bytes, a serializer rewrote JSON, or a proxy altered the body or added a newline.
2. **Wrong canonical hash with matching body:** different line ordering, header normalization, method, URI, LF/CRLF, or contract version.
3. **Matching canonical hash with wrong HMAC:** differing secret material, key ID, algorithm, or signature encoding/formatting.
4. **Both MACs valid yet authentication rejected:** phase policy, revoked key, timestamp/nonce, or revocation gate; **not an algorithm bug**.

## 5. Server-Pinned Migration Phases

Instead of trusting client-supplied `X-Hmac-Contract`, the server maintains migration state per client and endpoint scope, such as `(tenant, clientId, apiGroup)`. A safe phase table:

| Server phase | Client sends | Required signatures to authenticate | Purpose |
|---|---|---|---|
| `LEGACY_ONLY` | V1 | Valid V1, proper key/state. | Not yet migrating. Used only for legacy-allowlisted clients. |
| `SHADOW_V2` | V1 + V2 if SDK supports | **V1**; V2 verified only for telemetry, grants no access. | Collect canonical/key divergences before enforcement. |
| `DUAL_REQUIRED` | V1 and V2 | **V1 AND V2**, same client, same request. | Prove client V2 readiness and enforce newly signed fields. |
| `NEW_ONLY` | V2, rollout contract | Valid **V2**; V1 cannot substitute. | Complete migration, schedule V1 retirement/revocation. |

```mermaid
flowchart LR
    A[LEGACY_ONLY] --> B[SHADOW_V2]
    B --> C[DUAL_REQUIRED]
    C --> D[NEW_ONLY]
    B -. safety stop .-> A
    C -. scoped rollback subject to security approval .-> B
    D --> E[Retire / revoke legacy key]
```

**State transitions must be performed by an authorized control plane**; every change needs a revision, audit record, effective timestamp, and rollout confirmation across all verifiers/gateways. Enforce a **monotonic migration state policy** or an approved override workflow so a delayed `LEGACY_ONLY revision=10` event cannot overwrite `NEW_ONLY revision=13`.

In `SHADOW_V2`, if the V2 signature fails, the server logs the error while still accepting via V1 **only because policy explicitly defines this as a compatibility evaluation phase**. Never report "V2 authentication success" for requests that passed only V1. To begin protecting V2-only fields, **you must advance to a phase that enforces V2**.

In `DUAL_REQUIRED`, V1 and V2 are verified independently, but results combine only when all metadata/key ownership belong to the same client and body/URI/timestamp/nonce come from **one single request**. Never accept "Client A's V1 + Client B's V2," even if each signature is individually valid.

**Preventing stripping/downgrade:** an attacker may strip V2 headers from a V1-signed request. Because V1 does not sign V2 headers, V1 may still validate. However, under server phase `DUAL_REQUIRED` or `NEW_ONLY`, that request **must be rejected**; never fall back to `LEGACY_ONLY` based on which headers are present. Signing `X-Hmac-Contract` in V2 strengthens binding, **never replacing** server policy.

### 5.1. Endpoint-scoped policies and deadlines

Clients do not have to upgrade all APIs simultaneously. You can roll out by endpoint group, but **sensitive resources must never run in a weaker phase just because another route remains legacy**. Phase lookup must run over normalized, controlled route/tenant identifiers; gateway and application must agree on route identity post-rewrite. Deadlines require owners, cutover criteria, and legacy sunset dates; never let `SHADOW_V2` linger indefinitely.

## 6. Ensuring Anti-Replay and Zero Duplicate Execution

Dual signing has **two MACs but only one HTTP request**. Therefore:

- Both canonical requests should share **the same timestamp and nonce** from one common header set, signed under both contracts.
- Validate the timestamp within allowed skew and record the nonce **only after all phase-required proofs pass**. Never burn a nonce as authenticated if the final MAC check fails.
- The nonce store must prevent concurrency races via atomic `insert-if-absent`. Scope typically covers `(client/tenant, nonce)` within the validity window; partitioning by key ID/version or signature version allows the same nonce to be accepted twice across migration branches.
- Never dispatch the request to the controller twice (once for V1, once for V2). The controller runs once after **one** authentication and authorization decision.
- For order/payment creation endpoints, use a business-contract **idempotency key**. Timestamp/nonce block request replay within the window, but cannot prevent two valid requests with different nonces from executing the same transaction twice.

Anti-pattern vs correct order:

```text
WRONG:
verifyV1() -> mark nonce N -> execute POST
verifyV2() -> mark nonce N (or ignore duplicate) -> execute POST again

CORRECT:
resolve phase -> verify required V1/V2 -> check timestamp
              -> atomic mark nonce N once -> check revocation gate
              -> authenticate once -> authorize once -> execute POST once
```

The ordering between the revocation gate and nonce recording requires an explicit concurrency contract; a single status read after nonce insertion does not automatically provide instant revocation guarantees. For sensitive systems, define the request-acceptance linearization point and test concurrency across both verifier and store. Avoid automatic retries on write requests lacking idempotency controls.

## 7. Java/JUnit 5: Computing Two MACs from the Same Raw Bytes

This example uses **JDK 17+**, `javax.crypto.Mac`, `MessageDigest`, and JUnit Jupiter. The test runs standalone without an HTTP server; the body comes from Base64 to avoid editor/serializer interference. In production, construct canonical bytes from the **received request**, validate missing/duplicate headers, normalize OWS per contract, and enforce client/key ownership.

```java
import org.junit.jupiter.api.Test;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;

import static org.junit.jupiter.api.Assertions.*;

class DualSigningGoldenTest {
    static final String BODY_B64 =
        "eyJvcmRlcklkIjoiQS00MiIsImFtb3VudCI6MTUwMDAwfQ==";
    static final String KEY_V1_B64 =
        "dGVzdC12MS1taWdyYXRpb24tb25seS0yMDI2";
    static final String KEY_V2_B64 =
        "dGVzdC12Mi1taWdyYXRpb24tb25seS0yMDI2";
    static final String RAW_TARGET = "/v1/orders?store=vn&order=A-42";

    static String hex(byte[] input) {
        return HexFormat.of().formatHex(input);
    }

    static String sha256Hex(byte[] input) throws Exception {
        return hex(MessageDigest.getInstance("SHA-256").digest(input));
    }

    static byte[] canonicalV1(String bodyHash) {
        return String.join("\n",
            "HMAC-LEGACY-1",
            "POST",
            RAW_TARGET,
            "client:merchant-01",
            "timestamp:1735689600",
            "nonce:n-dual-0001",
            "body-sha256:" + bodyHash
        ).getBytes(StandardCharsets.UTF_8);
    }

    static byte[] canonicalV2(String bodyHash) {
        return String.join("\n",
            "HMAC-NEW-2",
            "POST",
            RAW_TARGET,
            "content-type:application/json",
            "x-client-id:merchant-01",
            "x-hmac-contract:dual-v1-v2",
            "x-hmac-v1-key-id:key-old-001",
            "x-hmac-v2-key-id:key-new-002",
            "x-nonce:n-dual-0001",
            "x-timestamp:1735689600",
            "body-sha256:" + bodyHash
        ).getBytes(StandardCharsets.UTF_8);
    }

    static String macHex(String keyBase64, byte[] canonical) throws Exception {
        byte[] key = Base64.getDecoder().decode(keyBase64);
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(key, "HmacSHA256"));
        return hex(mac.doFinal(canonical));
    }

    @Test
    void bothSignaturesMatchGoldenVector() throws Exception {
        byte[] body = Base64.getDecoder().decode(BODY_B64);
        assertEquals(34, body.length);
        String bodyHash = sha256Hex(body);
        assertEquals(
            "c1943e1e11399b431ce00a8c991dd346cf656f38998b845e96c8447ba2c25846",
            bodyHash);

        byte[] oldCanonical = canonicalV1(bodyHash);
        byte[] newCanonical = canonicalV2(bodyHash);
        assertEquals(184, oldCanonical.length);
        assertEquals(305, newCanonical.length);
        assertEquals(
            "58e6f66e14a491e657b6b383457cc9417350b711474e246fcd6663ba6d4c4e2c",
            sha256Hex(oldCanonical));
        assertEquals(
            "c1cbc0b61bf65046481d48ca133742a0c8267ed11b31ad024b4e4261bf250a68",
            sha256Hex(newCanonical));
        assertEquals(
            "ae3955ed0b353ec68ab9c7661e23eeb5fb19b359753ff75b4341cf5f28a7e82a",
            macHex(KEY_V1_B64, oldCanonical));
        assertEquals(
            "92d051419d9ecbeb06ffcee4b0036e975fb259002fb775963581a5a407a35b45",
            macHex(KEY_V2_B64, newCanonical));
    }

    @Test
    void changingV2OnlySignedContentTypeMustChangeV2Mac() throws Exception {
        byte[] body = Base64.getDecoder().decode(BODY_B64);
        byte[] oldCanonical = canonicalV1(sha256Hex(body));
        byte[] newCanonical = canonicalV2(sha256Hex(body));
        String modified = new String(newCanonical, StandardCharsets.UTF_8)
            .replace("content-type:application/json",
                     "content-type:application/json; charset=utf-8");
        assertEquals(
            "ae3955ed0b353ec68ab9c7661e23eeb5fb19b359753ff75b4341cf5f28a7e82a",
            macHex(KEY_V1_B64, oldCanonical)); // V1 does not sign Content-Type
        assertNotEquals(
            macHex(KEY_V2_B64, newCanonical),
            macHex(KEY_V2_B64, modified.getBytes(StandardCharsets.UTF_8)));
    }
}
```

In production code, comparing a client-supplied MAC requires checking encoding, version, and length, then comparing **MAC bytes** via an appropriate constant-time API such as `MessageDigest.isEqual(...)` (with bounded length), rather than string `equals`. `assertEquals` in tests is only for public fixtures. Never use test keys, test bodies, or fixed timestamps in production.

## 8. Phase-Driven Authentication Decision Logic (Pseudocode)

A dual-version HMAC implementation typically separates **migration policy**, **key resolver**, **V1/V2 canonicalizers**, and **replay guard**. The example below is pseudocode; types/interfaces belong to the application, not default Spring Security APIs.

```java
AuthenticationResult authenticate(HttpRequest request) {
    ParsedRequest r = parseStrictly(request);
    // Initial clientId is unauthenticated: used only to look up policy/keys,
    // never to grant role/tenant authority directly.
    MigrationPolicy policy = policyStore.findAuthoritative(
        r.clientId(), r.routeIdentity());

    boolean requireV1 = switch (policy.phase()) {
        case LEGACY_ONLY, SHADOW_V2, DUAL_REQUIRED -> true;
        case NEW_ONLY -> false;
    };
    boolean requireV2 = switch (policy.phase()) {
        case DUAL_REQUIRED, NEW_ONLY -> true;
        case LEGACY_ONLY, SHADOW_V2 -> false;
    };

    Verification v1 = requireV1 || policy.phase() == Phase.SHADOW_V2
        ? verifyV1IfPresent(r, policy) : Verification.SKIPPED;
    Verification v2 = requireV2 || policy.phase() == Phase.SHADOW_V2
        ? verifyV2IfPresent(r, policy) : Verification.SKIPPED;

    if (requireV1 && v1 != Verification.VALID) {
        throw authenticationFailed();
    }
    if (requireV2 && v2 != Verification.VALID) {
        throw authenticationFailed();
    }
    // Under SHADOW_V2, v2 is measurement-only; never grants authority.
    if (policy.phase() == Phase.SHADOW_V2) {
        telemetry.recordShadowV2(v2);
    }
    // verifyV1/V2 must inspect the same request r and keys with matching owner;
    // NEW_ONLY must enforce valid v2-only contract mode/canonicalization.
    freshness.requireFresh(r.timestamp());
    nonceStore.requireUnusedAndMarkAtomically(
        r.clientId(), r.nonce()); // 1 nonce, 1 decision covering both MACs
    revocationGate.requireAcceptable(policy.revision(), r.keyIds());

    // Never invoke controller twice; authorities come from registry/policy,
    // never trusting client-declared roles/scopes.
    return AuthenticationResult.forClient(policy.clientId());
}
```

This pseudocode is **not** a complete implementation: `LEGACY_ONLY` may need explicit rules on whether V2 headers are allowed or forbidden, while `NEW_ONLY` must parse the `v2-only` contract without depending on V1. `verifyV1IfPresent`/`verifyV2IfPresent` must validate algorithm allowlists, signature syntax/length, canonical bytes, key state, ownership, and integrity. Under `SHADOW_V2`, run shadow only if V2 headers are present to avoid wasted lookups. Pay special attention to designing an appropriate **transaction/linearization point** between the nonce store and revocation gate: a trailing status check alone does not prevent all races with an in-flight revocation.

In Spring Security Servlet, implement this inside a `OncePerRequestFilter` and `AuthenticationProvider`; Spring WebFlux uses a `WebFilter` or `ReactiveAuthenticationManager`. Both must:

- never invoke the controller if any **required** signature is missing;
- never turn registry/KMS/nonce store failures into permit-all; handle infrastructure errors **fail closed**;
- never diverge in blocking/granting behavior between Servlet and WebFlux;
- never populate an authenticated `SecurityContext` from a shadow phase;
- pass the post-authentication principal into independent **authorization** checking tenant, role, scope, and resource.

## 9. Rollout Plan Across Clients, Gateways, and Multiple Regions

### 9.1. Preparation

1. **Freeze specifications:** V1 and V2 need byte-level docs for method, raw URI, query order, header normalization, body hashing, UTF-8, LF, and version/key ID mechanics. Golden vectors must match across Java, Node.js, Go, and every active SDK.
2. **Isolate key material:** issue V2 keys independently of V1, bound to `clientId/keyId` with explicit `ACTIVE/GRACE/REVOKED` states. Never share secrets or key-version permissions across clients.
3. **Prepare policy control plane:** store phase per client/endpoint, revisions, audits, operator permissions, and SDK version telemetry. Maintain a legacy-client allowlist and sunset deadlines.
4. **Audit proxies:** identify where paths are rewritten, percent-decoded, signed headers altered, BOMs added, or bodies compressed/decompressed; ensure the verifier reads exact client-signed bytes or defines post-gateway canonicalization explicitly.
5. **Prepare fail-closed and SLOs:** when key lookup, revocation streams, policy stores, or nonce stores fail, requests must not authenticate. Prepare canaries, telemetry, and region-isolation plans for unsynchronized regions.

### 9.2. Phased rollout

| Phase | Action | Gate to advance |
|---|---|---|
| 0. Baseline | Measure V1 authentication rates, canonical errors, replays, and current key rotation. | Known request paths and clients still on V1. |
| 1. Server parses V2 | Deploy V2 verifier behind feature flag without changing auth decisions. | Golden vectors, negative tests, gateway tests pass. |
| 2. Client dual-signs in `SHADOW_V2` | SDK sends both signature headers; server enforces V1 and measures V2. | Shadow passes steadily by client/region/endpoint; errors diagnosed. |
| 3. Canary `DUAL_REQUIRED` | Enforce V1 AND V2 for a ready client cohort. | Zero unexplained mismatches; nonce/idempotency and authorization intact. |
| 4. `NEW_ONLY` | Switch clients/endpoints to versioned V2-only contract, block V1 fallback. | Clients deploy V2-only, policy synced across all regions, old requests rejected. |
| 5. Retire V1 | Revoke/expire V1 keys on schedule, remove lookup/fallback, and delete legacy code. | Zero legitimate traffic depends on V1; audits and regression tests pass. |

**Every rollout phase is a security policy change**, not just an experimental feature flag. Canary by client, avoiding splitting one client's traffic across verifiers with conflicting phases without consistent gating or revision tracking. Any gateway terminating HMAC authentication must enforce the **same authoritative policy** as the backend; block direct-to-service policy bypasses.

### 9.3. Shadow verification must never become a granting path

V2 shadow outcomes should classify as `NOT_SENT`, `PASS`, `SIGNATURE_MISMATCH`, `KEY_NOT_FOUND`, `INVALID_CANONICAL`, `TIMEOUT`, and `POLICY_MISMATCH`. When V1 passes and V2 fails, the request is accepted in `SHADOW_V2` **solely** because policy allows V1; it does not prove "client has migrated." Never record V2 grants, principals, or V2 auth success in audits for such requests.

During `DUAL_REQUIRED`, if either dependency fails, fail closed per policy. Never "temporarily switch to OR" to lower error rates. Evaluate the latency and availability trade-offs of two HMAC/key lookups: MACs can be computed in parallel from **the same raw body snapshot**, never reading the HTTP body twice in ways that diverge, especially in WebFlux.

## 10. Observability, Alerting, and Migration Testing

### 10.1. Required telemetry

| Metric / log field | Question answered |
|---|---|
| `hmac_migration_requests_total{phase,contract}` | How many requests per phase and contract type? |
| `hmac_signature_check_total{version,outcome}` | Rates of V1/V2 PASS, mismatch, absent, revoked, unavailable? |
| `hmac_shadow_v2_mismatch_total{reason_class}` | Which clients or API groups are not yet V2-ready? |
| `hmac_policy_revision_lag` | Which gateways/nodes have not received the latest phase? |
| `hmac_key_revocation_lag` | Where are old keys still accepted after revocation? |
| `hmac_nonce_replay_rejected_total` | Are replays occurring across branches/regions? |
| `hmac_auth_latency_seconds{phase}` | How does dual verification impact p95/p99 latency? |

Do not put arbitrary `clientId`/`keyId` values into high-cardinality metric labels. Group by cohort/region/SDK; use access-controlled audit logs to trace individual clients. Never log shared secrets, full signatures, or canonical payloads containing sensitive data. For phase-change events, audit the operator, revision, and effective timestamp.

### 10.2. Minimum test matrix

| Case | Input/action | Mandatory outcome |
|---|---|---|
| Golden vectors | Section 4 byte fixtures, both keys valid. | V1/V2 hashes, canonical bytes, and MACs match exactly. |
| Valid dual | `DUAL_REQUIRED`, same client, both signatures valid. | Authenticates once, then authorizes. |
| V1 only under dual | Strip V2 header (signature stripping). | Rejected, **no fallback**. |
| V2 only under dual | Strip V1 header. | Rejected per `DUAL_REQUIRED`. |
| Mode tampering | Change `X-Hmac-Contract` `dual-v1-v2` → `v1` keeping signatures. | Server phase unchanged; V2 mismatches or missing required proof → rejected. |
| Unsigned `Content-Type` in V1 | Alter `Content-Type`, keep both signatures. | V1 may pass, V2 must mismatch; dual rejects. |
| Payload tampering | Alter body, URI, method, nonce, or timestamp keeping signatures. | MACs must mismatch; never reaches controller. |
| Cross-tenant mixing | Client A's V1 key + Client B's V2 key. | Rejected even though each signature is valid for separate inputs. |
| Revoked key | V1 or V2 key in `REVOKED` state, validly signed with secret. | Rejected when phase requires that key; `NEW_ONLY` does not need V1. |
| Key lookup outage | Registry timeout or KMS fails returning V2 secret in `DUAL_REQUIRED`. | Fails closed; never falls back to V1. |
| New-only downgrade | Server `NEW_ONLY`, client sends V1-only/old contract. | Rejected in all regions; never auto-downgrades phase. |
| Cross-mode replay | Send same nonce once under V1 then under V2, or concurrently. | Shared atomic/scoped nonce guard blocks second acceptance per policy. |
| Proxy rewrite | Gateway modifies raw URI, signed headers, or body. | Mismatch detected; never "re-sign to fix" with client secrets to hide bugs. |
| Header duplication | Duplicate signature/version/key ID with varying casing. | Parser rejects ambiguity rather than picking by arrival order. |
| Out-of-order policy | Receive `NEW_ONLY rev13` then `LEGACY_ONLY rev10`. | Never reverts to legacy from stale event. |
| Authorization | Valid HMAC but principal lacks order-write permission. | Authentication passes, authorization denies (e.g., `403`). |
| Servlet/WebFlux parity | Same fixture through `MockMvc`, `WebTestClient`, and real HTTP. | Consistent outcomes; real HTTP tests verify wire/gateway behavior. |

**Stripping tests are mandatory:** passing both MACs alone does not prove migration safety. If V2 headers can be dropped and requests still succeed in a V2-required phase, all anti-downgrade protection is lost. **Replay tests** must use fresh nonces across distinct test cases, fake clocks, or re-signed timestamps so replay errors do not mask the migration behavior under test.

## 11. Rollback, Incidents, and V1 Retirement Criteria

Rollback in security migrations has two levels:

**Code rollback without policy change:** reverting to an older binary is valid **only if** that binary understands and enforces the current server phase. If the old binary lacks V2 support, rolling back after enabling `NEW_ONLY` causes availability loss; **never** re-enable V1 acceptance just to work around it.

**Policy rollback to an earlier phase:** increases attack surface and requires security review/approval, auditing, and narrow scope. Never use when V1 keys were compromised or revoked, the old algorithm no longer meets standards, or sensitive endpoints require the new protection. In those cases, fix V2 forward, isolate traffic, or assist clients in moving to new credentials.

Criteria to retire V1:

1. Clients/cohorts and all regions have deployed the V2-only contract, and golden vectors plus E2E integration pass.
2. `NEW_ONLY` is enforced by server policy with no remaining `OR V1` branches or "best-effort fallbacks."
3. V1 keys are revoked/expired per scope, and positive caches and secret stores follow appropriate retention/audit controls.
4. Sufficient observation confirms zero legitimate traffic depends on V1; remaining legacy callers have concrete remediation plans.
5. Gateway/proxy, replay, key lookup outage, client ID confusion, authorization, and safe recovery/rollback have all been tested.

### Practice exercise

Simulate a merchant integrated with HMAC V1 using old key A and preparing to move to V2 with new key B. Using the Section 4 golden vectors as the initial request, build a verifier supporting `SHADOW_V2` and `DUAL_REQUIRED`. Construct four cases: **(a)** both MACs valid, **(b)** V2 signature stripped, **(c)** `Content-Type` modified while keeping both MACs, **(d)** V1 key belonging to a different merchant. Verify that only (a) succeeds under `DUAL_REQUIRED`.

Next, transition the phase to `NEW_ONLY` with a re-signed `v2-only` contract, send the old V1 request, and prove it is blocked. Test two concurrent requests carrying the same nonce across separate verifier instances; they must not execute business logic twice. Finally, simulate a V2 backend lookup timeout and a region receiving stale policy; propose fail-closed safeguards and recovery steps **without re-enabling revoked V1**.

**Completion criteria:** learners can explain why *two signatures are not two transactions*, construct canonical bytes independently, enforce server-pinned migration phases, block signature stripping/downgrade, control replay/authorization, and complete V1 retirement backed by operational evidence.

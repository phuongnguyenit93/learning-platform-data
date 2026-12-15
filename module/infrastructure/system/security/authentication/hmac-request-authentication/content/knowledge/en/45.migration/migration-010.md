# Testing Migration in HTTP Request HMAC Authentication

## 1. Why Must HMAC Migration Be Tested Like a Security Change?

The **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module designs HTTP request authentication using **HMAC with a shared secret** over a **canonical request** per a signing contract. Signed data may include the method, URI, headers, and/or body digest. Beyond verifying signatures, the system must validate timestamp/nonce to block replays, manage key rotation, operate accurately through proxies/gateways, and **separate authentication from authorization**.

In the **Migration** chapter, **Testing Migration** shows how to prove that a system upgrading its authentication mechanism **stays appropriately compatible, retires legacy mechanisms on schedule, and opens zero bypass paths**.

Two common cases:

1. **Authentication scheme migration:** moving from static API keys or a legacy scheme to per-request HMAC. During transition, both legacy and upgraded clients may coexist.
2. **Signing contract migration:** moving from HMAC profile V1 to V2, potentially changing algorithm, canonicalization, key IDs, shared secrets, or signature packaging.

Both carry risk: if the backend keeps accepting the old path as an indefinite fallback, unmigrated clients keep working while **the new policy never actually takes effect**. Removing the old path too early causes `401`s for valid clients. Changing canonical path/query through a gateway breaks signatures despite right secrets. Partitioning nonces incorrectly across profiles lets the same business operation run twice.

**Learning objectives:**

- Define security **invariants** and compatibility scopes per phase.
- Build an **acceptance matrix** across client states, schemes, signature profiles, key lifecycles, and routes.
- Write golden-vector tests, client–server contract tests, HTTP/security integration tests, anti-downgrade negative tests, and multi-replica tests.
- Isolate false positives caused by timestamps, nonces, keys, proxies, and authorization when testing a single change.
- Design canary/rollback checks, fault injection, observability, and evidence-backed **go/no-go** criteria.

> A migration test asserting only "valid request returns 200" is insufficient. The strongest proof is that **each request is accepted solely under active policy**, while retired paths cannot accidentally grant access or trigger side effects.

## 2. What Can Change and What Must Stay Invariant

| Component | May change during migration | Must remain invariant |
|---|---|---|
| Authentication scheme | Legacy API key → HMAC | No unauthenticated request ever reaches a protected handler |
| Signature profile | V1 → V2, different algorithm/encoding | Only server-permitted profiles authenticate successfully |
| Canonical request | Add signed method/path/query/headers/body | Verifier protects **the exact operation and bytes** the handler executes |
| Key ID/secret | Issue new keys, rotate/revoke old keys | Never accept revoked/expired keys or resolve wrong tenants |
| Timestamp | Format/window per new contract | Never skip freshness or trust client timestamps pre-verification |
| Nonce store | Migrate Redis namespace/backend/TTL | Atomic claim; zero replays or double side effects |
| Gateway | Rewrite paths, HTTP versions, WAF | Public signed target and effective route stay consistent |
| Spring Security chain | New filters/managers/route matchers | Every protected route remains guarded and fails closed |
| Authorization | Authority/tenant mappings may update | Successful authentication **never grants permissions by itself** |
| Observability | New metric names/dashboards | Never leak secrets, nonces, full MACs, or sensitive data |

**Migration succeeds** when functional compatibility is achieved while proving these invariants: **signature matches exact request**, **replays are blocked**, **revocations take effect**, **permissions are enforced**, and **dependency failures never become bypasses**.

### 2.1. Never conflate key rotation and signature migration

**Key rotation** can swap secret S1 → S2 while keeping `HmacSHA256`/canonical V1 unchanged. **Signature migration** changes profile V1 → V2, potentially altering algorithms or signing rules. When performing both together, tests must isolate each variable to tell whether a failure stems from key lookup, profile policy, or canonical bytes.

Recommended test layering: **crypto vectors → policy matrix → HTTP integration → gateway → distributed state → rollout/rollback**.

## 3. Running Example: From Legacy API Key to HMAC V2

Suppose the old system permitted:

~~~http
POST /public/v1/payments HTTP/1.1
X-Api-Key: <legacy-api-key>
Content-Type: application/json

{"amount":125000,"currency":"VND"}
~~~

The new system requires HMAC, for example:

~~~http
POST /public/v2/payments?account=A123&mode=preview HTTP/1.1
X-Key-Id: partner-a-hmac-v2
X-Hmac-Version: v2
X-Timestamp: 2026-11-28T10:00:00Z
X-Nonce: migration-probe-001
X-Signature: <base64-mac>
Content-Type: application/json

{"amount":125000,"currency":"VND"}
~~~

In this example, V1/V2 separate both public paths and key IDs for clarity. **Do not infer** that every API must change paths when upgrading HMAC; systems can equally keep the same path and version only headers/canonical contracts. Coupling path version to signature version is a choice of this illustrative contract.

A migration lifecycle can pass through server-owned states:

~~~mermaid
flowchart LR
    A[LEGACY_ONLY] --> B[DUAL]
    B --> C[HMAC_V1_REQUIRED]
    C --> D[HMAC_V2_REQUIRED]
    D --> E[RETIRED / SUSPENDED]
    D -. No automatic downgrade .-> C
    C -. No automatic fallback .-> B
~~~

**State belongs to server policy**, never inferred from client-declared `X-Hmac-Version` or `X-Migration-State`. A deployment can support multiple profiles concurrently, yet **per-client and per-key policy** decides which requests are allowed.

### 3.1. Proposed acceptance matrix

| Client state | Legacy API key | HMAC V1 | HMAC V2 | Notes |
|---|---:|---:|---:|---|
| `LEGACY_ONLY` | Temporarily allowed | Rejected or not yet enabled | Rejected or not yet enabled | HMAC not yet enabled for client |
| `DUAL` | Time-bounded allowed | Allowed | Allowed if V2 key provisioned | Observe migration; no indefinite legacy |
| `HMAC_V1_REQUIRED` | **Rejected** | Allowed | Allowed when policy enables | No legacy fallback |
| `HMAC_V2_REQUIRED` | **Rejected** | **Rejected** | Allowed | Ratchet: V2 is the minimum requirement |
| `SUSPENDED` | Rejected | Rejected | Rejected | No `Authentication` granted |

Every "Allowed" cell still depends on **route, active key state, timestamp/nonce, MAC, and authorization**. Never let a single cell grant access before checking every prerequisite.

Store this matrix in test fixtures derived directly from the **policy specification**; never compute expected acceptance by calling the same policy function under test and comparing it against itself.

## 4. Threat Model: Bypass Paths During Migration

### 4.1. Downgrade and silent fallback

A broken example:

~~~java
// NEVER use as a migration strategy:
if (!verifyHmacV2(request)) {
    if (verifyHmacV1(request) || legacyApiKeyValid(request)) {
        return authenticated;
    }
}
~~~

Once a client is `HMAC_V2_REQUIRED`, a bad V2 signature must result in **rejection**, never opening a path back to V1/legacy. While a client is `DUAL`, select **one explicit scheme per contract** and enforce its policy; never keep trying alternate credentials to "rescue" the request.

### 4.2. Ambiguous credentials

A request carrying both `X-Api-Key` and `X-Signature` could cause two parsers/filters to establish two different principals. Adopt a policy to **reject mixed-scheme requests** (simple and easy to test), or define strict precedence if dual-signature is genuinely required. Tests must ensure:

- One **bad** credential never silently routes the system onto the old scheme.
- Never create two `Authentication` objects or invoke handlers twice.
- Clients cannot choose principal/tenant via unverified headers.
- Duplicate headers with the same name or conflicting versions reject per contract.

### 4.3. Broken trust boundaries through gateways

The client signs `/public/v2/payments` while the gateway rewrites it to `/payments`; verifier and handler can disagree on public target/route. Never fix `401`s by **dropping URI/query from the canonical string**. Trust original-target metadata only from trusted ingresses after stripping spoofed client headers, and reconcile the mapping against the effective handler.

### 4.4. Replay or duplicate business execution

HMAC V1 and V2 may share a principal across distinct keys/profiles. If the nonce store separates `v1:nonce` and `v2:nonce`, **the same nonce** can be claimed twice if policy intended cross-profile reuse blocking. Even a shared nonce namespace does not stop retries **using fresh nonces**; write APIs still need dedicated **idempotency keys**.

Because legacy API keys lack nonces, submitting the same operation once via legacy and once via HMAC traverses different anti-replay mechanisms. Migration tests must verify **business-layer idempotency**, rather than expecting HMAC nonces to guard every scheme.

### 4.5. Fail-open on dependency failure

When key stores, nonce stores, policy stores, or secret managers fail, never fall back to "legacy because HMAC is down" if the client/route no longer allows legacy. Always **fail closed** with an appropriate availability status, typically `503`.

## 5. Layering Tests to Know Exactly What Is Proven

| Test layer | Purpose | Limitations |
|---|---|---|
| **Golden vectors** | Agree on canonical bytes, digests, and MACs | Does not prove HTTP adapters/filters |
| **Unit policy tests** | Verify state table for client/scheme/key/profile | Can miss bean/filter wiring |
| **SDK ↔ server contract tests** | Old/new SDKs match format, status, wire encoding | Mock proxies can hide real rewrites |
| **Spring Security integration** | HMAC filter, SecurityContext, entry point, `401`/`403` | May differ from actual network server |
| **Real HTTP integration** | Duplicate headers, request targets, body streams | Single node does not prove distributed replay |
| **Gateway/proxy E2E** | Public URI, query, forwarded metadata, HTTP/2 | Requires production-like setup |
| **Multi-replica + backing stores** | Atomic nonces, key/policy propagation, caches | Infrastructure-heavy; avoid destructive prod runs |
| **Canary / production synthetics** | Real build/config and adoption telemetry | Use test credentials/routes only; no reckless chaos |

Explicitly record **which layers** each test exercised. A JUnit test calling `Mac.doFinal` does not prove a new route requires HMAC; a test receiving `401` does not prove rejection happened for the right reason.

## 6. Designing Deterministic Test Fixtures

A reproducible server fixture should provide:

- **`Clock.fixed`** at a test instant so freshness checks never flake with wall-clock time.
- **Synthetic key records**: active V1, active V2, revoked/expired, unknown—each profile with its own secret.
- **Policy repository**: per-client migration states, policy revisions, and controlled state transitions.
- **Nonce store**: atomic fake in unit tests, real Redis or equivalent backend in multi-replica integration.
- **Independent client signer**: never share a potentially buggy canonicalizer with the server when running contract tests.
- **Two protected routes** plus one route requiring distinct permissions to verify signed paths and `403`.
- **Business spy/idempotency repository**: proves rejected requests trigger zero side effects.
- **Gateway fixture**: public path → internal path mapping plus stripping/overwriting of internal headers.
- **Audit/metric sink**: verifies reason/stage without logging secrets or high-cardinality raw headers.

### 6.1. Fixture keys, authorities, and tenants

| Key ID | Profile | Client | Example permissions | Status |
|---|---|---|---|---|
| `partner-a-hmac-v1` | V1 | partner-a | `payments:write` | Active during overlap |
| `partner-a-hmac-v2` | V2 | partner-a | `payments:write` | Active |
| `partner-b-readonly` | V2 | partner-b | `payments:read` | Active |
| `partner-a-revoked` | V1 | partner-a | None granted | Revoked |
| `missing-key` | None | None | None | Not found |

Principal, tenant, and authorities must come from the **server-side verified key record**. `X-Key-Id` is an untrusted lookup hint; client-asserted `X-Tenant-Id` or `X-Role` headers grant zero authority.

When tests run in parallel, never wipe a shared store mid-flight while requests execute; isolate by namespace, instance, or context. Never use real partner credentials in tests.

## 7. Fixed Golden Vectors for HMAC V1 and V2

To test profile migration, define two distinct canonical domains both using HMAC-SHA256:

~~~text
<HMAC-V1-HS256 or HMAC-V2-HS256>
<METHOD_UPPERCASE>
<PUBLIC_RAW_PATH>
<PUBLIC_RAW_QUERY_OR_EMPTY>
<KEY_ID>
<UTC_TIMESTAMP>
<NONCE>
<LOWERCASE_HEX_SHA256_OF_EXACT_BODY_BYTES>
~~~

Join lines with **LF (0x0A)**, no trailing LF, UTF-8 encoded before computing the MAC. Real systems may switch V2 to HMAC-SHA512, different signed headers, or new canonical rules; version the profile and update vectors accordingly. **No single canonical HTTP HMAC format applies universally across all APIs.**

These are **synthetic** vectors with fixed expected MACs computed from the inputs below so you do not compare a signer against itself:

~~~yaml
common:
  method: POST
  raw_query: account=A123&mode=preview
  timestamp: "2026-11-28T10:00:00Z"
  nonce: migration-probe-001
  body_utf8_no_trailing_newline: '{"amount":125000,"currency":"VND"}'
  body_sha256_lowerhex: ed6cd11906e5c888e772cfd89895fcf7d069d3cd6f47711466b021ad263f76b1

v1:
  domain: HMAC-V1-HS256
  path: /public/v1/payments
  key_id: partner-a-hmac-v1
  secret_utf8: synthetic-secret-only-for-v1-migration
  algorithm_jca: HmacSHA256
  canonical_utf8_bytes: 188
  signature_base64: "BjEfsghmXyzYdx1Cc2ykN1WctIjn8TpahIEIlDQy5CQ="

v2:
  domain: HMAC-V2-HS256
  path: /public/v2/payments
  key_id: partner-a-hmac-v2
  secret_utf8: synthetic-secret-only-for-v2-migration
  algorithm_jca: HmacSHA256
  canonical_utf8_bytes: 188
  signature_base64: "KFi5joO98s+5USurjU39x/sfx3/oToNR+8LJw7ZJl9s="
~~~

**Why both use HMAC-SHA256?** This exercise isolates **signature profile/canonical/key migration** from algorithm changes. If a real migration also adopts `HmacSHA512`, add V2-SHA512 vectors with 64-byte MACs and test JCA algorithm selection policy. Never assume V2 is simply "SHA-256 renamed."

### 7.1. Which mistakes must golden vectors catch?

| Mistake | Vector evidence |
|---|---|
| Using CRLF instead of LF | Canonical bytes/MAC mismatch |
| Adding a trailing newline | Byte length and MAC wrong |
| Hashing parsed/re-serialized JSON body | Body SHA-256 wrong |
| Dropping raw query or sorting outside contract | MAC wrong |
| Signing internal path instead of public path | MAC wrong |
| Using V1 secret for V2 | Expected signature mismatch |
| Omitting domain prefix/version | MAC wrong; cross-profile confusion risk |
| Bad Base64 decoding or truncated MAC | Signature rejected |

Keep vectors in both SDK and server suites, confirmed by **at least one independent implementation**. Golden vectors alone **do not prove** new filters are registered properly or routes are free of bypasses.

## 8. Java 17: Independent Test Signer and JUnit 5 Vector Tests

This implements **only the illustrative profile** in Section 7, not a universal HMAC SDK:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class MigrationHmacVectorSigner {
    private MigrationHmacVectorSigner() {}

    public static String canonical(
            String domain, String method, String publicRawPath,
            String publicRawQuery, String keyId, String timestamp,
            String nonce, byte[] body) throws GeneralSecurityException {

        // Test fixtures must control format/control characters;
        // never accept arbitrary user fields containing CR/LF.
        String digest = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(body));

        return String.join("\n",
                domain, method, publicRawPath,
                publicRawQuery == null ? "" : publicRawQuery,
                keyId, timestamp, nonce, digest);
    }

    public static byte[] mac(byte[] secret, String canonical)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(canonical.getBytes(StandardCharsets.UTF_8));
    }

    public static String base64(byte[] secret, String canonical)
            throws GeneralSecurityException {
        return Base64.getEncoder().encodeToString(mac(secret, canonical));
    }
}
~~~

JUnit test asserting literal signatures, pairing with `Clock.fixed` in integration tests so timestamps remain inside the window:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class MigrationGoldenVectorsTest {
    private static final byte[] BODY =
            "{\"amount\":125000,\"currency\":\"VND\"}"
                    .getBytes(StandardCharsets.UTF_8);

    private String canonical(String version, String path, String keyId)
            throws Exception {
        return MigrationHmacVectorSigner.canonical(
                "HMAC-" + version + "-HS256", "POST", path,
                "account=A123&mode=preview", keyId,
                "2026-11-28T10:00:00Z", "migration-probe-001", BODY);
    }

    @Test
    void publishedV1VectorMatchesExactBytes() throws Exception {
        String canonical = canonical(
                "V1", "/public/v1/payments", "partner-a-hmac-v1");
        byte[] secret = "synthetic-secret-only-for-v1-migration"
                .getBytes(StandardCharsets.UTF_8);
        assertEquals(188,
                canonical.getBytes(StandardCharsets.UTF_8).length);
        assertEquals(
                "BjEfsghmXyzYdx1Cc2ykN1WctIjn8TpahIEIlDQy5CQ=",
                MigrationHmacVectorSigner.base64(secret, canonical));
    }

    @Test
    void publishedV2VectorMatchesExactBytes() throws Exception {
        String canonical = canonical(
                "V2", "/public/v2/payments", "partner-a-hmac-v2");
        byte[] secret = "synthetic-secret-only-for-v2-migration"
                .getBytes(StandardCharsets.UTF_8);
        assertEquals(188,
                canonical.getBytes(StandardCharsets.UTF_8).length);
        assertEquals(
                "KFi5joO98s+5USurjU39x/sfx3/oToNR+8LJw7ZJl9s=",
                MigrationHmacVectorSigner.base64(secret, canonical));
    }

    @Test
    void profileDomainIsCryptographicallyBound() throws Exception {
        byte[] secret = "synthetic-secret-only-for-v2-migration"
                .getBytes(StandardCharsets.UTF_8);
        String original = canonical(
                "V2", "/public/v2/payments", "partner-a-hmac-v2");
        String wrongDomain = MigrationHmacVectorSigner.canonical(
                "HMAC-V1-HS256", "POST", "/public/v2/payments",
                "account=A123&mode=preview", "partner-a-hmac-v2",
                "2026-11-28T10:00:00Z", "migration-probe-001", BODY);
        assertNotEquals(
                MigrationHmacVectorSigner.base64(secret, original),
                MigrationHmacVectorSigner.base64(secret, wrongDomain));
    }
}
~~~

These are **crypto/vector tests**. Proving different domains yield different MACs does not yet prove the server **refuses to fall back to the old profile**. Verify policy and filter chains in integration tests next.

### 8.1. Never allow client-chosen arbitrary algorithms

On the server, instead of `Mac.getInstance(rawAlgorithmHeader)`, map allowlisted parsed profiles (V1/V2) to algorithms and require the key record to allow **that exact profile**. Requests carrying `X-Hmac-Version: none`, duplicate version headers, or a V2 key under V1 profile must be rejected. Never iterate through every secret/profile until a MAC matches.

For actual MAC comparison, strictly Base64-decode, verify exact expected byte length (32 bytes for untruncated `HmacSHA256`), and compare bytes with `MessageDigest.isEqual` or equivalent—never string equality on Base64. Block malformed, oversized, and duplicate headers before lookup/crypto.

## 9. Unit Tests for Migration Policy (Not Just Crypto)

A decision model test:

~~~java
enum MigrationState {
    LEGACY_ONLY,
    DUAL,
    HMAC_V1_REQUIRED,
    HMAC_V2_REQUIRED,
    SUSPENDED
}

enum CredentialScheme {
    LEGACY_API_KEY, HMAC_V1, HMAC_V2
}

final class MigrationPolicy {
    static boolean permits(
            MigrationState state, CredentialScheme scheme) {
        return switch (state) {
            case LEGACY_ONLY ->
                    scheme == CredentialScheme.LEGACY_API_KEY;
            case DUAL -> true; // Approved overlap window only.
            case HMAC_V1_REQUIRED ->
                    scheme == CredentialScheme.HMAC_V1
                            || scheme == CredentialScheme.HMAC_V2;
            case HMAC_V2_REQUIRED ->
                    scheme == CredentialScheme.HMAC_V2;
            case SUSPENDED -> false;
        };
    }
}
~~~

This is a **minimal policy model for testing pedagogy**. Production decisions also depend on route, client identity, active/revoked key status, timestamp, signature, scope, and trusted stored policy state; never pass `MigrationState` from an HTTP header into this function.

Useful assertions:

~~~java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import org.junit.jupiter.api.Test;

class MigrationPolicyTest {
    @Test
    void cannotDowngradeAfterV2Required() {
        assertFalse(MigrationPolicy.permits(
                MigrationState.HMAC_V2_REQUIRED,
                CredentialScheme.LEGACY_API_KEY));
        assertFalse(MigrationPolicy.permits(
                MigrationState.HMAC_V2_REQUIRED,
                CredentialScheme.HMAC_V1));
        assertTrue(MigrationPolicy.permits(
                MigrationState.HMAC_V2_REQUIRED,
                CredentialScheme.HMAC_V2));
    }

    @Test
    void suspendedClientHasNoAcceptedScheme() {
        for (CredentialScheme scheme : CredentialScheme.values()) {
            assertFalse(MigrationPolicy.permits(
                    MigrationState.SUSPENDED, scheme));
        }
    }
}
~~~

**Never test `permits` by calling it to generate expected outputs.** Section 3's acceptance table is the independent oracle. Integration tests must verify client policies **load from the real store** and take effect across all pods, even with warm caches.

## 10. HTTP Integration Tests Through Spring Security

An integration test must exercise the real authentication filter/manager and assert:

1. **Authentication**: server resolves principal from the key record or policy-permitted legacy mechanism.
2. **Authorization**: principal holds or lacks route/resource permissions as specified.
3. **Side effects**: rejected requests never invoke business handlers or persist data.
4. **HTTP semantics**: invalid credentials → `401`, authenticated lacking permission → `403`, verification blocked by store outage → `503` per policy.

Example test scaffold using a project test harness:

~~~java
// Integration test pseudocode; helpers provided by test fixture,
// running through real Spring Security filters, never @WithMockUser.
fixture.clockAt("2026-11-28T10:00:00Z");
fixture.setState("partner-a", "HMAC_V2_REQUIRED");
fixture.seedActiveHmacKey("partner-a-hmac-v2", "v2");
fixture.seedActiveHmacKey("partner-a-hmac-v1", "v1");

// V1 signature MUST be cryptographically VALID, fresh nonce.
var legacyProfileRequest = fixture.signAsV1(
        "/public/v1/payments", "nonce-v1-denied-001");
var denied = fixture.sendHttp(legacyProfileRequest);
assertEquals(401, denied.statusCode());
assertEquals(0, fixture.paymentWriteCount());

// Valid V2 signature, valid write scope.
var v2Request = fixture.signAsV2(
        "/public/v2/payments", "nonce-v2-accepted-001");
var accepted = fixture.sendHttp(v2Request);
assertEquals(201, accepted.statusCode()); // Example resource-creation API.
assertEquals(1, fixture.paymentWriteCount());
~~~

**Important:** if the V1 request accidentally carries a bad MAC from a buggy test signer, `401` proves nothing about anti-downgrade. Validate V1 golden vectors first and supply valid nonce/key/time/route so only the **`V2_REQUIRED` policy** causes rejection.

### 10.1. Test filter chain configuration post-rollout

Wire-level bugs commonly missed by unit tests:

- Both V1 and V2 security filters run, creating two authentication contexts.
- V2 filter gets registered outside `SecurityFilterChain` / `SecurityWebFilterChain` and runs twice.
- Legacy route sits under `permitAll` with the payment handler still mounted behind it.
- Parser accepts duplicate headers, with filter and controller reading different occurrences.
- Gateway rewrites path/query so Spring matcher and HMAC verifier see different representations.
- Exception handler returns `401` after the controller already committed side effects.

Test with `MockMvc`/`WebTestClient` with filters enabled; supplement with real HTTP/proxy tests to verify container behavior, pooled body buffers, and HTTP version translation.

## 11. Negative Test Suite Against Downgrade and Confusion

| Case | Input/fixture | Expected outcome |
|---|---|---|
| Legacy once HMAC required | `HMAC_V2_REQUIRED` + valid legacy API key | `401`, no fallback |
| V1 once V2 required | Valid V1 MAC disallowed by policy | `401`, zero side effects |
| Bad V2 MAC + old API key | Mixed credentials | Rejected per policy; never rescued by legacy |
| Bad V2 MAC + valid V1 MAC | Two signatures on one request | Never OR/fall back for V2-required clients |
| Header profile V2→V1 | Keep V2 key ID/MAC | `401` |
| Key ID V1 + profile V2 | Swap metadata, keep old MAC | `401` |
| Malformed/unknown version | `none`, `v9`, duplicate header | `400`/`401` per contract; handler not called |
| Input-supplied algorithm | `X-Hmac-Algorithm: arbitrary` | Never picks arbitrary JCA names |
| Legacy and HMAC on same request | Ambiguous principal/tenant | Rejected or strict precedence per contract; no bypass |
| Missing signature on V2 route | Missing header, key ID present | `401`, no fallback |
| Mutated query/path | Sign A, send B keeping old signature | `401` if signed fields change |
| Mutated body bytes | Sign body A, send body B | `401` if body digest is signed |
| Valid HMAC lacking permission | Readonly key, write route | `403`, zero side effects |
| Policy/key store timeout | Cryptographically valid request | `503`/fail closed |
| Nonce store timeout | Valid MAC unable to claim nonce | `503`/fail closed |
| Revoked key with warm cache | Valid MAC with old secret | `401` per revocation policy |
| Route alias/encoded path | `%2F`, `%2e`, `//`, `;` | Zero route bypass; reject/normalize per contract |

**Do not force every path ambiguity to return `401`.** Malformed URIs may be rejected `400`/`404` by the gateway/container before reaching the verifier, provided zero handlers/side effects execute and requests never fall into open routes. What matters is that signer, verifier, router, and authorization **agree on the executed operation**.

### 11.1. False positives from nonces and timestamps

A negative test that signs A, sends A successfully, then mutates path to B **keeping the same nonce** may get `401` merely from replay. To prove the MAC protects path/query:

1. Generate a **fresh unclaimed nonce** for the negative test.
2. Compute signature over A with that fresh nonce.
3. Send B **retaining A's signature**.
4. Keep key/secret/timestamp/body/other headers valid.
5. Assert `401` and, via internal audits, `signature_mismatch`—not nonce consumption per policy.

Use `Clock.fixed` for timestamp boundary tests; use synced clocks and current timestamps in production synthetics. Never hardcode a stale timestamp in HTTP canaries and conclude the v2 signer broke.

## 12. Nonce Replay and Idempotency Across Migration

### 12.1. Atomic claims across multiple replicas

With shared Redis, a common rule is:

~~~text
SET hmac:nonce:<trusted-client-scope>:<hash(nonce)> 1 NX PX <ttl-ms>
~~~

`NX` and expiry are applied **atomically**; never run separate `GET` then `SET`. Nonce scope must use **authenticated** identity rather than trusting unverified key ID headers. TTL must cover the entire timestamp validity window; for a symmetric `±W` window, a TTL of `W` from first receipt may be too short.

Two-replica migration test:

~~~text
Request A: client partner-a, V1, nonce N, valid V1 MAC
Request B: client partner-a, V2, nonce N, valid V2 MAC
                  |
                  v
       Concurrently across replicas A and B
                  |
                  v
     Shared nonce namespace if policy requires
                  |
                  v
       At most one atomic claim succeeds
~~~

If migration policy forbids **cross-profile nonce reuse**, the shared nonce key must not partition by profile or key ID in a way that splits the same client. Exact scoping depends on multi-tenant/key architecture; document and test the threat model.

For V1 and V2 requests targeting **different signed methods/paths**, whether duplicate nonces should reject is a contract decision. When both can trigger **the same business operation**, combine anti-replay with idempotency and operation mapping.

### 12.2. Migrating from nonceless API keys

Legacy API keys do not sign timestamps or nonces. During `DUAL`, a payment might be submitted:

~~~text
legacy API key → create payment #A
HMAC V2 + fresh nonce → create payment #A again
~~~

Nonces stop replays of **a signed HMAC request**, which is insufficient against two distinct schemes. Migration tests must verify **business idempotency keys** or transaction IDs bind accurately and prevent double-commits even when retrying with new credentials.

**Never** "optimize" by re-accepting used nonces to ease legacy retries. That breaks replay protection.

### 12.3. When the nonce store fails

If Redis/nonce service is unavailable, even matching V1/V2 MACs must never fall back to legacy once HMAC is required. The server must fail closed, separating infrastructure errors from invalid credentials. Run fault injection in staging, and run chaos in production only within tightly bounded, approved limits.

## 13. Key Rotation/Revocation, Caching, and Policy Consistency

Systems often cache key metadata, shared secrets, key states, or allowed signature profiles. Migration turns dangerous if caching delays `HMAC_V2_REQUIRED` enforcement or V1 key revocation.

### 13.1. Timeline-based testing

~~~text
T0: V1 key K1 active, V2 key K2 not yet active
T1: K1 + K2 active in overlap, client DUAL
T2: Client HMAC_V2_REQUIRED
T3: K1 revoked, K2 active
T4: Key/policy store unreachable
~~~

Test each milestone:

| Milestone | Expected |
|---|---|
| T0 | Policy-compliant V1 requests accepted; V2 accepted only if enabled |
| T1 | Valid V1/V2 keys/profiles accepted; replays blocked |
| T2 | Even valid V1 MAC returns `401`; valid V2 succeeds |
| T3 | K1 rejected across all replicas, even with warm caches |
| T4 | No grants from stale policy beyond bounds; fail closed when unverifiable |

**Cache TTL does not provide instant revocation.** Where immediate revocation is required, implement reliable online checks/invalidations and disconnect policies. A late cache load must never "resurrect" an active K1 entry after a revocation event.

### 13.2. Never rotate secrets unpredictably mid-test

When testing **signature migration**, hold keys/secrets steady and vary only profiles; when testing **key rotation**, hold the canonical profile steady to isolate key-lifecycle logic. When testing both together, keep isolated cases alongside a combined E2E case.

Never test revocation using live partner production keys. Use scoped synthetic keys in staging or approved production probe keys.

## 14. SDK, Gateway, and Canonical Request Compatibility

Migration spans more than the backend. Client SDKs in different languages can encode URIs, headers, and bodies differently:

| Case | How old/new clients can diverge | What to test |
|---|---|---|
| HTTP method | Lowercase/uppercase | Canonical casing per contract |
| Public path | Gateway rewrites to internal path | Server checks trusted signed public target |
| Query | Reordering, duplicates, percent-encoding | Consistent raw/canonical query interpretation |
| Headers | Duplicates, whitespace, casing, newlines | Header selection/normalization per contract |
| Body | JSON key order, whitespace, Unicode, gzip | SHA-256 over exact signed bytes |
| Timestamp | Unix seconds vs ISO-8601, timezones | Exact format/window, boundary tests |
| Nonce | Charset, uniqueness, TTL | Zero replays; zero cross-client collisions |
| Base64 | Standard vs URL-safe, padding | Strict decoding per profile |
| HMAC algorithm | SHA-256 vs SHA-512; output length | Profile allowlist, no arbitrary JCA |
| Key ID | Old/new format or tenant-scoped | Never fetch wrong secret/tenant |
| Retries | Client re-signs timestamp/nonce | Business idempotency still holds |

**Never use a new SDK to generate both expected vectors and actual requests and claim backward compatibility.** Run the real supported **old SDK**, the real **new SDK**, and golden vectors from an independent implementation. If old clients cannot adopt new headers immediately, define explicit overlap compatibility contracts.

### 14.1. Gateway path mapping and header spoofing

Example:

~~~text
Client signs: POST /public/v2/payments?account=A123&mode=preview
Gateway maps: POST /payments?account=A123&mode=preview
Handler runs: payments.create
~~~

In proxy tests, verify:

1. Positive V2 signature succeeds on the public route.
2. Old MAC with altered signed path/query → rejected pre-handler.
3. Client injects spoofed `X-Original-URI`/`X-Internal-Route-Id` → never selects canonical path.
4. Variants with `%2F`, `%2e`, `//`, semicolons, and double decoding never bypass security matchers.
5. HTTP/2 `:path` → HTTP/1.1 request-target never changes the effective operation.
6. Body bytes and signed headers stay intact or follow explicit proxy-transform signing rules.

Never set `permitAll` on old aliases just because the gateway rewrites paths. If multiple public routes map to one handler, every route must enforce matching authentication and authorization policies.

## 15. Shadow Verification, Dual-Run, and Limits of Observation

Teams often run **shadow mode** before enforcing HMAC:

~~~text
Request during migration:
  ├── Legacy authentication decides whether the request is accepted
  └── V2 shadow verifier only observes/scores compatibility
            (never grants access and never invokes the handler a second time)
~~~

Mandatory constraints:

- When legacy requests **lack V2 headers/signatures**, shadow cannot claim HMAC V2 would pass; record only "not evaluable."
- Shadow verifier must never issue a separate `Authentication`, alter routing, trigger side effects, or claim production nonces affecting subsequent enforcement.
- To test replay in shadow, use synthetic data/isolated namespaces and note it **does not prove** production anti-replay works.
- Shadow evaluates HMAC using properly scoped keys/secrets under bounded CPU/I/O and never logs full canonical requests or secrets.
- Shadow pass rate is only a **compatibility signal**, not a security gate for `HMAC_V2_REQUIRED`.

Once switched to enforce, the server requires HMAC V2; never treat prior shadow passes as an "auth pass" for other requests.

### 15.1. Dual accept vs dual signature

**Dual accept:** server allows one of several schemes **per client policy**, with each request verified by one explicit scheme. **Dual signature:** one request carries two MACs and policy requires one or both. Under dual signature, if a client is `HMAC_V2_REQUIRED`, a valid V1 MAC **never saves** an invalid V2 MAC. Never turn a mandatory AND into an OR.

## 16. Fault Injection and Performance Testing During Migration

### 16.1. Systems can fail differently per profile

| Fault | Expected behavior |
|---|---|
| Key repository unavailable | Never treat errors as unknown keys; fail closed |
| Policy store unavailable | Never auto-downgrade clients to legacy/V1 |
| Nonce store unavailable | Never allow HMAC requests lacking claimed nonces |
| One replica has stale migration state | Never accept banned schemes beyond propagation SLA |
| Old gateway route config in one region | Never mis-verify signed targets; alert on drift |
| Server clock skew | Timestamp window enforces policy; detect anomalies |
| Secret manager returns wrong key version | MAC fails against mismatched secret |
| Cache stampede on new key release | Apply limits/backpressure, never credential fallback |
| New SDK retries after timeout | Zero duplicate side effects via idempotency |
| Signature decoder receives invalid bytes | Reject; never accept truncated MACs |

**Staging** is ideal for shutting down simulated Redis, injecting network partitions, or running concurrency races. **Production** should rely on synthetic no-ops and metrics/health checks; direct fault injection requires explicit owners and approved blast radius.

### 16.2. Measuring latency and backend load

Migration can add key lookups, body hashing, HMAC verification, and nonce claiming per request. Compare:

- End-to-end request latency p50/p95/p99 by route/profile.
- HMAC authentication duration, key lookup hit/miss rates, remote key-store QPS.
- Nonce claim latency/errors, cache TTL/evictions, and in-flight lookups.
- `401`/`403`/`503`, replay rejections, invalid signatures, unsupported profiles.
- CPU/heap/GC, Servlet thread pools, or WebFlux event-loop saturation.
- Business success and duplicate idempotency outcomes.

Never use client ID/key ID/nonce/timestamp/raw signature as metric labels; choose profile enums, route templates, outcome/reason enums, and deployment versions. A faster p99 **never compensates** for leaving legacy fallback open to V2-required clients.

## 17. Canaries and Go/No-Go Criteria

A rollout should separate **feature support** (server understands V2) from **policy enforcement** (client requires V2):

~~~mermaid
flowchart TD
    A[Publish contract + golden vectors] --> B[Server supports V2 in staging]
    B --> C[Integration + gateway + distributed tests]
    C --> D[Server canary with telemetry]
    D --> E{Compat + security gates PASS?}
    E -- No --> F[Freeze, triage, safe rollback/forward-fix]
    E -- Yes --> G[Enable DUAL for client cohort]
    G --> H[Observe V2 SDK + key rotation]
    H --> I{Client eligible for V2 required?}
    I -- No --> H
    I -- Yes --> J[Enforce V2 per client]
    J --> K[Re-test no fallback + multi-replica]
    K --> L[Retire legacy/V1 within approved bounds]
~~~

### 17.1. Security gates that must never be relaxed

| Gate | PASS | HARD STOP |
|---|---|---|
| Signed request | V2 SDK and server agree on canonical bytes | Valid signature still `401` behind proxy |
| Missing/invalid MAC | Protected routes reject | Handler runs without MAC |
| Migration state | V2-required client cannot enter legacy/V1 | Any pod accepts a banned scheme |
| Revocation | Old keys rejected per policy | Revoked key accepted outside bounds |
| Replay | Atomic claim across replicas | Two replays produce side effects |
| Authorization | Valid MAC lacking permission returns `403` | Cross-tenant/cross-resource access |
| Fail closed | Key/nonce/policy store failure never bypasses | Fallback to preserve uptime |
| Gateway contract | Public target ↔ effective route aligned | Verify operation A, execute B |
| Observability | Measures accepted/rejected/unavailable by profile | Secrets or high-cardinality inputs in metrics/logs |

Some availability/latency thresholds may vary by release; **any security bypass is a hard stop**, never offset by higher `2xx` rates.

### 17.2. Which rollbacks are safe?

Software rollbacks must still respect **current policy and key states**:

- **Safe** to roll back binary/gateway configs if the prior version still enforces V2-required policies, anti-replay, and revoked-key rejections.
- **Forbidden** to auto-re-enable legacy API keys/V1 for V2-pinned clients, resurrect revoked secrets, or wipe nonce history.
- If the old build cannot uphold new policies, fix forward, isolate routes, or reject requests safely.
- Post-rollback, rerun **negative downgrade/replay/revocation/authz tests**, not merely positive smoke tests.

Rolling back from a V2 bug may require approving a **time-bounded exception for specific clients**; that is an audited security decision, never silent verifier fallback.

## 18. Migration Test Matrix for CI/Staging/Production

| Case | CI/unit | Staging E2E | Production-safe |
|---|---|---|---|
| V1/V2 golden vectors | Mandatory | Mandatory | Synthetic check if permitted |
| Old SDK with legacy/V1 in overlap | Yes | Yes via gateway | Canary with test client |
| New SDK with V2 | Yes | Yes via gateway | Read-only synthetic |
| Legacy/V1 when V2-required | Yes | Yes across all replicas | Safe negative probe |
| Mixed/duplicate credential headers | Yes | Yes | Within approved scope |
| Altered signed method/path/query/body | Yes | Yes | Selected synthetic cases |
| Timestamp boundary/clock skew | Fixed clock | Multi-node | Drift telemetry monitoring |
| Concurrent nonce replay | Fake atomic | Redis, ≥2 replicas | Only if explicitly approved |
| Cross-version nonce reuse | Yes | Yes | Never mutate real live state |
| Key rotation/revocation/cache invalidation | Yes | Yes | Dedicated synthetic key scope |
| Key/policy/nonce store unavailable | Fake error | Fault injection | Health/availability monitoring |
| Authn `401` vs authz `403` | Yes | Yes | Synthetic restricted route |
| Tenant isolation | Yes | Yes | Synthetic tenants only |
| Gateway rewrite/HTTP2/path ambiguity | Adapter unit | Real proxy | Bounded spot checks |
| Business idempotency across schemes | Yes | DB/event transaction test | Never create fake live transactions |
| Rollback and re-verify policy | Orchestration test | Staging rollback | Verify after real rollback |

**Important:** if a "v1 blocked" test uses an already-claimed nonce or an already-revoked V1 key, `401` does not prove V2-required policy enforcement. Fixtures must separate these causes.

## 19. Practice Plan: A Migration Testing Session

A hands-on sequence for development/operations teams:

1. **Lock specifications.** Document schemes, profiles, canonical bytes, key states, server policies, and nonce TTLs. Select independent golden vectors.
2. **Prepare fixtures.** Create synthetic clients A/B, legacy/V1/V2 keys, fixed clocks, isolated nonce namespaces, and a protected no-op endpoint.
3. **Verify baseline.** Old SDK succeeds under allowed legacy/dual states; new SDK succeeds under dual.
4. **Run negative crypto.** Alter path/query/body post-signing while keeping old signatures; check key/profile mismatches and duplicate headers.
5. **Advance policy.** Set client A to `HMAC_V2_REQUIRED` on server; test **cryptographically valid** legacy and V1 credentials and assert rejection.
6. **Verify authorization.** Client B with valid V2 MAC lacking `payments:write` must receive `403` with zero side effects.
7. **Verify replay.** Concurrently submit V1/V2 during overlap with the same nonce, then retry the same business operation with a different nonce to test idempotency.
8. **Verify revocation.** Warm caches on two replicas, revoke synthetic V1 key, and confirm policy propagates within SLA bounds.
9. **Verify gateway.** Sign public URI through actual ingress; test spoofed forwarded metadata and ambiguous encoded paths.
10. **Fault injection.** In staging, make policy/key/nonce stores unavailable; all unverifiable scenarios must fail closed.
11. **Canary.** Run safe probes on the new release, comparing `401`/`403`/`503`, p95/p99, and client adoption by parsed profile.
12. **Verify rollback.** Test reverting to the old build without restoring out-of-policy legacy/V1; record decisions/exceptions if any.

### 19.1. How should test run results be recorded?

~~~yaml
test_run: migration-hmac-fixture-001
environment: staging
server_release: synthetic-release-id
policy_state: HMAC_V2_REQUIRED
client_id: synthetic-partner-a
contract_profile: v2
clock_utc: "2026-11-28T10:00:00Z"
checks:
  golden_v2: PASS
  new_sdk_positive: PASS
  legacy_downgrade_rejected: PASS
  v1_downgrade_rejected: PASS
  changed_query_rejected: PASS
  cross_version_replay_protection: PASS
  revoked_key_rejected_all_replicas: PASS
  authz_readonly_denied_write: PASS
  policy_store_failure_closed: PASS
  gateway_public_target_binding: PASS
  no_side_effect_on_rejections: PASS
decision: GO
~~~

This is an **illustrative record, not an executed run log**. Real systems must attach traces/CI reports and references to audited evidence, timestamps, approvers, policy/key versions, and tested replica counts. Self-asserted `PASS` entries never substitute for verification data.

## 20. Final Checklist Before Retiring the Legacy Scheme

- [ ] Usage-based SDK/client inventory complete, including low-traffic batch jobs and regional integrations.
- [ ] V1/V2 contracts versioned: method, public path/query, signed headers/body, encoding, signature format, MAC algorithm.
- [ ] Golden vectors fix expected bytes/MACs and are independently verified across SDK and server.
- [ ] Migration state is server-managed, never read from client headers; policies are audited/versioned.
- [ ] Acceptance matrix tested per state/client, including **valid legacy/V1 rejected post-cutover**.
- [ ] Zero automatic fallback from bad V2 to V1 or legacy API keys; mixed credential headers handled per contract.
- [ ] V1 and V2 keys/secrets have independent lifecycles; revoked keys cannot pass via stale caches outside policy.
- [ ] Timestamps use trusted clocks and atomic nonce claims with cross-version scope tested; retry idempotency independent.
- [ ] Authn and authz tested independently; zero cross-tenant/cross-resource access leakage.
- [ ] Post-signing changes to path/query/header/body rejected per contract, including across gateways/proxies.
- [ ] Policy/key/nonce store unavailability fails closed; staging fault injection PASSED.
- [ ] Rejected cases never invoke handlers, write DBs, publish events, or trigger downstream writes.
- [ ] Canaries include both positive **and** negative probes on target builds, ingresses, and critical regions/replicas.
- [ ] Metrics use bounded profile/outcome/reason enums without leaking secrets, raw signatures, nonces, or unverified key IDs.
- [ ] Rollbacks never re-enable retired credentials/algorithms or wipe nonces; exception owners and approvals defined.
- [ ] Confirmed partners received notices, deadlines, key rotation guidance, and security support channels.
- [ ] Post-retirement of legacy/V1, ran tests with **mathematically valid old credentials** confirming every pod/region rejects them.

## 21. Conclusion

**Testing HMAC migration** tests the boundary between **bounded compatibility** and **undiminished security**. It does not end when the new SDK computes a MAC or a valid request gets `200`; the system must prove **legacy is blocked on schedule, V1 cannot rescue an invalid V2, revoked keys never resurrect, nonces cannot replay, and authorization still guards the right resources**.

A trustworthy strategy moves from **independent golden vectors → policy matrix → Spring Security/HTTP integration → gateway contracts → multi-replica/fault tests → canary/rollback**. Each layer requires positive and negative assertions alongside proof of **zero side effects on rejection**. Only when both in-window compatibility and retirement of old paths are proven can migration be considered complete.

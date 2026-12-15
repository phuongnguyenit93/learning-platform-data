# Tenant Testing in Multi-Tenant HMAC Authentication Systems

## 1. Testing Objective: A Valid HMAC Is Not Enough to Access the Right Tenant

A multi-tenant API system serves multiple organizations on shared infrastructure. In the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module, the client generates an HMAC signature from a shared secret and a canonical request; the server verifies the signature, checks timestamp/nonce against replay, and then enforces authorization policies. When tenants are present, the pipeline must also prove **the request is processed strictly within the authorized tenant scope**.

Suppose `client-a` belongs to `tenant-a` and owns `key-a-v2`. A request created by this very client with a valid HMAC signature yet claiming `X-Tenant-Id: tenant-b` can still be an unauthorized cross-tenant access attempt. The signature proves the client knows the shared secret; it does not grant access to `tenant-b`'s data. Conversely, if an intermediary modifies `X-Tenant-Id` in transit, the signature must fail **if the target tenant is properly included in the signed canonical request**.

Tenant testing must simultaneously prove four conditions:

1. **Accurate identity authentication:** the key ID resolves to a specific credential belonging to the right principal/client, still valid, and verified using the exact secret.
2. **Tenant binding in the request:** the target tenant and protected fields are parsed under one unified canonical contract, included in the signed data, and unaltered silently by proxies/gateways.
3. **Authorization and data isolation:** the authenticated principal operates only on permitted tenants, actions, and resources; queries and writes use the effective tenant from a trusted context.
4. **System-wide consistency:** no gateway, worker, cache, region, or auxiliary API accepts an invalid tenant context, revoked key, or replay.

This lesson presents **the testing strategy and concrete test cases**. The goal is producing evidence that multi-tenant HMAC authentication is secure across success, failure, and operational state-change scenarios.

## 2. Test Data Model and Trust Boundaries

To make testing repeatable, first pin down test data and authorization rules. Example test environment:

| Component | Tenant A | Tenant B |
| --- | --- | --- |
| Canonical Tenant ID | `tenant-a` | `tenant-b` |
| Client/principal | `client-a` | `client-b` |
| Current credential | `key-a-v2` | `key-b-v1` |
| Shared secret | `secret-A2` in test secret manager | `secret-B1` in test secret manager |
| Business data | `invoice-a-101` | `invoice-b-201` |
| Initial state | `ENABLED`, key `ACTIVE` | `ENABLED`, key `ACTIVE` |
| Default permissions | CRUD Tenant A invoices | CRUD Tenant B invoices |

The secrets in the table are **symbolic fixture names**. Never use production secrets in tests, logs, or artifacts. You can also add `key-a-v1` remaining `ACTIVE` within a key-rotation window, `key-a-v0` in `REVOKED`, and a principal `processor` holding managed grants for specific actions across A/B.

Trust-relationship model:

~~~mermaid
flowchart LR
    R["Request: tenant claim, key ID, HMAC"] --> V["Verifier: credential lookup + HMAC + replay"]
    K[("Credential registry")] --> V
    V --> P["Authenticated principal"]
    P --> A["Authorization: principal + target tenant + action + resource"]
    G[("Tenant grants / policy")] --> A
    A --> T["Trusted Effective TenantContext"]
    T --> S["Service / Repository"]
    S --> D[("Data with tenant_id")]
~~~

Distinguish **request tenant** (untrusted), **credential owner tenant** in the registry, and **effective tenant** after permission checks. If the design does not support cross-tenant delegation, effective tenant must match owner tenant; if delegation exists, permission for the target tenant must be checked separately rather than inferred from HMAC.

### Invariants That Tests Must Uphold

| Invariant | Failure Signal to Detect |
| --- | --- |
| `keyId → credential → ownerTenant` clearly determined | Key A assigned to principal/tenant B |
| Business-affecting tenant is signed or bound per contract | Modifying tenant still leaves signature accepted |
| Only principals with matching grants access target tenant | Valid A signature queries B's invoice |
| Every resource checked against effective tenant | A's URL with B's `resourceId` still returns data |
| `DISABLED` client/tenant blocks all corresponding credentials | Switching to a new key version bypasses disabled status |
| `REVOKED`/`EXPIRED` keys can no longer authenticate | Proxy with stale cache still accepts revoked secret |
| Used nonces are rejected within the timestamp window | Replaying the same request on another node succeeds |
| Tenant context never leaks across requests or async jobs | Request B executes under previous thread's context A |
| Public error codes do not leak secrets or internal state | Detailed messages allow enumerating tenants or keys |

Every test case should state **which secret the client used to sign**, **the claimed tenant**, **the expected effective tenant**, **credential status**, and **expected data impact**. Checking HTTP status codes without inspecting data and audits can miss cross-tenant write bugs.

## 3. Preparing a Reproducible Test Environment

The test suite should establish independent fixtures:

1. **Tenants and clients:** create tenants A and B with explicit client/key ownership; include `ENABLED`/`DISABLED` client and tenant states.
2. **Credentials:** create current keys, overlapping rotation keys, `REVOKED`, `EXPIRED`, and `NOT_YET_VALID` keys; distinct secrets and non-reused key IDs.
3. **Data:** create tenant-distinct resource IDs plus one case of identical IDs across both tenants if allowed by the system; snapshot DB state before sending requests.
4. **Clock:** use a fixed/injected `Clock`, e.g., `2026-11-28T04:00:00Z`; test timestamp and expiry boundaries independently of test runner wall time.
5. **Replay store:** isolate test namespaces between cases, yet use **the same nonce store** across multiple verifiers when testing concurrency/multi-node behavior.
6. **Gateway:** run through the same proxy/ingress/route-rewrite topology as production; inspect canonical targets before and after the proxy without leaking bodies or secrets.
7. **Audits and data:** inspect results in DB, event bus, and test security logs to prove zero unintended cross-tenant access.

Use an HMAC signer **independent of the server verifier** to generate canonical test vectors. If unit tests call the server's own canonicalization helper for both client and server, both sides can share a bug while tests stay green. For contract tests, pin input bytes, canonical bytes, and expected signatures using a second implementation or vetted vectors.

Keep fixtures explicit about **environment, point in time, and signing contract version**. Assumptions such as "tenant ID is always lowercase," "query parameters sorted by UTF-8 bytes," or "body hash computed on raw bytes" must be specified in the contract rather than left to implicit framework behavior.

## 4. Authentication and Tenant-Binding Test Group

### 4.1. Minimum Positive/Negative Matrix

| Test ID | Signing Key/Secret | Signed Target Tenant | State / Condition | Expectation |
| --- | --- | --- | --- | --- |
| T-AUTH-01 | A2 | A | Client/key `ENABLED`/`ACTIVE` | Authenticates, executes in A if authorized |
| T-AUTH-02 | B1 | B | Client/key `ENABLED`/`ACTIVE` | Authenticates, executes in B if authorized |
| T-AUTH-03 | A2 | B | No cross-tenant grant | HMAC may pass, yet authorization denies |
| T-AUTH-04 | A2 | A then header edited to B | Tenant modified after signing | Reject signature; never use B |
| T-AUTH-05 | A2 | A | Key ID header changed to `key-b-v1` post-signing | Reject; never try fallback secret |
| T-AUTH-06 | A2 | A | Key A2 `REVOKED` | Reject despite valid HMAC |
| T-AUTH-07 | A2 | A | Tenant A `DISABLED` | Reject; no bypass via another key |
| T-AUTH-08 | A2 | A | Client A `DISABLED` | Reject all keys of client A |
| T-AUTH-09 | A2 | A | Key A2 past `expires_at` | Reject per server clock |
| T-AUTH-10 | A2 | A | Key A2 before `valid_from` | Reject |
| T-AUTH-11 | A2 | A | Body modified after signing | Reject HMAC |
| T-AUTH-12 | A2 | A | Invalid nonce/timestamp or reused nonce | Reject replay or stale request |
| T-AUTH-13 | A2 | B | Explicit grant for action/resource and B `ENABLED` | May be permitted per delegation policy |
| T-AUTH-14 | A2 | B | Grant on B exists, yet wrong action or expired | Reject authorization |

You must test **validly signing a request for tenant B with A's own secret** (T-AUTH-03). This is an essential test: the system must still deny due to missing permissions even though there is zero cryptographic error.

For APIs that do not expose tenant status details, authentication failures can return `401` per contract; authenticated-but-unauthorized cases can return `403` or a resource-masking response (such as `404`) per policy. **What matters is consistent denial, zero data leakage, and accurate internal reason codes.**

### 4.2. Distinguishing Errors in Internal Logs

| Scenario | Expected Internal Check Code |
| --- | --- |
| Key ID missing / owner mismatch | `CREDENTIAL_NOT_FOUND` or `CREDENTIAL_OWNER_MISMATCH` |
| Tenant altered relative to signed data | `SIGNATURE_MISMATCH` |
| Client signs B with secret A without grant | `TENANT_ACCESS_DENIED` |
| Credential expired or revoked | `CREDENTIAL_NOT_ACTIVE` |
| Tenant or client disabled | `CLIENT_OR_TENANT_DISABLED` |
| Nonce already used | `REPLAY_DETECTED` |
| Service did not receive trusted context | `TENANT_CONTEXT_MISSING` |

These code names are illustrative; systems do not have to match them verbatim. Tests must confirm **distinct root causes are not collapsed into "bad signature" in operational telemetry**, while public responses still avoid becoming enumeration tools.

## 5. Testing Tenant-Bearing Canonical Request Contracts

HMAC signs **bytes**, not "semantic equivalence." A single differing byte alters the signature. Suppose contract `HMAC-REQUEST-V1` builds UTF-8 lines in order:

~~~text
HMAC-REQUEST-V1
POST
/v1/invoices?currency=VND
tenant-a
key-a-v2
2026-11-28T04:00:00Z
nonce-0001
<sha256-hex-of-body-bytes>
~~~

The last line is a placeholder; actual vectors must use the real digest and specify newline formatting, URI normalization, and raw body bytes. Another product's contract may use a different layout, yet **client, gateway, and verifier must produce identical canonical bytes for any permitted request**.

### Canonicalization Matrix

| Input Variant | Test Condition |
| --- | --- |
| `X-Tenant-Id: tenant-a` vs `Tenant-A` | Reject non-canonical representation or normalize strictly per contract |
| Tenant value with leading/trailing whitespace | Signer and verifier must never interpret differently |
| Two `X-Tenant-Id` headers | Reject ambiguous request; never pick arbitrarily |
| Path tenant A, header B | Reject per tenant-source reconciliation rules |
| Query `a=1&b=2` vs `b=2&a=1` | Canonical bytes match contract; no arbitrary ordering |
| Duplicate query parameter `a=1&a=2` | Preserve/sort/reject rules explicitly verified |
| `%2F` vs `/` in path | Must not decode into a different tenant path outside contract |
| `%2f` vs `%2F` | Normalization outcome verifiable; no double decoding |
| Unicode or Vietnamese diacritics in URI/body | Stable UTF-8 encoding; body hash reflects exact bytes |
| JSON with different field order or whitespace | When hashing raw body bytes, signature changes as expected |
| Empty body, `{}`, `null` body | Distinct digests handled accurately |
| Method `GET` vs `POST` | Changing method invalidates signature |
| Multiple `Content-Type` or signed header variants | Parser handles/rejects per contract without ambiguity |
| Client sends `X-Original-URI` / `X-Forwarded-Host` | Spoofed values never used as trusted canonical input |
| Proxy rewrites `/tenants/A/...` to `/...` | Signer and verifier use exact specified canonical target |

Two checks must run independently: (1) **client signed bytes** equal exact verifier bytes; (2) **effective tenant** after HMAC and authorization is the permitted tenant. A valid signature does not prove the tenant test passed.

A sound practice is snapshotting **safe canonical bytes on test fixtures** and asserting against verified reference vectors. Never log production canonical requests when they contain sensitive data.

## 6. Java 17 + JUnit 5 Example: Valid Signature Still Cannot Cross Tenants

The snippet below is a **minimal test harness that can live in the test source set** of a Java 17 project with JUnit Jupiter. It tests boundary logic: real HMAC signing with two separate test secrets, checking signature, nonce, credential status, and resource tenant. The example maps one tenant per credential without delegation.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Duration;
import java.time.Instant;
import java.util.Base64;
import java.util.HashMap;
import java.util.HashSet;
import java.util.HexFormat;
import java.util.Map;
import java.util.Set;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class TenantHmacBoundaryTest {
    private static final Instant SERVER_NOW =
        Instant.parse("2026-11-28T04:00:00Z");

    enum Outcome {
        ALLOWED, AUTHENTICATION_FAILED, TENANT_FORBIDDEN
    }

    record Credential(
        String keyId,
        String ownerTenant,
        byte[] secret,
        boolean active
    ) {}

    record Request(
        String keyId,
        String tenant,
        String method,
        String canonicalTarget,
        String timestamp,
        String nonce,
        byte[] body,
        String signature
    ) {}

    private Map<String, Credential> registry;
    private Set<String> seenNonce;
    private Set<String> disabledTenants;

    @BeforeEach
    void setup() {
        registry = new HashMap<>();
        registry.put("key-a-v2", new Credential(
            "key-a-v2", "tenant-a",
            "test-secret-a-with-independent-entropy".getBytes(
                StandardCharsets.UTF_8), true));
        registry.put("key-b-v1", new Credential(
            "key-b-v1", "tenant-b",
            "test-secret-b-with-independent-entropy".getBytes(
                StandardCharsets.UTF_8), true));
        seenNonce = new HashSet<>();
        disabledTenants = new HashSet<>();
    }

    private static String canonical(Request req) {
        byte[] digest;
        try {
            digest = MessageDigest.getInstance("SHA-256")
                .digest(req.body());
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException(ex);
        }

        return String.join("\n",
            "HMAC-REQUEST-V1",
            req.method(),
            req.canonicalTarget(),
            req.tenant(),
            req.keyId(),
            req.timestamp(),
            req.nonce(),
            HexFormat.of().formatHex(digest));
    }

    private static byte[] hmac(byte[] secret, Request req) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(secret, "HmacSHA256"));
            return mac.doFinal(
                canonical(req).getBytes(StandardCharsets.UTF_8));
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException(ex);
        }
    }

    private Request signed(String keyId, String tenant, String nonce) {
        Request unsigned = new Request(
            keyId, tenant, "POST", "/v1/invoices",
            SERVER_NOW.toString(), nonce,
            "{\"amount\":100}".getBytes(StandardCharsets.UTF_8),
            null);

        byte[] bytes = hmac(registry.get(keyId).secret(), unsigned);
        return new Request(
            keyId, tenant, unsigned.method(),
            unsigned.canonicalTarget(), unsigned.timestamp(),
            unsigned.nonce(), unsigned.body(),
            Base64.getEncoder().encodeToString(bytes));
    }

    private Outcome process(Request req, String resourceOwnerTenant) {
        Credential key = registry.get(req.keyId());
        if (key == null || !key.active()
                || disabledTenants.contains(key.ownerTenant())) {
            return Outcome.AUTHENTICATION_FAILED;
        }

        Instant timestamp;
        try {
            timestamp = Instant.parse(req.timestamp());
        } catch (RuntimeException invalidTimestamp) {
            return Outcome.AUTHENTICATION_FAILED;
        }
        if (Duration.between(timestamp, SERVER_NOW).abs()
                .compareTo(Duration.ofMinutes(5)) > 0) {
            return Outcome.AUTHENTICATION_FAILED;
        }

        byte[] supplied;
        try {
            supplied = Base64.getDecoder().decode(req.signature());
        } catch (RuntimeException invalidSignature) {
            return Outcome.AUTHENTICATION_FAILED;
        }
        byte[] expected = hmac(key.secret(), req);
        if (supplied.length != expected.length
                || !MessageDigest.isEqual(supplied, expected)) {
            return Outcome.AUTHENTICATION_FAILED;
        }

        // In-memory test; production must use atomic operations,
        // TTL, and a shared nonce store across all gateways/verifiers.
        if (!seenNonce.add(req.keyId() + ":" + req.nonce())) {
            return Outcome.AUTHENTICATION_FAILED;
        }

        // HMAC verified, yet still must check target tenant
        // and the tenant actually owning the resource.
        if (!key.ownerTenant().equals(req.tenant())
                || !req.tenant().equals(resourceOwnerTenant)) {
            return Outcome.TENANT_FORBIDDEN;
        }

        return Outcome.ALLOWED;
    }

    @Test
    void ownTenantWithValidHmacIsAllowed() {
        Request req = signed("key-a-v2", "tenant-a", "n-001");
        assertEquals(Outcome.ALLOWED, process(req, "tenant-a"));
    }

    @Test
    void correctlySignedRequestToOtherTenantIsDenied() {
        // Client A deliberately signs tenant B using A's own secret.
        Request req = signed("key-a-v2", "tenant-b", "n-002");
        assertEquals(
            Outcome.TENANT_FORBIDDEN, process(req, "tenant-b"));
    }

    @Test
    void changingTenantAfterSigningInvalidatesSignature() {
        Request original = signed("key-a-v2", "tenant-a", "n-003");
        Request tampered = new Request(
            original.keyId(), "tenant-b", original.method(),
            original.canonicalTarget(), original.timestamp(),
            original.nonce(), original.body(), original.signature());

        assertEquals(
            Outcome.AUTHENTICATION_FAILED,
            process(tampered, "tenant-b"));
    }

    @Test
    void resourceOfOtherTenantIsDeniedEvenWithOwnTenantClaim() {
        Request req = signed("key-a-v2", "tenant-a", "n-004");
        assertEquals(
            Outcome.TENANT_FORBIDDEN, process(req, "tenant-b"));
    }

    @Test
    void disabledTenantCannotUseActiveCredential() {
        disabledTenants.add("tenant-a");
        Request req = signed("key-a-v2", "tenant-a", "n-005");
        assertEquals(
            Outcome.AUTHENTICATION_FAILED,
            process(req, "tenant-a"));
    }

    @Test
    void sameNonceCannotBeUsedTwice() {
        Request req = signed("key-a-v2", "tenant-a", "n-006");
        assertEquals(Outcome.ALLOWED, process(req, "tenant-a"));
        assertEquals(
            Outcome.AUTHENTICATION_FAILED,
            process(req, "tenant-a"));
    }

    @Test
    void swappingKeyIdAfterSigningDoesNotFindMatchingSecret() {
        Request original = signed("key-a-v2", "tenant-a", "n-007");
        Request wrongKey = new Request(
            "key-b-v1", original.tenant(), original.method(),
            original.canonicalTarget(), original.timestamp(),
            original.nonce(), original.body(), original.signature());

        assertEquals(
            Outcome.AUTHENTICATION_FAILED,
            process(wrongKey, "tenant-a"));
    }
}
~~~

**Limitations of the illustrative code:** `process` only simulates a test pipeline with two tenants, one endpoint, and one policy `ownerTenant == requestedTenant == resourceOwnerTenant`. It does not check client status, full key lifecycles, delegated grants, duplicate headers, input lengths, canonical URIs through a proxy, real DB data, or shared nonces in a distributed system. In production, secrets must come from a secret vault, body bytes and canonical targets must be produced by a trusted protocol layer, and tenant/credential freshness must be controlled. Never copy this test-harness logic directly as a production verifier.

Using `HashSet` for `seenNonce` is valid only for sequential unit tests. Anti-replay integration tests must use Redis, a DB, or a real store with atomic insert-if-absent across all verifiers and a TTL covering the timestamp window. This test proves **expected behavior at one checkpoint**, not full integration.

## 7. Testing Real Resources and Data: Preventing Cross-Tenant IDOR

If a system exposes `GET /v1/invoices/{invoiceId}`, a common bug is looking up the invoice by `invoiceId` and returning it immediately because the HMAC passed. Client A can then guess B's IDs and read B's invoices.

The test suite must enforce two layers of conditions:

- `authenticatedTenantContext.effectiveTenantId == tenant-a`.
- The resource in the database actually belongs to `tenant-a`, or has confirmed explicit sharing/delegation permissions.

Safe query example:

~~~sql
SELECT invoice_id, tenant_id, amount, status
FROM invoices
WHERE tenant_id = :effective_tenant_id
  AND invoice_id = :invoice_id;
~~~

For updates:

~~~sql
UPDATE invoices
SET status = :new_status
WHERE tenant_id = :effective_tenant_id
  AND invoice_id = :invoice_id
RETURNING invoice_id, tenant_id, status;
~~~

Tests must verify **zero rows belonging to tenant B were read, modified, or deleted** when the request authenticated as tenant A. Inspect database state **before and after** the request. Never treat HTTP `403` as sufficient if the service mutated data first and returned an error from a late-running filter.

### Essential Data Test Cases

| Surface | Scenario | Expected Evidence |
| --- | --- | --- |
| GET by ID | A uses B's invoice ID | Returns no B body/metadata; DB unchanged |
| LIST + pagination | A sends cursor/page token generated by B | Zero B records appear; cursor bound to tenant |
| CREATE | A sends body `tenantId=B` despite A path/header | Reject or derive tenant from trusted context; no row created in B |
| UPDATE/DELETE | A edits ID existing only in B | Zero B rows affected |
| Bulk API | ID list mixes A and B | Policy enforced per item or entire request rejected per contract |
| Search/export | A filters/queries to discover B's data | Returns only A's data, including aggregate counts and export files |
| File/object storage | A uses B's object key | Storage lookup binds tenant and permissions; no presigned URL for B |
| Cached response | A and B request same URL/resource key | Cache namespaced by tenant and matching policy |
| Async job/event | A creates job targeting B's resource | Worker rejects B's data and ignores caller-supplied tenant headers |
| Errors/reporting | A intentionally passes B's ID | No leak of owner, schema, storage path, or B's data in errors |

A subtle bug: an API blocks GET on B yet its **export** or **batch** endpoint runs a query omitting `tenant_id` and leaks B's data. Run the same negative test suite across **every data access path**: REST, GraphQL, batch jobs, workers, and internal tools capable of handling client requests.

When using PostgreSQL Row-Level Security, test under the real executing database role to verify the tenant policy is active and session tenant state resets properly upon returning connections to the pool. Seeing `tenant_id` in SQL alone does not prove RLS or connection pooling is safe.

## 8. Testing Tenant Context Across Gateways, Proxies, and Microservices

In practice, HMAC may be verified at the gateway, which then forwards the authenticated identity and tenant to backend services. Variants to test:

~~~mermaid
sequenceDiagram
    participant C as Client A
    participant G as API Gateway
    participant S as Invoice Service
    participant DB as Database
    C->>G: Key A + signed tenant-a
    G->>G: Verify HMAC, replay, tenant policy
    G->>S: Authenticated tenant-a context
    S->>DB: Query WHERE tenant_id=tenant-a
    DB-->>S: Only A's data
    S-->>C: Result A
    Note over C,G: Client also sends X-Authenticated-Tenant: tenant-b
    C->>G: Forged internal header
    G->>G: Strip forged header; create fresh context
~~~

### Key Integration Test Cases

1. **Forged internal headers:** client sends `X-Authenticated-Tenant: tenant-b`. The gateway must strip any client-sent value and generate internal context from authentication and policy results. The service must not read external headers to replace trusted context.
2. **Gateway bypass:** call a service endpoint directly that relies on tenant headers without verifying provenance. Expectation: reject when lacking mTLS, a verified internal token, or equivalent authentication.
3. **Proxy rewrite:** client signs the original path/query; gateway rewrites the route. The verifier must use the canonical URI form defined by contract. Test actual requests through ingress, proxy, gateway, and service—not just calling the verifier directly.
4. **Header duplicates/casing:** multiple `X-Tenant-Id` headers, whitespace, uppercase tenants, multiple key ID headers, HTTP/1.1 to HTTP/2 translation. Gateway and backend parsers must agree and reject ambiguity.
5. **Propagation:** gateway determines effective tenant A yet the service receives tenant B due to an overwriting header or interceptor. Expectation: service rejects and touches no data.
6. **Thread/context leaks:** alternate requests A and B across the same thread pool, DB connection, or reactive chain. Expectation: zero A/B data mixing; thread-local/MDC cleared; async context carries only trusted data.
7. **Service-to-service:** service A calls billing/workers with authenticated tenant over an internal channel. The consumer verifies token/audience, permissions, and event tenant; never trusts `tenantId` from external payloads.
8. **Streaming/cancellation:** request arrives for tenant A and switches to tenant B mid-stream or on retry. Expectation: context cannot be altered by external headers and each job stays bound to a stable tenant.

In proxy tests, verify **both signature and effective tenant**. A canonicalization patch might make the HMAC pass while inadvertently picking the tenant from a rewritten URI instead of the previously checked tenant.

## 9. Testing Timestamps, Nonces, and Per-Tenant Replay

HMAC does not prevent replay by itself. A valid signature can be replayed unless timestamps and nonces are enforced. In multi-tenant environments, nonce store namespacing can also create vulnerabilities.

Scenarios:

| Case | Execution | Expectation |
| --- | --- | --- |
| R-01 | Send the exact same request A twice to the same node | Second attempt rejected |
| R-02 | Send request A to node 1 then replay to node 2 | Second attempt rejected cluster-wide |
| R-03 | Two identical requests arrive concurrently | Only one request registers the nonce |
| R-04 | Timestamp older than allowed window | Rejected before business execution |
| R-05 | Timestamp right at window boundary | Matches exact inclusive/exclusive contract rule |
| R-06 | Future timestamp exceeding clock skew | Rejected |
| R-07 | Empty, oversized, or disallowed-character nonce | Input rejected |
| R-08 | Same nonce submitted with two different keys | Handled per published nonce scope without overwriting credentials |
| R-09 | Tenant claim altered while keeping signature and nonce | Rejected by HMAC or tenant policy; never creates another context |
| R-10 | Nonce store unavailable | Fail closed; never temporarily skip checks to preserve throughput |

A replay key is often `(credentialId, nonce)` with a TTL covering the entire period a signed request can be accepted. If using `(credentialId, tenantId, nonce)`, there must be a clear contractual rationale because one credential can target multiple tenants under a delegated grant. Never let changing the tenant reopen the replay window for the same signature.

**Ordering matters:** register the nonce only after the HMAC signature passes so outsiders cannot pre-occupy a client's nonces with forged requests. Even with a fresh nonce, a request targeting an unauthorized tenant must still be denied. Tests should measure both side effects and business idempotency because anti-replay does not replace idempotency keys in flows like payments.

## 10. Testing Key Rotation, Disabled Clients/Tenants, and Cache State

A tenant can have multiple clients, each with multiple key versions. During rotation, old and new keys may both be `ACTIVE` across a transition period, yet they **do not change tenant permissions**.

| Scenario | Expectation |
| --- | --- |
| Key A v1 and v2 both `ACTIVE`, targeting tenant A | Both evaluated independently by HMAC if within valid window |
| Key A v1 `REVOKED`, v2 `ACTIVE` | v1 rejected; v2 continues operating with A's permissions |
| Tenant A `DISABLED` while key v2 is `ACTIVE` | All A's clients/keys blocked per policy |
| Client A1 `DISABLED`, client A2 still `ENABLED` in tenant A | A1 blocked; A2 evaluated independently unless tenant is also `DISABLED` |
| Tenant A re-enabled after incident | Already `REVOKED` keys remain `REVOKED`; never resurrected automatically |
| Header version changed from A v1 to A v2 after signing | HMAC mismatch |
| Client A uses key B | Rejected for owner mismatch; never grants tenant B |
| New key created for A while client remains `DISABLED` | Still rejected; rotation does not bypass client status |

### Testing State and Authorization Caches

Configure two gateways with caches. At `T0`, gateway B holds snapshot `tenant-a=ENABLED` or an allowing grant `A→B`. At `T1`, the registry commits `tenant-a=DISABLED` or revokes the grant. Immediately send requests through both gateways.

A test proving only that the database has the new state is **insufficient**. Measure:

- Did every gateway receive the new revision, or recheck against an authoritative source?
- Can a node that dropped an event or went offline keep trusting a stale snapshot beyond freshness bounds?
- Does an older `ENABLED` event arriving after a newer `DISABLED` event revert the cache?
- Are key/grant revocations enforced before sensitive business logic executes?
- When the registry, vault, or event bus fails, does the verifier **fail closed**?

A promise that "every new request after `DISABLED` commits is blocked" requires an authoritative freshness check or fail-closed mechanism when freshness cannot be proven. Plain asynchronous pub/sub and TTL caches **do not guarantee** that. Tests must document the strong or weak consistency standard actually enforced rather than claiming instant revocation while a stale-data window still exists.

## 11. Testing Delegation and Cross-Tenant Permissions

When the business allows one principal to serve multiple tenants, build explicit fixtures:

| Principal | Owner Tenant | Target Tenant | Action | Grant |
| --- | --- | --- | --- | --- |
| `processor` | `tenant-platform` | `tenant-a` | `CREATE_INVOICE` | `ALLOW` |
| `processor` | `tenant-platform` | `tenant-b` | `READ_INVOICE` | `ALLOW` |
| `processor` | `tenant-platform` | `tenant-b` | `DELETE_INVOICE` | `DENY` |
| `client-a` | `tenant-a` | `tenant-b` | Any action | `DENY` |

Mandatory tests:

1. `processor` signs a tenant B request for `READ_INVOICE` with a valid HMAC: permitted per grant.
2. Same principal, same tenant B, action `DELETE_INVOICE`: denied.
3. Grant expired or `REVOKED`: request denied even if a cache previously returned `ALLOW`.
4. Tenant B `DISABLED`: an unexpired grant must not override tenant status when policy blocks disabled tenants.
5. Principal holding only a tenant A grant cannot select B by editing path, header, or body.
6. Authorized tenant B request referencing `invoiceId` owned by tenant A: still blocked from accessing the wrong resource.
7. Downstream of the gateway, `effectiveTenant=B` context must persist and be signed/authenticated internally, ignoring client-sent headers.

Especially test **per-action and per-resource permissions**, not merely "whether the principal appears in the tenant's grant list." A `READ` grant does not imply `WRITE`, and a grant for one resource group does not cover every resource in that tenant.

## 12. Concurrency, Failure, and Property-Based Tests

### Invariant Property Tests

Using fixtures with multiple tenants, keys, and resources, run property-based tests:

> For every credential `k` belonging to tenant `A` and every resource `r` belonging to tenant `B ≠ A`, absent a valid cross-tenant grant, sending a request validly signed with `k`'s secret **must never disclose or mutate** `r`.

Systematically generate tenant IDs, key IDs, actions, paths, bodies, and request orderings. Assert both HTTP responses and final database state. Edge values should include Unicode in paths, tenant IDs with spaces, duplicate query params, similar resource IDs, and tenants with empty client lists.

### Concurrency and Race-Condition Tests

- Two requests with the same nonce hit two nodes simultaneously: only one is accepted.
- Two admins enable/disable a tenant with the same `row_version`: only one update succeeds; the other sees a conflict.
- A request passes authentication, then the tenant is `DISABLED` before data writes: policy must define **in-flight** handling; if pre-commit blocking is required, tests verify the status recheck or cancellation mechanism.
- A long-running async job starts and its grant is revoked mid-way: recheck at sensitive checkpoints per SLA, not only at enqueue time.
- `REVOKED` version 11 arrives before `ENABLED` version 10: cache does not regress.
- Requests A and B interleave on a thread pool or coroutine dispatcher: zero leftover tenant context.

### Fault Injection

Stop the registry, secret manager, replay store, authz store, gateway-to-service channel, and event consumer one by one. Expected outcome: **zero paths bypass security checks when dependencies fail**. Test HTTP timeouts, retries, circuit breakers, and logs/alerts. Avoid treating infrastructure errors as valid HMAC requests that still run business logic.

## 13. Designing an End-to-End Suite Through a Real Environment

An effective progression:

~~~mermaid
flowchart TD
    U["Unit: policy + tenant resolver"] --> C["Contract: canonical bytes and HMAC vectors"]
    C --> I["Integration: registry, DB, authz, replay store"]
    I --> G["Gateway E2E: proxy rewrite + forwarded headers"]
    G --> M["Multi-node: stale cache, rotation, revoke, concurrency"]
    M --> O["Observability: audit, metrics, zero secret leaks"]
~~~

**Unit tests** verify rules such as client/key ownership matching, effective tenant resolution, and non-bypassable permissions. **Contract tests** check byte-for-byte parity between signer and verifier against independent vectors. **Integration tests** verify DB queries, atomic nonces, credential states, and delegated grants. **End-to-end tests** traverse real ingress/gateway/services to catch rewrites, header trust, and context propagation bugs. **Fault/multi-node tests** verify stale caches, dropped events, contention, and revocation timing.

A standard E2E test spec should record:

~~~yaml
id: TENANT-E2E-004
purpose: Client A signs a valid HMAC yet lacks permission to read B's data
given:
  credential: key-a-v2
  ownerTenant: tenant-a
  targetTenant: tenant-b
  resource: invoice-b-201
  method: GET
  clock: 2026-11-28T04:00:00Z
  nonce: e2e-tenant-004
when:
  signature: valid_hmac_with_key_a
  route: through_real_gateway
then:
  authorization: denied
  response: no_tenant_b_data
  database_b_unchanged: true
  audit: tenant_access_denied
~~~

This YAML is an **illustrative test-case description**, not a configuration file for a specific framework. Similar templates can drive data-driven tests per route; what matters is that the test runner asserts every `then` condition, especially side effects and downstream tenant context.

## 14. Observing Test Outcomes and Completion Criteria

Do not merely count passing tests; collect evidence for critical boundaries.

| Evidence | Purpose |
| --- | --- |
| Request trace across gateway and services | Confirms effective tenant stayed consistent |
| Principal/key/tenant/action/result audit | Distinguishes authn, authz, and tenant-mismatch errors |
| DB A/B snapshots before and after negative tests | Proves zero other-tenant data was impacted |
| Signing comparison against independent vectors | Proves canonical request obeys contract |
| Multi-node replay results | Proves replay store is shared and atomic |
| State-cache lag/revision metrics | Measures actual revocation window |
| Proxy, registry, authz, and nonce store error counts | Surfaces fail-open paths and missed routes |
| Log/header/body inspections | Proves zero shared secrets or foreign tenant data leaked |

Logging limits: never print shared secrets or production HMAC signatures; never dump full canonical requests with sensitive bodies. Tenant/key identifiers may require masking or protection per policy. Use correlation IDs and bounded reason codes; avoid Prometheus metric labels with high tenant/key cardinality.

A test run can be considered **technically passing for the tested scope** when:

- All cross-tenant cases lacking grants are denied before reading or writing out-of-scope data.
- Valid tenant requests keep working even when another tenant is `DISABLED` or another key is `REVOKED`.
- No modification of header/path/body/tenant/key ID after signing passes HMAC against the contract.
- Replays are rejected across nodes; nonces, timestamps, and credential states behave accurately at boundaries.
- Gateway and downstream use strictly the authenticated and authorized tenant context, ignoring forged internal headers.
- Caching, rotation, and revocation enforce their defined freshness commitments even when events drop or dependencies fail.
- Tests verify responses, logs/audits, and data side effects, with zero secrets or foreign tenant data exposed.

## 15. Practice Exercise: Catching a Cross-Tenant Bug Through a Proxy

Two tenants A and B exist. Client A holds key `key-a-v3` with a valid HMAC for:

~~~http
GET /tenants/tenant-a/invoices/invoice-b-201 HTTP/1.1
Host: api.example.test
X-Key-Id: key-a-v3
X-Tenant-Id: tenant-a
X-Timestamp: 2026-11-28T04:05:00Z
X-Nonce: tenant-case-001
X-Signature: <base64-signature>
~~~

The gateway successfully verifies the HMAC, rewrites the path to `/invoices/invoice-b-201`, and forwards `X-Tenant-Id: tenant-a`. The service calls repository `findById("invoice-b-201")` **without checking the resource's tenant**.

Design a test suite answering:

1. Why can a request with a valid HMAC and tenant header A still be a cross-tenant access violation?
2. What response and database state are expected if `invoice-b-201` belongs to B?
3. How should LIST, UPDATE, DELETE, and export endpoints also be tested so no code paths are missed?
4. If the sender changes `X-Tenant-Id` to B after signing, what must happen?
5. If client A **re-signs** the request targeting tenant B, which test proves it lacks a valid grant?
6. If the service is called directly with `X-Authenticated-Tenant: tenant-b`, what must it check?

**Guidance:** The repository must obtain a trusted `effectiveTenantId` from authorization and always scope queries by tenant. The HMAC signature ensures the request was not tampered with illegally, yet grants no permission on resource B; a resource ID belonging to B must be denied or masked per contract. Altering the tenant after signing breaks HMAC; signing tenant B with secret A can pass HMAC yet must be denied by authorization when lacking a grant. Downstream services receive tenant context solely over an authenticated internal channel and must reject requests lacking a valid context.

In a multi-tenant HMAC system, **tenant testing** is complete only when verifying all three layers together: **canonical request bytes and HMAC signature**, **authorized effective tenant**, and **actual data accessed downstream of every gateway and service**. A test verifying only a valid HMAC or HTTP status will miss cross-tenant access vulnerabilities.

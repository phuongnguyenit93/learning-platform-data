# Legacy Scheme Migration — Transitioning HTTP Authentication to Versioned HMAC

## 1. What Is Legacy Scheme Migration and Why Is It Needed?

In the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** system, HTTP requests are authenticated using HMAC with a shared secret over a **canonical request**. The signing contract must specify exactly which method, URI, headers, and/or body are protected. Timestamp and nonce support anti-replay protection; key rotation manages credential lifecycles; proxies/gateways can affect how both sides interpret a request. After successful authentication, the system must still check **authorization** before executing business logic.

**Legacy authentication scheme migration** is the process of transitioning each client, credential, and authentication path from the old contract to the new contract, with a temporary compatibility mechanism and a clearly defined cutoff time. Here, a scheme means **the entire set of authentication rules**, not just the HMAC algorithm name: headers on the wire, how keys are selected, signed components, canonicalization rules, signature format, anti-replay, policy, and error reporting.

For example, an existing system currently has:

- **Legacy v0:** HMAC-SHA256 signs only `METHOD + "\n" + PATH`, without signing query parameters, business headers, body, timestamp, or nonce. Old requests can be replayed within the key's validity window, or their query/body can be modified while the signature remains valid.
- **HMAC v2:** HMAC-SHA256 signs the version, key ID, method, full request-target (path + query), `Content-Type`, timestamp, nonce, and SHA-256 digest of the body. The server accepts only credentials matching the profile, while also checking the timestamp and atomically reserving the nonce.

These are **two illustrative schemes for this lesson**, not a claim that all legacy systems use v0 in this exact way. Real services may be using static API keys, Basic Auth, a custom MAC, or another HMAC version. Before implementation, you must **inventory and document the scheme currently in operation**, rather than substituting the example's assumptions.

### Goals of migration

1. Support valid clients during the transition while keeping the new serving path operating reliably.
2. Do not create a **downgrade** path or weaker authentication fallback just because a new request fails signature verification.
3. Do not reuse weak/compromised secrets or leave old credentials accepted indefinitely.
4. Standardize the byte-level contract for method, URI, headers, and body across clients, gateways, and backends.
5. Enable anti-replay with timestamp/nonce, control idempotency, and keep authorization independent.
6. Retire the old scheme only when there is evidence that clients have migrated and the server **actually rejects** legacy requests after cutoff.

**Switching a client to sign with the new scheme does not mean migration is complete.** If the backend still has a branch accepting the old scheme or a gateway is caching legacy policy, the legacy authentication surface still exists.

## 2. Surveying Before Designing the Migration

Before writing new verification code, you need to map out the actual request paths and acceptance conditions of the old scheme.

| Inventory question | Example data to collect | Risk if skipped |
| --- | --- | --- |
| Who is using the old scheme? | Client/tenant, owner, SDK, request volume, endpoints | Clients suffer outages or continue using legacy unnoticed |
| What does the old scheme sign? | Method, path/query, headers, body, canonicalization, encoding | Retains the ability to alter unsigned content |
| How are secrets used? | Key ID, entropy, storage location, scope, key reuse, expiration date | One old key grants access across multiple clients/tenants |
| What anti-replay exists? | Timestamp, nonce, replay store, TTL, namespace, clock skew | Replay can still occur during the dual-support phase |
| How many verification points exist? | Gateway, reverse proxy, backend, sidecar, regions, batch/workers | One path continues accepting the old scheme after cutoff |
| What does the HTTP path transform? | Path decoding, query order, header folding, body compression | Client and server signatures diverge |
| Can clients upgrade? | SDK/client version, configuration, new secret distribution channel | Unable to cut off legacy on schedule |
| Are there in-flight/retried requests? | Queues, timeouts, idempotency, circuit breakers | Duplicate business execution across the two schemes |

Bind each client to a server-managed **migration state**, such as `LEGACY_ONLY`, `DUAL_ALLOWED`, `NEW_ONLY`, and `DISABLED`. These are illustrative policy names; there must be a trusted source of truth and auditable state transitions.

Distinguish three things that are easily conflated:

- **Scheme/profile:** how requests are signed and verified; changing canonicalization even while still using HMAC-SHA256 may require creating a new profile.
- **Key ID and secret:** the specific credential used with a scheme. Keys can be rotated within the same scheme without changing the request format.
- **API/business version:** for example, endpoint `/v2/orders`; this does not necessarily mean using the `hmac-v2` authentication scheme.

Do not use the API version number to guess the signing scheme. Also do not allow clients to self-determine which scheme they are authorized to use via an unverified header.

## 3. Illustrative Contract: From legacy-v0 to hmac-v2

Suppose both schemes use HMAC-SHA256 but have **two independent shared secrets** and **two different canonical schemas**. The major change is the protected fields and anti-replay, rather than changing the MAC algorithm merely to justify a new version name.

| Characteristic | `legacy-v0` | `hmac-v2` |
| --- | --- | --- |
| MAC algorithm | HMAC-SHA256 | HMAC-SHA256 |
| Signed data | `METHOD` + LF + `PATH` | Domain + scheme + key ID + method + full target + content type + timestamp + nonce + body digest |
| Query string | **Not signed** | Signed with exact canonical bytes per contract |
| Business headers | **Not signed** | `Content-Type` is signed in this example |
| Body | **Not signed** | SHA-256 of body bytes is included in the canonical request |
| Anti-replay | No signed nonce | Valid timestamp + fresh nonce, atomically reserved |
| Secret | Dedicated legacy secret | New secret, scoped per client/tenant, no legacy reuse |
| Signature on wire | Unpadded Base64url | Unpadded Base64url of the 32-byte MAC |
| Policy | Used only while client is within migration period | Mandatory once client is `NEW_ONLY` |
| End of lifecycle | Revoke credentials, disable legacy acceptance path | Maintain rotation, revocation, and monitoring |

### 3.1. Example request of the new scheme

```http
POST /v1/orders?customer=a%2Fb HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Auth-Scheme: hmac-v2
X-Key-Id: partner-a-key-2026
X-Timestamp: <valid-epoch-seconds>
X-Nonce: <fresh-nonce>
X-Signature: <base64url-no-padding>

{"sku":"A1","quantity":2}
```

Values in `<...>` are placeholders only and must be replaced with values generated in tests/SDKs. Hostnames and paths are illustrative, not real deployment endpoints.

Define the **canonical request v2** in the example as UTF-8 of **nine lines**, joined by LF (`\n`), with no trailing LF:

```text
HMAC-REQUEST
hmac-v2
partner-a-key-2026
POST
/v1/orders?customer=a%2Fb
application/json
<signed-timestamp>
<signed-nonce>
<lowercase-hex-SHA256-of-raw-body>
```

Signing rules must be specified with sufficient precision:

- `METHOD` is uppercase as defined by the profile. The HTTP method must not be arbitrarily altered after signing.
- `REQUEST_TARGET` uses origin-form consisting of path and query, with agreed bytes/encoding. In the example, `%2F` differs from `/`; do not implicitly decode, normalize, or reorder query parameters.
- `Content-Type` in the example profile is required to be a single value with exact defined bytes; duplicates and ambiguous whitespace must be rejected by the parser or normalized according to **one** published rule. Do not assume other headers are signed.
- `TIMESTAMP` is ASCII epoch seconds, with a server-configured clock-skew window; `NONCE` is a unique value within the specified namespace.
- `BODY_SHA256` is computed over the body bytes at the signing boundary agreed with the gateway/backend; do not deserialize and re-serialize JSON.
- The `hmac-v2` version and key ID are **included in the canonical request**. Modifying the scheme or key ID after signing must cause verification to fail.
- The signature is unpadded Base64url of the **full** 32-byte HMAC-SHA256. The parser must reject malformed encodings or truncated MACs unless explicitly agreed otherwise.

`HMAC-REQUEST` is a domain separator. Key material should be separated by client, purpose, and scheme; a domain separator **does not replace** key management.

### 3.2. What if legacy clients do not send a version header?

A legacy client might only send `X-Legacy-Signature` or call a dedicated ingress path. In that case, an **ingress adapter** is allowed to identify the scheme from the **specified legacy request shape** (such as a distinct header name or dedicated route), after checking for duplicates and ambiguity. It routes the request to the legacy verifier under a `LEGACY_ONLY` or `DUAL_ALLOWED` policy.

Do not implement:

```text
if verifyHmacV2(request) fails:
    try verifyLegacyV0(request)  // DANGEROUS: fallback after failure
```

Each request must be classified **before verification** and pass through **only one authentication branch**. If a request carries both legacy and new credentials or cannot be classified, reject it according to the contract; do not pick whichever branch is more permissive.

## 4. Designing the Authentication Path and Preventing Downgrade

```mermaid
flowchart TD
    A["HTTP request arrives at gateway"] --> B["Parse/validate headers, block duplicates"]
    B -->|Malformed or both schemes| X["Reject"]
    B --> C{"Select exactly one scheme"}
    C -->|Recognized legacy| D["Look up legacy policy for client"]
    C -->|HMAC v2| E["Look up v2 policy for client"]
    C -->|Unknown| X
    D -->|Legacy disallowed| X
    E -->|v2 disallowed| X
    D --> F["Build published legacy canonical string"]
    E --> G["Build hmac-v2 canonical string"]
    F --> H["Select secret for exact key/profile"]
    G --> H
    H --> I{"Is MAC valid?"}
    I -->|No| X
    I -->|Yes| J{"New scheme?"}
    J -->|Yes| K["Check freshness and reserve nonce atomically"]
    J -->|No| L["Apply transitional legacy restrictions"]
    K -->|Failure| X
    K -->|Success| M["Establish principal per credential scope"]
    L --> M
    M --> N["Authorization + business idempotency"]
    N --> O["Handler"]
```

Control points:

1. **Scheme selection is routing, not authorization.** Version headers or legacy field names are treated as untrusted input until the signature is valid. Server policy decides which principal/key is allowed to use that scheme.
2. **Each credential is bound to one scheme.** The registry should look up by `(tenant/client, keyId, scheme)`; new keys must have new secrets. If a key ID is shared across schemes, the backend must still enforce unambiguous key binding.
3. **Sign the version in the new schema.** An attacker changing `X-Auth-Scheme` from v2 to legacy cannot reuse a v2 signature in a legacy canonical request. However, this is **not sufficient** if the attacker still holds a valid legacy secret: the `NEW_ONLY` policy must reject all new legacy requests.
4. **Anti-replay in the new scheme.** After signature and timestamp validation succeed, atomically reserve the nonce scoped to principal/tenant with a TTL covering the time window. Do not misuse `keyId` or scheme as a namespace that lets the same principal reuse a nonce across different keys unintentionally.
5. **Restrict legacy during the transition window.** For a scheme that does not sign timestamp/nonce, adding unauthenticated timestamp/nonce headers does not create cryptographic anti-replay. You can temporarily reduce permissions, rate-limit, restrict endpoints, or block sensitive operations, while recognizing that those controls **do not turn legacy into v2**.
6. **Authorization remains independent.** A valid MAC yields only an authenticated principal with its registered scope; the authorization layer must still verify tenant ownership, action, and resource. Do not grant elevated privileges based on either the old or new scheme.

An example policy table:

| Client policy | Properly signed legacy request | Properly signed v2 request | Meaning |
| --- | --- | --- | --- |
| `LEGACY_ONLY` | Passes MAC step if credential is active | Rejected | Client not ready to migrate |
| `DUAL_ALLOWED` | Passes MAC step with provisioned legacy key | Passes MAC step with provisioned v2 key | Time-bounded transition |
| `NEW_ONLY` | **Rejected even if legacy MAC is valid** | Passes MAC step | Client has reached cutoff |
| `DISABLED` | Rejected | Rejected | Credential/client locked |

In the diagram, a request passing the MAC step **does not mean full authentication is complete**. For v2, timestamp, nonce, and required policies must all succeed before creating a principal. For legacy, the scheme's limitations must be explicitly accepted and retired on schedule.

## 5. Phased Rollout with Stop Conditions and Evidence

### Phase 0 — Freeze the contract and baseline data

List clients/tenants still using legacy, endpoints and SDK versions, owners, key IDs, request rates, and migration readiness. Publish the v2 profile specification with byte-level canonical requests, expected HTTP errors, timestamp window, nonce scope, key rotation, and independently verified signature examples.

Establish dashboard baselines: legacy/v2 traffic, `INVALID_SIGNATURE`, `UNKNOWN_SCHEME`, `STALE_TIMESTAMP`, `NONCE_REPLAY`, `KEY_REVOKED`, response latency, and business errors. Protect metadata; do not log shared secrets, full signatures, or bodies containing sensitive data.

### Phase 1 — Deploy the new verifier without forcing immediate client switchover

Roll out the v2 parser and verifier to **all** backends/gateways/regions before issuing v2 keys to clients. Keep legacy routing explicit under existing policy. Run internal canary tests to confirm every node shares the same signature profile and URI/header/body rules.

If the gateway performs HMAC verification, define the **authoritative verification point** and the mechanism for propagating identity downstream to the backend. The backend must not trust client-supplied principal headers; the gateway must strip client-supplied headers of the same name and pass internal identity only over a trusted channel.

### Phase 2 — Provision v2 credentials and enable controlled dual support

Generate **new**, dedicated key IDs and shared secrets per client/tenant. Distribute secrets through a secure credential channel. Enable `DUAL_ALLOWED` for ready clients within an approved time window and scope.

Each request must declare/be classified into exactly one scheme. Failing v2 signing and retrying v0 is prohibited. For state-changing endpoints, idempotency keys should be bound to business intent and principal across **both schemes** to prevent an action from executing twice when a client retries via the other scheme.

### Phase 3 — Canary and progressively increase v2 client share

Select a client cohort that can roll back cleanly, measure outcomes, and then expand. Monitor by **client, route, region, gateway revision, and key/profile**; do not rely solely on aggregate `2xx` rates. Body/signature mismatches, clock skew, nonce collisions, or retry issues often surface only for a subset of clients with a particular SDK or encoding behavior.

If error rates rise, **pause expansion** and investigate. Unmigrated clients can stay on legacy policy until the announced deadline; do not automatically re-enable legacy for clients already at `NEW_ONLY`, especially if an old key is suspected compromised.

### Phase 4 — Per-client cutoff and legacy revocation

Once a client passes positive v2 tests and the transition window ends, update its policy to `NEW_ONLY`, revoke legacy keys, and disable the old verification path. Test requests **validly signed with the legacy secret** across every gateway/backend/region: the system must reject them due to policy or revoked key, even though the legacy signature itself is mathematically valid.

After all clients finish migrating, remove the legacy branch and related configuration through the standard release process. Retain **negative regression tests** to ensure the legacy path cannot accidentally reappear during config rollbacks or rolling deploys.

### Phase 5 — Post-migration monitoring

Confirm zero legacy requests are **accepted**, no old nodes remain, and no active legacy key registry entries exist. Review metrics, error budgets, idempotency, latency, and HMAC overhead; track any remaining exceptions with deadlines, owners, and removal criteria.

## 6. Credential Lifecycle, Replay, and Continuity During Transition

### 6.1. Do not reuse legacy shared secrets

**Generate new secrets** for v2. An old key with weak entropy, suspected exposure, or wide historical distribution does not become safe merely by using a new canonical request. The key registry must track owner principal, scope, scheme, `ACTIVE`/`SUSPENDED`/`REVOKED` state, and policy revision.

During normal rotation, the server may temporarily accept two **independent, provisioned** keys within a profile if policy allows. If a secret is compromised, you must **revoke** it; do not leave it in `VERIFY_ONLY` and continue verifying signatures made with the leaked secret.

### 6.2. Replay protection in v2

Sign the timestamp and nonce per contract. In the example, the timestamp is ASCII epoch seconds; the server compares it against a trusted clock and clock-skew limit. The nonce should have randomness/uniqueness appropriate for the traffic rate and be stored using an **atomic put-if-absent** operation across all nodes. The replay store should be namespaced by principal/tenant and defined business scope; key rotation must not inadvertently open an opportunity to replay an already-used nonce.

If the replay store fails, there must be an explicit policy for sensitive requests, typically preferring **fail closed**. Do not silently skip nonce checks just to preserve availability.

### 6.3. Retries, idempotency, and scheme switching

The replay nonce blocks replaying **the same nonce**, whereas idempotency blocks duplicating **the same business intent** when a client retries after a timeout. Suppose a client sends an order via legacy, loses the response, and retries via v2 with a fresh nonce: even though the v2 HMAC is valid, the business action risks executing twice.

For payment/order endpoints, design an idempotency key scoped to `(principal, business operation)` with an appropriate retention period. If the idempotency key is a header governing business behavior, consider **including it in the v2 canonical request**. Because legacy does not sign that header, it cannot be treated as protected to the same standard as v2; apply appropriate controls or restrictions during migration.

## 7. Java 17: Explicit Dispatcher Without Scheme Fallback

The code example below illustrates **scheme selection, key binding, and policy cutoff**. It is an **HMAC test fixture**, not a production Spring Security filter: HTTP parsing, timestamp validation, nonce reservation, size limits, authorization, and secret management must still be implemented independently.

Assumptions:

- `legacy-v0` signs `METHOD + LF + PATH`, intentionally omitting query/body to demonstrate legacy risk.
- `hmac-v2` signs the schema from Section 3, including scheme and key ID.
- Both schemes use HMAC-SHA256 with **two distinct secrets**.
- Keys are stored by `(clientId, keyId, scheme)`, and server policy specifies allowed schemes. `clientId` initially serves as an **identity claim for key lookup**; the principal is authenticated only after MAC and mandatory checks pass.
- Signatures use unpadded Base64url of exactly 32 bytes. All input strings and bodies have already been syntactically validated and bounded at the HTTP parser.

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

public final class SchemeMigrationVerifier {
    private SchemeMigrationVerifier() {}

    public enum Scheme {
        LEGACY_V0("legacy-v0"), HMAC_V2("hmac-v2");
        final String wireName;

        Scheme(String wireName) {
            this.wireName = wireName;
        }

        static Scheme parse(String wireName) {
            for (Scheme s : values()) {
                if (s.wireName.equals(wireName)) {
                    return s;
                }
            }
            return null;
        }
    }

    public record KeyRef(String clientId, String keyId, Scheme scheme) {}
    public record Credential(byte[] secret, boolean active) {}
    public record Policy(Set<Scheme> allowedSchemes) {}

    public record RequestFields(
            String clientId, String keyId, String method,
            String requestTarget, String contentType,
            String timestamp, String nonce, byte[] body) {}

    private static String canonical(Scheme scheme, RequestFields r)
            throws GeneralSecurityException {
        if (scheme == Scheme.LEGACY_V0) {
            int questionMark = r.requestTarget().indexOf('?');
            String path = questionMark < 0
                    ? r.requestTarget()
                    : r.requestTarget().substring(0, questionMark);
            return r.method() + "\n" + path;
        }

        String digest = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(r.body()));
        return String.join("\n",
                "HMAC-REQUEST", "hmac-v2",
                r.keyId(), r.method(), r.requestTarget(),
                r.contentType(), r.timestamp(), r.nonce(), digest);
    }

    private static byte[] signBytes(Scheme scheme, byte[] key, RequestFields r)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(key, "HmacSHA256"));
        return mac.doFinal(
                canonical(scheme, r).getBytes(StandardCharsets.UTF_8));
    }

    public static String sign(Scheme scheme, byte[] key, RequestFields r)
            throws GeneralSecurityException {
        return Base64.getUrlEncoder().withoutPadding().encodeToString(
                signBytes(scheme, key, r));
    }

    // Verifies MAC + scheme policy only; NOT complete HTTP auth.
    public static boolean verifyMacOnly(
            String wireScheme, RequestFields r, String wireSignature,
            Map<KeyRef, Credential> registry,
            Map<String, Policy> clientPolicies)
            throws GeneralSecurityException {
        if (r == null || r.clientId() == null || r.keyId() == null
                || r.method() == null || r.requestTarget() == null
                || r.contentType() == null || r.timestamp() == null
                || r.nonce() == null || r.body() == null
                || wireSignature == null || registry == null
                || clientPolicies == null) {
            return false;
        }

        Scheme scheme = Scheme.parse(wireScheme);
        Policy policy = clientPolicies.get(r.clientId());
        if (scheme == null || policy == null
                || policy.allowedSchemes() == null
                || !policy.allowedSchemes().contains(scheme)) {
            return false;
        }

        Credential credential = registry.get(
                new KeyRef(r.clientId(), r.keyId(), scheme));
        if (credential == null || !credential.active()
                || credential.secret() == null
                || credential.secret().length == 0) {
            return false;
        }

        final byte[] supplied;
        try {
            supplied = Base64.getUrlDecoder().decode(wireSignature);
        } catch (IllegalArgumentException malformed) {
            return false;
        }
        if (supplied.length != 32
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(supplied).equals(wireSignature)) {
            return false;
        }

        byte[] expected = signBytes(scheme, credential.secret(), r);
        return MessageDigest.isEqual(expected, supplied);
    }
}
```

In production, `Scheme.parse` must not be called on an arbitrary header after multiple credential fields have been merged/duplicated; the HTTP parser must determine a single unique scheme per contract. For legacy clients that do not send a version, the ingress adapter must select `LEGACY_V0` before calling the verifier based on the published unambiguous legacy indicator.

**Specifically:** `verifyMacOnly() == true` does **not** mean the request is fully authenticated. For v2, the coordinator must continue with timestamp verification and atomic nonce reservation before establishing the principal. For legacy, additional compensating controls and a retirement deadline are required. Do not copy this sample code as a production authentication filter.

## 8. JUnit 5: Legacy Exposure, v2 Body Protection, and Cutoff Preventing Downgrade

The following tests demonstrate why migration requires both **a new signing mechanism** and **legacy cutoff policy**. They run against `SchemeMigrationVerifier` from Section 7 using Java 17 and JUnit 5. Secrets and timestamps are fixture-only; real HTTP tests must use current timestamps and fresh nonces.

```java
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.Map;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class SchemeMigrationVerifierTest {
    private static byte[] utf8(String value) {
        return value.getBytes(StandardCharsets.UTF_8);
    }

    private static final byte[] LEGACY_KEY =
            utf8("test-only-legacy-shared-secret-012345");
    private static final byte[] NEW_KEY =
            utf8("test-only-hmac-v2-shared-secret-67890");

    private static SchemeMigrationVerifier.RequestFields request(
            String keyId, byte[] body) {
        return new SchemeMigrationVerifier.RequestFields(
                "partner-a", keyId, "POST",
                "/v1/orders?customer=a%2Fb",
                "application/json", "1700000000",
                "unit-nonce-001", body);
    }

    private static final Map<SchemeMigrationVerifier.KeyRef,
            SchemeMigrationVerifier.Credential> KEYS = Map.of(
            new SchemeMigrationVerifier.KeyRef("partner-a", "old-key",
                    SchemeMigrationVerifier.Scheme.LEGACY_V0),
            new SchemeMigrationVerifier.Credential(LEGACY_KEY, true),
            new SchemeMigrationVerifier.KeyRef("partner-a", "new-key",
                    SchemeMigrationVerifier.Scheme.HMAC_V2),
            new SchemeMigrationVerifier.Credential(NEW_KEY, true));

    private static Map<String, SchemeMigrationVerifier.Policy> policy(
            SchemeMigrationVerifier.Scheme... schemes) {
        return Map.of("partner-a",
                new SchemeMigrationVerifier.Policy(Set.of(schemes)));
    }

    @Test
    void legacyDoesNotProtectBodyButV2Does()
            throws GeneralSecurityException {
        byte[] original = utf8("{\"sku\":\"A1\",\"quantity\":2}");
        byte[] tampered = utf8("{\"sku\":\"A1\",\"quantity\":9}");
        var oldRequest = request("old-key", original);
        var newRequest = request("new-key", original);

        String oldSignature = SchemeMigrationVerifier.sign(
                SchemeMigrationVerifier.Scheme.LEGACY_V0,
                LEGACY_KEY, oldRequest);
        String newSignature = SchemeMigrationVerifier.sign(
                SchemeMigrationVerifier.Scheme.HMAC_V2,
                NEW_KEY, newRequest);

        assertTrue(SchemeMigrationVerifier.verifyMacOnly(
                "legacy-v0", request("old-key", tampered), oldSignature,
                KEYS, policy(SchemeMigrationVerifier.Scheme.LEGACY_V0)));

        assertFalse(SchemeMigrationVerifier.verifyMacOnly(
                "hmac-v2", request("new-key", tampered), newSignature,
                KEYS, policy(SchemeMigrationVerifier.Scheme.HMAC_V2)));
    }

    @Test
    void v2AndLegacyWorkOnlyWhenExplicitlyAllowed()
            throws GeneralSecurityException {
        byte[] body = utf8("{\"sku\":\"A1\",\"quantity\":2}");
        var legacy = request("old-key", body);
        var modern = request("new-key", body);
        String oldSig = SchemeMigrationVerifier.sign(
                SchemeMigrationVerifier.Scheme.LEGACY_V0,
                LEGACY_KEY, legacy);
        String newSig = SchemeMigrationVerifier.sign(
                SchemeMigrationVerifier.Scheme.HMAC_V2,
                NEW_KEY, modern);

        var dual = policy(SchemeMigrationVerifier.Scheme.LEGACY_V0,
                SchemeMigrationVerifier.Scheme.HMAC_V2);
        assertTrue(SchemeMigrationVerifier.verifyMacOnly(
                "legacy-v0", legacy, oldSig, KEYS, dual));
        assertTrue(SchemeMigrationVerifier.verifyMacOnly(
                "hmac-v2", modern, newSig, KEYS, dual));

        // After cutoff: even a VALID legacy signature must be rejected.
        var newOnly = policy(SchemeMigrationVerifier.Scheme.HMAC_V2);
        assertFalse(SchemeMigrationVerifier.verifyMacOnly(
                "legacy-v0", legacy, oldSig, KEYS, newOnly));
        assertTrue(SchemeMigrationVerifier.verifyMacOnly(
                "hmac-v2", modern, newSig, KEYS, newOnly));
    }

    @Test
    void changingSchemeOrKeyIdNeverFallsBack()
            throws GeneralSecurityException {
        byte[] body = utf8("{\"sku\":\"A1\",\"quantity\":2}");
        var modern = request("new-key", body);
        String v2Signature = SchemeMigrationVerifier.sign(
                SchemeMigrationVerifier.Scheme.HMAC_V2, NEW_KEY, modern);
        var dual = policy(SchemeMigrationVerifier.Scheme.LEGACY_V0,
                SchemeMigrationVerifier.Scheme.HMAC_V2);

        assertFalse(SchemeMigrationVerifier.verifyMacOnly(
                "legacy-v0", modern, v2Signature, KEYS, dual));
        assertFalse(SchemeMigrationVerifier.verifyMacOnly(
                "hmac-v2", request("old-key", body),
                v2Signature, KEYS, dual));
        assertFalse(SchemeMigrationVerifier.verifyMacOnly(
                "unknown-v9", modern, v2Signature, KEYS, dual));
    }
}
```

The legacy body-tampering outcome in `legacyDoesNotProtectBodyButV2Does` is an **intentional weakness of the example profile**, not a security "success test." The test should be used as evidence of why the old scheme must be retired. In a real system, replace the fixture with the actual legacy client/backend signing and verification logic and update assertions to match the inventoried contract.

These tests prove only **cryptographic dispatch and policy**. You must add HTTP integration tests to confirm that the actual parser, gateway, and security filter reject invalid requests before business handlers execute.

## 9. Migration Test Matrix Across the HTTP Stack and Gateway

| Scenario | Expectation / check |
| --- | --- |
| Valid legacy, client `LEGACY_ONLY` within transition window | Legacy MAC valid; must still pass authorization and legacy controls |
| Valid v2, client `DUAL_ALLOWED` | MAC, timestamp, nonce valid; only then establish principal |
| Valid v2, client `NEW_ONLY` | Passes authn, then evaluated by authorization |
| **Validly signed** legacy, client `NEW_ONLY` | Rejected by policy, no principal or side effects |
| Request declares `hmac-v2` with legacy-computed signature | Rejected; no fallback |
| Request carries both legacy and v2 headers | Rejected under single-scheme classification contract |
| Missing/duplicate/unknown scheme header | Rejected per parser contract |
| `keyId` changed after v2 signing | HMAC mismatch or key policy reject |
| Body, `Content-Type`, method, or query/URI changed after v2 signing | HMAC mismatch per v2 profile |
| Only HTTP header name casing changed | Equivalent outcome per HTTP semantics, unless excluded by contract |
| Semantically equivalent JSON body with different whitespace | HMAC mismatch when signing raw body bytes |
| Gateway changes `%2F` to `/` or reorders query | Test must detect canonical byte drift and ensure no mis-authentication |
| Stale or too-far-future timestamp | Rejected for freshness; avoid confusing with MAC error |
| Duplicate nonce across two nodes | At most one request succeeds in reserving the nonce in the defined namespace |
| Replay store unavailable | Fails per published policy; never silently skips anti-replay |
| Retrying same business operation via legacy and v2 | Idempotency prevents double side effects |
| Legacy key `REVOKED` with otherwise valid signature | Rejected across gateway/backend/regions, including after restarts |
| Valid v2 authentication, insufficient principal permissions | Authorization denies; do not confuse with signature mismatch |
| Rolling deploy mixing old and new nodes | No node permits downgrade or interprets canonical bytes differently |
| Malformed/oversized credential values | 400/401 or contract-compliant gateway error, no unexpected 5xx |

For Spring MVC, use `MockMvc` with the real filter chain; for Spring WebFlux, use `WebTestClient`. Behaviors relying on **raw HTTP bytes** or proxy rewrites must be tested through the actual deployed gateway/server, because mock HTTP clients may normalize URIs and headers before sending.

Include a **positive control** for each branch (legacy while still allowed, valid v2) and **negative controls** with valid timestamp/nonce but intentionally invalid signature/policy. If you resend an already-used nonce, a test may receive `401` due to replay without ever verifying downgrade prevention or body integrity.

Do not assert only HTTP status: inspect internal reason codes such as `SCHEME_DISABLED`, `INVALID_SIGNATURE`, and `NONCE_REPLAY`, and verify that handlers, databases, and message publishers **produce zero side effects** for requests failing authentication. Public responses must not reveal whether a client/key ID exists.

## 10. Observability, Rollback, and Old-Scheme Cutoff Criteria

### Tracking progress

| Metric | Purpose |
| --- | --- |
| Successful requests by scheme, client, and region | Measure v2 adoption |
| Legacy requests after cutoff | Detect unmigrated clients or open legacy paths |
| `INVALID_SIGNATURE` by gateway revision | Detect canonical drift across proxy changes |
| `CLOCK_SKEW` / `NONCE_REPLAY` | Detect timestamp and nonce issues in new SDKs |
| Key registry revision / revocation propagation | Prove `NEW_ONLY` policy is enforced across all verifiers |
| Authn-failed requests producing side effects | Must be zero |
| Idempotency duplicates across schemes | Catch retries of the same operation via both schemes |
| Post-auth business errors and `403` | Avoid conflating authorization/validation with MAC errors |

### Controlled rollback

A deployment configuration rollback **must not automatically re-enable** the legacy scheme for clients past cutoff or keys marked `REVOKED`. If v2 hits severe issues, prioritize fixing canonicalization/key registry/clock issues and pausing expansion. Reopening legacy is a **security policy change** that requires per-client, permission, and time-bound review, especially when the legacy scheme carries body-tampering or replay risk.

For compromised credentials, rollback **must not** return the exposed secret to `ACTIVE` or `VERIFY_ONLY`. Provisioning a new secret and restoring safe compatibility is the proper remediation path.

### Migration completion criteria

Migration can be marked complete when:

1. Every in-scope client/tenant is in `NEW_ONLY` or `DISABLED` under a documented decision; unresolved exceptions have an owner and deadline.
2. Legacy keys are revoked and no gateway/backend/region path continues authenticating legacy requests, even when a legacy MAC is validly computed.
3. New test vectors agree across client SDKs, gateways, and backends for method, URI/query, signed headers, and body bytes.
4. Timestamp/nonce checks are verified across multiple nodes with atomic reservation and clock skew, with a documented replay-store failure strategy.
5. Idempotency and authorization continue working properly across client scheme transitions; zero side effects occur after authentication failure.
6. Dashboards monitor `unknown scheme`, `legacy attempt`, `signature mismatch`, and key policy; regression tests block accidental re-enabling of legacy.
7. Every legacy shutdown step has records, owners, evidence, and a code/config cleanup plan. **Do not** declare "migrated" solely because v2 accounts for the majority of traffic.

## 11. Practice Exercises

**Exercise A — Legacy analysis.** An old scheme signs only the HTTP method and path, without signing body, query, timestamp, or nonce. Describe which request modifications can bypass the MAC and why adding an unsigned nonce header later still fails to stop replay.

**Exercise B — Verifiable legacy cutoff.** Design a test that sends a request validly signed with the old secret after the client switches to `NEW_ONLY`. The test must prove the request is rejected due to **policy**, not an expired timestamp or an accidentally wrong signature. Repeat the test across the gateway and backend in every region.

**Exercise C — Gateway and canonical URI.** The client signs `/v1/orders?customer=a%2Fb`, but the proxy rewrites it to `/v1/orders?customer=a/b`. Identify two valid contract fixes: preserving the signed request-target through a trusted ingress or defining a shared canonicalization standard for both sides. Explain why you should not try both forms until a signature matches.

**Exercise D — Migration with retries.** A client sends an order-creation request via legacy, loses the response, and retries via v2 with a fresh nonce. Propose an idempotency key and assertions confirming only one order is created, while verifying the v2 request still passes signature/freshness/replay checks properly.

**Exercise E — Testing scheme confusion.** Extend `SchemeMigrationVerifierTest` to simulate a new key marked `inactive`, a different client reusing the same `keyId`, and a request modifying `X-Auth-Scheme` after signing. For each case, distinguish parser errors, key policy rejections, and cryptographic verification failures.

**Takeaway:** Legacy scheme migration succeeds when **the new signing contract is defined at the byte level, all clients and verifiers agree on it, keys/algorithms/profiles have explicit policies, old requests cannot trigger fallback, and the legacy scheme is genuinely disabled after cutoff**. Operational stability and HMAC security must be verified with tests spanning gateways, anti-replay, key rotation, and authorization, not merely by counting upgraded clients.

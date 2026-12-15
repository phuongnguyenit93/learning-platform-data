# Migration signature: safely migrating HMAC signature versions

## 1. Real-world problem: upgrading signatures without breaking clients

In the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module, client and server use a **shared secret** to generate and verify HMACs over an agreed **canonical request**. The signing contract can bind HTTP method, URI, selected headers, and/or body digest. The server must also prevent replay via timestamp/nonce, manage key lifecycles, test paths through proxies/gateways, and perform **authorization** only after authentication succeeds.

In the **Algorithm agility** chapter, the **Migration signature** lesson addresses how to change the **signature suite** or signature format when many clients already use an older protocol. One example is moving from `HMAC-SHA256` profile V1 to `HMAC-SHA512` profile V2; in practice, reasons for migration can also include standardizing canonical requests, fixing a flawed signing contract, changing MAC encoding, meeting crypto policy, or retiring legacy versions.

It is not as simple as changing:

~~~java
Mac.getInstance("HmacSHA256");
// to
Mac.getInstance("HmacSHA512");
~~~

If the server switches algorithms without a controlled transition, older SDKs send mismatched MACs. If the server tries to "guess" the algorithm or loop through keys/algorithms until one succeeds, the application can accidentally open **downgrade paths**, spike CPU load, break key/tenant mappings, and make retiring the old algorithm impossible to finish.

**Learning objectives:**

1. Separate **signature version**, **MAC algorithm**, **canonicalization version**, and **key version**.
2. Design V1/V2 profiles with clear identifiers and **domain separation**, accepting only server-permitted profiles.
3. Plan rollout/overlap/cutover/deprecation/retirement for legacy clients with downgrade controls.
4. Preserve timestamps, nonces, key rotation, proxy compatibility, and authorization throughout migration.
5. Write Java 17 signer/verifier tests, V1/V2 golden vectors, plus **negative**, concurrency, and fail-closed tests.
6. Design metrics and rollback criteria to observe migration progress without exposing secrets.

> In this lesson, "signature" refers to a **shared-secret HMAC message authentication code (MAC)**, **not an asymmetric digital signature**. HMAC provides source authentication among parties sharing the secret and data integrity; it does not provide third-party non-repudiation like public/private-key digital signatures.

## 2. Concepts that must be versioned independently

| Concept | Example | Why separate? |
|---|---|---|
| Signature profile | `v1`, `v2` | Defines the complete signing/verification method for a request |
| MAC algorithm | `HmacSHA256`, `HmacSHA512` in JCA | Specifies primitive and output size |
| Canonicalization version | `HMAC-V1-HS256`, `HMAC-V2-HS512` | Specifies which bytes are signed and how they are encoded |
| Key ID | `partner-a-v1`, `partner-a-v2` | Selects the key record at the trust boundary |
| Secret material | Two independent secrets, server-provisioned | Protects MAC usage and allows separate revocation |
| Key lifecycle | active, overlap, revoked, expired | Governs whether a key may be used at verification time |
| Client migration state | legacy, dual-capable, v2-required, retired | Dictates which profiles a client may use |
| Anti-replay state | timestamp window, nonce claim | Blocks replayed requests even with valid MACs |
| Authorization policy | `payments:write`, tenant/resource ownership | Independent of the HMAC profile itself |

**Key rotation** replaces keys/secrets while keeping the algorithm/signing contract unchanged; **signature migration** changes the supported signing profile or format. The two can happen together, yet remain distinct. Changing algorithm, canonicalization, keys, and gateway rules all in one release makes diagnosing a wave of 401s very difficult.

Controlled migration example:

~~~text
Before:
  partner-a-v1 -> profile v1 -> HmacSHA256 -> secret S1

During overlap:
  partner-a-v1 -> profile v1 -> HmacSHA256 -> secret S1
  partner-a-v2 -> profile v2 -> HmacSHA512 -> secret S2

After cutover:
  partner-a-v1 -> REVOKED/RETIRED
  partner-a-v2 -> profile v2 -> HmacSHA512 -> secret S2
~~~

This clarifies that **allowing** V1 temporarily is a bounded compatibility measure, not a permanent fallback policy.

## 3. Threat model when supporting multiple algorithms

A migration can encounter these failures:

1. **Algorithm downgrade:** an attacker edits `X-Hmac-Version` from `v2` to `v1`; the server drops profiles simply because the header requested it.
2. **Algorithm confusion:** the server fetches a key ID and tries `HmacSHA256`, `HmacSHA512`, or other algorithms based on an un-allowlisted header.
3. **Canonical confusion:** V1 signs the raw path while V2 signs a normalized path; gateway and verifier read different representations, verifying one operation while executing another.
4. **Cross-version replay:** the same valid request and nonce are replayed under another still-supported profile, running business logic twice.
5. **Key reuse:** sharing the exact same secret across multiple profiles without domain separation or independent revocation.
6. **Fallback oracle:** the server returns distinguishable errors for key existence, supported profile, v1/v2, or bad signature, giving attackers signals to probe credentials or policy.
7. **Incomplete retirement:** one replica, region, or gateway continues accepting a banned profile.
8. **Operational upgrade bugs:** enforcing V2 early before SDKs have accurate vectors, rejecting legitimate requests.

A safe **profile selector** picks *one* permitted verification suite, never acting as a client command forcing the server onto arbitrary algorithms.

~~~mermaid
flowchart TD
    A[HTTP request] --> B[Validate header sizes / syntax / route]
    B --> C[Parse signature profile identifier]
    C --> D[Lookup key record and server policy]
    D --> E{Profile permitted for key/client?}
    E -- No --> R[Generic 401; no fallback]
    E -- Yes --> F[Canonicalize exact profile + verify HMAC]
    F -- Mismatch --> R
    F -- Match --> G{Timestamp + nonce valid?}
    G -- No --> R
    G -- Yes --> H[Authentication from trusted key record]
    H --> I{Authorization}
    I -- No --> J[403]
    I -- Yes --> K[Business handler]
    D -- Store unavailable --> U[503; fail closed]
    G -- Nonce store unavailable --> U
~~~

Some applications check timestamps **before** lookup/MAC to drop stale requests early; the diagram above groups freshness with anti-replay to emphasize their binding. Regardless of exact order, nonces must be **atomically claimed after the MAC is valid**, and unverified headers never represent an authenticated identity.

## 4. Defining two immutable signature profiles

Suppose the example contract specifies:

| Attribute | Profile V1 | Profile V2 |
|---|---|---|
| Version header | `X-Hmac-Version: v1` | `X-Hmac-Version: v2` |
| MAC JCA name | `HmacSHA256` | `HmacSHA512` |
| Canonical domain prefix | `HMAC-V1-HS256` | `HMAC-V2-HS512` |
| Body digest | SHA-256 of raw body bytes | SHA-256 of raw body bytes |
| MAC output | 32 bytes | 64 bytes |
| Wire signature encoding | Standard Base64 | Standard Base64 |
| Example Key ID | `partner-a-v1` | `partner-a-v2` |
| Secret | `S1` | `S2`, distinct from S1 |
| Timestamp/nonce policy | Per published contract | Same anti-replay security policy |

In this lesson, the **SHA-256 body digest stays fixed** to isolate *HMAC* algorithm migration. Changing the body digest too is a separate profile/canonicalization change requiring dedicated vectors/tests. **Do not infer that HMAC-SHA512 automatically brings mandatory benefits over HMAC-SHA256**; choice depends on security, performance, interoperability, and organizational policy.

### 4.1. Canonical request bound with a domain prefix

For example, both profiles sign eight lines joined by LF, UTF-8 encoded, with no trailing LF:

~~~text
<PROFILE_DOMAIN_PREFIX>
<METHOD_UPPERCASE>
<PUBLIC_RAW_PATH>
<PUBLIC_RAW_QUERY_OR_EMPTY>
<KEY_ID>
<UTC_TIMESTAMP>
<NONCE>
<LOWERCASE_HEX_SHA256_OF_RAW_BODY_BYTES>
~~~

Instead of signing identical canonical text and changing only the header algorithm name, distinct prefixes bake the **version/algorithm suite** directly into the authenticated input. Changing `X-Hmac-Version` while retaining the old MAC selects a different profile and the MAC **cannot validate** under the contract.

**Domain prefixes do not replace policy.** The server must still enforce that key `partner-a-v2` is **only** permitted profile V2; an unsigned header can never grant V1 permission.

### 4.2. Why must a single profile be selected?

Wrong:

~~~java
// DO NOT DO THIS: client dictates arbitrary JCA algorithm.
Mac mac = Mac.getInstance(request.getHeader("X-Hmac-Algorithm"));

// DO NOT DO THIS: try every version/key sequentially until a MAC matches.
for (String algorithm : allAlgorithms) {
    if (verifyUsing(algorithm, request)) {
        return authenticated;
    }
}
~~~

Sound design:

~~~text
parse exact version token + key ID
  -> resolve server-owned key descriptor
  -> check key belongs to client/tenant and version policy
  -> select exactly one signature profile
  -> verify exactly one MAC under that profile
  -> check freshness and atomic nonce
  -> establish authenticated principal
~~~

Reject `v0`, `unknown`, `none`, oversized fields, duplicate headers, unlisted algorithm names, and `(keyId, profile)` pairs not configured by the server. Never automatically switch v2 → v1 when a v2 HMAC fails; a v2 signature error must yield **rejection**, not another chance with a different algorithm.

## 5. Binding signature profile to key and client policy

A sample pattern is **each key record belongs to exactly one profile**:

~~~text
keyId=partner-a-v1
client=partner-a
allowedProfile=v1
status=active during overlap, revoked after cutover

keyId=partner-a-v2
client=partner-a
allowedProfile=v2
status=active
~~~

The header profile is compared against the profile stored in the key record **before** verification. That stops a client from reusing a single key ID while switching algorithms. Once V1 support ends for a client, every V1 key of that client must be rejected by policy even if its SHA-256 signature remains mathematically valid.

In multi-tenant systems, key lookups need trusted scoping. Never use an unauthenticated `X-Tenant-Id` to grant authority or fetch another tenant's secret. One straightforward option is globally unique key IDs resolving principal/tenant directly from the key record after MAC validation; another requires trusted route/client binding outside HMAC.

### 5.1. Secrets and key separation

Prefer **independent secrets** for V2 instead of reusing V1 secret bytes:

- Enables revoking V1 keys without breaking V2 keys.
- Reduces the risk of an older profile exposing the new profile's key via ops or config mistakes.
- Gives key rotation, auditing, and overlap limits clean boundaries.
- Avoids coupling across how two mechanisms interpret the same key material.

If the system intentionally **derives** keys from a master secret, use a purpose-built KDF with salt/context separation, labels carrying profile/client/key epoch, and proper master secret management—never improvise V2 secrets by appending `"-v2"` or hashing ad hoc. Standardizing a KDF and key hierarchy requires separate security design.

Secrets must exist only on the client and authorized verification components; never emit them in logs, production tests, or HTTP payloads. Secret caches require bounded TTL, memory, access controls, and revocation support; never let a cache hit skip key-status checks.

## 6. Choosing a migration strategy: single signature or dual signature

Three common strategies:

| Strategy | How it works | Strengths | Risks / trade-offs |
|---|---|---|---|
| **Server supports both concurrently, client sends one profile** | Each request has `X-Hmac-Version`, key ID, and one MAC | Simple, clear, easy per-client ratcheting | Server must maintain V1 during overlap |
| **Dual-signature request** | Single request carries V1 and V2 MACs in distinct headers | Enables direct comparison / staged rollout | Downgrade risk, parsing ambiguity, higher cost |
| **Endpoint/route versioning** | V1/V2 separated by route or host per contract | Clear policy partitioning and observability | Must guard paths, gateway mappings, and authz across both routes |

In many cases, **server accepting V1/V2 concurrently with each request carrying one signature profile** is easiest to test. The server keeps a per-client/key allowlist and narrows V1 over time.

### 6.1. Mandatory policies for dual-signature

If a request must carry both `X-Signature-V1` and `X-Signature-V2`, specify explicitly:

1. Which headers are required in each state, check order, and behavior if one is missing/duplicated/malformed.
2. Whether both signatures cover **the exact same canonical request and body bytes**; if not, both signed targets must map to the **exact same operation**.
3. Which clients require **valid V2**: in `v2-required` state, never "save" a request via V1 MAC if V2 fails.
4. If policy temporarily mandates **both MACs valid**, verify both with their respective keys; never use unconditional "V1 valid **or** V2 valid".
5. Claim the nonce **once** per authenticated client/operation, preventing double side effects from checking two signatures.
6. A deadline to remove the V1 header completely after migration rather than keeping dual-signature forever.

**Dual-signature does not make requests safer if the server always accepts V1 as a fallback.** For clients pinned to `v2-required`, V1 may at most feed non-blocking telemetry (if policy allows), never bypassing V2.

## 7. Per-client migration state machine

A safe rollout requires **server-owned state rules**, never inferred from client-sent headers:

| Client state | V1 allowed to authenticate? | V2 allowed to authenticate? | Rule |
|---|---|---|---|
| `legacy` | Yes, until published deadline | Possibly in test or when enabled | Client not yet forced onto V2 |
| `dual-capable` | Yes temporarily | Yes | Client has V2-capable SDK; measure real usage |
| `v2-required` | **No** | Yes | One-way ratchet; no fallback |
| `retired/disabled` | No | No if client/key disabled | Issue no `Authentication` |

~~~mermaid
flowchart LR
    A[legacy] --> B[dual-capable]
    B --> C[v2-required]
    C --> D[retired/disabled]
    C -. No auto-fallback .-> B
    B -. Controlled policy rollback only .-> A
~~~

Migration state is a **security policy**. Clients cannot send `X-Migration-State: legacy` to gain V1 access. Likewise, revoked keys and out-of-window timestamps must still be rejected even if the other profile could verify a MAC.

### 7.1. Rollout phases

**Phase 0 — Inventory and baseline.** Identify partners/SDKs, key IDs, algorithms, current canonicalization, public gateway routes, 401/403/replay rates, KMS/nonce dependencies, and telemetry quality. Never rely on raw unverified key IDs to conclude a partner is using V1.

**Phase 1 — Publish V2 contract.** Freeze profile ID, key format, signed fields, encoding, timestamp/nonce, expected HMAC vectors, HTTP statuses, and proxy semantics. Test client SDKs and servers with independent vectors.

**Phase 2 — Server deploys V2 without changing defaults for old clients.** Enable V2 parser/allowlist, seed dummy V2 keys in staging, and test through gateway and stores. Requests with unknown versions or switched algorithms must never trigger V1 fallback.

**Phase 3 — Provision V2 keys and roll out by client cohort.** Issue **new secrets**, seed `dual-capable`, have SDK sign V2; monitor errors by route/profile, replays, and 503s without logging MACs/secrets. Allow reverting to V1 **only** for clients still within the policy overlap window.

**Phase 4 — Ratchet clients to `v2-required`.** Once V2 traffic stabilizes, update backend policy to require V2. From here on, V1 must be rejected even with valid signatures.

**Phase 5 — Retire V1 system-wide.** Revoke/delete V1 keys per lifecycle, remove allowlist entries and support code once dependencies reach zero; verify all gateways/regions/replicas reject V1. Keep running negative V1 tests after retirement.

### 7.2. Rollback does not mean open downgrade

Rolling back software due to crashes or V2 bugs does not automatically authorize re-enabling V1 for already-migrated clients. Once V2-only policy is approved, lowering policy is a **separate security decision** with an owner, deadline, client scope, and audit. Prefer fixing SDK bugs, rotating V2 keys, or deploying hotfixes while retaining `v2-required`.

Any scoped rollback must always document:

- Who approved it, why, expiration time, and affected clients/routes.
- Which V1 keys remain valid; V1 keys revoked for secret compromise **must never** be reactivated.
- Metrics showing when to exit the temporary state and return to V2-only.
- Impact on nonce replay, idempotency, and in-flight requests.

## 8. Ensuring timestamp/nonce remain effective during migration

A request with a valid MAC can still be replayed. Switching algorithms must never open a "fresh replay window" simply because a request uses profile V2.

**Timestamp:** the server uses its trusted clock, contract UTC format, and window bounds; V1/V2 must have clear policies. Changing the window alongside signature migration is a separate change requiring boundary tests and dedicated communication.

**Nonce scope:** typically combines **authenticated client/key identity** and nonce. While the same client has two active profiles, evaluate cross-version replay: a nonce should be scoped to prevent the same business request from being accepted twice. Example:

~~~text
GOOD (if policy considers same client sharing a nonce namespace):
    nonceKey = hmac:nonce:<authenticated-client-id>:<hashed-nonce>

RISKY (if accidentally allowing reuse across profiles):
    nonceKey = hmac:nonce:<profile>:<key-id>:<nonce>
~~~

Not every system must share client scope, as separating keys/tenants may be needed. **The right rule depends on the threat model**, yet tests must cover repeating one operation across permitted profiles. If two requests signed with different keys share a nonce, principal, and operation, per-profile scoping could accidentally let both pass.

**Atomic claim:** after MAC success, execute an atomic operation such as Redis `SET ... NX PX` with TTL matching the timestamp window; never `GET` then `SET`. If the nonce store is unavailable, return 503/fail closed rather than skipping it during V2 rollout.

**Idempotency:** a client retrying a payment with a fresh timestamp/nonce/MAC can still cause duplicate side effects; a separate business-layer idempotency key is required. Migration does not replace idempotency policy.

## 9. Java 17: a profile registry with an explicit allowlist

First define server-allowed profiles. This illustrates a two-version protocol with zero "accept arbitrary algorithm from header" behavior:

~~~java
public enum HmacSignatureProfile {
    V1("v1", "HmacSHA256", "HMAC-V1-HS256", 32),
    V2("v2", "HmacSHA512", "HMAC-V2-HS512", 64);

    private final String wireVersion;
    private final String jcaName;
    private final String canonicalDomain;
    private final int macBytes;

    HmacSignatureProfile(
            String wireVersion, String jcaName,
            String canonicalDomain, int macBytes) {
        this.wireVersion = wireVersion;
        this.jcaName = jcaName;
        this.canonicalDomain = canonicalDomain;
        this.macBytes = macBytes;
    }

    public String wireVersion() { return wireVersion; }
    public String jcaName() { return jcaName; }
    public String canonicalDomain() { return canonicalDomain; }
    public int macBytes() { return macBytes; }

    public static HmacSignatureProfile fromWire(String version) {
        // Exact match: do not trim or lowercase to auto-heal contract violations.
        if ("v1".equals(version)) return V1;
        if ("v2".equals(version)) return V2;
        throw new IllegalArgumentException("Unsupported HMAC profile");
    }
}
~~~

`X-Hmac-Version` must have exactly **one** value with bounded length and valid characters. Duplicate headers or malformed strings must be rejected before calling `fromWire`. Never register ad-hoc "legacy" profiles from client-supplied strings.

### 9.1. Canonicalizer and MAC accept only fixed profiles

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacProfileCrypto {
    private HmacProfileCrypto() {}

    public static String canonical(
            HmacSignatureProfile profile,
            String method, String publicRawPath, String publicRawQuery,
            String keyId, String timestamp, String nonce, byte[] body)
            throws GeneralSecurityException {

        // HTTP adapter must enforce size limits and block CR/LF injection
        // in newline-delimited fields.
        String digestHex = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(body));
        return String.join("\n",
                profile.canonicalDomain(),
                method,
                publicRawPath,
                publicRawQuery == null ? "" : publicRawQuery,
                keyId,
                timestamp,
                nonce,
                digestHex);
    }

    public static byte[] compute(
            HmacSignatureProfile profile, byte[] secret,
            String canonical) throws GeneralSecurityException {
        Mac mac = Mac.getInstance(profile.jcaName());
        mac.init(new SecretKeySpec(secret, profile.jcaName()));
        return mac.doFinal(canonical.getBytes(StandardCharsets.UTF_8));
    }

    public static String signBase64(
            HmacSignatureProfile profile, byte[] secret,
            String canonical) throws GeneralSecurityException {
        return Base64.getEncoder().encodeToString(
                compute(profile, secret, canonical));
    }

    public static boolean matches(
            HmacSignatureProfile profile, byte[] secret,
            String canonical, String receivedBase64)
            throws GeneralSecurityException {
        if (receivedBase64 == null || receivedBase64.length() > 128) {
            return false;
        }
        final byte[] supplied;
        try {
            supplied = Base64.getDecoder().decode(receivedBase64);
        } catch (IllegalArgumentException malformed) {
            return false;
        }
        if (supplied.length != profile.macBytes()) {
            return false; // Reject truncated MACs.
        }
        byte[] expected = compute(profile, secret, canonical);
        return MessageDigest.isEqual(expected, supplied);
    }
}
~~~

**Security and scope notes:**

- `MessageDigest.isEqual` compares bytes with better timing-leak resistance than plain `Arrays.equals`; it does **not** make the entire HTTP/key lookup path constant-time. Missing keys, wrong profiles, and backend timeouts still require proper response/logging policies.
- Never truncate MACs to fit shorter signatures; if a contract intentionally specifies truncation, document clear security lengths/policies and dedicated vectors.
- Create a fresh `Mac` per computation; never share mutable `Mac` instances across threads.
- `String.join` here relies on strictly validated fields. Allowing CR/LF enables delimiter injection and canonical collisions. Define explicit escaping, length-prefixing, or strict character allowlists for complex fields.
- In WebFlux, avoid unbounded body buffering; capture the exact signed body bytes and replay safely downstream, or use streaming digests/spooling under clear policy.

### 9.2. Server verifier: no "try V1 if V2 fails" branch

Orchestration pseudocode:

~~~java
// HTTP adapter already checked singleton headers, sizes, route, and body bounds.
HmacSignatureProfile wireProfile =
        HmacSignatureProfile.fromWire(rawVersionHeader);

KeyRecord key = keyRepository.lookup(rawKeyId);
// Unknown/revoked/expired -> generic 401; repository unavailable -> 503.

if (key.profile() != wireProfile
        || !clientProfilePolicy.permits(key.clientId(), wireProfile)
        || !key.isActive(clock.instant())) {
    rejectGeneric401AndReturn();
}

String canonical = HmacProfileCrypto.canonical(
        wireProfile, actualMethod, trustedPublicRawPath,
        trustedPublicRawQuery, rawKeyId, rawTimestamp, rawNonce, rawBody);

if (!HmacProfileCrypto.matches(
        wireProfile, key.secretBytes(), canonical, rawSignatureHeader)) {
    rejectGeneric401AndReturn();
}

if (!freshnessPolicy.accepts(rawTimestamp, clock.instant())) {
    rejectGeneric401AndReturn();
}

// Claim nonce on verified principal scope, consistent across V1/V2.
if (!nonceStore.claimOnce(key.clientId(), rawNonce, expiryFromPolicy)) {
    rejectGeneric401AndReturn();
}

Authentication authenticated = principalFactory.fromVerifiedKey(key);
// Spring Security then performs authorization.
~~~

This is **pseudocode**, not a complete servlet filter: `KeyRecord`, `clientProfilePolicy`, parser, and error handler definitions are omitted; production layers must manage exceptions/timeouts and terminate the filter chain properly. **Specifically**, if the key store or nonce store errors, never turn the exception into `false` and continue or return success. Never create a principal from header key IDs/tenants before MAC verification passes.

**Never do:**

~~~text
if verify(v2) fails:
    try verify(v1)
~~~

If profile V2 fails, the outcome is credential rejection. Switching from V2 to V1 must be a **brand-new request** sent by the client and accepted only when client policy still allows V1—never silent verifier fallback.

## 10. Golden vectors to verify V1 and V2 independently

The two vectors below use **dummy secrets strictly for testing**. Method/path/query/body/timestamp/nonce match; key ID, domain prefix, secret, and MAC algorithm differ:

~~~yaml
request:
  method: POST
  public_raw_path: /public/v1/payments
  public_raw_query: account=A123&mode=preview
  timestamp: "2026-11-28T10:00:00Z"
  nonce: fixture-nonce-001
  body_utf8_no_trailing_newline: '{"amount":125000,"currency":"VND"}'
  body_sha256_lowerhex: ed6cd11906e5c888e772cfd89895fcf7d069d3cd6f47711466b021ad263f76b1

v1:
  version_header: v1
  key_id: partner-a-v1
  domain: HMAC-V1-HS256
  secret_utf8: fixture-secret-v1-hmac-only
  algorithm_jca: HmacSHA256
  canonical_utf8_length_bytes: 181
  expected_signature_base64: "EL0QZgqMASU2lIEmtNkiZPBtUGuvLuX6glfKmcoueLU="

v2:
  version_header: v2
  key_id: partner-a-v2
  domain: HMAC-V2-HS512
  secret_utf8: fixture-secret-v2-hmac-only
  algorithm_jca: HmacSHA512
  canonical_utf8_length_bytes: 181
  expected_signature_base64: "eIcwrhmH7M3a/XQFtI3CjBRGCs4FEibkHYR7KyxiFyAtIzTjyh48Ni0VltS7nBlssGzQXgmkBkd650yJrA4Vmg=="
~~~

Expected signatures were computed over fixed canonical bytes **with no trailing newline**. Both v1 and v2 vectors are 181 bytes long because domain and key ID have equal lengths; MACs are 32 and 64 bytes respectively.

### 10.1. Java/JUnit 5 vector tests

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class HmacSignatureMigrationVectorTest {
    private static final byte[] BODY =
            "{\"amount\":125000,\"currency\":\"VND\"}"
                    .getBytes(StandardCharsets.UTF_8);

    private String canonical(
            HmacSignatureProfile profile, String keyId) throws Exception {
        return HmacProfileCrypto.canonical(
                profile,
                "POST", "/public/v1/payments",
                "account=A123&mode=preview",
                keyId, "2026-11-28T10:00:00Z",
                "fixture-nonce-001", BODY);
    }

    @Test
    void v1MatchesPublishedVector() throws Exception {
        String message = canonical(
                HmacSignatureProfile.V1, "partner-a-v1");
        byte[] secret = "fixture-secret-v1-hmac-only"
                .getBytes(StandardCharsets.UTF_8);

        assertEquals(181, message.getBytes(StandardCharsets.UTF_8).length);
        assertEquals(
                "EL0QZgqMASU2lIEmtNkiZPBtUGuvLuX6glfKmcoueLU=",
                HmacProfileCrypto.signBase64(
                        HmacSignatureProfile.V1, secret, message));
    }

    @Test
    void v2MatchesPublishedVector() throws Exception {
        String message = canonical(
                HmacSignatureProfile.V2, "partner-a-v2");
        byte[] secret = "fixture-secret-v2-hmac-only"
                .getBytes(StandardCharsets.UTF_8);

        assertEquals(181, message.getBytes(StandardCharsets.UTF_8).length);
        assertEquals(
                "eIcwrhmH7M3a/XQFtI3CjBRGCs4FEibkHYR7KyxiFyAtIzTjyh48Ni0VltS7nBlssGzQXgmkBkd650yJrA4Vmg==",
                HmacProfileCrypto.signBase64(
                        HmacSignatureProfile.V2, secret, message));
    }
}
~~~

Golden vectors are valuable because they assert **expected literals** instead of comparing the signer against itself. For cross-language contract testing, add vectors verified by an **independent** SDK (e.g., Java ↔ Go/Node) and run through a real HTTP verifier; calling `HmacProfileCrypto` alone does not verify the security chain or HTTP header parsing.

## 11. Signature migration test matrix

Essential tests to have:

| Case | Fixture / action | Expected |
|---|---|---|
| Valid V1 in `legacy` | Active V1 key, valid SHA-256 MAC | Authn passes, subject to authz |
| Valid V2 in `dual-capable` | Active V2 key, valid SHA-512 MAC | Authn passes, subject to authz |
| V1 after `v2-required` | Mathematically valid V1 MAC disallowed by policy | **401**, zero side effects |
| V2 after `v2-required` | Valid V2 MAC | Authn passes |
| Change `X-Hmac-Version` V2→V1 | Keep V2 key ID/MAC | **401**, no fallback |
| Change `X-Hmac-Version` V1→V2 | Keep V1 key ID/MAC | **401** |
| V1 key ID + V2 profile | Change version, keep key record | **401** |
| V2 key ID + V1 profile | Change version, keep key record | **401** |
| Unknown profile/algorithm | `none`, `v3`, arbitrary JCA name | Reject, never invoke arbitrary algorithm |
| Missing/duplicate/oversized version header | Malformed inputs | **400/401** per contract, no handler |
| Bad Base64/truncated signature | Wrong MAC length | **401**, no fallback |
| Mutated signed path/query/body | Keep old MAC | **401** if field is signed |
| Client with read scope only | Valid profile MAC calling write route | **403**, zero side effects |
| Expired/future timestamp | Valid MAC, clock fixture | **401** |
| Same-profile nonce replay | Re-send accepted request | **401**, at most one side effect |
| Cross-V1/V2 nonce reuse | Two valid MACs, same client/nonce | Per anti-replay scope, do not execute twice |
| Revoked V1 key | Valid V1 MAC | **401** across all replicas |
| Revoked V2 key | Valid V2 MAC | **401**, never revert to V1 |
| Key store/nonce store down | Inject timeout/unavailable | **503**, fail closed |
| Proxy rewrites public path | V1/V2 requests through real ingress | Accurate canonical target, no route bypass |
| Stale policy cache | `v2-required` just enabled | Replicas do not keep allowing V1 past propagation SLA |
| Broken dual-signature V2 | V1 valid, V2 bad, client V2-required | **401**, no OR/fallback |

For every rejected case, also assert: **controller does not execute**, no DB writes, no business event publication, and no downstream writes. A standalone 401 does not prove anti-downgrade: the test might accidentally fail due to stale timestamp or reused nonce. Use `Clock.fixed` and fresh nonces or isolated test namespaces to pinpoint the cause.

### 11.1. "Downgrade failure" tests must check server policy

~~~java
// Integration test pseudocode across real Spring Security filter.
serverFixture.setClientState("partner-a", "v2-required");
serverFixture.seedKey("partner-a-v1", "v1", activeV1TestSecret);
serverFixture.seedKey("partner-a-v2", "v2", activeV2TestSecret);

// Accurate V1 MAC, valid timestamp, unused nonce.
HttpResponse<?> response = sendRequestSignedWithV1(
        "/public/v1/payments", "fresh-v1-nonce");

assertEquals(401, response.statusCode());
assertEquals(0, paymentSpy.createCount());
assertEquals(0, eventPublisherSpy.publishCount());
~~~

This is test harness **pseudocode**. Critically, the **V1 signature must be proven cryptographically valid**; sending a broken V1 MAC and receiving 401 proves nothing about downgrade policy.

### 11.2. Multi-replica and cache testing

Send V1/V2 requests across at least two replicas behind a load balancer:

1. Initially both replicas accept V1/V2 for a `dual-capable` client.
2. Update client policy to `v2-required` in the authoritative source.
3. Verify every replica rejects V1 **within the published policy sync bound**; do not assume a cache TTL guarantees instantaneous revocation.
4. Send two requests under different profiles sharing a selected nonce to verify principal-scoped anti-replay.
5. Simulate delayed key-store/cache invalidation messages, gateway restarts, or partial cluster rollouts.
6. When the policy store is unavailable and the server cannot verify required profile/key state, fail closed rather than using stale off-policy state.

Never turn a downgrade test into a key-store timeout test: fixtures must independently control freshness, key state, policy version, and nonce state.

## 12. Gateway/proxy and canonicalization during migration

Many V2 bugs only surface behind ingress:

~~~text
Client:
   POST /public/v1/payments?account=A123&mode=preview
             |
             v
Gateway rewrites to:
   POST /payments?account=A123&mode=preview
             |
             v
Service HMAC verifier:
   must reconstruct trusted public target
   or explicitly sign a logical target by contract
~~~

If V1 uses the raw public path while V2 uses a logical route ID, that is a **high-risk canonicalization change**. Document:

- At which hop public path/query are read; whether decoding, re-encoding, query sorting, or dot-segment normalization occurs.
- Who generates `X-Original-URI`/`Forwarded`; whether ingress strips client-injected headers.
- Which parts of body/headers are signed and whether proxies change content-encoding/bytes.
- When HTTP/2 `:path` translates to HTTP/1.1 request-target, whether both profiles preserve identical semantics.
- Whether security matchers and authorization resolve the **same effective operation/resource** protected by the MAC.

A system may verify HMAC at the gateway and forward a protected assertion. In that setup, the backend must verify the assertion came from a trusted gateway and binds the right target/operation, never accepting client-sent "already authenticated" headers.

**Never fix a V2 signature bug by removing URI/headers/body from canonical data.** If a gateway mutates signed fields, fix the contract/hop trust and rerun golden vectors through the real proxy.

## 13. Error semantics and information protection during migration

| Outcome | Suggested HTTP | Internal record |
|---|---|---|
| Unknown/expired/revoked key or bad MAC | `401 Unauthorized` | Generic `CREDENTIAL_INVALID` |
| Client profile disallowed or retired | `401` | `PROFILE_NOT_ALLOWED` in protected audit |
| Malformed version/header/signature syntax | `400` or `401` per policy | `CREDENTIAL_MALFORMED` |
| Key/nonce/policy store unavailable | `503 Service Unavailable` | `VERIFICATION_UNAVAILABLE` |
| Valid HMAC yet principal lacks permission | `403 Forbidden` | `AUTHORIZATION_DENIED` |
| Body exceeds limit | `413 Payload Too Large` | `INPUT_LIMIT_REJECTED` |

With 401, return an appropriate `WWW-Authenticate` challenge. Using a custom scheme like `WWW-Authenticate: HMAC realm="signed-api"` is an API-defined convention, **not an algorithm automatically enabled by Spring Security**. Public responses must not leak "this key ID is still on V1", expected signatures, key material, or another tenant's data.

Logging principles:

- Log only bounded reason enums, profile enums, outcomes, HTTP statuses, route IDs, and safe correlation IDs.
- Never log secrets, full HMACs, sensitive canonical requests, raw bodies, or raw queries containing PII.
- Never use unparsed `X-Hmac-Version` or unverified `X-Key-Id` as unbounded metric tags.
- Cap header sizes, attempt rates, and lookups to stop requests with random versions/key IDs from causing DoS or memory/cardinality explosions.
- Distinguish `profile_not_allowed` from `verification_unavailable` **internally** so ops never confuses a rollout failure with a key store outage.

## 14. Metrics, rollout observability, and V1 cutoff criteria

A useful metric group:

~~~text
hmac_auth_requests_total{
  service="payments",
  route="payments.create",
  profile="v2",
  outcome="accepted",
  reason="none"
}

hmac_auth_requests_total{
  service="payments",
  route="payments.create",
  profile="v1",
  outcome="rejected",
  reason="profile_not_allowed"
}
~~~

Use only fixed labels (parsed version, outcome enum, reason enum, route ID). Never tag with raw key ID, nonce, signature, self-declared tenant, IP, or trace ID.

### 14.1. Dashboards and alerts

| Signal | Purpose | Correlate with |
|---|---|---|
| Authenticated request ratio V1/V2 | Track adoption | Total traffic and verified client state |
| V2 credential failure rate | Catch SDK/canonical mismatches | Gateway deployments, encoding, key activation |
| Rising `profile_not_allowed` | Spot unmigrated clients or downgrade attempts | Deadlines and partner support channels |
| Replay rejections per profile | Spot nonce scope bugs or retries | Shared nonce store, concurrency |
| Key/policy store unavailable | Detect system outages | 503s, health/timeouts/circuits |
| p95/p99 authn duration by profile | Compare HmacSHA256 vs. HmacSHA512 cost | Body size, key lookup, nonce latency |
| V1 accepted in supposedly V2-only region | Alert on policy violation | Policy cache/invalidation and release version |

Never choose the V1 retirement time simply because aggregate V1 traffic dropped near 0 for a few hours. Infrequent batch clients, low-traffic regions, or periodic SDK jobs may not have fired in a short observation window. Maintain a reliable client inventory, migration deadlines, active tests, partner communications, and an exception plan.

### 14.2. Criteria before enabling `v2-required`

- V2 golden vectors independently verified by client and server; HTTP integration tests through proxy pass.
- V2 profile uses a distinct secret from V1, with key lifecycle and authz mappings verified.
- No elevated 401/503s among migrated clients.
- Nonce replay runs atomically cluster-wide, blocking cross-version reuse per policy.
- Communications, alerts, on-call, controlled rollback, and V1 key retirement criteria are ready.
- Test `V1 signed correctly but v2-required => rejected` passes on all replicas.

### 14.3. After retiring V1

Do not merely remove dashboard panels. Reject the old profile at every ingress/service, remove V1 keys, delete allowlist config, and test that a **mathematically valid V1 MAC** is still rejected. Watch `profile_not_allowed` to spot overlooked clients and provide authenticated support without turning V1 back on globally.

## 15. Common implementation pitfalls

**"We support V2 now, so drop V1 immediately."** Without an inventory and new keys issued to old SDKs, legitimate requests get 401s. Run a bounded overlap with per-client plans and contract tests.

**"Retry with SHA-256 if SHA-512 mismatches."** That falls back from a bad request onto an older/weaker profile the client may not even be permitted to use. Profile and key selection must be server-approved; a bad MAC must terminate authentication.

**"Whatever `alg` the header says, just call `Mac.getInstance(alg)`."** That is algorithm confusion: unauthenticated clients must not pick arbitrary JCA algorithms. Use an allowlist enum and fixed key → profile mappings.

**"Reuse the old secret since it's the same client."** Prevents clean revocation/key lifecycles and couples profiles. Prefer fresh V2 secrets; if deriving, use a purposefully designed KDF with domain separation.

**"Version sits outside canonical data; no need to sign it."** If changing version selects a different parser/interpretation, confusion risks rise. Include domain prefix/profile ID in canonical data and enforce key-profile policy.

**"Each version has its own nonce store, so no cross-version testing needed."** The same principal's requests can traverse both profiles during overlap; a business operation must not duplicate because replay namespaces shifted.

**"A valid MAC is enough."** A passing HMAC does not prove the client may invoke a route/tenant/resource. Authorization stays separate; a valid V2 signature can still receive 403.

**"Proxies preserve path/query/body automatically."** In reality gateways rewrite and normalize; run contract tests through real proxies for both V1 and V2, especially when canonicalization changes.

**"If the policy cache is stale, let V1 slide a bit longer."** If `v2-required` or revocation has a required enforcement window, stale policies become downgrades. Caches/invalidation need explicit guarantees and multi-replica tests.

**"Retire V1 based on aggregate revenue/traffic."** A rarely run batch client may still be unmigrated. Track authorized client/key inventories over full usage cycles, not aggregate traffic alone.

## 16. Practical checklist

- [ ] Document immutable profiles: wire version, JCA algorithm, canonical prefix, signed bytes, Base64, MAC length, and parser limits.
- [ ] Server enforces a fixed profile allowlist and key records bound to profiles; never accept arbitrary JCA names from clients.
- [ ] Version/algorithm suite is bound via canonical/domain separation; changing version while keeping an old MAC fails.
- [ ] V1/V2 secrets are independent or derived via approved KDF/secret management designs.
- [ ] Server manages per-client/key migration policies: legacy → dual-capable → v2-required → retired.
- [ ] Past `v2-required`, zero V1 fallback even when V2 MACs fail or key stores are slow.
- [ ] Independent Java/client SDK golden vectors and server integration tests exist for V1/V2.
- [ ] Negative tests cover wrong version, wrong key ID, malformed headers, truncated MACs, mutated signed fields, and unknown algorithms.
- [ ] Path/query/headers/body in canonical data match the contract across gateways/proxies and security matchers.
- [ ] Timestamps use the server clock; nonces are claimed atomically after MAC, with cross-version anti-replay scope evaluated.
- [ ] Key revocation, key rotation, and invalidation are tested across multiple replicas, including partial rollouts and unavailable stores.
- [ ] 401 for invalid credential/profile; 403 after authn when lacking permissions; 503 when unable to verify; zero side effects.
- [ ] Logs/metrics use bounded reason/profile enums; never log secrets, full MACs, raw PII, or create high-cardinality labels.
- [ ] Alerts watch post-cutover V1 usage, V2 failures, replay anomalies, authn latency, and policy propagation.
- [ ] Rollbacks have owners, deadlines, and approved exceptions, never reviving revoked V1 keys.
- [ ] V1 retirement covers policy, key lifecycle, and negative tests across every gateway/region/service.

## 17. Conclusion

Successful **signature migration** takes more than two lines of `Mac.getInstance(...)`. It requires a **versioned signing contract**, keys and policies explicitly bound to algorithms, time-bounded rollouts, independent test vectors, downgrade prevention, and preserving **canonical request → HMAC verification → timestamp/nonce → Authentication → Authorization**.

A safe migration lets legacy clients keep operating **strictly within an approved overlap**, moves new clients onto V2 with separate secrets, and ultimately **rejects V1 decisively**. Success is measured not merely by V2 adoption share, but by every invariant holding: no downgrade, no cross-version replay, no bypassed revocations, no leaked credentials, and **no unauthenticated/unauthorized request causing side effects**.

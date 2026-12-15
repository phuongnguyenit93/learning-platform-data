# Per-Client Policies in Multi-Client HMAC Request Authentication

## Learning Objectives

After this lesson, learners can:

- Explain why **multi-client HMAC** cannot rely on a single shared secret or a single undifferentiated rule set for all customers; define policies per **verified client identity** without trusting unverified claims on HTTP requests.
- Design a versioned, owner-bound `ClientPolicy` looked up by **`(environment, audience, clientId)`**, paired with key records `(environment, audience, clientId, keyId)` and limits on timestamp, body size, routes, tenants, quotas, nonces, and key rotation.
- Separate the **cryptographic/canonical request specification** shared across a protocol version from **business and risk policies that vary per client**; never let customers opt out of header signing, skip nonces, or switch HMAC algorithms.
- Distinguish three decision points: **candidate policy lookup from untrusted claims**, **authentication via HMAC + anti-replay**, and **authorization/quotas based on the authenticated principal**.
- Build canonical requests from actually received bytes—including method, raw URI, Host, signed headers, body SHA-256, `clientId`, `keyId`, timestamp, and nonce—and compare full HMAC-SHA256 tags with `MessageDigest.isEqual`.
- Write Java 17 demonstrating **two clients with the same `keyId` string yet distinct secrets, tenants, and policies**, including a strict header parser, scoped key/policy registries, replay store, and simulated quota limiter.
- Prove there is no **cross-client impersonation**, client A cannot relax its policy by claiming B, B's quota is never deducted by A, nonces/`Idempotency-Key` are properly scoped, and key rotation does not break retries.
- Design unit/integration/E2E/chaos tests for proxies/gateways, multiple replicas, policy caching/revocation, fail-closed handling, and monitoring that separates authentication errors from authorization errors.

**Context:** This lesson belongs to the **Multi-client** chapter, topic **Per-client policy**, of module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`. The module's overarching goal is designing **HTTP request authentication using HMAC with a shared secret and a canonical request containing method, URI, signed headers, or body per signing contract**, practicing tag verification, timestamp/nonce replay protection, key rotation, proxy/gateway testing, and separating authentication from authorization. This lesson dives into **how to enforce different security policies per client without weakening shared HMAC guarantees**.

> In this lesson, `HMAC-V1`, `hmac-multi-client-v1`, endpoints, limits, and HTTP responses are **custom illustrative profiles**, not a universal wire standard. Example parameters and key material are educational data; real production systems require security reviews, Secret Manager/KMS operations, and shared distributed stores.

## 1. The problem: one API, many clients, many risk profiles

Suppose `orders-api` serves two partners:

- `partner-17`: an internal ordering system needing fast responses, low traffic, permitted to create orders **only** for `tenant-alpha`.
- `partner-42`: a large partner integration with larger expected clock drift, larger max body size, higher traffic, permitted to operate on `tenant-beta` plus an order validation endpoint.

Both make HTTP calls through the same API gateway to multiple Java verifier replicas. They use **the same HMAC-SHA256 algorithm and the same protocol version**, yet have **independent shared secrets** and different policies.

| Illustrative criterion | `partner-17` | `partner-42` |
|---|---|---|
| Environment / audience | `production / orders-api` | `production / orders-api` |
| Client ID | `partner-17` | `partner-42` |
| Key ID for new signing | `k2` | `k1` |
| Verify-only Key ID | `k1`, with hard deadline | None in example |
| Secret material | K17-k1, K17-k2 | K42-k1, **distinct from** K17-k1 |
| Time window around server clock | `±30 s` | `±300 s` |
| Max raw body bytes | `4096` | `16384` |
| Valid request quota | `2/minute` | `4/minute` |
| Allowed raw targets | `POST /v1/orders` | `POST /v1/orders` and `POST /v1/orders/validate` |
| Post-auth tenant scope | `tenant-alpha` | `tenant-beta` |
| Timestamp/nonce and MAC | Mandatory | Mandatory |
| Signed header set of `hmac-multi-client-v1` | **Identical** | **Identical** |

These numbers are **illustrative lab limits**, not blanket recommendations for every API.

### Three independent questions

1. **Was the request truly signed by the secret owner for the claimed client?** → HMAC authentication.
2. **Is the request still valid under freshness, nonce, key state, and the verified client's policy?** → security policy/replay protection.
3. **Is that principal permitted for the specific tenant/resource/action?** → API/backend authorization.

A request with a valid HMAC can still receive **429** for quota, **403** for missing permissions, **409** for an idempotency conflict, or be rejected for an expired timestamp. **Passing HMAC does not mean the business request is permitted.**

## 2. Data model: client, key, policy, principal, tenant

Separate the namespaces:

```text
ClientPolicyRef
  = (environment, audience, clientId)

KeyRef
  = (environment, audience, clientId, keyId)

VerifiedIdentity
  = (principal from trusted key record, policyRef, tenant entitlement)

OperationId
  = (authenticated principal/tenant/operation, Idempotency-Key)
```

Example record:

```yaml
# Descriptive schema example only; not a deployable manifest.
environment: production
audience: orders-api
clientId: partner-17
policyRevision: p17-r8
profile: hmac-multi-client-v1
maxSkewSeconds: 30
maxBodyBytes: 4096
maxRequestsPerMinute: 2
allowedRawTargets:
  - /v1/orders
allowedTenants:
  - tenant-alpha
keyIds:
  k1: VERIFY_ONLY
  k2: ACTIVE
```

**Never place shared secrets into public policy JSON/YAML.** Key records hold a `secretRef` or key handle in a separate secret system with ACLs and lifecycles. `policyRevision` supports governance/auditing; **never allow an HTTP client to self-assert an older revision to revert to weaker rules**.

### When is each piece of data trusted?

| Data | Source | Trusted before MAC? | After MAC? |
|---|---|---|---|
| HTTP `clientId` | Client-asserted `Authorization` | **No**, bounded lookup hint only | Verified against `KeyRef`; yields principal |
| `keyId` | Client-asserted auth-param | **No**, selects candidate key | Must match exact key record and be signed |
| `environment` | Deployment/ingress | **Yes, if boundary is protected** | Unchanged |
| `audience` | Service route/endpoint | **Yes, if server-pinned** | Unchanged |
| `ClientPolicy` | Trusted policy registry | Can fetch **candidate** without treating caller as owner | Enforces limits for authenticated client |
| `principal` | Verified key record | **Does not exist yet** | Usable for authorization |
| `X-Tenant-Id` | Signed HTTP header | Parseable, yet **grants no authority** | Checked against tenant entitlement and resource ownership |
| `Idempotency-Key` | Signed HTTP header | Grants no authority | Used in scoped business ledger |
| Secret K | Secret manager/KMS/key registry | Accessed only by trusted component | Never included in responses/logs |

### Multiple keys per client does not mean multiple identities

During rotation, `partner-17` can simultaneously hold `keyId=k1` (verify-only) and `keyId=k2` (active). Both map to the **same principal `svc:partner-17`** if identity policy is unchanged. Rate limits, nonce replay namespaces, and idempotency **must not reset merely because the key version changed**.

Conversely, **the same string `keyId=k1` appearing on two clients** does not mean those clients share a secret; `KeyRef` includes client ID, audience, and environment to separate them.

## 3. Layered policy architecture

```mermaid
flowchart TD
    A["HTTP request: clientId, keyId, HMAC tag"] --> B["Trusted gateway<br/>framing, limits, header cardinality"]
    B --> C["Strict HMAC-V1 parser<br/>candidate ClientPolicyRef / KeyRef"]
    C --> D["Trusted policy/key registries<br/>scoped lookup + lifecycle"]
    D --> E["Server canonical request<br/>HMAC-SHA256 compare"]
    E --> F{"MAC, timestamp, key state valid?"}
    F -- No --> X["Authentication reject"]
    F -- Yes --> G["Shared atomic nonce claim<br/>scope client, no keyId"]
    G --> H{"Nonce fresh?"}
    H -- No --> X
    H -- Yes --> I["Verified principal + ClientPolicy"]
    I --> J["Client route/tenant allowlist<br/>backend resource authorization"]
    J --> K{"Authorized?"}
    K -- No --> Y["Authorization reject"]
    K -- Yes --> L["Authenticated per-client quota"]
    L --> M{"Quota remaining?"}
    M -- No --> Z["429; no business execution"]
    M -- Yes --> N["Idempotency + business transaction"]
```

**Two policy layers to distinguish:**

- **Authentication/security policy:** protocol/algorithm/key state, timestamp window, nonce, payload limit, required signed fields. Without a valid MAC, there is no principal.
- **Authorization/business policy:** allowed tenants, allowed operations, resource ownership, scopes, business limits. Decided only after the caller is authenticated.

Some systems run route allowlists or size guards **before** HMAC to shed load; that is valid provided there are no side effects and no sensitive internal details leaked. However, never use an **unverified `clientId`** to grant privileges or deduct quota from a target client (an attacker could spoof the ID and exhaust someone else's budget).

## 4. Shared cryptographic protocol, no per-client downgrade

An important question: “Can client A sign fewer headers than client B?” Multiple profiles can exist, yet **that is a protocol change, not an arbitrary toggle a caller chooses**.

In this lesson, **all customers** use:

- Fixed `HmacSHA256`, 32-byte tag.
- Fixed `hmac-multi-client-v1` with domain separator and canonical field set.
- `Authorization: HMAC-V1` with exact five parameters `client, keyid, ts, nonce, sig`.
- Signed timestamp, signed nonce; signed raw body SHA-256 and target/authority/signed headers.
- TLS, properly scoped key lookup, and atomic nonce claim are **mandatory**.
- No `alg=none`, `skipNonce=true`, `unsignedBody=true`, or “legacy auto fallback” options from the HTTP request.

**Only controlled limits and entitlements vary by client**, such as a tighter skew window, body size, quota, and route/tenant allowlists.

### If a separate profile is unavoidable for a legacy client

It requires a distinct profile version (`hmac-legacy-v0`), **server-allowlisted per client and endpoint**, with a deprecation schedule and bounded exposure; never auto-downgrade on MAC mismatch. Never let an attacker probe a weak protocol merely by adding `X-Signature-Version: old`.

If a server supports multiple protocol versions, it must **bind the version into the canonical message** and separate key/secret policies appropriately. Only after HMAC matches a key record permitted for that profile is the caller attributed to that client.

### Raising or lowering skew affects replay TTL

If client A has W=30 seconds and B has W=300 seconds sharing a nonce store, do not set TTL to 2×W of the client at claim time and forget that **policies can be widened**. A nonce claimed under W=30 could be replayed if the policy is later raised to W=300 and the entry expired while the signed timestamp is newly accepted.

**Conservative design for the example:** fixed nonce TTL of **`2×MAX_ALLOWED_SKEW + margin = 2×300 + 5 = 605 seconds`** for all clients in the namespace, covering policy-window changes. Production must also account for inter-node clock skew, TTL resolution, failure/replication, and consistency needs.

## 5. HTTP contract and byte-level canonical request

The profile uses:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Tenant-Id: tenant-alpha
Idempotency-Key: order-2026-001
Authorization: HMAC-V1 client="partner-17", keyid="k2", ts="<epoch-seconds>", nonce="<22-char-base64url>", sig="<43-char-base64url>"

{"orderId":"O-42","amountMinor":120000,"currency":"VND"}
```

Values in `<...>` are placeholders, not complete signature test vectors. In this profile **queries are disallowed**, raw target is `/v1/orders` or `/v1/orders/validate`, and the body is exact UTF-8 bytes **with no trailing LF**.

### Canonical string

```text
hmac-multi-client-v1
POST
/v1/orders
host:api.example.test
content-type:application/json
x-tenant-id:tenant-alpha
idempotency-key:order-2026-001
environment:production
audience:orders-api
auth-scheme:hmac-v1
client:partner-17
keyid:k2
ts:<epoch-seconds>
nonce:<base64url-nonce>
body-sha256:<base64url-sha256-of-exact-body>
```

**Byte-by-byte contract:**

1. Fixed line order. Use **LF 0x0A** only, no trailing LF, **UTF-8 without BOM**.
2. Server reconstructs the canonical string **from the actually received request** via a trusted HTTP adapter, never accepting a client-supplied canonical string.
3. `host` is the public authority established by trusted ingress; Internet-supplied `X-Forwarded-Host` is untrusted.
4. `raw target` is the target the backend executes; if a gateway rewrites, verify at the right boundary or protect original target metadata.
5. `Content-Type`, `X-Tenant-Id`, and `Idempotency-Key` have **one occurrence**; reject duplicate/ambiguous values.
6. Body SHA-256 is computed over **exact raw body bytes** once framed properly; do not parse JSON and re-serialize.
7. `environment` and `audience` are server-pinned and pre-provisioned to the client contract, **never changeable by arbitrary HTTP headers**.
8. `client` and `keyid` from Authorization go into the canonical string; **values are case-sensitive**, never lowercased.
9. `nonce` is 16 CSPRNG bytes unpadded Base64URL (22 chars); HMAC-SHA256 tag is 32 bytes (43 chars); canonical decode/re-encode.
10. `sig` is omitted from the canonical string to avoid self-reference.

Cryptographic operation:

```text
bodyHash = SHA256(rawBodyBytes)
message  = UTF8(joinWithLF(signedFields))
tagBytes = HMAC-SHA256(secretOfExactKeyRef, message)
sig      = Base64URL_NoPadding(tagBytes)
```

**Each client has its own secret, yet the canonical contract is identical.** Client B cannot send `client="partner-17"` with an HMAC computed using secret B and expect verification to pass, because exact `KeyRef` lookup selects secret A and the canonical string also signs the client ID itself.

## 6. Designing ClientPolicyRef and KeyRef to prevent key confusion

```text
ClientPolicyRef("production", "orders-api", "partner-17")
ClientPolicyRef("production", "orders-api", "partner-42")

KeyRef("production", "orders-api", "partner-17", "k1")
KeyRef("production", "orders-api", "partner-17", "k2")
KeyRef("production", "orders-api", "partner-42", "k1")
```

Notice that **`k1` shares the same string yet belongs to two different clients**. A proper registry must use the full tuple. Never look up keys with `Map<String keyId, Secret>` if the system permits reusing key IDs across client scopes.

### Lookup and authenticate

```text
Input untrusted:
    Authorization.client = partner-17
    Authorization.keyid  = k2

Trusted context:
    env      = production
    audience = orders-api

candidatePolicy = policyRegistry.get(env, audience, partner-17)
candidateKey    = keyRegistry.get(env, audience, partner-17, k2)

if absent/disabled/mismatched -> reject generic auth failure
if now outside key verification lifecycle -> reject
if signed timestamp outside candidatePolicy.window -> reject
if HMAC(secret(candidateKey), serverCanonical) != supplied -> reject
if atomicNonceClaim(authenticatedClientId, nonce) != fresh -> reject

verifiedPrincipal = candidateKey.principal
then authorization + quotas by verified principal/client policy
```

### Preventing policy confusion across clients

An on-path attacker could change `client="partner-17"` to `client="partner-42"`. If a server selected policy B with a wider skew based on the claim and **skipped HMAC verification**, client A could bypass freshness. Because the server **always** looks up B's scoped secret and signs the client ID, a tag from secret A fails.

Even so, **pre-HMAC prefilters** must be hardened: never let claimed IDs exempt traffic from global IP DoS budgets, gain undue queue priority, or unlock special endpoints. Decisions that grant privileges, consume client quotas, or trigger side effects must rely strictly on **verified identity**.

### Do not conflate identity migration with key rotation

When `partner-17` rotates from `k1` to `k2`, its principal and permissions **do not automatically change**. Transferring ownership to another service account at the same time is an **identity migration** requiring separate auditing, never a silent side effect of issuing a new key.

## 7. Per-client freshness and replay policy

Given the resolved key/policy, client A has window W=30 seconds and client B has W=300 seconds. The server checks timestamp `t` against `serverNow`:

\[
now-W_{\text{client}} \le t \le now+W_{\text{client}}.
\]

`t` must be **Unix epoch seconds** matching the grammar and inside the canonical HMAC. At the boundary `t=now±W`, the profile accepts; 1 second outside, it rejects.

### Nonce scope

```text
ReplayKey = (environment, audience, authenticatedClientId, canonicalNonce)
```

- **Do not** scope nonces by `keyId` within the same client if policy requires a nonce to be single-use across key rotation.
- **Do** scope by client identity so two different clients accidentally generating the same 16-byte nonce do not block each other.
- After HMAC verification, read client identity from the **key record**, never plugging an unverified header into the nonce namespace.
- Claims must be **atomic and shared across all replicas/regions that can serve that scope**, with sufficient TTL; never use `GET` followed by `SET`.

Illustrative Redis command:

```redis
SET replay:<scope-encoded>:<nonce> 1 NX EX 605
```

`SET NX EX` on a single data shard provides atomic set-if-absent, yet **asynchronous replication/failover can lose claims**; topology consistency/durability must be evaluated, without promising exactly-once from Redis alone. Store timeouts or uncertain claim outcomes → **fail closed** before side effects.

### Policy changes with in-flight requests

Suppose A was accepted under W=30 and a new policy sets W=300. During reload, ensure:

- Each verification uses **one consistent policy snapshot** for timestamp, body limit, route, and nonce TTL.
- Signed requests that claimed nonces under the old policy **have not expired** before the new policy accepts older/further timestamps.
- Use a TTL based on the **global upper bound W** or a versioned policy/nonce-retention strategy with proven coverage.
- When tightening W or revoking keys, never let stale replica caches keep enforcing a weaker policy beyond the committed bound.

## 8. Rate limits, quotas, and permissions: place them after authentication

A common scenario: the system sets quota `partner-17: 2 requests/minute`. An attacker sends one million requests with header `client="partner-17"` and random HMACs. If `partner-17`'s quota is deducted **before HMAC verification**, the attacker can exhaust the victim's budget without knowing the secret.

**The design should have at least two layers:**

1. **Pre-auth infrastructure controls:** connection caps, header/body sizes, parser effort, IP/source rates, concurrency, and global key-lookup budgets across the API. Never trust client IDs for priority.
2. **Post-auth client-specific quotas:** after valid HMAC and verified identity, deduct quota in namespace `(environment,audience,authenticatedClientId,operation,window)`.

Afterward, the backend still performs **resource-level authorization**. For example, `X-Tenant-Id: tenant-alpha` is HMAC-signed yet **is not proof of owning a specific order**; it is merely protected input. The API must match the signed tenant against principal entitlements and the database resource owner.

### Should quota be deducted before or after the nonce claim?

There is no single order for every API. This lesson's profile uses:

```text
HMAC + key state + timestamp
    → atomic nonce claim
    → client tenant/route authorization
    → per-client quota
    → idempotency/transaction
```

Under this order, **a request receiving 429 has already consumed its nonce** because it was a signed attempt admitted past the replay gate. A retrying client must **re-sign with a fresh nonce**, keeping the same `Idempotency-Key` for the same logical operation. If a system deducts quota before claiming the nonce, it must clearly define retry/mutation semantics and ensure unauthenticated traffic cannot drain a real client's quota.

**Quotas do not replace the replay store.** An identical HMAC request could be replayed repeatedly under the quota; anti-replay still requires an atomic nonce.

## 9. Java 17 — two clients, different policies, one HMAC contract

This example builds a verifier where:

- `ClientPolicyRef(env,audience,clientId)` looks up policy from a **trusted registry**.
- `KeyRef(env,audience,clientId,keyId)` looks up the exact secret.
- Two clients share the **same `keyId=k1` string yet have distinct secrets**.
- `partner-17` has k1 `VERIFY_ONLY` and k2 `ACTIVE`; `partner-42` has k1 `ACTIVE`.
- Policy A: 30s skew, 4 KiB body, 2 requests/minute, one target/tenant.
- Policy B: 300s skew, 16 KiB body, 4 requests/minute, two targets, a different tenant.
- HMAC-SHA256 and canonicalization are **fixed**, with no per-client algorithm or unsigned-header toggles.
- In-memory nonce store and rate limiter are **single-JVM test fixtures only**.

### 9.1. Complete Java source

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Arrays;
import java.util.Base64;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class MultiClientHmacPolicyV1 {
    private static final String PROFILE = "hmac-multi-client-v1";
    private static final String ENV = "production";
    private static final String AUDIENCE = "orders-api";
    private static final String HOST = "api.example.test";
    private static final String TYPE = "application/json";
    private static final String CREATE = "/v1/orders";
    private static final String VALIDATE = "/v1/orders/validate";
    private static final int MAX_SKEW = 300;
    private static final int GLOBAL_MAX_BODY = 16 * 1024;
    private static final long NONCE_TTL = 2L * MAX_SKEW + 5L;
    private static final long MAX_EPOCH = 253402300799L;

    private static final Base64.Encoder B64 =
            Base64.getUrlEncoder().withoutPadding();
    private static final Pattern ID =
            Pattern.compile("[A-Za-z0-9][A-Za-z0-9._-]{0,63}");
    private static final Pattern IDEM =
            Pattern.compile("[A-Za-z0-9][A-Za-z0-9._-]{0,79}");
    private static final Pattern TS =
            Pattern.compile("[1-9][0-9]{0,11}");
    private static final Pattern NONCE =
            Pattern.compile("[A-Za-z0-9_-]{22}");
    private static final Pattern TAG =
            Pattern.compile("[A-Za-z0-9_-]{43}");

    // Full match: names case-insensitive, values case-sensitive.
    // Fixed order/spacing/quotes as agreed by this custom profile.
    private static final Pattern AUTH = Pattern.compile(
            "(?i:HMAC-V1) (?i:client)=\"([A-Za-z0-9][A-Za-z0-9._-]{0,63})\", " +
            "(?i:keyid)=\"([A-Za-z0-9][A-Za-z0-9._-]{0,63})\", " +
            "(?i:ts)=\"([1-9][0-9]{0,11})\", " +
            "(?i:nonce)=\"([A-Za-z0-9_-]{22})\", " +
            "(?i:sig)=\"([A-Za-z0-9_-]{43})\"");

    private MultiClientHmacPolicyV1() {}

    public record PolicyRef(
            String environment, String audience, String clientId) {}

    public record KeyRef(
            String environment, String audience,
            String clientId, String keyId) {}

    public enum KeyState {
        PREPARED, ACTIVE, VERIFY_ONLY, REVOKED
    }

    public record ClientPolicy(
            PolicyRef ref, String revision,
            Set<String> allowedTargets, Set<String> allowedTenants,
            int maxSkewSeconds, int maxBodyBytes,
            int maxRequestsPerMinute) {

        public ClientPolicy {
            if (ref == null || revision == null || revision.isBlank() ||
                    allowedTargets == null || allowedTargets.isEmpty() ||
                    allowedTenants == null || allowedTenants.isEmpty() ||
                    maxSkewSeconds <= 0 || maxSkewSeconds > MAX_SKEW ||
                    maxBodyBytes <= 0 || maxBodyBytes > GLOBAL_MAX_BODY ||
                    maxRequestsPerMinute <= 0) {
                throw new IllegalArgumentException("Invalid client policy");
            }
            allowedTargets = Set.copyOf(allowedTargets);
            allowedTenants = Set.copyOf(allowedTenants);
        }
    }

    public record KeyRecord(
            KeyRef ref, String principal, KeyState state,
            Instant notBefore, Instant verifyUntil, byte[] secret) {

        public KeyRecord {
            if (ref == null || principal == null || principal.isBlank() ||
                    state == null || notBefore == null ||
                    verifyUntil == null || !notBefore.isBefore(verifyUntil) ||
                    secret == null || secret.length != 32) {
                throw new IllegalArgumentException("Invalid key record");
            }
            secret = secret.clone();
        }

        @Override
        public byte[] secret() {
            return secret.clone();
        }

        public boolean mayVerify(Instant now) {
            return (state == KeyState.ACTIVE ||
                    state == KeyState.VERIFY_ONLY) &&
                    !now.isBefore(notBefore) &&
                    now.isBefore(verifyUntil);
        }
    }

    public record Claims(
            String clientId, String keyId, String timestamp, String nonce) {}

    public record Parsed(Claims claims, byte[] receivedTag) {}

    // Trusted HTTP adapter must provide a validated immutable snapshot.
    public record Request(
            String method, String rawTarget, String publicHost,
            String contentType, String tenantHeader,
            String idempotencyKey, byte[] rawBody) {

        public Request {
            if (rawBody == null) {
                throw new IllegalArgumentException("Missing body");
            }
            rawBody = rawBody.clone();
        }

        @Override
        public byte[] rawBody() {
            return rawBody.clone();
        }
    }

    public enum Decision {
        OK, AUTH_FAILED, REPLAY, FORBIDDEN, THROTTLED
    }

    public record Result(Decision decision, String principal) {}

    public interface PolicyStore {
        Optional<ClientPolicy> find(PolicyRef ref);
    }

    public interface KeyDirectory {
        Optional<KeyRecord> find(KeyRef ref);
    }

    public interface NonceStore {
        // Production: atomic, shared and durable enough for every replica.
        boolean claim(PolicyRef authenticatedClient, String nonce,
                      long ttlSeconds);
    }

    public interface RateLimiter {
        // Must key by authenticated client scope, not raw HTTP claim.
        boolean allow(PolicyRef authenticatedClient, long serverEpoch,
                      int maxRequestsPerMinute);
    }

    // Demo only: atomic within one JVM, no cleanup or distributed sharing.
    public static final class LocalFixedWindowLimiter implements RateLimiter {
        private record Count(long window, int used) {}
        private final ConcurrentHashMap<PolicyRef, Count> counts =
                new ConcurrentHashMap<>();

        @Override
        public boolean allow(PolicyRef ref, long epoch, int maxPerMinute) {
            long bucket = Math.floorDiv(epoch, 60L);
            AtomicBoolean accepted = new AtomicBoolean(false);
            counts.compute(ref, (key, old) -> {
                int oldCount = old == null || old.window() != bucket
                        ? 0 : old.used();
                if (oldCount >= maxPerMinute) {
                    return new Count(bucket, oldCount);
                }
                accepted.set(true);
                return new Count(bucket, oldCount + 1);
            });
            return accepted.get();
        }
    }

    public static String freshNonce(SecureRandom random) {
        byte[] value = new byte[16];
        random.nextBytes(value);
        return B64.encodeToString(value);
    }

    private static byte[] decodeCanonical(
            String text, Pattern grammar, int length) {
        if (text == null || !grammar.matcher(text).matches()) {
            throw new IllegalArgumentException("Bad Base64URL grammar");
        }
        final byte[] decoded;
        try {
            decoded = Base64.getUrlDecoder().decode(text);
        } catch (IllegalArgumentException malformed) {
            throw new IllegalArgumentException("Invalid Base64URL");
        }
        if (decoded.length != length ||
                !B64.encodeToString(decoded).equals(text)) {
            throw new IllegalArgumentException("Noncanonical Base64URL");
        }
        return decoded;
    }

    private static long timestamp(String raw) {
        if (raw == null || !TS.matcher(raw).matches()) {
            throw new IllegalArgumentException("Invalid epoch seconds");
        }
        long value = Long.parseLong(raw);
        if (value > MAX_EPOCH) {
            throw new IllegalArgumentException("Epoch seconds out of range");
        }
        return value;
    }

    private static void validateRequest(Request r) {
        if (r == null || !"POST".equals(r.method()) ||
                !(CREATE.equals(r.rawTarget()) ||
                  VALIDATE.equals(r.rawTarget())) ||
                !HOST.equals(r.publicHost()) ||
                !TYPE.equals(r.contentType()) ||
                r.tenantHeader() == null ||
                !ID.matcher(r.tenantHeader()).matches() ||
                r.idempotencyKey() == null ||
                !IDEM.matcher(r.idempotencyKey()).matches() ||
                r.rawBody().length == 0 ||
                r.rawBody().length > GLOBAL_MAX_BODY) {
            throw new IllegalArgumentException("Invalid signed request");
        }
    }

    private static void validateClaims(Claims c) {
        if (c == null || c.clientId() == null ||
                !ID.matcher(c.clientId()).matches() ||
                c.keyId() == null ||
                !ID.matcher(c.keyId()).matches()) {
            throw new IllegalArgumentException("Invalid client/key ID");
        }
        timestamp(c.timestamp());
        decodeCanonical(c.nonce(), NONCE, 16);
    }

    public static Parsed parseAuthorization(String header) {
        // HTTP adapter must reject duplicate Authorization occurrences.
        if (header == null || header.length() > 512) {
            throw new IllegalArgumentException("Invalid Authorization");
        }
        Matcher m = AUTH.matcher(header);
        if (!m.matches()) {
            throw new IllegalArgumentException("Bad HMAC-V1 syntax");
        }
        Claims claims = new Claims(
                m.group(1), m.group(2), m.group(3), m.group(4));
        validateClaims(claims);
        return new Parsed(
                claims, decodeCanonical(m.group(5), TAG, 32));
    }

    public static byte[] canonicalBytes(Request r, Claims c)
            throws GeneralSecurityException {
        validateRequest(r);
        validateClaims(c);
        byte[] bodyHash = MessageDigest.getInstance("SHA-256")
                .digest(r.rawBody());
        String canonical = String.join("\n",
                PROFILE,
                "POST",
                r.rawTarget(),
                "host:" + r.publicHost(),
                "content-type:" + r.contentType(),
                "x-tenant-id:" + r.tenantHeader(),
                "idempotency-key:" + r.idempotencyKey(),
                "environment:" + ENV,
                "audience:" + AUDIENCE,
                "auth-scheme:hmac-v1",
                "client:" + c.clientId(),
                "keyid:" + c.keyId(),
                "ts:" + c.timestamp(),
                "nonce:" + c.nonce(),
                "body-sha256:" + B64.encodeToString(bodyHash));
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] hmac(
            byte[] temporarySecret, Request r, Claims c)
            throws GeneralSecurityException {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(temporarySecret, "HmacSHA256"));
            return mac.doFinal(canonicalBytes(r, c));
        } finally {
            // Best effort cleanup of THIS copy, not all JVM copies.
            Arrays.fill(temporarySecret, (byte) 0);
        }
    }

    // Only a test helper: it simulates client signing with provisioned K.
    // It is NOT a production server function that signs on behalf of clients.
    public static String signFixture(
            KeyRecord signingFixture, Request request, Claims claims)
            throws GeneralSecurityException {
        if (!signingFixture.ref().clientId().equals(claims.clientId()) ||
                !signingFixture.ref().keyId().equals(claims.keyId())) {
            throw new IllegalArgumentException("Wrong fixture identity");
        }
        String tag = B64.encodeToString(
                hmac(signingFixture.secret(), request, claims));
        return "HMAC-V1 client=\"" + claims.clientId() +
                "\", keyid=\"" + claims.keyId() +
                "\", ts=\"" + claims.timestamp() +
                "\", nonce=\"" + claims.nonce() +
                "\", sig=\"" + tag + "\"";
    }

    public static Result verify(
            Request received, String authorization, Clock serverClock,
            PolicyStore policies, KeyDirectory keys,
            NonceStore nonces, RateLimiter limiter)
            throws GeneralSecurityException {
        final Parsed parsed;
        try {
            parsed = parseAuthorization(authorization);
            validateRequest(received);
        } catch (IllegalArgumentException badInput) {
            return new Result(Decision.AUTH_FAILED, null);
        }

        // Untrusted clientId is a BOUNDED LOOKUP HINT, never a principal.
        PolicyRef policyRef = new PolicyRef(
                ENV, AUDIENCE, parsed.claims().clientId());
        KeyRef keyRef = new KeyRef(
                ENV, AUDIENCE,
                parsed.claims().clientId(), parsed.claims().keyId());
        Optional<ClientPolicy> policyCandidate = policies.find(policyRef);
        Optional<KeyRecord> keyCandidate = keys.find(keyRef);
        if (policyCandidate.isEmpty() || keyCandidate.isEmpty()) {
            return new Result(Decision.AUTH_FAILED, null);
        }

        ClientPolicy policy = policyCandidate.get();
        KeyRecord key = keyCandidate.get();
        Instant now = serverClock.instant();
        if (!policyRef.equals(policy.ref()) ||
                !keyRef.equals(key.ref()) ||
                !key.mayVerify(now)) {
            return new Result(Decision.AUTH_FAILED, null);
        }

        // Policy limits are server-owned, not selected by a signed header.
        long t = timestamp(parsed.claims().timestamp());
        long serverSeconds = now.getEpochSecond();
        if (serverSeconds < 0 || serverSeconds > MAX_EPOCH ||
                t - serverSeconds < -policy.maxSkewSeconds() ||
                t - serverSeconds > policy.maxSkewSeconds() ||
                received.rawBody().length > policy.maxBodyBytes()) {
            return new Result(Decision.AUTH_FAILED, null);
        }

        byte[] expected = hmac(
                key.secret(), received, parsed.claims());
        if (!MessageDigest.isEqual(
                expected, parsed.receivedTag())) {
            return new Result(Decision.AUTH_FAILED, null);
        }

        // Only NOW can policyRef be treated as an authenticated identity.
        final boolean fresh;
        try {
            fresh = nonces.claim(
                    policyRef, parsed.claims().nonce(), NONCE_TTL);
        } catch (RuntimeException storeFailure) {
            return new Result(Decision.AUTH_FAILED, null); // Fail closed.
        }
        if (!fresh) return new Result(Decision.REPLAY, null);

        // Signed tenant header is only a requested tenant; not a grant.
        if (!policy.allowedTargets().contains(received.rawTarget()) ||
                !policy.allowedTenants().contains(received.tenantHeader())) {
            return new Result(Decision.FORBIDDEN, key.principal());
        }

        // In production, backend must ALSO authorize resource ownership.
        // This in-memory quota is NOT a multi-replica implementation.
        if (!limiter.allow(policyRef, serverSeconds,
                policy.maxRequestsPerMinute())) {
            return new Result(Decision.THROTTLED, key.principal());
        }

        return new Result(Decision.OK, key.principal());
    }

    private static void require(Decision actual, Decision expected) {
        if (actual != expected) {
            throw new AssertionError(
                    "Expected " + expected + ", got " + actual);
        }
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        Instant t0 = Instant.parse("2026-11-28T00:00:00Z");
        Clock clock = Clock.fixed(t0, ZoneOffset.UTC);
        SecureRandom rng = new SecureRandom();

        PolicyRef a = new PolicyRef(ENV, AUDIENCE, "partner-17");
        PolicyRef b = new PolicyRef(ENV, AUDIENCE, "partner-42");
        ClientPolicy policyA = new ClientPolicy(a, "p17-r8",
                Set.of(CREATE), Set.of("tenant-alpha"),
                30, 4096, 2);
        ClientPolicy policyB = new ClientPolicy(b, "p42-r3",
                Set.of(CREATE, VALIDATE), Set.of("tenant-beta"),
                300, 16384, 4);
        PolicyStore policies = ref ->
                Optional.ofNullable(Map.of(
                        a, policyA, b, policyB).get(ref));

        KeyRef aK1 = new KeyRef(ENV, AUDIENCE, a.clientId(), "k1");
        KeyRef aK2 = new KeyRef(ENV, AUDIENCE, a.clientId(), "k2");
        KeyRef bK1 = new KeyRef(ENV, AUDIENCE, b.clientId(), "k1");
        byte[] rawA1 = new byte[32];
        byte[] rawA2 = new byte[32];
        byte[] rawB1 = new byte[32];
        rng.nextBytes(rawA1);
        rng.nextBytes(rawA2);
        rng.nextBytes(rawB1);

        KeyRecord prevA = new KeyRecord(aK1, "svc:partner-17",
                KeyState.VERIFY_ONLY, t0.minusSeconds(3600),
                t0.plusSeconds(120), rawA1);
        KeyRecord curA = new KeyRecord(aK2, "svc:partner-17",
                KeyState.ACTIVE, t0.minusSeconds(3600),
                t0.plusSeconds(3600), rawA2);
        KeyRecord curB = new KeyRecord(bK1, "svc:partner-42",
                KeyState.ACTIVE, t0.minusSeconds(3600),
                t0.plusSeconds(3600), rawB1);
        Arrays.fill(rawA1, (byte) 0);
        Arrays.fill(rawA2, (byte) 0);
        Arrays.fill(rawB1, (byte) 0);

        KeyDirectory keys = ref ->
                Optional.ofNullable(Map.of(
                        aK1, prevA, aK2, curA, bK1, curB).get(ref));

        // TEST ONLY: no TTL, cross-JVM sharing, failover or durable claim.
        Set<String> seen = ConcurrentHashMap.newKeySet();
        NonceStore nonces = (ref, nonce, ttl) ->
                seen.add(ref.toString() + "|" + nonce);
        RateLimiter quotas = new LocalFixedWindowLimiter();

        Request orderA = new Request(
                "POST", CREATE, HOST, TYPE, "tenant-alpha",
                "order-alpha-001",
                "{\"orderId\":\"A-1\",\"amountMinor\":1000}"
                        .getBytes(StandardCharsets.UTF_8));
        Request orderB = new Request(
                "POST", CREATE, HOST, TYPE, "tenant-beta",
                "order-beta-001",
                "{\"orderId\":\"B-1\",\"amountMinor\":2000}"
                        .getBytes(StandardCharsets.UTF_8));
        Request validationA = new Request(
                "POST", VALIDATE, HOST, TYPE, "tenant-alpha",
                "validate-alpha-001", orderA.rawBody());
        Request forbiddenB = new Request(
                "POST", CREATE, HOST, TYPE, "tenant-alpha",
                "order-not-owned-by-b", orderB.rawBody());

        // Simulate an in-flight old-key request already signed pre-cutover.
        // signFixture intentionally does not enforce client signing state.
        Claims aOld = new Claims(a.clientId(), "k1",
                Long.toString(t0.getEpochSecond()), freshNonce(rng));
        String hOld = signFixture(prevA, orderA, aOld);
        require(verify(orderA, hOld, clock, policies, keys, nonces,
                quotas).decision(), Decision.OK);

        require(verify(orderA, hOld, clock, policies, keys, nonces,
                quotas).decision(), Decision.REPLAY);

        // Same nonce after rotation to k2 remains REPLAY.
        Claims reusedAcrossKeys = new Claims(a.clientId(), "k2",
                aOld.timestamp(), aOld.nonce());
        String crossKey = signFixture(curA, orderA, reusedAcrossKeys);
        require(verify(orderA, crossKey, clock, policies, keys, nonces,
                quotas).decision(), Decision.REPLAY);

        // A and B may both have literal keyId="k1", but different secrets.
        Claims bNew = new Claims(b.clientId(), "k1",
                Long.toString(t0.getEpochSecond()), freshNonce(rng));
        String hB = signFixture(curB, orderB, bNew);
        require(verify(orderB, hB, clock, policies, keys, nonces,
                quotas).decision(), Decision.OK);

        // Tamper A's client claim but retain its MAC; B cannot inherit A.
        Claims aTamperSource = new Claims(a.clientId(), "k1",
                aOld.timestamp(), freshNonce(rng));
        String hA = signFixture(prevA, orderA, aTamperSource);
        String relabeled = hA.replace(
                "client=\"partner-17\"", "client=\"partner-42\"");
        require(verify(orderA, relabeled, clock, policies, keys, nonces,
                quotas).decision(), Decision.AUTH_FAILED);

        // A cannot use a B-only endpoint, even with a valid HMAC.
        Claims notAllowed = new Claims(a.clientId(), "k2",
                aOld.timestamp(), freshNonce(rng));
        String hNotAllowed = signFixture(curA, validationA, notAllowed);
        require(verify(validationA, hNotAllowed, clock, policies,
                keys, nonces, quotas).decision(), Decision.FORBIDDEN);

        // B cannot access tenant-alpha; signature is still valid.
        Claims wrongTenant = new Claims(b.clientId(), "k1",
                bNew.timestamp(), freshNonce(rng));
        String hWrongTenant = signFixture(curB, forbiddenB, wrongTenant);
        require(verify(forbiddenB, hWrongTenant, clock, policies,
                keys, nonces, quotas).decision(), Decision.FORBIDDEN);

        // A's second accepted attempt is signed with current key k2.
        Claims aCurrent = new Claims(a.clientId(), "k2",
                aOld.timestamp(), freshNonce(rng));
        String hACurrent = signFixture(curA, orderA, aCurrent);
        require(verify(orderA, hACurrent, clock, policies, keys, nonces,
                quotas).decision(), Decision.OK);

        // A's third valid attempt exceeds A's per-minute quota, not B's.
        Claims aThird = new Claims(a.clientId(), "k2",
                aOld.timestamp(), freshNonce(rng));
        String hAThird = signFixture(curA, orderA, aThird);
        require(verify(orderA, hAThird, clock, policies, keys, nonces,
                quotas).decision(), Decision.THROTTLED);

        // A accepts only ±30s; B accepts ±300s in this test policy.
        Claims staleA = new Claims(a.clientId(), "k2",
                Long.toString(t0.minusSeconds(60).getEpochSecond()),
                freshNonce(rng));
        String hStaleA = signFixture(curA, orderA, staleA);
        require(verify(orderA, hStaleA, clock, policies, keys, nonces,
                quotas).decision(), Decision.AUTH_FAILED);

        Claims olderB = new Claims(b.clientId(), "k1",
                Long.toString(t0.minusSeconds(60).getEpochSecond()),
                freshNonce(rng));
        String hOlderB = signFixture(curB, orderB, olderB);
        require(verify(orderB, hOlderB, clock, policies, keys, nonces,
                quotas).decision(), Decision.OK);

        // Expired/REVOKED previous key fails even with valid fresh MAC.
        KeyRecord revokedA = new KeyRecord(aK1, "svc:partner-17",
                KeyState.REVOKED, t0.minusSeconds(3600),
                t0.plusSeconds(120), prevA.secret());
        KeyDirectory revokedKeys = ref ->
                Optional.ofNullable(Map.of(
                        aK1, revokedA, aK2, curA, bK1, curB).get(ref));
        Claims revokeProbe = new Claims(a.clientId(), "k1",
                aOld.timestamp(), freshNonce(rng));
        String hRevoke = signFixture(prevA, orderA, revokeProbe);
        require(verify(orderA, hRevoke, clock, policies,
                revokedKeys, nonces, quotas).decision(),
                Decision.AUTH_FAILED);

        // B and A are separate quota and nonce namespaces.
        System.out.println("Multi-client HMAC policies: PASS");
    }
}
```

### 9.2. Interpreting the demo results within scope

- `partner-17` and `partner-42` both have a `keyId="k1"`, yet `KeyDirectory` looks up by **full KeyRef**, keeping K17-k1 and K42-k1 separate.
- `ClientPolicy` holds max skew/body/quota/allowedTargets/allowedTenants from the server registry; it never accepts policy from headers.
- `parseAuthorization` validates one serialization of the profile; **the HTTP adapter must still reject duplicate Authorization occurrences** before passing a String into the parser.
- `canonicalBytes` builds a uniform format for all clients, including the signed tenant header and `clientId`/`keyId`/nonce/timestamp; body SHA-256 uses received bytes.
- `verify` applies the 30/300-second policy windows, checks key state, full 32-byte HMAC via `MessageDigest.isEqual`, and then claims the nonce.
- `NonceStore` in the fixture scopes by **PolicyRef, not by keyId**. A k2 request re-signed with a nonce already claimed under k1 remains a replay.
- `RateLimiter` deducts quota **only after authentication**, so an attacker with random tags cannot drain `partner-17`'s quota through this path.
- `Decision.FORBIDDEN` represents route/tenant policy denial; it is **not proof** that the backend has verified DB resource ownership.
- The code checks input/nonce/tag format, client ID claim tampering, wrong tenant, disallowed route, per-client skew/quota, previous-key revocation, and replay across rotation.
- `signFixture` intentionally simulates a pre-signed request using the previous key; it is **not a production signer**. Real SDKs must not mint new requests using a VERIFY_ONLY key after cutover.

### 9.3. Important limitations of the demo

The demo **does not** replace a production implementation:

1. `ConcurrentHashMap.newKeySet` has no TTL, persistence, or multi-JVM/region sharing; a real shared atomic nonce store is required.
2. `LocalFixedWindowLimiter` is a simple in-memory counter lacking distributed quotas, cleanup, burst control, retry semantics, or DDoS fairness.
3. `Map.of` policy/key registries are **snapshots**, lacking fleet-wide policy/revocation updates or failover consistency.
4. `Request` does not yet come from a real HTTP parser; the gateway must verify raw target, public Host, header cardinality, content framing, and trusted forwarded metadata.
5. The code has no real database authorization (row-level/tenant ownership), idempotency ledger, transaction, or outbox.
6. Test secrets are randomly generated with `SecureRandom`, not production credentials; full KMS/secret injection/rotation/zeroization must be built separately.
7. Public HTTP statuses must not leak client existence, key state, or expected MAC merely because `Decision` exists in the lab.

**Do not** promote `Map.of`/`ConcurrentHashMap` into production configuration by renaming classes; what also needs proving is **atomic distributed state**, key lifecycle, auditing, and E2E protocol agreement.

## 10. Key rotation and multi-client policy lifecycle

One client can hold two key records within a single policy scope:

```text
ClientPolicyRef(production, orders-api, partner-17)
  policyRevision p17-r8
  KeyRef(..., k1): VERIFY_ONLY until 2026-11-28T00:02:00Z
  KeyRef(..., k2): ACTIVE until later deadline

ClientPolicyRef(production, orders-api, partner-42)
  policyRevision p42-r3
  KeyRef(..., k1): ACTIVE, independent material
```

**Do not let A's key rotation alter B's key**, even though both use key ID `k1`. Every new secret must receive a **new key ID within the client scope** and an immutable `KeyRef→secret` mapping.

### Per-client policy during rotation

- Provision secret k2 for the **exact owner/client**, environment, and audience.
- Propagate k2, its state, and matching policy to all verifiers before client cutover.
- Switch the client to sign with k2; move k1 to VERIFY_ONLY with a finite **verifyUntil**.
- Do **not add keyId** to the nonce namespace so replay domains never reset on k1→k2.
- Quotas and idempotency keyed by authenticated client/principal/tenant **do not reset** when key ID changes.
- Once k1 is REVOKED/expired, reject via **server clock/policy state** even if the HMAC is mathematically valid.
- If client A suffers a K1 leak, revoke **A's K1** without inadvertently disabling client B's distinct `keyId=k1` credential.
- Never auto-fall back K2→K1 after a 401 error; roll back only through an approved workflow if the old key was never compromised/revoked.

### Should policy revision be signed in the canonical string?

This lesson signs/embeds the **protocol profile version** `hmac-multi-client-v1` in the canonical string while keeping **runtime policy revision** `p17-r8` off the wire. As a result, **changing quotas, skew windows, or tenant entitlements** does not force client SDKs to re-sign against a new revision, though policy effective times must be communicated and monitored.

If business requires clients to sign a **specific contract version** (e.g., the signed field set changes), design a separate protocol version, issuer-controlled allowlist, and clear migration path. Never conflate “policy revision” with “cryptographic contract version” or allow an `X-Policy-Revision: old` header to turn off new rules.

## 11. Policy registry, caching, invalidation, and multi-region

A per-client policy is trustworthy only if verifiers observe the **same decision** or an acceptably safe consistency level.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client partner-17
    participant G as Gateway
    participant A as Verifier A
    participant B as Verifier B
    participant P as Policy registry
    participant K as Scoped key directory
    participant N as Shared nonce store
    P-->>A: policy revision p17-r8
    P-->>B: old policy p17-r7 (cache stale)
    C->>G: Signed request (client=partner-17)
    G->>A: Route to A
    A->>K: Lookup keyRef and lifecycle
    K-->>A: Allowed key
    A->>A: Check HMAC then policy p17-r8
    A->>N: Atomic nonce claim if MAC valid
    N-->>A: Fresh
    A-->>G: Enforce stricter policy
    C->>G: Another signed request, new nonce
    G->>B: Route to B
    B->>K: Lookup same keyRef
    K-->>B: Allowed key
    B->>B: Risk: p17-r7 may allow disallowed route
    Note over A,B: Need version barrier, cache TTL, invalidation or quarantine
```

### Changes requiring strong consistency

| Change type | Risk of stale cache | Operational policy |
| --- | --- | --- |
| Revoke client/credential | Replica still authenticates barred requests | Push invalidation, revocation barrier, fail closed |
| Narrow allowed tenants/routes | Replica grants out-of-scope access | Versioned policy, readiness gating/quarantine |
| Lower maxBodyBytes/quota | One node enforces older higher limits | Bounded cache age, central enforcement if needed |
| Shorten timestamp window | Node retains wider old W | Synchronized rollout, nonce TTL no lower than bound |
| Widen timestamp window | Old replay entries may already be evicted | TTL by global max window or staged migration |
| Provision new key | A replica lacks the key | Roll out verifiers before client signers |
| Rotate key ACTIVE→VERIFY_ONLY | A signer/verifier holds stale state | Hard deadline, per-key traffic metrics |
| Restore policy backup | Previously revoked rules return | Monotonic policy generation/tombstones |

### Never trust policy version from the client

A parameter like `?policyVersion=1` or `X-Policy-Version: old` must never cause a verifier to choose a weaker snapshot. Versioning may appear in a signed protocol as a **server-allowlisted, anti-downgrade negotiation mechanism**, never letting a client pick arbitrary privileges.

### Unknown policy: fail closed

If a key exists yet `ClientPolicy` is missing, never use “default allow all”; if the registry times out or revocation state cannot be confirmed, sensitive requests should fail closed/quarantine per threat model. **A tight default policy** might serve some prefilter denials, yet must never become a path accepting authenticated operations when owner/scope mappings are missing.

## 12. Proxy/gateway and canonicalization: policy must evaluate the same request

| Scenario | Multi-client consequence | Mitigation |
| --- | --- | --- |
| Gateway strips Authorization | Client/key ID and tag lost | Reject, fix forwarding, or verify at edge |
| Two Authorization headers | One layer picks client A, another picks B | Reject duplicates at ingress |
| Duplicate `client`/`keyid` auth-param | Key/policy lookup disagrees | Strict parser, reject case-insensitive duplicates |
| Two `X-Tenant-Id` headers | Verifier signs tenant A, backend uses B | Reject duplicates, use one trusted snapshot |
| Client sends `X-Authenticated-Principal` | Policy/identity bypass | Strip/overwrite; trust only server-generated context |
| Client sends `X-Environment` | Cross-env policy/key confusion | Env/audience from server config |
| Proxy public Host → internal Host | Canonical Host mismatch, audience confusion | Trusted public Host, verify before rewrite |
| HTTP/2 `:authority` ≠ Host | Gateway routes differently from verifier | Reject ambiguity per ingress policy |
| Path/query rewrite | Policy allowlist checks A while handler executes B | Bind raw target and route semantics |
| JSON body re-serialization | HMAC digest differs, fingerprint mismatch | Hash exact raw bytes; never mutate after signing |
| Compression/content encoding | Signed raw representation differs from handler view | Contract pins signed bytes, rejects unsupported encodings |
| Client SDK retries with old nonce | Replay gate rejects | Re-sign every attempt, keep Idempotency-Key |
| Proxy auto-retries POST | Can cause duplicate business effects | Backend idempotency + nonce contract |
| Cross-origin redirect | Client A credential forwarded to wrong host | Never forward Authorization to another origin |
| Load balancer picks stale replica | Allowed policy/quota/credential differs | Central controls, invalidation, readiness |
| Local quota at each replica | Client gets quota × replica count | Shared quota store / consistent sharding |

### Never pick policy from an unverified Host

A particular hazard: a service uses Internet-supplied `Host` or `X-Forwarded-Host` to select `audience` and then picks a different key/policy. The canonical HMAC might match the forged host while traffic is routed by the backend to another service. Define the **trust boundary of public authority and audience**, validate routing consistently, and never share secrets across services.

## 13. Idempotency and quotas across multiple clients

Idempotency differs from replay prevention. An order-creation POST may succeed on the backend while the response is lost. The client retries with a fresh timestamp, nonce, and HMAC:

```text
partner-17, logical operation: create-order-A-1
  Idempotency-Key = stable-operation-I
  body = same signed bytes

Attempt 1: keyid=k1, nonce=N1, ts=T1, sig=HMAC(K1,M1)
Attempt 2: keyid=k2, nonce=N2, ts=T2, sig=HMAC(K2,M2)
```

Attempt 2 may be **valid for HMAC/nonce** yet **must not create a second order**. The ledger must scope by authenticated principal/tenant/operation/`Idempotency-Key` and compare the business-field fingerprint. `keyId`, timestamp, nonce, and signature **must not** turn a logical retry into a new operation.

### Different client IDs using the same Idempotency-Key?

`partner-17` and `partner-42` might both send `Idempotency-Key: order-001`. If the ledger uses **only the key string**, client A could trigger a conflict for client B or, worse, receive B's result.

Example scope:

```text
IdempotencyRef = (
  environment,
  audience,
  authenticatedPrincipal,
  authorizedTenant,
  operation,
  idempotencyKey
)
```

The fingerprint binds method, target, tenant, signed business parameters, and raw body/semantic payload per contract. Never let a client pick an authenticated principal via an arbitrary header.

### Quotas and idempotent retries

If a retry of the same operation is served from an idempotency cache, the API may **charge quota per HTTP attempt** or **charge quota only on business executions**. Either is valid if the contract is published and applied atomically; never accidentally deduct an “order creation fee” twice merely because quota ran before the cache.

The Java example counts **signed HTTP attempts that passed authn+replay+policy allowlist**, not actual orders created. **Do not** adopt that demo model as a billing policy.

## 14. Observability, data safety, and error responses

Per-client policies can generate many labels. Observability must avoid leaking secrets/key directories or creating uncontrolled high-cardinality metrics.

| Metric/log category | Why useful | Caution |
|---|---|---|
| `auth_header_malformed` | Parser/scheme mismatch | Never log full Authorization |
| `policy_not_found` | Client not provisioned or wrong env/audience | Public response must not reveal client existence |
| `key_state_rejected` | Credential expired/revoked/inactive | Inspect rotation |
| `hmac_mismatch` | Wrong secret/canonical/proxy tampering | Never log expected HMAC bytes/secret |
| `timestamp_outside_client_window` | SDK clock drift or unsuitable claim | Use trusted policy version |
| `nonce_replay_rejected` | Replay or retry without re-signing | Shared nonce store health |
| `rate_limited_by_verified_client` | Client quota exceeded | Never let unauth callers drain quota |
| `route_or_tenant_forbidden` | Authn passes, client policy denies | Needs backend authz audit |
| `policy_cache_staleness` | Replica uses older revision | Gating/routing/invalidation |
| `key_rotation_old_key_traffic` | Client has not switched signing | Track hard deadline |
| `idempotency_duplicate` | Legitimate logical retry | Do not conflate with HMAC replay |

### Suggested error mapping

| Result | Reference HTTP status | Note |
|---|---|---|
| Missing/malformed credential, unknown client/key, bad HMAC, invalid timestamp/key state | `401 Unauthorized` | Appropriate `WWW-Authenticate`; generic public error to avoid enumeration |
| Authenticated yet barred from tenant/route/resource | `403 Forbidden` | Do not leak existence of private resources |
| Authenticated, replay nonce already claimed | `401` or contract-specific code | May hide public details; prevent side effects |
| Valid yet over quota | `429 Too Many Requests` | Clear `Retry-After` policy; new HTTP retry must re-sign |
| Same Idempotency-Key with different fingerprint | `409 Conflict` | Do not re-run business logic |
| Shared policy/nonce store unavailable | `503` or appropriate error, **fail closed** | Never skip authentication for availability |

**Never expose the demo's `Result.decision()` directly as a public message**, because distinguishing key existence/revocation/expiry can become an oracle. Unify the external error surface across branches.

### Protecting PII and credentials

Never log shared secrets, KMS tokens, full Authorization headers, raw customer bodies, or expected signatures. Key IDs are typically non-secret, yet can reveal partner relationships or key versions; use hashed labels or pseudonymous identifiers and RBAC on logs when needed.

## 15. Per-client policy test matrix

| Case | Input / action | Expected |
|---|---|---|
| A valid | HMAC K17-k2, tenant-alpha, orders, fresh nonce | Authn passes, eligible for authz |
| B valid | HMAC K42-k1, tenant-beta, orders | Authn passes |
| Same keyId across clients | A/B both have `keyid=k1` with different secrets | Lookup matches exact owner, no key mix-up |
| A changes client claim to B | Keep K17 tag, swap `client` | HMAC mismatch |
| A uses B's keyId | Claim client A with keyId existing only on B | Scoped lookup rejects |
| Wrong environment | Sandbox credential used in production | Reject |
| Wrong audience | Orders credential used on another API | Reject |
| Unknown policy | Key record exists yet policy missing | Fail closed |
| Unknown key | Policy exists yet key missing | Reject, no fallback |
| Policy downgrade header | Client adds `skipNonce=true` | Syntax reject / no effect |
| Algorithm downgrade | Client requests `alg=none` or SHA-1 | Protocol reject |
| A stale timestamp 60s | A W=30, mathematically valid tag | Reject |
| B timestamp 60s old | B W=300, fresh nonce | Acceptable |
| Timestamp off by one | `t=now±W±1` | Exact boundary pass/fail per profile |
| Timestamp missing/millis | Violates epoch seconds grammar | Reject |
| A 4097-byte body | A max 4096 | Reject even if global max is larger |
| B 4097-byte body | B max 16384 | Passes if other checks valid |
| B oversize global | Body 16385+ bytes | Ingress/global reject |
| A uses validation endpoint | A allowlist covers orders only | 403 after valid HMAC/nonce |
| B uses validation endpoint | B allowlist includes validate | Proceeds |
| A requests tenant-beta | Signed tenant B yet principal A | 403 |
| B requests tenant-alpha | Signed tenant A yet principal B | 403 |
| Right tenant, wrong resource owner | Body order belongs to another tenant | Backend row-level authorization denies |
| A quota 3rd valid attempt | A max 2/min | 429; B unaffected |
| B quota under limit | A throttled while B still has budget | B still passes |
| Spoof unverified client A | Random tag with `client=A` | Does not deduct A's quota |
| Two replicas quota | One client hits two nodes | Shared limiter preserves global budget |
| Replay same HTTP request | Same nonce/tag | Atomic nonce claim rejects |
| A/B identical random nonce | Same nonce text, two verified clients | Client-separated namespace |
| A k1 to k2 same nonce | Different tags yet same nonce | Cross-version replay rejected |
| Nonce TTL too short when W grows | W raised from 30 to 300 in lifecycle | Test catches replay; retention uses global bound |
| Nonce store outage | Claim outcome unknown | Fail closed |
| k1 verify-only | Old signing within window/deadline | Verifiable, no new signing per policy |
| k1 expired/revoked | Valid MAC yet disallowed key state | Reject |
| Stale policy cache | One replica retains old tenant entitlement | Quarantine/invalidation/consistency |
| Signature key ID tampered | Swap k1→k2 keeping old tag | MAC mismatch, no try-all |
| Duplicate Authorization | Two occurrences | Ingress reject |
| Duplicate tenant header | `X-Tenant-Id` twice | Parse reject |
| Host rewrite | Public/internal Host mismatch | Reject/canonical mismatch |
| Path rewrite | Signed target differs from executed route | Reject |
| JSON body re-serialization | Raw bytes digest changes | MAC reject |
| Cross-origin redirect | Authorization forwarded to another host | Never forward credential |
| Idempotent retry same client | New nonce, new keyId, stable Idempotency-Key | No duplicate order created |
| Same Idempotency-Key across A/B | Identical string I, different principals | Ledgers do not collide |
| Valid authn, revoked role | Principal loses resource rights | Deny even while HMAC stays valid |
| KMS outage | Trusted key material/state unavailable | Fail closed |
| Multi-region split-brain | Quota/nonce/policy diverge across regions | Test consistency and fail-safe stop serving |

### Tests requiring proper cause isolation

When testing **quotas**, each attempt must have a **fresh nonce, valid HMAC, valid timestamp, and permitted route/tenant**. Reusing a nonce causes rejection before the limiter and proves nothing about quotas.

When testing **client skew policy**, keep the same server `Clock.fixed` and vary signed timestamps; if client A tests W=30 with a revoked key, `AUTH_FAILED` proves nothing about time-window policy.

When testing **tenant denial**, sign the claimed tenant with a real authenticated principal; with a bad tag, you cannot conclude authorization worked.

When testing **multi-replica quotas/nonces**, two threads in one JVM are insufficient: send traffic across at least two instances plus failover/partition paths.

### Four testing layers

1. **Unit:** parser, canonical bytes, `ClientPolicy` validation, scoped lookup, HMAC/tags, skew/quota boundaries, key rotation.
2. **Integration:** key/policy registries, secret manager, distributed nonce store, shared rate limiter, idempotency ledger, policy revision updates.
3. **E2E:** client signs → proxy/gateway → verifier → backend; verifies signed headers/target/body, client/tenant mapping, and resource authorization.
4. **Chaos:** policy store unavailable, clock drift, stale cache after revocation, Redis/SQL failover, multi-region split-brain, request retry on lost response.

## 16. Hands-on assignment: building multi-client policies for Orders API

An API serves `partner-17` and `partner-42` behind a gateway and three Java verifier replicas. Clients sign HMAC-SHA256 using **independent shared secrets**. `partner-17` is rotating k1→k2; `partner-42` still uses k1 (matching only the key ID string). The system includes timestamp/nonce anti-replay, a multi-tenant database, per-client rate limits, and `POST /v1/orders`.

**Implementation requirements:**

1. **Define two namespaces:** `ClientPolicyRef(env,aud,clientId)` and `KeyRef(env,aud,clientId,keyId)`. Prove matching key ID strings across two clients do not share secrets.
2. **Design policies:** A W=30s, 4 KiB body, 2/min, tenant-alpha/orders only; B W=300s, 16 KiB body, 4/min, tenant-beta/orders/validate. Load policies from a versioned trusted registry.
3. **Design a common HMAC contract:** method, raw target, trusted Host, Content-Type, signed X-Tenant-Id, Idempotency-Key, env/audience, client/key ID, timestamp/nonce, raw body SHA-256, LF/UTF-8, Base64URL.
4. **Write Java parser/verifier:** strict HMAC-V1 Authorization, exact scoped lookup, HMAC-SHA256, `MessageDigest.isEqual`, key lifecycle, no fallback on tag mismatch.
5. **Check freshness:** use one server-clock snapshot and W from the candidate policy **strictly as a pre-MAC check**, never authenticating the caller by claimed ID. Test A 60s old rejects / B 60s old passes.
6. **Nonce store:** claim after HMAC, scoped by authenticated client without keyId; global TTL ≥ 2×max W+margin and shared/atomic across replicas.
7. **Authorization:** check tenant/route allowlists and backend resource owner; mutating signed X-Tenant-Id without re-signing must fail.
8. **Quota:** deduct budget from the verified client, not unverified claims; test that an attacker sending random tags with `client=A` never drains A's quota.
9. **Key rotation:** K17-k1 verify-only, K17-k2 active, K42-k1 independently active; reject revoked/expired keys and nonce reuse across K17-k1/k2.
10. **Policy hot reload:** raise A's W, narrow B's allowed tenants, revoke A's key; test stale caches and version barriers across three verifier nodes.
11. **Proxy/gateway:** duplicate Authorization/tenant headers, Host/`:authority`, path/query rewrites, body re-serialization, cross-origin redirects, unauthenticated identity headers.
12. **Idempotency:** client retries the same operation with a new key and fresh nonce while keeping Idempotency-Key; identical key strings across A/B never share ledger entries.
13. **E2E & chaos:** run two regions with network partitions, rate-limiter store outages, nonce store failovers, and unavailable key/policy registries; **never commit business side effects when authentication/replay is incomplete**.

**Completion criteria:** demonstrate an end-to-end chain **trusted env/audience + scoped client/key policy lookup → signed server canonical request → HMAC verified → nonce claim → authenticated principal → per-client authorization/quota → scoped idempotency/business transaction**; there must be no path where a client claims to be B to receive B's policy/quota/tenant entitlement without B's secret, and A's rotation never disrupts or alters B's permissions.

---

## Key Takeaways

In the **Multi-client** chapter of `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`, **Per-client policy** means applying a **trusted per-client policy** bound to `(environment,audience,clientId)`, alongside a **key registry additionally scoped by keyId**, while keeping **a single HMAC/canonical request contract that cannot be arbitrarily downgraded**. `clientId` and `keyId` in HTTP are merely **untrusted lookup claims**; you must compare the **exact HMAC-SHA256 tag using the KeyRef's secret** and atomically claim the nonce before establishing a principal. Only then can you apply allowed routes/tenants, rate limits, idempotency, and backend authorization. Across multi-replica deployments, **revocation caching, policy revisions, shared nonce/quota stores, proxy/gateway canonicalization, and key rotation** determine whether policies are truly enforced uniformly.

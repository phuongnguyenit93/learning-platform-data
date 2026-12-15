# Per-Tenant Secrets in Multi-Tenant HMAC Request Authentication Systems

## Learning Objectives

After completing this lesson, you will be able to:

- Explain **per-tenant secret** as a model that isolates HMAC shared secrets along **tenant boundaries**, rather than sharing one key across all customers on shared infrastructure.
- Clearly distinguish **tenant**, **client**, **principal**, **key ID**, **secret material**, **resource owner**, and **audience**; recognize scenarios with multiple clients per tenant and a single integration authorized to serve multiple tenants.
- Design key records identified by **`(environment, audience, tenantId, clientId, keyId)`** and prevent key confusion when two tenants share the same `clientId` or `keyId` strings.
- Explain why `X-Tenant-Id` in a request is **untrusted before HMAC**, yet can still serve as a bounded **candidate lookup hint**; trust the tenant bound to the key record only **after the HMAC matches**.
- Include the **tenant ID** in the signed canonical request alongside method, raw URI, public Host, headers, body SHA-256, client/key ID, timestamp, and nonce to prevent attackers from modifying the tenant in transit.
- Write a Java 17 example using JCA `Mac`, `SecretKeySpec`, `MessageDigest.isEqual`, a tenant-scoped key directory, a policy registry, and a nonce store; test cross-tenant tampering, same-ID collision, key rotation, and replay.
- Choose a **nonce namespace** and **idempotency scope** that include the tenant, without splitting the nonce namespace by key version when rotating keys within the same tenant/client.
- Identify where to enforce **per-tenant authorization and resource ownership**, even when the HMAC credential is valid; recognize risks of **confused deputy**, proxy/gateway rewrites, stale caches, over-privileged secret injection, and multi-region failover.

**Module scope:** Chapter **Multi-tenant**, direct topic **Per-tenant secret**, belonging to `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`. The module teaches how to design HTTP request authentication using **HMAC with a shared secret and a canonical request** covering method, URI, headers, or body per the signing contract; learners practice verifying signatures, preventing replay with timestamps/nonces, managing key rotation, testing proxies/gateways, and distinguishing authentication from authorization.

> The names `HMAC-V1`, `hmac-tenant-secret-v1`, `X-Tenant-Id`, API paths, and numeric limits below form an **illustrative self-defined contract**, not a universal HMAC authentication standard for all APIs. All signing/verifying parties must agree on the exact wire format, canonical request bytes, and tenant ownership rules before use.

## 1. Why Does a Multi-Tenant Model Need Separate Secrets?

An `orders-api` serves multiple enterprises sharing a single deployment and a logically partitioned database. Each tenant sends requests from integration partners, with every request signed using HMAC-SHA256.

Suppose:

```text
                       Shared infrastructure
Tenant "tenant-alpha" ─┐
  Client "integrator-7" ├──> API Gateway ──> HMAC Verifier ──> Orders Service
  Secret K_alpha       │                           │                 │
                       │                           │                 └─ DB row tenant_id
Tenant "tenant-beta"  ─┤                           │
  Client "integrator-7" ┘                           └─ Tenant-scoped key directory
  Secret K_beta
```

Both tenants share an integration client name `integrator-7` and both use `keyId="k1"`, yet **`K_alpha` and `K_beta` must be two independent secret materials** per the profile.

If the system uses **a single global secret** for all tenants, when tenant alpha leaks its key, an attacker can forge a valid HMAC for a payload bearing tenant beta's name **if the server relies on that same key**. Merely adding `tenantId` to the signed message **cannot rescue** a shared-key model: anyone who knows the global secret can sign any tenant ID value.

### Two Independent Goals

1. **Cryptographic isolation:** tenant A's key cannot produce a valid signature against tenant B's key record.
2. **Authorization isolation:** even when a request has a valid signature for tenant B, the backend must still verify that the principal has permission on the **exact order/resource/operation**, rather than merely seeing the string tenant B in a header.

**HMAC authentication proves the ability to use the corresponding secret**, not ownership of database resources or role permissions. Per-tenant secrets **reduce blast radius**, rather than replacing authorization.

## 2. Tenant, Client, Principal, and Secret: Six Distinct Concepts

| Concept | Example | Nature | When Is It Trusted? |
|---|---|---|---|
| **Tenant ID** | `tenant-alpha` | Organizational/data partition with policies | Header is initially only a claim; only after HMAC + binding does it produce a verified tenant context |
| **Client ID** | `integrator-7` | Identifier of an integration program within a tenant | Initially a lookup hint; bound to the key record after HMAC |
| **Key ID** | `k1` | Key version within a namespace | Used only to locate a candidate before HMAC |
| **Secret material** | 32 raw random bytes | Confidential shared HMAC key | Accessible only to trusted signers/verifiers/KMS |
| **Authenticated principal** | `svc:alpha:integrator7` | Trusted identity derived from the verified key record | After valid MAC and replay gate |
| **Resource owner** | `orders.tenant_id = tenant-alpha` | Tenant that actually owns the DB record | Source of truth is the data/access layer, not headers |

One application may act as **a client for multiple tenants**, but only when the issuer **proactively provisions an appropriate credential for each tenant**. If the same global principal is permitted across multiple tenants, an auditable **delegation/entitlement** model is required—never infer it from the caller typing `X-Tenant-Id: tenant-beta`.

### Do Not Equate Tenant with Client

- **One tenant, multiple clients:** tenant alpha has `web-portal`, `batch-worker`, and `external-partner`. Ideally each client has its own key record/secret so individual callers can be revoked and audited; "one secret for the entire tenant" makes it hard to tell who signed.
- **One client, multiple tenants:** `integrator-7` serves alpha and beta. Each client–tenant relationship can be issued its own secret, with a separate principal or delegation policy. Never reuse `K_alpha` by default to sign beta's requests.
- **One tenant, multiple key versions:** during rotation, alpha has `k1` verify-only and `k2` active; still the same tenant, but **two different secrets**.

**Lab decision:** use **a separate secret per `(tenantId, clientId, keyId)` within a fixed environment/audience**. This provides per-tenant isolation with fine-grained revocation down to each client. Other models may be valid, provided they demonstrate equivalent isolation boundaries.

## 3. Designing `TenantKeyRef` and the Policy Registry

Do not look up keys by `keyId` alone. The namespace for this lesson:

```text
TenantKeyRef = (
    environment,
    audience,
    tenantId,
    clientId,
    keyId
)

TenantPolicyRef = (
    environment,
    audience,
    tenantId
)
```

Example of three records:

```text
(production, orders-api, tenant-alpha, integrator-7, k1)
    -> K_alpha_k1  // VERIFY_ONLY, finite expiration

(production, orders-api, tenant-alpha, integrator-7, k2)
    -> K_alpha_k2  // ACTIVE, new secret

(production, orders-api, tenant-beta, integrator-7, k1)
    -> K_beta_k1   // ACTIVE, secret DIFFERENT from K_alpha_k1
```

**Correct scope:** tenant alpha has `k1` and tenant beta also has `k1`, yet `K_alpha_k1 != K_beta_k1`. Never build a `Map<keyId, secret>` or a table with a unique constraint solely on `key_id` when IDs are not globally unique.

### A Source-of-Truth Data Structure

```yaml
# Policy description; does NOT contain the actual HMAC secret.
environment: production
audience: orders-api
tenantId: tenant-alpha
policyRevision: alpha-r12
enabled: true
maxClockSkewSeconds: 30
maxRawBodyBytes: 4096
allowedPrincipals:
  - "svc:alpha:integrator7"
keyReferences:
  - clientId: integrator-7
    keyId: k1
    state: VERIFY_ONLY
  - clientId: integrator-7
    keyId: k2
    state: ACTIVE
```

Secret bytes are stored separately in a **secret manager/KMS/HSM or mounted secret** with matching ACLs. Each key record contains an immutable `TenantKeyRef`, principal/owner, lifecycle state, effective interval, verify deadline, and secret reference.

### Untrusted Lookup Must Not Become Authorization

Before MAC verification, both `tenantId` and `clientId` are caller-supplied. They may be used to **look up a candidate record in a pre-provisioned registry**, provided that:

1. Field grammar and lengths are constrained.
2. `environment`/`audience` are established by the **server**.
3. `tenantId`/`keyId` are never used to construct arbitrary KMS secret paths, file paths, SQL strings, or tenant roles.
4. Candidate lookup triggers no side effects, grants, or quota deductions for the claimed tenant.
5. After lookup, **the HMAC must cover the exact claimed tenant ID**, and the verifier must bind the identity to the selected record's owner.
6. The backend still checks permissions on the actual resource.

Thus, a request carrying `tenant-beta` cannot be authenticated with alpha's key. This is **claim-based lookup to select a verification check**, not trusting the claim as identity.

## 4. One Global Secret, One Secret/Tenant, or One Secret/(Client, Tenant)?

Three options to weigh:

| Design | Exposure Scope If One Secret Is Compromised | Traceability & Revocation | Assessment |
|---|---|---|---|
| **Global shared HMAC secret** | Can affect every tenant using that key | Very hard to revoke individually | Avoid in multi-tenant APIs |
| **One separate secret/tenant** | Isolated across tenants if properly controlled | All clients in a tenant share the secret; hard to distinguish callers | Better than global, but lacks intra-tenant granularity |
| **Separate secret/(tenant, client, key version)** | Confined mainly to the compromised tenant + client | Audit/revoke down to each integration; independent rotation | **Pattern used in this lesson** |
| **Non-exportable per-tenant/client key in HSM/KMS** | May limit plaintext export, subject to access policy | Provider-managed key versioning/revocation/auditing | Suitable if provider supports matching MAC/sign/verify contract |

Do not try to solve tenant separation with a simple prefix:

```java
// WRONG if tenantId is just a prefix while every tenant shares master K:
String keyId = tenantId + ":k1";
byte[] sharedKey = globalHmacSecret;
```

Signing the tenant string with **the same `K`** only differentiates messages; **it provides no cryptographic key isolation** if every tenant is issued `K`. A per-tenant KDF model from a master key can derive genuinely distinct subkeys **if properly designed** (domain separation, master secret never given to tenants, lifecycle), but requires its own threat model: master compromise affects all tenants, and rotation/revocation are complex. This lab selects **independent random keys** rather than rolling a custom KDF.

## 5. HTTP Contract: The Tenant ID Must Be HMAC-Signed

Each client sends strictly **one** `Authorization` header containing `client` and `keyid`; the tenant sits in a separate `X-Tenant-Id` header. The contract strictly defines cardinality and representation for all fields.

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Tenant-Id: tenant-alpha
Idempotency-Key: create-alpha-001
Authorization: HMAC-V1 client="integrator-7", keyid="k2", ts="<epoch-seconds>", nonce="<22-char-base64url>", sig="<43-char-base64url>"

{"orderId":"A-42","amountMinor":120000,"currency":"VND"}
```

Strings `<...>` are **placeholders**, not test vectors with valid signatures. Body bytes must be agreed upon—in this example, **UTF-8 with no trailing newline**.

### Canonical Text of `hmac-tenant-secret-v1`

```text
hmac-tenant-secret-v1
POST
/v1/orders
host:api.example.test
content-type:application/json
x-tenant-id:tenant-alpha
idempotency-key:create-alpha-001
environment:production
audience:orders-api
auth-scheme:hmac-v1
client:integrator-7
keyid:k2
ts:<epoch-seconds>
nonce:<22-char-base64url>
body-sha256:<base64url-sha256-of-exact-raw-body>
```

**Byte-level agreement:**

- Join lines with a single byte **LF 0x0A**, **with no trailing LF**; encode UTF-8 without BOM.
- Field labels are fixed lowercase; **`tenantId`/`clientId`/`keyId` values are case-sensitive**, never silently lowercased or trimmed outside the grammar.
- `POST`, raw request-target `/v1/orders`, public Host, Content-Type, `X-Tenant-Id`, and Idempotency-Key come from a **trusted HTTP snapshot**.
- `environment` and `audience` are trusted server configuration/route values provisioned alongside the protocol; callers cannot override them via `X-Environment`.
- `body-sha256` is computed **over the exact raw body bytes** passed by the HTTP adapter to the business handler after framing; do not parse JSON and re-serialize before hashing.
- `client`/`keyid`/`ts`/`nonce` from `Authorization` are strictly parsed; both `keyId` and tenant ID appear in the signed data.
- `sig` **is not in the canonical text**, as it is the HMAC tag being computed.
- HMAC-SHA256 outputs **32 raw bytes** → unpadded Base64URL **43 characters**. 16-byte CSPRNG nonce → unpadded Base64URL **22 characters**.

Formula:

```text
digest = SHA256(exactRawBodyBytes)
M = UTF8(joinWithLF(fixedCanonicalLines))
tag = HMAC-SHA256(secretForExactTenantKeyRef, M)
sig = Base64URL_NoPadding(tag)
```

### Why Sign `X-Tenant-Id` If the Key Is Already Looked Up by Tenant?

The two bindings reinforce each other:

1. Looking up the exact `TenantKeyRef` determines **which secret** is used to verify.
2. Canonical text signing `x-tenant-id:...` establishes **which tenant the request actually asks for**.

If an attacker changes `X-Tenant-Id: tenant-alpha` to `tenant-beta` while keeping the old signature, the server looks up beta's key and builds a different canonical string; the tag will not match. If the attacker knows beta's key and re-signs, that is a **different credential**; it still must pass authorization and permissions on beta's resources.

**Critical error:** the server verifies the MAC with alpha's key, yet the backend processes beta's resource taken from another field that is unsigned or outside the authenticated context. This is a form of **cross-tenant confused-deputy**.

## 6. Parsing the Tenant Header and `Authorization` Must Be Unambiguous

In HTTP, header names are case-insensitive; however, **tenant ID values** in this profile are case-sensitive. `tenant-alpha` and `TENANT-ALPHA` are not equivalent unless the issuer explicitly defines normalization across provisioning, signing, and lookup.

### Profile Parser Rules

| Field | Grammar / Validation |
|---|---|
| `Authorization` | **Exactly one header occurrence**, never merge two values |
| Authentication scheme | `HMAC-V1`; scheme name case-insensitive, fixed version |
| Auth-param | `client,keyid,ts,nonce,sig` exactly once per name; name case-insensitive, value case-sensitive |
| Order/quoted syntax | Profile fixes 5 quoted params, comma + single space; no escaped quotes |
| `X-Tenant-Id` | **Exactly one header occurrence**, ASCII `[A-Za-z0-9][A-Za-z0-9._-]{0,63}` |
| `Idempotency-Key` | **Exactly one header occurrence**, ASCII allowlist and length |
| `Host`/`:authority` | Public authority verified at trusted ingress; reject conflicts |
| `Content-Type` | `application/json` per profile, no duplicates or ambiguous normalization |
| `nonce` | Unpadded Base64URL 22 chars, decodes to **16 raw bytes**, canonical round-trip |
| `sig` | Unpadded Base64URL 43 chars, decodes to **32 raw bytes**, canonical round-trip |
| `ts` | Decimal Unix epoch seconds, strict format, signed, time window per policy |

Do not carelessly use `String.split(",")` to parse general HTTP auth-params. The Java code uses a **strict full-match** for **a constrained serialization**; it does not claim all valid HTTP authentication representations follow this order.

### Inputs to Reject

```http
# Duplicate tenant headers, which gateway/backend might pick differently:
X-Tenant-Id: tenant-alpha
X-Tenant-Id: tenant-beta

# Cannot arbitrarily select tenant from query:
POST /v1/orders?tenant=tenant-beta HTTP/1.1

# Duplicate auth-param or extra fields altering policy:
Authorization: HMAC-V1 client="integrator-7", keyid="k1", KEYID="k2", ...

# Client attempting to dictate a secret source:
X-Secret-Path: /run/secrets/tenant-beta.key

# Client attempting to self-assert verified identity:
X-Authenticated-Tenant: tenant-beta
```

These are **intentionally incomplete** examples for negative testing scenarios, not valid HTTP requests. Never accept `X-Secret-Path`, `X-Authenticated-Tenant`, or `X-Verified-Principal` from the Internet to decide keys or permissions.

## 7. Safe Processing Order for Tenant Authentication

```mermaid
sequenceDiagram
    autonumber
    participant C as Tenant-scoped client
    participant G as Trusted gateway
    participant V as HMAC verifier
    participant P as Tenant policy/key registry
    participant N as Shared nonce store
    participant B as Orders backend / database
    C->>C: Select tenant-alpha + keyId k2 credential
    C->>C: Generate timestamp/nonce, sign including X-Tenant-Id
    C->>G: HTTPS POST + tenant header + HMAC-V1 Authorization
    G->>G: Reject duplicate headers / ambiguous authority / oversized body
    G->>V: Validated trusted HTTP snapshot
    V->>V: Parse claims and tenant ID as lookup hints
    V->>P: Lookup(env,audience,tenantId,clientId,keyId)
    P-->>V: Tenant policy + exact key record + lifecycle
    V->>V: Check key state & timestamp window using server clock
    V->>V: Rebuild canonical bytes from incoming request
    V->>V: HMAC-SHA256 with exactly the tenant-scoped secret
    alt Bad MAC/key state/format
        V-->>G: Authentication failed
        G-->>C: Generic error
    else Correct MAC and key policy
        V->>N: Atomic claim(env,audience,tenant,client,nonce,TTL)
        alt Nonce already used or store unavailable
            N-->>V: Replay / unavailable
            V-->>G: Reject, no side effect
        else Fresh nonce
            N-->>V: Claimed
            V->>B: Verified principal + verified tenant context
            B->>B: Check resource owner tenant_id and operation permissions
            B->>B: Tenant-scoped idempotency + transaction
            B-->>G: Authorized outcome
            G-->>C: Response
        end
    end
```

### Trust Boundaries at Each Stage

**Before MAC:**

- `tenantId`, `clientId`, and `keyId` are **candidate lookup inputs**, not an authenticated principal.
- Only `environment`/`audience` from the trusted server context may be used.
- Grammar, global body/URL/header limits, and **filtering against candidate tenant policies** may be enforced, without letting the caller gain privileges or consume another tenant's quota.
- The secret is looked up from a pre-provisioned key registry/KMS, **never** taken from the request.

**After valid MAC:**

- The key record is now HMAC-bound to the tenant/client/key ID, and only now is the record's principal considered authenticated.
- The shared atomic nonce claim must succeed; otherwise no side effects run.
- Only now should the backend handle **verifiedTenantId** together with the principal and enforce resource ownership.
- Idempotency/authorization relies on server-issued context over a protected internal hop; never trust a caller's `X-Verified-Tenant` header.

### Key Question: Can a Verified Tenant Be Created Solely from HMAC?

You can **verify the credential–tenant relationship** from an issuer-managed key record, but that conclusion means only:

> "This request was signed by a party authorized to use the key record provisioned for tenant alpha / client integrator-7."

It does **not** automatically mean "the principal is allowed to read all of tenant alpha's orders, edit prices, change owners, or access sub-tenants." That is **authorization**, which must be checked separately.

## 8. Secret Injection, Least Privilege, and Blast Radius

A key record for tenant beta must not expose alpha's secret through an over-privileged application or mount.

### Injection Patterns

| Pattern | Strengths | Risks / What Must Be Proven |
|---|---|---|
| Secret manager SDK pull by allowlisted `TenantKeyRef` | Workload identity, IAM, audit, versioning | Never build arbitrary secret paths from HTTP tenant; rate/permission limits, cache/revocation |
| File/volume mount with only keys needed by the workload/tenant | Simple, no secrets baked into images | Runtime access, root/node compromise, file permissions, refresh semantics |
| Sidecar/agent fetching secrets and building registry | Centralized policy/rotation | High-privilege agent; metadata/key mismatch, logging, and refresh races |
| Non-exportable per-tenant/client HMAC key in KMS/HSM | Avoids putting raw secrets into JVM when provider supports verify | API/algorithm limits, latency/quota, remote `VerifyMac` permissions, client signing compatibility |

### Preventing Request-Controlled Secret Injection

**Wrong:**

```java
// Wrong: keyId/tenantId are unauthenticated inputs from the Internet.
Path file = Path.of("/secrets/" + tenantHeader + "/" + keyId + ".bin");
byte[] secret = Files.readAllBytes(file);
```

Beyond path traversal and DoS, this bypasses owner, audience, and key lifecycle checks. **Regex alone is not enough to turn an untrusted tenant ID into an authorized path.**

**Right by design:**

```text
TenantKeyRef(production, orders-api, tenant-alpha, integrator-7, k2)
  -> registry entry previously provisioned and access-controlled
  -> secretRef opaque from trusted config
  -> keyState ACTIVE, principal svc:alpha:integrator7

Missing exact TenantKeyRef -> reject.
No filesystem scan; no "try tenant-beta key" fallback.
```

If a shared verifier handles many tenants and must hold many secrets, treat it as a **high-value trusted component**: the workload can read the keys it serves, so blast radius must be reduced via tenant partitioning/sharding, least-privilege workload identity, KMS authorization, auditing, and proper architecture. **Per-tenant key material does not by itself protect against an attacker who compromises the entire verifier with access to all secrets.**

### Client-Side Secrets and Key Rotation

The client must receive `K` for **the exact tenant** via a secure provisioning channel. Never send shared secrets in HTTP requests or logs. When rotating `k1→k2` within tenant alpha, issue **a new secret + new key ID**; never alter tenant beta's secret or change owner/principal outside policy.

## 9. Java 17 — Verifying HMAC with the Right Tenant's Secret

The code below uses **three key records** to verify isolation:

- `tenant-alpha / integrator-7 / k1`: `VERIFY_ONLY`, before hard deadline.
- `tenant-alpha / integrator-7 / k2`: `ACTIVE`, new secret.
- `tenant-beta / integrator-7 / k1`: `ACTIVE`, **same `clientId` and `keyId` strings** as alpha/k1, yet a different secret.

Alpha's policy allows `±30s` timestamps and `4096 bytes` body; beta allows `±300s` and `16384 bytes`. The cryptographic profile remains identical—never let a tenant pick `alg=none` or drop the signed tenant header.

**Demo scope:** the in-memory key/policy registry and nonce store are only fixtures within one JVM. They **do not** provide DB authorization, real KMS, TTL eviction, or distributed replay consistency.

### 9.1. Standalone Java Code, Saveable as `TenantScopedHmacV1.java`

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
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class TenantScopedHmacV1 {
    private static final String PROFILE = "hmac-tenant-secret-v1";
    private static final String ENV = "production";
    private static final String AUDIENCE = "orders-api";
    private static final String HOST = "api.example.test";
    private static final String TARGET = "/v1/orders";
    private static final String TYPE = "application/json";
    private static final int MAX_SKEW = 300;
    private static final int GLOBAL_MAX_BODY = 16 * 1024;
    // Covers ±300s even if one tenant's window changes at runtime.
    private static final long NONCE_TTL_SECONDS = 605L;
    private static final long MAX_EPOCH = 253402300799L;

    private static final Base64.Encoder B64 =
            Base64.getUrlEncoder().withoutPadding();
    private static final Pattern ID =
            Pattern.compile("[A-Za-z0-9][A-Za-z0-9._-]{0,63}");
    private static final Pattern IDEMPOTENCY =
            Pattern.compile("[A-Za-z0-9][A-Za-z0-9._-]{0,79}");
    private static final Pattern EPOCH =
            Pattern.compile("[1-9][0-9]{0,11}");
    private static final Pattern NONCE =
            Pattern.compile("[A-Za-z0-9_-]{22}");
    private static final Pattern TAG =
            Pattern.compile("[A-Za-z0-9_-]{43}");
    // Exactly five quoted auth-params, in fixed order for THIS profile.
    // Only scheme and PARAMETER NAMES are case-insensitive.
    private static final Pattern AUTH = Pattern.compile(
            "(?i:HMAC-V1) (?i:client)=\"([A-Za-z0-9][A-Za-z0-9._-]{0,63})\", " +
            "(?i:keyid)=\"([A-Za-z0-9][A-Za-z0-9._-]{0,63})\", " +
            "(?i:ts)=\"([1-9][0-9]{0,11})\", " +
            "(?i:nonce)=\"([A-Za-z0-9_-]{22})\", " +
            "(?i:sig)=\"([A-Za-z0-9_-]{43})\"");

    private TenantScopedHmacV1() {}

    public record TenantPolicyRef(
            String environment, String audience, String tenantId) {}

    public record TenantKeyRef(
            String environment, String audience, String tenantId,
            String clientId, String keyId) {}

    public enum KeyState { PREPARED, ACTIVE, VERIFY_ONLY, REVOKED }

    public record TenantPolicy(
            TenantPolicyRef ref, String revision, boolean enabled,
            int maxSkewSeconds, int maxBodyBytes,
            Set<String> allowedPrincipals) {

        public TenantPolicy {
            if (ref == null || revision == null || revision.isBlank() ||
                    maxSkewSeconds <= 0 || maxSkewSeconds > MAX_SKEW ||
                    maxBodyBytes <= 0 || maxBodyBytes > GLOBAL_MAX_BODY ||
                    allowedPrincipals == null ||
                    allowedPrincipals.isEmpty()) {
                throw new IllegalArgumentException("Invalid tenant policy");
            }
            allowedPrincipals = Set.copyOf(allowedPrincipals);
        }
    }

    public record KeyRecord(
            TenantKeyRef ref, String principal, KeyState state,
            Instant notBefore, Instant verifyUntil, byte[] secret) {

        public KeyRecord {
            if (ref == null || principal == null || principal.isBlank() ||
                    state == null || notBefore == null ||
                    verifyUntil == null ||
                    !notBefore.isBefore(verifyUntil) ||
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

    // Built only by a trusted HTTP adapter after header/framing checks.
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

    public record VerifiedTenantContext(
            String tenantId, String principal, String clientId) {}

    public enum Outcome {
        AUTHENTICATED, AUTH_FAILED, REPLAY, TENANT_POLICY_DENIED
    }

    public record Result(
            Outcome outcome, VerifiedTenantContext context) {}

    public interface PolicyStore {
        Optional<TenantPolicy> find(TenantPolicyRef ref);
    }

    public interface KeyDirectory {
        Optional<KeyRecord> find(TenantKeyRef ref);
    }

    public interface NonceStore {
        // Production: atomic, shared, expiry and consistency guaranteed.
        // No keyId: same client+tenant nonce survives key rotation.
        boolean claim(TenantPolicyRef tenant,
                      String authenticatedClientId,
                      String nonce, long ttlSeconds);
    }

    public static String freshNonce(SecureRandom rng) {
        byte[] raw = new byte[16];
        rng.nextBytes(raw);
        return B64.encodeToString(raw);
    }

    private static byte[] strictDecode(
            String text, Pattern grammar, int expectedLength) {
        if (text == null || !grammar.matcher(text).matches()) {
            throw new IllegalArgumentException("Invalid Base64URL grammar");
        }
        final byte[] raw;
        try {
            raw = Base64.getUrlDecoder().decode(text);
        } catch (IllegalArgumentException invalid) {
            throw new IllegalArgumentException("Invalid Base64URL");
        }
        if (raw.length != expectedLength ||
                !B64.encodeToString(raw).equals(text)) {
            throw new IllegalArgumentException("Noncanonical Base64URL");
        }
        return raw;
    }

    private static long epochSeconds(String value) {
        if (value == null || !EPOCH.matcher(value).matches()) {
            throw new IllegalArgumentException("Bad timestamp format");
        }
        long epoch = Long.parseLong(value);
        if (epoch > MAX_EPOCH) {
            throw new IllegalArgumentException("Timestamp out of range");
        }
        return epoch;
    }

    private static void validateClaims(Claims c) {
        if (c == null || c.clientId() == null ||
                !ID.matcher(c.clientId()).matches() ||
                c.keyId() == null || !ID.matcher(c.keyId()).matches()) {
            throw new IllegalArgumentException("Bad client or key ID");
        }
        epochSeconds(c.timestamp());
        strictDecode(c.nonce(), NONCE, 16);
    }

    private static void validateRequest(Request r) {
        if (r == null || !"POST".equals(r.method()) ||
                !TARGET.equals(r.rawTarget()) ||
                !HOST.equals(r.publicHost()) ||
                !TYPE.equals(r.contentType()) ||
                r.tenantHeader() == null ||
                !ID.matcher(r.tenantHeader()).matches() ||
                r.idempotencyKey() == null ||
                !IDEMPOTENCY.matcher(r.idempotencyKey()).matches() ||
                r.rawBody().length == 0 ||
                r.rawBody().length > GLOBAL_MAX_BODY) {
            throw new IllegalArgumentException("Invalid request");
        }
    }

    public static Parsed parseAuthorization(String header) {
        // The HTTP adapter MUST reject duplicate Authorization headers.
        if (header == null || header.length() > 512) {
            throw new IllegalArgumentException("Bad Authorization");
        }
        Matcher match = AUTH.matcher(header);
        if (!match.matches()) {
            throw new IllegalArgumentException("Bad auth-param format");
        }
        Claims c = new Claims(match.group(1), match.group(2),
                              match.group(3), match.group(4));
        validateClaims(c);
        return new Parsed(c, strictDecode(match.group(5), TAG, 32));
    }

    // The same exact canonical profile must be used by client and server.
    public static byte[] canonicalBytes(Request r, Claims c)
            throws GeneralSecurityException {
        validateRequest(r);
        validateClaims(c);
        byte[] bodyHash = MessageDigest.getInstance("SHA-256")
                .digest(r.rawBody());
        String canonical = String.join("\n",
                PROFILE,
                "POST",
                TARGET,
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

    private static byte[] computeTag(
            byte[] temporaryKey, Request r, Claims c)
            throws GeneralSecurityException {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(temporaryKey, "HmacSHA256"));
            return mac.doFinal(canonicalBytes(r, c));
        } finally {
            // Best-effort cleanup of this copy, not all JCA/JVM copies.
            Arrays.fill(temporaryKey, (byte) 0);
        }
    }

    // TEST SIGNER ONLY: simulates already provisioned client credentials.
    // Production SDK must check active signing key and current timestamp.
    public static String signFixture(
            KeyRecord signer, Request r, Claims c)
            throws GeneralSecurityException {
        if (signer == null || !signer.ref().tenantId().equals(r.tenantHeader()) ||
                !signer.ref().clientId().equals(c.clientId()) ||
                !signer.ref().keyId().equals(c.keyId())) {
            throw new IllegalArgumentException("Fixture has wrong owner");
        }
        String signature = B64.encodeToString(
                computeTag(signer.secret(), r, c));
        return "HMAC-V1 client=\"" + c.clientId() +
                "\", keyid=\"" + c.keyId() +
                "\", ts=\"" + c.timestamp() +
                "\", nonce=\"" + c.nonce() +
                "\", sig=\"" + signature + "\"";
    }

    public static Result verify(
            Request received, String authHeader, Clock serverClock,
            PolicyStore policies, KeyDirectory keys, NonceStore nonces)
            throws GeneralSecurityException {
        final Parsed parsed;
        try {
            parsed = parseAuthorization(authHeader);
            validateRequest(received);
        } catch (IllegalArgumentException badRequest) {
            return new Result(Outcome.AUTH_FAILED, null);
        }

        // All three are UNTRUSTED lookup hints before MAC.
        TenantPolicyRef policyRef = new TenantPolicyRef(
                ENV, AUDIENCE, received.tenantHeader());
        TenantKeyRef keyRef = new TenantKeyRef(
                ENV, AUDIENCE, received.tenantHeader(),
                parsed.claims().clientId(), parsed.claims().keyId());

        Optional<TenantPolicy> maybePolicy = policies.find(policyRef);
        Optional<KeyRecord> maybeKey = keys.find(keyRef);
        if (maybePolicy.isEmpty() || maybeKey.isEmpty()) {
            return new Result(Outcome.AUTH_FAILED, null);
        }

        TenantPolicy policy = maybePolicy.get();
        KeyRecord key = maybeKey.get();
        Instant serverNow = serverClock.instant();

        // Policy/key metadata comes from TRUSTED registries.
        if (!policyRef.equals(policy.ref()) || !keyRef.equals(key.ref()) ||
                !key.mayVerify(serverNow) || !policy.enabled()) {
            return new Result(Outcome.AUTH_FAILED, null);
        }

        // A candidate tenant policy may constrain resources before MAC,
        // but cannot create authenticated tenant identity or grant rights.
        long t = epochSeconds(parsed.claims().timestamp());
        long nowSeconds = serverNow.getEpochSecond();
        if (nowSeconds < 0 || nowSeconds > MAX_EPOCH ||
                t - nowSeconds < -policy.maxSkewSeconds() ||
                t - nowSeconds > policy.maxSkewSeconds() ||
                received.rawBody().length > policy.maxBodyBytes()) {
            return new Result(Outcome.AUTH_FAILED, null);
        }

        // One exact scoped secret, no fallback or try-all.
        byte[] expected = computeTag(
                key.secret(), received, parsed.claims());
        if (!MessageDigest.isEqual(expected, parsed.receivedTag())) {
            return new Result(Outcome.AUTH_FAILED, null);
        }

        // KeyRef has now proved tenant/client relation by HMAC.
        // Replay namespace includes tenant + authenticated client,
        // but NOT keyId: it persists across rotation within a tenant.
        final boolean fresh;
        try {
            fresh = nonces.claim(
                    policyRef, key.ref().clientId(),
                    parsed.claims().nonce(), NONCE_TTL_SECONDS);
        } catch (RuntimeException storeFailure) {
            return new Result(Outcome.AUTH_FAILED, null); // Fail closed.
        }
        if (!fresh) return new Result(Outcome.REPLAY, null);

        if (!policy.allowedPrincipals().contains(key.principal())) {
            return new Result(Outcome.TENANT_POLICY_DENIED, null);
        }

        VerifiedTenantContext ctx = new VerifiedTenantContext(
                key.ref().tenantId(), key.principal(), key.ref().clientId());
        // This is authentication/tenant entitlement, NOT order-row authz.
        return new Result(Outcome.AUTHENTICATED, ctx);
    }

    private static void require(Outcome actual, Outcome expected) {
        if (actual != expected) {
            throw new AssertionError(
                    "Expected " + expected + ", got " + actual);
        }
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        Instant now = Instant.parse("2026-11-28T00:00:00Z");
        Clock clock = Clock.fixed(now, ZoneOffset.UTC);
        SecureRandom rng = new SecureRandom();

        TenantPolicyRef alpha =
                new TenantPolicyRef(ENV, AUDIENCE, "tenant-alpha");
        TenantPolicyRef beta =
                new TenantPolicyRef(ENV, AUDIENCE, "tenant-beta");
        TenantPolicy alphaPolicy = new TenantPolicy(
                alpha, "alpha-r12", true, 30, 4096,
                Set.of("svc:alpha:integrator7"));
        TenantPolicy betaPolicy = new TenantPolicy(
                beta, "beta-r3", true, 300, 16384,
                Set.of("svc:beta:integrator7"));
        PolicyStore policyStore = ref -> Optional.ofNullable(
                Map.of(alpha, alphaPolicy, beta, betaPolicy).get(ref));

        // The same clientId and keyId strings exist in BOTH tenants.
        TenantKeyRef alphaK1 = new TenantKeyRef(
                ENV, AUDIENCE, "tenant-alpha", "integrator-7", "k1");
        TenantKeyRef alphaK2 = new TenantKeyRef(
                ENV, AUDIENCE, "tenant-alpha", "integrator-7", "k2");
        TenantKeyRef betaK1 = new TenantKeyRef(
                ENV, AUDIENCE, "tenant-beta", "integrator-7", "k1");

        byte[] rawAlphaOld = new byte[32];
        byte[] rawAlphaNew = new byte[32];
        byte[] rawBeta = new byte[32];
        rng.nextBytes(rawAlphaOld);
        rng.nextBytes(rawAlphaNew);
        rng.nextBytes(rawBeta);
        KeyRecord oldAlpha = new KeyRecord(
                alphaK1, "svc:alpha:integrator7",
                KeyState.VERIFY_ONLY,
                now.minusSeconds(86400), now.plusSeconds(120),
                rawAlphaOld);
        KeyRecord currentAlpha = new KeyRecord(
                alphaK2, "svc:alpha:integrator7",
                KeyState.ACTIVE,
                now.minusSeconds(60), now.plusSeconds(3600),
                rawAlphaNew);
        KeyRecord currentBeta = new KeyRecord(
                betaK1, "svc:beta:integrator7",
                KeyState.ACTIVE,
                now.minusSeconds(60), now.plusSeconds(3600),
                rawBeta);
        Arrays.fill(rawAlphaOld, (byte) 0);
        Arrays.fill(rawAlphaNew, (byte) 0);
        Arrays.fill(rawBeta, (byte) 0);

        KeyDirectory directory = ref -> Optional.ofNullable(
                Map.of(alphaK1, oldAlpha, alphaK2, currentAlpha,
                       betaK1, currentBeta).get(ref));

        // TEST ONLY: process-local; no TTL or distributed atomicity.
        Set<String> seen = ConcurrentHashMap.newKeySet();
        NonceStore nonceStore = (tenantRef, clientId, nonce, ttl) ->
                seen.add(tenantRef.toString() + "|" + clientId + "|" + nonce);

        Request requestA = new Request(
                "POST", TARGET, HOST, TYPE, "tenant-alpha",
                "create-alpha-001",
                "{\"amountMinor\":120000,\"orderId\":\"A-42\"}"
                        .getBytes(StandardCharsets.UTF_8));
        Request requestB = new Request(
                "POST", TARGET, HOST, TYPE, "tenant-beta",
                "create-beta-001",
                "{\"orderId\":\"B-21\",\"amountMinor\":250000}"
                        .getBytes(StandardCharsets.UTF_8));

        // A signed attempt from alpha/k1 arrives during overlap.
        Claims claimAOld = new Claims(
                "integrator-7", "k1",
                Long.toString(now.getEpochSecond()), freshNonce(rng));
        String headerAOld = signFixture(oldAlpha, requestA, claimAOld);
        Result acceptedA = verify(
                requestA, headerAOld, clock,
                policyStore, directory, nonceStore);
        require(acceptedA.outcome(), Outcome.AUTHENTICATED);
        if (!"tenant-alpha".equals(acceptedA.context().tenantId())) {
            throw new AssertionError("Wrong verified tenant");
        }

        // A replay of exactly the same signed request is rejected.
        require(verify(requestA, headerAOld, clock,
                policyStore, directory, nonceStore).outcome(),
                Outcome.REPLAY);

        // Rotation inside alpha must NOT reset alpha/client's nonce.
        Claims reusedInAlphaK2 = new Claims(
                "integrator-7", "k2",
                claimAOld.timestamp(), claimAOld.nonce());
        String headerAlphaK2Reuse = signFixture(
                currentAlpha, requestA, reusedInAlphaK2);
        require(verify(requestA, headerAlphaK2Reuse, clock,
                policyStore, directory, nonceStore).outcome(),
                Outcome.REPLAY);

        // Beta has a SEPARATE replay namespace: the same nonce text
        // does not let alpha preempt a valid beta-signed request.
        Claims claimB = new Claims(
                "integrator-7", "k1",
                Long.toString(now.getEpochSecond()), claimAOld.nonce());
        String headerB = signFixture(currentBeta, requestB, claimB);
        Result acceptedB = verify(
                requestB, headerB, clock,
                policyStore, directory, nonceStore);
        require(acceptedB.outcome(), Outcome.AUTHENTICATED);
        if (!"tenant-beta".equals(acceptedB.context().tenantId())) {
            throw new AssertionError("Wrong beta tenant");
        }

        // A NEW alpha MAC with an UNCLAIMED nonce cannot authenticate
        // an otherwise identical HTTP request relabeled to tenant-beta.
        Claims alphaFresh = new Claims(
                "integrator-7", "k1",
                claimAOld.timestamp(), freshNonce(rng));
        String signedForAlpha = signFixture(
                oldAlpha, requestA, alphaFresh);
        Request relabeledTenant = new Request(
                requestA.method(), requestA.rawTarget(),
                requestA.publicHost(), requestA.contentType(),
                "tenant-beta", requestA.idempotencyKey(),
                requestA.rawBody());
        require(verify(relabeledTenant, signedForAlpha, clock,
                policyStore, directory, nonceStore).outcome(),
                Outcome.AUTH_FAILED);

        // Two tenants have different freshness policies.
        Claims staleAlpha = new Claims(
                "integrator-7", "k2",
                Long.toString(now.minusSeconds(60).getEpochSecond()),
                freshNonce(rng));
        String staleAlphaHeader = signFixture(
                currentAlpha, requestA, staleAlpha);
        require(verify(requestA, staleAlphaHeader, clock,
                policyStore, directory, nonceStore).outcome(),
                Outcome.AUTH_FAILED);

        Claims olderBeta = new Claims(
                "integrator-7", "k1",
                Long.toString(now.minusSeconds(60).getEpochSecond()),
                freshNonce(rng));
        String olderBetaHeader = signFixture(
                currentBeta, requestB, olderBeta);
        require(verify(requestB, olderBetaHeader, clock,
                policyStore, directory, nonceStore).outcome(),
                Outcome.AUTHENTICATED);

        // Expired/revoked alpha key is never accepted, even with a
        // mathematically correct MAC and a fresh nonce.
        KeyRecord revokedAlpha = new KeyRecord(
                alphaK1, "svc:alpha:integrator7",
                KeyState.REVOKED, now.minusSeconds(86400),
                now.plusSeconds(120), oldAlpha.secret());
        KeyDirectory afterRevoke = ref -> Optional.ofNullable(
                Map.of(alphaK1, revokedAlpha, alphaK2, currentAlpha,
                       betaK1, currentBeta).get(ref));
        Claims revokedProbe = new Claims(
                "integrator-7", "k1",
                claimAOld.timestamp(), freshNonce(rng));
        String revokedProbeHeader = signFixture(
                oldAlpha, requestA, revokedProbe);
        require(verify(requestA, revokedProbeHeader, clock,
                policyStore, afterRevoke, nonceStore).outcome(),
                Outcome.AUTH_FAILED);

        // Tenant entitlement policy is checked only AFTER MAC + nonce.
        TenantPolicy betaRestricted = new TenantPolicy(
                beta, "beta-r4", true, 300, 16384,
                Set.of("svc:other-approved-client"));
        PolicyStore deniedBeta = ref -> Optional.ofNullable(
                Map.of(alpha, alphaPolicy,
                       beta, betaRestricted).get(ref));
        Claims unauthorizedBeta = new Claims(
                "integrator-7", "k1",
                Long.toString(now.getEpochSecond()), freshNonce(rng));
        String unauthorizedHeader = signFixture(
                currentBeta, requestB, unauthorizedBeta);
        require(verify(requestB, unauthorizedHeader, clock,
                deniedBeta, directory, nonceStore).outcome(),
                Outcome.TENANT_POLICY_DENIED);

        System.out.println("Tenant-scoped HMAC secret isolation: PASS");
    }
}
```

### 9.2. Guarantees Actually Tested by the Example

- The same `clientId="integrator-7"` and `keyId="k1"` in alpha and beta **do not share a secret**, because `TenantKeyRef` carries the full tenant ID.
- `Request.tenantHeader` is a candidate lookup input and is signed into the `x-tenant-id:...` line; changing the tenant while retaining alpha's tag **cannot authenticate as beta**.
- `TenantPolicy` belongs to the server registry, carrying max skew/body and allowed principals; the client **cannot send an old `policyRevision`** to request broader permissions.
- `VERIFY_ONLY` on `alpha/k1` can still **verify** before the hard deadline, yet does not permit the client SDK to keep **signing new requests**. `signFixture` is strictly a test fixture for signed requests.
- `MessageDigest.isEqual` compares two **raw 32-byte HMAC tags** instead of using `String.equals` to compare signatures.
- `NonceStore.claim` takes a namespace of `tenant + authenticated client`, **without `keyId`**, so a nonce used under `alpha/k1` remains blocked under `alpha/k2`. The same nonce text in **beta** is a separate namespace and causes no cross-tenant preemption.
- `Outcome.AUTHENTICATED` proves only the credential→tenant/principal policy; **it has not yet checked which tenant owns the order in the DB**.
- The `ConcurrentHashMap` stub is a test fixture: **it lacks TTL, durability, and inter-process atomicity**. Never use it directly in production.
- Fixture secrets come from `SecureRandom`, with temporary arrays cloned/cleared; no real plaintext secrets are hardcoded or logged.

### 9.3. Limitations of the Code That Must Be Handled Outside the HMAC Layer

**HTTP adapter:** must reject duplicate `X-Tenant-Id` and `Authorization` headers, `Host`/`:authority` conflicts, method overrides, raw URIs/queries outside the profile, duplicate signed headers, compression/transfer framing ambiguity, bodies exceeding global limits, and out-of-contract proxy rewrites.

**Key management:** must use an audited secret manager/KMS/provider with tenant-scoped access, `ACTIVE`/`VERIFY_ONLY`/`REVOKED` lifecycles, hard verification deadlines, and cache invalidation; `Map.of` cannot model key lifecycles or multi-replica state propagation.

**Nonce store:** needs atomic insert-if-absent, accurate TTLs, and shared consistency/durability across the entire routed region; the local set in `main` only simulates the logic.

**Backend:** must enforce route/action/scope checks, resource tenant ownership, and transaction/idempotency handling without trusting an unauthenticated HTTP `tenantId`. If the key's principal is allowed in tenant alpha yet the order row has `tenant_id=tenant-beta` in the DB, authorization **must deny**.

## 10. Tenant-Scoped Nonces, Replay, and `Idempotency-Key`

### Nonce Scope Needs Tenant, Not Key Version

For this lesson:

```text
ReplayKey = (
    environment,
    audience,
    authenticatedTenantId,
    authenticatedClientId,
    canonicalNonce
)
```

**Why is the tenant needed?** If the same `clientId` serves both alpha and beta, a nonce accepted for alpha **should not** cause beta to be falsely rejected. This is a form of tenant isolation that prevents **cross-tenant nonce preemption**.

**Why is `keyId` excluded?** Within a single tenant/client, rotating `k1→k2` must not reset replay protection by creating a separate namespace. If a nonce `N` was claimed under `alpha/k1`, a new request re-signed with `alpha/k2` reusing `N` must still be rejected per the profile.

### Timestamp Window and Nonce Store TTL

For timestamp `t` and window `±W`:

\[
now-W \le t \le now+W
\]

That timestamp can be accepted from `now=t-W` through `now=t+W`: a total span of **`2W`**. If a nonce is claimed near the early edge and stored for only `W`, the record can expire while the signature is still within the freshness window.

The lab uses global `W_{\max}=300s` and a fixed TTL of `605s` (`2×300+5`) for **all tenants**. This ensures retention stays wide enough even if alpha's policy `W` is raised from 30s to 300s while a request is still valid. Production systems must also account for clock drift, TTL precision, failover, replication, and policy window change rules.

Illustrative Redis command:

```redis
SET replay:<encoded-env-audience-tenant-client>:<nonce> 1 NX EX 605
```

`SET NX EX` must be **atomic** within the chosen consistency domain. If multiple Redis primaries/regions accept the same nonce without guaranteeing a globally unique claim, two requests may both be accepted. Use length-prefixed/structured encoding for the tuple rather than joining values with an ambiguous delimiter; tenant/client IDs require narrow grammars.

**Never claim a nonce before the HMAC matches.** If an attacker who does not know the secret could claim `tenant-alpha` and write nonces to the store, they could pre-occupy alpha's nonces using requests with invalid MACs.

### Idempotency Scope Differs from Nonce Scope

```text
IdempotencyRef = (
    environment,
    audience,
    verifiedTenantId,
    authenticatedPrincipal,
    operation,
    idempotencyKey
)
```

**Nonce** changes per **HTTP attempt**. **`Idempotency-Key`** stays constant across retries of **one logical operation**.

Example:

```text
Tenant alpha, logical operation "create-order-A-42":
  Idempotency-Key = create-alpha-001   // stays constant across retries

Attempt 1:
  tenant=alpha, keyId=k1, nonce=N1, ts=T1, sig=S1

Attempt 2 (after timeout/rotation):
  tenant=alpha, keyId=k2, nonce=N2, ts=T2, sig=S2

Tenant beta may coincidentally use the same string "create-alpha-001",
but MUST NOT share an idempotency ledger record with alpha.
```

If the ledger keys **solely** on `Idempotency-Key` without tenant/principal, tenant A can cause a **conflict for B** or accidentally receive B's outcome. The business fingerprint must cover the operation, verified tenant, and payload per contract—never include `nonce` or `keyId` in a way that treats a post-rotation retry as a brand-new operation.

## 11. Per-Tenant Authorization: Preventing Confused Deputy

HMAC proves only that the caller can use a tenant credential. There are at least **three sources of truth** regarding tenant:

1. **Tenant claim:** `X-Tenant-Id` sent by the client; protected by HMAC if the signature is valid.
2. **Credential owner tenant:** `TenantKeyRef.tenantId` and issuer-managed policy/mappings.
3. **Actual resource tenant:** `orders.tenant_id` in the DB, or record owner retrieved from the trusted data access layer.

Consistency must be verified:

```text
request.signedTenantId == verifiedCredentialTenantId
verifiedPrincipal is permitted(operation, verifiedCredentialTenantId)
databaseResource.tenant_id == verifiedCredentialTenantId
```

A valid signature is **insufficient** to avoid returning another tenant's row if the repository layer omits the tenant predicate.

### Anti-Pattern: Fetching an Order by ID Before Checking the Header

```sql
-- WRONG in a multi-tenant API:
SELECT id, tenant_id, amount_minor
FROM orders
WHERE id = :order_id;
```

If application code returns the row immediately, tenant alpha can read beta's order by guessing `order_id`. Even if a tenant comparison happens later in one branch, a side path, log, or cache may have already leaked data.

### Tenant-Isolated Query Pattern

```sql
-- Only use tenant_id from VerifiedTenantContext, never raw request headers.
SELECT id, tenant_id, amount_minor
FROM orders
WHERE id = :order_id
  AND tenant_id = :verified_tenant_id;
```

When mutating:

```sql
UPDATE orders
SET amount_minor = :new_amount
WHERE id = :order_id
  AND tenant_id = :verified_tenant_id
  AND status = 'DRAFT';
```

However, adding `tenant_id` to SQL **still does not prove the principal is allowed to modify the amount**: the backend needs action/role permission checks and business invariants. With database Row-Level Security (RLS), ensure the session tenant context is **set by the server after auth** and properly reset per connection/transaction; never take `tenant_id` from a SQL session variable arbitrarily set by the caller.

### Caches and Event Buses Must Also Partition by Tenant

- A cache key using only `orderId` can cause alpha to receive beta's cached response if IDs collide or are not globally unique; consider `(tenantId, orderId, representation)`.
- Queue events should carry a trusted tenant context, protect the internal hop, and have the consumer verify resource ownership.
- Logs/traces, search indexes, object storage, and backups also require tenant separation—not just HMAC middleware and SQL.
- A background job or internal microservice bypassing the HMAC gateway must never take tenant claims from forged headers instead of trusted service identity/authorization.

## 12. Key Rotation, Revocation, and Tenant Offboarding/Reassignment

### Independent Rotation per Tenant

When alpha rotates `K_alpha_k1 → K_alpha_k2`:

- Issue a **new independent secret**, `keyId=k2` under **alpha**, without affecting beta's key.
- Provision the exact key ref across verifiers before client alpha switches signing.
- Transition `alpha/k1` to `VERIFY_ONLY` with a hard `verifyUntil`; `alpha/k2` becomes `ACTIVE`.
- The nonce namespace remains **alpha + integrator-7**, not split between `k1` and `k2`.
- After the hard deadline or an emergency revoke, `alpha/k1` must be rejected on **every replica**, even if the HMAC remains mathematically valid.
- `Beta/k1` stays untouched under its own owner; **never mistakenly revoke every record with `keyId="k1"`**.

### Moving a Client from Tenant Alpha to Beta Is Not Routine Rotation

Suppose an integration ends its contract with alpha and signs up for beta. Never edit `TenantKeyRef.tenantId` on alpha's key to beta, and never clone `K_alpha` to B. You must:

1. Revoke/manage alpha's credential per access decisions.
2. Verify the new contract/permissions on beta.
3. Provision a **beta-specific secret/key record** and appropriate principal/delegation.
4. Do not migrate idempotency histories or DB row ownership without an approved data migration.
5. Audit both tenants separately without exposing one tenant's private metadata to the other.

If a client is authorized to serve multiple tenants concurrently, issue **tenant-specific signing credentials** or use a bounded, verifiable, server-side-authorized delegation model. Never let a single global secret sign for every tenant merely because the application has "admin" in its name.

### Revocation and Caching Across Regions

A replica still caching `alpha/k1` as `VERIFY_ONLY` after the issuer marked it `REVOKED` is a bypass path, especially if the old key was leaked. Versioned key state, short-lived caches or revocation push/fencing, readiness checks/quarantining stale nodes, and fail-closed behavior when state cannot be determined are required. **Server-clock key expiration** blocks keys after a hard deadline, yet **cannot guarantee synchronized early revocation** if caches are out of sync.

## 13. Proxy/Gateway: Risks of Divergent Tenant Interpretation

```mermaid
flowchart LR
    C["Client<br/>X-Tenant-Id + HMAC"] --> G["Public Gateway"]
    G --> V["Verifier<br/>trusted raw snapshot"]
    V --> P["Scoped key/policy directory"]
    V --> N["Shared nonce store"]
    V --> B["Backend<br/>verified tenant context"]
    B --> D[("Orders DB<br/>tenant_id predicate")]
    X["Untrusted forwarded tenant/host<br/>or duplicate header"] -. "Reject / strip" .-> G
```

| Scenario | Cross-Tenant Risk | Correct Behavior |
|---|---|---|
| Two `X-Tenant-Id` headers | Gateway signs/looks up alpha, handler picks beta | Reject duplicates, even with different header name casing |
| Gateway injects tenant header | Signed tenant differs from tenant used by backend | Use a single trusted verified snapshot; never rewrite after MAC |
| `Authorization` stripped | Loss of client/key ID/nonce/signature | Reject or verify at edge before stripping with protected context |
| Two `Authorization` headers | Verifier picks first, backend picks last | Reject at ingress |
| Conflicting `Host`/HTTP2 `:authority` | Different audience/route selected | Reject ambiguity, trusted public authority |
| Forged client `X-Forwarded-Host` | Arbitrary service/key scope selection | Strip/overwrite at trusted ingress |
| URL/query rewrite | Verifier signs endpoint A while backend executes B | Signed raw target and executed route must match |
| JSON body re-serialization | Raw-bytes SHA-256 changes | Never alter body after signing; lock down representation |
| Self-asserted `X-Authenticated-Tenant` header | Bypass HMAC with forged internal context | Strip external copy; emit after MAC and protect hop |
| Redirect to another origin | Tenant credential sent to a different API | Do not forward `Authorization` cross-origin |
| Cache lacking tenant in key | Tenant A receives B's data | Tenant-aware cache keys and backend authz |
| Backend endpoint bypassing gateway | Caller can forge verified tenant | Block internal paths or enforce internal auth/mTLS |
| Verifier cache holds stale key | Revoked tenant/key can still verify | Invalidation, revoke barrier, hard expiry |

**Essential boundary:** the verifier creates `VerifiedTenantContext` after MAC; never allow the backend to re-read an untrusted `X-Tenant-Id` and substitute it. Propagate the context over mTLS/trusted network or a protected service identity mechanism; never implicitly trust internal headers merely because they carry an `X-Internal-` prefix.

### A Special Pitfall: Reverse Proxy Routing by a Different Tenant Than the Signer

If the gateway routes traffic based on a hostname tenant while the HMAC verifier looks up keys by `X-Tenant-Id`, an attacker can trigger **route/tenant confusion** when the two values do not obey a single contract. Unify the authoritative tenant source, or require **both hostname/routing tenant and signed tenant ID to match**. Never let one layer decide unilaterally while the backend acts on the other.

## 14. Per-Tenant Policies, Quotas, and Observability

In a multi-tenant system, one tenant must not exhaust resource budgets or discover another tenant's secrets simply by claiming their ID.

### Before Authentication: Infrastructure Controls

- Global/IP/source controls: connection limits, TLS, request body size, header limits, parsing budgets, key lookup rates, and request timeouts.
- **Never** deduct tenant alpha's quota based on a raw `X-Tenant-Id: tenant-alpha` with a random HMAC, as an attacker could cause a denial-of-service against alpha.
- Never allow fake tenant IDs to gain queue priority or bypass global rate limiting.

### After Authentication: Tenant/Client Controls

- Per-tenant quotas keyed by **verifiedTenantId** and action/budget; per-client sub-quotas by **authenticatedClientId/principal**.
- Multi-replica quota stores must have shared/consistent semantics; local per-replica counters multiply effective quotas by the node count.
- Rate limiting does not replace a nonce store; a valid HMAC with remaining quota can still be an exact replay.
- Accounting/billing should not double-count retries after timeouts; document whether limits count signed HTTP attempts or logical operations.

### Recommended Metrics and Logging

| Metric | What Is Observed | Security Constraint |
|---|---|---|
| `tenant_key_not_found` | Invalid/unprovisioned KeyRef | Public error must not disclose tenant existence |
| `tenant_mac_mismatch` | Wrong key, tenant tampering, canonical drift | Never log expected HMAC or key bytes |
| `tenant_policy_denied` | Principal not in allowed set | Audit by trusted tenant |
| `tenant_nonce_replay` | Same nonce within tenant/client | Never namespace by key ID |
| `tenant_key_state_rejected` | Revoked/expired/verify-only policy | Monitor rotation |
| `tenant_quota_exceeded` | Verified tenant over limit | Never charge unauthenticated callers |
| `tenant_cross_resource_denied` | DB resource owner differs from verified tenant | Track cross-tenant access attempts |
| `tenant_policy_cache_age` | Replica using stale policy version | Canary/revocation propagation |
| `secret_manager_denied` | Workload requested out-of-scope key | Investigate IAM/access policies |

Tenant ID is not strictly a secret, yet it is sensitive customer metadata. Restrict high-cardinality log labels, enforce log access controls, and never log raw shared secrets, full `Authorization` headers, nonce store keys with excessive client metadata, or bodies containing PII.

### HTTP Error Surface

- `401 Unauthorized` with appropriate `WWW-Authenticate` when credentials are missing, HMAC fails, key is missing/revoked, or timestamp policy rejects.
- `403 Forbidden` when authenticated, yet the principal is unauthorized for the action/tenant/resource.
- `409 Conflict` may be used for a duplicate `Idempotency-Key` with a mismatched fingerprint per the API contract.
- `429 Too Many Requests` when a verified tenant/client exceeds quota.
- `503 Service Unavailable` may be used when policy/key/nonce stores are down, **still failing closed before side effects**.

Never publicly distinguish whether another tenant's key exists; errors around owner/candidate lookups must avoid becoming enumeration oracles.

## 15. Per-Tenant Secret Test Matrix

| Scenario | Action | Expected Result |
|---|---|---|
| Alpha valid | HMAC `K_alpha_k2`, `tenant-alpha`, fresh nonce | Authenticates as alpha |
| Beta valid | HMAC `K_beta_k1`, `tenant-beta`, fresh nonce | Authenticates as beta |
| Same client/key ID | Both alpha/beta use `integrator-7/k1` | Key material remains distinct and lookup never confuses them |
| `Alpha→Beta` tenant edit | Swap `X-Tenant-Id` in alpha's request, keep tag | HMAC mismatch |
| Alpha uses beta's secret | Claim alpha, compute MAC with `K_beta` | HMAC mismatch |
| Beta uses alpha's secret | Claim beta, compute MAC with `K_alpha` | HMAC mismatch |
| Unknown tenant | Tenant lacks policy/key record | Reject, no fallback |
| Unknown client | Claim client ID not provisioned for tenant | Reject |
| Unknown key ID | `keyid=k999` | Reject, no try-all |
| Same key ID in sandbox/prod | Environment mix-up | Scoped lookup rejects |
| Same key ID in orders/refunds | Audience mix-up | Scoped lookup rejects |
| Duplicate tenant header | Two `X-Tenant-Id` values | Reject at ingress |
| Duplicate Authorization | Two `Authorization` occurrences | Reject at ingress |
| Duplicate keyid auth-param | `keyid=k1, KEYID=k2` | Strict parser rejects |
| Wrong tenant casing | `Tenant-Alpha` instead of `tenant-alpha` | No silent normalization; scoped lookup fails |
| Non-canonical nonce | Altered Base64URL pad bits, padded, wrong length | Parser rejects |
| Invalid HMAC length | Tag is not 32 raw bytes | Reject |
| Tenant ID omitted from canonical | Tamper tenant header keeping tag | Negative test catches design bug |
| Tenant body 4097 bytes | Alpha `maxBody=4096` | Reject under alpha's policy |
| Beta body 4097 bytes | Beta `maxBody=16384` | May authenticate |
| Global oversized body | `>16384` bytes | Reject at ingress/global guard |
| Alpha stale signed timestamp | `t=now−60`, alpha `W=30` | Reject |
| Beta timestamp `now−60` | Beta `W=300` | May pass |
| Timestamp off by 1s | Boundary `W±1` | Follows timestamp policy |
| Alpha `k1` `VERIFY_ONLY` | Request within deadline, valid MAC | Controlled verification |
| Alpha `k1` `REVOKED` | Valid MAC, fresh nonce | Reject before claim |
| Alpha key rotation | `K1→K2` | Does not alter beta's secret or policy |
| Nonce replay `alpha/k1` | Re-submit identical request | Atomic claim rejects |
| Nonce reused `alpha/k2` | Re-sign same `N` with `K2` | Rejected within same tenant/client |
| Nonce reused by beta | Beta independently uses alpha's `N` | Not preempted by alpha |
| Nonce store outage | Unknown claim outcome | Fail closed |
| Two-region split | Same `tenant+nonce` hits two regions | At most one claim if consistency holds, otherwise quarantine |
| Tenant policy disabled | Server policy `enabled=false` | Reject |
| Valid MAC, disallowed principal | Key record principal not in tenant policy | Policy denies |
| Valid MAC, wrong resource owner | Order row belongs to another tenant | Backend authorization denies |
| Valid MAC, disallowed role | Principal lacks permission to edit order | Backend authorization denies |
| Forged raw `X-Authenticated-Tenant` | Client claims verified status | Strip/reject, no bypass |
| `Host`/`:authority` mismatch | Proxy routes differently from verifier | Reject ambiguity |
| Path/query rewrite | Backend executes different target than signed | MAC mismatch/reject |
| JSON re-serialization | Body byte digest altered | HMAC mismatch |
| Stale policy cache | Node still holds revoked entitlement | Invalidation/quarantine/fail closed |
| Wrongly scoped secret manager | Alpha workload reads beta key | IAM denies + alerts |
| Old key directory restored | Revoked key resurrected | Versioned/tombstoned state, reconcile |
| Alpha retry `k1→k2` | Same logical order, new nonce/tag | Idempotency ledger prevents duplicate |
| Same `Idempotency-Key` alpha/beta | Two tenants use identical string | No shared ledger record |
| Tenant switch without provisioning | Alpha client switches to beta | Reject, never "move" credential |
| Missing DB tenant predicate | Query by `orderId` without `tenant_id` filter | Test catches data leak |
| Backend bypasses gateway | Direct request spoofing verified tenant | Deny internal request |
| Alpha key compromise | Attacker holds `K_alpha` | Cannot sign beta; revoke alpha key promptly |

### Tests Must Isolate the Exact Cause

When testing **cross-tenant tampering**, use a request with a valid MAC for alpha, an **unclaimed nonce**, and edit only the tenant header to beta. If it fails due to nonce replay or expiry before MAC comparison, the test has not proven isolation.

When testing the **nonce namespace**, re-sign with `K2` for **the same tenant/client** and intentionally reuse the nonce claimed under `K1`. Verify the store excludes `keyId` from the tuple. Then use the same nonce text in tenant beta with beta's valid signature; acceptance confirms **independent tenant namespaces**.

When testing **resource authorization**, send a request with a **valid HMAC** and verified tenant context, then access a resource verified in the DB to belong to another tenant. A `401` caused by a bad MAC **cannot prove** business-layer authorization works.

### Four Testing Tiers

1. **Unit:** strict parser, canonical bytes, tenant/client/key ID case sensitivity, scoped lookup, HMAC, nonce/signature encoding, clock policy.
2. **Integration:** tenant policy/key directory, secret manager/IAM, atomic nonce store, idempotency ledger, tenant-aware DB queries, and quotas.
3. **E2E:** HTTPS client → proxy/gateway → verifier → backend/database; verify raw authority/target/headers/body, verified context, and row ownership.
4. **Chaos:** clock skew, stale key/policy caches, KMS outages, nonce store failovers, network partitions, single-region key revocations, and backup restores.

**STEP 4 scope:** authoring the lesson and technical examples; this does not assert that the Java/KMS/Redis/DB tests have been executed or that any system has undergone a production audit.

## 16. Practice Exercise: Orders API with Two Tenants and Independent HMAC Keys

**Scenario:** An `orders-api` runs behind a gateway and three Java verifier replicas. Both `tenant-alpha` and `tenant-beta` have client `integrator-7` with `keyId=k1`; each tenant has its own secret. Alpha is preparing to rotate `k1→k2`. The database has an `orders` table storing `tenant_id`; the nonce store and idempotency ledger share infrastructure while logically partitioning by tenant.

Design and demonstrate:

1. **Key namespace:** create `TenantKeyRef(env,audience,tenantId,clientId,keyId)` for `alpha/k1`, `alpha/k2`, and `beta/k1`; ensure three independent secret bytes with no global key.
2. **Provisioning:** fetch secrets from secret manager/KMS via workload identity and allowlisted refs—never concatenate HTTP tenant/client/key IDs into arbitrary file paths. Audit who can read alpha/beta keys.
3. **Lock down HMAC protocol:** `Authorization: HMAC-V1` with exactly five parameters, signed `X-Tenant-Id`, method/raw target/public Host, `Content-Type`, `Idempotency-Key`, timestamp/nonce, SHA-256 body, LF/UTF-8.
4. **Write the Java verifier:** strict parser, tenant-scoped candidate lookup, HMAC-SHA256 with the exact scoped secret, full-tag comparison via `MessageDigest.isEqual`; no try-all keys.
5. **Prove isolation:** identical `clientId`/`keyId` strings do not share a key; editing tenant `alpha→beta` while keeping the signature must reject; altering raw tenant header casing must not auto-normalize.
6. **Timestamp/nonce:** alpha `W=30`, beta `W=300`; atomic nonce store scoped by `tenant+client`, excluding `keyId`; fixed TTL ≥ `2×MAX_W+margin`.
7. **Key rotation:** `alpha k1` verify-only with deadline, `alpha k2` active; `beta k1` unaffected. When `alpha k1` is revoked, every replica rejects it while beta still verifies.
8. **Authorization:** after HMAC, produce `VerifiedTenantContext`; backend queries orders with `tenant_id=:verifiedTenant` and checks action/role/resource owner.
9. **Idempotency:** identical `Idempotency-Key` in alpha/beta does not collide; alpha retry `k1→k2` with a new nonce creates only one order.
10. **Proxy/gateway:** duplicate `X-Tenant-Id`, `Host`/`:authority`, URL rewrites, JSON re-serialization, forged internal tenant headers, and cross-origin redirects.
11. **Multi-region:** test nonce store split-brain, stale key states, policy revocations, secret-manager outages, and fail-closed behavior before side effects occur.
12. **Auditing:** log category and request trace ID without logging raw secrets or expected MACs; metrics for key rotation, cross-tenant denials, resource authorization, and tenant-specific quotas.

**Completion criteria:** clearly demonstrate the chain **untrusted tenant/client/key lookup hints → exact tenant-scoped secret → server canonical request signing tenant ID → HMAC verified → shared nonce claim in tenant namespace → verified tenant+principal context → resource/tenant authorization → idempotency/business commit**. Ensure no path accepts alpha's secret as beta, no query/cache omits the tenant owner, and no key rotation/nonce reset causes replay or mixes permissions between the two tenants.

---

## Key Takeaways

In the **Multi-tenant** chapter of `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`, a **per-tenant secret** is the practice of **isolating HMAC key material by tenant**, and better yet by **tenant + client + key version**. HTTP `tenantId`/`clientId`/`keyId` fields before HMAC are merely **untrusted lookup hints**. The verifier must look up **the exact `TenantKeyRef`**, rebuild canonical bytes from the actual incoming request **including the signed tenant ID**, verify HMAC-SHA256 with the exact key, atomically claim the nonce under **tenant + authenticated client** (never reset by `keyId`), and only then construct `VerifiedTenantContext` from the verified key record. Even when authentication succeeds, the backend must still **enforce permissions and resource ownership/tenant in the database**, alongside consistent idempotency, rotation/revocation, secret injection, caching/quotas, and proxy/gateway handling to block all cross-tenant access paths.

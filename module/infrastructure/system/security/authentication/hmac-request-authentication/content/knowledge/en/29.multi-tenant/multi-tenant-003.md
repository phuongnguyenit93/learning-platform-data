# Per-Tenant Key IDs in HMAC HTTP Request Authentication

In a SaaS platform, partners sign HTTP requests with HMAC to call APIs on behalf of multiple tenants. The `X-Key-Id` header helps the server **look up the right shared secret**, yet does not prove the partner is authorized for the tenant the request targets. If the server derives the tenant from a Key ID prefix or from `X-Tenant-Id` and treats it as an authenticated identity, the system can suffer cross-tenant access flaws even when the HMAC is computed correctly.

**Per-tenant Key IDs** are a way to organize **credential namespaces and policy bindings**: each credential is issued to a specific client, tenant, and audience; the server looks up one exact credential, verifies the HMAC/timestamp/nonce, and only then constructs an authenticated principal from the registry. **Authorization** then checks whether that principal has permission on **the tenant that actually owns the resource**.

This lesson belongs to the **Multi-tenant** chapter, topic **Per-tenant Key IDs**, module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`. The module teaches designing HTTP request authentication with HMAC using a shared secret and a canonical request signing method, URI, headers, or body per the contract; verifying signatures, preventing replay with timestamps/nonces, managing rotation, testing proxies/gateways, and separating authentication from authorization. This lesson focuses on **preventing tenant confusion, cross-tenant replay, cache collisions, and BOLA/IDOR**. The fields and formats below form an **illustrative V2 contract**, not a standard applicable to every HMAC API.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish Key ID, secret, client ID, tenant hint, credential tenant, resource tenant, authenticated principal, audience, and authorization scope.
2. Compare the namespace **`(trustedAudience, keyId)`** against **`(trustedAudience, tenantNamespace, keyId)`**, stating conditions for safe usage.
3. Explain why the tenant in a path/header/host is **request selection context**, not proof of tenant ownership.
4. Include Key ID, audience, tenant hint, raw target, method, signed headers, timestamp, nonce, and body digest in canonical HMAC bytes per the contract.
5. Look up an exact credential; check `ACTIVE`, audience, scheme, and expiry; and separate authentication from per-tenant/resource authorization.
6. Design namespaces for credential caches, nonces, idempotency, rate limits, and audits to avoid cross-tenant leaks.
7. Test per-tenant key rotation/revocation, gateway/proxy rewrites, multiple regions, unavailable dependencies, and concurrent replays.
8. Read and run a self-contained **Java 17** example with HMAC-SHA256, tenant isolation, idempotency, and negative tests.

## 2. Scenario: One Client Integrating with Two Independent Tenants

Suppose `integration-7` is authorized by two customers:

```text
Trusted audience: orders-api-prod

clientId = integration-7
  |
  +-- tenant-42
  |     keyId = t42-k202611
  |     secret = Secret A
  |     scopes = orders:create
  |
  +-- tenant-99
        keyId = t99-k202611
        secret = Secret B (independent of A)
        scopes = orders:create
```

**Same client ID does not mean same tenant.** Each credential represents a separate scope; the registry must store independent tenant mappings and use a distinct secret per credential/trust domain.

Request to tenant 42:

```http
POST /v1/tenants/tenant-42/orders?channel=partner HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: t42-k202611
X-Tenant-Id: tenant-42
X-Timestamp: 2026-11-28T03:00:00Z
X-Nonce: T6sPvlJXvxAbNR24Z4XAbg
Idempotency-Key: 3e97fc94-8a32-4e02-9411-b89e88fe2cb6
X-Signature: v2=<BASE64_HMAC_SHA256>

{"sku":"BK-42","quantity":2}
```

`<BASE64_HMAC_SHA256>` is a **placeholder**, not a valid MAC. To produce a real signature, the client needs the right secret A and the matching canonical request.

Four cases must be distinguished:

| Scenario | HMAC | Correct Decision |
| --- | --- | --- |
| Tenant 42 credential signs tenant 42 request with secret A. | Valid if data is canonical. | Authentication passes; authorization allows tenant42 resource if scope permits. |
| Attacker alters path `tenant42 → tenant99` keeping old MAC. | Invalid because target is signed. | **401 authentication failure** per contract. |
| Real client knowing secret A **re-signs** a new request targeting tenant99. | Can be **valid** under tenant42 credential. | Authentication may pass, yet **403 authorization** due to tenant99 resource. |
| Client changes `X-Key-Id` `A → B` keeping signature A. | Invalid under secret/canonical B. | Reject; never fall back to trying A. |

**A valid HMAC does not mean the tenant is permitted.** Policy against the resource tenant is required **after** authentication, even when the tenant hint is signed.

## 3. Four Types of Tenant and Their Trust Levels

| Tenant Type | Example | Source | Meaning |
| --- | --- | --- | --- |
| **Claimed/requested tenant** | `X-Tenant-Id: tenant-99` | Client-asserted header. | Untrusted data; may be a signed claim, yet grants no permission by itself. |
| **Resource tenant** | `/tenants/tenant-99/orders` or DB order owner tenant. | Router/DB serving the actual resource. | Target **requiring authorization**. |
| **Credential tenant** | `tenant-42` bound to Key ID A. | Server-controlled credential registry. | Principal mapping **after successful HMAC**. |
| **Authorized effective tenant** | `tenant-42` after policy allow. | Policy outcome between principal and resource. | Exists only after authorization succeeds. |

**Audience** (`orders-api-prod`) is the target service/environment that the key is allowed to call, **not a tenant**. Credentials can be provisioned separately for billing/orders or sandbox/production.

### Is the Tenant in the URL Trustworthy?

The HTTP path is what the caller asks for, not proof the caller owns that tenant. The router may accurately parse `tenant-99`, yet must not treat the caller as tenant99's principal. For object-ID endpoints like `GET /orders/123`, the resource tenant must come from the **owner record in the DB** or another trusted data source—never rely solely on `X-Tenant-Id` from the request to decide permissions.

### A Signed Tenant Header Is Still Not Authorization

The signature proves that the party holding the secret agreed to **that string value** of the tenant in the canonical request. It **does not prove** that the secret has authority over that tenant. A client issued secret A for tenant42 can sign the literal `tenant-99` into a valid MAC for a new request. Therefore, you must **bind credential tenant, requested tenant, and actual resource tenant** by policy.

### One Client Can Be Delegated Multiple Tenants

If the business model permits cross-tenant delegation, do not hardcode `principal.tenantId == resourceTenant` everywhere. Use a **trusted authorization service/ACL/delegation grant** specifying allowed tenants, operations, resources, expiry, and revocation. The lesson's example uses **one-credential-one-tenant** to clarify boundaries; production extends policy when formal delegation exists.

## 4. Designing Key ID Namespaces

### Option A: Globally Unique Key ID Within a Trusted Audience

```text
lookupKey = (trustedAudience, keyId)
record = registry.find(lookupKey)
```

| Audience | Key ID | Tenant | Secret |
| --- | --- | --- | --- |
| `orders-api-prod` | `t42-k202611` | tenant-42 | A |
| `orders-api-prod` | `t99-k202611` | tenant-99 | B |
| `orders-api-prod` | `t42-k202702` | tenant-42 | C |
| `orders-api-sandbox` | `t42-k202611` | tenant-42 | Separate D |

Within **the same audience**, all tenants share a unique Key ID namespace. The verifier **needs no tenant hint to look up the key** prior to HMAC. It fetches one exact credential and obtains the tenant mapping from the registry after authentication. This is typically the simplest choice with the least ambiguity for multi-tenant APIs.

Key IDs should be opaque identifiers that do not carry official tenant/client/scope meaning. Examples use `t42` solely for readability in learning; **never parse prefixes to derive a principal**.

### Option B: Key ID Unique Only Within a Tenant Namespace

```text
lookupKey = (trustedAudience, resolvedTenantNamespace, keyId)
```

Two tenants can share the value `keyId=k-001` under two independent namespaces. With Design B, ensure that:

1. The tenant namespace comes from a **trusted routing policy**, or serves strictly as an **untrusted lookup hint** if initially provided by the caller; **never create a principal immediately**.
2. Both the tenant selector and Key ID are **bound inside the canonical HMAC** and the credential mapping must match.
3. After MAC verification, the principal comes from the registry; authorization still checks the **actual resource tenant** and valid delegation grants.
4. Caches, nonces, revocations, audits, and rate limits use the exact namespace—or a **unique internal `credentialId`**—to avoid collisions.
5. Never probe other tenants if lookup/MAC fails; never "scan every tenant to find a matching secret."
6. Proxies must enforce an explicit contract for tenant hostnames/authorities, routes, and caller-supplied forwarded headers.

**Note:** `Host` or HTTP/2 `:authority` is still client-sent data, though ingress may validate it and use it for a **trusted routing decision**. That does not grant tenant permissions. `X-Forwarded-Host` or `X-Original-URI` from the Internet is not inherently trustworthy; trust only values verified and overwritten by ingress or a trusted proxy.

### Design Choices and Mistakes to Avoid

```java
// WRONG: treating client-sent tenant as principal before verifying HMAC.
String claimedTenant = request.header("X-Tenant-Id");
Credential c = registry.find(claimedTenant, request.header("X-Key-Id"));
securityContext.setTenant(claimedTenant); // TENANT SPOOFING
```

The credential returned by the registry is merely **a candidate for verification**, not a license to open the tenant's DB, record an order, or mint a principal. If using Option B with a caller-supplied tenant hint, explicitly mark it as **only an untrusted selector**, and verify signature/binding and resource policy before any side effects.

## 5. Credential Registry and Tenant Isolation Invariants

Illustrative record:

| Field | Meaning |
| --- | --- |
| `audience` | Service/environment confirmed by the verifier. |
| `keyId` | Identifies exactly **one credential version** within the namespace. |
| `credentialId` | Opaque internal ID for auditing/caching/replay if needed. |
| `clientId` | Application owning the key (may span multiple tenants). |
| `tenantId` | Tenant bound to the credential from the registry; never parsed from Key ID. |
| `scheme` | Permitted signing version and algorithm. |
| `state` | `PROVISIONED`/`ACTIVE`/`REVOKED`/`EXPIRED` per policy. |
| `validFrom`/`validUntil` | Interval `[from, until)` evaluated against server clock. |
| `secretRef` | Internal reference to shared secret/vault/HSM. |
| `scopes` | Baseline entitlements; authorization still checks resources. |
| `revision` | Version for cache consistency/rotation/revocation. |

Illustrative DDL for Option A:

```sql
CREATE TABLE hmac_credentials (
    audience      VARCHAR(80) NOT NULL,
    key_id        VARCHAR(64) NOT NULL,
    credential_id VARCHAR(64) NOT NULL,
    client_id     VARCHAR(80) NOT NULL,
    tenant_id     VARCHAR(80) NOT NULL,
    scheme        VARCHAR(40) NOT NULL,
    state         VARCHAR(24) NOT NULL,
    valid_from    TIMESTAMP NOT NULL,
    valid_until   TIMESTAMP NOT NULL,
    secret_ref    VARCHAR(240) NOT NULL,
    revision      BIGINT NOT NULL,
    PRIMARY KEY (audience, key_id),
    UNIQUE (credential_id)
);
```

A real schema also needs constraints, concurrency control, tombstones, and ACLs. If using Option B, uniqueness must be `(audience, tenant_namespace, key_id)`; **never** accidentally key a cache solely by Key ID.

### Invariants That Must Never Break

- Never issue the same lookup tuple to two different credentials or tenants.
- Never recycle a revoked Key ID for a new secret in the same namespace; keep tombstones per policy.
- Secrets must be **independent** per credential/trust domain. **Signing the Key ID creates no isolation** if two tenants are issued identical secret bytes.
- Never extract algorithm/scope/tenant from Key ID suffixes; everything comes from the registry/policy.
- A credential is eligible only when `ACTIVE`, matching the trusted audience/scheme, within validity, and with both client and tenant still enabled.
- Never construct a principal from client headers; construct it only after HMAC, timestamp, and nonce all pass.
- Credential revocations and policy propagation must be enforced consistently across gateways within SLA.

## 6. Canonical HMAC Contract Must Sign the Tenant Context

In this module, HMAC verifies that the request was signed with the credential's exact shared secret and that the components in the **canonical request** were not modified. For multi-tenant systems, the signed payload should bind:

- **Key ID:** specific credential version, not principal.
- **Trusted audience:** e.g., `orders-api-prod`, determined by the verifier from controlled routes.
- **Method/raw target:** including **resource tenant** in the path and query if used by the contract.
- **`X-Tenant-Id`:** client-supplied tenant hint, signed yet still requiring authorization.
- **Timestamp/nonce:** protects freshness/replay; does not grant tenant permissions.
- **Signed `Content-Type`/`Idempotency-Key`/body digest:** prevents changing content or intent while keeping the MAC.

Illustrative contract `HMAC-SHA256-V2`:

| Component | V2 Rule Used in the Example |
| --- | --- |
| Scheme | First line `HMAC-SHA256-V2`, JCA `HmacSHA256`. |
| Audience | `orders-api-prod` from trusted verifier, **signed**. |
| Method | `POST`, exact case. |
| Raw target | `/v1/tenants/tenant-42/orders?channel=partner`, no extra normalization. |
| `Content-Type` | Single `application/json`. |
| `X-Key-Id` | ASCII lowercase `[a-z0-9][a-z0-9._-]{0,63}`. |
| `X-Tenant-Id` | ASCII lowercase tenant name `[a-z0-9][a-z0-9-]{0,31}`. |
| `X-Timestamp` | UTC `YYYY-MM-DDTHH:mm:ssZ`, fresh within ±300 seconds. |
| `X-Nonce` | Random 16-byte unpadded Base64URL, 22 characters. |
| `Idempotency-Key` | Canonical lowercase UUID; constant for the same business intent. |
| Body | SHA-256 over **raw body bytes**, lowercase hex. |
| `Content-Encoding` | Disallowed in V2 demo. |
| Canonical encoding | UTF-8, LF between lines, **no trailing LF**. |
| Signature | `v2=` + standard padded Base64 of full **32-byte** HMAC-SHA256. |

Example canonical string:

```text
HMAC-SHA256-V2
orders-api-prod
POST
/v1/tenants/tenant-42/orders?channel=partner
content-type:application/json
x-key-id:t42-k202611
x-tenant-id:tenant-42
x-timestamp:2026-11-28T03:00:00Z
x-nonce:T6sPvlJXvxAbNR24Z4XAbg
idempotency-key:3e97fc94-8a32-4e02-9411-b89e88fe2cb6
sha256:<LOWERCASE_SHA256_HEX_RAW_BODY>
```

The digest `<LOWERCASE_SHA256_HEX_RAW_BODY>` is a placeholder. Both signer and verifier must compute SHA-256 over the **exact body bytes actually sent/received**, never re-serializing JSON to force signatures to match.

\[
\begin{aligned}
D &= \operatorname{SHA256}(\mathrm{rawBodyBytes}), \\
C &= \operatorname{UTF8}(\mathrm{canonicalFieldsWithHexDigest}(D)),\\
T &= \operatorname{HMAC}_{\mathrm{SHA256}}(K_{\mathrm{keyId}}, C),\\
S &= \texttt{v2=}\Vert\operatorname{Base64}_{\mathrm{padded}}(T).
\end{aligned}
\]

**The `X-Signature` header is not included in the canonical request** to avoid circularity; meanwhile, tenant hint, target, and Key ID **must all be bound** per contract.

### Two Attack Classes Requiring Dedicated Tests

| Action | MAC | Mandatory Result |
| --- | --- | --- |
| Attacker changes `X-Tenant-Id: tenant-42` to `tenant-99`, keeping signature A. | Mismatch. | Reject authentication; emit no principal. |
| Attacker changes URI to `/tenants/tenant-99/orders`, keeping signature A. | Mismatch. | Reject authentication. |
| Attacker changes Key ID `A` to `B`, keeping signature A. | Mismatch under canonical/secret B. | Reject; never fall back to secret A. |
| Client holding **valid secret A** signs a **new request** targeting tenant99. | May match secret A. | Authenticated as tenant42; **authorization rejects 403** for tenant99. |
| Client signs path tenant42 yet header tenant99. | HMAC may pass if client signed both. | Reject mismatched tenant selectors; never pick first/last. |
| Client with secret for tenant99 sends `X-Client-Id: admin`. | May match secret B. | Principal remains strictly B from registry; no header privilege escalation. |

**Signing the tenant ID does not replace authorization.** MAC binds the caller's assertions; tenant permissions are decided by the server.

### Raw Target and Proxy Rewrites

If the gateway receives `/external/tenant-42/orders` while the backend handles `/v1/tenants/tenant-42/orders`, select **one trust boundary** to verify before rewriting or pass a protected trusted original-target/effective-route mapping. Never accept a client-sent `X-Original-URI` to "explain" a signature.

Never try multiple path/casing/URL-decoding/query-sorting/JSON-whitespace variations until a MAC matches. If canonicalization changes, publish a new contract/version and test migration under strict control.

## 7. Verification and Tenant Authorization Flow

```mermaid
flowchart TD
    A["HTTP ingress: method/raw target/header/body"] --> B{"Framing + signed headers unique?"}
    B -->|No| X["Rejected / no principal"]
    B -->|Yes| C["Resolve trusted audience, resource route"]
    C --> D["Validate key ID + tenant hint grammar"]
    D --> E["Exact registry lookup (audience, keyId)"]
    E --> F{"Credential ACTIVE, scheme, validity?"}
    F -->|No| X
    F -->|Unavailable| U["Unavailable / fail closed"]
    F -->|Yes| G["Canonical HMAC verify with selected secret"]
    G --> H{"MAC valid and signed timestamp fresh?"}
    H -->|No| X
    H -->|Yes| I{"Signed tenant hint equals path selector?"}
    I -->|No| X
    I -->|Yes| J["Atomic nonce claim"]
    J -->|Replay| X
    J -->|Store unavailable| U
    J -->|Claimed| K["Authenticated principal from registry"]
    K --> L{"Authorized for resource tenant + scope?"}
    L -->|No| Y["403 Forbidden / no side effect"]
    L -->|Yes| M["Idempotency scoped by trusted principal + tenant"]
    M --> N["Business handler"]
```

**Critical order of defenses:**

1. The HTTP adapter blocks **duplicate security headers**, CRLF injection, request smuggling, raw path/query ambiguity, and oversized bodies. A simple `RequestView` cannot detect duplicates after a framework has already merged headers.
2. The verifier determines the **trusted audience** from validated deployment/route config—never from a client's `X-Audience`.
3. `X-Key-Id` is an **unauthenticated lookup hint**. Select exactly one credential in the registry; never "try keys until HMAC matches."
4. The credential must be `ACTIVE` with matching audience, scheme, and validity. If the key is missing or `REVOKED`, issue no principal.
5. The MAC must pass over the signed canonical fields, with strict Base64 tag decoding and full raw-tag comparison via `MessageDigest.isEqual`.
6. The signed timestamp must fall within the freshness window, and the signed nonce must be atomically claimed after valid MAC.
7. Conflicting tenant hints/paths must be rejected per contract. Even when both match **tenant99**, a tenant42 credential can still authenticate; **authorization** must catch the mismatch and block it.
8. The backend reads the **actual** tenant/resource owner during authorization—never rely solely on a hint or Key ID prefix.
9. Business logic and idempotency run **after** authentication and authorization; never return a cross-tenant cached response before checking permissions.

### Authentication, Authorization, and Business Logic Seeing Different Tenants

Suppose a client authenticates as `integration-7 / tenant-42` yet sends a validly signed request targeting `tenant-99`. The verifier may return:

```text
Authenticated(
  clientId = integration-7,
  tenantId = tenant-42,
  keyId = t42-k202611,
  scheme = HMAC-SHA256-V2
)
```

The authorization layer must compare `principal.tenantId` against **`resourceTenant=tenant-99`** or check a trusted delegation grant. If unauthorized, return `403`, **never read or write tenant99 data**, never create an order, and never read tenant99's idempotency response.

When a resource is identified by an object ID that omits the tenant, look up the **true owner** in the database and enforce BOLA/IDOR checks, even if the caller sets `X-Tenant-Id` equal to the principal's tenant.

## 8. Namespaces for Credential Caches, Nonces, and Idempotency

It is not only the registry that requires tenant separation. Supporting stores can also create **cross-tenant collisions** if keyed incompletely.

| Store / Concept | Recommended Scope | Risk If Mis-Scoped |
| --- | --- | --- |
| Credential lookup Type A | `(trustedAudience, keyId)` | Same ID in sandbox/prod picks wrong secret. |
| Credential lookup Type B | `(audience, tenantNamespace, keyId)` | Two tenants with colliding Key IDs read wrong record. |
| Credential positive/negative cache | Exact lookup tuple + revision/state/expiry. | Cached `ACTIVE` after revocation or wrong tenant key. |
| Nonce replay store | `(audience, credentialIdentity, nonce)` or principal after HMAC per contract. | Replay slips through or nonces collide across credentials. |
| Idempotency store | `(audience, authenticatedClientId, authenticatedTenantId, Idempotency-Key)`. | Reading wrong cached response or creating duplicates after rotation. |
| Authorization cache | Principal, actual resource tenant, action, policy version. | Reusing an `ALLOW` decision for another tenant. |
| Post-auth per-tenant quota | Verified client/tenant/route. | One tenant exhausts another's quota or bypasses limits. |
| Audit/metrics | Route code, outcome, masked tenant/credential alias with ACL. | Exposing tenant list or high-cardinality flooding. |

### Nonce Namespace

You can use:

```text
replay:v2:<trustedAudience>:<credentialId>:<nonce>
```

`credentialId` is a unique internal ID within the trust domain. If Key IDs use tenant-local namespaces, **never** use `replay:<keyId>:<nonce>` because tenants can collide.

Another contract may use `(authenticatedPrincipal, nonce)` to prevent nonce reuse **across rotation**. This is a threat-model choice; ensure HMAC is verified before using the principal to claim. Never treat a client-supplied tenant header as a "trusted" replay namespace before authentication.

With freshness `now - 300s ≤ signedTimestamp ≤ now + 300s`, retain the nonce until at least:

```text
nonceExpiresAt = signedTimestamp + allowedPastSeconds + safetyMarginSeconds
```

A future timestamp can be accepted from `T - 300s` to `T + 300s`. A TTL of only 300 seconds from claim time **can expire before the signature stops being fresh**. Claims must be atomic on the appropriate topology and fail closed when the store is unavailable.

### Scoping Idempotency by Authenticated Tenant

Partner `integration-7` uses the same `Idempotency-Key` `K` across two tenants:

```text
(orders-api-prod, integration-7, tenant-42, K) -> order-101
(orders-api-prod, integration-7, tenant-99, K) -> order-202
```

Outcomes are **independent** because the tenants differ. Yet when tenant42 rotates `t42-k202611 → t42-k202702` and retries intent `K`, the scope **does not** change merely because Key ID changed, so it must return `order-101` if the fingerprint matches and authorization passes.

The request fingerprint can include method, canonical resource target, media type, and SHA-256(raw body)—**excluding Key ID, signature, and nonce**. Real systems need unique constraints, transactions/outbox, and recovery; an in-memory `HashMap` is strictly illustrative.

**Never return a cached response before authn/authz.** If a tenant42 caller sends tenant99's `K`, the caller's HMAC might pass, yet tenant99 permission is still absent.

## 9. Rotation, Revocation, and Tenant Offboarding

Multi-tenancy is an axis orthogonal to credential lifecycle. For example:

```text
clientId = integration-7

Tenant 42:
  t42-k202611 = ACTIVE -> REVOKED
  t42-k202702 = ACTIVE (new secret, same principal tenant42)

Tenant 99:
  t99-k202611 = ACTIVE (unaffected)
```

| Decision | Scope | Mandatory Test |
| --- | --- | --- |
| Revoke `t42-k202611` | One tenant42 credential. | A fails, tenant42's B stays `ACTIVE`, tenant99 is unaffected. |
| Disable tenant42 | All tenant42 credentials/grants per policy. | Old/new keys of tenant42 fail; tenant99 unaffected unless policy extends. |
| Disable entire client `integration-7` | All client credentials across tenants. | Both tenant42 and tenant99 are blocked. |
| Revoke `orders:create` scope | Action/resource authorization. | Authentication may pass; order creation must return `403`. |
| Tenant42 rotation | New Key ID + independent new secret, time-bounded overlap. | Client signer picks pair atomically; retry of same intent creates no duplicate. |
| Tenant42 credential compromised | Emergency revocation of exact scope. | Fresh timestamp/nonce **cannot rescue a revoked key**. |

**Never "move" an `ACTIVE` credential to another tenant by editing its `tenantId` field.** If ownership/delegation must change, provision a new credential with the appropriate scope/audience, revoke the old one, and audit the migration. Recycling Key IDs or secrets makes caches, audits, and replay namespaces ambiguous.

### Tenant-Level Cache Invalidation and Enforcement SLA

In a cluster, gateway A may cache `t42-k202611=ACTIVE` while gateway B has received `REVOKED`. Updating the registry **does not mean** every gateway enforces it immediately. Bounded TTLs, invalidation/revisions, watermarks/reconciliation, and a **measured revocation enforcement SLA** are required. Test revoked keys across **all gateways**, not just one node.

If the registry or secret manager is unavailable, the verifier must never fall back to another Key ID, another tenant, or unauthenticated access. An offline policy cache may be designed for a specific threat model, yet its revocation/consistency risks must be analyzed, and it must never claim to "fail closed" if it accepts stale `ACTIVE` records beyond policy bounds.

## 10. Java 17: Per-Tenant Key ID, HMAC, and Cross-Tenant Authorization

The program below is a **self-contained Java 17 demo** requiring no Spring/Redis/frameworks. It models a **globally unique Key ID namespace within an audience**, where two tenants can share **the same `clientId` yet possess independent credentials and secrets**.

The demo includes:

- `CredentialRegistry` looking up exactly one `(trustedAudience, keyId)`; never looking up by caller-supplied `X-Tenant-Id`.
- `Credential` holding tenant, client, audience, scheme, state, validity, scopes, and revision from a trusted source.
- `SignedRequest` holding `X-Tenant-Id`, Key ID, raw target, timestamp, nonce, signed `Idempotency-Key`, and raw body; HTTP ingress **is assumed to have already blocked duplicate headers and malformed framing**.
- HMAC-SHA256 V2 following the canonical contract in Section 6; comparing raw bytes with `MessageDigest.isEqual`, **never trying another secret**.
- `Authenticated` issued only when MAC, freshness, tenant selector consistency, and nonce all pass; principal comes from the registry.
- `Gateway` verifying **resource tenant from path** against the authenticated principal, and checking `orders:create` scope **after** authentication.
- `IdempotentOrders` scoped by `(audience, clientId, tenantId, idempotencyKey)`, since Key ID may change during rotation.
- Negative tests: cross-tenant valid MAC returning `403`, altering tenant header/path keeping signature, mixed pairs, duplicate Key IDs, revoked keys, tenant suspension, client disabling, registry/nonce outages, and concurrent replays.
- `LocalNonceStore` and `IdempotentOrders` are atomic **only within one JVM**; distributed systems require shared stores/transactions.

### Complete Source Code

Save as `TenantKeyIdHmacDemo.java`:

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeParseException;
import java.util.Arrays;
import java.util.Base64;
import java.util.HashMap;
import java.util.HashSet;
import java.util.HexFormat;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class TenantKeyIdHmacDemo {
    private static final String SCHEME = "HMAC-SHA256-V2";
    private static final String AUDIENCE = "orders-api-prod";
    private static final String SANDBOX = "orders-api-sandbox";
    private static final String CONTENT_TYPE = "application/json";
    private static final String SIGNATURE_PREFIX = "v2=";
    private static final long WINDOW_SECONDS = 300;
    private static final long NONCE_MARGIN_SECONDS = 30;

    private static final Pattern RESOURCE_TARGET = Pattern.compile(
            "^/v1/tenants/([a-z0-9][a-z0-9-]{0,31})"
                    + "/orders\\?channel=partner$");

    private TenantKeyIdHmacDemo() {}

    public enum KeyState { ACTIVE, REVOKED }

    public enum AuthStatus {
        AUTHENTICATED, BAD_REQUEST, INVALID_CREDENTIAL,
        INVALID_SIGNATURE, NOT_FRESH, TENANT_SELECTOR_MISMATCH,
        NONCE_REPLAY, UNAVAILABLE
    }

    public record Principal(
            String clientId, String tenantId, Set<String> scopes) {
        public Principal {
            scopes = Set.copyOf(scopes);
        }
    }

    public record AuthResult(
            AuthStatus status, Principal principal,
            String credentialId) {
        public AuthResult {
            if ((status == AuthStatus.AUTHENTICATED)
                    != (principal != null && credentialId != null)) {
                throw new IllegalArgumentException(
                        "Principal may exist only after authentication");
            }
        }
        public static AuthResult deny(AuthStatus reason) {
            return new AuthResult(reason, null, null);
        }
        public static AuthResult allow(
                Principal principal, String credentialId) {
            return new AuthResult(
                    AuthStatus.AUTHENTICATED, principal, credentialId);
        }
    }

    public record Credential(
            String keyId, String clientId, String tenantId,
            String audience, String scheme, KeyState state,
            Instant validFrom, Instant validUntil,
            long revision, byte[] secret, Set<String> scopes) {
        public Credential {
            if (state == KeyState.ACTIVE
                    && (secret == null || secret.length < 32)) {
                throw new IllegalArgumentException(
                        "Demo ACTIVE key must contain 32+ bytes");
            }
            secret = secret == null ? null : secret.clone();
            scopes = Set.copyOf(scopes);
        }
        @Override
        public byte[] secret() {
            return secret == null ? null : secret.clone();
        }
        @Override
        public String toString() {
            return "Credential[REDACTED]";
        }
        Credential revokedCopy() {
            return new Credential(
                    keyId, clientId, tenantId, audience, scheme,
                    KeyState.REVOKED, validFrom, validUntil,
                    revision + 1, null, scopes);
        }
    }

    public record SigningCredential(String keyId, byte[] secret) {
        public SigningCredential {
            secret = secret.clone();
        }
        @Override
        public byte[] secret() {
            return secret.clone();
        }
        @Override
        public String toString() {
            return "SigningCredential[REDACTED]";
        }
    }

    public record SignedRequest(
            String method, String rawTarget, String contentType,
            boolean contentEncodingPresent, String keyId,
            String tenantHint, String timestamp, String nonce,
            String idempotencyKey, byte[] rawBody, String signature) {
        public SignedRequest {
            if (rawBody != null) {
                rawBody = rawBody.clone();
            }
        }
        @Override
        public byte[] rawBody() {
            return rawBody == null ? null : rawBody.clone();
        }
        @Override
        public String toString() {
            return "SignedRequest[REDACTED]";
        }
    }

    public record RegistryKey(String audience, String keyId) {}

    public static class RegistryUnavailable extends Exception {}
    public static class NonceUnavailable extends Exception {}

    public interface CredentialRegistry {
        Credential find(String audience, String keyId)
                throws RegistryUnavailable;
        boolean isEnabled(String clientId, String tenantId)
                throws RegistryUnavailable;
    }

    /** Simulated registry without distribution or stale caching. */
    public static final class LocalRegistry
            implements CredentialRegistry {
        private final Map<RegistryKey, Credential> records =
                new HashMap<>();
        private final Set<String> disabledClients = new HashSet<>();
        private final Set<String> disabledTenants = new HashSet<>();
        private boolean online = true;
        private int lookupCount = 0;

        public synchronized void register(Credential c) {
            RegistryKey key = new RegistryKey(c.audience(), c.keyId());
            if (records.containsKey(key)) {
                throw new IllegalStateException(
                        "Duplicate Key ID in an audience");
            }
            records.put(key, c);
        }

        public synchronized void revoke(
                String audience, String keyId) {
            RegistryKey key = new RegistryKey(audience, keyId);
            Credential old = records.get(key);
            if (old == null) {
                throw new IllegalArgumentException("Unknown key");
            }
            if (old.state() == KeyState.REVOKED) {
                return;
            }
            records.put(key, old.revokedCopy());
        }

        public synchronized void disableTenant(String tenantId) {
            disabledTenants.add(tenantId);
        }

        public synchronized void disableClient(String clientId) {
            disabledClients.add(clientId);
        }

        public synchronized void setOnline(boolean online) {
            this.online = online;
        }

        @Override
        public synchronized Credential find(
                String audience, String keyId)
                throws RegistryUnavailable {
            lookupCount++;
            if (!online) {
                throw new RegistryUnavailable();
            }
            return records.get(new RegistryKey(audience, keyId));
        }

        @Override
        public synchronized boolean isEnabled(
                String clientId, String tenantId)
                throws RegistryUnavailable {
            if (!online) {
                throw new RegistryUnavailable();
            }
            return !disabledClients.contains(clientId)
                    && !disabledTenants.contains(tenantId);
        }

        public synchronized int lookups() {
            return lookupCount;
        }
    }

    public interface NonceStore {
        boolean claim(String key, Instant expiresAt, Instant now)
                throws NonceUnavailable;
    }

    /** synchronized is atomic only within a single demo JVM. */
    public static final class LocalNonceStore
            implements NonceStore {
        private final Map<String, Instant> claimed = new HashMap<>();

        @Override
        public synchronized boolean claim(
                String key, Instant expiresAt, Instant now) {
            claimed.entrySet().removeIf(
                    entry -> !entry.getValue().isAfter(now));
            if (!expiresAt.isAfter(now) || claimed.containsKey(key)) {
                return false;
            }
            claimed.put(key, expiresAt);
            return true;
        }
    }

    private static boolean validKeyId(String keyId) {
        return keyId != null
                && keyId.matches("[a-z0-9][a-z0-9._-]{0,63}");
    }

    private static boolean validTenantId(String tenantId) {
        return tenantId != null
                && tenantId.matches("[a-z0-9][a-z0-9-]{0,31}");
    }

    private static String resourceTenant(String rawTarget) {
        if (rawTarget == null) {
            return null;
        }
        Matcher matcher = RESOURCE_TARGET.matcher(rawTarget);
        return matcher.matches() ? matcher.group(1) : null;
    }

    private static boolean validIdempotencyKey(String key) {
        if (key == null || key.length() != 36) {
            return false;
        }
        try {
            return UUID.fromString(key).toString().equals(key);
        } catch (IllegalArgumentException malformed) {
            return false;
        }
    }

    private static String newNonce(SecureRandom random) {
        byte[] bytes = new byte[16];
        random.nextBytes(bytes);
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(bytes);
    }

    private static boolean validNonce(String nonce) {
        if (nonce == null || nonce.length() != 22) {
            return false;
        }
        try {
            byte[] bytes = Base64.getUrlDecoder().decode(nonce);
            return bytes.length == 16
                    && Base64.getUrlEncoder().withoutPadding()
                            .encodeToString(bytes).equals(nonce);
        } catch (IllegalArgumentException malformed) {
            return false;
        }
    }

    private static Instant parseTimestamp(String timestamp) {
        if (timestamp == null || !timestamp.matches(
                "[0-9]{4}-[0-9]{2}-[0-9]{2}T"
                + "[0-9]{2}:[0-9]{2}:[0-9]{2}Z")) {
            throw new IllegalArgumentException("Invalid timestamp");
        }
        try {
            Instant value = Instant.parse(timestamp);
            if (!value.toString().equals(timestamp)) {
                throw new IllegalArgumentException(
                        "Timestamp is not canonical");
            }
            return value;
        } catch (DateTimeParseException malformed) {
            throw new IllegalArgumentException(
                    "Timestamp could not be parsed", malformed);
        }
    }

    private static boolean validShape(SignedRequest r) {
        if (r == null || !"POST".equals(r.method())
                || resourceTenant(r.rawTarget()) == null
                || !CONTENT_TYPE.equals(r.contentType())
                || r.contentEncodingPresent()
                || !validKeyId(r.keyId())
                || !validTenantId(r.tenantHint())
                || !validNonce(r.nonce())
                || !validIdempotencyKey(r.idempotencyKey())
                || r.rawBody() == null
                || r.rawBody().length > 8192) {
            return false;
        }
        try {
            parseTimestamp(r.timestamp());
            return true;
        } catch (IllegalArgumentException invalid) {
            return false;
        }
    }

    private static String sha256Hex(byte[] rawBody)
            throws GeneralSecurityException {
        return HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(rawBody));
    }

    private static byte[] canonicalBytes(
            String audience, SignedRequest r)
            throws GeneralSecurityException {
        String canonical = String.join("\n",
                SCHEME, audience, r.method(), r.rawTarget(),
                "content-type:" + r.contentType(),
                "x-key-id:" + r.keyId(),
                "x-tenant-id:" + r.tenantHint(),
                "x-timestamp:" + r.timestamp(),
                "x-nonce:" + r.nonce(),
                "idempotency-key:" + r.idempotencyKey(),
                "sha256:" + sha256Hex(r.rawBody()));
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] hmac(byte[] secret, byte[] canonical)
            throws GeneralSecurityException {
        // 32-byte secret is this demo's provisioning policy, not a
        // mandatory constraint enforced by every JCA provider.
        if (secret == null || secret.length < 32) {
            throw new GeneralSecurityException(
                    "Invalid HMAC key provisioning");
        }
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(canonical);
    }

    private static byte[] decodeTag(String signature) {
        if (signature == null || signature.length() != 47
                || !signature.startsWith(SIGNATURE_PREFIX)) {
            return null;
        }
        String encoded = signature.substring(
                SIGNATURE_PREFIX.length());
        if (!encoded.matches("[A-Za-z0-9+/]{43}=")) {
            return null;
        }
        try {
            byte[] raw = Base64.getDecoder().decode(encoded);
            return raw.length == 32
                    && Base64.getEncoder().encodeToString(raw)
                            .equals(encoded) ? raw : null;
        } catch (IllegalArgumentException invalid) {
            return null;
        }
    }

    /**
     * Signer creating test fixtures. Passes the same keyId+secret snapshot
     * into both the header and HMAC rather than reading two separate config fields.
     */
    public static SignedRequest signForTest(
            SigningCredential pair, String target, String tenantHint,
            String timestamp, String nonce, String intent, byte[] body)
            throws GeneralSecurityException {
        SignedRequest unsigned = new SignedRequest(
                "POST", target, CONTENT_TYPE, false, pair.keyId(),
                tenantHint, timestamp, nonce, intent, body, null);
        if (!validShape(unsigned)) {
            throw new IllegalArgumentException("Invalid fixture");
        }
        byte[] secretCopy = pair.secret();
        try {
            String signature = SIGNATURE_PREFIX
                    + Base64.getEncoder().encodeToString(
                        hmac(secretCopy, canonicalBytes(
                                AUDIENCE, unsigned)));
            return new SignedRequest(
                    unsigned.method(), unsigned.rawTarget(),
                    unsigned.contentType(), false, unsigned.keyId(),
                    unsigned.tenantHint(), unsigned.timestamp(),
                    unsigned.nonce(), unsigned.idempotencyKey(),
                    unsigned.rawBody(), signature);
        } finally {
            Arrays.fill(secretCopy, (byte) 0); // Best effort.
        }
    }

    public static final class Verifier {
        private final String trustedAudience;
        private final CredentialRegistry registry;
        private final NonceStore nonces;
        private final Clock clock;

        public Verifier(
                String trustedAudience, CredentialRegistry registry,
                NonceStore nonces, Clock clock) {
            this.trustedAudience = trustedAudience;
            this.registry = registry;
            this.nonces = nonces;
            this.clock = clock;
        }

        public AuthResult authenticate(SignedRequest request) {
            if (!validShape(request)) {
                return AuthResult.deny(AuthStatus.BAD_REQUEST);
            }

            Credential credential;
            Instant now = clock.instant();
            try {
                // Key ID is a lookup hint, NOT an authenticated tenant.
                // Do NOT use request.tenantHint() for this lookup.
                credential = registry.find(
                        trustedAudience, request.keyId());
                if (credential == null
                        || credential.state() != KeyState.ACTIVE
                        || !SCHEME.equals(credential.scheme())
                        || !trustedAudience.equals(
                                credential.audience())
                        || !request.keyId().equals(credential.keyId())
                        || now.isBefore(credential.validFrom())
                        || !now.isBefore(credential.validUntil())
                        || !registry.isEnabled(
                                credential.clientId(),
                                credential.tenantId())) {
                    return AuthResult.deny(
                            AuthStatus.INVALID_CREDENTIAL);
                }
            } catch (RegistryUnavailable unavailable) {
                return AuthResult.deny(AuthStatus.UNAVAILABLE);
            }

            byte[] supplied = decodeTag(request.signature());
            if (supplied == null) {
                return AuthResult.deny(AuthStatus.INVALID_SIGNATURE);
            }

            byte[] secretCopy = credential.secret();
            try {
                byte[] expected = hmac(secretCopy,
                        canonicalBytes(trustedAudience, request));
                if (!MessageDigest.isEqual(expected, supplied)) {
                    // Never try another credential or tenant.
                    return AuthResult.deny(
                            AuthStatus.INVALID_SIGNATURE);
                }
            } catch (GeneralSecurityException cryptoUnavailable) {
                return AuthResult.deny(AuthStatus.UNAVAILABLE);
            } finally {
                if (secretCopy != null) {
                    Arrays.fill(secretCopy, (byte) 0);
                }
            }

            Instant signedTime = parseTimestamp(request.timestamp());
            if (signedTime.isBefore(
                        now.minusSeconds(WINDOW_SECONDS))
                    || signedTime.isAfter(
                        now.plusSeconds(WINDOW_SECONDS))) {
                return AuthResult.deny(AuthStatus.NOT_FRESH);
            }

            // Both values have valid grammar; after verified MAC
            // require two client-supplied selectors to be consistent.
            if (!request.tenantHint().equals(
                    resourceTenant(request.rawTarget()))) {
                return AuthResult.deny(
                        AuthStatus.TENANT_SELECTOR_MISMATCH);
            }

            // Scope replay by trusted audience + globally unique keyId.
            // Tenant-local key IDs would require credentialId/namespace.
            String replayKey = "replay:v2:" + trustedAudience
                    + ":" + credential.keyId() + ":"
                    + request.nonce();
            Instant expires = signedTime.plusSeconds(
                    WINDOW_SECONDS + NONCE_MARGIN_SECONDS);
            try {
                if (!nonces.claim(replayKey, expires, now)) {
                    return AuthResult.deny(AuthStatus.NONCE_REPLAY);
                }
            } catch (NonceUnavailable unavailable) {
                return AuthResult.deny(AuthStatus.UNAVAILABLE);
            }

            // Publish identity ONLY after signature/freshness/replay.
            return AuthResult.allow(
                    new Principal(
                            credential.clientId(),
                            credential.tenantId(),
                            credential.scopes()),
                    credential.keyId());
        }
    }

    public record Response(int status, String body, boolean reused) {}

    public record IntentScope(
            String audience, String clientId,
            String tenantId, String idempotencyKey) {}

    private record Saved(String fingerprint, Response result) {}

    /**
     * Educational only: no durability or transaction across JVMs.
     */
    public static final class IdempotentOrders {
        private final Map<IntentScope, Saved> completed =
                new HashMap<>();
        private int committed = 0;

        public synchronized Response create(
                String audience, Principal principal, SignedRequest r) {
            IntentScope scope = new IntentScope(
                    audience, principal.clientId(),
                    principal.tenantId(), r.idempotencyKey());
            String fingerprint;
            try {
                fingerprint = String.join("\n",
                        r.method(), r.rawTarget(),
                        r.contentType(), sha256Hex(r.rawBody()));
            } catch (GeneralSecurityException unavailable) {
                throw new IllegalStateException(
                        "Digest provider unavailable");
            }
            Saved previous = completed.get(scope);
            if (previous != null) {
                if (!previous.fingerprint().equals(fingerprint)) {
                    return new Response(
                            409, "{\"error\":\"intent_conflict\"}", false);
                }
                return new Response(
                        previous.result().status(),
                        previous.result().body(), true);
            }

            int id = ++committed;
            Response created = new Response(
                    201, "{\"orderId\":" + id + "}", false);
            completed.put(scope, new Saved(fingerprint, created));
            return created;
        }

        public synchronized int committed() {
            return committed;
        }
    }

    public static final class Gateway {
        private final String trustedAudience;
        private final Verifier verifier;
        private final IdempotentOrders orders;

        public Gateway(String trustedAudience,
                Verifier verifier, IdempotentOrders orders) {
            this.trustedAudience = trustedAudience;
            this.verifier = verifier;
            this.orders = orders;
        }

        public Response handle(SignedRequest request) {
            AuthResult auth = verifier.authenticate(request);
            if (auth.status() != AuthStatus.AUTHENTICATED) {
                int status = auth.status() == AuthStatus.UNAVAILABLE
                        ? 503
                        : (auth.status() == AuthStatus.BAD_REQUEST
                                || auth.status()
                                    == AuthStatus.TENANT_SELECTOR_MISMATCH)
                            ? 400 : 401;
                return new Response(
                        status,
                        "{\"error\":\"authentication_failed\"}", false);
            }

            // REAL resource tenant is parsed from the route, not
            // inferred from the keyId or a client identity header.
            String requestedTenant =
                    resourceTenant(request.rawTarget());
            Principal principal = auth.principal();
            if (!principal.tenantId().equals(requestedTenant)
                    || !principal.scopes().contains("orders:create")) {
                return new Response(
                        403, "{\"error\":\"forbidden\"}", false);
            }

            // Only after authn/authz, access tenant-scoped cached result.
            return orders.create(
                    trustedAudience, principal, request);
        }
    }

    private static void expectStatus(
            int status, Response response, String scenario) {
        if (response.status() != status) {
            throw new AssertionError(scenario + ": expected "
                    + status + ", got " + response.status());
        }
    }

    private static SignedRequest request(
            SigningCredential pair, String tenant,
            String timestamp, String nonce, String intent, byte[] body)
            throws GeneralSecurityException {
        String target = "/v1/tenants/" + tenant
                + "/orders?channel=partner";
        return signForTest(
                pair, target, tenant, timestamp, nonce, intent, body);
    }

    public static void main(String[] args) throws Exception {
        // FAKE test keys, independently provisioned per credential.
        byte[] secret42 = new byte[32];
        byte[] secret42New = new byte[32];
        byte[] secret99 = new byte[32];
        byte[] secretReadOnly = new byte[32];
        Arrays.fill(secret42, (byte) 0x41);
        Arrays.fill(secret42New, (byte) 0x42);
        Arrays.fill(secret99, (byte) 0x63);
        Arrays.fill(secretReadOnly, (byte) 0x64);

        SigningCredential pair42 = new SigningCredential(
                "t42-k202611", secret42);
        SigningCredential pair42New = new SigningCredential(
                "t42-k202702", secret42New);
        SigningCredential pair99 = new SigningCredential(
                "t99-k202611", secret99);
        SigningCredential pairReadOnly = new SigningCredential(
                "t42-readonly", secretReadOnly);

        Instant from = Instant.parse("2026-01-01T00:00:00Z");
        Instant until = Instant.parse("2028-01-01T00:00:00Z");
        String client = "integration-7";
        Credential key42 = new Credential(
                pair42.keyId(), client, "tenant-42",
                AUDIENCE, SCHEME, KeyState.ACTIVE,
                from, until, 1L, secret42,
                Set.of("orders:create"));
        Credential key42New = new Credential(
                pair42New.keyId(), client, "tenant-42",
                AUDIENCE, SCHEME, KeyState.ACTIVE,
                from, until, 1L, secret42New,
                Set.of("orders:create"));
        Credential key99 = new Credential(
                pair99.keyId(), client, "tenant-99",
                AUDIENCE, SCHEME, KeyState.ACTIVE,
                from, until, 1L, secret99,
                Set.of("orders:create"));
        Credential readOnly = new Credential(
                pairReadOnly.keyId(), client, "tenant-42",
                AUDIENCE, SCHEME, KeyState.ACTIVE,
                from, until, 1L, secretReadOnly,
                Set.of("orders:read"));

        LocalRegistry registry = new LocalRegistry();
        registry.register(key42);
        registry.register(key42New);
        registry.register(key99);
        registry.register(readOnly);
        Clock clock = Clock.fixed(
                Instant.parse("2026-11-28T03:00:30Z"),
                ZoneOffset.UTC);
        SecureRandom random = new SecureRandom();
        LocalNonceStore nonces = new LocalNonceStore();
        IdempotentOrders orders = new IdempotentOrders();
        Verifier verifier = new Verifier(
                AUDIENCE, registry, nonces, clock);
        Gateway gateway = new Gateway(AUDIENCE, verifier, orders);

        String timestamp = "2026-11-28T03:00:00Z";
        byte[] body = "{\"sku\":\"BK-42\",\"quantity\":2}"
                .getBytes(StandardCharsets.UTF_8);
        String intent = UUID.randomUUID().toString();

        // Tenant42: one business commit.
        SignedRequest first42 = request(
                pair42, "tenant-42", timestamp,
                newNonce(random), intent, body);
        Response r42 = gateway.handle(first42);
        expectStatus(201, r42, "tenant42 initial");
        if (r42.reused() || orders.committed() != 1) {
            throw new AssertionError("Tenant42 initial commit");
        }

        // Replaying the SAME signed request cannot bypass nonce check.
        expectStatus(401,
                gateway.handle(first42), "same request replay");

        // Fresh attempt with SAME intent in tenant42: reused result.
        SignedRequest retry42 = request(
                pair42, "tenant-42", timestamp,
                newNonce(random), intent, body);
        Response reused42 = gateway.handle(retry42);
        expectStatus(201, reused42, "tenant42 retry");
        if (!reused42.reused() || orders.committed() != 1) {
            throw new AssertionError("Idempotency scope within tenant42");
        }

        // SAME clientId and SAME intent string, but DIFFERENT tenant:
        // must be a separate business result with no data disclosure.
        SignedRequest first99 = request(
                pair99, "tenant-99", timestamp,
                newNonce(random), intent, body);
        Response r99 = gateway.handle(first99);
        expectStatus(201, r99, "tenant99 separate scope");
        if (r99.reused()
                || r99.body().equals(r42.body())
                || orders.committed() != 2) {
            throw new AssertionError("Cross-tenant cached response leak");
        }

        // Key42 can correctly HMAC-sign a NEW request to tenant99.
        // Authentication may succeed, but authorization must return 403.
        SignedRequest unauthorized = request(
                pair42, "tenant-99", timestamp,
                newNonce(random), intent, body);
        expectStatus(403, gateway.handle(unauthorized),
                "valid HMAC but wrong resource tenant");
        if (orders.committed() != 2) {
            throw new AssertionError("Unauthorized business side effect");
        }

        // Consistent signed tenant header and path is also required.
        SignedRequest inconsistent = signForTest(
                pair42,
                "/v1/tenants/tenant-99/orders?channel=partner",
                "tenant-42", timestamp, newNonce(random), intent, body);
        expectStatus(400, gateway.handle(inconsistent),
                "signed path/hint mismatch");

        // Tamper signed tenant header but keep original MAC.
        SignedRequest changedHint = new SignedRequest(
                first42.method(), first42.rawTarget(),
                first42.contentType(), false, first42.keyId(),
                "tenant-99", first42.timestamp(), first42.nonce(),
                first42.idempotencyKey(), first42.rawBody(),
                first42.signature());
        expectStatus(401, gateway.handle(changedHint),
                "tampered signed tenant hint");

        // Tamper signed path only; retain signed header/MAC.
        SignedRequest changedPath = new SignedRequest(
                first42.method(),
                "/v1/tenants/tenant-99/orders?channel=partner",
                first42.contentType(), false, first42.keyId(),
                first42.tenantHint(), first42.timestamp(),
                first42.nonce(), first42.idempotencyKey(),
                first42.rawBody(), first42.signature());
        expectStatus(401, gateway.handle(changedPath),
                "tampered signed resource target");

        // Swap key ID but keep old signature: no secret fallback.
        SignedRequest swappedId = new SignedRequest(
                first42.method(), first42.rawTarget(),
                first42.contentType(), false, pair99.keyId(),
                first42.tenantHint(), first42.timestamp(),
                first42.nonce(), first42.idempotencyKey(),
                first42.rawBody(), first42.signature());
        expectStatus(401, gateway.handle(swappedId),
                "swapped Key ID");

        // Client signing under ID99 but using secret42 must fail.
        SigningCredential wrongPair = new SigningCredential(
                pair99.keyId(), secret42);
        SignedRequest mixedPair = request(
                wrongPair, "tenant-99", timestamp,
                newNonce(random), intent, body);
        expectStatus(401, gateway.handle(mixedPair),
                "mixed Key ID and secret");

        // Malformed Key ID is rejected BEFORE touching registry.
        SignedRequest malformedId = new SignedRequest(
                first42.method(), first42.rawTarget(),
                first42.contentType(), false, "../tenant-root",
                first42.tenantHint(), first42.timestamp(),
                newNonce(random), first42.idempotencyKey(),
                first42.rawBody(), first42.signature());
        int lookupsBefore = registry.lookups();
        expectStatus(400, gateway.handle(malformedId),
                "malformed Key ID");
        if (registry.lookups() != lookupsBefore) {
            throw new AssertionError("Bad ID entered credential registry");
        }

        // Duplicate Key ID in the same audience is forbidden even
        // if a new record would claim a different tenant.
        try {
            registry.register(new Credential(
                    pair42.keyId(), "another-client", "tenant-99",
                    AUDIENCE, SCHEME, KeyState.ACTIVE,
                    from, until, 1L, secret99,
                    Set.of("orders:create")));
            throw new AssertionError("Duplicate namespace accepted");
        } catch (IllegalStateException expected) {
            // Unique (trustedAudience, keyId) enforced.
        }

        // A credential with only orders:read cannot create an order.
        SignedRequest readonlyRequest = request(
                pairReadOnly, "tenant-42", timestamp,
                newNonce(random), UUID.randomUUID().toString(), body);
        expectStatus(403, gateway.handle(readonlyRequest),
                "authenticated but missing action scope");

        // Tenant42 rotates A to A2, but same intent must reuse order.
        SignedRequest rotated = request(
                pair42New, "tenant-42", timestamp,
                newNonce(random), intent, body);
        Response afterRotation = gateway.handle(rotated);
        expectStatus(201, afterRotation, "rotation within tenant42");
        if (!afterRotation.reused()
                || !afterRotation.body().equals(r42.body())
                || orders.committed() != 2) {
            throw new AssertionError("Rotation changed tenant intent");
        }

        // Two threads replay SAME signed request: only one accepted.
        SignedRequest race = request(
                pair42New, "tenant-42", timestamp,
                newNonce(random), intent, body);
        CountDownLatch start = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(2);
        Callable<Response> action = () -> {
            start.await();
            return gateway.handle(race);
        };
        try {
            Future<Response> f1 = pool.submit(action);
            Future<Response> f2 = pool.submit(action);
            start.countDown();
            Response x = f1.get();
            Response y = f2.get();
            int ok = (x.status() == 201 ? 1 : 0)
                    + (y.status() == 201 ? 1 : 0);
            int replay = (x.status() == 401 ? 1 : 0)
                    + (y.status() == 401 ? 1 : 0);
            if (ok != 1 || replay != 1) {
                throw new AssertionError("Atomic nonce claim failed");
            }
        } finally {
            pool.shutdownNow();
        }
        if (orders.committed() != 2) {
            throw new AssertionError("Race created duplicate order");
        }

        // Revoking old tenant42 key must not revoke new key or tenant99.
        registry.revoke(AUDIENCE, pair42.keyId());
        SignedRequest revokedAttempt = request(
                pair42, "tenant-42", timestamp,
                newNonce(random), intent, body);
        expectStatus(401, gateway.handle(revokedAttempt),
                "revoked old tenant42 credential");

        SignedRequest still42 = request(
                pair42New, "tenant-42", timestamp,
                newNonce(random), intent, body);
        expectStatus(201, gateway.handle(still42),
                "tenant42 new key remains active");

        SignedRequest still99 = request(
                pair99, "tenant-99", timestamp,
                newNonce(random), intent, body);
        expectStatus(201, gateway.handle(still99),
                "tenant99 unaffected by tenant42 revoke");

        // Registry outage: no fallback to a neighboring tenant key.
        registry.setOnline(false);
        SignedRequest whenOffline = request(
                pair42New, "tenant-42", timestamp,
                newNonce(random), intent, body);
        expectStatus(503, gateway.handle(whenOffline),
                "registry unavailable");
        registry.setOnline(true);

        // Replay store outage also fails closed, after correct HMAC.
        NonceStore noStore = (key, expiresAt, now) -> {
            throw new NonceUnavailable();
        };
        Gateway nonceDown = new Gateway(AUDIENCE,
                new Verifier(AUDIENCE, registry, noStore, clock), orders);
        SignedRequest noNonce = request(
                pair42New, "tenant-42", timestamp,
                newNonce(random), intent, body);
        expectStatus(503, nonceDown.handle(noNonce),
                "nonce store unavailable");

        SignedRequest tooOld = request(
                pair42New, "tenant-42",
                "2026-11-28T02:55:29Z",
                newNonce(random), intent, body);
        expectStatus(401, gateway.handle(tooOld), "expired timestamp");

        // Disable tenant42: all tenant42 keys blocked, tenant99 stays.
        registry.disableTenant("tenant-42");
        SignedRequest disabled42 = request(
                pair42New, "tenant-42", timestamp,
                newNonce(random), intent, body);
        expectStatus(401, gateway.handle(disabled42),
                "tenant-level disable");
        SignedRequest active99 = request(
                pair99, "tenant-99", timestamp,
                newNonce(random), intent, body);
        expectStatus(201, gateway.handle(active99),
                "other tenant remains active");

        // Disable the WHOLE client integration-7: tenant99 now blocked.
        registry.disableClient(client);
        SignedRequest blocked99 = request(
                pair99, "tenant-99", timestamp,
                newNonce(random), intent, body);
        expectStatus(401, gateway.handle(blocked99),
                "client-level disable across tenants");

        if (orders.committed() != 2) {
            throw new AssertionError("Cross-tenant isolation violated");
        }
        System.out.println(
                "Multi-tenant HMAC key lookup, tenant authorization, "
                + "rotation and replay checks passed.");
        System.out.println("Orders committed = "
                + orders.committed());
    }
}
```

### Running and Checking Output

```text
javac TenantKeyIdHmacDemo.java
java TenantKeyIdHmacDemo
```

If all assertions pass, the **expected** output is:

```text
Multi-tenant HMAC key lookup, tenant authorization, rotation and replay checks passed.
Orders committed = 2
```

Two orders are created by the same `clientId=integration-7` in **two different tenants** with the same `Idempotency-Key` string. Retry attempts within tenant42 (both before and after key rotation) reuse **one** business result; replayed old signed requests, cross-tenant POSTs (`403`), wrong secrets, and revoked keys are all blocked.

**In this STEP 4, the code was authored and reviewed, not compiled or executed;** learners should run it in a JDK 17 sandbox and write integration tests over real HTTP. The code **does not** guarantee multi-region cache consistency, block duplicate headers on the wire, or implement a real secret manager or distributed nonce store. Revocation ordering does not guarantee blocking requests authenticated prior to policy changes; an in-flight contract and point-of-use authorization are needed if required by the business.

### Post-Demo Check Questions

- Why does a request **validly signed with tenant42's secret** still receive `403` when targeting tenant99? Because authentication identifies tenant42 and grants no permission on tenant99 resources.
- Why do the same `Idempotency-Key` and same `clientId` yield **two orders**? Because the idempotency scope includes the **authenticated tenant ID**.
- Why does retrying tenant42 with the new Key ID return the old result? Because Key ID is a **credential version**, not the business intent namespace.
- Why can changing `X-Tenant-Id` in an old request not reuse the signature? Because the tenant hint is a **signed field**.
- Why does revoking tenant42's old key not block tenant99? Because revocation applies to one credential version; client-level disable is a separate decision.
- Why is `synchronized` in the demo insufficient for production? Because multiple gateways/JVMs do not share a `HashMap` and lack durable transactions.

## 11. Proxies/Gateways and Tenant Data Across Layers

A request may traverse:

```text
Client
  → CDN / TLS terminator
  → API Gateway (virtual host + HMAC verifier)
  → Service mesh
  → Backend (authorization + resource owner lookup)
  → Shared-schema DB / Database-per-tenant
```

The tenant name may appear simultaneously in the host, path, `X-Tenant-Id`, request body, routing context, and resource record. **Never let the client choose which layer is trusted** by injecting headers.

| Scenario | Risk | Control / Test |
| --- | --- | --- |
| Client sends `X-Forwarded-Host: tenant99.example`. | Selecting namespace/route from forged header. | Trust forwarded headers only when overwritten by a configured trusted proxy. |
| Host/`:authority` carries tenant without ingress validation. | Host injection / wrong routing context. | Virtual host allowlist and TLS/authority policy; authorization remains separate. |
| HTTP/1.1 `X-Key-Id` becomes HTTP/2 `x-key-id`. | Lowercasing **field names** is normal. | Canonicalize names to lowercase while preserving **values**. |
| Proxy changes value `X-Tenant-Id: tenant-42` to `Tenant-42`. | Signed value was altered. | Never normalize values outside the contract; reject. |
| Two `X-Key-Id`/`X-Tenant-Id` differing in name casing. | Framework picks first/last/merges. | Reject duplicate security headers **before merging**. |
| Proxy rewrites path after verification. | Backend processes a resource tenant different from signed target. | Verify before rewrite or pass trusted effective route mapping. |
| Path contains `%2F`, dot segments, or double decoding. | Parser disagreement, tenant confusion. | Strict raw target contract; never try alternate normalizations to make MAC pass. |
| Backend trusts `X-Authenticated-Tenant` from Internet. | Identity spoofing / revocation bypass. | Strip external headers; protected security context, mTLS/verified assertion. |
| Backend exposes a route bypassing gateway. | Bypasses HMAC/nonce/authn. | Network policy blocks bypasses or re-verifies at exact trust boundary. |
| Registry cache keyed only by `keyId` in Design B. | Collision across tenants with identical IDs. | Sufficient namespace tuple or globally unique `credentialId`. |

### BOLA/IDOR When the Resource Does Not Contain the Tenant

`GET /orders/123` has no tenant in the path, yet order 123 belongs to tenant99. Even if the authenticated principal belongs to tenant42, `X-Tenant-Id: tenant-42` cannot justify reading order 123. Resource ownership must be retrieved from the DB or verified by a trusted delegation policy.

Illustrative query:

```sql
SELECT id, status, total
FROM orders
WHERE id = :requestedOrderId
  AND tenant_id = :authorizedTenantId;
```

`authorizedTenantId` is the value accepted by server authorization, **not a client-asserted header**. Shared-schema DBs can add row-level security where supported; database-per-tenant architectures must select the connection **after authorization** rather than merely parsing a tenant hint.

### Does the Backend Need to Verify HMAC a Second Time?

You can design **single-pass gateway authentication** and propagate a trusted principal over a protected internal network while the backend still authorizes. Or the backend may recheck policy before business side effects when stricter in-flight revocation guarantees are needed. However, never **unwittingly claim the same nonce twice** at the gateway and backend and cause false replays. Explicitly define nonce claim ownership and how verified evidence is transported.

## 12. Multi-Layer Test Plan

| Layer | Objective | Required Evidence |
| --- | --- | --- |
| Parser/ingress | Header uniqueness, grammar, HTTP/1.1/2, URI framing, body bounds. | Invalid inputs rejected before lookup, zero side effects. |
| Credential registry | Key ID collisions, tenant mapping, audience, expiry/revocation. | Exact lookup; never tries other tenants/keys. |
| Cryptography | Canonical tenant/Key ID/raw target/body and full HMAC. | Byte-for-byte vectors; all tampering fails. |
| Freshness/replay | Signed timestamp, atomic nonce, namespace. | Same signed request accepted at most once. |
| Principal creation | Client/tenant taken from trusted registry. | Never parses Key ID/prefix/header into principal. |
| Authorization | Resource tenant owner, scope, delegation. | Cross-tenant access returns `403`, zero DB effect. |
| Idempotency | Scoped by authenticated tenant; rotation preserves intent. | Same tenant/intent commits once; different tenants independent. |
| Gateway/multi-region | Route rewrites, bypasses, revocation/cache consistency. | Policy enforced on every node within enforcement SLA. |
| Observability | No secrets/PII logged; outages separated from authn failures. | Sanitized audits, accurate alerts by root cause. |

### Test Vector for Cross-Language Client/Server

```text
vectorId       = tenant42-create-v2
audience       = orders-api-prod
keyId          = t42-k202611
tenantHint     = tenant-42
rawTarget      = /v1/tenants/tenant-42/orders?channel=partner
method         = POST
contentType    = application/json
timestamp      = 2026-11-28T03:00:00Z
nonce          = <BASE64URL_OF_16_FAKE_BYTES>
idempotencyKey = <CANONICAL_UUID>
bodyHex        = <HEX_OF_RAW_JSON_BYTES>
bodySha256     = <EXPECTED_64_LOWERCASE_HEX>
canonicalHex   = <EXPECTED_UTF8_CANONICAL_BYTES>
hmacHex        = <EXPECTED_32_BYTE_HMAC_TAG>
signature      = v2=<EXPECTED_PADDED_BASE64>
```

Use a **fixed fake secret** to generate byte-for-byte vectors—never a production secret. Placeholders must be replaced with real corresponding values before execution. Tests must never assert hardcoded signatures against randomly generated nonces or timestamps.

### Evidence of Zero Cross-Tenant Side Effects

1. Record order counts, owner tenants, idempotency records, and outbox events before the test.
2. Use tenant42's credential to **validly sign a new request** targeting tenant99.
3. Assert authentication resolves principal tenant42; authorization denies because the resource is tenant99.
4. Assert **zero tenant99 data was read or written**; no order created, no outbox published, no payment provider called.
5. Send a valid tenant99 request immediately afterward to verify nonces/caches/rate limits did not falsely block tenant99.
6. Repeat with object IDs belonging to tenant99 to test BOLA/IDOR even when the tenant hint matches principal tenant42.

## 13. Per-Tenant Key ID Test Matrix

Cases use **fake credentials**: Key A bound to tenant42, Key B bound to tenant99, Key C as tenant42's new rotation key; one `clientId=integration-7` may hold both A and B. Each test must verify **authn result, principal, authz decision, and business effect count**.

| ID | Scenario | Expectation |
| --- | --- | --- |
| `TEN-01` | Key A `ACTIVE` signs tenant42, valid full HMAC and nonce. | Authenticated tenant42; authorization per scope. |
| `TEN-02` | Key B `ACTIVE` signs tenant99, valid HMAC and nonce. | Authenticated tenant99, no mix-up with tenant42. |
| `TEN-03` | Two keys share `clientId` yet belong to different tenants. | Principal tenant comes from separate credential. |
| `TEN-04` | Key A signs a **new valid request** targeting tenant99. | MAC may pass, yet authorization returns `403`. |
| `TEN-05` | Alter raw path `tenant42 → tenant99`, keep signature A. | MAC mismatch, no principal. |
| `TEN-06` | Alter `X-Tenant-Id` `42 → 99`, keep signature A. | MAC mismatch. |
| `TEN-07` | Validly sign header tenant42 with raw path tenant99. | Tenant selector mismatch; reject per contract. |
| `TEN-08` | Swap Key ID `A → B` keeping signature A. | Reject; never try another secret. |
| `TEN-09` | Claim Key ID B while signing with secret A. | Reject signature; fix SDK snapshot. |
| `TEN-10` | Missing/unknown Key ID. | Reject; never scan all tenants for a secret. |
| `TEN-11` | Key ID uppercase, Unicode confusable, slash/colon, or too long. | Reject grammar before lookup. |
| `TEN-12` | Two `X-Key-Id` headers with different name casing in one request. | Ingress rejects duplicate; no first/last. |
| `TEN-13` | Two `X-Tenant-Id` or `X-Signature` headers. | Ingress rejects duplicate; never merge values. |
| `TEN-14` | Same Key ID for two tenants in **Design A**. | Registry uniqueness rejects collision. |
| `TEN-15` | Same Key ID for two tenants in **Design B**. | Namespace tuple isolates the two credentials cleanly. |
| `TEN-16` | Design B with cache keyed only by Key ID. | Test fails; fix cache scope/credential ID. |
| `TEN-17` | Tenant42 credential `REVOKED`. | Reject even with valid MAC and fresh nonce. |
| `TEN-18` | Credential expired at exact exclusive `validUntil`. | Reject; emit no principal. |
| `TEN-19` | Tenant42 disabled while A/C remain `ACTIVE`. | A/C blocked; tenant99 unaffected per policy. |
| `TEN-20` | Entire client `integration-7` disabled. | Both tenant42 and tenant99 keys blocked. |
| `TEN-21` | Tenant42 credential has only `orders:read`. | Authn may pass; POST order creation returns `403`. |
| `TEN-22` | `X-Client-Id: admin` or `X-Role: superuser` headers. | Never infer principal or permissions from headers. |
| `TEN-23` | Object `order123` owned by tenant99; principal is tenant42. | Block BOLA/IDOR via DB owner. |
| `TEN-24` | A/C both for tenant42 during rotation overlap. | Same tenant principal, independent secrets, right scopes. |
| `TEN-25` | Revoke A after cutover to C. | A rejected, C passes, tenant99 unaffected. |
| `TEN-26` | Retry same intent `K` under C after commit under A. | Result reused, no duplicate. |
| `TEN-27` | Same `K`, same client ID, yet request targets tenant99. | Independent idempotency scope; never leaks tenant42's result. |
| `TEN-28` | Same `K` in tenant42, different body, valid HMAC. | `409` conflict, no new business effect. |
| `TEN-29` | Replay exact signed request A. | Nonce replay rejected; never bypass authn via cached response. |
| `TEN-30` | Two gateways receive the same signed request concurrently. | Shared nonce store grants at most one claim. |
| `TEN-31` | Two credentials of different tenants share secret bytes. | Provisioning isolation/security test fails. |
| `TEN-32` | Timestamp outside window with valid MAC. | Reject freshness. |
| `TEN-33` | Nonce store timeout/outage. | Fail closed, typically `5xx`; zero business effects. |
| `TEN-34` | Registry/secret manager unavailable. | Fail closed; never fall back to another tenant. |
| `TEN-35` | Proxy lowercases `X-Key-Id`/`X-Tenant-Id` names. | Remains valid if values are preserved. |
| `TEN-36` | Proxy modifies signed tenant value or raw URI. | MAC mismatch / route policy rejects. |
| `TEN-37` | Client spoofs `X-Forwarded-Host` to select tenant99. | Do not trust external header; routing policy blocks. |
| `TEN-38` | Host routes tenant42 while credential is tenant99. | Authorization/tenant binding denies tenant42 resource. |
| `TEN-39` | Gateway verifies tenant42; backend rewrite processes tenant99. | Test fails if effective route is unprotected. |
| `TEN-40` | Revoke A while another gateway still caches `ACTIVE`. | Detects stale acceptance and measures enforcement SLA. |
| `TEN-41` | Newer `REVOKED` revision arrives before older `ACTIVE` revision. | Monotonic revision; never resurrect key. |
| `TEN-42` | Gateway restart / stale cache / region partition. | Reconcile / fail closed per consistency policy. |
| `TEN-43` | Attacker floods random Key IDs / tenant hints. | Input cap, rate limits, bounded cache/metric labels. |
| `TEN-44` | API replies "tenant99 key exists but MAC wrong." | Leak test fails; return generic authentication response. |
| `TEN-45` | Audit contains shared secret / full signature / body PII. | Security test fails; allowlist fields at source. |
| `TEN-46` | Authz cache reuses tenant99 `ALLOW` for tenant42. | Test fails; authorization cache must include resource tenant. |
| `TEN-47` | Delegation to tenant99 granted per trusted policy. | Allow **only** the operation/resource/tenant in the grant. |
| `TEN-48` | Delegation grant revoked while cache retains `ALLOW`. | Enforce per policy/revocation consistency; never trust stale cache indefinitely. |

**Never declare production PASS from unit tests of the Java demo.** Duplicate headers, tenant-host routing, BOLA/IDOR, stale caches, and multi-region replays must be tested against **real HTTP ingress, shared stores, business DBs, and proxies**.

### Distinguishing External Errors from Internal Reasons

| Internal Outcome | Suggested HTTP per Contract |
| --- | --- |
| Missing/malformed/duplicate headers | `400` or generic authentication error, per API policy. |
| Unknown/revoked/wrong-audience credential | Authentication failed, typically `401`; limit key enumeration. |
| Invalid HMAC, stale timestamp, nonce replay | Authentication failed; issue no principal. |
| Valid HMAC, yet unauthorized for tenant/resource | Typically `403`, or resource-existence masking per policy. |
| Registry, secret manager, nonce store unavailable | Typically `503`, **fail closed** and alert. |
| Same `Idempotency-Key`, different request fingerprint | `409` per business contract. |

These responses are illustrative; `401 Unauthorized` should include an HTTP authentication challenge / `WWW-Authenticate` matching the defined scheme. Never reveal "tenant99 Key ID exists" via error text or easily observable timing.

## 14. Multi-Region, Fault Injection, and Consistency Policy

Example test topology:

```text
Synthetic client signers
  tenant42: key A/C       tenant99: key B
            |
    TLS ingress / load balancer
        /                  \
  Gateway G1            Gateway G2
  region-one            region-two
        \                  /
    Trusted credential registry + secret manager
           Shared nonce claim service
     Business DB + idempotency + outbox
```

### Minimum Verification Scenarios

1. Provision **fake credentials** A/B/C with independent secrets and exact tenant/client mappings, all under the test product's trusted audience.
2. Send tenant42 and tenant99 requests with real HMACs through **both G1 and G2**. Verify actual principal, tenant ID, resource owner, and side-effect counters.
3. Attempt a **new cross-tenant request with a valid MAC** using tenant42's key targeting tenant99. Assert `403` at each gateway, with **zero** tenant99 rows read or written.
4. Replay an identical signed request simultaneously to G1 and G2. The shared nonce store must allow at most one claim under the exact namespace; test failover and atomicity.
5. Activate C for tenant42 while keeping A/C in a bounded overlap. Retrying the same intent across A/C creates no duplicate; tenant99 remains independent.
6. Revoke A, record **registry commit timestamp/revision**, and send negative probes to all nodes. Measure **last acceptance / first denial** on each gateway.
7. Inject lost invalidation events, out-of-order events, stale caches, restarts, registry outages, nonce outages, replica lag, and clock skew.
8. Verify tenant99 stays operational when only tenant42's key A is revoked; blocking the entire client is **a separate policy**.
9. After every failure, inspect DB owner, order count, idempotency records, and outbox/provider calls—not just HTTP status.
10. Report `NOT_COVERED` for untested regions/ingress paths rather than claiming all tenants are safely isolated.

### High-Value Fault Injection Points

| Fault Point | Signal | Invariant to Verify |
| --- | --- | --- |
| Registry commits revoked A while G2 caches `ACTIVE`. | G2 may accept old key. | Revocation propagation SLA, cache invalidation / strong read policy. |
| Event `ACTIVE` revision 100 arrives after `REVOKED` revision 101. | Stale event might "resurrect" key. | Apply monotonic revisions, reconcile from registry. |
| Tenant42 cache key evicts or collides with tenant99 key. | Wrong credential/secret mapping. | Fully namespaced cache keys, positive/negative cache boundaries. |
| Secret manager unavailable during rotation. | Unable to fetch secret C. | Fail closed; never fall back to A/B to rescue C. |
| Nonce claim succeeds yet response store is lost. | Attempt outcome uncertain. | Fail closed / replay semantics; never delete nonce to blindly retry. |
| Idempotency commits yet HTTP response is lost. | Client retries using key C. | One business commit; never duplicate when Key ID changes. |
| Gateway verifies tenant42 while backend switches DB context to tenant99. | HMAC passes, yet business side effect hits wrong tenant. | Tenant owner/authorization at point of use blocks it. |
| Delegation grant revoked while request is in-flight. | Authn passed, yet permissions changed. | In-flight rules and authorization policy consistency. |

### Limits of "Instant Revocation"

Updating a registry to `REVOKED` does not instantaneously purge every gateway cache. If policy requires zero acceptances after commit time, strong consistency / a trusted denylist is needed, potentially trading off availability. If bounded propagation is acceptable, **publish/measure the bound** and maintain emergency compromise mitigations. A final read in the verifier narrows the race window yet **cannot eliminate revocation immediately after that checkpoint**; sensitive transactions may require policy checks at **point of use**.

## 15. Auditing, Monitoring, Rate Limiting, and Privacy

A Key ID **is not a secret**, yet it can reveal customer names, tenant IDs, and key rotation schedules. In multi-tenant systems, logs and telemetry can also become a **tenant enumeration channel**.

| Metric / Audit Field | Purpose | Caution |
| --- | --- | --- |
| `authentication_result_total{reason,route}` | Separate invalid signature, replay, credential policy, and outages. | Bounded label values; never put raw Key IDs/tenants in high-cardinality labels. |
| `credential_lookup_latency_ms` | Spot vault/cache/registry issues. | Group by service/region, no raw credentials. |
| `credential_revocation_enforcement_lag_ms` | Measure delay until revoked keys stop being accepted. | Requires probes and registry revision evidence. |
| `tenant_authz_denied_total` | Detect cross-tenant attempts. | Permit grouping while avoiding private tenant leaks. |
| `nonce_claim_result_total` | Track inserted/replayed/unavailable outcomes. | Never record raw nonces or full replay keys. |
| `idempotency_conflict_total` | Observe intent/fingerprint mismatches. | Never log raw bodies or unnecessary `Idempotency-Key`s. |
| `tenant_route_mismatch_total` | Track inconsistent hints/paths/authorities. | Never echo raw attacker input to cause log injection. |
| `credential_cache_revision_skew` | Detect replicas/gateways holding stale snapshots. | Alert against enforcement SLA. |

### Safe Audit Record

```json
{
  "requestId": "srv-req-1042",
  "audience": "orders-api-prod",
  "routeCode": "orders.create",
  "credentialRef": "audit-fp-v1:masked",
  "principalTenantRef": "tenant-pseudonym",
  "requestedResourceTenantRef": "resource-tenant-pseudonym",
  "authOutcome": "AUTHENTICATED",
  "authorizationOutcome": "DENIED_TENANT_BOUNDARY",
  "policyVersion": "HMAC-SHA256-V2",
  "elapsedMs": 5
}
```

This is a **mock illustrative event**, not an HTTP response. Never log secrets, full canonical bytes, full signatures, raw bodies, raw nonces, or headers containing tokens. To correlate credential/tenant events, use **pseudonyms / HMAC fingerprints keyed with a separate audit key** under ACL/retention—not plain SHA-256 over predictable IDs published openly. The audit key must be distinct from client shared secrets.

### Pre-Auth and Post-Auth Rate Limiting

- **Before HMAC:** rate limit by IP, trusted network identity, route, connection, and appropriate ingress signals. Never treat an unauthenticated `X-Tenant-Id` as a tenant authorized to consume quota; attackers could use forged hints to bill or exhaust victim tenants.
- **After HMAC:** apply quotas by **authenticated principal/tenant** from the registry and authorized route. When a client uses multiple credentials for one tenant, aggregate appropriately so rotation cannot bypass quotas.
- **Lookup abuse:** cap Key ID length/grammar, bound caches, rate-limit unknown IDs, and avoid telling attackers which keys exist.
- **Internal vs external responses:** separate registry unavailability from unknown/revoked credentials in telemetry, while external responses avoid exposing cross-tenant existence or state unnecessarily.

## 16. Runbook for Key ID and Tenant Isolation Incidents

### Incident A — Request from tenant42 Receives tenant99 Data

1. **Contain** the affected endpoint/credential under incident authority; stop the data leak while preserving minimal ACL-protected evidence.
2. Identify request ID, route, credential fingerprint, authenticated tenant, and **actual resource owner tenant** from trusted DB/audits. Never paste shared secrets into tickets.
3. Inspect Key ID lookup namespace, cache keys, routing context, header duplication, signed target, backend identity propagation, and authorization caches.
4. Classify root cause: faulty MAC verification, wrong trusted principal, authorization skipping resource owner, database context injection, or idempotency cached response leak.
5. Assess scope of side effects / read data, business ledger/outbox, and effective delegation grants.
6. Revoke/rotate compromised credentials if secret exposure is suspected, fix authorization/data-access code, and add tenant-boundary regression tests.
7. Re-verify across all gateways/regions, test object IDs from other tenants, and monitor incidents with privacy controls.

### Incident B — Key ID of tenant42 Found Under tenant99

1. Verify whether the registry uses Design A or B; compare uniqueness constraints and query patterns against the contract.
2. Audit cache keys: are audience, tenant namespace, or credential identity missing?
3. Check if Key IDs were **recycled** or if secrets A/B were reused; review revisions/states and filtered provisioning logs.
4. Check whether the tenant selector came from a client header unverified by trusted routing policy.
5. Temporarily fail closed if credential mapping cannot be confirmed; **never try multiple keys** to preserve availability.
6. Fix indexing and invalidation, and test two tenants with colliding Key IDs in Design B (or verify collision rejection in A).

### Incident C — Tenant-Level Revocation Halts Client in Another Tenant

1. Confirm whether the control-plane operation was **credential revoke**, **tenant disable**, or **client disable**; these scopes are distinct.
2. Check transaction/update `WHERE` clauses, event keys, cache namespaces, and gateway fan-out.
3. Check credential status in the still-permitted tenant; consider rollback only if the key is uncompromised/unrevoked and policy allows.
4. Add tests for "tenant42 disabled while tenant99 stays operational" and "client disabled fails both tenants."
5. Verify no tenant data was mixed during recovery, and never resurrect revoked secrets or wipe the global nonce store.

### Minimum Evidence for Incident Closure

```text
Incident ID: <APPROVED_ID>
Affected audience: <TRUSTED_SERVICE>
Credential reference: <PSEUDONYM>
Authenticated tenant: <AUDIT_TENANT_REF>
Actual resource tenant: <AUDIT_RESOURCE_REF>
Registry revision and status: <VALUE>
Verifier decision: <AUTHN_RESULT>
Authorization decision: <AUTHZ_RESULT>
Business effect count/transaction IDs: <EVIDENCE>
Gateway instances covered: <LIST>
Revocation propagation evidence: <TIMESTAMPS_OR_NOT_COVERED>
Residual risk and follow-up tests: <APPROVED_NOTES>
```

Never attach raw secrets, full MACs, raw PII, or passwords as routine evidence. Highly sensitive artifacts must be handled strictly inside approved forensic storage.

## 17. Case Studies

### Case 1 — Tenant Prefix in Key ID

A developer reads `X-Key-Id: t99-k202611` and sets `tenantId=tenant-99` before verifying the MAC. What is wrong?

**Hint:** Key ID is an untrusted input and confers no prefix-based permissions. Look up the credential, verify HMAC/freshness/nonce, obtain the principal's tenant from the registry, and then authorize the resource.

### Case 2 — Signed Tenant Hint

Tenant42's credential signs a new request with `X-Tenant-Id: tenant-99` and tenant99's path. The HMAC passes. Should it be allowed to create a tenant99 order?

**Hint:** Not under a one-credential-one-tenant contract. Signing the header proves the holder of secret A asserted `tenant99`, **not that they have rights on tenant99**. Authorization returns `403` unless a trusted delegation grant exists.

### Case 3 — Two Tenants Sharing a Key ID

The registry permits `keyId=abc` in both tenant42 and tenant99. The cache keys only by `abc`. What is the risk?

**Hint:** Credentials/secrets and principals can easily be confused. In Design B, cache by `(audience, tenantNamespace, keyId)` or a unique `credentialId`; in Design A, forbid collisions at the registry level.

### Case 4 — Secret Reuse Across Tenants

Tenant42 and tenant99 have separate Key IDs, and the canonical request includes a signed tenant ID, yet both use identical secret bytes. Can the holder of tenant42's secret sign a request for tenant99's Key ID?

**Hint:** Yes, because the same secret can compute a MAC over a **new** canonical string bearing tenant99's Key ID. Signing the Key ID only prevents altering an old signature; independent key material per trust domain is required.

### Case 5 — Conflicting Tenant Sources

The HTTP path contains tenant42 while `X-Tenant-Id` contains tenant99; the caller signed both with tenant42's key. The system picks the header tenant because "it was signed." Is that right?

**Hint:** No. A signed value does not establish resource authority. The V2 contract requires header and path consistency; reject mismatches. The actual resource owner must still be authorized.

### Case 6 — Cross-Tenant Idempotency

The same client ID uses the same `Idempotency-Key` `K` to create orders in tenant42 and tenant99. The store scopes only by `(clientId, K)`. What happens?

**Hint:** Tenant42's order might be returned to tenant99's request, or the intent might be falsely blocked. Scope must include the **authenticated tenant** (plus audience/policy), with fingerprint and authorization checks before returning cached responses.

### Case 7 — Single-Tenant Rotation

Credential A of tenant42 is revoked, tenant42's key C stays `ACTIVE`, and tenant99 uses key B. The gateway mistakenly blocks B as well because its cache keys by `clientId`. What must be fixed?

**Hint:** Revoke by credential scope; tenant disable and client disable are separate decisions. Cache/revocation events must carry exact credential identity / tenant namespace rather than blocking by client unless a client-level policy requires it.

### Case 8 — Nonce and Colliding Key IDs Across Tenants

In Design B, two tenants share `keyId=k-001`. The store uses `replay:k-001:nonce`. Could this cause false replays or bypasses?

**Hint:** Yes. The nonce namespace must bind the exact credential identity / audience / tenant namespace after lookup. Atomic shared claims and freshness-aligned TTLs remain mandatory.

### Case 9 — Gateway Authenticates While Backend Rewrites Resource

The gateway verifies a signature for `/tenants/tenant-42/orders`, while the backend is configured to route to tenant99. The MAC passes at the gateway; may it commit to tenant99?

**Hint:** No. That is a trust-boundary / resource-binding failure. Authorization must check the resource-owning tenant at point of use; gateway and backend require trusted route mapping.

### Case 10 — Quotas Based on Unverified Tenant Hint

An attacker floods thousands of invalid HMAC requests carrying `X-Tenant-Id: tenant-42`, exhausting tenant42's quota. What is broken?

**Hint:** Authenticated-tenant quotas cannot be charged from an untrusted header. Use ingress/IP/network rate limits before HMAC; charge tenant quotas from the principal only after authentication.

### Case 11 — Valid Delegation

A client of tenant42 holds an approved grant allowing it to read a specific report type in tenant99, but not create orders. What policy is needed?

**Hint:** Authorization evaluates grants from a trusted source by **resource owner tenant, action, resource, and expiry/revocation**—not merely tenant equality, and never treating a signed tenant hint as a grant.

### Case 12 — Reporting "Zero Cross-Tenant Leaks"

All Java unit tests pass, yet the real proxy has not been tested for duplicate headers and the backend lacks object-ownership tests. Is there enough evidence to report production PASS?

**Hint:** Not yet. Report `NOT_COVERED` for HTTP ingress and BOLA/IDOR, and run integration tests against the actual gateway, DB owner, and side effects.

## 18. Deployment Checklist and Conclusion

Before deploying **per-tenant Key IDs** to production:

- [ ] Define the official Key ID namespace: `(trustedAudience, keyId)` or `(audience, tenantNamespace, keyId)` with an explicit uniqueness constraint.
- [ ] Key ID is strictly an **untrusted lookup hint**; never a secret, authenticated client ID, principal tenant, or access permission.
- [ ] The registry binds each credential version to **client, tenant, audience, scheme, state, validity, scopes, and an independent secret**.
- [ ] Never parse Key ID prefixes to derive tenant/scope; never recycle revoked Key IDs.
- [ ] HTTP ingress rejects duplicate `X-Key-Id`/`X-Tenant-Id`/signature/timestamp/nonce headers; validates header grammar and raw target ambiguity.
- [ ] Trusted audience and routes are determined by ingress policy, never client-sent `X-Forwarded-Host`.
- [ ] Canonical request signs Key ID, tenant hint, audience, method/raw URI, signed headers, body digest, timestamp/nonce, and `Idempotency-Key` if used.
- [ ] Full HMAC-SHA256 tag is strictly decoded and compared over raw bytes; the verifier selects **one credential**, with no secret/tenant/version fallbacks.
- [ ] Credential must be `ACTIVE`/matching audience/scheme/validity; secret manager/registry unavailability must **fail closed**.
- [ ] Principal is created solely from the trusted registry after `HMAC + freshness + nonce`; never from tenant headers or Key IDs.
- [ ] Signed tenant hint and path selector must agree per contract; **consistency does not replace authorization**.
- [ ] Authorization layer checks **actual resource owner tenant**, action, scopes, and delegation grants from trusted sources.
- [ ] For object-ID APIs, enforce BOLA/IDOR checks against DB owner/row policies, not just client-claimed tenants.
- [ ] Credential caches and nonce stores use proper namespaces; avoid collisions when Key IDs can repeat in tenant-local designs.
- [ ] Nonces are claimed atomically across the topology after MAC; TTL spans the full signed timestamp window.
- [ ] Idempotency store is scoped by **authenticated client + tenant + audience + intent**, not by Key ID/nonce/signature.
- [ ] Cached idempotency outcomes are accessed **only after authentication and authorization**.
- [ ] Rotation issues a new Key ID + independent new secret; overlap/revocation never inadvertently grants another tenant's permissions.
- [ ] Distinguish credential revocation, tenant disablement, and client disablement; monitor revocation enforcement SLAs across all gateways.
- [ ] Proxies preserve signed field values and trusted effective targets; backends reject client-supplied identity headers and prevent bypasses.
- [ ] Pre-auth quotas never rely on unverified tenant hints; post-auth quotas use trusted principal/tenant.
- [ ] Audits/metrics never log shared secrets, full signatures, raw bodies/PII, or unnecessary identifying Key IDs/tenants.
- [ ] Test **validly signed** cross-tenant requests, MAC-preserving tampering, Key ID collisions, duplicate HTTP headers, BOLA/IDOR, replay, multi-region caches, outages, and rotation.
- [ ] Verify business DB/outbox/side effects, not just HTTP status codes; report `PASS/FAIL/NOT_COVERED` per tested layer.

**Conclusion:** **Per-tenant Key IDs are an identity- and resource-boundary problem, not just a key-naming convention.** In HMAC request authentication, Key ID selects a candidate credential, while shared secret and canonical request prove integrity/possession, and timestamp/nonce prevent replay. **The authenticated tenant must come from the registry**, and **permissions on the actual resource tenant must be decided by authorization**. To prevent cross-tenant leakage, the registry, caches, nonces, idempotency, proxy routes, backend data access, rotation/revocation, and audits must all align with that namespace and trust model. A request with a valid MAC that crosses a tenant boundary **must still be blocked**.

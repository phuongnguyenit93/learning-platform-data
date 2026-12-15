# Tenant Routing in Multi-Tenant HMAC Request Authentication

## Learning Objectives

In the **Multi-tenant** chapter, **Tenant routing** is the process of determining which *tenant context*, resource, service, database/schema, or partition an HTTP request must be routed to. When an API authenticates requests with HMAC, one principle is especially critical: **the tenant requested by the client in the path, query, or hostname does not by itself prove the client is authorized for that tenant**. The HMAC signature binds the request contents to a credential; **authorization must check the actual target tenant** against the authenticated principal and permissions.

This lesson belongs to module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`: designing HTTP request authentication with **HMAC using a shared secret** and a canonical request containing method, URI, headers, or body per the signing contract; verifying signatures, preventing replay via timestamps/nonces, managing key rotation, testing proxies/gateways, and distinguishing **authentication** from **authorization**.

After this lesson, you will be able to:

- Distinguish **requested tenant**, **authenticated principal**, **authorized tenant**, **effective tenant**, and **physical routing destination**.
- Define the order *parse → credential lookup → HMAC verification → replay checks → resolve effective tenant → authorize → route → business transaction*, never granting permissions from a claimed `tenantId`.
- Design tenant routing via **path, query, subdomain, header**, or **principal-based** routing with explicit canonicalization and ambiguity rules.
- Bind route/tenant into the HMAC signature without letting gateway/proxy rewrites cause tenant confusion, Host header spoofing, or HTTP request smuggling.
- Verify membership, scopes, resource ownership, and cross-tenant isolation, including for **principals authorized across multiple tenants**.
- Distinguish tenant ID from `clientId`/`keyId`: one client can hold permissions on multiple tenants, and multiple clients can belong to one tenant per policy.
- Ensure caches, data access, job queues, event processing, traces, and downstream HTTP clients **never lose tenant context** after HMAC verification succeeds.
- Handle timestamps/nonces, key rotation, and `Idempotency-Key` with proper namespaces to prevent replay, collisions, and duplicate business effects across tenants.
- Practice **Java 17** demonstrating signer/verifier/router, blocking invalid MACs, unauthorized tenants, route rewrites, client-injected fake headers, replays, key rotation, and idempotency.
- Build a test suite covering positive, negative, multi-node, and gateway scenarios.

## 1. What Actually Is Tenant Routing?

### 1.1. A System Serving Multiple Tenants

Suppose `payments-api-prod` serves organizations `merchant-a` and `merchant-b`. Each tenant has its own resources and access boundaries.

```text
Client signer
    |
    v
POST /v1/payouts?tenant=merchant-a
Authorization: HMAC-SHA256 clientId=..., keyId=..., MAC=...
    |
    v
API gateway / HMAC verifier
    |
    v
Authenticated principal = svc-settlement-robot
    |
    +-- tenant permission? --> merchant-a: payouts:create
    |
    v
Tenant router --> tenant A's business scope --> data partition A
```

If a client is authorized only on `merchant-a` yet self-signs a request with `tenant=merchant-b`, the HMAC **can still be valid**: a real client is signing **an unauthorized request**. The server must reject `merchant-b` at authorization rather than treating HMAC as a pass into every tenant.

### 1.2. Five Concepts Easily Confused

| Concept | Where Does It Come From? | Trusted Upon Receiving Request? | Role |
| --- | --- | --- | --- |
| **Requested tenant** | `/tenants/{id}`, `?tenant=`, hostname, or header | **No** | Tenant the caller wants to operate on. |
| **Claimed client ID** | `Authorization.clientId` | **No** | Lookup hint for credential, not the principal. |
| **Authenticated principal** | Credential registry record **after HMAC verification** | Yes, at the authentication mechanism's assurance level | Subject whose credential signed the request. |
| **Authorized tenant** | Principal's tenant memberships/scopes/ABAC policy | Yes, after trusted policy evaluation | Tenant on which the principal is permitted to execute a specific action. |
| **Effective tenant** | Resolved/validated tenant for backend execution | Exists only after validation and authz | Final context used for DB/cache/queue/downstream. |
| **Physical destination** | Router mapping from the accepted tenant | Never derived from raw input | Cluster, schema, shard, topic, or service handling the tenant. |

Enforce the invariant:

```text
effectiveTenant == requestedTenant resolved per route contract
AND authorization(principal, effectiveTenant, action, resource) == ALLOW
AND downstream uses the same effectiveTenant
```

If a request carries multiple tenant indicators and they **are not equivalent**, **reject the ambiguity**; never arbitrarily pick an unsigned "preferred" source.

### 1.3. Route Tenant Differs from Credential Owner

Common relationships:

- One `clientId` serves only one tenant.
- One service principal supports **multiple tenants** with distinct per-action scopes.
- Multiple clients share a tenant, e.g., a sync worker and a reporting service.
- One client rotates multiple `keyId`s over time; **tenant permissions must not be hardcoded to textual `keyId`** when permissions belong to the principal.
- A tenant may move across clusters/shards while keeping a stable tenant ID.

Therefore, **never write** `tenant = clientId` or `tenant = keyId` as a default rule. Only apply equivalence rules when the organization defines an immutable one-to-one mapping with explicit authorization tested across all routes.

## 2. Ways to Specify the Tenant and Their Risks

### 2.1. Tenant in the Path

Example:

```http
POST /v1/tenants/merchant-a/payouts HTTP/1.1
Authorization: HMAC-SHA256 ...
```

Pros: URL clearly expresses the resource, reads naturally in the contract, fits REST. Risks:

- `/v1/tenants/merchant-a/../merchant-b` or varying URL percent-encoding may be canonicalized differently by proxy and backend.
- A router might extract the tenant from the path segment **before** HMAC and skip authorization.
- The backend sometimes pulls the actual tenant from a resource ID in the body/query, disagreeing with the path.

Define which raw request-target is signed, percent-decoding rules, **dot-segment normalization**, path separators, and valid path patterns. The educational contract below uses an allowlist and avoids ambiguous normalization.

### 2.2. Tenant in the Query

Example:

```http
POST /v1/payouts?tenant=merchant-a HTTP/1.1
Authorization: HMAC-SHA256 ...
```

Pros: easy to illustrate, stable business route. Risks:

- `?tenant=merchant-a&tenant=merchant-b`: the first and last components may pick two different tenants.
- Query key `Tenant`/`tenant` or percent-encoding may be handled inconsistently.
- Reordering query parameters changes canonical bytes unless client and server share a contract.
- Gateway rewrites `/external?...` to `/internal?...`.

In this lesson's example, only **a single query parameter named `tenant`** is accepted, matching the exact raw target pattern with no duplicates or extra parameters. Systems supporting multiple query params need full canonicalization: ordering, duplicates, encoding, and reserved characters.

### 2.3. Tenant in the Hostname / Subdomain

Example:

```http
POST /v1/payouts HTTP/1.1
Host: merchant-a.api.example.test
Authorization: HMAC-SHA256 ...
```

Risk of **Host header poisoning** if the router trusts a raw client `Host` without validating authority, or if the gateway rewrites `Host` so the backend verifier sees something else. HTTP/2 uses `:authority`, and proxies may inject `Forwarded` / `X-Forwarded-Host`.

If choosing this model:

- Pin and validate effective authority/host at **trusted ingress**; never trust `X-Forwarded-Host` from the Internet.
- Verify SNI/TLS routing where applicable and check valid domain allowlists to stop domain confusion.
- **Sign host/authority** or an equivalent deterministic tenant/audience binding; **never sign only the path and let an unsigned Host switch tenants**.
- Allow only a trusted gateway to supply the original authority via authenticated, integrity-protected metadata.
- Host is not proof that the caller has permissions on that tenant.

### 2.4. Tenant in a Custom Header

Example:

```http
X-Tenant-Id: merchant-a
```

Headers fit well when avoiding tenant names in URIs, yet are easily omitted from canonical HMAC. If `X-Tenant-Id` affects routing or the tenant DB, **it must be signed or derived from information verified across a trust boundary**.

Failure mode:

```text
Authorization HMAC signs method + URI + body,
but DOES NOT sign X-Tenant-Id.

Attacker/intermediary changes:
  X-Tenant-Id: merchant-a -> merchant-b
MAC remains mathematically valid if the header is omitted from canonical input.
```

Headers can be used, provided normalized names/values, duplicate rejection, casing, and canonical ordering are defined. Never let both `X-Tenant-Id` and a query tenant act independently without explicit consistency/binding rules.

### 2.5. Tenant Inferred from the Principal

Some endpoints omit tenant from the request and use a default tenant from the credential's principal. That can be simple for **single-tenant** clients, yet for multi-tenant principals you must resolve which tenant is targeted and whether policy permits that action.

Wrong:

```text
if principal has many tenants:
    choose first tenant in database
```

A service account may hold different permissions across multiple tenants; picking "the first tenant" leaves the request with unstable semantics. Require an explicit route contract, a verified delegated tenant claim, or clearly defined principal-scoped endpoints.

## 3. Trust Boundary: Who Decides the Tenant?

### 3.1. Distinguish Receiving Data from Granting Access

An HTTP adapter may parse the tenant **before HMAC** for traffic shaping or coarse rate limiting, yet all such values remain **unauthenticated**. Never use them to:

- Attach an authenticated tenant principal.
- Bypass credential lookup or pick a raw tenant-wide shared secret.
- Query or export tenant data.
- Populate a `ThreadLocal` for business code prior to authorization.
- Access a secret manager or tenant DB at a user-supplied unvalidated path.

After MAC verification, the server retrieves the **authenticated principal** from the credential registry and checks the action/resource against the resolved **effective tenant**. Only upon `ALLOW` does it route to the corresponding tenant backend.

### 3.2. Standardized Request Processing Flow

```mermaid
sequenceDiagram
    autonumber
    participant C as HTTP Client / Signer
    participant G as Trusted API Gateway
    participant V as HMAC Verifier
    participant R as Credential Registry
    participant P as Tenant Authorization Policy
    participant T as Tenant Router
    participant D as Tenant Data Service
    C->>C: Select requested tenant in raw URI
    C->>C: Sign canonical bytes with method/raw URI/body/tenant binding
    C->>G: Request + Authorization(keyId, nonce, MAC)
    G->>V: Signed request bytes at trust boundary
    V->>R: Lookup audience/clientId/keyId
    R-->>V: Secret, status, authenticated principal
    V->>V: Rebuild canonical + HMAC + timestamp + nonce
    V->>V: Resolve requested tenant from signed route
    V->>P: principal + effective tenant + action/resource
    alt DENY
        P-->>V: Forbidden
        V-->>C: 403/404 per API policy
    else ALLOW
        P-->>V: Allowed
        V->>T: Immutable verified tenant context
        T->>D: Tenant-specific DB/queue/cache action
        D-->>C: Result per contract
    end
```

Key takeaway: **the router must never re-derive the tenant from an HMAC-unprotected source** after authorization returns `ALLOW`. If the gateway and backend resolve tenants differently, unify on a single contract protecting both source data and effective operations.

### 3.3. Tenant Confusion and IDOR/BOLA

*Insecure Direct Object Reference* / *Broken Object Level Authorization* can occur even when the HMAC passes.

For instance, a client authorized on tenant A sends:

```http
GET /v1/tenants/merchant-a/reports/report-991 HTTP/1.1
Authorization: HMAC-SHA256 ... (valid MAC)
```

If `report-991` actually belongs to tenant B while the backend checks permissions only against path tenant A, it can leak B's data. Therefore:

- Verify the tenant of the **actual resource**, not merely the tenant segment in the URL.
- Data access must filter by `tenant_id = authorizedTenantId`; resource IDs can collide or be guessable across tenants.
- Route context never replaces row-level/object-level authorization.
- Even if one principal has access to both A and B, verify **action** and **resource ownership** against the specific requested tenant.

Never rely solely on `WHERE id = :resourceId` when IDs are not globally unique or lack tenant-ownership checks.

## 4. Credential Registry and Tenant Authorization in HMAC

### 4.1. Composite Lookup Independent of User-Claimed Tenant

One model:

```text
CredentialRecord {
  audience       = payments-api-prod
  clientId       = settlement-worker
  keyId          = kid_2026_11
  principalId    = svc-settlement
  secretRef      = secret-manager://payments/...
  status         = ACTIVE
  algorithm      = HmacSHA256
  canonicalVer   = tenant-routing-v1
}

TenantPermission {
  principalId    = svc-settlement
  tenantId       = merchant-a
  action         = payouts:create
  effect         = ALLOW
}
```

Look up credentials by `(expectedAudience, claimedClientId, claimedKeyId)`. **Never make a self-claimed tenant the sole determinant of principal/secret**, as that turns tenant routing into a spoofable identity selector. Some systems namespace credentials by tenant, yet still bind the tenant inside the credential record and verify claims by policy after MAC—never treating the URL's `tenantId` as authority.

### 4.2. When a Principal Belongs to Multiple Tenants

Example:

| Principal | Tenant | Scope | Outcome for `POST /payouts` |
| --- | --- | --- | --- |
| `svc-settlement` | `merchant-a` | `payouts:create` | `ALLOW` |
| `svc-settlement` | `merchant-b` | `reports:read` | `DENY` payout |
| `svc-merchant-c` | `merchant-c` | `payouts:create` | `ALLOW` for C |
| `svc-merchant-c` | `merchant-a` | None | `DENY` |

The same credential for `svc-settlement` can sign **both** `merchant-a` and `merchant-b` requests with valid MACs. Yet policy allows payouts only in A. HMAC does not embed scopes in a self-authorizing manner; entitlements must come from the policy authority.

### 4.3. Never Trust Client-Supplied Scope/Tenant inside `Authorization`

Suppose a user adds:

```http
Authorization: HMAC-SHA256 clientId="settlement-worker", keyId="kid_2026_11", scope="admin", tenant="merchant-b", ...
```

Even if the client holds the secret and signs these fields, it **can arbitrarily pick the scope/tenant text**. The server must verify whether they **exist in granted policy**. "Signed" proves origin and claim integrity **under the credential**, not that the organization **authorized** the claim.

### 4.4. Cross-Tenant Credential Collisions

Two tenants can share textual `keyId` values. In a multi-client/multi-tenant system, never look up solely by `keyId`. Depending on the model, use `(audience, clientId, keyId)` bound to principal, or an internal namespace including the verified tenant. Never assign client B to principal A due to a key ID collision.

A Key ID should be an opaque public identifier **independent of the raw shared secret**; never use `Base64(secret)` as a key ID to "simplify tenant routing," since logs and headers would leak HMAC keys.

## 5. Canonical Request Protecting Tenant Routing

### 5.1. Educational Contract `tenant-routing-v1`

To illustrate end-to-end, this lesson uses **one single method** to specify the tenant: query `?tenant=...`. Specification:

- Exact method `POST`, exact URI `/v1/payouts?tenant=<slug>`, where slug is ASCII `[a-z0-9-]{1,32}`.
- Disallow duplicate queries, unrecognized parameters, percent-encoding, or fragments in the raw target. This is a tight subset for learning; real APIs need full canonicalization if accepting rich URLs.
- Exact `Content-Type` `application/json`; body is the **exact byte sequence** sent by the signer and received by the verifier.
- Custom `Authorization` scheme `HMAC-SHA256` with `clientId`, `keyId`, `timestamp`, `nonce`, and `signature`, strictly parsed, rejecting duplicates or unknown auth-params.
- `Idempotency-Key` is unpadded Base64URL of 16 random bytes, **stable across the same logical operation**.
- Timestamp in Unix epoch seconds, 16-byte CSPRNG nonce per signed attempt, raw 32-byte HMAC-SHA256 signature encoded as unpadded Base64URL.
- Audience comes from trusted verifier config `payments-api-prod`, not from an arbitrary Host or header.
- The request specifies one tenant **read from the signed raw target**, with no separate `X-Tenant-Id` in the contract.

HTTP example:

```http
POST /v1/payouts?tenant=merchant-a HTTP/1.1
Host: api.example.test
Content-Type: application/json
Authorization: HMAC-SHA256 clientId="settlement-worker", keyId="kid_2026_11", timestamp="<epoch-seconds>", nonce="<nonce>", signature="<signature>"
Idempotency-Key: <operation-id>
X-Content-SHA256: <body-digest>

{"amount":120000,"currency":"VND"}
```

Fields `<...>` are placeholders. This is a **lesson-specific scheme**, not default HTTP or RFC 9421. In production, publish exact protocol rules rather than letting SDKs guess.

### 5.2. 12-Line Canonical Format Binding Tenant via URI

```text
HMAC-SHA256
tenant-routing-v1
payments-api-prod
settlement-worker
kid_2026_11
POST
/v1/payouts?tenant=merchant-a
application/json
<sha256-exact-body-base64url>
<idempotency-key>
<timestamp-epoch-seconds>
<nonce-base64url>
```

| Line | Field | Meaning |
| --- | --- | --- |
| 1 | Algorithm `HMAC-SHA256` | Pins the algorithm; prevents downgrades. |
| 2 | Canonical version | Prevents contract drift across SDK/gateway/backend. |
| 3 | Audience | Trusted service target; blocks cross-environment credential reuse. |
| 4 | Client ID | Binds declared client to the MAC. |
| 5 | Key ID | Binds selected credential record to the MAC. |
| 6 | HTTP method | Protects the create action; prevents GET-to-POST swaps. |
| **7** | **Raw URI/query** | **`tenant=merchant-a` is signed; editing to B breaks MAC.** |
| 8–9 | `Content-Type` and body SHA-256 | Protects exact body bytes. |
| 10 | `Idempotency-Key` | Remains constant when retrying the same business operation. |
| 11–12 | Timestamp/nonce | Freshness and replay protection. |

Computation:

```text
bodyHash = Base64URL_NoPadding(SHA256(exactBodyBytes))
canonical = join(LF, twelveFields)  # UTF-8, no final LF
macBytes = HMAC-SHA256(rawSharedSecretForKeyId, UTF8(canonical))
signature = Base64URL_NoPadding(macBytes)  # raw MAC 32 bytes -> 43 chars
```

**Do not sign only the tenant text while omitting raw URI/method/body:** routing also depends on action and resource. This contract protects the tenant **through the exact raw request-target**. If `Host` or `X-Tenant-Id` selects the tenant without appearing in the canonical input or trusted context, the contract **does not protect** that source; define a different contract rather than silently reusing signatures.

### 5.3. Example of Attack Modifying Tenant After Signing

```text
Original:
  path = /v1/payouts?tenant=merchant-a
  MAC_A = HMAC(secret, canonical(..., path A, body A))

Attacker/proxy changes only:
  path = /v1/payouts?tenant=merchant-b
  MAC = MAC_A (unchanged)

Verifier:
  expected = HMAC(secret, canonical(..., path B, body A))
  expected != MAC_A -> reject.
```

This property holds only if the verifier actually constructs canonical bytes from **the exact URI used to decide routing**. If the verifier signs/checks tenant A while the router selects B from a header outside the canonical input, a valid MAC **is not enough** to stop tenant-confusion attacks.

### 5.4. Verifying HMAC Is Not Yet Tenant Authorization

A principal holding a valid secret can generate `MAC_B = HMAC(secret, canonical(..., path B, body B))` for tenant B; the signature is mathematically **valid**. Thus you must enforce:

```text
requested = resolveTenantFromSignedTarget(request.rawTarget)
principal = credentialRecord.principal AFTER valid HMAC
if not policy.allows(principal, requested, "payouts:create"):
    reject authorization
else:
    route to trustedTenantMapping[requested]
```

Never treat `keyId` as the tenant ID. Never grant permissions merely because both the requested tenant and client ID are valid ASCII strings.

## 6. Gateways/Proxies: Preserving Requested and Effective Tenant

### 6.1. Path Rewrites Can Break MAC Even Without Changing the Tenant

```text
Client signs:
  POST /public/v1/payouts?tenant=merchant-a

Gateway changes:
  POST /internal/v1/payouts?tenant=merchant-a

Backend verifies against /internal/v1/... -> canonical differs, BAD_MAC.
```

This is a **trust-boundary** issue, not a wrong raw secret. Choose one clean architecture:

1. **HMAC verifier at the gateway before rewriting:** the gateway checks request/nonce/key status, resolves tenant, and authorizes or passes principal + signed operation context over a trusted internal channel; the backend **ignores** user-supplied `X-Verified-Tenant`.
2. **Verifier at the backend:** the gateway must preserve the original signed fields or pass the original raw target/authority in **tamper-proof internal metadata**. Never trust `X-Original-URI` / `Forwarded` straight from the Internet.
3. **Separate delegation protocol:** the gateway issues an internal assertion binding principal + effective tenant + audience + action + expiry over a trusted channel; never pretend a Bearer or forwarded header is the original MAC.

Test redirects, HTTP/1.1 `Host` and HTTP/2 `:authority`, reverse-proxy normalization, `Content-Encoding`, body streaming, and duplicate headers in practice.

### 6.2. Client Self-Asserting `X-Authenticated-Tenant`

Wrong:

```http
POST /v1/payouts?tenant=merchant-a HTTP/1.1
X-Authenticated-Tenant: merchant-b
Authorization: HMAC-SHA256 ... signed for merchant-a
```

If the backend prioritizes `X-Authenticated-Tenant`, an attacker can trigger tenant B while the HMAC binds only tenant A. Gateways and backends must strip all Internet-sent internal identity/tenant headers, construct fresh context **only after** authentication and authorization, and protect internal transport/metadata.

A request carrying both a URI `tenant` and a disagreeing header must be rejected under this lesson's contract. Never let the proxy pick A while the backend picks B.

### 6.3. Tenant Mapping Must Never Concatenate Raw User Input into System Paths

Do not:

```java
// WRONG: tenant is an unvalidated string; path traversal / injection risk.
Path tenantDir = Path.of("/data/tenants/" + request.tenant());
Connection conn = openJdbc("jdbc:postgresql://" + request.tenant());
```

Instead, map the **authorized tenant** through a trusted registry/configuration:

```text
tenantRouter.resolve("merchant-a") -> TrustedTenantRoute(
    dataSourceRef="ds-tenant-17",
    region="ap-southeast-1",
    policyRevision=83
)
```

Never let raw tenant IDs from URIs become SQL identifiers, filesystem paths, object storage buckets, or unvalidated internal service URLs. The tenant routing registry requires admin permissions and dedicated policy, allowing physical locations to change without altering the logical tenant ID in signatures.

## 7. Tenant Context Must Persist Across All Data Layers

### 7.1. Binding Tenant to Database and Resource Ownership

Suppose the HMAC verifier authenticated `svc-settlement` and policy permitted a payout in `merchant-a`. The backend then runs:

```sql
-- WRONG: resourceId may exist in another tenant.
SELECT * FROM payouts WHERE payout_id = :payout_id;
```

Instead, queries must **bind the authorized tenant**:

```sql
-- Illustrative; :authorized_tenant_id comes from VerifiedTenantContext.
SELECT payout_id, amount, status
FROM payouts
WHERE tenant_id = :authorized_tenant_id
  AND payout_id = :payout_id;
```

For `UPDATE`/`DELETE`, include the tenant condition too; verify affected row counts and use-case authorization. Row-level security (RLS), DB roles, schema-per-tenant, or database-per-tenant can serve **as additional defense layers**, while the application must still pass the exact context.

Even when resource IDs are globally unique, never omit object-ownership checks: a well-formatted ID does not prove permission to access it.

### 7.2. Immutable Tenant Context Cannot Be Overwritten Downstream

A good internal object:

```java
record VerifiedTenantContext(
        String audience,
        String authenticatedPrincipal,
        String tenantId,
        String action,
        String routeRevision) {}
```

Construct this object **only after** HMAC and authorization pass. Never push an unsigned `X-Tenant-Id` into a `ThreadLocal` or let business layers overwrite the context from a fresh URL or header.

If using `ThreadLocal` for legacy frameworks, clear it in `finally` before returning threads to the pool. In async/reactive execution, **`ThreadLocal` can be lost or leaked across tasks**; prefer explicit context passing or framework-supported context propagation. Never trust tenant data inside client-supplied trace baggage.

### 7.3. Caches and Idempotency Must Have Tenant Namespaces

Wrong cache:

```text
cacheKey = "payout:" + payoutId
```

If `payoutId` collides between tenants A and B, the server can serve A's payload to B. Use:

```text
cacheKey = (authorizedTenant, resourceType, resourceId, scope/version)
```

A key like `(tenant, payoutId)` is not enough for every cache: also consider ACLs, representation/visibility, locale, or policy revisions if responses depend on permissions. Avoid caching sensitive responses with unsafe `Cache-Control` in shared HTTP caches; `Authorization` carries specific caching semantics per RFC 9110/9111. Never rely on `Vary` over an **unsigned tenant header** as authorization.

Idempotency works similarly:

```text
idempotencyLookupKey = (
    expectedAudience, authenticatedPrincipal, effectiveTenant, operationId
)
fingerprint = SHA256(method || rawTarget || bodyHash || semanticFields)
```

This is an illustrative model. When one principal serves multiple tenants, putting the effective tenant in the namespace prevents collisions and cross-tenant result leaks. `operationId` must be **HMAC-protected** and stay constant across retries of the same logical operation. Nonces, by contrast, are **fresh per signed attempt**; never use a nonce as an `Idempotency-Key`.

### 7.4. Job Queues and Event Consumers Must Not Blindly Trust Tenant IDs

Example:

```text
HMAC verifier -> queue "create payout" -> worker -> tenant DB
```

If the queue payload contains only `{"tenantId":"merchant-b","payoutId":"..."}` without trusted context or capability binding, the worker may act on a different tenant than was authorized. Enforce:

- Authenticated and authorized producers emitting **effective tenant** from trusted context.
- Transport, queue ACLs, and message signing/integrity or a trusted internal channel per threat model.
- Workers verifying message origin, policy, and required tenant/resource bindings—especially when tasks run asynchronously and permissions may change.
- Tenant/operation idempotency on the consumer side if side effects may be redelivered.
- Never read tenant from user-editable fields like `traceId` or unprotected message headers.

### 7.5. Tenant Affinity Is Not Access Permission

A load balancer may pick a cluster by tenant for performance. Yet routing to cluster A **does not prove** the principal has access to tenant A. Separate:
- **Routing decision:** which region/DB hosts tenant A?
- **Authorization decision:** is this principal allowed to run this action on tenant A?

If a tenant migrates from DB-1 to DB-2, update mappings via a trusted revisioned registry. Clients still sign logical tenant ID A; never let clients pick DB-2 via a header and bypass policy.

## 8. Timestamps/Nonces, Rotation, and Cross-Tenant Replay

### 8.1. Do Not Confuse Anti-Replay with Tenant Routing

An HMAC signature proves only that request bytes match the credential. If an attacker captures the exact request inside the timestamp window, the MAC remains valid. Enforce freshness:

```text
serverNow - P <= signedTimestamp <= serverNow + F
P = 300 seconds
F = 60 seconds
```

A 16-byte CSPRNG nonce must be claimed **atomically** in a shared replay store. An appropriate scope when the contract requires nonces to be unique **across the principal** is:

```text
replayKey = (expectedAudience, authenticatedPrincipalId, nonce)
```

When a principal holds rights across multiple tenants, scoping **solely by tenant** can let the same nonce pass across two tenants. Even though signing the raw tenant in canonical bytes forces re-signing when changing tenants, using principal-scoped nonces prevents clients from reusing nonces or causing mix-ups across multiple key IDs. Alternatives are valid only if the protocol explicitly defines the uniqueness domain and threat model and every SDK/verifier follows identical rules.

### 8.2. Nonce TTL Differs from Idempotency TTL

Under the policy above, a timestamp `t` is valid from `t-F` to `t+P`. If claimed early at `t-F`, the nonce must be remembered until `t+P`: at least `P+F = 360 seconds` plus safety margin, e.g., **370 seconds**. TTL must never be shortened just because a signer switches tenants, rotates keys, or logs out.

Business idempotency may retain operation records much longer (per API contract), because retries after lost responses can arrive long after the first attempt's timestamp/nonce expired. **Never substitute a nonce store for business idempotency.**

### 8.3. Rotation Must Preserve Principal/Tenant Binding

Example:

```text
Credential K_old -> principal svc-settlement, tenant A: payouts:create
Credential K_new -> principal svc-settlement, tenant A: payouts:create
```

Retrying the same operation after rotation:

```text
Attempt 1: keyId=K_old, timestamp=T1, nonce=N1, opId=OP-42, tenant=A
Attempt 2: keyId=K_new, timestamp=T2, nonce=N2, opId=OP-42, tenant=A
```

Keep the same logical operation, tenant, and body; recompute HMAC over the new key ID, timestamp, and nonce. The idempotency namespace should rely on **authenticated principal and tenant**, never partitioning by key ID so `K_new` triggers a duplicate effect.

If attempt 2 unexpectedly switches tenant to B while keeping `OP-42`, the system must not blindly return A's result to B. Under a per-tenant namespace, it is **a different operation per policy**; under a global per-principal namespace, a fingerprint conflict must block B from substituting for A. Explicitly specify this API semantics.

### 8.4. Revoked HMAC Keys Must Never Route Tenants

A `REVOKED` key can still produce a mathematically valid MAC from its old raw secret. The verifier must reject it before authorization and routing. Never "let old keys enter read-only tenants" unless that is an explicitly published policy for still-valid credentials; when a key is suspected compromised, revoke per incident response.

Planned rotations may grant a finite-deadline verify-only grace period for the old key. State and expiry policies are evaluated against **server time**, never the client-signed `timestamp`. Old registry backups must never silently return a revoked key to `ACTIVE`.

## 9. Java 17: Simulating HMAC Verifier and Tenant Router

The `TenantRoutingHmacDemo.java` example uses JDK 17 with no frameworks. It focuses on the boundary **valid MAC ≠ tenant permission** and the rule **route solely from verified context**.

### 9.1. Behaviors Demonstrated by the Example

1. Client `settlement-worker` holds `payouts:create` on `merchant-a`, yet **lacks** that action on `merchant-b`.
2. `merchant-b-worker` is provisioned with an independent secret; `keyId` can **textually collide** on `kid_2026_11` without mixing the two clients.
3. Signer uses `settlement-worker`'s key to compute a valid MAC for tenant A → routes to backend A.
4. **Editing `tenant=merchant-a` to `tenant=merchant-b` after signing** → invalid MAC, even on the same endpoint.
5. **Signing a new request for tenant B** using `settlement-worker`'s valid secret → valid HMAC, yet **`FORBIDDEN`** for lack of permission.
6. Requests supplying `X-Verified-Tenant: merchant-b` are rejected before any backend could use it to switch tenants.
7. **Replaying the exact signed attempt** is rejected by the principal-scoped nonce store.
8. Tenant `merchant-orphan` is allowed by policy in the fixture yet **lacks a route mapping** → fails closed rather than falling back to a default tenant backend.
9. `K_new` issued to the same principal with a different `keyId` still has access only to tenant A; revoked `K_old` is no longer accepted.
10. Registry outages reject authentication and are distinguished from `UNKNOWN_KEY` in diagnostics.
11. `Idempotency-Key` of a logical operation stays unchanged when retries transition from `K_old` to `K_new`; business transactions **are not simulated**.

### 9.2. Security Model in the Demo

```text
HTTP WireRequest
  | strict parser (ignores client-injected headers)
  v
AuthFields(clientId,keyId,timestamp,nonce,signature)
  | registry lookup by (trusted audience, clientId, keyId)
  v
Credential(PRINCIPAL, rawSecret, status)
  | exact canonical HMAC-SHA256, timestamp, nonce claim
  v
AuthenticatedPrincipal
  | parse tenant from SIGNED rawTarget
  | policy authorize(action=payouts:create, tenant)
  v
VerifiedTenantContext
  | trusted tenant routing table
  v
Trusted destination (cluster/schema ref)
```

The verifier processes only a Java `WireRequest` already normalized by an HTTP adapter. Production must check framing, transfer/content encodings, duplicate `Host`/`Authorization`/`Idempotency-Key`, request smuggling, and raw URI semantics before constructing this object. The demo includes an auxiliary validator catching duplicate `Authorization` headers and self-asserted `X-Verified-Tenant` headers.

### 9.3. Complete Java 17 Code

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
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class TenantRoutingHmacDemo {
    private static final String AUDIENCE = "payments-api-prod";
    private static final long PAST = 300L;
    private static final long FUTURE = 60L;

    private static final Pattern IDENTIFIER =
            Pattern.compile("[A-Za-z0-9_-]{1,64}");
    private static final Pattern EPOCH =
            Pattern.compile("[1-9][0-9]{0,11}");
    private static final Pattern RAW_TARGET =
            Pattern.compile("/v1/payouts\\?tenant=([a-z0-9-]{1,32})");

    // Safe auth-param subset specifically for this educational contract.
    private static final Pattern AUTH_SCHEME = Pattern.compile(
            "(?i)^HMAC-SHA256[ \\t]+(.+)$");
    private static final Pattern AUTH_PARAM = Pattern.compile(
            "^[ \\t]*([A-Za-z][A-Za-z0-9_-]*)[ \\t]*"
            + "=[ \\t]*\"([A-Za-z0-9_-]+)\"[ \\t]*$");

    private static final Base64.Encoder ENCODE =
            Base64.getUrlEncoder().withoutPadding();
    private static final Base64.Decoder DECODE =
            Base64.getUrlDecoder();

    private TenantRoutingHmacDemo() {}

    enum Verdict {
        ACCEPTED, INVALID_INPUT, UNKNOWN_CREDENTIAL, INVALID_MAC,
        OUTSIDE_WINDOW, REPLAYED, FORBIDDEN,
        ROUTE_UNAVAILABLE, DEPENDENCY_UNAVAILABLE
    }

    record KeyRef(String audience, String clientId, String keyId) {}

    record Credential(
            KeyRef ref, String principal, byte[] rawSecret,
            boolean active) {
        Credential {
            rawSecret = Objects.requireNonNull(rawSecret).clone();
        }
        @Override public byte[] rawSecret() {
            return rawSecret.clone();
        }
        Credential revoked() {
            return new Credential(ref, principal, rawSecret, false);
        }
    }

    record Operation(
            String method, String rawTarget, String contentType,
            byte[] body, String operationId) {
        Operation {
            body = Objects.requireNonNull(body).clone();
        }
        @Override public byte[] body() {
            return body.clone();
        }
    }

    record AuthFields(
            String clientId, String keyId, String timestamp,
            String nonce, String signature) {}

    record WireRequest(
            Operation operation, List<String> authorizationFields,
            String declaredBodyHash,
            Map<String, String> untrustedExtraHeaders) {
        WireRequest {
            authorizationFields = List.copyOf(
                    Objects.requireNonNull(authorizationFields));
            untrustedExtraHeaders = Map.copyOf(
                    Objects.requireNonNull(untrustedExtraHeaders));
        }
    }

    record VerifiedTenantContext(
            String audience, String principal,
            String tenantId, String action, String backendRef) {}

    record Result(Verdict verdict, VerifiedTenantContext context) {
        static Result deny(Verdict reason) {
            return new Result(reason, null);
        }
    }

    static final class RegistryUnavailable
            extends RuntimeException {}

    static final class CredentialRegistry {
        private final ConcurrentMap<KeyRef, Credential> entries =
                new ConcurrentHashMap<>();
        private volatile boolean available = true;

        void register(Credential credential) {
            if (entries.putIfAbsent(
                    credential.ref(), credential) != null) {
                throw new IllegalArgumentException(
                        "Duplicate credential record");
            }
        }

        Credential lookup(KeyRef ref) {
            if (!available) {
                throw new RegistryUnavailable();
            }
            return entries.get(ref);
        }

        void revoke(KeyRef ref) {
            entries.computeIfPresent(ref, (ignored, old) ->
                    old.revoked());
        }

        void setAvailable(boolean next) {
            available = next;
        }
    }

    static final class TenantPolicy {
        // Simulates only a single-JVM ACL. Production uses an authority
        // with trusted principal, action, resource, and revision.
        private final Set<String> grants =
                ConcurrentHashMap.newKeySet();

        void grant(String principal, String tenant, String action) {
            grants.add(principal + "|" + tenant + "|" + action);
        }

        boolean allows(
                String principal, String tenant, String action) {
            return grants.contains(
                    principal + "|" + tenant + "|" + action);
        }
    }

    static final class TenantRouter {
        // This map is TRUSTED configuration data, not read from headers.
        private final Map<String, String> backends = new HashMap<>();

        void map(String tenant, String destination) {
            backends.put(tenant, destination);
        }

        String backendFor(String tenant) {
            return backends.get(tenant);
        }
    }

    static final class DemoNonceStore {
        // No TTL, persistence, or multi-node sync; illustrative only.
        private final Set<String> used =
                ConcurrentHashMap.newKeySet();

        boolean claim(
                String audience, String principal, String nonce) {
            return used.add(audience + "|" + principal + "|" + nonce);
        }
    }

    static byte[] randomBytes(SecureRandom rng, int length) {
        byte[] result = new byte[length];
        rng.nextBytes(result);
        return result;
    }

    static String token(SecureRandom rng) {
        byte[] bytes = randomBytes(rng, 16);
        String value = ENCODE.encodeToString(bytes);
        Arrays.fill(bytes, (byte) 0);
        return value;
    }

    static byte[] strictBase64Url(
            String text, int expectedText, int expectedBytes) {
        if (text == null || text.length() != expectedText
                || !text.matches("[A-Za-z0-9_-]+")) {
            throw new IllegalArgumentException(
                    "Invalid Base64URL syntax");
        }
        byte[] bytes = DECODE.decode(text);
        if (bytes.length != expectedBytes
                || !ENCODE.encodeToString(bytes).equals(text)) {
            throw new IllegalArgumentException(
                    "Noncanonical Base64URL");
        }
        return bytes;
    }

    static String requestedTenant(String rawTarget) {
        if (rawTarget == null) {
            throw new IllegalArgumentException("Missing raw target");
        }
        Matcher matcher = RAW_TARGET.matcher(rawTarget);
        if (!matcher.matches()) {
            throw new IllegalArgumentException(
                    "Ambiguous or unsupported tenant route");
        }
        return matcher.group(1);
    }

    static void validateOperation(Operation op) {
        if (op == null || !"POST".equals(op.method())
                || !"application/json".equals(op.contentType())
                || op.body().length == 0
                || op.body().length > 1_048_576) {
            throw new IllegalArgumentException("Invalid operation");
        }
        requestedTenant(op.rawTarget());
        strictBase64Url(op.operationId(), 22, 16);
    }

    static AuthFields parseAuth(List<String> headerLines) {
        if (headerLines == null || headerLines.size() != 1
                || headerLines.get(0) == null) {
            throw new IllegalArgumentException(
                    "Exactly one Authorization field required");
        }
        String value = headerLines.get(0);
        if (value.length() > 512) {
            throw new IllegalArgumentException("Authorization too long");
        }
        for (int i = 0; i < value.length(); i++) {
            char c = value.charAt(i);
            if (c > 126 || (c < 32 && c != '\t')) {
                throw new IllegalArgumentException(
                        "Unsafe Authorization character");
            }
        }
        Matcher scheme = AUTH_SCHEME.matcher(value);
        if (!scheme.matches()) {
            throw new IllegalArgumentException(
                    "Wrong authentication scheme");
        }
        String[] parts = scheme.group(1).split(",", -1);
        if (parts.length != 5) {
            throw new IllegalArgumentException("Five params required");
        }
        Map<String, String> params = new HashMap<>();
        Set<String> allowed = Set.of(
                "clientid", "keyid", "timestamp", "nonce", "signature");
        for (String part : parts) {
            Matcher m = AUTH_PARAM.matcher(part);
            if (!m.matches()) {
                throw new IllegalArgumentException("Malformed auth-param");
            }
            String name = m.group(1).toLowerCase(Locale.ROOT);
            if (!allowed.contains(name)
                    || params.putIfAbsent(name, m.group(2)) != null) {
                throw new IllegalArgumentException(
                        "Unknown/duplicate auth-param");
            }
        }
        AuthFields auth = new AuthFields(
                params.get("clientid"), params.get("keyid"),
                params.get("timestamp"), params.get("nonce"),
                params.get("signature"));
        if (auth.clientId() == null || auth.keyId() == null
                || !IDENTIFIER.matcher(auth.clientId()).matches()
                || !IDENTIFIER.matcher(auth.keyId()).matches()
                || auth.timestamp() == null
                || !EPOCH.matcher(auth.timestamp()).matches()) {
            throw new IllegalArgumentException(
                    "Invalid client/key/timestamp");
        }
        strictBase64Url(auth.nonce(), 22, 16);
        strictBase64Url(auth.signature(), 43, 32);
        return auth;
    }

    static String authorization(AuthFields auth) {
        return "HMAC-SHA256 "
                + "clientId=\"" + auth.clientId() + "\", "
                + "keyId=\"" + auth.keyId() + "\", "
                + "timestamp=\"" + auth.timestamp() + "\", "
                + "nonce=\"" + auth.nonce() + "\", "
                + "signature=\"" + auth.signature() + "\"";
    }

    static void rejectExternalTenantClaims(
            Map<String, String> extra) {
        for (String header : extra.keySet()) {
            if (header.equalsIgnoreCase("X-Tenant-Id")
                    || header.equalsIgnoreCase("X-Verified-Tenant")
                    || header.equalsIgnoreCase(
                            "X-Authenticated-Principal")) {
                throw new IllegalArgumentException(
                        "Untrusted tenant/principal header");
            }
        }
    }

    static byte[] sha256(byte[] data)
            throws GeneralSecurityException {
        return MessageDigest.getInstance("SHA-256").digest(data);
    }

    static String canonical(
            Operation operation, AuthFields auth, String bodyHash) {
        validateOperation(operation);
        if (auth == null || auth.clientId() == null
                || auth.keyId() == null
                || !IDENTIFIER.matcher(auth.clientId()).matches()
                || !IDENTIFIER.matcher(auth.keyId()).matches()
                || !EPOCH.matcher(auth.timestamp()).matches()) {
            throw new IllegalArgumentException("Invalid auth fields");
        }
        strictBase64Url(auth.nonce(), 22, 16);
        strictBase64Url(bodyHash, 43, 32);
        return String.join("\n",
                "HMAC-SHA256",
                "tenant-routing-v1",
                AUDIENCE,
                auth.clientId(),
                auth.keyId(),
                operation.method(),
                operation.rawTarget(), // Contains the signed tenant.
                operation.contentType(),
                bodyHash,
                operation.operationId(),
                auth.timestamp(),
                auth.nonce());
        // 12 UTF-8 lines; LF; no trailing LF.
    }

    static byte[] hmac(
            byte[] rawSecret, String canonicalText)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(rawSecret, "HmacSHA256"));
        return mac.doFinal(
                canonicalText.getBytes(StandardCharsets.UTF_8));
    }

    static WireRequest sign(
            Credential credential, Operation operation,
            Clock clock, SecureRandom rng)
            throws GeneralSecurityException {
        validateOperation(operation);
        String timestamp =
                Long.toString(Instant.now(clock).getEpochSecond());
        String nonce = token(rng);
        String hash = ENCODE.encodeToString(
                sha256(operation.body()));
        AuthFields unsigned = new AuthFields(
                credential.ref().clientId(),
                credential.ref().keyId(),
                timestamp, nonce, "");
        String signature = ENCODE.encodeToString(
                hmac(credential.rawSecret(),
                        canonical(operation, unsigned, hash)));
        AuthFields signed = new AuthFields(
                unsigned.clientId(), unsigned.keyId(),
                timestamp, nonce, signature);
        return new WireRequest(
                operation, List.of(authorization(signed)),
                hash, Map.of());
    }

    static Result verifyAndRoute(
            WireRequest request, CredentialRegistry registry,
            TenantPolicy policy, TenantRouter router,
            DemoNonceStore nonceStore, Clock serverClock)
            throws GeneralSecurityException {
        try {
            if (request == null) {
                throw new IllegalArgumentException("Missing request");
            }
            validateOperation(request.operation());
            rejectExternalTenantClaims(
                    request.untrustedExtraHeaders());
            AuthFields auth =
                    parseAuth(request.authorizationFields());

            // clientId/keyId are only hints until MAC passes.
            KeyRef ref = new KeyRef(
                    AUDIENCE, auth.clientId(), auth.keyId());
            Credential credential = registry.lookup(ref);
            if (credential == null || !credential.active()) {
                return Result.deny(Verdict.UNKNOWN_CREDENTIAL);
            }

            long now =
                    Instant.now(serverClock).getEpochSecond();
            long timestamp = Long.parseLong(auth.timestamp());
            if (timestamp < Math.subtractExact(now, PAST)
                    || timestamp > Math.addExact(now, FUTURE)) {
                return Result.deny(Verdict.OUTSIDE_WINDOW);
            }

            byte[] bodyDigest = sha256(request.operation().body());
            byte[] suppliedDigest = strictBase64Url(
                    request.declaredBodyHash(), 43, 32);
            if (!MessageDigest.isEqual(bodyDigest, suppliedDigest)) {
                return Result.deny(Verdict.INVALID_MAC);
            }

            byte[] suppliedMac = strictBase64Url(
                    auth.signature(), 43, 32);
            byte[] expectedMac = hmac(
                    credential.rawSecret(),
                    canonical(request.operation(), auth,
                            ENCODE.encodeToString(bodyDigest)));
            if (!MessageDigest.isEqual(expectedMac, suppliedMac)) {
                return Result.deny(Verdict.INVALID_MAC);
            }

            // Claim only AFTER MAC, keyed by authenticated principal.
            if (!nonceStore.claim(
                    AUDIENCE, credential.principal(), auth.nonce())) {
                return Result.deny(Verdict.REPLAYED);
            }

            // Tenant is resolved from the EXACT rawTarget covered by MAC.
            String tenant =
                    requestedTenant(request.operation().rawTarget());
            String action = "payouts:create";
            if (!policy.allows(
                    credential.principal(), tenant, action)) {
                return Result.deny(Verdict.FORBIDDEN);
            }

            // Never fall back to a default backend if trusted route is missing.
            String backend = router.backendFor(tenant);
            if (backend == null) {
                return Result.deny(Verdict.ROUTE_UNAVAILABLE);
            }

            VerifiedTenantContext context =
                    new VerifiedTenantContext(
                            AUDIENCE, credential.principal(),
                            tenant, action, backend);
            return new Result(Verdict.ACCEPTED, context);
        } catch (RegistryUnavailable ex) {
            return Result.deny(Verdict.DEPENDENCY_UNAVAILABLE);
        } catch (IllegalArgumentException | ArithmeticException ex) {
            return Result.deny(Verdict.INVALID_INPUT);
        }
    }

    static Credential credential(
            SecureRandom rng, String clientId, String keyId,
            String principal) {
        return new Credential(
                new KeyRef(AUDIENCE, clientId, keyId),
                principal, randomBytes(rng, 32), true);
    }

    static Operation withTenant(Operation original, String tenant) {
        return new Operation(
                original.method(),
                "/v1/payouts?tenant=" + tenant,
                original.contentType(),
                original.body(),
                original.operationId());
    }

    static Clock at(long epochSecond) {
        return Clock.fixed(
                Instant.ofEpochSecond(epochSecond), ZoneOffset.UTC);
    }

    static void show(
            String name, WireRequest request,
            CredentialRegistry registry, TenantPolicy policy,
            TenantRouter router, DemoNonceStore nonces, Clock clock)
            throws GeneralSecurityException {
        Result result = verifyAndRoute(
                request, registry, policy, router, nonces, clock);
        System.out.println(name + ": " + result.verdict());
        if (result.context() != null) {
            System.out.println("  Verified tenant: "
                    + result.context().tenantId());
            System.out.println("  Trusted backend: "
                    + result.context().backendRef());
        }
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        final long t0 = 1_700_000_000L; // Fixture, not wall-clock time.
        SecureRandom rng = new SecureRandom();
        Clock clock = at(t0);
        CredentialRegistry registry = new CredentialRegistry();
        TenantPolicy policy = new TenantPolicy();
        TenantRouter router = new TenantRouter();
        DemoNonceStore nonces = new DemoNonceStore();

        Credential settlement = credential(
                rng, "settlement-worker", "kid_2026_11",
                "svc-settlement");
        Credential merchantB = credential(
                rng, "merchant-b-worker", "kid_2026_11",
                "svc-merchant-b");
        registry.register(settlement);
        registry.register(merchantB);

        policy.grant(
                "svc-settlement", "merchant-a", "payouts:create");
        policy.grant(
                "svc-settlement", "merchant-orphan", "payouts:create");
        policy.grant(
                "svc-merchant-b", "merchant-b", "payouts:create");

        router.map("merchant-a", "ds-tenant-17");
        router.map("merchant-b", "ds-tenant-21");

        Operation opA = new Operation(
                "POST", "/v1/payouts?tenant=merchant-a",
                "application/json",
                "{\"amount\":120000,\"currency\":\"VND\"}"
                        .getBytes(StandardCharsets.UTF_8),
                token(rng));
        WireRequest validA = sign(settlement, opA, clock, rng);

        show("Valid A", validA,
                registry, policy, router, nonces, clock);

        // Alter tenant after signing, keeping Authorization and MAC.
        WireRequest changedTenant = new WireRequest(
                withTenant(opA, "merchant-b"),
                validA.authorizationFields(),
                validA.declaredBodyHash(), Map.of());
        show("Tampered tenant after signing", changedTenant,
                registry, policy, router, nonces, clock);

        // Properly signed with S_settlement for tenant B;
        // authentication may pass, yet authorization must deny.
        WireRequest validMacWrongTenant = sign(
                settlement, withTenant(opA, "merchant-b"), clock, rng);
        show("Valid MAC, unauthorized tenant",
                validMacWrongTenant,
                registry, policy, router, nonces, clock);

        // Caller attempts to inject fake internal header.
        WireRequest forgedHeader = new WireRequest(
                opA, validA.authorizationFields(),
                validA.declaredBodyHash(),
                Map.of("X-Verified-Tenant", "merchant-b"));
        show("Forged internal tenant header", forgedHeader,
                registry, policy, router, nonces, clock);

        // Client B with colliding textual keyId yet different
        // raw secret and principal.
        WireRequest validB = sign(
                merchantB, withTenant(opA, "merchant-b"), clock, rng);
        show("Valid B with same keyId text", validB,
                registry, policy, router, nonces, clock);

        show("Replay valid A", validA,
                registry, policy, router, nonces, clock);

        WireRequest noRoute = sign(
                settlement, withTenant(opA, "merchant-orphan"),
                clock, rng);
        show("Authorized tenant but no physical route", noRoute,
                registry, policy, router, nonces, clock);

        // Do not fall back to client A when key lookup misses.
        Credential unregistered = credential(
                rng, "unknown-worker", "kid_unknown",
                "svc-unknown");
        WireRequest unknown = sign(
                unregistered, opA, clock, rng);
        show("Unknown credential", unknown,
                registry, policy, router, nonces, clock);

        // Distinct from NOT_FOUND: registry outage must fail closed.
        WireRequest duringOutage = sign(
                settlement, opA, clock, rng);
        registry.setAvailable(false);
        show("Credential registry outage", duringOutage,
                registry, policy, router, nonces, clock);
        registry.setAvailable(true);
        show("Recovered registry", duringOutage,
                registry, policy, router, nonces, clock);

        // Rotation to K_new: principal/tenant policy stays intact.
        Credential rotated = credential(
                rng, "settlement-worker", "kid_2026_12",
                "svc-settlement");
        registry.register(rotated);
        WireRequest signedByNewKey = sign(
                rotated, opA, clock, rng);
        show("Rotated key, same tenant", signedByNewKey,
                registry, policy, router, nonces, clock);
        System.out.println("Idempotency-Key unchanged: "
                + opA.operationId().equals(
                        signedByNewKey.operation().operationId()));

        registry.revoke(settlement.ref());
        WireRequest oldRevoked = sign(
                settlement, opA, clock, rng);
        show("Revoked old key", oldRevoked,
                registry, policy, router, nonces, clock);
    }
}
```

Expected output (explanatory output only; actual raw secrets and nonces are random):

```text
Valid A: ACCEPTED
  Verified tenant: merchant-a
  Trusted backend: ds-tenant-17
Tampered tenant after signing: INVALID_MAC
Valid MAC, unauthorized tenant: FORBIDDEN
Forged internal tenant header: INVALID_INPUT
Valid B with same keyId text: ACCEPTED
  Verified tenant: merchant-b
  Trusted backend: ds-tenant-21
Replay valid A: REPLAYED
Authorized tenant but no physical route: ROUTE_UNAVAILABLE
Unknown credential: UNKNOWN_CREDENTIAL
Credential registry outage: DEPENDENCY_UNAVAILABLE
Recovered registry: ACCEPTED
  Verified tenant: merchant-a
  Trusted backend: ds-tenant-17
Rotated key, same tenant: ACCEPTED
  Verified tenant: merchant-a
  Trusted backend: ds-tenant-17
Idempotency-Key unchanged: true
Revoked old key: UNKNOWN_CREDENTIAL
```

### 9.4. Analyzing the Most Critical Security Cases

**Case A — Modifying tenant after signing.** The signer emits `/v1/payouts?tenant=merchant-a` and `MAC_A`. An attacker or gateway changes it to `merchant-b` while keeping `MAC_A`. Because the canonical string contains the **raw request-target**, the verifier computes `expected HMAC_B` and returns `INVALID_MAC`. No tenant context is created and no business operation executes.

**Case B — Real signer deliberately signing an unauthorized tenant.** The signer holding `S_settlement` creates a valid `MAC_B` for `merchant-b`. The verifier authenticates the credential, yet `TenantPolicy.allows("svc-settlement", "merchant-b", "payouts:create")` is false, returning `FORBIDDEN`. This authorization step cannot be replaced by HMAC integrity.

**Case C — Colliding key IDs across different clients.** `settlement-worker` and `merchant-b-worker` both use `kid_2026_11` in the fixture, yet have **independent raw secrets**. Lookup by `(audience, clientId, keyId)` guarantees the exact record is selected. Even if someone alters only `clientId` in `Authorization`, the MAC covering `clientId` fails to match.

**Case D — Missing physical route.** The principal is authorized for `merchant-orphan` in the fixture, yet the router lacks a provisioned destination. Result is `ROUTE_UNAVAILABLE`, **never falling back to a default backend**. A missing mapping is an availability/configuration failure, never an excuse to run the request on tenant A.

### 9.5. Limitations of the Example

This program **is not a production HTTP server**:

- `WireRequest` does not represent raw bytes off TCP/HTTP/2; a production HTTP adapter must block duplicate `Host`/`Authority`/`Authorization`, framing ambiguity, content encodings, smuggling, URI normalization, and header injection.
- Registry, ACL, nonce store, and router are in-memory inside one JVM, **without TTLs, persistence, revisions, failover, or cross-node consistency**.
- Lacks a real Secret Manager/KMS, credential rotation overlap, granular status deadlines, and real ABAC/resource-ownership authz.
- `TenantPolicy` uses a simple `Set`; production must enforce **roles, actions, resources, effective tenant, and row-level restrictions**.
- Lacks transactions, stored idempotency outcomes, or payout side effects. `ACCEPTED` means only that the demo allowed a **routed context**, not that a payout committed once.
- `Clock.fixed` and `t0` are fixtures inapplicable to live traffic; production needs time sync, nonce TTL covering the freshness window, and atomic claims in a shared store.
- Caches, queues, downstream microservices, and DB tenant isolation still require verification in a real environment.

**Never use this code directly for real payments or multi-tenant data**; it focuses on security invariants and layering responsibilities.

## 10. Processing Order and Error Reporting in Real Systems

### 10.1. Routing Errors Differ from HMAC Errors and Authorization Errors

| Scenario | Internal Status | Meaning | Reference HTTP Response |
| --- | --- | --- | --- |
| Malformed/duplicate `Authorization` header | `INVALID_INPUT` | Request violates protocol | `400` or generic auth error per policy. |
| Credential does not exist | `UNKNOWN_CREDENTIAL` | No proof of legitimate caller | `401` with appropriate `WWW-Authenticate`. |
| Credential `REVOKED` | `UNKNOWN_CREDENTIAL`/`REVOKED` | Old MAC disallowed | `401`, minimize key-state disclosure. |
| MAC or body hash mismatch | `INVALID_MAC` | Request bytes/secret mismatch | `401`, never expose expected MAC. |
| Invalid timestamp or nonce | `OUTSIDE_WINDOW`/`REPLAYED` | Attempt expired or replayed | `401` / appropriate contract error. |
| Authenticated principal lacks tenant permission | `FORBIDDEN` | Valid authn, failed authz | `403`; optionally `404` to mask resource per API policy. |
| Authorized tenant lacks route mapping | `ROUTE_UNAVAILABLE` | Infrastructure/router unready | `503`/5xx, never fall back to default tenant. |
| Credential registry unavailable | `DEPENDENCY_UNAVAILABLE` | Cannot trust key/status | `503`, fail closed. |
| Same-namespace `Idempotency-Key` with different fingerprint | `IDEMPOTENCY_CONFLICT` | Not a retry of the same operation | `409` per contract. |

Never let public error variations reveal "which tenants exist," "which tenant a principal belongs to," or "which key IDs are `ACTIVE`." Responses should be concise, minimize metadata, include a correlation ID, and set appropriate cache headers. Internal telemetry can log redacted categories for operations.

### 10.2. Safe Ordering Need Not Always Be a Strictly Linear Pipeline

At a high-throughput edge, a parser may validate method, URI, body size, and route slug before credential lookup to reject bad inputs early. However:

- This is strictly **validation of untrusted data**, not creating an authenticated tenant.
- Never query tenant DBs or sensitive services, or grant permissions from the tenant before MAC verification.
- Everything altering **effective operation** must be bound inside the HMAC or trusted delegation.
- If a shard must be picked to load credentials, keep untrusted hints distinct from authorization decisions; never let a request claiming another tenant trick the server into choosing the wrong secret and attaching the wrong identity.
- Passing HMAC must lead to full authorization using **the principal retrieved from the registry**, never a principal parsed from paths or headers.

If authorization may change over long processing times (e.g., job queues), recheck permissions at execution time or issue short-lived immutable capabilities under an approved security model. Authorization at enqueue time is not permanent permission for the worker.

## 11. Tenant Routing Test Matrix

Test three independent layers: **signature/credential**, **tenant authorization**, and **physical routing/data isolation**. For operations with side effects, add **nonce/idempotency/transaction** checks and verify zero cross-tenant reads or writes.

| Test Case | Input / Condition | Outcome |
| --- | --- | --- |
| Valid tenant A, client A | Valid MAC, principal holds `payouts:create` on A | Accept, route to A's mapping. |
| Valid tenant B, client B | Distinct secret, tenant B allowed | Accept, route to B's mapping. |
| Alter query tenant after signing | `A → B`, keep `HMAC_A` | **Reject MAC**. |
| Client self-signs tenant B | `S_A` signs valid canonical B, lacks B scope | **`FORBIDDEN`**, no routing to B. |
| Multi-tenant principal with differing scopes | A has `payouts:create`, B has only `reports:read` | B denies payout. |
| B's resource ID in tenant A request | Valid A MAC, caller does not own resource | Object authz / RLS blocks B's data. |
| Colliding `keyId` between clients A/B | Same text, distinct raw secrets | Composite lookup never mixes principals. |
| Swap `clientId` after signing | Old MAC, new `clientId` | MAC fails / unknown credential. |
| Revoked key | Mathematically valid MAC under old secret | Reject credential before routing. |
| Staging key calling prod | Audience/canonical differs | Reject; no cross-environment reuse. |
| Tenant absent from route map | Principal passed policy `ALLOW` | **`ROUTE_UNAVAILABLE`**, no fallback tenant. |
| Revoked permission | Valid MAC, yet policy revoked tenant | `FORBIDDEN`; never use stale grants. |
| Duplicate query tenant | `tenant=A&tenant=B` | Reject raw target ambiguity. |
| Different query key casing | `Tenant=A` instead of `tenant=A` | Reject per contract. |
| Percent-encoded tenant | `tenant=%6derchant-a` | Reject if contract disallows that encoding. |
| Extra unsigned query param per contract | `tenant=A&debug=true` | Reject; never silently drop params. |
| Slash/dot-segment traversal | `/../`, `%2f`, double slash | Reject path contract; never inconsistently normalize. |
| Tenant slug with spaces/Unicode | Outside `[a-z0-9-]{1,32}` | Reject. |
| Client sends `X-Tenant-Id` | Header outside this contract | Reject ambiguity or ensure it cannot affect routing. |
| Forged `X-Verified-Tenant` header | User injects tenant B | Reject/distrust; never override context. |
| Duplicate `Authorization` | Two field lines | Reject; never pick first/last. |
| Duplicate auth-param | `keyId=K1, KEYID=K2` | Parser rejects. |
| Host carries unsigned tenant | `merchant-b.api...` while query is A | Never let Host switch tenant; reject if outside allowlist. |
| HTTP/2 `:authority` disagrees with trusted host | Transport/gateway mismatch | Reject or trust-normalize per contract. |
| `X-Forwarded-Host` from Internet | Caller sets host B | Distrust header; strip at edge. |
| Gateway rewrites raw path | Signer `/public`, verifier `/internal` | MAC mismatch or verify prior to rewrite. |
| Gateway re-serializes JSON | Body bytes change post-signing | Body digest/MAC fails. |
| Backend reads tenant from unsigned header | Valid A MAC, yet header says B | Detect tenant confusion; fail closed. |
| Trusted internal delegation | Gateway verifies A; backend gets protected A context | Route A; never let user supply context. |
| Tenant changed after authorization | Backend routes B when policy allowed A | Invariant test fails; zero B side effects. |
| DB lookup missing tenant filter | Colliding resource ID across A/B | Test catches leak; enforce tenant predicate/RLS. |
| Cache key missing tenant | A and B share resource ID | Test must never return A's response to B. |
| Queue payload tenant altered | Producer authorized A, message altered to B | Worker rejects via trusted binding/integrity. |
| Nonce reuse by same principal | Two key IDs, same nonce | Principal-scoped replay store rejects reuse. |
| Nonce store unavailable | Valid MAC, `ACTIVE` key | Fail closed; never bypass replay. |
| Expired timestamp | Valid MAC, yet timestamp too old | Reject attempt. |
| Retry after key rotation | `K_old → K_new`, new nonce/MAC, same tenant/opId | Authn passes; no double business commit. |
| Retry switches tenant with same operation ID | Attempt 1 A, attempt 2 B | Separate namespaces/fingerprints; never return cross-tenant result. |
| Idempotency store loses state | First response lost after DB commit | Reconciliation/transactions stop duplicate effects. |
| Registry outage | Cannot fetch secret/status | Fail closed; response per policy. |
| Stale registry cache after revocation | Region A has new policy, Region B holds `K_old` | Must reject revoked key within SLA. |
| Stale tenant router replica | Tenant A migrated physical backend | Read trusted mapping revision; never route to wrong old DB. |
| Secret manager rotation | New keyId/secret, principal remains A | Re-authorize against current policy; permissions unchanged. |
| Tenant ownership transfer | Client loses rights on tenant A | Valid MAC denied once policy updates. |
| Logs record claimed tenant and principal | Unknown client flood, sensitive metadata | Redaction; never print raw `Authorization`/secrets. |

### 11.1. Cross-Language Tenant HMAC Vectors

When Java signers and gateway/Go/Node.js verifiers share a contract, build test fixtures with **fake secrets**:

1. Expected audience, `clientId`, `keyId`, and raw HMAC secret bytes (strictly in fixtures).
2. Raw method, exact request-target with tenant, `Content-Type`, body bytes, `Idempotency-Key`.
3. Raw 32-byte body SHA-256 and 43-char unpadded Base64URL.
4. Timestamp/nonce, **12 UTF-8 lines with LF**, and raw 32-byte HMAC-SHA256.
5. Signed request for A; mutated vector changing tenant `A → B` while **keeping** MAC must fail.
6. New signed request for B with **valid MAC**; tenant policy denies for principal A.
7. Positive mapping principal `B → B`; cross-tenant resource ID access denied.
8. Header ambiguity, query encoding/duplicates, gateway path rewrites, and authz denial scenarios.

Debug MAC mismatches in order: **exact credential raw secret → exact canonical bytes → body digest → HMAC algorithm → binary-to-text signature → transport/gateway rewrites**. Never loosen tenant permissions or omit the URI from the signature to "fix" a mismatch.

### 11.2. Seed-Data Isolation Testing

Create two test tenants:

```text
Tenant A:
  payoutId = P-001, amount = 100, ownerTenant = A
Tenant B:
  payoutId = P-001, amount = 999, ownerTenant = B
```

Using the **same resource ID** quickly exposes queries missing a tenant predicate. Client A validly signing a query for `P-001` in tenant A must see only `amount=100` and never `999`. Next, warm caches from B first then A, and vice versa.

Run these tests against real adapters, databases, and caches—a verifier unit test returning `ACCEPTED` does not prove downstream isolation.

## 12. Runbook When a Tenant Is Misrouted

### 12.1. Symptoms and Triage

| Symptom | Hypothesis to Check | Priority |
| --- | --- | --- |
| MAC fails after gateway upgrade | Raw target/body/header rewritten between sign and verify | Compare canonical bytes at trust boundary; never log secrets. |
| Valid HMAC yet tenant B returns `403` | Principal lacks scope on B | Inspect policy; never open access just because "signature matched." |
| Valid HMAC, tenant A routed to DB B | Tenant router mapping/config or context altered | **Tenant isolation incident**; halt side effects and audit. |
| One node routes right, another routes wrong | Registry revision, stale cache, split-brain | Measure propagation and fail closed on uncertain mappings. |
| Operation runs twice after retry | `IdempotencyKey` lacks tenant namespace or atomic store | Stop replay side effects; reconcile transactions. |
| B's data appears in A's cache | Cache key missing tenant or ACL | Isolate caches, purge entries, assess data exposure. |
| Tenant context disappears in async job | `ThreadLocal`/context propagation bug | Enforce explicit immutable context and worker checks. |
| Client A uses `Host`/`Forwarded` to pick tenant B | Host header spoofing / untrusted metadata | Strip headers, pin authority/audience, test ingress. |

If evidence shows **cross-tenant data exposure**, this is not merely a performance routing bug; trigger the organization's security/data incident response, isolate the faulty path, assess scope, and review downstream actions.

### 12.2. Debugging Without Leaking Secrets or Tenant Data

Runbook:

```text
1. Record correlation ID, route, request method, policy revision (redacted).
2. Identify where HMAC is verified: edge or backend?
3. Confirm exact signed raw request-target, body digest, and canonical version.
4. Verify credential status, authenticated principal, and audience.
5. Verify requested tenant was parsed from signed route, not another header.
6. Inspect tenant authorization decision (action/resource/tenant).
7. Reconcile effective tenant against trusted physical route mapping revision.
8. Check query predicates/RLS, cache namespaces, and job tenant context.
9. Check nonce and idempotency outcomes if the request was retried.
10. Fix source of confusion; run negative tests across all ingress/regions.
```

**Never print** raw shared secrets, full `Authorization`, expected MACs, or financial/PII payloads to "prove" root cause. Record hashed/redacted tenant/principal references and error categories in restricted telemetry alongside secure audits where required.

### 12.3. Immediate Mitigation When Effective Tenant Is Uncertain

When a service cannot reliably determine the route target or tenant mapping, **reject the request (fail closed)** rather than routing to a default tenant. For side-effecting POSTs, pause risky actions per change/incident policy, monitor operations with uncertain outcomes, and reconcile rather than blindly retrying.

If the gateway verified HMAC for tenant A yet the backend lacks a trusted channel carrying context A, never fall back to guessing the tenant from an external `X-Tenant` header that clients can forge. Repair the trust boundary and re-run end-to-end tests.

## 13. Tiered Practice Exercises

Build a simulated API `POST /v1/payouts?tenant={tenantId}` with two tenants A/B and at least two client credentials.

1. **Draw the boundary diagram:** identify the HTTP client, gateway, verifier, authorization policy, tenant router, backend, DB/cache, and queue. Mark where request bytes are signed and where the effective tenant is established.
2. **Provision client credentials:** create two independent 32-byte CSPRNG raw secrets, opaque key IDs, and registry `(audience, clientId, keyId) → principal`.
3. **Define the tenant routing contract:** use a single `tenant` query param with an allowlist, disallowing duplicate or percent-encoded ambiguity; prevent any custom tenant header from deciding in parallel.
4. **Write the HMAC signer:** SHA-256 hash exact body bytes, construct the 12-line canonical `tenant-routing-v1` string, and sign using `Mac.getInstance("HmacSHA256")`.
5. **Write the verifier:** strictly parse `Authorization`, look up `ACTIVE` record, check timestamp, compare raw MAC bytes via `MessageDigest.isEqual`, claim nonce in a shared store, and only then construct the authenticated principal.
6. **Write policy:** principal A holds `payouts:create` only for tenant A; principal B holds it only for tenant B; service principal C holds report-read access across both tenants without payout creation on B.
7. **Build trusted route mapping:** tenant A → data source A, tenant B → data source B; test a missing mapping and verify zero fallback to A.
8. **Test query tampering:** signer A signs target A, then edits raw target to B keeping the MAC; authentication must reject.
9. **Test authorized principal boundary:** signer A signs **freshly** for B with its valid secret; authentication passes yet authorization returns `403` with zero side effects.
10. **Test route/header mismatch:** attach `X-Verified-Tenant=B` from the HTTP client, or supply `Host`/`Forwarded` disagreeing with the route; effective tenant must not change.
11. **Test ownership:** create the same `payoutId` in A and B, try accessing B using A; DB/RLS and object policy must deny.
12. **Test cache:** key `(tenant, payoutId)`; warm cache with B then query as A, verifying zero leakage of B's response.
13. **Test async job:** enqueue a task in context A; worker must not read `tenant=B` from an untrusted message to touch B's DB.
14. **Test replay:** same signed request received twice fails on the second; use a different nonce on a rotated key of the same principal with the same operation ID to verify business idempotency.
15. **Test key rotation:** `K_old` `RETIRING`, `K_new` `ACTIVE`, HMAC signs `keyId`; both carry only the principal's granted tenant rights; revoke `K_old` and ensure requests using the revoked key never route.
16. **Test multi-region:** make a policy/router revision stale in one region; ensure revoked credentials are not accepted and requests never route to the wrong tenant backend.
17. **Test outages:** take down secret registry or tenant router; fail closed with no default secret, tenant, or backend.
18. **Build cross-language test vectors:** export test-only canonical bytes, body digest, and HMAC, comparing Java with a gateway/other SDK.
19. **Write a runbook:** covering detecting tenant confusion, correlation IDs, policy revisions, rollback/fail-closed, fixing gateway rewrites, and auditing side effects.

**Self-assessment questions:**

- Why does `tenant=merchant-b` in a request with a valid MAC still not prove the principal has access to B?
- When a client changes `keyId` during rotation, should tenant permissions bind to `keyId` or the authenticated principal?
- Why might a single resource ID require checking both a tenant predicate and resource ownership?
- How is `tenant=A&tenant=B` dangerous if the gateway picks A and the backend picks B?
- If the tenant is chosen by `Host`, which HTTP fields must be protected and checked?
- How can an `X-Tenant-Id` outside the canonical input let the MAC pass while the backend routes wrongly?
- After the gateway verifies HMAC and rewrites the URL, where does the backend get the authenticated tenant without trusting Internet-sent headers?
- How do nonces and `Idempotency-Key` differ when retries switch key ID or tenant?
- Why can a cache key using only payout ID leak cross-tenant data?
- If principal A can read B yet cannot create payouts in B, which check distinguishes the two actions?
- When tenant A lacks a route mapping, should traffic route to a default tenant for availability?
- Why must a `REVOKED` key still be rejected even with a valid MAC and its raw secret still in server cache?
- If an async worker receives a `tenantId` altered by an outsider on the queue, which validation layers are needed?
- Does a passing HMAC verification prove database row-level security is properly configured?

## 14. References

- **RFC 2104 — HMAC: Keyed-Hashing for Message Authentication:** MAC construction using a shared secret.
- **RFC 4231 — Identifiers and Test Vectors for HMAC-SHA Algorithms:** HMAC-SHA256 test vectors for SDKs/verifiers.
- **RFC 4648 — The Base16, Base32, and Base64 Data Encodings:** Base64URL as an encoding, not a secrecy mechanism.
- **RFC 9110 — HTTP Semantics:** methods/URIs, request-targets, Host/authority, `Authorization`, `401`/`403`, and HTTP semantics.
- **RFC 9111 — HTTP Caching:** caching rules with `Authorization` and shared caches applied to tenant isolation.
- **RFC 7239 — Forwarded HTTP Extension:** meaning of `Forwarded`; trust only controlled values from trusted proxies.
- **RFC 9421 — HTTP Message Signatures:** standardized protocol distinct from custom `tenant-routing-v1`; do not assume compatibility.
- **OWASP API Security Top 10 (API1 Broken Object Level Authorization):** BOLA/IDOR and per-object authorization checks.
- **OWASP Authorization Cheat Sheet:** enforcing least privilege, deny by default, and server-side authorization.
- **OWASP Multi-Tenant Application Security Cheat Sheet:** protecting tenant boundaries across requests, data access, caches, and workers.
- **Java SE 17 API — `javax.crypto.Mac`, `javax.crypto.spec.SecretKeySpec`, `java.security.MessageDigest`, `java.security.SecureRandom`, `java.time.Clock`, `java.util.Base64`:** HMAC, hashing, and testing.
- **Documentation for your deployed API gateway, identity/authorization service, database/RLS, cache, queue, and tenant router:** evaluating real-world host/path rewrites, trusted metadata, policy revisions, and data isolation.

## 15. Conclusion

**Tenant routing** in an HMAC-authenticated API must protect **three separate decisions**: **which credential signed** the request, **which tenant/action/resource** that credential's principal is authorized for, and **which tenant** the business backend actually processes. An HMAC signature over a canonical request covering method, URI, headers/body, and key IDs protects the integrity of the **requested tenant**, yet grants zero permissions for that claimed tenant.

Parse the tenant under **one unambiguous route contract**, verify credentials and block replays, resolve the principal from the registry, **authorize the effective tenant**, and propagate an **immutable verified tenant context** to the tenant router, DB, caches, queues, and downstream services. Never trust raw `Host`/`Forwarded`/`X-Tenant` headers, never fall back to a default tenant when mappings are missing, and never equate a valid MAC with permission for cross-tenant data access. Only when these invariants are tested across gateways, multi-region setups, key rotations, retries, and authorization does an HMAC system protect **the right identity, the right tenant, and the right business impact**.

# Tenant Isolation in HMAC HTTP Request Authentication

> **Chapter:** Multi-tenant  
> **Lesson:** Tenant isolation  
> **Module:** `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` — Designing HTTP request authentication using HMAC with a shared secret and a canonical request covering HTTP method, URI, headers, and/or body per the signing contract; verifying signatures, preventing replay with timestamps/nonces, managing key rotation, testing proxies/gateways, and distinguishing authentication from authorization.

## 1. What Is Tenant Isolation and Why Is HMAC Insufficient?

**Multi-tenancy** is a model where one platform serves multiple organizations/customers (**tenants**) over one or more shared infrastructure components. **Tenant isolation** means one tenant cannot arbitrarily read, modify, execute business operations on, or use secrets/capabilities belonging to another tenant, even when holding its own completely valid account or credential.

In a machine-to-machine API using HMAC, each client is provisioned a **shared secret** to prove that a request was created by an entity knowing that secret. Yet a valid HMAC **does not by itself prove that the request is allowed to access any given tenant**. If the application relies on a raw `X-Tenant-Id`, query `tenantId`, or JSON `tenantId` from the client as its authorization source, an authenticated client can still assert another tenant and cause **cross-tenant access**.

Example:

~~~http
POST /v1/orders?mode=commit HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Tenant-Id: tenant-b
X-Timestamp: 1795824000
X-Nonce: b75sZVQmhTBcfnX-bNbGqw
X-Request-Id: dRGla0slwS-KGNO1VKGbyw
Authorization: HMAC-SHA256 client_id="client-a", key_id="a-2026-11", signature="<tag>"

{"orderId":"order-owned-by-tenant-b","amount":150000}
~~~

Suppose `client-a` holds a valid secret for **tenant A**. Even though `<tag>` is computed **correctly** for the entire request, **tenant B does not automatically become authenticated or authorized**. Client A can choose whatever content it signs; signing `X-Tenant-Id: tenant-b` does not turn that value into evidence that A belongs to B.

Proper design requires at least three layers:

1. **Credential isolation:** tenant/client A's secret cannot be used to sign impersonating B's credential.
2. **Authenticated tenant binding:** the verifier binds the verified credential to its **owner tenant from a trusted key store**, never trusting a tenant claim as verified identity.
3. **Resource authorization/data isolation:** the service checks the action, resource owner, and policy from trusted sources before accessing data or causing side effects.

A request can **pass HMAC authentication** yet **fail authorization** because a client of tenant A is asking for a tenant B resource. Depending on the contract, if a client **signs tenant claim B while the credential belongs solely to A**, the system may also reject immediately at the **tenant-binding step** of authentication. These two decisions differ in cause and should be audited clearly.

### 1.1. Terms to Distinguish

| Concept | Meaning | Source of Truth |
|---|---|---|
| **Tenant ID** | Identifier of an isolated organization/data space | Tenant registry / IAM / server-side mapping |
| **Client ID** | Identifier of an application/integration sending HTTP requests | Client registry, verified credential |
| **Key ID** | Credential version selector used to pick the HMAC secret | Trusted key record scoped by audience/client/key |
| **Shared secret** | Cryptographic bytes used to compute HMAC | Secret Manager/KMS or protected key store |
| **Claimed tenant ID** | Tenant asserted by the caller in header/path/body | **Untrusted** until credential and binding are verified |
| **Verified tenant ID** | Real tenant bound to the verified credential | Trusted key owner metadata |
| **Authenticated principal** | Actor created after MAC, freshness, and nonce pass | HMAC verifier |
| **Authorization scope** | Set of actions/resources the principal may use | Server-side policy/role/permission store |
| **Resource owner tenant** | Tenant owning the order/document/account in the DB | Trusted database/domain model |
| **Audience** | API/environment the credential is permitted to call | Trusted routing/service config, key policy |

**Tenants and clients do not always have a 1–1 relationship.** Tenant A can issue credentials to `billing-bot`, `warehouse-sync`, and `checkout-api`, each with its own secret and permissions. A technical client may operate across multiple tenants in a SaaS system, in which case **explicit per-tenant delegation** and per-request tenant context rules are required; never allow a credential to switch tenants arbitrarily by default.

### 1.2. Learning Objectives

After this lesson, you will be able to:

1. Explain tenant isolation across HMAC credentials, authenticated identity, authorization, data access, caches, and background jobs.
2. Distinguish `claimedTenantId` from `verifiedTenantId`, creating a tenant principal solely from trusted records/policies.
3. Design key records binding audience, client ID, key ID, immutable secret version, and owner tenant.
4. Sign tenant context, client/key selectors, method, raw URI, timestamp, nonce, and body digest using a versioned canonical request.
5. Prevent tenant spoofing using a valid HMAC signed with **another tenant's secret**.
6. Design nonce, idempotency, and cache namespaces without cross-tenant collisions or bypasses.
7. Check BOLA/IDOR and tenant-scoped SQL/ORMs, queue workers, object storage, and outbound integrations.
8. Manage key rotation/revocation, least privilege, auditing, and propagation across replicas.
9. Write a Java 17 demo with multiple tenants, identical textual key IDs, strict parsing, JCA HMAC, tenant binding, and replay tests.
10. Build golden fixtures and gateway integration tests distinguishing authn success, tenant-binding rejection, and authz denial.

## 2. Threat Model: Cross-Tenant Boundary Attacks

### 2.1. The Mistake: "If It's Signed, `tenantId` Is Trusted"

Suppose the verifier checks HMAC only by `client_id` and the handler runs:

~~~java
// WRONG: HMAC may pass for client A, yet tenantId is
// A's self-chosen value. Signing B grants no rights on tenant B.
String tenant = request.getHeader("X-Tenant-Id");
orderRepository.findById(request.getParameter("orderId"));
orderRepository.updateOwner(tenant);
~~~

A knows A's own secret, so A can compute a valid tag for `X-Tenant-Id: tenant-b`. If the application feeds that tenant claim directly into `SET search_path`, query filters, cache keys, or downstream headers, **A can manipulate B's data domain**.

Instead, in a single-tenant-credential model:

~~~text
claimedClientId = client-a
claimedKeyId    = a-2026-11
claimedTenantId = tenant-b

record = keyStore.lookup(
  trustedAudience, client-a, a-2026-11
)
record.tenantId = tenant-a

verify full HMAC using record.secret
if claimedTenantId != record.tenantId:
    REJECT TENANT_BINDING_MISMATCH

authenticatedPrincipal:
  clientId = client-a
  tenantId = tenant-a
  keyId = a-2026-11
~~~

If client A modifies the header from tenant A to tenant B **after signing**, HMAC fails if the tenant field is in the canonical request. If A **signs a brand-new request** claiming tenant B with A's secret, the MAC can match—at which point **tenant binding** must reject because the trusted owner remains A. These two mechanisms complement rather than replace each other.

### 2.2. Common Attack Surfaces

| Attack Surface | Example | Defense Requirement |
|---|---|---|
| **Key selection** | Tenant A shares a textual key ID with B | Scoped lookup and owner validation |
| **Signed tenant header** | A self-signs `X-Tenant-Id: B` | Passing HMAC is insufficient; compare against trusted tenant mapping |
| **Host/subdomain routing** | `b.api.example` with A's credential | Host is only a routing hint; enforce audience/tenant |
| **Path/query routing** | `/tenants/B/orders` | Never grant B via a path tenant claim |
| **Resource IDs** | A reads `/orders/order-of-B` | Check owner from DB (BOLA/IDOR) |
| **Bulk exports** | A requests an export of all tenants | Scope queries/jobs/object storage by authenticated tenant |
| **Caches** | Keyed only by `orderId` | Cache keys must include tenant and permission context |
| **Background jobs** | Worker uses default tenant or mutable thread-local | Pass trusted tenant context; recheck at worker |
| **Object storage** | A guesses B's blob path | Enforce tenant prefixes/bucket policies + authz |
| **Database pools** | Connection retains previous request's session tenant ID | Reset tenant context on connection return; test RLS |
| **Logs/search** | Dashboard filters raw claimed tenant B | Audit distinguishes claimed vs verified tenant |
| **Rate limits** | A spoofs tenant B to drain B's quota | Account quotas by verified identity/trusted client |
| **Nonce/idempotency** | Key/nonce collision between A and B | Namespace by verified tenant and client |
| **Gateway internal headers** | A sends `X-Verified-Tenant: B` | Strip at edge, mTLS/trusted handoff |
| **Key lifecycle** | Metadata cache for A maps to B's secret | Immutable owner/version, safe invalidation |
| **Platform compromise** | Verifier workload can read all secrets | IAM least privilege, storage isolation, auditing |

### 2.3. Authenticity ≠ Authorization Integrity

HMAC-SHA-256 protects **integrity and secret-based origin** of the canonical bytes. It does not encrypt HTTP payloads, identify an end user without delegation, or verify resource ownership.

For example, when A signs a JSON body:

~~~json
{
  "orderId": "order-b-1009",
  "tenantId": "tenant-b",
  "amount": 500000
}
~~~

A valid HMAC proves only that **a holder of secret A created/agreed to those bytes**. Because A chooses the bytes, HMAC does not turn `tenantId=tenant-b` into **ownership**. A DB check must verify `order-b-1009` belongs to the authenticated tenant and the action scope is granted.

### 2.4. Protection Boundaries of Per-Tenant Secrets

Per-tenant secrets reduce blast radius when A's secret leaks; the attacker does not automatically gain `K_B` to sign for B. However, if **the verifier or Secret Manager is compromised**, the workload may read keys across many tenants, so per-tenant secrets do not provide absolute isolation alone. Layer defenses:

- Independent key material per credential; never one global shared secret for all tenants.
- Key ownership and audience binding.
- IAM/KMS permissions and tenant/environment isolation in secret storage.
- Tenant-aware authentication principals + authorization.
- Tenant-scoped data, caches, queues, storage, and APIs.
- Secret rotation, revocation, least privilege, auditing, and incident response.

## 3. Designing the Identity and Key-Store Contract

### 3.1. Credentials Must Bind to the Real Tenant

Illustrative server-managed record:

~~~yaml
  # Metadata only; contains NO plaintext shared secret.
  audience: orders-api-production
  clientId: client-a
  keyId: a-2026-11
  ownerTenantId: tenant-a
  immutableKeyRecordId: credential-00017
  secretVersionId: v7
  secretReference: opaque://secret-store/credential-00017/v7
  keyState: ACTIVE
  verifyOnlyUntilEpochSeconds: null
  allowedActions:
    - orders:commit
  environment: production
~~~

Second record:

~~~yaml
  audience: orders-api-production
  clientId: client-b
  keyId: a-2026-11
  ownerTenantId: tenant-b
  immutableKeyRecordId: credential-00042
  secretVersionId: v2
  secretReference: opaque://secret-store/credential-00042/v2
  keyState: ACTIVE
  verifyOnlyUntilEpochSeconds: null
  allowedActions:
    - orders:read
  environment: production
~~~

**The identical text `keyId=a-2026-11` is used intentionally in both records** to show that key IDs need not be globally unique. The namespace relies on `(audience, clientId, keyId)` **and** trusted tenant owner. If an API allows **colliding client IDs across tenants**, include the tenant in the lookup key under a carefully bound and verified tenant-context policy, or redesign client IDs to be unique within an audience. The Java demo chooses **unique client IDs within an audience** to eliminate selector ambiguity.

### 3.2. Provision Independent Secrets, Never Derive from Tenant ID

A broken algorithm:

~~~java
// WRONG: tenantId is predictable and LACKS sufficient entropy for a secret.
byte[] secret = MessageDigest.getInstance("SHA-256")
        .digest(tenantId.getBytes(StandardCharsets.UTF_8));
~~~

Better: generate an **independent CSPRNG secret** per credential (e.g., 32 bytes) managed via Secret Manager/KMS or an HSM handle:

~~~java
SecureRandom random = new SecureRandom();
byte[] independentSecret = new byte[32];
random.nextBytes(independentSecret);

// Provision once over a protected channel.
// Never print, commit, log, attach to URLs, or paste plaintext in tickets.
~~~

If using key derivation such as HKDF from a root secret, the design must be reviewed for `salt`, `info` domain separation, tenant/client/version/audience binding, root compromise, and rotation. Never roll `HMAC(master, tenantId)` across all tenants without analyzing blast radius: compromising the master exposes every tenant.

### 3.3. Safe Key Lookup

Example contract:

~~~text
select(
  trustedAudience,
  claimedClientId,
  claimedKeyId
) -> trusted KeyRecord {
       ownerTenantId,
       immutableRecordId,
       secretVersion,
       state,
       allowedActions,
       secretReference
     }
~~~

Order:

1. Parse `Authorization` with a custom grammar disallowing duplicate params/fields.
2. Determine audience from **trusted service/gateway route config**, never from an untrusted `X-Audience` header.
3. Look up the exact record for `(audience, claimedClientId, claimedKeyId)`.
4. Check record owner, state, and effective deadline before verification.
5. Use the exact secret version of the record; **never try all secrets** if lookup/matching fails.
6. Compute expected HMAC over the **canonical request**, including the claimed tenant ID.
7. After valid MAC, compare `claimedTenantId` with `record.ownerTenantId` (in a one-client-one-tenant model).
8. Check timestamp, reserve nonce under **trusted tenant/client**, and then construct the principal.
9. Authorize based on principal and trusted resource ownership.

**Never use a "global fallback secret"** to rescue unknown tenants/keys: it breaks key isolation and can defeat revocation and audit attribution.

### 3.4. Credential vs Tenant Delegation

This lesson illustrates **a credential belonging to one fixed tenant**. Another use case is an aggregator/service provider permitted to call multiple tenants:

~~~text
clientId=integration-partner
allowedTenantMemberships=[tenant-a,tenant-b]
requestedTenantId=tenant-b
~~~

Here you cannot simply compare `claimedTenantId == ownerTenantId`, because one client legitimately acts for multiple tenants. Instead, you need **server-issued delegation records/authorization grants**, signed tenant context, explicit scope/expiry/consent, and policies checking actor/action/resource. **Never assume "holding a partner's HMAC secret grants access to every tenant."** To keep things unambiguous, the Java example implements one-client-one-tenant and explicitly documents this boundary.

## 4. Canonical Request Contract with Tenant Context

### 4.1. Why Sign the Tenant ID Yet Still Check Tenant Binding?

If `X-Tenant-Id` is unsigned, an intermediary can alter `tenant-a` to `tenant-b` after the client signs while the MAC still validates against the rest of the message. Putting the tenant ID in the canonical request prevents **unsigned tenant-header tampering**.

However, client A **knows secret A**, so A can sign a **new** request claiming tenant B. Therefore, the verifier must still compare the tenant claim against **trusted credential ownership/membership** after verifying the MAC.

**Two independent conditions:**

\[
\text{MAC\_valid}(K_A,\text{canonicalBytes}) \quad\land\quad
\text{tenantClaim}=\text{trustedOwner}(K_A).
\]

Only when both (plus freshness and nonce) hold is an authenticated principal carrying tenant A created.

### 4.2. Teaching Contract `hmac-tenant-bound-v1`: 12 Lines

This is a **custom illustrative contract**, not a format claiming compliance with RFC 9421 HTTP Message Signatures.

| Line | Signed Component | Example / Rule |
|---|---|---|
| 1 | Protocol version | `hmac-tenant-bound-v1` |
| 2 | Service audience | `orders-api-production`, trusted config |
| 3 | HTTP method | `POST` |
| 4 | Raw request target | `/v1/orders?mode=commit` |
| 5 | Content-Type | canonical `application/json` |
| 6 | Claimed tenant ID | `tenant-a`, strict syntax |
| 7 | Claimed client ID | `client-a`, strict syntax |
| 8 | Claimed key ID | `key-shared`, strict syntax |
| 9 | Timestamp | canonical Unix epoch **seconds** |
| 10 | Nonce | unpadded Base64URL of 16 CSPRNG bytes |
| 11 | Client request ID | unpadded Base64URL of 16 CSPRNG bytes |
| 12 | Body digest | SHA-256 of **exact raw request body**, lowercase hex |

Join the 12 lines with LF (`\n`), **with no trailing LF**, UTF-8 encoded. Compute the full 32-byte `HMAC-SHA-256` tag and encode as **unpadded** Base64URL (43 characters). `Authorization` contains `client_id`, `key_id`, and `signature`; `X-Tenant-Id` is a signed header. Do not feed the raw `Authorization` header containing the signature itself into canonical bytes, avoiding circular self-reference.

Example canonical text for tenant A:

~~~text
hmac-tenant-bound-v1
orders-api-production
POST
/v1/orders?mode=commit
application/json
tenant-a
client-a
key-shared
1795824000
b75sZVQmhTBcfnX-bNbGqw
dRGla0slwS-KGNO1VKGbyw
<sha256-hex-of-exact-body>
~~~

The final hash line and HTTP signature are **placeholders**, not real test vectors. The timestamp is a syntax example, not inherently inside the freshness window when running the lesson. Production canonical bytes and expected tags must be verified with **independent golden fixtures**.

### 4.3. Example Request Syntax

~~~http
POST /v1/orders?mode=commit HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Tenant-Id: tenant-a
X-Timestamp: 1795824000
X-Nonce: b75sZVQmhTBcfnX-bNbGqw
X-Request-Id: dRGla0slwS-KGNO1VKGbyw
Authorization: HMAC-SHA256 client_id="client-a", key_id="key-shared", signature="<43-char-base64url-tag>"

{"orderId":"order-a-01","amount":150000}
~~~

Rules:

- **Exactly one** of each signed field (`Authorization`, `X-Tenant-Id`, `X-Timestamp`, `X-Nonce`, `X-Request-Id`, `Content-Type`) in the trusted HTTP adapter—never let first/last win.
- Custom `Authorization` has exactly one auth-scheme `HMAC-SHA256` and three params per contract.
- Tenant/client/key IDs match `[a-z0-9][a-z0-9_-]{0,63}` (the demo uses lowercase identifiers to reduce alias ambiguity); identical grammar across signer and verifier.
- Disallow URIs with percent-encoded path separators, double slashes, dot segments, or ambiguous queries outside the demo route grammar.
- Signed nonce/request ID are 22 unpadded Base64URL chars, round-trip decoding to exactly 16 bytes.
- Timestamp in Unix seconds; never guess whether an input is milliseconds.
- Signature is 43 unpadded Base64URL chars, round-trip canonical decoding to exactly 32 bytes.
- Raw HMAC body digest is computed over **the exact bytes transmitted**, never re-normalizing JSON unless explicitly allowed by the contract.
- HTTP field names have case-insensitive semantics; **values** of signed fields must obey the contract and must not be silently altered by proxies before verification.

## 5. Authentication, Tenant Binding, and Authorization Are Three Layers

### 5.1. Three Decisions to Separate

~~~mermaid
flowchart TD
    A["Incoming signed HTTP request"] --> B["Strict HTTP/header parser"]
    B --> C["Key lookup by trusted audience + client + keyId"]
    C --> D["Key state/version/owner checks"]
    D --> E["Verify full HMAC over tenant-bound canonical bytes"]
    E --> F{"MAC matches?"}
    F -->|No| G["AUTHENTICATION_REJECTED"]
    F -->|Yes| H{"Claimed tenant == trusted key owner?"}
    H -->|No| I["TENANT_BINDING_REJECTED"]
    H -->|Yes| J["Fresh timestamp and atomic nonce reservation"]
    J --> K{"Fresh and nonce unused?"}
    K -->|No| L["REPLAY/STALE_REJECTED"]
    K -->|Yes| M["Authenticated principal with trusted tenant/client"]
    M --> N["Authorize action/resource using trusted DB owner"]
    N --> O{"Policy allows?"}
    O -->|No| P["AUTHORIZATION_DENIED"]
    O -->|Yes| Q["Business operation with tenant-scoped data"]
~~~

**Authentication** proves the sender knows the shared secret for the exact key record; **tenant binding** proves the requested tenant is permitted on that record; **authorization** proves the action on the resource is permitted. Under multi-tenant delegation, tenant binding becomes a **membership/role check** and still cannot be skipped.

### 5.2. The Authenticated Principal Must Carry the Tenant from a Trusted Source

Do not:

~~~java
// WRONG: using raw tenant claim as principal even after MAC
// verification by client, because a client can sign any tenant.
String tenant = request.getHeader("X-Tenant-Id");
AuthenticatedPrincipal principal =
        new AuthenticatedPrincipal(tenant, clientId);
~~~

Do:

~~~java
// Conceptual illustration; concrete classes are in the Java 17 chapter.
KeyRecord record = trustedKeyStore.get(keyRef);
verifyHmac(request, record.secret());
requireClaimedTenantEqualsRecordOwner(
        request.claimedTenantId(), record.tenantId());
verifyTimestampAndReserveNonce(record.tenantId(), record.clientId());
Principal principal = Principal.fromTrustedRecord(record);
~~~

The verifier must never accept `X-Verified-Tenant` from the Internet. If a gateway verifies HMAC and passes tenant context to the backend, ingress must **strip client-sent internal headers**, construct trusted metadata **after verification**, transmit over an authenticated channel (e.g., mTLS or signed internal context), and the backend must still enforce resource authorization.

### 5.3. BOLA/IDOR: A Valid HMAC Can Still Read B's Data

Suppose tenant A's principal sends a request referencing B's order ID:

~~~http
POST /v1/orders?mode=commit HTTP/1.1
X-Tenant-Id: tenant-a
Authorization: HMAC-SHA256 client_id="client-a", key_id="key-shared", signature="<valid-for-A>"
Content-Type: application/json
X-Timestamp: <fresh-epoch-seconds>
X-Nonce: <new-nonce>
X-Request-Id: <new-id>

{"orderId":"order-b-999","amount":150000}
~~~

The HMAC may pass (client A signs arbitrary content). The **business handler** must look up `orderOwnerTenantId` from the **trusted DB** and check:

~~~text
authenticatedPrincipal.tenantId == order.ownerTenantId
AND principal.permissions contains "orders:commit"
AND order is in an allowed state
~~~

Querying `SELECT * FROM orders WHERE id=?` without checking the owner allows an attacker to guess order IDs and act on B's data. Signing `orderId` with A's secret does not turn B's order into A's property.

### 5.4. Changing the Tenant in URL/Path Is Not Delegation

Patterns such as `/tenants/{tenantId}/orders`, subdomain `tenant-b.api.example`, or query `?tenantId=tenant-b` may be used for **routing or resource selection**, never as an authoritative source of permissions. The backend must compare the route tenant against the authenticated tenant (or check a delegation grant) **and** check the specific resource's owner.

## 6. Replay, Retries, and Idempotency Must Be Tenant-Aware

### 6.1. Reserve Nonces Only After MAC and Tenant-Binding Verification

Nonces prevent replay of **a validly signed request**. A sound scope:

~~~text
NonceScope(
    trustedServiceAudience,
    verifiedTenantId,
    authenticatedClientId,
    nonce
)
~~~

In this lesson's one-client-one-tenant model, including both tenant ID and client ID keeps semantics clear: two clients in the same tenant have separate nonce namespaces, and two distinct tenants can coincidentally use the same nonce text without interfering with each other.

**Never reserve a nonce under a claimed tenant before MAC verification:** an attacker could claim tenant B with nonce `N` to **poison** B's namespace and block legitimate requests from B. Correct sequence:

1. Look up the exact client/key record.
2. Verify HMAC.
3. Compare claimed tenant with trusted owner.
4. Check timestamp within freshness window.
5. Reserve nonce atomically under **verified tenant/client**, failing closed if the store is unavailable.
6. Only then construct the principal and proceed to authorization.

### 6.2. Timestamp Window and TTL Must Be Long Enough

Illustrative policy:

~~~text
signedTimestamp: Unix epoch seconds (ASCII canonical)
accept if: now-300 <= timestamp <= now+300
nonce: 16 random bytes from SecureRandom
nonce text: 22 Base64URL no-pad characters
nonce namespace: (audience, verifiedTenant, authenticatedClient, nonce)
reserve: atomic insert-if-absent
retention example: 660 seconds
~~~

A `±300s` window allows a signed timestamp to remain valid for **600 seconds** end-to-end. A 300-second nonce TTL starting from the earliest accepted attempt **can expire before the timestamp expires**. The 660-second example provides margin over 600 seconds; choose real values based on exact validity, clock skew, failover, and SLAs.

Redis `SET key value NX EX 660` uses TTL in **seconds**; `PX 660` is only **660 milliseconds** (`PX 660000` is required for parity). Distributed Redis/caches must guarantee atomic semantics under the actual topology, not eventual replication where two replicas both accept a replay.

### 6.3. Key Rotation Does Not Reset the Nonce Namespace

Tenant A has `client-a` and two keys `key-old` and `key-new`. Within the same freshness interval, a nonce `N` of A **must not be reusable** merely by switching key IDs: `NonceScope` excludes the key ID. A **different client** of A or a client belonging to B may use the same nonce text `N` if each client uses a CSPRNG and a valid HMAC.

### 6.4. Idempotency Is a Business Concern

Retrying a POST after a timeout may carry a **new timestamp, nonce, request ID, and signature**, while keeping the **original idempotency key** for the same logical operation. Example scope:

~~~text
IdempotencyScope(
    verifiedServiceAudience,
    verifiedTenantId,
    authenticatedClientId,
    idempotencyKey
)
~~~

Requests sharing an idempotency key must match the same operation fingerprint/method/body/authorization context per policy; one key cannot be reused across two different payloads without detecting a mismatch.

**Never scope idempotency by raw tenant claim**, because client A could intentionally claim B and cause collisions in B. **Never put nonce, timestamp, or key ID into the idempotency scope** if retries and key rotation must preserve the same business operation identity. Nonces block replay at the HTTP attempt level; idempotency prevents duplicate side effects per **logical operation**; authorization decides whether the operation is permitted.

## 7. Tenant Isolation Does Not Stop at HMAC: Databases, Caches, Queues, and Storage

A system can verify HMAC and tenant context flawlessly yet **still leak data** if business services query or cache resources without tenant awareness. Isolation must be maintained across the entire **data plane**.

### 7.1. Tenant-Scoped SQL and BOLA/IDOR

Example table:

~~~sql
CREATE TABLE orders (
    tenant_id VARCHAR(64) NOT NULL,
    order_id VARCHAR(64) NOT NULL,
    status VARCHAR(32) NOT NULL,
    amount BIGINT NOT NULL,
    PRIMARY KEY (tenant_id, order_id)
);
~~~

Reading an order solely by `order_id` is bug-prone:

~~~sql
-- WRONG if order_id can collide across tenants or ownership is unchecked.
SELECT tenant_id, order_id, status
FROM orders
WHERE order_id = :orderId;
~~~

Queries must use **`tenantId` from the authenticated principal**:

~~~sql
SELECT tenant_id, order_id, status
FROM orders
WHERE tenant_id = :authenticatedTenantId
  AND order_id = :orderId;
~~~

Updates must also be scoped:

~~~sql
UPDATE orders
SET status = :newStatus
WHERE tenant_id = :authenticatedTenantId
  AND order_id = :orderId
  AND status = :expectedOldStatus;
~~~

**Never bind `:authenticatedTenantId` from raw HTTP `X-Tenant-Id`.** Repository/query-builder methods should accept an immutable `AuthenticatedTenantContext` created by the security filter/verifier that callers cannot arbitrarily override.

A composite primary key `(tenant_id, order_id)` helps model domain isolation, yet does not replace permission checks: a principal of tenant A may still lack the `orders:commit` scope within tenant A.

### 7.2. Row-Level Security (RLS) Is Defense in Depth, Not Magic

With PostgreSQL, RLS can enforce an additional tenant filter at the database layer:

~~~sql
-- Illustrative concept. Production setup requires role/RLS review.
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders FORCE ROW LEVEL SECURITY;

CREATE POLICY orders_by_tenant ON orders
USING (
    tenant_id = current_setting('app.tenant_id', true)
)
WITH CHECK (
    tenant_id = current_setting('app.tenant_id', true)
);
~~~

Key considerations:

- `app.tenant_id` must be set by **server authenticated context**, never directly from untrusted client headers.
- Set the variable **per transaction** and ensure tenant context cannot leak when a connection pool reuses connections.
- The querying service role **must not** have `BYPASSRLS`; understand table-owner/superuser privileges and `FORCE ROW LEVEL SECURITY`.
- SQL injection can defeat this assumption if an attacker can invoke `set_config` in the same DB session. RLS is defense in depth, not a replacement for input validation, parameterized queries, and least-privilege DB roles.
- Backups, migrations, admin reports, ETL, and background jobs may use bypassing roles and require separate controls/audits.
- Isolation tests must run through a **real connection pool**: a tenant A request followed by tenant B on the same connection must see zero A state.

Never take `tenantId` from a JWT/HMAC header and set a session variable before authentication. In database-per-tenant or schema-per-tenant architectures, still validate trusted tenant-to-connection mappings rather than trusting raw routing claims.

### 7.3. Cache Keys and CDNs

A dangerous cache:

~~~text
cacheKey = "order:" + orderId
~~~

If `orderId=123` exists in both tenants A and B, A's response can be served to B. A safer key:

~~~text
cacheKey = (
    environment,
    serviceAudience,
    verifiedTenantId,
    resourceType,
    resourceId,
    authorizationVariantIfNeeded
)
~~~

Validate **cache fills** as well as cache lookups: if a worker accidentally stores B's data under A's key, the key format alone will not save the data. Cache value validation, TTLs, invalidation on permission changes, and negative caching must all be considered.

For shared HTTP CDN caches, `Authorization` and tenant context affect cacheability. Never assume proxies/caches automatically partition responses by HMAC principal. For private data, typically use `Cache-Control: private, no-store` or tightly controlled edge policies; never simply add `Vary: X-Tenant-Id` and consider it safe if that field is client-controlled.

### 7.4. Queues, Event Consumers, and Background Jobs

A valid HMAC request can enqueue an asynchronous job:

~~~text
HTTP authenticated principal:
  tenantId=tenant-a
  clientId=client-a
  actions=[orders:commit]

Queue message (trusted producer):
  jobId=server-generated
  tenantId=tenant-a
  actorClientId=client-a
  operation=COMMIT_ORDER
  orderId=order-a-01
  correlationId=trusted-edge-request-id
~~~

Workers must not trust an arbitrary `tenantId` inside a message unless the queue producer is authenticated/authorized. Recommended practices:

1. Only IAM/mTLS-authorized service producers may publish to trusted queues.
2. Workers receive server-authenticated tenant context; a signed internal envelope or audience/TTL-bound token may be used across trust boundaries.
3. Workers **recheck resource ownership and current policy** for long-running jobs or where permissions may be revoked.
4. Never keep a mutable global/static `currentTenant` or uncleaned thread-local tenant across jobs.
5. Partitioning/consumer groups, retries, and DLQs have appropriate tenant namespaces; dead-letter queues must not leak raw bodies/PII.
6. Log/audit actor, tenant, job ID, and result from trusted context; never confuse queued with committed.

A shared queue can be a sound architecture, provided tenant-specific quotas, fairness, and resource limits stop tenant A from exhausting worker capacity needed by B.

### 7.5. Object Storage, Exports, and Search Indexes

- **Object storage:** prefix `tenant-a/orders/report.csv` is merely a convention. S3/GCS/Blob IAM policies, bucket rules, and pre-signed URL minting must ensure tenant A's actor cannot request B's objects.
- **Export jobs:** filters must use the verified tenant; export artifacts need owner metadata and expiring scoped download links. Never trust `?tenantId=B` for batch exports.
- **Search/indexes:** filter index queries by trusted tenant, and check facet aggregations, suggestions, highlights, search cache keys, and vector search metadata. Cross-tenant similarity search can leak snippets even when document-read endpoints are protected.
- **Analytics:** background ETL jobs with system-wide privileges must never accidentally export cross-tenant data into tenant-specific reports.
- **Logs/traces:** raw tenant identifiers and request bodies can be sensitive; restrict dashboard read permissions and avoid public metric labels for every claimed tenant.
- **Outbound webhooks:** pick endpoints/secrets from the verified tenant; letting the request dictate tenant ID/URLs adds SSRF and credential-leak risks.

### 7.6. Isolation Also Means Availability

Tenant isolation is not solely confidentiality and integrity. Tenant A can send millions of HMAC attempts aimed at exhausting:

- CPU for HMAC, JSON parsing, or body buffering.
- Key lookup / Secret Manager / KMS quotas.
- Redis nonce store memory/cardinality.
- Database pools, queue workers, or storage bandwidth.
- Audit/logging pipelines via millions of fake claimed tenant IDs.

Rate limits may need **two phases**: pre-authn limits using ingress/network signals against volumetric abuse, and post-authn limits keyed by **verified tenant/client** for fairness. Never use raw `X-Tenant-Id: tenant-b` as a quota identity, or A can drain B's quota. For invalid credentials without a principal, use signals that do not trust tenant claims alongside appropriate global budgets.

## 8. Gateways, Proxies, Routing, and Tenant Context

~~~mermaid
sequenceDiagram
    participant C as External Tenant A Client
    participant G as API Gateway / WAF
    participant V as HMAC Verifier
    participant K as Trusted Key Store
    participant N as Shared Nonce Store
    participant A as Business Authorization
    participant D as Tenant-scoped Data
    C->>G: Signed request, X-Tenant-Id=A
    G->>G: Drop client-provided internal identity headers
    G->>G: Validate HTTP framing and unique signed fields
    G->>V: Preserve signed method/target/headers/body
    V->>K: Lookup (trusted audience, clientId, keyId)
    K-->>V: Secret, ownerTenant=A, state
    V->>V: HMAC full-tag verify and tenant binding
    V->>N: Fresh timestamp, reserve (audience,A,client,nonce)
    N-->>V: Reserved or replay
    V->>A: Authenticated tenant principal A
    A->>D: Query/update WHERE tenant_id=A + policy
    D-->>A: Authorized tenant-scoped result
    A-->>C: Response per tenant A
~~~

### 8.1. Subdomains and Headers Are Not Proof of Membership

A system may expose `https://tenant-b.api.example.test` or `/tenants/tenant-b/orders`. However, Host and path are client-controlled at the request level (even when TLS binds the hostname). They can serve as **routing hints**, not grants to tenant B.

Proper steps:

- Gateway determines **service audience** from trusted route config and confirms the request target matches.
- Verifier uses the exact secret/key record and computes MAC over the full request target and tenant context.
- Tenant claim/route tenant must match the trusted owner or a server-issued delegation.
- Business layer checks resource tenant ownership.
- Never allow attackers to supply `X-Original-URI`, `X-Forwarded-Host`, or `X-Verified-Tenant` from the Internet as trusted sources unless the gateway strips/validates them and protects provenance.

### 8.2. HMAC and Proxy Rewriting

| Gateway Modification | Consequence | Defense |
|---|---|---|
| `/v1/orders` → `/api/orders` | Canonical target differs | Verify at the published boundary or preserve trusted raw target |
| Adding/removing `//`, dot segments, decoding `%2F` | Router/verifier may interpret differently | Reject ambiguous forms or enforce versioned canonical path policy |
| Reordering query params, collapsing duplicates | Canonical bytes/semantics differ | Strict signed query contract and regression tests |
| Lowercasing HTTP field names | HTTP field names are case-insensitive | Do not confuse with lowercasing values |
| Lowercasing/trimming tenant ID value outside contract | Tenant claim modified | Sender/verifier share one canonical grammar |
| Two `Authorization` or two `X-Tenant-Id` headers | Proxy and app choose first/last differently | Reject multiplicity at ingress |
| Proxy adds `X-Verified-Tenant: B` | Can become a spoofed principal | Strip inbound internal headers; trusted handoff only |
| Re-serializing JSON, changing content encoding | Raw-body SHA-256 changes | Verify exact agreed body representation |
| Gateway translates HTTP/1.1 ↔ HTTP/2/3 | `:path`/origin-form and field mapping | Test cross-protocol fixtures |
| CDN serves response before verifier | Cross-tenant cache leak | Prevent cache bypass/poisoning |
| Proxy replaces signed `X-Request-Id` | HMAC fails | Use a separate server-generated `edgeRequestId` |

The HTTP adapter must capture the **exact raw request target/body** at the designated boundary rather than blindly trusting forwarded original URI headers from arbitrary upstreams. When an API gateway verifies on behalf of the backend, **mTLS/zero-trust network controls** or signed internal assertions bound to audience and expiry are required; the backend must never trust "verified" request headers arriving from arbitrary connections.

### 8.3. Tenant Context Bugs via Connection Pooling or Thread Pools

Frameworks may keep a `ThreadLocal<TenantContext>` or a session variable on a DB connection. In asynchronous/reactive pipelines, execution threads can switch mid-flight; a stale `ThreadLocal` can cause **cross-tenant bleed** without proper context propagation and cleanup.

Recommendations:

- Pass an **immutable authenticated context** explicitly through service/repository APIs.
- When using framework thread-local context, initialize/clear in `try/finally` and never assume the context is always clean.
- In reactive/async pipelines, use supported context propagation mechanisms instead of manually copying thread-locals.
- Scope RLS/session variables to transactions with connection resets.
- Test sequential request A → request B on the same thread/connection and verify zero A data is visible in B.

## 9. Secret Lifecycle and Per-Tenant Key Rotation

### 9.1. Credential State Machine

| State | Meaning | Verification Policy |
|---|---|---|
| `ACTIVE` | Credential currently allowed to verify | Allowed if MAC/tenant/time/nonce pass |
| `VERIFY_ONLY` | Old credential in transition | Verify only until trusted deadline |
| `REVOKED` | Revoked | Reject, even if secret remains cached |
| `EXPIRED` | Validity deadline passed | Reject |
| `NOT_FOUND` | No key for trusted lookup tuple | Reject, no fallback |

Tenant A can rotate `client-a/key-old` to `client-a/key-new` without requiring tenant B to change secrets. During overlap:

~~~text
tenant-a / client-a / key-old / version-v6 / VERIFY_ONLY until D
tenant-a / client-a / key-new / version-v7 / ACTIVE
tenant-b / client-b / key-shared / version-v3 / ACTIVE
~~~

However, if a **server-wide KMS access key or root encryption key** is compromised, the blast radius can span multiple tenants. Distinguish **tenant-specific secret compromise** from **control-plane/provider compromise**.

### 9.2. Audited Rotation Procedure

1. Verify the actor (tenant admin/workload) is authorized to rotate the target tenant/client.
2. Generate a **new independent secret** via `SecureRandom`/KMS; never reuse old key bytes.
3. Store an immutable key record/version and bind audience, owner, and allowed actions.
4. Deliver the new secret over a secure channel; keep raw material out of logs/tickets.
5. Mark the old key `VERIFY_ONLY` with a finite deadline, and the new key `ACTIVE`.
6. Monitor **`verifiedKeyId`** usage (not raw `claimedKeyId`) to confirm client migration.
7. Revoke the old key per policy and invalidate caches across all replicas/regions.
8. Reconcile management audits (actor/target/version/state) with request audits (verified tenant/key/outcome).
9. Test that tenant B is unaltered and cross-tenant MACs are rejected.
10. For compromised secrets, run emergency revocation/mitigation instead of granting an extended overlap.

### 9.3. Lookup Caches and Policy Invalidation

A proper cache key:

~~~text
KeyMaterialCacheKey(
    environment,
    serviceAudience,
    ownerTenantId,
    clientId,
    keyId,
    immutableSecretVersionId
)
~~~

Caching solely by `keyId` mixes material between tenants A and B sharing `key-shared`. Caching solely by tenant ID and a mutable alias mixes keys/versions during rotation.

Enforce a **key-state check independent of plaintext cache lifetime**. A `REVOKED` key must be rejected under current policy even if its secret bytes remain in process memory. Java's `Arrays.fill(secret, 0)` only best-effort clears the application-owned copy and does not guarantee erasing copies inside JCA/JVM/GC.

### 9.4. IAM Isolation and Provider Auditing

A verifier workload may need to read secrets across many tenants, creating a concentrated target. Architecture-dependent mitigations:

- Least-privilege workload identity scoped by service/audience/environment, with owner tags on secret resources.
- Split verifier deployments across tenant groups when blast radius or threat models require it.
- KMS/Secret Manager auditing of **material reads** by workload actor, target record/version, and outcome.
- Never equate the `svc-hmac-verifier-prod` workload fetching secrets with the raw HTTP `claimed client-a`.
- Management-plane audits record actor, approval/ticket, target tenant, previous/new state, version, and deadline.
- Key IDs are not secrets, yet reveal inventory and rotation timelines; restrict audit-viewing permissions.

### 9.5. Key Revocation Does Not Undo Previously Committed Side Effects

If client A executed a DB-committed payment before revocation, revoking the key does not automatically roll back the transaction. Incident response must:

- Determine the window of potential secret exposure.
- Revoke the credential and confirm all replicas enforce the policy.
- Correlate HMAC authentication, tenant binding, authorization, and business transaction audits.
- Assess forged requests carrying **new timestamps/nonces**: anti-replay does not stop an attacker holding the secret from signing fresh messages.
- Use ledgers, idempotency, and reconciliation to track side effects; never infer transaction counts from HMAC verification counts.

## 10. Java 17: Verifier Binding Tenant to Secret and Principal

The `TenantIsolationHmacDemo.java` example uses **JDK 17+** with no external libraries, demonstrating key security invariants:

1. Two tenants `tenant-a` and `tenant-b` hold **independent CSPRNG secrets** while optionally sharing **the same text `keyId=key-shared`**.
2. One tenant has multiple clients with different permissions, and one client has multiple keys during rotation.
3. Custom `Authorization` parser requires **exactly one field** and strict grammar for client/key ID/tag.
4. `X-Tenant-Id` is included in the canonical request **yet remains only a claimed tenant** until bound to a trusted record.
5. Key lookup uses `(audience, claimedClientId, claimedKeyId)`; the record holds immutable `ownerTenantId` and allowed actions.
6. **12-line** canonical message: version, audience, method, raw URI, Content-Type, tenant/client/key IDs, timestamp, nonce, request ID, and raw-body SHA-256.
7. Full HMAC-SHA-256 tag, strict 43-char unpadded Base64URL, `MessageDigest.isEqual`.
8. After valid MAC, verifies `claimedTenantId == keyRecord.ownerTenantId`, then checks timestamp and reserves nonce under trusted tenant/client.
9. Constructs `Principal` **only after complete authentication**, carrying the record's owner tenant and permissions from the trusted store.
10. Business authorization compares tenant with DB resource owner **and** required scope; caches use tenant-keyed resource IDs.
11. Audit events keep `claimedTenantId` (untrusted) and `macVerifiedOwnerTenantId` (trusted key owner post-MAC) separate from `authenticatedTenantId`.
12. Tests cover spoofing another tenant, spoofing a client with B's secret, header tampering, key rotation, stale/replay/nonce poisoning, rate-limited sink failures, cache separation, and concurrent duplicates.

**Deliberate constraint for clarity:** each client ID is unique within an audience and bound to **one fixed tenant**. If a service account is delegated across multiple tenants, replace the direct equality check with a **trusted tenant membership/delegation policy**—see Section 3.4. This code is a teaching core verifier, not a real HTTP/2 gateway or KMS/Secret Manager implementation.

### 10.1. Source Code `TenantIsolationHmacDemo.java`

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Base64;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class TenantIsolationHmacDemo {
    private static final String VERSION = "hmac-tenant-bound-v1";
    private static final String AUDIENCE = "orders-api-production";
    private static final String ALGORITHM = "HmacSHA256";
    private static final long WINDOW_SECONDS = 300L;
    private static final long NONCE_TTL_SECONDS = 660L;

    // Custom contract: scheme and param names are case-insensitive;
    // identifiers/canonical values are lowercase and case-sensitive.
    private static final Pattern AUTH = Pattern.compile(
            "(?i:HMAC-SHA256) "
          + "(?i:client_id)=\"([a-z0-9][a-z0-9_-]{0,63})\", "
          + "(?i:key_id)=\"([a-z0-9][a-z0-9_-]{0,63})\", "
          + "(?i:signature)=\"([A-Za-z0-9_-]{43})\"");

    private TenantIsolationHmacDemo() {}

    public record KeyRef(
            String audience, String clientId, String keyId) {}

    public enum KeyState {
        ACTIVE, VERIFY_ONLY, REVOKED
    }

    // A credential is bound to an immutable owner tenant.
    public record KeyRecord(
            KeyRef ref, String ownerTenantId,
            KeyState state, long verifyUntilEpochSeconds,
            Set<String> permissions, byte[] secret) {
        public KeyRecord {
            if (ref == null || ownerTenantId == null
                    || state == null || permissions == null
                    || secret == null || secret.length != 32) {
                throw new IllegalArgumentException(
                        "Invalid key record");
            }
            permissions = Set.copyOf(permissions);
            secret = secret.clone();
        }

        @Override
        public byte[] secret() {
            return secret.clone();
        }
    }

    public record Request(
            String method, String rawTarget, String contentType,
            String claimedTenantId, String timestamp,
            String nonce, String clientRequestId,
            byte[] rawBody) {
        public Request {
            if (rawBody == null) {
                throw new IllegalArgumentException("Missing raw body");
            }
            rawBody = rawBody.clone();
        }

        @Override
        public byte[] rawBody() {
            return rawBody.clone();
        }
    }

    public record Credential(
            String claimedClientId,
            String claimedKeyId,
            String signature) {}

    // Principal is always built from trusted key metadata AFTER MAC
    // + tenant binding + freshness + nonce.
    public record Principal(
            String tenantId, String clientId,
            String verifiedKeyId, Set<String> permissions) {
        public Principal {
            permissions = Set.copyOf(permissions);
        }
    }

    public record NonceScope(
            String audience, String authenticatedTenantId,
            String authenticatedClientId, String nonce) {}

    public enum Decision {
        AUTHENTICATED,
        BAD_AUTHORIZATION,
        UNKNOWN_CREDENTIAL,
        KEY_REVOKED,
        KEY_EXPIRED,
        BAD_SIGNED_REQUEST,
        MAC_MISMATCH,
        TENANT_BINDING_DENIED,
        TIMESTAMP_REJECTED,
        REPLAY_REJECTED,
        NONCE_STORE_UNAVAILABLE,
        AUDIT_UNAVAILABLE,
        CRYPTO_ERROR
    }

    public record AuthResult(
            Decision decision, Principal principal) {}

    // MAC-verified tenant differs from authenticated tenant:
    // nonce replay/tenant binding failure MUST NOT count as authn pass.
    public record AuditEvent(
            String eventId, Instant occurredAt,
            String claimedTenantId, String claimedClientId,
            String claimedKeyId, String macVerifiedOwnerTenantId,
            String authenticatedTenantId, String authenticatedClientId,
            String verifiedKeyId, String decision) {}

    public interface AuditSink {
        void append(AuditEvent event);
    }

    public static final class MemoryAuditSink implements AuditSink {
        private final ConcurrentLinkedQueue<AuditEvent> events =
                new ConcurrentLinkedQueue<>();
        private final AtomicBoolean available =
                new AtomicBoolean(true);

        public void setAvailable(boolean enabled) {
            available.set(enabled);
        }

        @Override
        public void append(AuditEvent event) {
            if (!available.get()) {
                throw new IllegalStateException("Audit unavailable");
            }
            events.add(event);
        }

        public List<AuditEvent> snapshot() {
            return List.copyOf(events);
        }
    }

    // DEMO: atomic within 1 JVM, NOT shared across replicas.
    public static final class LocalNonceStore {
        private final ConcurrentHashMap<NonceScope, Long> expiry =
                new ConcurrentHashMap<>();
        private final AtomicBoolean available =
                new AtomicBoolean(true);

        public void setAvailable(boolean enabled) {
            available.set(enabled);
        }

        public boolean reserve(
                NonceScope key, long now, long ttlSeconds) {
            if (!available.get()) {
                throw new IllegalStateException(
                        "Nonce store unavailable");
            }
            AtomicBoolean inserted = new AtomicBoolean(false);
            expiry.compute(key, (scope, oldExpiry) -> {
                if (oldExpiry != null && oldExpiry > now) {
                    return oldExpiry;
                }
                inserted.set(true);
                return Math.addExact(now, ttlSeconds);
            });
            return inserted.get();
        }
    }

    public record ResourceKey(String tenantId, String resourceId) {}

    // Demo cache: key includes verified tenant, not just resourceId.
    public static final class TenantResourceCache {
        private final Map<ResourceKey, String> values =
                new ConcurrentHashMap<>();

        public void put(
                Principal owner, String resourceId, String value) {
            values.put(
                    new ResourceKey(owner.tenantId(), resourceId), value);
        }

        public String get(Principal viewer, String resourceId) {
            return values.get(
                    new ResourceKey(viewer.tenantId(), resourceId));
        }
    }

    private static String newRandomId(SecureRandom random) {
        byte[] bytes = new byte[16];
        random.nextBytes(bytes);
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(bytes);
    }

    private static String strictSelector(String text) {
        if (text == null
                || !text.matches("[a-z0-9][a-z0-9_-]{0,63}")) {
            throw new IllegalArgumentException(
                    "Invalid signed tenant/client/key selector");
        }
        return text;
    }

    private static String strict16ByteRandom(String text) {
        if (text == null
                || !text.matches("[A-Za-z0-9_-]{22}")) {
            throw new IllegalArgumentException(
                    "Expected 22 Base64URL no-pad chars");
        }
        final byte[] bytes;
        try {
            bytes = Base64.getUrlDecoder().decode(text);
        } catch (IllegalArgumentException invalid) {
            throw new IllegalArgumentException(
                    "Malformed Base64URL identifier", invalid);
        }
        if (bytes.length != 16
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(bytes).equals(text)) {
            throw new IllegalArgumentException(
                    "Non-canonical 16-byte random identifier");
        }
        return text;
    }

    private static long parseEpochSeconds(String text) {
        if (text == null
                || !text.matches("[1-9][0-9]{0,18}")) {
            throw new IllegalArgumentException(
                    "Timestamp must be Unix epoch seconds");
        }
        try {
            return Long.parseLong(text);
        } catch (NumberFormatException overflow) {
            throw new IllegalArgumentException(
                    "Timestamp overflow", overflow);
        }
    }

    private static boolean timestampFresh(
            String text, long nowSeconds) {
        try {
            long delta = Math.subtractExact(
                    parseEpochSeconds(text), nowSeconds);
            return delta >= -WINDOW_SECONDS
                    && delta <= WINDOW_SECONDS;
        } catch (IllegalArgumentException | ArithmeticException error) {
            return false;
        }
    }

    public static Credential parseAuthorization(
            List<String> values) {
        if (values == null || values.size() != 1) {
            throw new IllegalArgumentException(
                    "Exactly one Authorization field required");
        }
        String header = values.get(0);
        if (header == null || header.length() > 300) {
            throw new IllegalArgumentException(
                    "Bad Authorization length");
        }
        Matcher m = AUTH.matcher(header);
        if (!m.matches()) {
            throw new IllegalArgumentException(
                    "Ambiguous/custom HMAC auth grammar");
        }
        return new Credential(
                m.group(1), m.group(2), m.group(3));
    }

    private static byte[] decodeTagStrict(String signature) {
        if (signature == null
                || !signature.matches("[A-Za-z0-9_-]{43}")) {
            throw new IllegalArgumentException(
                    "Expected 43 Base64URL characters");
        }
        final byte[] bytes;
        try {
            bytes = Base64.getUrlDecoder().decode(signature);
        } catch (IllegalArgumentException invalid) {
            throw new IllegalArgumentException(
                    "Malformed HMAC tag", invalid);
        }
        if (bytes.length != 32
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(bytes).equals(signature)) {
            throw new IllegalArgumentException(
                    "Non-canonical/wrong-length HMAC tag");
        }
        return bytes;
    }

    public static byte[] canonicalBytes(
            Request r, String clientId, String keyId)
            throws GeneralSecurityException {
        if (r == null || !"POST".equals(r.method())) {
            throw new IllegalArgumentException(
                    "Only POST supported");
        }
        if (r.rawTarget() == null
                || !r.rawTarget().matches(
                    "/v1/orders\\?mode=(?:commit|preview)")) {
            throw new IllegalArgumentException(
                    "Unsupported raw target");
        }
        if (!"application/json".equals(r.contentType())) {
            throw new IllegalArgumentException(
                    "Content-Type must be application/json");
        }

        String tenant = strictSelector(r.claimedTenantId());
        String client = strictSelector(clientId);
        String key = strictSelector(keyId);
        String timestamp = r.timestamp();
        parseEpochSeconds(timestamp);
        String nonce = strict16ByteRandom(r.nonce());
        String requestId = strict16ByteRandom(
                r.clientRequestId());
        byte[] body = r.rawBody();
        if (body.length > 64 * 1024) {
            throw new IllegalArgumentException("Body too large");
        }

        String bodyHash = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256")
                        .digest(body));
        String canonical = String.join("\n",
                VERSION, AUDIENCE,
                r.method(), r.rawTarget(), r.contentType(),
                tenant, client, key,
                timestamp, nonce, requestId, bodyHash);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] hmac(
            byte[] secret, byte[] canonicalBytes)
            throws GeneralSecurityException {
        if (secret == null || canonicalBytes == null
                || secret.length == 0) {
            throw new IllegalArgumentException("Bad HMAC input");
        }
        Mac engine = Mac.getInstance(ALGORITHM);
        engine.init(new SecretKeySpec(secret, ALGORITHM));
        return engine.doFinal(canonicalBytes);
    }

    // Sender uses their own secret. Any tenant claim can be
    // signed by the sender, so the server MUST check tenant binding.
    public static String sign(Request request, KeyRecord clientKey)
            throws GeneralSecurityException {
        String tag = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(hmac(
                    clientKey.secret(),
                    canonicalBytes(request,
                            clientKey.ref().clientId(),
                            clientKey.ref().keyId())));
        return "HMAC-SHA256 client_id=\""
                + clientKey.ref().clientId()
                + "\", key_id=\""
                + clientKey.ref().keyId()
                + "\", signature=\"" + tag + "\"";
    }

    private static boolean keyMayVerify(
            KeyRecord record, long now) {
        if (record == null || record.ref() == null
                || !AUDIENCE.equals(record.ref().audience())) {
            return false;
        }
        return record.state() == KeyState.ACTIVE
                || (record.state() == KeyState.VERIFY_ONLY
                    && now <= record.verifyUntilEpochSeconds());
    }

    // Append one terminal authentication event per attempt.
    // Verified owner post-MAC differs from authenticated tenant post-nonce.
    private static AuthResult finish(
            Decision decision, Request request,
            Credential claim, KeyRecord macVerified,
            AuditSink sink, Clock clock, SecureRandom rng) {
        Principal principal = decision == Decision.AUTHENTICATED
                ? new Principal(
                    macVerified.ownerTenantId(),
                    macVerified.ref().clientId(),
                    macVerified.ref().keyId(),
                    macVerified.permissions())
                : null;

        // Do not log raw tenant claims that fail grammar.
        String safeTenantClaim = null;
        if (request != null
                && request.claimedTenantId() != null
                && request.claimedTenantId().matches(
                    "[a-z0-9][a-z0-9_-]{0,63}")) {
            safeTenantClaim = request.claimedTenantId();
        }

        try {
            sink.append(new AuditEvent(
                    newRandomId(rng), clock.instant(),
                    safeTenantClaim,
                    claim == null ? null : claim.claimedClientId(),
                    claim == null ? null : claim.claimedKeyId(),
                    macVerified == null ? null :
                            macVerified.ownerTenantId(),
                    principal == null ? null : principal.tenantId(),
                    principal == null ? null : principal.clientId(),
                    macVerified == null ? null :
                            macVerified.ref().keyId(),
                    decision.name()));
        } catch (RuntimeException auditFailure) {
            // Fail closed: never return authenticated principal when
            // mandatory audit sink is unavailable.
            return new AuthResult(
                    Decision.AUDIT_UNAVAILABLE, null);
        }
        return new AuthResult(decision, principal);
    }

    public static AuthResult authenticate(
            Request request, List<String> authValues,
            Map<KeyRef, KeyRecord> trustedKeyStore,
            LocalNonceStore nonceStore, AuditSink sink,
            Clock clock, SecureRandom rng) {
        if (trustedKeyStore == null || nonceStore == null
                || sink == null || clock == null || rng == null) {
            throw new IllegalArgumentException(
                    "Missing trusted dependencies");
        }

        final Credential claim;
        try {
            claim = parseAuthorization(authValues);
        } catch (IllegalArgumentException badHeader) {
            return finish(Decision.BAD_AUTHORIZATION,
                    request, null, null, sink, clock, rng);
        }

        KeyRef lookup = new KeyRef(
                AUDIENCE, claim.claimedClientId(),
                claim.claimedKeyId());
        KeyRecord candidate = trustedKeyStore.get(lookup);
        if (candidate == null
                || !lookup.equals(candidate.ref())) {
            return finish(Decision.UNKNOWN_CREDENTIAL,
                    request, claim, null, sink, clock, rng);
        }

        long now = clock.instant().getEpochSecond();
        if (candidate.state() == KeyState.REVOKED) {
            return finish(Decision.KEY_REVOKED,
                    request, claim, null, sink, clock, rng);
        }
        if (!keyMayVerify(candidate, now)) {
            return finish(Decision.KEY_EXPIRED,
                    request, claim, null, sink, clock, rng);
        }

        final byte[] suppliedTag;
        final byte[] expectedTag;
        try {
            suppliedTag = decodeTagStrict(
                    claim.signature());
            expectedTag = hmac(
                    candidate.secret(),
                    canonicalBytes(request,
                        claim.claimedClientId(),
                        claim.claimedKeyId()));
        } catch (IllegalArgumentException badSignedInput) {
            return finish(Decision.BAD_SIGNED_REQUEST,
                    request, claim, null, sink, clock, rng);
        } catch (GeneralSecurityException cryptoError) {
            return finish(Decision.CRYPTO_ERROR,
                    request, claim, null, sink, clock, rng);
        }

        if (!MessageDigest.isEqual(
                expectedTag, suppliedTag)) {
            return finish(Decision.MAC_MISMATCH,
                    request, claim, null, sink, clock, rng);
        }

        // From here candidate is only a MAC-verified record, NOT YET
        // an authenticated principal.
        if (!candidate.ownerTenantId().equals(
                request.claimedTenantId())) {
            return finish(Decision.TENANT_BINDING_DENIED,
                    request, claim, candidate, sink, clock, rng);
        }

        if (!timestampFresh(request.timestamp(), now)) {
            return finish(Decision.TIMESTAMP_REJECTED,
                    request, claim, candidate, sink, clock, rng);
        }

        NonceScope nonceKey = new NonceScope(
                candidate.ref().audience(),
                candidate.ownerTenantId(),
                candidate.ref().clientId(),
                request.nonce());
        final boolean reserved;
        try {
            reserved = nonceStore.reserve(
                    nonceKey, now, NONCE_TTL_SECONDS);
        } catch (RuntimeException storeFailure) {
            return finish(Decision.NONCE_STORE_UNAVAILABLE,
                    request, claim, candidate, sink, clock, rng);
        }
        return finish(
                reserved ? Decision.AUTHENTICATED
                         : Decision.REPLAY_REJECTED,
                request, claim, candidate, sink, clock, rng);
    }

    // Tenant binding does not replace action/resource authorization.
    public static boolean canCommitOrder(
            AuthResult authResult,
            String ownerTenantIdFromTrustedDatabase) {
        return authResult != null
                && authResult.decision() == Decision.AUTHENTICATED
                && authResult.principal() != null
                && authResult.principal().permissions()
                        .contains("orders:commit")
                && authResult.principal().tenantId()
                        .equals(ownerTenantIdFromTrustedDatabase);
    }

    private static Request request(
            String tenant, long epochSeconds,
            String nonce, String requestId, byte[] body) {
        return new Request(
                "POST", "/v1/orders?mode=commit",
                "application/json", tenant,
                Long.toString(epochSeconds), nonce, requestId, body);
    }

    private static void require(
            boolean condition, String label) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    private static void knownAnswerHmac() throws Exception {
        // RFC 4231, HMAC-SHA-256 Test Case 1.
        byte[] secret = new byte[20];
        Arrays.fill(secret, (byte) 0x0B);
        String actual = HexFormat.of().formatHex(
                hmac(secret, "Hi There".getBytes(
                    StandardCharsets.US_ASCII)));
        String expected =
                "b0344c61d8db38535ca8afceaf0bf12b"
              + "881dc200c9833da726e9376c2e32cff7";
        require(actual.equals(expected),
                "HMAC RFC 4231 known answer");
    }

    private static KeyRecord testSignerWithForeignSecret(
            KeyRef claimedKey, String claimedOwner,
            byte[] foreignSecret) {
        return new KeyRecord(
                claimedKey, claimedOwner,
                KeyState.ACTIVE, 0L,
                Set.of("orders:commit"),
                foreignSecret);
    }

    private static void raceSameNonce(
            Request request, String header,
            Map<KeyRef, KeyRecord> keys,
            Clock clock, SecureRandom rng)
            throws Exception {
        int attempts = 12;
        LocalNonceStore shared = new LocalNonceStore();
        MemoryAuditSink sink = new MemoryAuditSink();
        ExecutorService executor =
                Executors.newFixedThreadPool(attempts);
        CountDownLatch ready = new CountDownLatch(attempts);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<AuthResult>> futures = new ArrayList<>();
        try {
            for (int i = 0; i < attempts; i++) {
                futures.add(executor.submit(() -> {
                    ready.countDown();
                    start.await();
                    return authenticate(
                            request, List.of(header), keys,
                            shared, sink, clock, rng);
                }));
            }
            require(ready.await(10, TimeUnit.SECONDS),
                    "All verifier workers ready");
            start.countDown();

            int accepted = 0, replayed = 0;
            for (Future<AuthResult> future : futures) {
                Decision decision = future.get().decision();
                if (decision == Decision.AUTHENTICATED) accepted++;
                if (decision == Decision.REPLAY_REJECTED) replayed++;
            }
            require(accepted == 1,
                    "Exactly one nonce reservation wins");
            require(replayed == attempts - 1,
                    "Every other same-tenant nonce rejected");
        } finally {
            start.countDown();
            executor.shutdownNow();
        }
    }

    public static void main(String[] args) throws Exception {
        knownAnswerHmac();
        SecureRandom rng = new SecureRandom();
        Clock clock = Clock.fixed(
                Instant.parse("2026-11-28T00:00:00Z"),
                ZoneOffset.UTC);
        long now = clock.instant().getEpochSecond();

        byte[] secretA = new byte[32];
        byte[] secretANew = new byte[32];
        byte[] secretAReader = new byte[32];
        byte[] secretB = new byte[32];
        rng.nextBytes(secretA);
        rng.nextBytes(secretANew);
        rng.nextBytes(secretAReader);
        rng.nextBytes(secretB);

        // A and B deliberately share the same textual key ID.
        KeyRef aRef = new KeyRef(
                AUDIENCE, "client-a", "key-shared");
        KeyRef aNewRef = new KeyRef(
                AUDIENCE, "client-a", "key-new");
        KeyRef aReaderRef = new KeyRef(
                AUDIENCE, "client-a-reader", "key-shared");
        KeyRef bRef = new KeyRef(
                AUDIENCE, "client-b", "key-shared");

        KeyRecord a = new KeyRecord(
                aRef, "tenant-a", KeyState.VERIFY_ONLY,
                now + 120, Set.of("orders:commit"), secretA);
        KeyRecord aNew = new KeyRecord(
                aNewRef, "tenant-a", KeyState.ACTIVE,
                0L, Set.of("orders:commit"), secretANew);
        KeyRecord aReader = new KeyRecord(
                aReaderRef, "tenant-a", KeyState.ACTIVE,
                0L, Set.of("orders:read"), secretAReader);
        KeyRecord b = new KeyRecord(
                bRef, "tenant-b", KeyState.ACTIVE,
                0L, Set.of("orders:read"), secretB);

        Map<KeyRef, KeyRecord> keys = new HashMap<>();
        for (KeyRecord k : List.of(a, aNew, aReader, b)) {
            keys.put(k.ref(), k);
        }
        require(!Arrays.equals(
                a.secret(), b.secret()),
                "Independent secrets across tenants");
        require(!Arrays.equals(
                a.secret(), aNew.secret()),
                "Rotation requires new secret material");

        byte[] body = "{\"orderId\":\"order-01\",\"amount\":150000}"
                .getBytes(StandardCharsets.UTF_8);
        MemoryAuditSink sink = new MemoryAuditSink();
        LocalNonceStore nonceStore = new LocalNonceStore();

        // Tenant A with a valid old credential.
        String nonce = newRandomId(rng);
        Request reqA = request(
                "tenant-a", now, nonce, newRandomId(rng), body);
        String headerA = sign(reqA, a);
        AuthResult resultA = authenticate(
                reqA, List.of(headerA),
                keys, nonceStore, sink, clock, rng);
        require(resultA.decision() == Decision.AUTHENTICATED,
                "Tenant A authenticated");
        require("tenant-a".equals(
                resultA.principal().tenantId()),
                "Trusted owner is A");
        require(canCommitOrder(resultA, "tenant-a"),
                "A has orders:commit on A resources");
        require(!canCommitOrder(resultA, "tenant-b"),
                "A cannot commit B resources");

        // Exact replay and cross-key reuse of same tenant/client nonce.
        require(authenticate(
                reqA, List.of(headerA), keys, nonceStore,
                sink, clock, rng).decision()
                == Decision.REPLAY_REJECTED,
                "Exact replay rejected");
        require(authenticate(
                reqA, List.of(sign(reqA, aNew)), keys,
                nonceStore, sink, clock, rng).decision()
                == Decision.REPLAY_REJECTED,
                "Rotation does not reset nonce namespace");

        // B may use same nonce under its own trusted tenant/client.
        Request reqB = request(
                "tenant-b", now, nonce, newRandomId(rng), body);
        AuthResult resultB = authenticate(
                reqB, List.of(sign(reqB, b)), keys,
                nonceStore, sink, clock, rng);
        require(resultB.decision() == Decision.AUTHENTICATED,
                "Tenant B nonce namespace independent");
        require("tenant-b".equals(
                resultB.principal().tenantId()),
                "Trusted owner is B");

        // Authenticated B does NOT have orders:commit.
        require(!canCommitOrder(resultB, "tenant-b"),
                "B lacks commit action even on B resources");

        // Same tenant A, different client ID: a-reader has independent
        // nonce scope but cannot commit orders.
        Request readerReq = request(
                "tenant-a", now, nonce, newRandomId(rng), body);
        AuthResult reader = authenticate(
                readerReq, List.of(sign(readerReq, aReader)),
                keys, nonceStore, sink, clock, rng);
        require(reader.decision() == Decision.AUTHENTICATED,
                "Different client inside A can use same nonce");
        require(!canCommitOrder(reader, "tenant-a"),
                "Reader-only client cannot commit");

        // Most important case: A KNOWS secret A and signs tenant-b.
        // MAC matches, but tenant is not owned by that credential.
        Request signedForForeignTenant = request(
                "tenant-b", now, newRandomId(rng),
                newRandomId(rng), body);
        AuthResult foreignTenantAttempt = authenticate(
                signedForForeignTenant,
                List.of(sign(signedForForeignTenant, aNew)),
                keys, nonceStore, sink, clock, rng);
        require(foreignTenantAttempt.decision()
                == Decision.TENANT_BINDING_DENIED,
                "Valid A HMAC must NOT authenticate tenant B");
        require(foreignTenantAttempt.principal() == null,
                "Foreign tenant claim cannot become principal");

        // Change signed tenant field after A signed: MAC mismatch.
        Request honestA = request(
                "tenant-a", now, newRandomId(rng),
                newRandomId(rng), body);
        String honestHeader = sign(honestA, aNew);
        Request changedTenant = new Request(
                honestA.method(), honestA.rawTarget(),
                honestA.contentType(), "tenant-b",
                honestA.timestamp(), honestA.nonce(),
                honestA.clientRequestId(), honestA.rawBody());
        require(authenticate(changedTenant,
                List.of(honestHeader), keys, nonceStore,
                sink, clock, rng).decision()
                == Decision.MAC_MISMATCH,
                "Tenant header tampering changes signed bytes");

        // Compromised B secret cannot forge client A despite same keyId.
        KeyRecord forgedAWithBSecret =
                testSignerWithForeignSecret(
                        aRef, "tenant-a", secretB);
        Request forgery = request(
                "tenant-a", now, newRandomId(rng),
                newRandomId(rng), body);
        require(authenticate(forgery,
                List.of(sign(forgery, forgedAWithBSecret)),
                keys, nonceStore, sink, clock, rng).decision()
                == Decision.MAC_MISMATCH,
                "B secret cannot impersonate A");
        require(authenticate(forgery,
                List.of(sign(forgery, a)), keys,
                nonceStore, sink, clock, rng).decision()
                == Decision.AUTHENTICATED,
                "Invalid MAC never poisons A nonce");

        // Try replacing A key ID without recomputing signature.
        Request keySwapRequest = request(
                "tenant-a", now, newRandomId(rng),
                newRandomId(rng), body);
        String oldSigned = sign(keySwapRequest, a);
        String changedKey = oldSigned.replace(
                "key_id=\"key-shared\"",
                "key_id=\"key-new\"");
        require(authenticate(
                keySwapRequest, List.of(changedKey),
                keys, nonceStore, sink, clock, rng).decision()
                == Decision.MAC_MISMATCH,
                "Key selector is signed");

        // BOLA: A MAC valid but DB resource owner is tenant B.
        require(!canCommitOrder(resultA, "tenant-b"),
                "Verified tenant A cannot access B order");

        // Data/cache isolation: same resource ID for A and B.
        TenantResourceCache cache = new TenantResourceCache();
        cache.put(resultA.principal(), "order-123", "A-PRIVATE");
        cache.put(resultB.principal(), "order-123", "B-PRIVATE");
        require("A-PRIVATE".equals(
                cache.get(resultA.principal(), "order-123")),
                "A scoped cache");
        require("B-PRIVATE".equals(
                cache.get(resultB.principal(), "order-123")),
                "B scoped cache");

        // Body tampering fails HMAC; proper request can still pass.
        Request untouched = request(
                "tenant-a", now, newRandomId(rng),
                newRandomId(rng), body);
        String validTag = sign(untouched, aNew);
        Request tamperedBody = new Request(
                untouched.method(), untouched.rawTarget(),
                untouched.contentType(), untouched.claimedTenantId(),
                untouched.timestamp(), untouched.nonce(),
                untouched.clientRequestId(),
                "{\"orderId\":\"order-01\",\"amount\":900000}"
                    .getBytes(StandardCharsets.UTF_8));
        require(authenticate(tamperedBody,
                List.of(validTag), keys, nonceStore,
                sink, clock, rng).decision()
                == Decision.MAC_MISMATCH,
                "Raw body must be signed");
        require(authenticate(untouched,
                List.of(validTag), keys, nonceStore,
                sink, clock, rng).decision()
                == Decision.AUTHENTICATED,
                "Tampered body did not reserve nonce");

        // Key REVOKED even if caller still knows secret.
        KeyRef revokedRef = new KeyRef(
                AUDIENCE, "client-b", "key-revoked");
        KeyRecord revoked = new KeyRecord(
                revokedRef, "tenant-b", KeyState.REVOKED,
                0L, Set.of("orders:commit"), secretB);
        keys.put(revokedRef, revoked);
        Request revokedRequest = request(
                "tenant-b", now, newRandomId(rng),
                newRandomId(rng), body);
        require(authenticate(revokedRequest,
                List.of(sign(revokedRequest, revoked)),
                keys, nonceStore, sink, clock, rng).decision()
                == Decision.KEY_REVOKED,
                "Revoked key rejected");

        // Expired VERIFY_ONLY state.
        keys.put(aRef, new KeyRecord(
                aRef, "tenant-a", KeyState.VERIFY_ONLY,
                now - 1L, Set.of("orders:commit"), secretA));
        Request expired = request(
                "tenant-a", now, newRandomId(rng),
                newRandomId(rng), body);
        require(authenticate(expired,
                List.of(sign(expired, a)), keys,
                nonceStore, sink, clock, rng).decision()
                == Decision.KEY_EXPIRED,
                "Verify-only deadline honored");

        // Correct MAC with timestamp older than 300 seconds.
        Request stale = request(
                "tenant-a", now - 301L, newRandomId(rng),
                newRandomId(rng), body);
        require(authenticate(stale,
                List.of(sign(stale, aNew)), keys,
                nonceStore, sink, clock, rng).decision()
                == Decision.TIMESTAMP_REJECTED,
                "Timestamp freshness enforced");

        // Header ambiguity and invalid selector are rejected.
        Request malformed = request(
                "tenant-a", now, newRandomId(rng),
                newRandomId(rng), body);
        String h = sign(malformed, aNew);
        require(authenticate(malformed, List.of(h, h),
                keys, nonceStore, sink, clock, rng).decision()
                == Decision.BAD_AUTHORIZATION,
                "Duplicate Authorization rejected");

        // Nonce-store outage: fail closed; no authenticated result.
        nonceStore.setAvailable(false);
        Request noNonce = request(
                "tenant-a", now, newRandomId(rng),
                newRandomId(rng), body);
        require(authenticate(noNonce,
                List.of(sign(noNonce, aNew)),
                keys, nonceStore, sink, clock, rng).decision()
                == Decision.NONCE_STORE_UNAVAILABLE,
                "Nonce-store outage cannot bypass anti-replay");
        nonceStore.setAvailable(true);

        // Mandatory application audit unavailable: no principal.
        sink.setAvailable(false);
        Request noAudit = request(
                "tenant-a", now, newRandomId(rng),
                newRandomId(rng), body);
        require(authenticate(noAudit,
                List.of(sign(noAudit, aNew)), keys,
                nonceStore, sink, clock, rng).decision()
                == Decision.AUDIT_UNAVAILABLE,
                "Mandatory audit failure is fail closed");
        sink.setAvailable(true);

        // Verify the meaning of audit fields.
        boolean sawTenantBinding = false;
        boolean sawSuccessA = false;
        for (AuditEvent event : sink.snapshot()) {
            if (event.decision().equals("TENANT_BINDING_DENIED")) {
                require("tenant-b".equals(event.claimedTenantId()),
                        "Claim records untrusted requested tenant");
                require("tenant-a".equals(
                        event.macVerifiedOwnerTenantId()),
                        "MAC verified against actual owner A");
                require(event.authenticatedTenantId() == null,
                        "A cannot authenticate as B");
                sawTenantBinding = true;
            }
            if (event.decision().equals("AUTHENTICATED")
                    && "tenant-a".equals(
                        event.authenticatedTenantId())) {
                sawSuccessA = true;
            }
            if (event.decision().equals("MAC_MISMATCH")
                    || event.decision().equals("UNKNOWN_CREDENTIAL")) {
                require(event.macVerifiedOwnerTenantId() == null,
                        "Unverified selector cannot claim owner");
            }
        }
        require(sawTenantBinding && sawSuccessA,
                "Audit preserves claimed-vs-verified semantics");

        // 12 simultaneous attempts same tenant/client/nonce:
        // only one passes in this single-JVM demonstration.
        Request racing = request(
                "tenant-b", now, newRandomId(rng),
                newRandomId(rng), body);
        raceSameNonce(
                racing, sign(racing, b), keys, clock, rng);

        Arrays.fill(secretA, (byte) 0);
        Arrays.fill(secretANew, (byte) 0);
        Arrays.fill(secretAReader, (byte) 0);
        Arrays.fill(secretB, (byte) 0);
        System.out.println("PASS HMAC tenant-isolation tests");
    }
}
~~~

### 10.2. Running the Example

Save the code into `TenantIsolationHmacDemo.java`, using JDK 17+:

~~~bash
javac TenantIsolationHmacDemo.java
java TenantIsolationHmacDemo
~~~

**Expected** output:

~~~text
PASS HMAC tenant-isolation tests
~~~

In this STEP 4, `javac` and `java` were **not executed**. The assertions and output above describe the behavior to verify during subsequent QA/testing; they must not be treated as runtime execution proof.

### 10.3. The Most Important Test: Valid MAC, Wrong Tenant

The block below captures the exact lesson:

~~~java
Request attempt = request(
        "tenant-b", now, newRandomId(rng),
        newRandomId(rng), body);

// Sender A HAS secret A, so A can sign a message claiming B.
String signedByA = sign(attempt, aNew);

// MAC genuinely matches secret A, yet the key owner is tenant A.
AuthResult result = authenticate(
        attempt, List.of(signedByA), keys,
        nonceStore, sink, clock, rng);

require(result.decision() == Decision.TENANT_BINDING_DENIED,
        "Valid MAC is not tenant B membership");
require(result.principal() == null,
        "A must never receive principal of B");
~~~

This is why **"already signed `tenantId`" is insufficient to isolate tenants**. The signature proves the integrity of the tenant claim *under A's secret*, not that A holds membership in B. Compare against the trusted record or grant policy.

### 10.4. Intentional Limitations of the Demo

- `MemoryAuditSink` is **not durable/WORM** and only simulates fail-closed behavior; a nonce may already be reserved before the audit sink fails, so retries must send a new request with a fresh nonce. Production needs explicit audit durability/outbox policies and side-effect ordering.
- `LocalNonceStore` is atomic only within one JVM, lacks background eviction, and does not handle multi-region replication/failover. Real systems need a distributed atomic nonce store with appropriate TTLs.
- `KeyRecord` holds secrets in RAM for demo purposes; production uses Secret Manager/KMS/key handles, versioning, workload IAM, and short-lived protected caches.
- The demo **does not** implement an HTTP framing parser or an actual servlet/gateway; it assumes the adapter already rejected duplicate signed fields and captured the exact raw target/body.
- Strict `Authorization` grammar is only a `custom-v1` subset, not general HTTP auth grammar or RFC 9421.
- `TenantResourceCache` illustrates only tenant-keyed resources; it omits permission variants, invalidation, encryption, and multi-region cache coherence.
- The demo's principal uses the permission set captured when the key record was created. Real products need policy refresh/revocation/delegation semantics so permission changes take effect properly.
- The code checks resource ownership via a string from a trusted DB; production needs DB-level enforcement, parameterized queries, policy checks, RLS, pagination/bulk/export tests, and transactional integrity.
- `Arrays.fill` on demo-owned arrays **does not guarantee clearing every secret copy** inside JCA/JVM/GC.
- `MessageDigest.isEqual` compares the full 32-byte MAC tag; it does not make lookup/parsing steps constant-time, requiring a threat model and rate limiting.
- `sign` and `authenticate` share a canonical helper and could share a bug. **Cross-language golden fixtures**, RFC 4231 known-answer tests, and gateway integration tests are required.
- Auditing models `claimedTenantId`, `macVerifiedOwnerTenantId`, and `authenticatedTenantId`; real deployments must address privacy, log injection, correlation, and log retention.

## 11. Tenant Isolation Security Test Matrix

A test suite that merely confirms "client A can compute an HMAC" does not prove **tenant isolation**. Tests must deliberately manipulate `tenantId`, `clientId`, `keyId`, route/host, resource owner, cache/DB context, and rotation states while distinguishing **MAC outcome**, **tenant-binding outcome**, and **authorization outcome**.

### 11.1. HMAC Credential and Tenant-Binding Tests

| Case | Credential / Claim | What Happens | Expectation |
|---|---|---|---|
| T01 | Client A signs tenant A with `K_A` | Valid MAC, owner A | `AUTHENTICATED` if fresh |
| T02 | Client B signs tenant B with `K_B` | Valid MAC, owner B | `AUTHENTICATED` if fresh |
| T03 | Client A signs tenant B with `K_A` | **Valid MAC**, owner `A ≠ B` | **`TENANT_BINDING_DENIED`** |
| T04 | Client A signs tenant A; attacker edits header to B | Canonical bytes change | **`MAC_MISMATCH`** |
| T05 | Client B knows `K_B`, crafts header claiming client A / key A | Server looks up `K_A` | **`MAC_MISMATCH`** |
| T06 | A and B share text `keyId=key-shared` | Lookup tuple differs by owner | Never mix `K_A`/`K_B` |
| T07 | Same client ID text across two audiences | Keys scoped by audience | Never verify staging with prod key |
| T08 | Unknown client or key ID | No record found | **Reject**, no secret fallback |
| T09 | Key A `VERIFY_ONLY` within deadline | Valid MAC/tenant/time/nonce | May authenticate |
| T10 | Key A `VERIFY_ONLY` past deadline | Server time decides | **`KEY_EXPIRED`** |
| T11 | Key B `REVOKED` | MAC may compute cleanly | **`KEY_REVOKED`** |
| T12 | A signs tenant A, raw body modified | Body digest differs | **`MAC_MISMATCH`** |
| T13 | A signs tenant A, query target modified | Signed URI differs | **`MAC_MISMATCH`** |
| T14 | Scheme `HMAC-SHA1` or `alg=none` | Outside contract | Reject |
| T15 | HMAC tag truncated or re-encoded | Non-canonical Base64URL / not 32 bytes | Reject |
| T16 | A signs claimed tenant B with nonce `N`; then A signs tenant A with nonce `N` | Attempt B passes MAC yet fails tenant binding; no reservation | Request to tenant A remains valid if `N` was unused |

T03 and T04 are **two different tests**: T03 shows that signing a tenant claim with A's secret grants no rights on B; T04 shows that the signature must protect the tenant claim from post-signing modification.

### 11.2. Replay, Multi-Client, and Rotation

| Tenant | Client | Key | Nonce | Result |
|---|---|---|---|---|
| A | `client-a` | `a-old` | `N1` (first time) | Passes if MAC/freshness valid |
| A | `client-a` | `a-old` | `N1` (replay) | Reject |
| A | `client-a` | `a-new` | `N1` | Reject across key rotation |
| A | `client-a-reader` | `reader-key` | `N1` | May pass as different client |
| B | `client-b` | `b-key` | `N1` | May pass as different tenant/client |
| B | `client-b` | `b-key` | `N1` (replay B) | Reject |
| A | `client-a` | `a-new` | `N2`, fake MAC first | MAC fails; never poisons `N2` |
| A | `client-a` | `a-new` | `N2`, real MAC next | Passes if fresh and `N2` unreserved |
| A | `client-a` | `a-new` | `N3` on 12 threads | One winner in shared atomic nonce scope |
| A | `client-a` | `a-new` | `N4` during store outage | Fail closed |
| A | `client-a` | `a-new` | `N5`, timestamp `now-301` | Reject stale |
| A | `client-a` | `a-new` | `N6`, timestamp `now+301` | Reject too-far future |

Multi-region setups require **distributed linearizable/atomic reservations per exact namespace**; per-node `ConcurrentHashMap` instances do not suffice. Active-active regions must analyze network partitions and fail-closed behavior so two winners never occur for the same nonce.

### 11.3. Database and Resource Authorization

| Authenticated Principal | Resource | Action | Result |
|---|---|---|---|
| tenant A / client A, `orders:commit` | Order owned by A | Commit | Allowed if business state permits |
| tenant A / client A, `orders:commit` | Order owned by B | Commit | **DENY** |
| tenant A / reader-only client | Order owned by A | Commit | **DENY**, missing scope |
| tenant A / reader-only client | Order owned by A | Read | May allow |
| tenant B / client B | Order owned by A | Read | **DENY** |
| tenant A / client A | URI `/tenants/B/...` | Read/commit | **DENY** without trusted delegation |
| tenant A / client A | Body `tenantId=B` | Commit B | **DENY** |
| Tenant A privileged reporting job | Tenant B data | Export B | Allowed only with **explicit delegated/admin policy** |

Must test:

- Single-row reads/writes, pagination/listing, bulk operations, search facets, audits/exports.
- Updates/deletes using guessable IDs and object IDs colliding across tenants.
- New resource creation: `tenant_id` must be assigned server-side from the principal, never from the request body.
- Row-Level Security, query filters, ORM scopes, transaction/connection pooling.
- Role changes/revocation after authentication yet before async job execution.
- Multi-tenant analytics, Elasticsearch/vector indexes, and object storage signed download links.
- Tenant `A → B` on **the same DB connection/thread** with zero session-context leakage.

### 11.4. Caches, Queues, Background Jobs, and Idempotency

1. Create `orderId=123` in A and B with cache key `orderId` only: negative test must **catch the collision**.
2. Use `(verifiedTenant, orderId)` as the cache key: A and B see separate data.
3. Different user/client permissions within **the same tenant**: if responses depend on roles/scopes, include permission context in the cache key or check permissions before lookup.
4. Enqueue a request A carrying `X-Tenant-Id=B`: worker must not accept B from the raw claim.
5. Worker with mutable thread-local `tenant=A` processes job B: test cleanup and context propagation.
6. DLQs/retries never log full HMAC secrets, raw `Authorization` headers, or unnecessary sensitive bodies.
7. A and B send the same text idempotency key `abc`: scoping by verified tenant/client avoids collisions.
8. Client A resends an old idempotency key with a different body intent: reject mismatch rather than returning old success for the new operation.
9. Client A rotates keys and retries the same intent: idempotency key preserves operation identity while HMAC nonce is fresh.
10. Tenant A traffic flood does not exhaust B's quota; test fairness and resource limits.

### 11.5. Golden Fixtures and Fuzzing

A cross-language fixture for Java/Go/Node/Python verification should include:

~~~text
protocolVersion=hmac-tenant-bound-v1
audience=orders-api-production
method=POST
rawTarget=/v1/orders?mode=commit
contentType=application/json
claimedTenantId=tenant-a
claimedClientId=client-a
claimedKeyId=key-shared
timestamp=<canonical-epoch-seconds>
nonce=<22-char-canonical-base64url>
clientRequestId=<22-char-canonical-base64url>
rawBodyBase64=<exact-request-bytes>
testOnlySecretHex=<32-random-test-bytes>
expectedCanonicalText=<12-LF-delimited-lines-no-final-LF>
expectedRawHmacHex=<64-lowercase-hex-chars>
expectedSignatureBase64UrlNoPad=<43-character-tag>
expectedAuthorization=<custom-v1-credential>
~~~

**Expected canonical bytes and HMAC must be verified independently** using a reference implementation or at least two languages. If client and server share the same buggy helper, round-trip tests can still pass. RFC 4231 provides known-answer vectors for the HMAC-SHA-256 primitive, not this lesson's canonical HTTP request.

Fuzz:

- Duplicate headers/params and request smuggling/framing ambiguities.
- Oversized tenant/client/key IDs, Unicode normalization, control characters, case changes.
- Signatures with wrong Base64URL alphabets, padding, non-canonical pad bits, truncated tags.
- Nonce/hash bytes, timestamp overflows, milliseconds, negative values.
- URL percent-encodings, empty path segments, duplicate queries, JSON byte changes.
- Multiple tenants sharing a key ID, client IDs colliding across audiences.
- Race conditions in shared nonces and key-state rotation.

Fuzzing must bound input sizes, timeouts, and rates; never stress production credentials or public endpoints without authorization.

## 12. E2E Testing Through Gateways and Data Controls

### 12.1. Observation Points Without Exposing Secrets

An end-to-end test can capture **non-sensitive** metadata (never dumping raw secrets, tags, or bodies):

| Hop | Check |
|---|---|
| SDK client | Contract version, audience, canonical digest of test fixture |
| CDN/WAF | Signed fields not rewritten; duplicates rejected |
| Gateway | Server edge ID; ignores incoming verified-tenant headers |
| HMAC verifier | Key lookup scope, MAC verdict, trusted owner, tenant binding, nonce verdict |
| Internal hop | Tenant principal propagated over authenticated channel, audience-bound |
| Authorization | Action/owner/tenant policies applied |
| Repository | Tenant ID from principal; accurate `WHERE`/RLS |
| Cache | Verified tenant + resource + permission context |
| Queue worker | Trusted tenant context; owner/policy recheck |
| Object storage | Tenant namespace/IAM and presigned URL policies |
| Audit | Claimed vs verified tenant, outcome, and correlation |
| Ledger | Durable operation commit count vs auth attempt count |

Never emit raw full HMAC tags, expected tags, Secret Manager plaintext, or production bodies just for debugging. For non-sensitive test fixtures, canonical **digests** and exact expected bytes may be logged in test environments per policy.

### 12.2. Testing Gateway Tenant-Spoofing Attacks

Scenario:

~~~http
POST /v1/orders?mode=commit HTTP/1.1
Host: tenant-b.api.example.test
X-Tenant-Id: tenant-b
X-Verified-Tenant: tenant-b
Authorization: HMAC-SHA256 client_id="client-a", key_id="key-shared", signature="<tag-made-by-A>"
~~~

The gateway must:

1. Strip `X-Verified-Tenant` sent by the external client.
2. Bind Host/request target to trusted service audience/routing policy.
3. Reject duplicate signed headers and malformed framing.
4. Never derive a tenant B principal from host or headers alone.
5. Forward the request to the verifier preserving signed material, or verify at the trusted boundary.
6. Have the verifier look up key A, verify MAC, and reject tenant claim B because record owner is A.
7. Ensure the backend never picks up B from a forwarded header after the verifier rejects.
8. Security audit logs **claimedTenant=B**, **MAC-verified owner=A** (if MAC matched), and `TENANT_BINDING_DENIED`, never authenticated tenant B.

If the application supports legitimate delegated multi-tenant clients, use server-verified policy grants instead of hardcoded equality checks. Negative tests on one tenant must never disrupt permissions of other tenants.

### 12.3. Diagnosing a 401/403 Error with Tenant Context

When a client reports "HMAC is valid yet calling tenant B fails," trace layer by layer:

1. Is there strictly one `Authorization`, `X-Tenant-Id`, timestamp/nonce, and signed body?
2. Does the strict parser accept the tenant ID under the contract grammar?
3. Does the audience match production/staging and trusted routing?
4. Does key lookup locate the exact `(audience, clientId, keyId)` record with owner tenant?
5. Is the key state `ACTIVE` or `VERIFY_ONLY` before its deadline?
6. Does the MAC match the raw canonical bytes of **this exact request**?
7. **Is the claimed tenant permitted by ownership or delegation policy?**
8. Is the timestamp within `±300s` and the nonce unreserved?
9. If authentication passes yet `403` returns: check action scope/role and DB resource owner.
10. If business commit timed out: inspect idempotency/ledger before retrying to avoid duplicate side effects.

Public errors should follow contract categorization and minimize key/tenant enumeration oracles; internal audits capture reason codes under access controls. Avoid returning "tenant B exists yet client A cannot access it" when tenant existence itself is sensitive.

## 13. Auditing and Observability for Tenant Isolation

### 13.1. Claimed Tenant ≠ MAC-Verified Owner ≠ Authenticated Tenant

A successful event:

~~~json
{
  "schemaVersion": "hmac-tenant-auth-audit-v1",
  "eventId": "srv-event-0001",
  "occurredAt": "2026-11-28T00:00:00Z",
  "edgeRequestId": "trusted-ingress-request-0001",
  "serviceAudience": "orders-api-production",
  "eventType": "HMAC_AUTHENTICATION",
  "decision": "AUTHENTICATED",
  "claimedTenantId": "tenant-a",
  "claimedClientId": "client-a",
  "claimedKeyId": "key-shared",
  "macVerifiedOwnerTenantId": "tenant-a",
  "authenticatedTenantId": "tenant-a",
  "authenticatedClientId": "client-a",
  "verifiedKeyId": "key-shared",
  "keyState": "ACTIVE",
  "canonicalVersion": "hmac-tenant-bound-v1",
  "nonceOutcome": "RESERVED"
}
~~~

Event when client A **has a valid MAC yet claims tenant B**:

~~~json
{
  "schemaVersion": "hmac-tenant-auth-audit-v1",
  "eventType": "HMAC_AUTHENTICATION",
  "decision": "TENANT_BINDING_DENIED",
  "claimedTenantId": "tenant-b",
  "claimedClientId": "client-a",
  "claimedKeyId": "key-shared",
  "macVerifiedOwnerTenantId": "tenant-a",
  "authenticatedTenantId": null,
  "authenticatedClientId": null,
  "verifiedKeyId": "key-shared",
  "nonceOutcome": "NOT_RESERVED"
}
~~~

`MAC_MISMATCH` event:

~~~json
{
  "schemaVersion": "hmac-tenant-auth-audit-v1",
  "eventType": "HMAC_AUTHENTICATION",
  "decision": "MAC_MISMATCH",
  "claimedTenantId": "tenant-b",
  "claimedClientId": "client-a",
  "claimedKeyId": "key-shared",
  "macVerifiedOwnerTenantId": null,
  "authenticatedTenantId": null,
  "authenticatedClientId": null,
  "verifiedKeyId": null
}
~~~

Every **claimed** value comes from the unverified request; only `macVerifiedOwnerTenantId` retrieved from the trusted key record **after MAC** is cryptographically backed by the credential. Yet `macVerifiedOwnerTenantId` in a `REPLAY_REJECTED` event **is not a new authentication success**. Therefore, dashboards counting authentication successes must filter on `decision=AUTHENTICATED` rather than aggregating "MAC matches."

### 13.2. Security Event Taxonomy

| Event | Meaning | Trust Note |
|---|---|---|
| `BAD_AUTHORIZATION` | Malformed/duplicate header | No verified identity |
| `UNKNOWN_CREDENTIAL` | No matching key tuple | Does not confirm claimed tenant exists |
| `KEY_REVOKED/EXPIRED` | Key disallowed for verification | Candidate record may exist, yet sender unproven |
| `MAC_MISMATCH` | Tag mismatches key owner record | `claimedTenantId` remains untrusted |
| `TENANT_BINDING_DENIED` | MAC valid, yet claimed tenant disallowed by key owner | Has MAC-verified owner, **no authenticated principal** |
| `TIMESTAMP_REJECTED` | MAC/tenant binding may pass; timestamp stale | No principal created |
| `REPLAY_REJECTED` | MAC valid, yet nonce already used | Do not count as authn success |
| `NONCE_STORE_UNAVAILABLE` | Cannot guarantee anti-replay | Fail closed |
| `AUTHENTICATED` | MAC/tenant/time/nonce all pass | Principal carries trusted tenant |
| `AUTHORIZATION_DENIED` | Principal lacks action/resource permission | Separate post-authn event |
| `BUSINESS_COMMITTED` | Transaction durably committed | From domain ledger, not inferred from HMAC |
| `KEY_ROTATION/REVOKED` | Secret state changed | Management-plane actor/target distinct from authn principal |

`RESOURCE_CROSS_TENANT_DENIED` can be audited when a tenant A principal requests B's order, provided the log relies on the **server-fetched trusted resource owner** rather than a raw body `tenantId` supplied by A.

### 13.3. Never Log Secrets or Unverified Identities as Verified

~~~text
NEVER INCLUDE IN SECURITY AUDIT:
  plaintext HMAC shared secret
  full received/expected HMAC signature
  raw Authorization field
  raw request body containing PII/payment details
  bearer/session tokens
  private KMS material or environment secrets
  raw nonce by default
  exception stack traces with secret values
~~~

Tenant IDs, client IDs, and key IDs can be sensitive metadata (tenant inventory / rotation timelines). Apply role-based access, retention, pseudonymization, and cardinality bounds. Key IDs **are not secrets**, yet should still be kept out of public `401` bodies and attacker-inflated metric labels.

To prevent **log injection**, reject control characters and oversized IDs and use structured serialization with proper escaping. Never concatenate raw `X-Tenant-Id` into text logs and re-parse it as a trusted event. A malicious client could send millions of fake tenant IDs to skew dashboards or exhaust audit storage.

### 13.4. Metrics Should Support Isolation Without Leaking

| Metric | Useful For |
|---|---|
| `hmac_authn_success_count{audience}` | Tracking authentication pass rates |
| `hmac_authn_reject_count{reason}` | MAC mismatches, replays, bad headers, revoked keys |
| `tenant_binding_denied_count` | Detecting HMAC clients selecting tenants not owned by their keys |
| `resource_authz_denied_count{resourceType}` | Detecting cross-tenant read/write attempts |
| `key_rotation_verify_only_usage` | Identifying tenants/clients still using old keys based on **verified events** |
| `key_store_lookup_latency` | Monitoring key metadata / Secret Manager performance |
| `nonce_store_errors` | Tracking replay-protection availability |
| `tenant_cache_collision_test_failures` | Alerting on cache regressions |
| `db_rls_policy_denials` | Signals of cross-tenant data access attempts |
| `gateway_canonical_mismatch_count` | Proxy rewrite / SDK serialization issues |
| `audit_pipeline_lag` | Lost or delayed security evidence |
| `tenant_resource_saturation` | Fairness and noisy-neighbor monitoring |

Never use raw `claimedTenantId` as an unbounded Prometheus label. To investigate a specific tenant, query **verified tenant IDs** via privileged drill-down on an access-controlled audit store. For pre-authn failures, use aggregate reason counts or pseudonymized claims per policy.

### 13.5. Audit Integrity

An audit pipeline may employ append-only/WORM storage, separate writer vs delete permissions, authenticated transport, deduplicating event IDs, event-time vs ingestion-time timestamps, durable buffering/outboxes, and alerts when the sink is unavailable. When tamper-evident proof is required, hash-chain or sign batches with an independent key. Never assume `logger.info` guarantees persisted audit records.

HMAC shared secrets do not provide **absolute non-repudiation**: the server verifier or key custodian can also generate an HMAC since it holds the same secret. Audits establish which records the system accepted, **not independent third-party proof that only the client signed**.

## 14. Incident Response and Common Mistakes

### 14.1. Playbook When Suspecting Cross-Tenant Access

Suppose tenant A is discovered receiving tenant B's data:

1. **Contain time/scope:** identify edge request IDs, verified tenant/client, resource owner, route, key version, and impacted services.
2. **Preserve evidence:** retain HMAC authn audits, tenant-binding decisions, authorization logs, DB access logs, cache/queue records, deployments, and key lifecycle events.
3. **Identify the breached trust boundary:** wrong key lookup owner, gateway header spoofing, body/path tenant context, missing DB query filter, stale thread-local, cache key collision, or buggy queue worker?
4. **Stop ongoing leakage:** disable faulty endpoints/configs, invalidate caches, block affected routes, tighten service permissions; never delete audit trails.
5. **Assess key compromise:** if tenant A's secret leaked, revoke/rotate that client/tenant; if the verifier or KMS root was affected, widen the investigation scope.
6. **Reconcile business effects:** inspect ledgers/idempotency/DB transactions; an authenticated event alone does not prove a side effect occurred.
7. **Remediate in depth:** fix trusted context propagation, queries/RLS, cache namespaces, gateway stripping, IAM, policies/grants, and runtime tests.
8. **Re-test:** reproduce `A→B` negative cases, `B` unaffected positive cases, and multi-region state/cache/nonce races.
9. **Post-incident review:** security review, audit access/retention, tenant notifications per legal/policy rules, and automated regression fixtures.

If an HMAC credential of tenant A leaks, the attacker can forge **new requests** with fresh nonces and timestamps. Anti-replay stops **re-sending the same signed request**, not an attacker who knows the secret signing new messages. Revoke the key, inspect authorization, and enforce rate/abuse controls.

### 14.2. Common Mistakes

1. **Using a single global HMAC secret for all tenants:** one tenant leak can impersonate other tenants.
2. **Reading tenant from a raw header to build an authenticated principal:** bypasses trusted credential ownership.
3. **Signing the tenant ID without checking membership:** any client knowing its own secret can sign any tenant claim.
4. **Checking the tenant claim before MAC and treating it as verified:** attackers can spoof audits, nonces, or quotas.
5. **Looking up secrets solely by key ID:** two tenants can share the same key text.
6. **Treating Host/subdomain `tenant-b` as permission:** a routing hint is not an authorization grant.
7. **Failing to separate client ID from tenant ID:** one tenant has multiple apps and scopes.
8. **Deriving secrets via `SHA256(tenantId)`:** insufficient entropy.
9. **Letting aggregators pick any tenant without delegation:** cross-tenant privilege escalation.
10. **Accepting client-supplied `X-Verified-Tenant`:** bypasses the trusted gateway-to-backend boundary.
11. **Omitting method/raw URI/body from the signature:** MAC can be replayed for a different action.
12. **Proxy canonicalizing URI/body differently from signer:** false rejections or verifier/router mismatches.
13. **Accepting duplicate `Authorization`/`X-Tenant-Id` headers:** gateway and backend pick different values.
14. **Scoping nonces by raw claimed tenant before MAC:** attackers poison tenant B's namespace.
15. **Using per-replica local nonce stores:** replays are accepted multiple times.
16. **Setting nonce TTL shorter than the full timestamp window:** replays slip through after eviction.
17. **Accidentally putting key ID in the nonce scope:** key rotation resets replay uniqueness.
18. **Global idempotency keys without tenant/client scope:** A/B collisions and cross-tenant leaks.
19. **Putting timestamp/nonce in the idempotency scope:** retries create duplicate business operations.
20. **Querying DB solely by order ID:** BOLA/IDOR even with A's valid HMAC.
21. **RLS reading tenant session variables from raw requests:** misplaced client trust.
22. **Failing to reset tenant context on connection/thread reuse:** A's data leaks into B.
23. **Cache keys containing only resource ID:** A/B key collisions and cache poisoning.
24. **CDN caching private responses before authn:** cross-tenant data leakage.
25. **Queue workers trusting raw tenant fields without producer auth:** async tenant spoofing.
26. **Object storage relying on folder prefixes without IAM/policies:** guessing paths exposes files.
27. **Search/index queries missing tenant filters:** leaks snippets, facets, and vector neighbors.
28. **Letting `REVOKED` keys verify from plaintext caches:** policy bypass.
29. **Failing to sync key state across regions:** a node accepts a revoked key.
30. **Accounting rate limits by claimed tenant:** A exhausts B's quota.
31. **Logging raw shared secrets/HMACs/bodies for debugging:** self-inflicted credential/data breach.
32. **Counting claimed tenants/keys as verified usage:** attackers distort dashboards.
33. **Treating authentication pass as full permission:** missing owner/action authorization.
34. **Using HMAC without non-repudiation as independent signing proof:** misunderstanding shared-secret properties.
35. **Testing only happy paths without cross-tenant negative tests:** isolation regressions go unnoticed.

### 14.3. Pre-Release Self-Check Questions

**If client A signs a request claiming tenant B using A's own secret, can the HMAC match?** Yes, because A knows its secret and chooses the tenant claim. **Tenant binding must reject it** unless A has a trusted delegation to B.

**If clients A and B share `keyId=primary`, is that dangerous?** Not necessarily, **if** key lookup namespaces properly by audience/client/owner and secrets are independent. It is dangerous if lookups are global by `keyId` alone.

**If a request has a valid MAC yet the resource owner is tenant B, does A have permission?** Not by default. Explicit authorization grants and action/resource/tenant checks are required; HMAC authenticates only credential A.

**If tenant ID is in the signed body, is a signed `X-Tenant-Id` still needed?** Depends on the routing/security contract. If the backend uses a tenant header for routing or policy selection, **that header must be bound** to the canonical request or derived from the trusted principal so the client cannot alter it undetected post-signing. Even then, signing the header never replaces authorization.

**If tenant A has multiple client applications, can two apps happen to generate the same nonce text?** Under the lesson's `(audience, tenant, client, nonce)` scope, yes. Each app should use a CSPRNG; uniqueness is enforced per authenticated client. One client rotating keys must not reuse nonces.

**If the gateway has already verified the tenant, can the backend trust an internal header?** Only when trusted gateway identity/transport and header stripping are enforced, expiry/audience boundaries exist, the backend blocks edge-bypass traffic, and the backend still performs resource authorization.

## 15. Practice Exercises and Production Checklist

### 15.1. Scenario Exercises

**Exercise 1 — Distinguishing principals.** A request contains `client_id=client-a`, `X-Tenant-Id=tenant-b`. Client A's key record actually belongs to tenant A. Describe the three conditions separately: can the MAC match, does tenant binding allow or deny, and is business authorization invoked?

**Exercise 2 — Valid MAC, wrong tenant.** Client A knows secret `K_A`. A creates a new request `X-Tenant-Id=B` and computes a valid HMAC with `K_A`. Explain why signing tenant context does not prove B membership; write an assertion for `TENANT_BINDING_DENIED`.

**Exercise 3 — Header tampering.** Client A signs `X-Tenant-Id=A`. A proxy alters it to `B` without re-signing. Does the HMAC still match if the tenant is in canonical bytes? Why?

**Exercise 4 — Key collision.** Two tenants have different client IDs yet share `keyId=primary`. Design a key-store schema and SQL unique constraints, plus a test verifying secrets are never mixed.

**Exercise 5 — Global shared secret.** A system uses `GLOBAL_HMAC_SECRET` across all tenants. Tenant A leaks its key. Does merely signing `tenantId` in the canonical request prevent tenant B impersonation? Design a migration to independent keys.

**Exercise 6 — Tenant routing.** Client A calls `https://tenant-b.api.example.test` with an HMAC signed by `K_A`. The gateway can use `Host` for routing, yet what must it verify before constructing principal B?

**Exercise 7 — Delegated access.** An aggregator has permission to operate on tenants A and B during a time window, but not C. Extend tenant binding from equality to grant membership. List audience, tenant scope, action, expiry, consent, and audit fields.

**Exercise 8 — BOLA.** Principal tenant A passes authn and knows an order ID belonging to B. Write tenant-scoped pseudo-SQL and distinguish `403` from `401`.

**Exercise 9 — RLS.** A service uses PostgreSQL RLS with `app.tenant_id` in the connection session. If a connection is reused without resetting the tenant, what happens? Design a transaction-scoped setter and an `A→B` integration test.

**Exercise 10 — Cache collision.** Tenants A and B both have `orderId=123`. How does cache key `order:123` leak data? When the same tenant has multiple permission tiers, what else must the cache key or response validation include?

**Exercise 11 — Queue worker.** The API authenticates tenant A and enqueues a job containing `tenantId`. Why must the worker not trust an arbitrary job arriving on the queue? Design producer IAM, signed internal context, and worker authz/resource rechecks.

**Exercise 12 — Secret rotation.** Tenant A has `key-old` `VERIFY_ONLY` until `D` and `key-new` `ACTIVE`; tenant B is unchanged. How do you test `A-old` expiring without affecting B's requests?

**Exercise 13 — Nonce namespace.** `A/client-1` reserved nonce `N`. `A/client-2` and `B/client-1` use `N` under their own secrets. Under `(audience, tenant, client, nonce)`, which requests are permitted if MACs match? What if `A/client-1` uses a new key with `N`?

**Exercise 14 — Nonce poisoning.** An attacker sends a fake MAC claiming tenant B with nonce `N`, followed by B sending a genuine request with `N`. Why must nonces be reserved after MAC and tenant binding?

**Exercise 15 — Clock/TTL.** If the freshness window is `±300s` yet nonce TTL is only 180s from first acceptance, construct a replay timeline that slips through while the timestamp is still valid. Choose an appropriate TTL and boundary.

**Exercise 16 — Idempotency.** Tenants A and B both use text key `payment-123`. How does scoping avoid collisions? When tenant A retries with a new nonce after HMAC key rotation, should the operation identity change?

**Exercise 17 — Authorization scope.** Tenant A has `client-a-reader` with `orders:read` and `client-a-committer` with `orders:commit`. Both hold valid HMAC secrets of A. Design policy so the reader cannot commit, even with a valid signed body.

**Exercise 18 — Proxy internal header.** An Internet client sends `X-Verified-Tenant: tenant-b`. Write the sequence of controls covering ingress stripping, gateway HMAC verification, authenticated internal channel, and backend resource authz.

**Exercise 19 — Multi-region replay.** 10 replicas across two regions simultaneously receive A's valid HMAC request with nonce `N`. Compare local `ConcurrentHashMap`, eventually replicated Redis, and a shared atomic store under a network partition.

**Exercise 20 — Cache/revocation.** One node knows key A is revoked while another still caches plaintext and `ACTIVE` state. Propose invalidation, short TTL, server-owned state versioning, and cutover testing.

**Exercise 21 — Audit trust.** Distinguish `claimedTenantId=B`, `macVerifiedOwnerTenantId=A`, and `authenticatedTenantId=null` in a `TENANT_BINDING_DENIED` event. Which dashboard may count this toward authenticated requests for B?

**Exercise 22 — Forensics.** Tenant A reports seeing B's order. List evidence sources from gateway, HMAC verifier, key store, authorization, DB connection/RLS, cache, queue, and business ledger. Which fields must strictly be omitted from tickets?

**Exercise 23 — Rate-limit fairness.** A sends millions of bad-MAC requests with `X-Tenant-Id=B`. If quotas use the claimed tenant, how is B affected? Design pre-auth and post-auth rate limits.

**Exercise 24 — HMAC vs non-repudiation.** The API verifier knows secret `K_A` to compute expected tags. Does a successful HMAC audit prove only client A could have created the message? What mechanisms are needed when stronger independent signing proof is required?

**Exercise 25 — Golden fixture.** Build an independent test vector with audience, tenant/client/key IDs, method/raw target, timestamp/nonce/request ID, raw body SHA-256, canonical UTF-8 LF bytes, test-only `K_A`, and expected full HMAC-256 tag. Include a negative test signing tenant B with `K_A` that passes MAC yet fails binding.

### 15.2. Pre-Production Deployment Checklist

| Check Group | What Must Be Proven |
|---|---|
| **Tenant model** | Tenant ID differs from client ID; one/many-client mapping is server-owned |
| **Credential ownership** | Key record has immutable `ownerTenantId`, audience/client/key IDs, and version |
| **Key material isolation** | Independent CSPRNG secrets; no global secrets or `hash(tenantId)` |
| **Key lookup** | Selects exact tuple; never scans all secrets or falls back to other keys |
| **Tenant binding** | Valid MAC **must still** match trusted owner or delegated membership |
| **Canonical request** | Tenant, client, key, audience, method, raw URI/query, timestamp, nonce, request ID, and body hash are all signed |
| **Signature** | Full 32-byte HMAC-SHA-256, strict 43-char unpadded Base64URL |
| **Key lifecycle** | `ACTIVE`/`VERIFY_ONLY`/`REVOKED` with server time/deadlines and emergency invalidation |
| **Nonce** | Reserved after MAC/tenant binding; atomic shared store with TTL covering freshness interval |
| **Nonce namespace** | `(audience, verifiedTenant, authenticatedClient, nonce)`; never reset on key rotation |
| **Idempotency** | Scoped per authenticated tenant/client, preserving logical operation across retries |
| **Principal** | Created solely after complete authn; tenant from trusted record |
| **Delegation** | Cross-tenant access requires trusted grant scope/action/expiry/audit |
| **Business authz** | Separate resource owner/action checks; never trust raw body/path tenant |
| **Database** | Tenant-scoped queries, parameterization, RLS from trusted context where applicable |
| **Connection pool** | Tenant session/transaction state reset; `A→B` reuse tested |
| **Cache** | Cache keys include verified tenant/resource/permission variant, safe invalidation |
| **Queues** | Trusted producer/consumer, immutable tenant context, authz rechecks, DLQ privacy |
| **Object storage/search** | Tenant policies on blobs, exports, vector search, analytics |
| **Gateway** | Rejects duplicate signed fields, strips internal identity headers, preserves signed bytes |
| **Multi-region** | Revoke propagation, clock sync, cross-node nonce atomicity |
| **IAM/KMS** | Least privilege, tenant/audience/environment scoping, access audits |
| **Public errors** | Never leak secret/key/tenant existence via `401`/`403`; rate-limited |
| **Audit** | Claimed vs MAC-verified vs authenticated tenant; no raw secrets/tags/bodies |
| **Availability** | Noisy-neighbor fairness and bounded resource use for pre-auth attempts |
| **QA** | Tenant spoofing signed-by-A, `A→B` BOLA, cache/RLS, rotation, replay, gateway |
| **Incident** | Revoke tenant-specific keys; assess server-wide impact if KMS/workload compromised |

### 15.3. Final Acceptance Criteria

A release should be deemed tenant-isolated only when tests **simultaneously** prove:

- An HMAC request from A **never** yields an authenticated principal for B simply because A asserted tenant claim B.
- Secret `K_B` is never used in place of `K_A` due to colliding textual key IDs or mismatched audiences.
- Principal A cannot read/modify order B through **any** route, query, export, cache, search, or async worker.
- Nonce/retry/idempotency isolation causes no cross-tenant collisions or bypasses during key rotation.
- Key revocation is enforced on every node within policy SLA; cached key material cannot bypass it.
- The gateway/backend trust boundary prevents clients from injecting verified-tenant metadata.
- Security audits capture claims/outcomes/trusted owners accurately without leaking keys/secrets or misattributing identity.
- Negative tests execute over production-like paths, not merely unit tests on an HMAC helper.

## 16. Conclusion and References

**Tenant isolation** in HMAC request authentication goes far beyond "giving each tenant a shared secret." A secure platform must bind **key record → owner tenant → authenticated principal**, sign the tenant context inside the canonical request, and **still check membership** after MAC verification. Anyone holding tenant A's secret can compute a valid HMAC for any payload they pick, yet they **must never be permitted to assume tenant B's identity**.

Once authentication finishes, the system must still enforce per-action/resource authorization, tenant-scoped SQL/RLS, cache keys, queue jobs, object storage, auditing, and quotas. Timestamps/nonces stop replay of **a single signed request**, while business idempotency prevents duplicate side effects; both must use **verified tenant/client** namespaces per policy. Key rotation and revocation require clear ownership and versioning so neither stale caches nor forged proxy headers can bypass them.

**Core lesson:** A request can have a **valid MAC yet invalid tenant binding**, or **valid authentication yet invalid authorization**. Designing and testing each layer independently is what catches cross-tenant vulnerabilities before production.

**References:**

- [RFC 2104 — HMAC: Keyed-Hashing for Message Authentication](https://www.rfc-editor.org/rfc/rfc2104): foundations of HMAC with a shared secret.
- [RFC 4231 — Test Vectors for HMAC-SHA-224/256/384/512](https://www.rfc-editor.org/rfc/rfc4231): known-answer vectors for the algorithm.
- [RFC 3986 — Uniform Resource Identifier (URI): Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): URI canonicalization and percent-encoding.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP methods, fields, and authentication/authorization semantics.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): framing and intermediary behavior.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): pseudo-headers and gateway protocol mapping.
- [RFC 9421 — HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421): separate HTTP signing standard; `hmac-tenant-bound-v1` in this lesson is a **distinct illustrative protocol**.
- [RFC 4648 — Base-N Encodings](https://www.rfc-editor.org/rfc/rfc4648): Base64URL, canonical pad bits, and no-padding contracts.
- [RFC 5869 — HMAC-based Extract-and-Expand Key Derivation Function (HKDF)](https://www.rfc-editor.org/rfc/rfc5869): requires domain separation and review when an architecture uses a KDF.
- [NIST SP 800-57 Part 1 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): lifecycle, protection, and key management.
- [OWASP API Security Top 10](https://owasp.org/API-Security/): Broken Object Level Authorization and API authorization risks.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): deny by default, resource-level policy, least privilege.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): protecting, provisioning, rotating, and auditing secrets.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): log injection, forensic logging, and avoiding credential leaks.
- [PostgreSQL — Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html): RLS, table owners/`BYPASSRLS`, and `FORCE ROW LEVEL SECURITY`.
- [Java SE 17 — Mac](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/Mac.html): JCA `HmacSHA256`, `init`, and `doFinal`.
- [Java SE 17 — MessageDigest](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/MessageDigest.html): SHA-256 and `isEqual` binary tag comparison.
- [Java SE 17 — SecureRandom](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/SecureRandom.html): random secrets/nonces.
- [Java SE 17 — Base64](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Base64.html): URL-safe encoding/decoding.
- [Java SE 17 — Clock](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/Clock.html): injected UTC/fixed clocks for testing.
- [Java SE 17 — ConcurrentHashMap](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): atomic `compute` within one JVM, not a replacement for a distributed nonce store.
- [Redis — SET command](https://redis.io/docs/latest/commands/set/): `NX`/`EX`/`PX` for implementing atomic nonce reservations.

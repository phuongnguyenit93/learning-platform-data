# Preventing Tenant Confusion

## 1. What Is Tenant Confusion and Why Is a Valid HMAC Still Not Enough?

In a **multi-tenant** API system, shared infrastructure serves multiple independent organizations or data spaces such as `tenant-acme` and `tenant-beta`. Each tenant may have multiple clients/service accounts, multiple HMAC credentials, and its own set of resources. HTTP request authentication using **HMAC with a shared secret** must accurately determine **which tenant the request belongs to**, **who is calling**, and **which resources the caller is permitted to touch**.

**Tenant confusion** occurs when a component trusts or uses the **wrong tenant context**, for example:

- The gateway routes a request to tenant A, while the backend interprets it as belonging to tenant B.
- Credential lookup uses a `KeyId` shared across two tenants and pulls the wrong secret or owner.
- The HMAC verifier constructs a principal from `X-Tenant-Id` **before** verifying the MAC.
- A tenant A client's HMAC is **valid**, yet the request body targets an `accountId` belonging to tenant B and the business handler never checks ownership.
- Nonces, idempotency, caches, database queries, or object storage lack tenant scope, leaking data or causing cross-tenant side effects.
- Restoring an old backup imports tenant A's HMAC secret into credential B because their local KeyIds collide.

A proper flow must pass through **two distinct gates**:

```text
Internet caller                            Server trust boundary

Request header:
  X-Tenant-Id: tenant-acme     ────────>  ClaimedTenant (UNTRUSTED)
  X-Client-Id: billing-svc     ────────>  ClaimedClient (UNTRUSTED)
  X-Key-Id: key-2026-b        ────────>  ClaimedKey (UNTRUSTED)

                                   Lookup exact credential tuple:
                                   (prod, tenant-acme, billing-svc, key-2026-b)
                                           |
                                   check trusted owner + state
                                   check HMAC bound to tenant/path/body
                                   timestamp + atomic nonce
                                           |
                                   VerifiedPrincipal(tenant-acme, billing-svc)
                                           |
                                   Authorize action + resource owner
                                   does accountId belong to tenant-acme?
                                           |
                                   Tx/row isolation + idempotency
```

A valid HMAC confirms only that the caller holds the secret for the **selected credential** and the request was not modified **within the signed byte range**. HMAC **does not** by itself assert that an account in the JSON body belongs to the caller's tenant or that the caller may create an invoice on that account. Hence **authentication** and **authorization** must be implemented and tested separately.

The **Preventing tenant confusion** lesson belongs to the **Multi-tenant** chapter of module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`. The module covers authenticating HTTP requests via HMAC with canonical method/URI/headers/body, preventing replay via timestamps/nonces, managing key rotation, testing gateways/proxies, and separating authentication from authorization. This lesson focuses on tenant context across trust boundaries, not merely slapping on an `X-Tenant-Id` header.

After this lesson, you will be able to:

- Distinguish **claimed tenant**, **verified credential tenant**, **route tenant**, and **resource-owning tenant**.
- Bind tenant ID, client ID, and key ID into the canonical request under a strict byte-level contract.
- Design credential lookups by `(environment, tenantId, clientId, keyId)`; prevent global shared secrets, cache collisions, and key confusion.
- Verify **consistency across path tenant, signed header tenant, trusted credential owner, and resource ownership**.
- Use tenant-scoped repository/DB queries, transactional authorization, and row-level security (RLS) as defense in depth.
- Keep anti-replay, idempotency, quotas, logs, caches, and background jobs in exact namespaces across gateways and failovers.
- Implement the Java 17 example, golden HMAC test vectors, and a tenant-isolation test matrix.

**Design invariant:** No component may promote a caller-supplied tenant ID into a **trusted tenant context** before credential verification; and a principal authenticated for tenant A **must never access tenant B's resources** without **explicit, controlled, and tested** cross-tenant delegation.

## 2. Four Distinct Tenant Contexts That Are Easily Confused

### 2.1. Never Overload One `tenantId` Variable for Every Source

| Context Source | Example | Initial Trust Level | How to Handle |
| --- | --- | --- | --- |
| **Claimed tenant** | `X-Tenant-Id: tenant-acme` | Caller-asserted | Validate syntax, sign in HMAC, never trust as principal |
| **Route tenant** | `/v1/tenants/tenant-acme/invoices` | Sent in caller URL; routing may rewrite | Canonical signed path and match against claimed tenant |
| **Credential owner tenant** | Record `ownerTenant=tenant-acme` | From **trusted credential store** if integrity holds | Exact lookup, check HMAC and state, then mint verified principal |
| **Resource tenant** | Account `acct-a7` owned by `tenant-acme` in DB | From **trusted resource ownership data**, not caller JSON | Enforce tenant scope and authz inside business transaction |

Dangerous example:

```java
// WRONG: HMAC verifier has not run yet, yet security context is already set.
TenantContext.set(request.getHeader("X-Tenant-Id"));
invoiceRepository.findById(body.accountId());
```

When tenant data selects a schema/database or bypasses filters before verification, an attacker can steer requests into another tenant's data. Even after HMAC, if the repository query omits tenant scoping, **resource ownership** remains unchecked.

A sound design uses distinct types:

```text
ClaimedTenantId("tenant-acme")      // untrusted selector
RouteTenantId("tenant-acme")        // signed routing component
VerifiedTenantId("tenant-acme")     // output of HMAC authn
ResourceOwnerTenantId("tenant-acme")// trusted storage ownership
```

In Java, separate records/types prevent business APIs from **accepting** a raw claimed tenant directly as verified context.

### 2.2. Tenant and Client Are Not Necessarily Synonymous

One tenant can have multiple service accounts:

```text
tenant-acme:
  billing-svc  / key-2026-b -> secret A1
  reports-svc  / key-2026-b -> secret A2

tenant-beta:
  billing-svc  / key-2026-b -> secret B1
```

The strings `billing-svc` and `key-2026-b` can legitimately repeat across tenants. Tenant is the **data/policy scope**; client is the **calling principal**; KeyId is the **credential-version selector**. Never treat `clientId` or `keyId` as a tenant ID unless the schema guarantees that relationship and enforces ownership checks.

### 2.3. Tenant Can Appear in Multiple HTTP Locations: Lock Down One Contract

Real APIs may identify the tenant via:

- Path: `/v1/tenants/tenant-acme/...`.
- Header: `X-Tenant-Id: tenant-acme`.
- Subdomain/host: `tenant-acme.api.example.test`.
- Client credential owner in the secret manager.
- JWT claims from a **different protocol** (not this HMAC scheme).
- Resource ID → owner lookup in the database.

Do not automatically accept all of them as "sources of truth" and pick whichever arrives first. If an endpoint places the tenant in both path and header, **enforce strict consistency**: both values must match per grammar; never silently pick the path when the header disagrees or ignore the header when the MAC fails.

In this lesson, the tenant appears **in the path and signed `X-Tenant-Id`**, the credential owner is stored server-side, and resource ownership is queried in the business layer. All four are reconciled across their exact trust boundaries.

### 2.4. Host/Subdomain Tenants Need an Extra Trust Layer

When a system uses `tenant-acme.api.example.test` to select the tenant, **`Host`/`:authority` is normally a client-sent component**, even if the server/gateway routes on it. Never treat the raw host string itself as proof of tenant identity.

Establish the trusted external authority from ingress/TLS/route configuration, canonicalize consistently across HTTP/1.1 and HTTP/2/3, and defend against Host-header poisoning, proxy rewrites, and Internet-supplied `X-Forwarded-Host`. If `Host` is a signed component, the verifier must use the exact authority signed by the client **at the boundary**, not the backend's internal hostname.

## 3. Threat Model: Where Can Tenant Confusion Happen?

### 3.1. Actors and Attack Paths

A caller controls method, path, query, public headers, and body. Once holding **tenant A's HMAC secret**, a caller can craft completely valid HMAC requests for tenant A whose **body intentionally references tenant B's resources**. Without tenant B's secret, a normal caller cannot produce a valid HMAC for B when credential isolation and owner binding hold.

An attacker may try:

1. Modifying `X-Tenant-Id` while keeping A's signature.
2. Changing the tenant in the path and relying on proxy rewrites so gateway and backend pick differently.
3. Sending duplicate `X-Tenant-Id` or `X-Client-Id` headers so layers read first vs last differently.
4. Guessing a local KeyId colliding between A and B with the same client name, exploiting unscoped lookup.
5. Sending a body `accountId` belonging to B inside a freshly signed request from A.
6. Injecting a fake `X-Verified-Tenant` header to make the backend skip HMAC.
7. Using the same idempotency key to retrieve another tenant's cached response.
8. Claiming a new KeyId or fresh nonce to bypass quotas or replay transactions.
9. Exploiting stale caches, backup restores, or regional failovers to "resurrect" invalid mappings/keys.

### 3.2. Matrix of Mistakes and Consequences

| Where It Occurs | Mistake | Consequence |
| --- | --- | --- |
| Gateway | Picking tenant from `X-Tenant-Id` before MAC | Can misroute authn/storage |
| Authn | Looking up secret solely by `KeyId` | HMAC/key-owner confusion across tenants |
| Authn | Trusting self-asserted `tenantId` as principal | Wrong-tenant authentication |
| Canonicalization | Omitting business-relevant tenant or host/path from signature | Tampering / misrouting |
| Credential DB | One global shared secret across all tenants | Holding A's secret allows forging B |
| Resource layer | `findByAccountId(id)` without tenant scope | Reading/modifying another tenant's account |
| DB pool | Reusing session holding prior request's RLS tenant setting | Cross-request context leak |
| Caches | Keyed solely by `invoiceId` or `keyId` | Serving another tenant's data or secret |
| Queues/background jobs | Job payload asserts tenant without trusted context | Worker acts on wrong owner |
| Nonce store | Namespaced solely by `nonce` or `keyId` | Cross-tenant false replays or cross-key bypass |
| Idempotency | Scoped solely by idempotency key | Cached result leak / double charge |
| Authorization | `isAuthenticated()` without checking resource owner | Horizontal privilege escalation |
| Metrics/logging | Labeling by unverified claimed tenant | Spoofing, high cardinality, sensitive info leak |
| Backup/DR | Restoring A's snapshot into B's mapping | Credential corruption / resurrected revoked key |

### 3.3. Three Defense Layers Must Work Together

```mermaid
flowchart TD
    A["Internet request: tenant/client/key + method/URI/body"] --> B["L1: HTTP ingress validate, reject duplicate, trusted authority"]
    B --> C["L2: Exact scoped credential lookup + HMAC over tenant/path/body"]
    C --> D{"HMAC + key status + timestamp + nonce valid?"}
    D -- "No" --> X["Reject - no business effect"]
    D -- "Yes" --> E["VerifiedTenant + VerifiedClient"]
    E --> F["L3: Business authorization + scoped resource query/transaction"]
    F --> G{"Resource belongs to tenant and action allowed?"}
    G -- "No" --> Y["Deny - no business effect"]
    G -- "Yes" --> H["Scoped idempotency + transaction + audit"]
```

Layer L1 checks only **HTTP syntax and interpretation**; it proves no identity. Layer L2 verifies **client/tenant credentials** without deciding resource ownership. Layer L3 enforces **authorization and data isolation**. No layer can substitute for another.

### 3.4. The "Confused Deputy" Vulnerability

A backend holding DB privileges across all tenants becomes a **confused deputy** if it lets caller-supplied `tenantId` parameters perform actions beyond the caller's permissions. Even with a valid HMAC for tenant A, the backend must never use an elevated DB service role to update B's row simply because the body contains `tenantId=tenant-beta`.

Good design turns the verified tenant into an **unrelaxable security constraint** across all queries and tasks, coupled with resource-ownership checks. If a **cross-tenant admin operation** is permitted, it requires explicit authorization, audited delegation, dedicated scopes, and a separate route/protocol—never let a normal endpoint elevate to admin via `X-Admin: true`.

## 4. Tenant-Aware Credential Model

### 4.1. Identifying Credentials with a Full Namespace

A sound composite key:

```text
CredentialIdentity =
  (environment, tenantId, clientId, keyId)

prod / tenant-acme / billing-svc / key-2026-b -> secret A
prod / tenant-beta / billing-svc / key-2026-b -> secret B
```

`KeyId` can be a local ID colliding textually between two tenants. That is **safe** when the system intentionally adopts a composite namespace. If a product issues **globally opaque KeyIds**, direct global lookup is possible, yet the record must still **reconcile owner tenant and environment**—never infer principal from caller-supplied IDs.

**Never fetch** secrets via `credentialCache[keyId]` in a local-ID system. Caches, database indexes, secret manager references, rotation/revocation, and audits must all enforce the **full namespace**, not just the gateway.

### 4.2. Illustrative Data Schema

```sql
-- Conceptual portable SQL; adapt identity constraints,
-- role grants, and transaction isolation to your DB engine.
CREATE TABLE tenant_clients (
    environment VARCHAR(32) NOT NULL,
    tenant_id   VARCHAR(64) NOT NULL,
    client_id   VARCHAR(64) NOT NULL,
    status      VARCHAR(20) NOT NULL,
    PRIMARY KEY (environment, tenant_id, client_id)
);

CREATE TABLE tenant_credentials (
    environment   VARCHAR(32)  NOT NULL,
    tenant_id     VARCHAR(64)  NOT NULL,
    client_id     VARCHAR(64)  NOT NULL,
    key_id        VARCHAR(64)  NOT NULL,
    owner_tenant  VARCHAR(64)  NOT NULL,
    owner_client  VARCHAR(64)  NOT NULL,
    secret_ref    VARCHAR(512) NOT NULL,
    algorithm     VARCHAR(32)  NOT NULL,
    key_state     VARCHAR(20)  NOT NULL,
    not_before    BIGINT       NOT NULL,
    expires_at    BIGINT       NOT NULL,
    PRIMARY KEY (environment, tenant_id, client_id, key_id),
    FOREIGN KEY (environment, tenant_id, client_id)
      REFERENCES tenant_clients(environment, tenant_id, client_id),
    CHECK (owner_tenant = tenant_id),
    CHECK (owner_client = client_id),
    CHECK (expires_at > not_before)
);
```

Duplicate local key pairs are valid only when owner fields differ. DB unique/foreign constraints prevent import mistakes, yet **do not replace verifier checks**. Production must also protect secret storage, grants, concurrent rotation, key revocation/expiry, and cache consistency.

### 4.3. Right Query vs Wrong Query

```sql
-- WRONG: missing tenant and client scope
SELECT * FROM tenant_credentials WHERE key_id = :kid;

-- RIGHT for local KeyId:
SELECT * FROM tenant_credentials
WHERE environment = :trusted_env
  AND tenant_id = :claimed_tenant
  AND client_id = :claimed_client
  AND key_id = :claimed_key;
```

`claimed_tenant`/`claimed_client` are strictly selectors; they are **not yet** verified identity. After lookup, check record ownership, state/expiry/algorithm, HMAC, and timestamp/nonce before minting a principal.

If lookup finds no record, **never try** another key ID, another tenant, a default client, a global fallback secret, or every secret in KMS. Doing so masks misconfigurations, widens the DoS surface, and breaks signature-to-owner binding.

### 4.4. Secret Material Must Be Independent Across Tenants

Wrong example:

```text
prod / tenant-acme / billing-svc / key-b -> sharedSecret S
prod / tenant-beta / billing-svc / key-b -> sharedSecret S
```

Even when `x-tenant-id` is HMAC-signed, anyone knowing `S` can compute a **new** HMAC with `x-tenant-id:tenant-beta` and impersonate tenant B if the server uses `S` for B as well.

Therefore, key material must be generated **independently** via CSPRNG and scoped by tenant/client/purpose/environment per the threat model. A fixture uses 32 raw bytes for HMAC-SHA256, yet production must never reuse fixture values.

### 4.5. Key Rotation, Revocation, and DR Require Tenant Ownership

Rotation can create `tenant-acme/billing-svc/key-2026-c` while B remains untouched. Revoking A **must never** revoke tenant-beta's key simply because their KeyIds match. All update queries and cache invalidations must include the full namespace, check affected row counts, and propagate across all verifiers.

Encrypted backups must bind environment, owner tenant, client, key ID, secret version, and KMS metadata via manifest/AAD/approvals. An older `ACTIVE` snapshot of A must never resurrect a currently `REVOKED` credential upon restore.

## 5. Canonical HMAC Rules Protecting Tenant Context

### 5.1. Sign Both Route Tenant and Header Tenant

An illustrative contract `HTTP-HMAC-TENANT-V1` requires:

```http
POST /v1/tenants/tenant-acme/invoices?mode=create HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Tenant-Id: tenant-acme
X-Client-Id: billing-svc
X-Key-Id: key-2026-b
X-Timestamp: 1790000020
X-Nonce: QEFCQ0RFRkdISUpLTE1OTw
X-Idempotency-Key: invoice-902
X-Signature: JuYwzjwrwoBrxwXuso-5Rivu2Gop9nZWc0nMhheSD1M

{"invoiceId":"inv-902","accountId":"acct-a7","amount":125000}
```

Signed fields: method `POST`, raw path `/v1/tenants/tenant-acme/invoices`, raw query `mode=create`, trusted external authority, content type, tenant ID, client ID, key ID, timestamp, nonce, idempotency key, and SHA-256 of the **exact JSON body bytes**. `X-Signature` carries the output and **is excluded from the HMAC input**.

Rules for the illustrative V1 contract:

1. **Exactly one** occurrence of each signed header, including `X-Signature`; HTTP ingress rejects duplicates **case-insensitively before coalescing**.
2. Header names are canonical ASCII lowercase, yet **values are case-sensitive**. Tenant IDs accept only `[a-z0-9-]{1,64}` and client/key IDs accept `[A-Za-z0-9._-]{1,64}`.
3. `X-Tenant-Id` must match the tenant in the **signed raw path** per exact path grammar; never percent-decode inconsistently across layers or allow `..`, Unicode lookalikes, encoded slashes, or trailing slashes.
4. The server obtains environment and trusted authority from **trusted ingress/configuration**—never from a caller-sent `X-Forwarded-Host`.
5. Timestamp is canonical epoch seconds; 16-byte nonce encodes to 22 unpadded Base64URL chars; 32-byte raw HMAC-SHA256 tag encodes to 43 unpadded Base64URL chars.
6. Body digest is SHA-256 over exact bytes; never parse and re-serialize JSON when computing the MAC.
7. Look up one credential by `(environment, tenantId, clientId, keyId)` and check trusted owner + status + algorithm + validity before verifying the tag.
8. HMAC completes only after signed timestamp freshness and an atomic nonce claim under verified tenant/client; business authorization **remains independent**.
9. Domain prefix `HTTP-HMAC-TENANT-V1` prevents cross-protocol tag confusion; changing the signing contract requires a new version and golden tests.
10. V1 covers only **one illustrative endpoint**; production must also specify path/query percent-encoding, HTTP/1.1/2/3, body encodings, methods, and gateway rewrites.

### 5.2. Checking Tenant Consistency in the Request

```text
rawPathTenant = tenant-acme        // from signed route
signedHeaderTenant = tenant-acme   // from X-Tenant-Id
credentialOwnerTenant = tenant-acme// from trusted credential record

Mandatory conditions:
  rawPathTenant == signedHeaderTenant
  signedHeaderTenant == credentialOwnerTenant
```

Only once all three agree and the HMAC passes does the server create **`VerifiedTenant`**. Meanwhile, `accountId` in the body must be looked up by tenant in the database; never assume it belongs to that tenant simply because the body is HMAC-protected.

**Key distinction:** Signing the request protects the **integrity** of `accountId`; if tenant A intentionally signs an `accountId` belonging to tenant B, that is still a validly authenticated request from A that must be **denied by authorization**.

### 5.3. Never Pick a Tenant via Implicit Precedence Order

Wrong pseudocode:

```text
tenant = header.X-Tenant-Id ??
         pathTenant ??
         hostSubdomain ??
         defaultTenant;

key = credentialStore.findByKeyId(X-Key-Id)
verifiedPrincipal = tenant;
```

When sources disagree, the protocol must **reject the mismatch**, not "prefer header over path" at the gateway and "prefer path over header" at the backend. Any endpoint legitimately supporting cross-tenant admin delegation needs signed delegated tenant context, trusted admin policy, and dedicated auditing—not `??` fallbacks.

## 6. Golden HMAC Vectors: Tenants A/B and Authorization-Denied Request

The fixtures are computed via SHA-256 and HMAC-SHA256 over **exact bytes** independently of the Java classes below. They demonstrate three cases:

- **A:** `tenant-acme`, client `billing-svc`, key `key-2026-b`, body containing `accountId=acct-a7`.
- **B:** `tenant-beta`, **identical local client ID and key ID** yet a **different** secret, body containing `accountId=acct-b7`.
- **C:** `tenant-acme` using valid secret A to sign a **body referencing `tenant-beta`'s `acct-b7`**. HMAC **passes**, yet business logic must **deny**.

### 6.1. Canonical Request for A

The HMAC input consists of **13 UTF-8 lines** joined by LF `0x0A`, **with no trailing LF**:

```text
HTTP-HMAC-TENANT-V1
POST
/v1/tenants/tenant-acme/invoices
mode=create
authority:api.example.test
content-type:application/json
x-tenant-id:tenant-acme
x-client-id:billing-svc
x-key-id:key-2026-b
x-timestamp:1790000020
x-nonce:QEFCQ0RFRkdISUpLTE1OTw
x-idempotency-key:invoice-902
0912285bb86bb4daab4163e3746ea8ca140d6e49ed6aca03efb883fea3160009
```

Exact JSON body of A (no trailing LF):

```json
{"invoiceId":"inv-902","accountId":"acct-a7","amount":125000}
```

- Body: **61 UTF-8 bytes**.
- SHA-256(body), lowercase hex: `0912285bb86bb4daab4163e3746ea8ca140d6e49ed6aca03efb883fea3160009`.
- Canonical request of A: **343 UTF-8 bytes**, 13 lines.
- Raw 16-byte nonce `40..4f` → Base64URL `QEFCQ0RFRkdISUpLTE1OTw`.

### 6.2. Three Independent Test Vectors

Secrets A and B **are public strictly for testing**:

```text
secret A, bytes 00..1f:
000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f

secret B, bytes 20..3f:
202122232425262728292a2b2c2d2e2f303132333435363738393a3b3c3d3e3f

body B/C (61 UTF-8 bytes):
{"invoiceId":"inv-902","accountId":"acct-b7","amount":125000}

SHA-256(body B/C):
b005b80dfde9e965ebcec5b5580eeeb34cc50a105c0ecf3f05f974f4fa930007
```

| Vector | Signed Tenant/Path | Secret | Canonical Length | Raw HMAC-SHA256 Hex | Tag Base64URL No Padding |
| --- | --- | --- | --- | --- | --- |
| **A** | `tenant-acme`, account `acct-a7` | `00..1f` | 343 bytes | `26e630ce3c2bc2806bc705eeb28fb9462beed86a29f676567349cc8617920f53` | `JuYwzjwrwoBrxwXuso-5Rivu2Gop9nZWc0nMhheSD1M` |
| **B** | `tenant-beta`, account `acct-b7` | `20..3f` | 343 bytes | `bd5f91fb24aa603da08e96fb6ede2b6fb158947e362c39c366d0d4596c3f331b` | `vV-R-ySqYD2gjpb7bt4rb7FYlH42LDnDZtDUWWw_Mxs` |
| **C** | `tenant-acme`, account `acct-b7` | `00..1f` | 343 bytes | `e19ec778b4d2e2d1d4b710013a8e8dd479b4da99502b99c0815e7d844f9161ed` | `4Z7HeLTS4tHUtxABOo6N1Hm02plQK5nAgV59hE-RYe0` |

To build B, replace `tenant-acme` with `tenant-beta` **in both the path and tenant header**, change body `acct-a7` to `acct-b7`, and sign with secret B. To build C, **keep `tenant-acme` + secret A**, change only the body to `acct-b7`, and recompute body SHA-256 and HMAC. A/B/C share the same canonical length because the fixture tenant names and account IDs have equal lengths.

**Key takeaway for C:** A can produce a valid signature for a body proposing B's account; the verifier **must not** reject C as "bad HMAC." C's HMAC is valid, and **business authorization** must block creating an invoice on `acct-b7` because its DB owner is `tenant-beta`.

### 6.3. Never Use Fixture Nonces/Timestamps on Live Systems

The vectors share signed timestamp `1790000020` and nonce `QEFCQ0RFRkdISUpLTE1OTw` solely for isolated crypto verification. In practice:

- **Every attempt** generates a fresh CSPRNG nonce and valid current timestamp.
- Replay namespace is keyed by `(environment, verifiedTenant, verifiedClient, rawNonce)`.
- A and C share the same verified tenant/client and **cannot** claim the same nonce; to test authorization denial on C after A, use an **independent nonce store in unit tests** or pick a fresh nonce and re-sign C.
- A and B can share raw nonce bytes across their **separate** tenant namespaces under the illustrative policy.
- Fixture clock `Clock.fixed(1790000000)` accepts `1790000020` (+20s) under a 30s future tolerance; never treat fixed timestamps as live-valid on other dates.

### 6.4. Why Include Vector C?

Testing only "valid/invalid" HMAC makes it easy to assume cryptographic verification equals resource access permission. Vector C proves the opposite:

```text
MAC(C) == expected MAC computed with secret A       -> authentication PASS
VerifiedPrincipal(tenant-acme,billing-svc)           -> identity correct
ResourceOwner("acct-b7") == tenant-beta               -> authorization FAIL
Business side effects for C                          -> ZERO
```

That is the central lesson of **"Preventing tenant confusion"**: **right caller does not mean right resource**.

## 7. Java 17: Verifying HMAC and Creating `VerifiedTenant` from Trusted Records

### 7.1. Scope of the Example

Class `TenantHmacV1` is a **lab verifier** for endpoint `POST /v1/tenants/{tenant}/invoices?mode=create`. Inputs have been converted by an HTTP adapter into semantic fields **after** enforcing:

- Header names are case-insensitive while values are not lowercased.
- Duplicate signed headers, `X-Signature`, invalid whitespace, CRLF/`obs-fold`, or ambiguous HTTP framing are rejected **before** occurrence details are lost.
- Raw path/query and external authority from the trust boundary match what the client signed; never rely on self-asserted forwarded headers as truth.
- Body bytes are read **once** and preserved identically for both digest calculation and business parsing/execution.

It is not a full HTTP parser, secret manager adapter, KMS SDK, or gateway integration. This layer accepts only requests already vetted by an ingress adapter. Key security checks live inside the verifier rather than pushing `tenantId` from a header into a `ThreadLocal` and treating it as authenticated.

### 7.2. Class `TenantHmacV1`

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Optional;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class TenantHmacV1 {
    private static final String DOMAIN =
        "HTTP-HMAC-TENANT-V1";
    private static final String HMAC = "HmacSHA256";
    private static final long PAST_TOLERANCE = 300L;
    private static final long FUTURE_TOLERANCE = 30L;
    private static final long NONCE_MARGIN = 60L;

    public enum KeyState {
        PREPARED, ACTIVE, VERIFY_ONLY, REVOKED
    }

    // HTTP adapter already rejected duplicate headers and preserved
    // exact bytes for method/URI/body and trusted authority.
    public record SignedRequest(
        String method,
        String rawPath,
        String rawQuery,
        String trustedExternalAuthority,
        String contentType,
        String claimedTenantId,
        String claimedClientId,
        String claimedKeyId,
        String timestampSeconds,
        String nonceB64url,
        String idempotencyKey,
        byte[] exactBodyBytes
    ) {
        public SignedRequest {
            if (exactBodyBytes == null) {
                throw new IllegalArgumentException(
                    "Body bytes required");
            }
            exactBodyBytes = exactBodyBytes.clone();
        }
        @Override
        public byte[] exactBodyBytes() {
            return exactBodyBytes.clone();
        }
    }

    // Constructed solely from trusted server-side credential store.
    public record Credential(
        String ownerTenantId,
        String ownerClientId,
        String keyId,
        KeyState state,
        String algorithm,
        boolean tenantEnabled,
        boolean clientEnabled,
        long notBeforeEpoch,
        long expiresAtEpoch,
        byte[] rawSecret
    ) {
        public Credential {
            if (rawSecret == null) {
                throw new IllegalArgumentException(
                    "No stored secret");
            }
            rawSecret = rawSecret.clone();
        }
        @Override
        public byte[] rawSecret() {
            return rawSecret.clone();
        }
        @Override
        public String toString() {
            return "Credential[redacted]";
        }
    }

    // Output created ONLY after HMAC + time + replay.
    // Environment comes from trusted routing/config, never caller.
    public record VerifiedPrincipal(
        String environment,
        String tenantId,
        String clientId,
        String verifiedKeyId
    ) {}

    public interface CredentialStore {
        Optional<Credential> find(
            String trustedEnvironment,
            String claimedTenantId,
            String claimedClientId,
            String claimedKeyId);
    }

    public interface NonceStore {
        // Atomic shared insert-if-absent + TTL. On outage
        // or unknown outcome: throw / fail closed.
        boolean claim(
            String trustedEnvironment,
            String verifiedTenantId,
            String verifiedClientId,
            byte[] rawNonce,
            long expiresAtEpochSeconds);
    }

    private TenantHmacV1() {}

    private static void validate(SignedRequest r) {
        if (r == null
                || r.claimedTenantId() == null
                || !r.claimedTenantId().matches("[a-z0-9-]{1,64}")
                || r.claimedClientId() == null
                || !r.claimedClientId().matches(
                    "[A-Za-z0-9._-]{1,64}")
                || r.claimedKeyId() == null
                || !r.claimedKeyId().matches(
                    "[A-Za-z0-9._-]{1,64}")
                || !"POST".equals(r.method())
                || !("/v1/tenants/" + r.claimedTenantId()
                    + "/invoices").equals(r.rawPath())
                || !"mode=create".equals(r.rawQuery())
                || !"api.example.test".equals(
                    r.trustedExternalAuthority())
                || !"application/json".equals(r.contentType())
                || r.exactBodyBytes().length > 1_048_576
                || r.idempotencyKey() == null
                || !r.idempotencyKey().matches(
                    "[A-Za-z0-9._-]{8,64}")
                || r.timestampSeconds() == null
                || !r.timestampSeconds().matches(
                    "[1-9][0-9]{0,18}")) {
            throw new IllegalArgumentException(
                "Malformed tenant route or signed request");
        }
        try {
            Long.parseLong(r.timestampSeconds());
        } catch (NumberFormatException overflow) {
            throw new IllegalArgumentException(
                "Invalid timestamp range", overflow);
        }
        strictBase64url(
            r.nonceB64url(), 22, 16, "nonce");
    }

    public static byte[] strictBase64url(
            String encoded, int textLength,
            int rawLength, String field) {
        if (encoded == null || encoded.length() != textLength
                || !encoded.matches("[A-Za-z0-9_-]+")) {
            throw new IllegalArgumentException(
                "Invalid " + field + " encoding");
        }
        final byte[] raw;
        try {
            raw = Base64.getUrlDecoder().decode(encoded);
        } catch (IllegalArgumentException badEncoding) {
            throw new IllegalArgumentException(
                "Malformed " + field, badEncoding);
        }
        String reencoded = Base64.getUrlEncoder()
            .withoutPadding().encodeToString(raw);
        if (raw.length != rawLength
                || !reencoded.equals(encoded)) {
            throw new IllegalArgumentException(
                "Noncanonical " + field);
        }
        return raw;
    }

    private static String bodyHash(SignedRequest request)
            throws GeneralSecurityException {
        byte[] digest = MessageDigest
            .getInstance("SHA-256")
            .digest(request.exactBodyBytes());
        return HexFormat.of().formatHex(digest);
    }

    public static byte[] canonicalBytes(SignedRequest r)
            throws GeneralSecurityException {
        validate(r);
        String data = String.join("\n",
            DOMAIN,
            r.method(),
            r.rawPath(),
            r.rawQuery(),
            "authority:" + r.trustedExternalAuthority(),
            "content-type:" + r.contentType(),
            "x-tenant-id:" + r.claimedTenantId(),
            "x-client-id:" + r.claimedClientId(),
            "x-key-id:" + r.claimedKeyId(),
            "x-timestamp:" + r.timestampSeconds(),
            "x-nonce:" + r.nonceB64url(),
            "x-idempotency-key:" + r.idempotencyKey(),
            bodyHash(r)
        );
        return data.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] calculateMac(
            byte[] secret, byte[] input)
            throws GeneralSecurityException {
        if (secret == null || secret.length < 32) {
            throw new IllegalStateException(
                "Missing/weak stored HMAC secret");
        }
        Mac mac = Mac.getInstance(HMAC);
        mac.init(new SecretKeySpec(secret, HMAC));
        return mac.doFinal(input);
    }

    // Lab use only. Production clients must use a secret
    // provisioned for the right tenant and a fresh CSPRNG nonce.
    public static String signForTest(
            SignedRequest request, byte[] secret)
            throws GeneralSecurityException {
        byte[] tag = calculateMac(secret, canonicalBytes(request));
        return Base64.getUrlEncoder()
            .withoutPadding().encodeToString(tag);
    }

    public static Optional<VerifiedPrincipal> verify(
            SignedRequest request,
            String signatureB64url,
            String trustedEnvironment,
            CredentialStore credentials,
            NonceStore nonces,
            Clock trustedClock
    ) throws GeneralSecurityException {
        // Tenant/client/key are STILL UNTRUSTED before MAC.
        byte[] input = canonicalBytes(request);
        byte[] supplied = strictBase64url(
            signatureB64url, 43, 32, "signature");

        // Never look up solely by KeyId.
        Optional<Credential> record = credentials.find(
            trustedEnvironment,
            request.claimedTenantId(),
            request.claimedClientId(),
            request.claimedKeyId());
        if (record.isEmpty()) return Optional.empty();

        Credential c = record.get();
        long now = trustedClock.instant().getEpochSecond();

        // VERIFY_ONLY still validates during bounded overlap;
        // must never be used for compromised/revoked credentials.
        boolean allowedKeyState =
            c.state() == KeyState.ACTIVE
            || c.state() == KeyState.VERIFY_ONLY;

        if (!allowedKeyState
                || !c.tenantEnabled() || !c.clientEnabled()
                || !request.claimedTenantId().equals(
                    c.ownerTenantId())
                || !request.claimedClientId().equals(
                    c.ownerClientId())
                || !request.claimedKeyId().equals(c.keyId())
                || !HMAC.equals(c.algorithm())
                || now < c.notBeforeEpoch()
                || now >= c.expiresAtEpoch()) {
            return Optional.empty();
        }

        byte[] expected = calculateMac(
            c.rawSecret(), input);
        if (!MessageDigest.isEqual(expected, supplied)) {
            return Optional.empty();
        }

        long signedTs = Long.parseLong(
            request.timestampSeconds());
        final long minTime, maxTime, nonceExpiry;
        try {
            minTime = Math.subtractExact(now, PAST_TOLERANCE);
            maxTime = Math.addExact(now, FUTURE_TOLERANCE);
            nonceExpiry = Math.addExact(
                signedTs, PAST_TOLERANCE + NONCE_MARGIN);
        } catch (ArithmeticException overflow) {
            throw new IllegalStateException(
                "Unsafe server clock arithmetic", overflow);
        }
        if (signedTs < minTime || signedTs > maxTime) {
            return Optional.empty();
        }

        byte[] rawNonce = strictBase64url(
            request.nonceB64url(), 22, 16, "nonce");
        // Scoped by VERIFIED tenant/client, not keyId.
        // Store must be shared/atomic across gateways/regions.
        if (!nonces.claim(
                trustedEnvironment, c.ownerTenantId(),
                c.ownerClientId(), rawNonce, nonceExpiry)) {
            return Optional.empty();
        }

        // Authentication only; business authorization runs next.
        return Optional.of(new VerifiedPrincipal(
            trustedEnvironment, c.ownerTenantId(),
            c.ownerClientId(), c.keyId()));
    }
}
```

### 7.3. Analyzing the Processing Order in the Verifier

1. **Validate before lookup:** field grammar, route/header tenant consistency, and canonical Base64URL. Blocks path/header ambiguity, malformed requests, and lookup floods.
2. **4-field lookup:** `(trustedEnvironment, claimedTenantId, claimedClientId, claimedKeyId)`. These are caller selectors, not yet verified identity.
3. **Check owner in trusted record:** `ownerTenantId`/`ownerClientId` must match selectors; record must be `ACTIVE`/`VERIFY_ONLY`, tenant/client enabled, and algorithm exact.
4. **MAC-bind tenant:** path, `x-tenant-id`, client ID, key ID, and body digest are all signed. Changing tenant/path/body post-signing makes the MAC fail (barring negligible MAC collision odds).
5. **Compare raw tag bytes:** `MessageDigest.isEqual` avoids text Base64 comparisons, though it does not make the entire pipeline constant-time. Reject truncated tags or alternate alphabets.
6. **Timestamp and nonce:** use trusted clock, signed timestamp/nonce, claim nonce **after MAC + time**, scoped by verified tenant/client rather than key version.
7. **Return principal:** tenant/client come **from the trusted record**, never from a raw header treated as verified. Only the business layer evaluates account ownership and scopes.

There is no fallback branch trying another tenant's secret when lookup or MAC fails. On store outages, never elevate requests to anonymous privileges, try a global secret, or emit a principal from `X-Tenant-Id`.

### 7.4. Important Limitations of the Example

`SignedRequest` is a **post-ingress** DTO. It does not detect two raw `X-Tenant-Id` headers, malformed HTTP/2 pseudo-headers, chunked decoding disagreements, reverse-proxy normalizations, or bad case-folding. Those must be tested at the HTTP adapter, gateway, and downstream.

`CredentialStore` is likewise only an interface: production needs IAM/secret-manager integration, scoped key caches, revocation propagation, and fail-closed semantics. `NonceStore` must be atomic and shared, never a per-replica `HashMap`. **Business resource tenant isolation** is absent from the verifier—that belongs to the next section.

## 8. Java 17: Resource Ownership Must Be Checked **After** HMAC

### 8.1. Why Add a Business Layer?

Both requests can carry valid HMAC signatures:

```text
A:
  VerifiedTenant=tenant-acme
  JSON accountId=acct-a7
  DB accountOwner(acct-a7)=tenant-acme  -> AUTHORIZED

C:
  VerifiedTenant=tenant-acme
  JSON accountId=acct-b7
  DB accountOwner(acct-b7)=tenant-beta  -> DENIED
```

Before checking ownership, HMAC has proven **tenant A was indeed the party signing request C**. If the service checks only `isAuthenticated()`, C will post an invoice into B's account. Having a signed body digest **does not grant permission** to use arbitrary account IDs inside the body.

In real applications, JSON must be parsed from **the exact same body bytes used for the HMAC**, using a parser with schema validation, size bounds, and explicit duplicate/unknown-field rules. Never compute the MAC over body A and then execute an object B altered by middleware.

### 8.2. Business Contract Allowing Atomic Authorization + Idempotency

The `InvoiceRepository` interface below requires a single operation:

```text
authorizeAndCreateOnce(
  verified principal,
  invoice body parsed from signed bytes,
  signed idempotency key,
  fingerprint of signed business intent
)
```

A real implementation's contract must guarantee **within one transaction/consistency boundary**:

1. Verify the principal/tenant/client still holds scope `invoices:create`.
2. Verify `accountId` belongs to the **verified tenant** via a tenant-predicated query / DB RLS, never a global `findById`.
3. Look up idempotency records by `(environment, verifiedTenant, verifiedClient, operation, key)`; return cached results only after **current authorization**.
4. Same key + different fingerprint → conflict; same key + matching fingerprint → return stored result without re-executing side effects.
5. If absent, atomically insert both the idempotency reservation and invoice/outbox record, preventing races between concurrent requests and failovers.

Running `if (accountOwner == tenant)` in the service and writing to the DB milliseconds later without a tenant predicate/transaction leaves a window where ownership changed or another code path skipped the check—**TOCTOU (time-of-check to time-of-use)**.

### 8.3. Class `TenantInvoiceServiceV1`

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.util.HexFormat;
import java.util.Optional;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public final class TenantInvoiceServiceV1 {
    // Strict single-shape JSON parser FOR LAB ONLY.
    // Production must use a proper JSON parser with schema validation,
    // duplicate-key policy, exact signed bytes, and canonical
    // business intent fingerprint.
    private static final Pattern FIXTURE_JSON = Pattern.compile(
        "\\{\"invoiceId\":\"([A-Za-z0-9._-]{1,64})\","
      + "\"accountId\":\"([A-Za-z0-9._-]{1,64})\","
      + "\"amount\":([1-9][0-9]{0,12})\\}"
    );

    public record InvoiceCommand(
        String invoiceId, String accountId, long amount) {}

    public interface InvoiceRepository {
        // Production implementation: transactional authorization,
        // tenant-scoped account ownership check, idempotency
        // conflict handling, and atomic business writes.
        // NEVER return cached result before current authorization.
        String authorizeAndCreateOnce(
            TenantHmacV1.VerifiedPrincipal verified,
            InvoiceCommand command,
            String signedIdempotencyKey,
            String stableBusinessFingerprint);
    }

    private TenantInvoiceServiceV1() {}

    private static InvoiceCommand parseSignedBody(
            byte[] signedBytes) {
        String utf8 = new String(
            signedBytes, StandardCharsets.UTF_8);
        Matcher m = FIXTURE_JSON.matcher(utf8);
        if (!m.matches()) {
            throw new IllegalArgumentException(
                "Unsupported invoice JSON fixture");
        }
        long amount = Long.parseLong(m.group(3));
        return new InvoiceCommand(
            m.group(1), m.group(2), amount);
    }

    private static String labFingerprint(
            byte[] signedBody) throws GeneralSecurityException {
        // LAB: exact-body fingerprint; production should pick
        // a stable semantic fingerprint per business contract.
        return HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256")
                .digest(signedBody));
    }

    public static String execute(
            TenantHmacV1.SignedRequest signedRequest,
            String receivedSignature,
            String trustedEnvironment,
            TenantHmacV1.CredentialStore credentials,
            TenantHmacV1.NonceStore nonces,
            Clock trustedClock,
            InvoiceRepository repository)
            throws GeneralSecurityException {
        Optional<TenantHmacV1.VerifiedPrincipal> authenticated =
            TenantHmacV1.verify(
                signedRequest, receivedSignature,
                trustedEnvironment, credentials, nonces,
                trustedClock);
        if (authenticated.isEmpty()) {
            throw new SecurityException(
                "Authentication failed");
        }

        // Parse exact signed body; never accept a different
        // InvoiceCommand injected post-authn by caller/middleware.
        byte[] authenticatedBody =
            signedRequest.exactBodyBytes();
        InvoiceCommand command =
            parseSignedBody(authenticatedBody);

        return repository.authorizeAndCreateOnce(
            authenticated.get(),
            command,
            signedRequest.idempotencyKey(),
            labFingerprint(authenticatedBody));
    }
}
```

### 8.4. Critical: The Repository Must Enforce the Contract, Not Just Declare an Interface

`InvoiceRepository` is a **security boundary**. If the real implementation does:

```java
// WRONG for tenant/resource ownership:
var account = accountRepository.findById(command.accountId());
invoiceRepository.save(new Invoice(account, amount));
```

then the service can still write to the wrong tenant even when `TenantHmacV1.verify()` is completely sound. A proper query needs tenant scoping:

```sql
-- Tenant-scoped query mindset for resources:
SELECT account_id
FROM accounts
WHERE environment = :verified_environment
  AND tenant_id = :verified_tenant
  AND account_id = :requested_account_id
FOR UPDATE;
```

If no row returns, return an unavailable/unauthorized resource error per policy—**never reveal "this account belongs to `tenant-beta`" to caller A**. If found, still verify action permissions and business rules before inserting. Use unique indexes and composite foreign keys ensuring invoices always reference accounts **in the same tenant** even if code errs.

### 8.5. RLS Provides Defense in Depth, Not Authentication

A PostgreSQL design can apply tenant-scoped policies:

```sql
-- Conceptual illustration only, not a production-ready
-- SQL migration as-is.
ALTER TABLE accounts ENABLE ROW LEVEL SECURITY;
ALTER TABLE accounts FORCE ROW LEVEL SECURITY;

CREATE POLICY accounts_tenant_policy ON accounts
USING (tenant_id = current_setting('app.verified_tenant', true))
WITH CHECK (
  tenant_id = current_setting('app.verified_tenant', true)
);

-- Application must use a role without BYPASSRLS.
-- Tenant context must be set from VerifiedPrincipal after HMAC,
-- inside the exact transaction, e.g., safely bound SET LOCAL.
```

**Conditions to verify when using RLS:**

- The application DB role **must not** hold `BYPASSRLS`, superuser, or an accidental owner bypass. `FORCE ROW LEVEL SECURITY` does not disable superuser/`BYPASSRLS`.
- Set `app.verified_tenant` strictly from **`VerifiedPrincipal`**, never from `X-Tenant-Id` pre-MAC.
- Use **transaction-local** tenant context and reset at transaction end; connection pools must never carry tenant A into request B.
- Setting the context and all SQL reads/writes must share **the exact same connection/transaction**; avoid ORM queries outside transactions or background tasks forgetting context.
- Protect context-mutation privileges and role grants: a DB session/role permitted to alter `app.verified_tenant` defeats isolation if an attacker achieves arbitrary SQL execution under that role. Session-variable RLS **does not by itself stop SQL injection** or privileged misuse.
- Apply corresponding RLS to invoices, idempotency, job queues, and account relations—never only on `accounts` while leaving other write paths exposed.

Another option is **database/schema-per-tenant**, which still requires trusted tenant routing, right-tenant connection permissions, and preventing cross-tenant resource lookups. Separate DBs do not replace application-level authorization.

## 9. Java 17: Illustrative Nonce Store Keyed by Verified Tenant + Client

### 9.1. Nonce Key Excludes `KeyId`

The lesson's replay namespace:

```text
(environment, verifiedTenantId, verifiedClientId, rawNonceBytes)
```

This produces two right effects:

- `tenant-acme/billing-svc` and `tenant-beta/billing-svc` **can** use the same raw nonce bytes `N` in tests without false conflicts, because their principals differ.
- `tenant-acme/billing-svc` rotating from `key-2026-b` to `key-2026-c` **cannot** reuse `N`. Key rotation does not reset replay protection.

Namespacing solely by `keyId` causes cross-tenant collisions; putting `keyId` in the tuple lets the same tenant/client reuse nonces across rotation. Under a "nonce once per verified client" policy, those are two distinct bugs.

### 9.2. Class `TenantNonceStoreV1`

```java
import java.time.Clock;
import java.util.Base64;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicBoolean;

public final class TenantNonceStoreV1
        implements TenantHmacV1.NonceStore {
    private record ReplayKey(
        String environment,
        String verifiedTenantId,
        String verifiedClientId,
        String nonceB64url) {}

    private final Clock clock;
    private final ConcurrentHashMap<ReplayKey, Long> expires =
        new ConcurrentHashMap<>();

    public TenantNonceStoreV1(Clock clock) {
        if (clock == null) {
            throw new IllegalArgumentException("Clock required");
        }
        this.clock = clock;
    }

    @Override
    public boolean claim(
            String environment, String tenantId,
            String clientId, byte[] rawNonce, long expiry) {
        long now = clock.instant().getEpochSecond();
        if (environment == null || environment.isEmpty()
                || tenantId == null || tenantId.isEmpty()
                || clientId == null || clientId.isEmpty()
                || rawNonce == null || rawNonce.length != 16
                || expiry <= now) {
            throw new IllegalStateException(
                "Invalid nonce namespace or expiry");
        }

        ReplayKey key = new ReplayKey(
            environment, tenantId, clientId,
            Base64.getUrlEncoder().withoutPadding()
                .encodeToString(rawNonce));

        AtomicBoolean winner = new AtomicBoolean(false);
        // Atomic within ONE JVM; no durability or cross-region sync.
        expires.compute(key, (k, previousExpiry) -> {
            if (previousExpiry == null || previousExpiry <= now) {
                winner.set(true);
                return expiry;
            }
            return previousExpiry;
        });
        return winner.get();
    }
}
```

**Never deploy this class directly in a multi-instance environment.** `ConcurrentHashMap.compute` is atomic inside one JVM, yet if gateways A and B maintain separate maps, both accept the same nonce. Production needs atomic Redis/DB conditional writes, TTLs, shared state/consistency per threat model, and fail-closed behavior on timeouts/unknown outcomes. Never issue `GET` followed by `SET` across two round trips.

### 9.3. Nonce TTL Must Cover the Entire Freshness Window

Lab contract:

```text
serverNow - 300 <= signedTimestamp <= serverNow + 30

nonceExpiresAt = signedTimestamp + 300 + 60
```

If a request arrives at the earliest boundary `now = signedTimestamp − 30`, the claimed nonce may need to persist for **390 seconds** until `signedTimestamp + 360`, not just 300 seconds from receipt. TTL must cover the full acceptance window plus safety margin and never reset when `keyId` changes.

If nonce state is lost during DR/failover while old requests remain valid, replays can slip through. The system must recover durable nonce history or fail-closed / drain the verified window under a trusted clock. Still-valid HMAC secrets are **not enough** to reopen the API after disaster recovery.

## 10. Java 17: Repository and End-to-End Tenant Isolation Tests

### 10.1. In-Memory Repository for the Lab

`TenantInvoiceRepoForLab` stores two accounts with independent owners and simulates an **atomic business operation** via `synchronized` within one JVM. It checks **current authorization and account ownership even before returning cached idempotent results**. This structure demonstrates invariants in tests, not how to implement a multi-replica database.

```java
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

public final class TenantInvoiceRepoForLab
        implements TenantInvoiceServiceV1.InvoiceRepository {
    private record IdempotencyScope(
        String environment, String tenantId,
        String clientId, String operation, String idempotencyKey
    ) {}

    private record InvoiceIdentity(
        String environment, String tenantId, String invoiceId
    ) {}

    private record StoredResult(
        String fingerprint, String response
    ) {}

    // Fake trusted resource ownership store.
    private final Map<String, String> accountOwner =
        Map.of(
            "acct-a7", "tenant-acme",
            "acct-b7", "tenant-beta"
        );

    private final Set<String> disabledTenants = new HashSet<>();
    private final Map<IdempotencyScope, StoredResult> results =
        new HashMap<>();
    private final Set<InvoiceIdentity> invoiceIdentities =
        new HashSet<>();
    private int effectCount;

    public synchronized void disableTenant(
            String tenantId) {
        disabledTenants.add(tenantId);
    }

    public synchronized int effectCount() {
        return effectCount;
    }

    @Override
    public synchronized String authorizeAndCreateOnce(
            TenantHmacV1.VerifiedPrincipal verified,
            TenantInvoiceServiceV1.InvoiceCommand command,
            String signedIdempotencyKey,
            String stableBusinessFingerprint) {
        // HMAC produced verified principal, yet must still check
        // CURRENT business permissions for both new requests and retries.
        if (!"test".equals(verified.environment())
                || disabledTenants.contains(
                    verified.tenantId())
                || !"billing-svc".equals(verified.clientId())) {
            throw new SecurityException(
                "Action is not authorized");
        }

        // Critical: resource owner from TRUSTED storage.
        // Never read account's tenant from caller/JSON.
        String owner = accountOwner.get(
            command.accountId());
        if (owner == null
                || !owner.equals(verified.tenantId())) {
            throw new SecurityException(
                "Resource unavailable for principal");
        }

        IdempotencyScope scope = new IdempotencyScope(
            verified.environment(), verified.tenantId(),
            verified.clientId(), "invoices:create",
            signedIdempotencyKey);

        StoredResult previous = results.get(scope);
        if (previous != null) {
            if (!previous.fingerprint().equals(
                    stableBusinessFingerprint)) {
                throw new IllegalStateException(
                    "Idempotency fingerprint conflict");
            }
            return previous.response();
        }

        InvoiceIdentity resourceKey = new InvoiceIdentity(
            verified.environment(), verified.tenantId(),
            command.invoiceId());
        if (!invoiceIdentities.add(resourceKey)) {
            throw new IllegalStateException(
                "Invoice identity already exists");
        }

        // One effect recorded inside the same critical section.
        // Production: DB transaction + tenant FK + unique indexes
        // + transactional outbox / provider reconciliation.
        effectCount++;
        String response = "created:" + verified.tenantId()
            + ":" + command.invoiceId();

        results.put(scope, new StoredResult(
            stableBusinessFingerprint, response));
        return response;
    }
}
```

**Note on limitations:** `synchronized` simulates serial execution **only within one JVM**. It does not survive restarts, is not atomic across PostgreSQL and a payment provider, and does not prevent races across independent nodes. Production repositories need transactions, tenant-scoped unique constraints, optimistic locking or equivalent atomic reservations, outboxes/ledgers, and resource-owner checks inside **the same security consistency boundary**.

### 10.2. Class `TenantChecksV1`: Three Vectors and Authz Distinct from HMAC

This test suite uses the exact **three independently computed goldens** from Section 6 and `Clock.fixed(1790000000)`. It deliberately separates verifying tag C from permission to access B's account.

```java
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.Base64;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public final class TenantChecksV1 {
    private static final Clock NOW = Clock.fixed(
        Instant.ofEpochSecond(1790000000L), ZoneOffset.UTC);

    private static final String TAG_A =
        "JuYwzjwrwoBrxwXuso-5Rivu2Gop9nZWc0nMhheSD1M";
    private static final String TAG_B =
        "vV-R-ySqYD2gjpb7bt4rb7FYlH42LDnDZtDUWWw_Mxs";
    private static final String TAG_C =
        "4Z7HeLTS4tHUtxABOo6N1Hm02plQK5nAgV59hE-RYe0";
    private static final String NONCE_GOLDEN =
        "QEFCQ0RFRkdISUpLTE1OTw";

    private record Scope(
        String env, String tenant, String client, String keyId
    ) {}

    private static byte[] secretA() {
        return HexFormat.of().parseHex(
            "000102030405060708090a0b0c0d0e0f"
          + "101112131415161718191a1b1c1d1e1f");
    }

    private static byte[] secretB() {
        return HexFormat.of().parseHex(
            "202122232425262728292a2b2c2d2e2f"
          + "303132333435363738393a3b3c3d3e3f");
    }

    private static String nonceFromTestBytes(int start) {
        byte[] bytes = new byte[16];
        for (int i = 0; i < bytes.length; i++) {
            bytes[i] = (byte) (start + i);
        }
        return Base64.getUrlEncoder().withoutPadding()
            .encodeToString(bytes);
    }

    private static TenantHmacV1.SignedRequest request(
            String tenantId, String accountId,
            String nonceB64url) {
        String body = "{\"invoiceId\":\"inv-902\","
            + "\"accountId\":\"" + accountId + "\","
            + "\"amount\":125000}";
        return new TenantHmacV1.SignedRequest(
            "POST",
            "/v1/tenants/" + tenantId + "/invoices",
            "mode=create", "api.example.test",
            "application/json",
            tenantId, "billing-svc", "key-2026-b",
            "1790000020", nonceB64url,
            "invoice-902",
            body.getBytes(StandardCharsets.UTF_8)
        );
    }

    private static TenantHmacV1.Credential credential(
            String ownerTenant,
            byte[] secret,
            TenantHmacV1.KeyState state) {
        return new TenantHmacV1.Credential(
            ownerTenant, "billing-svc", "key-2026-b",
            state, "HmacSHA256",
            true, true, 1789990000L, 1790100000L,
            secret
        );
    }

    private static TenantHmacV1.CredentialStore store(
            Map<Scope, TenantHmacV1.Credential> records) {
        return (env, tenant, client, key) ->
            Optional.ofNullable(records.get(
                new Scope(env, tenant, client, key)));
    }

    private static TenantHmacV1.CredentialStore activeStore() {
        return store(Map.of(
            new Scope("test","tenant-acme",
                "billing-svc","key-2026-b"),
            credential("tenant-acme", secretA(),
                TenantHmacV1.KeyState.ACTIVE),
            new Scope("test","tenant-beta",
                "billing-svc","key-2026-b"),
            credential("tenant-beta", secretB(),
                TenantHmacV1.KeyState.ACTIVE)
        ));
    }

    private static void check(boolean value, String message) {
        if (!value) throw new AssertionError(message);
    }

    private static void expectDenied(
            TenantHmacV1.SignedRequest request,
            String signature,
            TenantHmacV1.CredentialStore credentials,
            TenantHmacV1.NonceStore nonces,
            TenantInvoiceRepoForLab repo) throws Exception {
        try {
            TenantInvoiceServiceV1.execute(
                request, signature, "test", credentials,
                nonces, NOW, repo);
            throw new AssertionError(
                "Cross-tenant request unexpectedly authorized");
        } catch (SecurityException expected) {
            // Denied at authentication OR business resource policy.
        }
    }

    public static void main(String[] args) throws Exception {
        var a = request("tenant-acme","acct-a7",NONCE_GOLDEN);
        var b = request("tenant-beta","acct-b7",NONCE_GOLDEN);
        var c = request("tenant-acme","acct-b7",NONCE_GOLDEN);

        check(TenantHmacV1.canonicalBytes(a).length == 343,
            "A canonical byte length");
        check(TenantHmacV1.canonicalBytes(b).length == 343,
            "B canonical byte length");
        check(TenantHmacV1.canonicalBytes(c).length == 343,
            "C canonical byte length");
        check(TAG_A.equals(TenantHmacV1.signForTest(
            a, secretA())), "A golden tag mismatch");
        check(TAG_B.equals(TenantHmacV1.signForTest(
            b, secretB())), "B golden tag mismatch");
        check(TAG_C.equals(TenantHmacV1.signForTest(
            c, secretA())), "C valid HMAC must match");

        var credentials = activeStore();
        var nonces = new TenantNonceStoreV1(NOW);

        // Two tenants share client/key IDs and nonce bytes,
        // yet their VERIFIED namespaces differ.
        var principalA = TenantHmacV1.verify(
            a, TAG_A, "test", credentials, nonces, NOW);
        var principalB = TenantHmacV1.verify(
            b, TAG_B, "test", credentials, nonces, NOW);
        check(principalA.isPresent()
            && "tenant-acme".equals(
                principalA.get().tenantId()), "A principal");
        check(principalB.isPresent()
            && "tenant-beta".equals(
                principalB.get().tenantId()), "B principal");

        // Replay within the same verified tenant/client is rejected.
        check(TenantHmacV1.verify(
            a, TAG_A, "test", credentials, nonces, NOW)
            .isEmpty(), "A nonce reuse must fail");

        // Same tenant-acme/client + A's nonce even though C's body differs
        // and C's tag is mathematically valid -> reject replay.
        check(TenantHmacV1.verify(
            c, TAG_C, "test", credentials, nonces, NOW)
            .isEmpty(), "C nonce reuse must fail");

        // Cross-tenant MAC substitution: B's tag cannot prove A.
        check(TenantHmacV1.verify(
            a, TAG_B, "test", credentials,
            new TenantNonceStoreV1(NOW), NOW).isEmpty(),
            "B tag must not authenticate A");

        // Record under scope A claiming owner B must be rejected.
        var poisoned = store(Map.of(
            new Scope("test","tenant-acme",
                "billing-svc","key-2026-b"),
            credential("tenant-beta", secretA(),
                TenantHmacV1.KeyState.ACTIVE)
        ));
        check(TenantHmacV1.verify(
            a, TAG_A, "test", poisoned,
            new TenantNonceStoreV1(NOW), NOW).isEmpty(),
            "Owner mismatch must fail");

        // Revoke only A's key; B sharing the same local client/key ID
        // must remain unaffected.
        var revokedA = store(Map.of(
            new Scope("test","tenant-acme",
                "billing-svc","key-2026-b"),
            credential("tenant-acme", secretA(),
                TenantHmacV1.KeyState.REVOKED),
            new Scope("test","tenant-beta",
                "billing-svc","key-2026-b"),
            credential("tenant-beta", secretB(),
                TenantHmacV1.KeyState.ACTIVE)
        ));
        check(TenantHmacV1.verify(
            a, TAG_A, "test", revokedA,
            new TenantNonceStoreV1(NOW), NOW).isEmpty(),
            "A revoked");
        check(TenantHmacV1.verify(
            b, TAG_B, "test", revokedA,
            new TenantNonceStoreV1(NOW), NOW).isPresent(),
            "B should remain active");

        // Golden C proves C's HMAC is VALID with secret A.
        // To test resource authz without hitting replay due to the
        // shared fixture nonce, use a fresh nonce + re-sign C.
        var cFresh = request(
            "tenant-acme", "acct-b7",
            nonceFromTestBytes(80));
        String tagCFresh = TenantHmacV1.signForTest(
            cFresh, secretA());

        var repo = new TenantInvoiceRepoForLab();
        var businessNonces = new TenantNonceStoreV1(NOW);
        String resultA = TenantInvoiceServiceV1.execute(
            a, TAG_A, "test", credentials,
            businessNonces, NOW, repo);
        String resultB = TenantInvoiceServiceV1.execute(
            b, TAG_B, "test", credentials,
            businessNonces, NOW, repo);
        check(resultA.equals("created:tenant-acme:inv-902"),
            "A result");
        check(resultB.equals("created:tenant-beta:inv-902"),
            "B result must stay in tenant B namespace");
        check(repo.effectCount() == 2,
            "Exactly two independent authorized creations");

        // C signed correctly by A but targets B's account.
        // Authentication PASS, resource ownership must DENY.
        check(TenantHmacV1.verify(
            cFresh, tagCFresh, "test", credentials,
            new TenantNonceStoreV1(NOW), NOW).isPresent(),
            "C HMAC must be valid for tenant-acme");
        expectDenied(
            cFresh, tagCFresh, credentials,
            businessNonces, repo);
        check(repo.effectCount() == 2,
            "Cross-tenant request caused side effect");

        // Same authorized intent, new nonce/HMAC -> idempotent.
        var aRetry = request(
            "tenant-acme", "acct-a7",
            nonceFromTestBytes(96));
        String retryTag = TenantHmacV1.signForTest(
            aRetry, secretA());
        String retried = TenantInvoiceServiceV1.execute(
            aRetry, retryTag, "test", credentials,
            businessNonces, NOW, repo);
        check(resultA.equals(retried)
                && repo.effectCount() == 2,
            "Idempotency must be tenant-scoped");

        // Cached result exists, yet current tenant policy is revoked:
        // must DENY before returning cached result.
        repo.disableTenant("tenant-acme");
        var afterDisable = request(
            "tenant-acme", "acct-a7",
            nonceFromTestBytes(112));
        expectDenied(
            afterDisable,
            TenantHmacV1.signForTest(afterDisable, secretA()),
            credentials, businessNonces, repo);
        check(repo.effectCount() == 2,
            "Disabled tenant cannot get cached success");

        // 32 concurrent requests same principal and raw nonce:
        // strictly one winner inside a single JVM.
        ExecutorService pool = Executors.newFixedThreadPool(8);
        var raceNonces = new TenantNonceStoreV1(NOW);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<Boolean>> calls = new ArrayList<>();
        try {
            for (int i = 0; i < 32; i++) {
                calls.add(pool.submit(() -> {
                    start.await();
                    return TenantHmacV1.verify(
                        a, TAG_A, "test", credentials,
                        raceNonces, NOW).isPresent();
                }));
            }
            start.countDown();
            int winners = 0;
            for (Future<Boolean> f : calls) {
                if (f.get()) winners++;
            }
            check(winners == 1,
                "Expected one atomic nonce winner");
        } finally {
            pool.shutdownNow();
        }
        System.out.println(
            "HMAC golden, tenant isolation, authz and replay OK");
    }
}
```

### 10.3. Reading Test Outcomes by Trust Boundary

| Evidence | What It Actually Proves | What It Does **Not** Prove |
| --- | --- | --- |
| HMAC A/B/C match goldens | Canonical bytes and secret selection match the lab | Production secret provisioning / KMS is safe |
| Verifier returns right principal A/B | Exact scoped lookup and owner checks work | Business resources are isolated in the real DB |
| C has valid MAC yet business denies | Authz blocks cross-tenant resources in fake repo | Every real SQL/API path enforces tenant scope |
| Replay A/C same nonce blocked | Nonces scoped by verified tenant/client | Distributed nonce store is multi-region atomic |
| Same idempotency key A/B yields 2 results | Idempotency scoped by tenant | DB commit + payment provider are exactly-once |
| Disabled tenant denied cached result | Current authz runs before idempotency hit | Production revocation cache propagation works |
| 32 concurrent calls yield one winner | `ConcurrentHashMap.compute` is atomic in one JVM | Multiple replicas/regions or network partitions |

**Important:** a test suite with 3 fixtures (actually two tenants and three HMAC vectors) cannot prove full production tenant isolation. Integration tests are required for HTTP parsers, gateways, KMS/credential stores, DB/RLS, queues, caches, and DR. This lesson does not run Gradle/builds per the `STEP_4` worker workflow; the Java examples are for reading, testing in your own practice environment, and subsequent `STEP_6` academic review.

## 11. Tenant Context Must Persist Across Databases, Caches, and Background Jobs

### 11.1. Context Leakage Risks via `ThreadLocal`, Async, and Connection Pools

A common anti-pattern:

```java
// WRONG if set in a filter without clearing,
// or if tenant comes from a self-asserted header before HMAC.
TenantContext.set(request.getHeader("X-Tenant-Id"));
handleBusiness();
```

In servers using thread pools, a request for tenant A can run and the thread gets reused for tenant B. If `TenantContext` is not cleared in `finally`, the next request inherits the previous context. With `CompletableFuture`, message queues, or reactive frameworks, context can **fail to propagate** or leak between tasks even on the same thread.

Recommendations:

- Pass `VerifiedPrincipal`/`VerifiedTenant` as an **immutable explicit parameter** across service boundaries whenever possible.
- When forced to use thread-local/security context, set it **only after HMAC**, control async propagation, always clear in `finally`, and test thread reuse/concurrent requests.
- Never use a global static mutable `currentTenantId` or a singleton `Connection` retaining session tenant state across requests.
- Never rebuild verified context from HTTP `X-Tenant-Id` when handing off from gateway to worker.

One rule: **tenant context must carry provenance**—knowing which authentication produced it and how long it remains valid—not just a bare string in a Map.

### 11.2. RLS and Row Filtering Must Follow the Verified Principal

A risky query:

```sql
-- WRONG: account_id may be unique only per tenant,
-- or may match an account belonging to another tenant.
SELECT * FROM accounts WHERE account_id = :account_id;
```

Proper query scoped by **verified principal**:

```sql
SELECT * FROM accounts
WHERE environment = :verified_env
  AND tenant_id = :verified_tenant
  AND account_id = :account_id;
```

When writing an invoice:

```sql
-- Conceptual SQL; transactions and uniqueness depend
-- on the specific DB engine.
INSERT INTO invoices(
    environment, tenant_id, invoice_id,
    account_id, amount
)
SELECT :verified_env, :verified_tenant, :invoice_id,
       a.account_id, :amount
FROM accounts AS a
WHERE a.environment = :verified_env
  AND a.tenant_id = :verified_tenant
  AND a.account_id = :requested_account_id;
```

Assert affected row count equals 1 and use **composite foreign keys** `(environment, tenant_id, account_id)` where design permits, rather than a global account-ID FK ignoring tenant. Checking permissions before inserting must share a consistency boundary/transaction to avoid TOCTOU.

RLS can catch queries that forget predicates, yet depends on DB role grants and how tenant context is set. A DB session using `BYPASSRLS`, superuser, or an inappropriate owner bypass strips away RLS protection. App-set session-variable RLS **also fails to protect** if an attacker achieves arbitrary SQL execution with privileges to mutate that variable.

### 11.3. Cache Keys and Response Caching

Faulty cache keys often look like:

```text
invoiceCache[invoiceId]
accountCache[accountId]
credentialCache[keyId]
idempotencyCache[idempotencyKey]
permissionCache[clientId]
```

In multi-tenant systems, many IDs collide. Proper namespacing:

```text
invoiceCache[(env,verifiedTenant,invoiceId)]
accountCache[(env,verifiedTenant,accountId)]
credentialCache[(env,tenant,clientId,keyId,recordVersion)]
idempotencyCache[(env,verifiedTenant,verifiedClient,operation,key)]
permissionCache[(env,verifiedTenant,verifiedClient,policyGeneration)]
```

For shared HTTP caches/CDNs, responses carrying tenant-private data need **explicit cache policies** (such as `no-store` for sensitive data) or safe keying by verified security context. **Never** rely on `Vary: X-Tenant-Id` supplied by the caller as proof of isolation. Cached responses must never be served before current authentication and authorization per contract.

### 11.4. Queue Events, Scheduled Jobs, and Webhook Callbacks

An HMAC API request can spawn an asynchronous job:

```text
HTTP request signed by tenant-acme
  -> VerifiedPrincipal(tenant-acme,billing-svc)
  -> authorize invoice on acct-a7
  -> transaction writes invoice + outbox event
  -> worker consumes event
  -> email/storage/webhook
```

If a worker receives an event:

```json
{"tenantId":"tenant-beta","accountId":"acct-a7","invoiceId":"inv-902"}
```

and immediately trusts a JSON `tenantId` that any publisher could forge, the worker becomes a **confused deputy** when holding cross-tenant service credentials. Enforce:

- Accept events only from **trusted producers/topics/queues**, verifying authenticated publishers and schemas/versions; never trust raw HTTP caller-supplied tenant values as verified context.
- Events carry **verified tenant/actor provenance** or a trusted reference to an already authorized DB row.
- Workers query resources under tenant scope and confirm ownership before side effects.
- Worker idempotency/deduplication keyed by tenant + business intent across retries, redeliveries, and reordered messages.
- Transactional outbox publication so authorization-failed requests never emit events.
- Never elevate privileges because an event contains `admin: true`, `tenantId=other`, or `impersonate` without explicit delegated authorization.

### 11.5. Object Storage and Document Search

Storing files at `/{tenantId}/{fileId}` is merely an organizational convention, **not a sole authorization mechanism**. Tenant IDs in URLs or object keys must be checked against verified ownership and ACL/IAM/scoping. An application role permitted to read an entire bucket can leak B's objects if paths are concatenated straight from user input.

Similarly, vector search and full-text search must filter by verified tenant **inside query execution itself**, rather than fetching everything and filtering a few items in application code. Test pagination, exports/reports, and background indexing so no code path skips the tenant filter.

## 12. Gateways, Proxies, HTTP/2/3, and Trusted Tenant Sources

### 12.1. Where Is the Tenant Routed?

A gateway often inspects path or host prior to authentication to pick the backend pool. **Routing on an untrusted selector may be a necessary technical step**, yet does not mean that selector is authenticated. Gateways and backends must:

1. Enforce allowlist routing, HTTP parser validation, and limits before forwarding.
2. Preserve exact raw path/query/external authority or construct a trusted original request representation.
3. Verify HMAC and reconcile the signed path/header tenant against trusted credential ownership **before granting access or fetching sensitive data**.
4. Block direct backend access bypassing the authentication boundary.
5. Use authenticated internal identity assertions / mTLS if the gateway verifies and the backend skips re-verification.

**Never treat a self-asserted Host header as proof an organization was authenticated.** When domain mapping selects the tenant, canonicalize and cross-check it against the verified tenant.

### 12.2. Matrix of Proxy Transformations Causing Tenant Confusion

| Scenario | Potential Bug | Desired Behavior |
| --- | --- | --- |
| HTTP/1.1 → HTTP/2 lowercases header **names** | `X-Tenant-Id` becomes `x-tenant-id` | Same semantic field |
| Proxy lowercases tenant ID **value** | Alters organization ID | Never alter value; reject mismatch |
| Duplicate `X-Tenant-Id` differing in case | Gateway picks first, backend picks last | Reject before coalescing |
| Duplicate `Host` / ambiguous `:authority` | Two layers see two different hosts | Reject malformed/ambiguous authority |
| `X-Tenant-Id=A` while path tenant=B | Backend follows different precedence rule | Reject explicit mismatch |
| Percent-encoded slash / dot segment in tenant | Differing routing/parsing | Reject per strict path grammar or canonical contract |
| CDN rewrites URL query order/encoding | HMAC computed over different request | Verify at consistent trust boundary; golden tests |
| Proxy swaps external host for internal DNS | Canonical authority mismatches | Pass trusted original external authority or verify at ingress |
| Proxy re-serializes JSON body | Body digest changes | Hash exact bytes prior to transformation |
| Gateway strips `X-Client-Id`/`X-Key-Id` | Backend falls back to global/default key | Reject; no fallback |
| Two signed header occurrences coalesced | Parser picks wrong tenant | Reject duplicates at ingress |
| Caller-sent `X-Verified-Tenant` forwarded | Principal spoofed at backend | Strip/distrust external headers |
| Gateway verifies + backend re-claims nonce | Backend flags valid request as replay | Designate **one replay owner** or trusted assertion |
| Divergent gateway revocation caches | Revoked key of tenant A still accepted | Cross-region invalidation / negative canaries |

HTTP/2/3 lowercases **field names**, yet **field values** are not automatically lowercased. Values such as `tenant-acme`, `billing-svc`, `key-2026-b`, Base64URL tags, and idempotency keys must be preserved per contract. Never alter values just because header names normalize.

### 12.3. Host, SNI, and Forwarded Headers

Commonly seen fields:

```text
TLS SNI              = edge.example.test
HTTP :authority/Host = api.example.test
X-Forwarded-Host     = attacker.example
Backend Host         = service.internal.cluster
```

They serve distinct purposes and may diverge behind reverse proxies. The protocol must state **which authority is signed** and whether the gateway is trusted to report the original external authority. Never take `X-Forwarded-Host`/`X-Original-URI` from the Internet as canonical input unless the gateway strips them and sets trusted values. If the backend needs the signed original request, pass it over an authenticated internal channel and block caller-forged headers.

When subdomains identify tenants, the server also needs a **verified mapping** between the routed hostname and credential owner; SNI/Host routing helps pick partitions, yet never replaces MAC + ownership checks.

### 12.4. Once the Gateway Verifies, Which Identity Headers Can the Backend Use?

Never trust:

```http
X-Verified-Tenant: tenant-beta
X-Verified-Client: billing-svc
X-Verified-Role: admin
```

when those headers could arrive from the Internet. If the gateway verifies HMAC and resolves the principal, an internal assertion must bind **trusted gateway identity, request/trace ID, tenant/client, authorization audience, and validity window**, protected via mTLS/signed tokens and immune to user override. The backend must still authorize resources and actions independently.

If the backend verifies HMAC itself, it must use **identical canonical request semantics** and shared nonce state—never let the gateway verify tenant A while the backend reads another header and authorizes B.

### 12.5. Multi-Region, Tenant Partitioning, and Failover

A multi-region topology may shard tenants by region. Scenarios to test:

- Region routing for tenant A grants no access to B; environment/tenant mappings must be authoritative.
- Migrating a tenant from region X to Y must never map A's credential to B via colliding KeyId/client ID.
- Revoked keys must be rejected across all regions within the revocation SLA.
- Nonce history and idempotency/transaction journals must not lose consistency during failover.
- Caches carry generation/owner scope; never issue the wrong principal from a stale snapshot.
- When credential or nonce stores are unavailable or partitioned, **fail closed** instead of trusting a tenant header and executing business logic.

If failover loses replay state, use durable recovery or drain traffic for the time window under a trusted clock; **valid secrets alone** do not prove the system is safe to resume traffic.

## 13. Tenant-Aware Operations: Provisioning, Rotation, Revocation, Logs, and DR

### 13.1. Provisioning Must Never Create Cross-Tenant Credentials

Admin APIs like `POST /admin/tenants/{id}/keys` require dedicated **control-plane authorization**; a tenant A admin cannot issue a key for B merely by changing a path or form field. Raw secrets must be generated **independently** via CSPRNG and stored in Secret Manager/KMS under appropriate scopes, never copied from another tenant.

Credential fields:

```text
trustedEnvironment = prod
ownerTenantId      = tenant-acme
ownerClientId      = billing-svc
keyId              = key-2026-b
secretVersion      = 7
algorithm          = HmacSHA256
state              = ACTIVE
notBefore/expiresAt
allowedProtocolVersions = {1}
secretRef          = protected store reference
```

`keyId`/`secretRef` are not proof of credential authorization. A "create key" admin action must verify **per-tenant key-issuing rights** and log actor/approval without writing plaintext secrets to tickets or consoles.

### 13.2. Owner-Scoped Rotation and Revocation

```text
tenant-acme/billing-svc:
  key-2026-b   VERIFY_ONLY -> REVOKED
  key-2026-c   ACTIVE

tenant-beta/billing-svc:
  key-2026-b   ACTIVE (independent, not revoked alongside A's key-b)
```

Revocation must target exact `(environment, tenantId, clientId, keyId)`, never `UPDATE WHERE key_id='key-2026-b'` across all tenants. Client A rotating keys must not reset nonce history or idempotency scope tied to the verified tenant/client. During secret compromise incidents, **never extend overlap** arbitrarily: `VERIFY_ONLY` still accepts new HMACs forged by an attacker holding the old secret.

### 13.3. Backups and Disaster Recovery Must Not Resurrect Old Tenant Contexts

Encrypted backup manifests should bind environment/tenant/client/KeyId/secret version via metadata/AAD alongside approved restore targets. Even a ciphertext with a valid AES-GCM tag **does not prove** the backup reflects current state. After restore:

- Reconcile authoritative owner mappings and revocation state **independently** of the snapshot.
- Restore secrets into quarantine rather than automatically marking them `ACTIVE`.
- Verify restored tenants hold accurate credential owners, current policies, and KMS key references.
- Recover/reconcile nonce stores, idempotency ledgers, and business resources under the exact tenant.
- Test gateway/cache canonicalization and negative cases: tenant A's credential cannot become principal B.
- Reopen sensitive traffic only once state, clock, and authorization are trustworthy; otherwise fail closed.

A backup of `tenant-acme/billing-svc/key-2026-b` **must never** be imported into `tenant-beta/billing-svc/key-2026-b`, even when local IDs are identical.

### 13.4. Logging and Observability: Claimed ≠ Verified

Logs and metrics should separate:

```text
claimed_tenant      = request header (untrusted, possible attacker input)
verified_tenant     = credential owner after HMAC/freshness/nonce
resource_tenant     = trusted storage owner (authorized or denied)
tenant_route_source = trusted ingress route, not public forwarded header
```

Avoid logging raw shared secrets, full HMAC tags, full `Authorization` headers, private bodies, internal KMS decrypt responses, or unnecessary tenant resource data. Public error responses should not disclose "that account belongs to `tenant-beta`" or a credential's key owner; return generic `401`/`403`/`404` per policy while securing detailed internal telemetry.

Useful metrics:

| Signal | What It Detects |
| --- | --- |
| `auth_tenant_selector_mismatch_total` | Header tenant and path tenant disagree |
| `auth_credential_owner_mismatch_total` | Credential index/owner corruption or attack |
| `auth_invalid_hmac_total` | Signer/verifier/key provisioning mismatch |
| `auth_nonce_replay_total` | Replay attempts / cross-key nonce misuse |
| `authz_cross_tenant_denied_total` | Valid HMAC yet wrong resource owner |
| `tenant_cache_namespace_errors_total` | Regression of cache keys missing tenant |
| `tenant_revocation_lag_seconds` | Gateway accepting revoked keys too long |
| `tenant_idempotency_conflicts_total` | Retries with conflicting intent/namespace |
| `tenant_dr_readiness_fail_total` | Backups/KMS/nonces/ledger unready for restore |

**Never** turn untrusted caller-supplied tenant IDs into unbounded metric labels: attackers can trigger high cardinality and spoof alerts. Bucket malformed/unknown/verified IDs via allowlists and cardinality/privacy policies.

### 13.5. Investigation Questions for Tenant Confusion Incidents

When cross-tenant data leaks occur, do not stop at an "HMAC verified" log. Correlate by trace/audit ID and answer:

1. Which credential verified the request? Which verified tenant/client/key/version?
2. Did the tenant in raw path, signed header, and credential owner match?
3. Did the canonical HMAC input sign the exact method, URI, body, and `accountId`?
4. From which trusted database was the resource owner fetched? Did queries enforce tenant predicates / RLS?
5. Did DB connections or async contexts retain a prior request's tenant?
6. Were idempotency, caches, search, queues, and object storage namespaced by verified tenant?
7. Did any gateway/proxy rewrite the request or forward identities? Are bypass paths open?
8. Was a secret shared across tenants? Were key revocations or caches stale?
9. Which side effects or financial records were impacted, requiring reconciliation, revocation, or containment?
10. Is there sufficient forensic evidence **without leaking additional secrets** in incident tickets or logs?

**Never use simple key rotation** to "fix" a resource authorization bug. If caller A holds a valid secret and the API permits acting on B's resources, A's new key can sign the exact same attack; fix the underlying trust and data boundary instead.

## 14. Test Matrix for Preventing Tenant Confusion

Split tests across boundaries. Every test must assert **status, verified principal (if any), nonce claim count, repository access, resource owner, and business side-effect count**. A standalone "signature verification passed" test misses confused-deputy bugs at the DB layer.

### 14.1. HTTP Parser, Tenant Route, and Canonical Input

| Test | Mutation / Input | Expected Outcome |
| --- | --- | --- |
| P01 | Golden A `tenant-acme/acct-a7` | 13 canonical lines / 343 UTF-8 bytes |
| P02 | JSON A exact 61 bytes | Body SHA-256 `0912285b...3160009` |
| P03 | HMAC A with secret `00..1f` | Tag `JuYwzjwrwoBrxwXuso-5Rivu2Gop9nZWc0nMhheSD1M` |
| P04 | Golden B with secret `20..3f` | Tag `vV-R-ySqYD2gjpb7bt4rb7FYlH42LDnDZtDUWWw_Mxs` |
| P05 | Golden C with secret A yet B's account | Tag `4Z7HeLTS4tHUtxABOo6N1Hm02plQK5nAgV59hE-RYe0` |
| P06 | Omit `X-Tenant-Id` | Reject; never infer tenant implicitly |
| P07 | Header tenant A, path tenant B | Reject before credential lookup |
| P08 | Duplicate `X-Tenant-Id` differing in case | Reject before coalescing |
| P09 | Duplicate `X-Client-Id`/`X-Key-Id` | Reject; no first/last |
| P10 | Duplicate `X-Tenant-Id` with two identical values | Still reject duplicate |
| P11 | HTTP/2 lowercases field **names** | Preserve identical canonical semantics |
| P12 | Proxy lowercases tenant/client/key **values** | Reject if value changed per contract |
| P13 | Tenant ID contains Unicode confusable / encoded slash | Reject under strict path/header grammar |
| P14 | Raw path has trailing slash / dot segments | Reject under lab path contract |
| P15 | Query `mode=create` reordered or percent-encoded differently | Reject if differing from exact raw query |
| P16 | Signed external authority modified by proxy | Reject / verify at right boundary |
| P17 | Raw body JSON re-serialized after signing | HMAC mismatch |
| P18 | Signature has `=` padding or standard Base64 `+`/`/` | Reject strict unpadded Base64URL |
| P19 | Nonce wrong size / non-canonical pad bits | Reject; do not claim |
| P20 | Omit signed `x-tenant-id` from canonical builder | Golden test fails |
| P21 | Omit signed path/body digest | Golden tests fail |
| P22 | Circularly include `X-Signature` header in MAC | Golden test fails |

### 14.2. Credential Lookup and Owner Binding

| Test | Fixture | Expected Outcome |
| --- | --- | --- |
| C01 | Scope `(test, tenant-acme, billing-svc, key-b)` | Selects exact secret A |
| C02 | Scope `(test, tenant-beta, billing-svc, key-b)` | Selects exact secret B |
| C03 | Same `ClientId` and `KeyId` across distinct tenants | Local IDs allowed with zero cache collision |
| C04 | Lookup solely by `KeyId` | Negative test catches cross-tenant confusion |
| C05 | Lookup missing tenant, only `ClientId+KeyId` | Negative test catches collision |
| C06 | Credential record under scope A claiming owner B | Reject before principal creation |
| C07 | Client A presents B's tag | Reject; never becomes principal B |
| C08 | Client B presents A's tag | Reject; never becomes principal A |
| C09 | Edit tenant `A→B` post-signing keeping A's tag | Reject |
| C10 | Edit `KeyId` post-signing keeping tag | Reject |
| C11 | Edit `ClientId` post-signing keeping tag | Reject |
| C12 | Identical raw secret issued to both tenants | Provisioning security audit fails |
| C13 | Tenant A disabled in trusted store | Valid HMAC still yields no principal |
| C14 | Client A disabled | Valid HMAC still yields no principal |
| C15 | Key A revoked/expired | Reject even when raw HMAC is mathematically valid |
| C16 | Key A `PREPARED` | Reject prior to activation |
| C17 | Record algorithm differs from `HmacSHA256` | Reject; no client algorithm negotiation |
| C18 | Prod environment lacks test credential | No cross-environment fallback |
| C19 | Secret manager timeout / unknown response | Fail closed; never use shared fallback secret |
| C20 | Key revocation cache stale on one gateway | Negative canary catches key still accepted |
| C21 | Rotate A to new key; tenant B's identical local key unchanged | Revoking A never affects B |
| C22 | Backend trusts claimed tenant over owner record | Negative test catches identity spoofing |

### 14.3. Resource Ownership, Business Authorization, and Data

| Test | Scenario | Expected Outcome |
| --- | --- | --- |
| A01 | A signs body `acct-a7`, owner `tenant-acme` | HMAC passes, authz passes, 1 effect |
| A02 | B signs body `acct-b7`, owner `tenant-beta` | HMAC passes, authz passes, 1 separate effect |
| A03 | C signs `acct-b7` with secret A | **HMAC passes, authz denies**, `effect=0` |
| A04 | Caller A edits body `accountId` post-signing | HMAC fails, zero business logic |
| A05 | API checks only `isAuthenticated()` | Negative test catches cross-tenant write |
| A06 | Repository query uses only `WHERE account_id=?` | Negative test catches missing tenant predicate |
| A07 | Query scoped by verified tenant + account ID | B's resources invisible from tenant A |
| A08 | DB account row changes tenant between check and insert | Transactions/constraints block TOCTOU |
| A09 | Invoice insert FK uses only global account ID | Schema security review flags missing tenant binding |
| A10 | RLS enabled while DB role holds `BYPASSRLS` | Policy test fails |
| A11 | DB connection retains tenant A session into request B | Context leak test catches it |
| A12 | Async thread retains stale `ThreadLocal` tenant | Authorization test fails |
| A13 | Resource owned by B while body claims tenant A | DB ownership authoritative; denies |
| A14 | Role/scope `invoices:create` revoked | Denies despite valid HMAC tag and fresh nonce |
| A15 | Tenant disabled while idempotency holds cached success | Current authz denies before cached result |
| A16 | Client signs B's resource and sends `X-Admin: true` | Grants no admin privilege |
| A17 | Tenant A guesses B's document object key | Object authz / tenant path guard denies |
| A18 | Full-text search omits tenant filter | Negative test catches result leak |
| A19 | Background job payload has `tenantId=B` submitted by A | Worker distrusts unverified job metadata |
| A20 | Cross-tenant admin action has audited delegation | Passes only under defined policy/scope/route |
| A21 | Error response discloses account's `tenant-beta` owner | Public information-disclosure test fails |
| A22 | One tenant has same `invoiceId` as another tenant | Scoped unique constraints allow independent records |

### 14.4. Replay, Idempotency, Caches, Gateways, and DR

| Test | Scenario | Expected Outcome |
| --- | --- | --- |
| I01 | A claims nonce `N` | Succeeds first time |
| I02 | B claims same `N`, distinct verified tenant | Succeeds in B's namespace |
| I03 | A claims `N` a second time | Replay rejected |
| I04 | A changes `KeyId` keeping nonce `N` | Replay rejected by verified tenant/client |
| I05 | 32 concurrent attempts from A with `N` | At most one atomic winner in scope |
| I06 | Two gateways maintain local replay maps | Integration test catches replay gap |
| I07 | Nonce store times out after valid MAC | Fail closed, business count 0 |
| I08 | Nonce TTL shorter than future skew | Test catches replay within accepted window |
| I09 | A and B use same idempotency key `invoice-902` | Separate namespaces; zero cached result leaks |
| I10 | A retries after key rotation with fresh nonce | Same intent → cached result, no double write |
| I11 | A retries same idempotency key with different amount | Fingerprint conflict; never overwrites |
| I12 | Cache keyed solely by `invoiceId`/idempotency key | Negative test catches cross-tenant cache leak |
| I13 | Cache keyed solely by local `KeyId` | Negative test catches credential secret-owner confusion |
| I14 | Proxy coalesces duplicate tenant headers | Ingress must reject before coalescing |
| I15 | Gateway sees tenant A, backend sees tenant B via forwarded header | Internal context mismatch rejected |
| I16 | Public caller spoofs `X-Verified-Tenant` | Cannot spoof principal |
| I17 | Backend exposed directly bypassing gateway | Network blocks or backend verifies independently |
| I18 | Gateway and backend both claim the same nonce | Test enforces a single replay owner |
| I19 | Multi-region stale key A post-revocation | Key rejected across all verifiers |
| I20 | DR restores A's backup into B due to colliding `KeyId` | Approved owner/AAD check rejects |
| I21 | DR restores credentials yet loses nonce history | Fail closed / drain window or restore state |
| I22 | DR loses idempotency journal after invoice commit | Reconcile / unique effects prevent duplicates |

**Total of 88 numbered test cases:** 22 P, 22 C, 22 A, and 22 I cases. This is a **design matrix**, not a claim that all 88 tests have been executed in a project. The illustrative code verifies a subset; wire-parser, KMS, DB/RLS, and DR tests require an approved integration environment.

### 14.5. Property-Based Tests and Metamorphic Assertions

Systematically generate valid tenant IDs, client IDs, key IDs, raw bodies, and bounded mutations:

- For any tuple `(env, tenant, client, key)`, `CredentialStore` returns only the **trusted owner** or empty—never a different owner despite colliding local IDs.
- For any valid tenant A HMAC request and **any B resource without delegation**, business side effects on B equal 0.
- For any post-signing change to header/path tenant preserving the tag, signature/route consistency fails validation.
- For any post-signing change to body `accountId` preserving the tag, HMAC fails (barring negligible MAC collision probability).
- For any two-tenant identical-nonce input, replay state may accept once in **both verified tenant namespaces** per contract without false cross-tenant collisions.
- For the same verified tenant/client/nonce across differing key IDs, at most one atomic claim succeeds within the accepted window.
- For any idempotency result stored for A, request B never receives A's cached result, even with matching key strings.
- For the same verified principal/operation/idempotency key with a **different intent fingerprint**, the later request hits conflict and produces no new side effect.
- Across any DB pool thread/connection reuse, verified tenant from a prior request never leaks into a subsequent query.
- For any revoked credential or disabled tenant, a mathematically valid MAC yields no new principal.
- On any failover failing to fully restore nonce/credential authority, never fail open.
- For any authorized resource of tenant A, tenant B can never read it via logs, caches, search, exports, queues, or object storage without an explicit cross-tenant grant.

Never assert "every HMAC on two distinct messages produces different tags": HMAC outputs are finite bit strings, so collisions exist mathematically, though forgery odds with full HMAC-SHA256 are negligible under standard threat models. Fuzz testing never replaces threat modeling, cryptographic review, and byte-level signed-component contracts.

### 14.6. Test at the Right Layers, Not Just HTTP 200/401

A complete suite covers:

- **HTTP raw-wire/parser tests:** duplicates, HTTP/1.1/2/3, `Host`/`:authority`, request-smuggling boundaries, encoded paths/queries, body transfer/content encodings.
- **Crypto vectors:** independent HMAC oracle A/B/C, exact canonical bytes, strict Base64URL decoding, constant-time raw comparison.
- **Trusted ownership tests:** composite credential lookup, status, disabled client/tenant, key rotation/revocation, cache invalidation.
- **Business isolation tests:** DB tenant predicates, composite FKs, RLS roles, session/async context clearing, object storage/search/cached responses.
- **Distributed state tests:** concurrent nonce claims, idempotency transactions, queue redelivery, regional failover, backup-restore rollbacks.
- **Observability tests:** zero leaks of raw secrets/full signatures/bodies; separating claimed from verified tenant; alerts and access controls.

Every failed request must assert **zero unauthorized side effects**; specifically, test C must prove HMAC succeeded and business authorization denied, rather than letting the test "pass" merely because replay blocked it before reaching authorization.

## 15. Real-World Scenarios: Detecting and Fixing Tenant Confusion

### A. "`X-Tenant-Id=tenant-beta` with `tenant-acme`'s Credential"

Client A has a signed request for `tenant-acme`. The caller changes `X-Tenant-Id` to `tenant-beta`, keeps A's signature, and hopes the verifier looks up the secret by the shared KeyId.

**Analysis:** The tenant ID is signed into the canonical request alongside the raw path. Editing only the header triggers a header/path mismatch rejection. Editing both path and header while keeping the signature triggers an HMAC mismatch. The verifier looks up exact `(env, tenant, client, key)` and takes ownership from the trusted record—never trying A's secret for B.

**Lesson:** The tenant selector is unauthenticated; only the credential owner after MAC/timestamp/nonce becomes the verified tenant.

### B. "Tenant A's HMAC Is Valid, Yet Wants to Invoice B's Account"

`tenant-acme/billing-svc` sends a valid HMAC for body `{"accountId":"acct-b7"}`; that account belongs to `tenant-beta`.

**Analysis:** This is **vector C**. Do not treat the signature as invalid; authentication rightly succeeds for A, while **business authorization** must deny because the trusted resource owner is B. The repository must query by verified tenant/account, check scopes, and isolate transactions; invoices created for B equal **0**.

**Lesson:** Body integrity guaranteed by HMAC **does not** equate to permission to access any resource named inside the body.

### C. "Two Tenants Share Identical `billing-svc/key-2026-b`"

Tenants A and B both use the strings `billing-svc/key-2026-b` as client ID and local key ID; each tenant holds an independent secret.

**Analysis:** This is valid when the namespace is `(environment, tenant, client, key)`. Bugs arise when databases, caches, or secret managers look up solely by `KeyId` or `clientId+KeyId` and pull the wrong record. Enforce exact composite keys, owner bindings, immutable key versions, and distinct HMAC tests for A and B.

**Lesson:** KeyId uniqueness must be defined at the right scope; a local ID carries no intrinsic tenant identity.

### D. "Signing the Tenant Header While All Tenants Share One Secret"

A team still uses `GLOBAL_HMAC_SECRET` across `tenant-acme` and `tenant-beta` while placing `X-Tenant-Id` in signed headers.

**Analysis:** Client A knowing shared secret `S` can compute a **new HMAC** with `x-tenant-id:tenant-beta` and B's path. Signing the tenant stops **attackers without `S`** from altering requests, yet offers no protection when B shares `S`. Provision independent secrets per tenant/client/purpose, revoke the global secret, and enforce a migration deadline.

**Lesson:** Signed tenant context and secret isolation **are both mandatory**.

### E. "Gateway Selects Tenant by Host, Backend Selects by Header"

The gateway routes `tenant-acme.api.example.test` to cluster A, while the backend trusts `X-Tenant-Id: tenant-beta` and opens B's DB connection.

**Analysis:** Two trust boundaries rely on two different tenant sources. A contract must define which host/path/header is signed alongside consistency checks; the backend must obtain **verified tenant** from HMAC or a trusted assertion rather than picking headers by implicit precedence. Caller-sent Host/forwarded headers are not authenticated context.

**Lesson:** Routing differs from authentication; a routing hint must never become data-access authorization.

### F. "Two `X-Tenant-Id` Headers: Gateway and Backend Pick Differently"

An HTTP request carries:

```http
X-Tenant-Id: tenant-acme
x-tenant-id: tenant-beta
```

The gateway reads the first value; the backend reads the last value.

**Analysis:** Field names are case-insensitive, so these are **duplicate occurrences** of one signed header. Reject **before** the framework/proxy coalesces them, rather than trying normalizations or first/last rules that may diverge across layers. Apply the same rule to `X-Client-Id`, `X-Key-Id`, `X-Signature`, and ambiguous authorities.

**Lesson:** Parser disagreement can turn a request whose canonical HMAC passed at one layer into a different request at the next layer.

### G. "RLS Is Enabled, So Tenant Filtering in SQL Isn't Needed"

The DB has policy `tenant_id=current_setting('app.verified_tenant')`, yet the application runs under a privileged role with `BYPASSRLS` or the connection pool retains the previous request's tenant setting.

**Analysis:** RLS can be bypassed or read stale context. Set the tenant **from the verified principal** inside a transaction-local scope, run with a non-bypass role, and verify clearing/resetting upon connection reuse. Tenant predicates in queries and foreign keys remain essential defense in depth.

**Lesson:** RLS is an additional defense layer, not magic turning self-asserted headers into trusted ownership.

### H. "Client A Receives Tenant B's Cached Response"

Cache `invoiceCache["inv-902"]` holds B's result; A requests an invoice with the same ID and receives the cached object right after an `isAuthenticated` check.

**Analysis:** The cache key lacks the tenant; authenticated principal A has no right to view B's data. Caches must scope by environment, verified tenant, and resource, and check current authorization before serving data. Shared CDN responses carrying private data need `no-store` or tested verified cache separation.

**Lesson:** Tenant isolation must extend to caches and response paths, not only database writes.

### I. "Same Idempotency Key, Different Tenants, Wrong Result Returned"

Tenants A and B both send `X-Idempotency-Key: invoice-902`, and the server looks up solely by that key string.

**Analysis:** If A created the first record, B may receive A's outcome or a false conflict. Idempotency keys require scope `(environment, verifiedTenant, verifiedClient, operation, key)`. When A rotates KeyId, the scope stays unchanged; the same business intent deduplicates to prevent double invoicing/charging.

**Lesson:** Idempotency does not manage tenant identity automatically; its namespace must derive from the verified principal.

### J. "Worker Receives a Job with `tenantId=B` and Executes It for B"

Tenant A's HMAC request creates a job, and the queue message contains `tenantId=tenant-beta` injected by the caller. The worker uses a DB role with multi-tenant access and creates an invoice for B.

**Analysis:** The worker is a **confused deputy**. Take tenant context from a trusted authorized transaction/outbox record, authenticate the publisher, verify account ownership, and run tenant-scoped DB operations. Never accept `tenantId` from an untrusted message as principal, even if the message passes schema validation.

**Lesson:** Trusted identity needs provenance and propagation across asynchronous boundaries.

### K. "Revoking Tenant A's `key-b` Also Locks Out Tenant B"

A runbook runs `UPDATE tenant_credentials SET key_state='REVOKED' WHERE key_id='key-2026-b'`, impacting every tenant sharing that local KeyId.

**Analysis:** Revocation must include the full `environment/tenant/client/key` scope; check affected row counts, cache invalidations, and canary tests confirming A's key is rejected while B's key stays operational. Secret managers, backups, and audits must use the same namespace.

**Lesson:** Key rotation and revocation are tenant-scoped operations, never global updates by local ID.

### L. "Restoring A's Backup into Credential B"

An old backup of tenant A contains a valid encrypted secret with local name `key-2026-b`. An operator imports it into tenant B because B has the same key ID.

**Analysis:** Encrypted backups must bind metadata/AAD to environment/tenant/client/key/version and an approved restore target; restore into quarantine and verify current ownership/revocation independently. A valid AES-GCM tag does not mean the restore target is right or that the key is still `ACTIVE`.

**Lesson:** Backup/DR must preserve tenant ownership and anti-rollback, not merely decrypt cleanly.

### M. "Legitimate Request Returns 200 Yet Backend Reads from Another Tenant"

The gateway verifies HMAC for A and sends `X-Verified-Tenant: tenant-acme`. An Internet caller sends the same header name, or the backend has a direct public route trusting that header.

**Analysis:** The backend must trust identity solely from a **trusted authenticated gateway/security context**, strip client-supplied identity headers, and block direct-backend bypasses. Resource authorization and DB tenant predicates must still run. Never treat `200` as proof of isolation if execution occurred in the wrong namespace.

**Lesson:** Propagating principals requires a real security boundary, not a header named "Verified."

### N. "Switching Tenants in Request Body Because the Key Has Admin Privileges"

An admin client of tenant A sends `{"tenantId":"tenant-beta","accountId":"acct-b7"}`, and the system treats every key prefixed with `admin-` as cross-tenant capable.

**Analysis:** Key ID naming conventions are not authorization scopes. If the product supports delegated cross-tenant operations, enforce **explicit role/action/resource authorization**, audited delegation, a contract for signed target tenant/operation, and bounded permissions. Never unlock privileges via `X-Admin` headers or `KeyId` prefixes.

**Lesson:** Legitimate cross-tenant access must be a **policy-governed exception**, never a side effect of arbitrary input.

## 16. Checklist for Implementing "Preventing Tenant Confusion"

### 16.1. Identity and HTTP–HMAC Boundary

- [ ] Explicitly separate **claimed tenant**, signed route tenant, credential owner tenant, and resource owner tenant as values with distinct provenance.
- [ ] Pick rules for identifying the tenant in HTTP (path/header/host) under **one protocol contract**; no implicit precedence if sources conflict.
- [ ] When tenant appears in both path and header, **require exact equality** per grammar and reject mismatches before minting a principal.
- [ ] HTTP ingress rejects duplicate signed headers, `obs-fold`/CRLF, invalid IDs/sizes, and ambiguous `Host`/`:authority` **before coalescing**.
- [ ] Canonical method, raw path, raw query, trusted authority, selected headers, and body digest reflect **the exact request actually processed**.
- [ ] `TenantId`, `ClientId`, and `KeyId` are signed in canonical HMAC input, with version/domain covered by independent golden vectors.
- [ ] Tenant/client/key IDs have strict ASCII grammars, lengths, and casing; never silently lowercase values or decode encoded slashes differently across layers.
- [ ] Environment comes from trusted server config/routes, never from a caller-controlled authoritative environment header.
- [ ] Verifier looks up **exactly one** credential by `(environment, tenant, client, key)` or globally unique KeyId with equivalent owner binding.
- [ ] Raw HMAC secrets are **independent per tenant/client/purpose**; never use a global shared secret or copy across environments.
- [ ] Record owner tenant/client match selectors; key `ACTIVE`/`VERIFY_ONLY` per policy, algorithm, `notBefore`/`expiresAt`, and tenant status are all valid.
- [ ] Full 32-byte HMAC-SHA256 tag strictly decoded from unpadded Base64URL and compared via `MessageDigest.isEqual`; no truncated tags.
- [ ] Timestamp and nonce are signed; freshness checked with a trusted clock, and nonce claimed **atomically after MAC/time**.
- [ ] Mint `VerifiedPrincipal` solely from **the trusted record after authentication**; never set `TenantContext` from raw headers.
- [ ] On credential/KMS/nonce store failures, **fail closed**; never try global/default/other-tenant keys or grant temporary principals.

### 16.2. Authorization and Storage Isolation

- [ ] Business authorization checks **action, scope, current policy, and resource ownership** for the verified tenant/client before side effects.
- [ ] No unscoped `findByAccountId`/`findByInvoiceId` over multi-tenant data; queries enforce verified tenant predicates or equivalent isolation.
- [ ] Account/invoice/idempotency tables carry composite tenant/environment keys, FKs, and unique constraints blocking cross-tenant inserts.
- [ ] Tenant ownership checks and business write/idempotency reservations live inside a consistency boundary/transaction preventing TOCTOU.
- [ ] Use RLS where appropriate without neglecting role privileges, `BYPASSRLS`/superuser/owner semantics, and transaction-local tenant context.
- [ ] DB connection pools never leak tenant settings across requests; `ThreadLocal`/reactive/async contexts have clearing/propagation tests.
- [ ] Cached results are returned **after current authorization**, not solely from an older authentication.
- [ ] Cache keys include `environment + verifiedTenant` and resource; credential caches include full tenant/client/key + record generation.
- [ ] Object storage, search indexes, exports, BI/report endpoints, and pagination enforce tenant isolation at the proper layer.
- [ ] Queue events/jobs store trusted tenant provenance or references to authorized transactions, never trusting caller-supplied `tenantId`.
- [ ] Post-auth rate limits/quotas track verified tenant/client/operation per policy; changing `keyId` cannot bypass quotas.
- [ ] Cross-tenant admin/delegated access exists solely through **explicit policy and auditing**, never via `KeyId` names, role headers, or `isAuthenticated()`.

### 16.3. Replay, Idempotency, Gateways, and Operations

- [ ] Replay namespace is `(environment, verifiedTenant, verifiedClient, rawNonce)`, never reset on `KeyId` rotation; atomic across replicas.
- [ ] Nonce TTL covers the full signed timestamp window, future skew, and safety margin; outages or unknown claim results fail closed.
- [ ] Idempotency scope is `environment + verifiedTenant + verifiedClient + operation + key`; retries with a new `KeyId` cause no double effects.
- [ ] A and B sharing an idempotency key or invoice ID never leak results across tenants; same principal with altered intent triggers a fingerprint conflict.
- [ ] Gateways/proxies across HTTP/1.1/2/3 preserve signed values and original trusted authority; never treat untrusted `X-Forwarded-Host`/`X-Original-URI` as canonical truth.
- [ ] When the gateway verifies, it propagates the principal via an **authenticated internal security context**, strips forged forwarded headers, and blocks direct backend bypasses.
- [ ] Gateway and backend never double-claim nonces; designate one replay owner and an internal assertion contract.
- [ ] Revocation/rotation updates the exact full tenant credential scope, with cache invalidation and negative canary tests across all regions.
- [ ] Backups/restores bind tenant/client/key/version and never auto-activate an old `ACTIVE` snapshot when the current key is `REVOKED`.
- [ ] DR recovers/reconciles nonces/idempotency/ledger, RLS/DB roles, gateway policies, and trusted clocks before opening traffic.
- [ ] Logs/metrics separate claimed, verified, and resource tenants, protect secrets/tags/bodies, and bound metric label cardinality.
- [ ] Incident drills verify client A cannot obtain principal B, read resource B, receive B's cached response, or trigger side effects in B.

### 16.4. Minimum Test Evidence Before Release

- [ ] Golden A/B/C match: 13 canonical lines, 343 bytes, raw body SHA-256, and full Base64URL HMAC tags.
- [ ] A and B share local `billing-svc/key-2026-b`, yet have **distinct secrets and verified tenants**.
- [ ] **C has a valid HMAC for `tenant-acme`**, yet `acct-b7` is denied by resource authorization; **0 side effects**.
- [ ] Header/path tenant mismatch, duplicate signed headers, owner mismatch, cross-tenant tag substitution, and revoked keys are all rejected.
- [ ] Replaying A's `N` does not affect B (distinct verified tenant), yet replaying `N` in A or in A post-key-rotation is rejected.
- [ ] Identical idempotency keys in A and B leak no cached outcomes; retrying A with a new key preserves a single business effect.
- [ ] Queries, caches, queues, jobs, search, and object storage paths all have tenant-scoped negative tests—not just HTTP authn unit tests.
- [ ] Multi-region nodes agree on revocation and replay state; gateways and backends never interpret the tenant differently.
- [ ] All failed authn/authz paths produce **zero unauthorized business effects** and accurate audits.
- [ ] No legacy global-key fallback or route bypass grants permissions from a claimed tenant header.

**Conclusion:** *Preventing tenant confusion* means protecting a **chain of trust boundaries**, not merely adding `X-Tenant-Id` to a request. A secure HTTP-HMAC system must sign tenant/path alongside `ClientId`, `KeyId`, and request semantics; look up credentials by exact environment/tenant/client/key; and derive the **verified tenant from the trusted owner**. After authentication, business services must verify **resource ownership and current authorization within the same namespace**, while nonces, idempotency, caches, databases/RLS, queues, gateways, and disaster recovery maintain that tenant scope end-to-end. **Vector C underscores the essential truth: a valid HMAC for tenant A is never a license to act on tenant B's resources.**

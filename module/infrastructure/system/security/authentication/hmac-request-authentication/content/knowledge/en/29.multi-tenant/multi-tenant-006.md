# Tenant Rotation

## 1. What Is Tenant Rotation in an HMAC System?

A **multi-tenant** API platform can serve many independent organizations on the same gateway cluster, verifiers, databases, and secret manager. Each tenant can register **multiple client applications**; each application signs HTTP requests with **its credential's own shared secret**.

**Tenant rotation** is the process of **replacing or revoking HMAC credentials belonging to a single tenant under a centralized policy**, while leaving keysets and permissions of tenants outside the campaign untouched.

```text
HMAC API Platform
|
+-- tenant-42 (Organization A)
|   |
|   +-- client-api     -> k-2026-10 (VERIFY_ONLY)
|   |                  -> k-2026-11 (CURRENT_SIGNER)
|   |
|   +-- client-batch   -> k-2026-10 (VERIFY_ONLY)
|                      -> k-2026-11 (CURRENT_SIGNER)
|
+-- tenant-99 (Organization B)
    |
    +-- client-api     -> k-2026-11 (CURRENT_SIGNER, DIFFERENT KEY)
```

In this example, **tenant-42** is rotating keys for two clients while **tenant-99** remains unchanged. The two tenants even reuse the literal strings `client-api` and `k-2026-11`, yet they **must never confuse each other's key material, identity, or permissions**.

The **"Tenant rotation"** lesson, in the **Multi-tenant** chapter of module **`SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`**, focuses on designing HTTP request authentication with HMAC using a shared secret and a canonical request covering method, URI, headers, or body per the signing contract; verifying signatures, preventing replay with timestamps/nonces, managing key rotation, testing proxies/gateways, and separating authentication from authorization.

**Learning objectives:**

- Distinguish **tenant**, **client**, **credential**, **key version**, **authenticated principal**, and **business resource**.
- Recognize why a **tenant-wide rotation campaign** does not imply sharing one secret across all clients of a tenant.
- Design a namespace/key resolver keyed by `(tenantId, clientId, environment, purpose, keyId)` to prevent cross-tenant key confusion.
- Bind tenant identity, client ID, and key ID into the **signed canonical request**.
- Orchestrate multiple child rotations safely: provisioning, proof-of-possession, cutover, grace, revocation, and rollback.
- Protect **atomic state transitions within each keyset** and manage multi-client campaign state.
- Test Java 17, HMAC-SHA-256, timestamps/nonces, caches, multi-region setups, gateways, IAM, and authorization.
- Build runbooks for planned rotation and emergency tenant compromise.

**Highest invariant:** rotating `tenant-42` **must never** use `tenant-99`'s keys, alter `tenant-99`'s keyset, or grant a principal authenticated for `tenant-42` read access to `tenant-99` resources.

## 2. Distinguishing Tenant, Client, Keyset, and Principal

These concepts are often lumped together under "customer," causing design flaws:

| Concept | Example | Meaning |
| --- | --- | --- |
| Tenant | `tenant-42` | Organizational, isolation, and policy scope |
| Client/application | `client-api` | A sender registered by a tenant |
| Credential | `tenant-42/client-api/k-2026-11` | One shared secret version and its metadata |
| Keyset | List A/B for `client-api` | Key versions within the same sender scope |
| Principal | `svc-payments-42` | Identity confirmed after HMAC verification |
| Business resource | `merchantId=m-42` | Resource subject to authorization |
| Rotation campaign | `rot-tenant-42-2026-11` | A request coordinating replacement of multiple credentials |
| Child rotation | `client-api:A→B` | A state transition of one keyset |

A tenant **can have multiple clients**, and an external client name **can collide** across tenants. Therefore, a `clientId` does not inherently uniquely identify a principal platform-wide.

### 2.1. "Tenant Rotation" Has Two Distinct Architectures

**Model A: per-client secret within each tenant (default in this lesson).**

```text
tenant-42/client-api    -> secret-A, secret-B
tenant-42/client-batch  -> secret-C, secret-D
tenant-99/client-api    -> secret-E
```

A `tenant-42` campaign requires **multiple child rotations**. This is the preferred choice when clients need independent identities, audits, and revocation.

**Model B: strictly one tenant-level caller/credential.**

If an entire tenant has only one trusted gateway/backend sender signing for the whole organization, a tenant-level keyset may exist. However, that represents **one principal authorized to sign for the tenant** with clear privileges—not issuing the same raw secret to multiple independent clients by default.

If multiple applications share **one tenant-wide secret**, any application that leaks it can generate valid MACs impersonating any other application unless additional authorization controls exist. Exposure expands to **the entire tenant**, requiring a dedicated threat model and permission boundaries.

### 2.2. Tenant ID in a Request Is Not Yet an Authenticated Identity

```http
X-Tenant-Id: tenant-42
X-Client-Id: client-api
X-Key-Id: k-2026-11
```

All three headers are **caller-asserted** and **untrusted** until the MAC matches. They only narrow key lookup. The verifier needs the key record for the exact tenant/client and establishes the authenticated principal only after full signature verification.

## 3. Threat Model Specific to Tenant Rotation

Several risks intensify when multiple tenants share infrastructure:

| Threat | Scenario | Defense |
| --- | --- | --- |
| **Cross-tenant key lookup** | Two tenants share `client-api/k-2026-11` | Full scope in catalog and caches |
| **Tenant spoofing** | Caller edits `X-Tenant-Id` after signing | Bind tenant ID in canonical MAC and check record ownership |
| **Tenant routing confusion** | Header says `tenant-42`, path says `tenant-99` | Reject mismatch before business operations |
| **Global key reuse** | One secret issued to all tenants | Independent key material per credential |
| **Cross-tenant operator action** | `tenant-42` admin rotates `tenant-99`'s key | RBAC/ABAC scoped to target tenant |
| **Campaign mass failure** | Swapping every child key simultaneously | Canaries, quotas, retries, grace, staged rollout |
| **Mixed-tenant cache collision** | Cache keyed only by `keyId` | Namespace by tenant/client/purpose/key version |
| **Stale revocation** | Region still accepts leaked secret | Revocation SLA, invalidation, or stronger checks |
| **KMS confused deputy** | Secret locator built directly from tenant header | Trusted catalog + IAM-scoped reads |
| **Replica race** | Two regions activate two current keys for one scope | Conditional updates, fencing / single authority |
| **Tenant membership drift** | New client registers mid-campaign | Snapshots + event handling / late-join policy |
| **Cross-key replay** | Same nonce reused with key B after A | Replay scoped by stable authenticated identity |
| **Cross-key idempotency** | Retry after rotation treated as new operation | Business idempotency never scoped by key ID |
| **Tenant data leakage** | Valid `tenant-42` HMAC reads `tenant-99` merchant | Business authorization after authentication |
| **Backup restores old key** | Snapshot restores revoked key as active | Authoritative revocation ledger / reconciliation |

A compromised HMAC secret can still sign **new requests** with unused timestamps and nonces. Replay protection does not cure key compromise; you must **revoke that key** per policy.

## 4. What Must the Tenant Scope Model Bind?

This lesson adopts an **explicit namespace**:

```text
KeyScope = (
    tenantId,
    clientId,
    environment,
    purpose
)

KeyVersion = (
    KeyScope,
    keyId,
    immutableSecretReference,
    principalId,
    state,
    verifyWindow,
    version
)
```

Examples:

```text
(tenant-42, client-api, PRODUCTION, PAYMENT_REQUEST_AUTH, k-2026-11)
(tenant-42, client-batch, PRODUCTION, PAYMENT_REQUEST_AUTH, k-2026-11)
(tenant-99, client-api, PRODUCTION, PAYMENT_REQUEST_AUTH, k-2026-11)
```

**Three distinct tuples** even though the key ID matches. The catalog must return **the record owning that exact scope**, never using a standalone key ID as authority.

### 4.1. Client IDs Unique Only Within a Tenant

Even if a product mandates globally unique `clientId` values (allowing simpler indexing), the verifier **must still check** that the key record belongs to the request's exact tenant and purpose.

Never use `Map<String, byte[]> secretByKeyId` across multiple tenants. A proper cache key includes at least:

```text
cacheKey = (tenantId, clientId, environment,
            purpose, keyId, immutableKeyVersion)
```

### 4.2. Environment and Purpose Decided by the Server

For example, a production payment endpoint requires:

```text
environment = PRODUCTION
purpose = PAYMENT_REQUEST_AUTH
```

Never let clients set `X-Environment: staging` to make the production verifier look up staging keys, or `X-Purpose: admin` to fetch keys provisioned for another role. Those scopes come from **trusted server route/service config**.

### 4.3. Is the Tenant from URL or Host Inherently Trustworthy?

URL/path/host values chosen by the caller **remain client-controlled data**. Still, they can serve as **routing inputs** if the HTTP stack/gateway parses them safely and the verifier **binds the canonicalized path/host to the signed tenant ID and key owner**.

Flow:

```text
Public route /v1/tenants/tenant-42/payments
  -> extract routeTenantId = tenant-42
  -> require X-Tenant-Id = tenant-42
  -> find candidate key under tenant-42/client-api
  -> verify HMAC signs path + tenantId + clientId + keyId
  -> establish principal from trusted key record
  -> authorize resource ownership in tenant-42
```

Do not treat a route match as **authenticated tenant identity**; the route only selects the target, while MAC and authorization enforce identity and permission.

## 5. A Tenant-Wide Campaign Does Not Mean One Tenant-Wide Transaction

`tenant-42` may have 100 clients. A key rotation campaign must handle **100 child rotations**, each with its own sender rollout, secret delivery, approval, and grace window.

```mermaid
flowchart TD
    A[Tenant rotation campaign tenant-42] --> S[Snapshot target clients]
    S --> B[client-api: A→B]
    S --> C[client-batch: C→D]
    S --> D[client-report: E→F]
    B --> E[Child progress/audit]
    C --> E
    D --> E
    E --> F{All child rotations complete?}
    F -- No --> G[Retry/reconcile/alert per client]
    G --> E
    F -- Yes --> H[Campaign COMPLETED]
```

**Invariant:** within **each client scope**, the current signer swaps **atomically**; however, **you cannot assume a single atomic transaction** spanning the whole tenant, all secret stores, sender applications, and two regions.

If policy mandates "every client stops using the old key at the exact same instant," an authoritative **tenant policy barrier** (such as a tenant-wide minimum accepted key epoch or explicit revocation set) is required, along with accepting availability trade-offs. That is a distinct policy that must be designed and tested separately.

### 5.1. Campaign State and Child State Are Separate

| Campaign State | Meaning |
| --- | --- |
| `PLANNED` | Request received, not yet started |
| `PREPARING` | Taking client snapshot and provisioning key versions |
| `ROLLING_OUT` | Some clients have cut over |
| `GRACE` | New current keys active; old keys verified per policy |
| `PARTIAL_FAILED` | Some child operations failed; requires reconciliation |
| `COMPLETED` | All target clients met exit criteria |
| `CANCELLED` | No new child actions spawned; already active children need explicit policy |
| `EMERGENCY_REVOKE` | Prioritizes invalidating compromised keys |

A `COMPLETED` campaign **does not prove** every node received revocations unless acceptance/propagation tests confirm it. Define clear exit criteria covering caches, telemetry, and grace policies.

### 5.2. Snapshot Target Clients or Dynamic Discovery?

If a campaign snapshots clients `ACTIVE` at start time:

```text
snapshot at T0: client-api, client-batch
T1: tenant-42 registers client-new
```

You need a policy for **late joiners**:

- `client-new` is provisioned **only with a key from the new policy/epoch**.
- Or a controlled child rotation is added to the campaign for it.
- Never accidentally hand `client-new` an "old secret" because a catalog default still points to an old tenant-wide key.

Store the **campaign membership snapshot, generation/epoch, and post-T0 events** for reconciliation.

## 6. Key Version Lifecycle Within Each Tenant–Client Scope

Illustrative profile:

```mermaid
flowchart LR
    P[PENDING] --> R[READY]
    R --> C[CURRENT_SIGNER]
    C --> V[VERIFY_ONLY]
    V --> E[EXPIRED]
    P --> A[ABORTED]
    R --> A
    C -- compromised --> X[REVOKED]
    V -- compromised --> X
```

| Key State | Can Sender Pick It to Sign New Requests? | Does Verifier Accept It? |
| --- | --- | --- |
| `PENDING` | No | No |
| `READY` | No | No under this profile |
| `CURRENT_SIGNER` | Yes if valid | Yes if valid |
| `VERIFY_ONLY` | No per signing policy | Yes during grace window |
| `EXPIRED` | No | No |
| `REVOKED` | No | **No**, even during grace |

### 6.1. Current Signing Key vs Verify-Eligible Keys

During cutover:

```text
tenant-42/client-api
  k-2026-11 -> CURRENT_SIGNER
  k-2026-10 -> VERIFY_ONLY

new signing selection: k-2026-11
accepted for verification (grace): k-2026-10, k-2026-11
```

`VERIFY_ONLY` **does not stop** someone holding the old secret from computing new MACs while the server still verifies it. Therefore grace periods must be bounded and **inappropriate when the old key is confirmed compromised**.

### 6.2. Key Window and Request Freshness Are Two Separate Conditions

```text
key eligible:   verifyFrom <= serverNow < verifyUntil
request fresh:  serverNow - 300 <= signedTimestamp <= serverNow + 60
```

Never evaluate key validity using the signed timestamp. Even with a valid MAC and a freshness-valid request, a key that is **`REVOKED` or past `verifyUntil`** is rejected at the verifier's decision time.

## 7. Planned Tenant Rotation Workflow: Old Key A → New Key B

Suppose `tenant-42` has two clients `client-api` and `client-batch`. Each client receives its **own new secret**:

```text
tenant-42/client-api:
  A = k-2026-10  -> VERIFY_ONLY
  B = k-2026-11  -> CURRENT_SIGNER

tenant-42/client-batch:
  C = k-2026-10  -> VERIFY_ONLY
  D = k-2026-11  -> CURRENT_SIGNER

tenant-99/client-api:
  E = k-2026-11  -> CURRENT_SIGNER (unchanged)
```

A safe plan:

1. **Authorize operator** to act on `tenant-42`, disallowed from targeting `tenant-99`.
2. Create a stable `rotationCampaignId`; snapshot client list and scopes.
3. For **each child scope**, generate a new key ID/version and a **32-byte raw secret from a CSPRNG**.
4. Store secrets B/D in the secret manager with **trusted tenant-scoped locators**.
5. Record keys in catalog as `PENDING/READY`; never `ACTIVE` before material/readiness checks pass.
6. Deliver each secret to **the exact sender** of that child scope over a protected channel, verifying enrollment or acknowledgement.
7. Prewarm/verify verifier readiness per region using golden/canary HMAC signatures.
8. Execute **atomic CAS** per child current signer `A→B`, `C→D`, transitioning old keys to `VERIFY_ONLY`.
9. Client apps sequentially switch to signing new requests with B/D; server accepts old keys within bounded grace.
10. Monitor old-key request rates, bad MACs, and key lookup errors by tenant/client.
11. After grace ends, expire/revoke A/C and invalidate caches across all verifier nodes.
12. Reconcile campaign child states; mark `COMPLETED` only when exit criteria pass.

### 7.1. Why Not "Rotate Everything at Once" with One `UPDATE`?

```sql
-- ANTI-PATTERN: blindly updating the entire table.
UPDATE hmac_key_version
SET state = 'REVOKED'
WHERE state = 'CURRENT_SIGNER';
```

Omitting `tenant_id`, `environment`, `purpose`, and `key_version` revokes **every tenant**, potentially taking down the entire API.

Even with `WHERE tenant_id='tenant-42'`, revoking all old keys before apps receive new secrets can cause a major outage. Use **staged child operations** and explicit tenant-specific policies.

### 7.2. Never Overwrite the Secret Under the Same Key ID

If `client-api` uses A while the server overwrites A's bytes with B under the same `keyId`, senders that have not yet picked up B still sign with A and hit HMAC mismatches. Use **a new key ID/version, an immutable secret locator, and a cutover timeline**.

### 7.3. Server Readiness Does Not Mean All Senders Have Switched

Even once key B is provisioned on the server, some client workers may still use A. Grace windows and telemetry are required; never assume a catalog CAS simultaneously updates every external sender process.

## 8. Tenant-Specific Catalog and Authoritative Current Pointer

A relational design separating **key versions** from **current selection**:

```sql
-- Pseudo-SQL; adapt data types and migrations to your actual DB.
CREATE TABLE tenant_hmac_key_version (
    tenant_id        VARCHAR(100) NOT NULL,
    client_id        VARCHAR(100) NOT NULL,
    environment      VARCHAR(40)  NOT NULL,
    purpose          VARCHAR(80)  NOT NULL,
    key_id           VARCHAR(100) NOT NULL,
    principal_id     VARCHAR(100) NOT NULL,
    algorithm        VARCHAR(40)  NOT NULL,
    state            VARCHAR(40)  NOT NULL,
    secret_locator   VARCHAR(500) NOT NULL,
    verify_from      TIMESTAMP NOT NULL,
    verify_until     TIMESTAMP NOT NULL,
    version          BIGINT NOT NULL,
    PRIMARY KEY (
        tenant_id, client_id, environment, purpose, key_id)
);

CREATE TABLE tenant_hmac_signing_scope (
    tenant_id        VARCHAR(100) NOT NULL,
    client_id        VARCHAR(100) NOT NULL,
    environment      VARCHAR(40)  NOT NULL,
    purpose          VARCHAR(80)  NOT NULL,
    current_key_id   VARCHAR(100) NOT NULL,
    scope_version    BIGINT NOT NULL,
    PRIMARY KEY (tenant_id, client_id, environment, purpose)
);
```

**Production also needs** foreign keys/composite ownership, tenant membership checks, indexes, algorithm constraints, UTC time types, audit/outboxes, secret reference versions, a revocation ledger, transaction isolation, and admin authorization.

**Never** store raw plaintext shared secrets in the catalog. Use secret references or crypto-service MAC handles.

### 8.1. Catalog Invariants

For every `(tenantId, clientId, environment, purpose)`:

- At most **one authoritative current signing pointer**.
- The pointer references a `keyId` belonging to that scope in `CURRENT_SIGNER` state and eligible to verify.
- `VERIFY_ONLY` keys have explicit grace deadlines.
- `PENDING`/`READY`/`REVOKED` keys never verify production requests.
- Key material for a version **is never mutated under the same key ID**.
- Campaign state must never replace the key catalog/secret store as source of truth.

### 8.2. Per-Scope CAS, Without Locking Other Tenants

Example update expecting current A and scope version 12:

```sql
UPDATE tenant_hmac_signing_scope
SET current_key_id = :new_key_id,
    scope_version = scope_version + 1
WHERE tenant_id = :tenant_id
  AND client_id = :client_id
  AND environment = :environment
  AND purpose = :purpose
  AND current_key_id = :expected_old_key_id
  AND scope_version = :expected_version;
```

If updated rows = **0**, check conflict/reconciliation rather than retrying with **last-write-wins**.

The mutation must occur in the same transaction as updating the old/new key states, or via an authoritative current-pointer mechanism with equivalent consistency. **CAS on `tenant-42/client-api` must never lock or alter `tenant-99/client-api`**.

### 8.3. Concurrent Campaigns Within One Tenant

Suppose operators P and Q launch campaigns simultaneously:

```text
P: tenant-42/client-api A -> B, expected scopeVersion=12
Q: tenant-42/client-api A -> C, expected scopeVersion=12
```

Only one CAS wins. The losing operation **must not "self-heal" by overwriting** the published key. Re-read the current pointer and abort, reconcile, or seek approval.

Two child rotations for **different client scopes** can run concurrently if backend/secret-manager quotas allow. A global lock across the entire campaign is not strictly necessary.

## 9. Transaction Boundaries Between Database, Secret Manager, and Sender

A single child rotation touches at least:

```text
Catalog metadata DB
   |
   +-- secret manager/KMS/HSM
   |
   +-- external client application(s)
   |
   +-- verifier caches (multiple regions)
   |
   +-- rotation campaign/audit ledger
```

One SQL transaction **cannot** span the secret manager, key recipients, and caches in every region.

### 9.1. Failure Points

| Failure Point | Observed State | Recovery |
| --- | --- | --- |
| Crash after `PENDING` insert, before secret put | Catalog has key with no material | Idempotent retry or cleanup/`FAILED` |
| Secret put succeeds, catalog update fails | Orphan secret B | Reconcile via operation ID / trusted locator |
| Secret delivered, ack lost | Unknown if client received it | Challenge/reenrollment/reissue policy |
| CAS commits, response lost | Unknown if cutover won | Query current pointer + operation journal |
| B `CURRENT` in catalog, region cache stale | Region rejects B | Retry/fail closed, invalidate/prewarm |
| A `REVOKED`, stale cache node | Node risks accepting A | Strong invalidation/fencing/quarantine per SLA |
| Campaign cancelled after some child cutovers | Tenant in mixed state | Keep completed child states; never blindly roll back |

### 9.2. Idempotency of Rotation Operations

Use `rotationCampaignId` for the campaign and `childRotationId` for each scope:

```text
campaignId = rot-tenant-42-202611
childId    = rot-tenant-42-202611:client-api

Unique(tenantId, campaignId)
Unique(tenantId, childId)
```

When the HTTP control-plane API times out, retry with **the same operation ID** to read state and resume the idempotent step. Never generate a brand-new key C/D on every retry if key B was already provisioned.

For lost secret deliveries, avoid exposing unlimited plaintext `GET secret` endpoints; use bounded escrow or revoke the pending key and generate a new one.

### 9.3. No Default "All-or-Nothing" for a Tenant Campaign

When 99 of 100 clients succeed and 1 fails, rolling back all 99 can **introduce more risk**. One option is `PARTIAL_FAILED`, recording which child did not cut over and reconciling it separately.

If compliance requires simultaneous tenant-wide cutoff, use an **authoritative tenant-wide deny-before epoch** or revocation list with matching consistency and an availability plan; never assume a campaign flag provides that by itself.

## 10. Secret Storage and Multi-Tenant Admin Permissions

### 10.1. Each Credential Should Have Its Own Secret Material

**Default recommendation:** the raw HMAC key for `tenant-42/client-api` is completely distinct from `tenant-42/client-batch` and `tenant-99/client-api`.

```text
vault://production/tenant-42/client-api/k-2026-11   -> random key B
vault://production/tenant-42/client-batch/k-2026-11 -> random key C
vault://production/tenant-99/client-api/k-2026-11   -> random key D
```

These paths are only **illustrative secret references**, never strings a user can pass directly to a secret-read API. The server-side catalog creates/approves locators, and workload IAM restricts access.

### 10.2. Should HMAC Keys Be Derived from a Tenant Master Key?

Derivation designs using **HKDF with separated context/salt/info** exist, yet constitute **a separate protocol/architecture needing its own threat model**. If the tenant master leaks, many derived child keys are exposed, and independent per-client rotation becomes harder.

Never improvise `HMAC(tenantRoot, clientId)` as a standard pattern without analyzing key separation, lifecycle, and revocation. **To illustrate multi-tenant isolation most clearly, this lesson uses independent CSPRNG-generated key bytes per credential version.**

### 10.3. Operator RBAC/ABAC

An admin of `tenant-42` may request rotation for `tenant-42`'s clients **within granted permissions**, and must never rotate `tenant-99` even if knowing its key IDs.

Example:

```text
operatorPrincipal = admin-tenant-42
targetTenant      = tenant-99

authorize(operation=ROTATE_HMAC_CREDENTIAL,
          actor=admin-tenant-42,
          resource=tenant-99)
  -> DENY
```

Enforce authorization **before generating secrets or spawning child jobs**, not merely by hiding a UI button.

### 10.4. Secret Manager IAM

- Provisioning workloads may only `create/rotate` keys within approved tenant scopes.
- Verifier workloads may only read/use secrets needed for their service, never exporting all tenant keys to logs.
- Analytics/support cannot read raw keys.
- CI unit tests use **public fixtures**, never production credentials.
- Secret manager/Vault/KMS must audit all key accesses and rotations.
- If an HSM holds a non-exportable HMAC secret, explain **how the sender obtains the same key**; a non-exportable server-generated key does not magically appear on the client.

## 11. Binding Tenant Identity into the Canonical HMAC Request

Signing only the body without signing tenant/path/credential metadata allows a request to be shifted unintentionally across tenants or clients sharing identifiers.

Illustrative profile:

```http
POST /v1/tenants/tenant-42/payments?merchantId=m-42 HTTP/1.1
Content-Type: application/json
X-Tenant-Id: tenant-42
X-Client-Id: client-api
X-Key-Id: k-2026-11
X-Timestamp: 1795856400
X-Nonce: AAAAAAAAAAAAAAAAAAAAAA
X-Signature: <base64-hmac-sha256>

{"orderId":"O-42","amountMinor":250000,"currency":"VND"}
```

Signed components:

```text
HMAC-TENANT-ROTATION-V1
POST
/v1/tenants/tenant-42/payments
merchantId=m-42
content-type:application/json
tenant-id:tenant-42
client-id:client-api
key-id:k-2026-11
x-timestamp:1795856400
x-nonce:AAAAAAAAAAAAAAAAAAAAAA
<hex-lowercase-SHA256(raw-body-bytes)>
```

**Exactly 11 lines**, joined by LF (`\n`), **with no trailing LF**. This is a **published custom contract**, not an automatic HTTP canonical format.

### 11.1. What Does Having Tenant ID in Two Places Mean?

- `/v1/tenants/tenant-42/payments`: URL target containing the tenant route.
- `X-Tenant-Id: tenant-42`: signed metadata selecting the credential realm.

The server requires **the route tenant ID and signed tenant ID to match**. Changing the route to `tenant-99` while keeping the old MAC alters canonical bytes. Changing both route and header and re-signing with `tenant-42`'s key fails because `tenant-99`'s catalog must not accept `tenant-42`'s key; after authentication, tenant/resource authorization still runs.

### 11.2. Do Not Sign the Signature Header Itself

The HMAC tag is the **output**; never feed `X-Signature` into the input message used to compute it. However, **tenant ID, client ID, key ID, method, raw target, signed headers, timestamp/nonce, and raw body hash** must be bound per contract.

### 11.3. Proxy/Gateway as a Trust Boundary

If the gateway rewrites `/v1/tenants/tenant-42/payments` to `/internal/payments` **before the backend verifies**, the backend needs a **trusted, tamper-proof source of the public raw path** from the gateway—or verification must occur at ingress prior to rewriting.

Never treat Internet-supplied `X-Original-URI` or `X-Authenticated-Tenant` as "verified" unless the gateway strips, re-signs, or otherwise protects them.

## 12. Golden HMAC Vectors for Two Tenants

To verify canonical bytes and tenant isolation, use **four public fixture keys reserved strictly for unit testing**. **Never use these keys, timestamp, or nonce in production.**

**Common parameters:**

```text
Algorithm:         HmacSHA256
Signature format:  Base64 Basic, padded, 44 ASCII chars
Timestamp:         1795856400 (fixed fixture)
Nonce:             AAAAAAAAAAAAAAAAAAAAAA
Content-Type:      application/json
Canonical:         11 LF-delimited lines, no trailing LF
Body bytes:        UTF-8 exactly 56 bytes (no final newline)
```

Body for `tenant-42`:

```json
{"orderId":"O-42","amountMinor":250000,"currency":"VND"}
```

Body SHA-256 lowercase hex:

```text
eaeb86c57439a64c80d023bc882535c45ebfcabb7617add8d2a628637faab41a
```

Body for `tenant-99`:

```json
{"orderId":"O-99","amountMinor":250000,"currency":"VND"}
```

Body SHA-256 lowercase hex:

```text
da4f7bca238d4e349f4664bcfb90255256afd3f5a690610bfade335f41a37f3a
```

### 12.1. `tenant-42 / client-api / old key A`

```text
Tenant:     tenant-42
Client:     client-api
Key ID:     k-2026-10
Merchant:   m-42
Body order: O-42

Secret A (32 raw bytes HEX):
00112233445566778899aabbccddeeff00112233445566778899aabbccddeeff

Canonical bytes: 282
Full tag hex:
6718ac6164015a69b8e8549c1c1e162496940a66932cdecb2ef5965c8bf18544

Full tag Base64 Basic padded:
ZxisYWQBWmm46FScHB4WJJaUCmaTLN7LLvWWXIvxhUQ=
```

### 12.2. `tenant-42 / client-api / new key B`

```text
Tenant:     tenant-42
Client:     client-api
Key ID:     k-2026-11
Merchant:   m-42
Body order: O-42

Secret B (32 raw bytes HEX):
ffeeddccbbaa99887766554433221100ffeeddccbbaa99887766554433221100

Canonical bytes: 282
Full tag hex:
2731856a02a470b5756b276600f1cb3207f41b2221c6286f32b95ebbec759a14

Full tag Base64 Basic padded:
JzGFagKkcLV1aydmAPHLMgf0GyIhxihvMrleu+x1mhQ=
```

### 12.3. `tenant-42 / client-batch / new key C`

```text
Tenant:     tenant-42
Client:     client-batch
Key ID:     k-2026-11
Merchant:   m-42
Body order: O-42

Secret C (32 raw bytes HEX):
102132435465768798a9bacbdcedfe0f102132435465768798a9bacbdcedfe0f

Canonical bytes: 284
Full tag hex:
bb04d67b03f2ba9a2932e71e5e2a9ee156f5aa606ef5b762c6420eb45f9b66dd

Full tag Base64 Basic padded:
uwTWewPyupopMuceXiqe4Vb1qmBu9bdixkIOtF+bZt0=
```

### 12.4. `tenant-99 / client-api / key D` with Identical Textual Key ID

```text
Tenant:     tenant-99
Client:     client-api
Key ID:     k-2026-11
Merchant:   m-99
Body order: O-99

Secret D (32 raw bytes HEX):
0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef

Canonical bytes: 282
Full tag hex:
a7f7552b4a1bcb484ff9ad3da43c6c3e7bff3e34c2eb912b404815743c0a9387

Full tag Base64 Basic padded:
p/dVK0oby0hP+a09pDxsPnv/PjTC65ErQEgVdDwKk4c=
```

**Isolating secret-lookup bugs:** if **secret B of `tenant-42`** is applied to **`tenant-99/client-api`'s canonical request**, the test-only expected tag is:

```text
grbB1PEKJg3qZtEoBBopDmvcwMXUiYS36HsjtgqJID8=
```

This **differs** from signature D and must be rejected by `tenant-99`'s verifier. In practice, a proper resolver **must never return B for `tenant-99` in the first place**.

### 12.5. Summary of Vectors

| Fixture | Tenant | Client | Key ID | Canonical Length | HMAC Base64 |
| --- | --- | --- | --- | ---: | --- |
| A | `tenant-42` | `client-api` | `k-2026-10` | 282 | `ZxisYWQBWmm46FScHB4WJJaUCmaTLN7LLvWWXIvxhUQ=` |
| B | `tenant-42` | `client-api` | `k-2026-11` | 282 | `JzGFagKkcLV1aydmAPHLMgf0GyIhxihvMrleu+x1mhQ=` |
| C | `tenant-42` | `client-batch` | `k-2026-11` | 284 | `uwTWewPyupopMuceXiqe4Vb1qmBu9bdixkIOtF+bZt0=` |
| D | `tenant-99` | `client-api` | `k-2026-11` | 282 | `p/dVK0oby0hP+a09pDxsPnv/PjTC65ErQEgVdDwKk4c=` |

These vectors were **computed independently** from raw byte arrays and canonical strings. They verify MAC determinism and detect key/encoding mismatches; they **do not by themselves verify** freshness, key activation, replay protection, or merchant authorization.

## 13. Java 17: Scope Record, Key Version, and Verification Policy

Each credential must carry **tenant scope** in its data type rather than a bare key ID:

```java
import java.time.Instant;
import java.util.Objects;

public final class TenantCredentialPolicyV1 {
    private TenantCredentialPolicyV1() {}

    public enum KeyState {
        PENDING, READY, CURRENT_SIGNER,
        VERIFY_ONLY, REVOKED
    }

    public record Scope(
            String tenantId, String clientId,
            String environment, String purpose) {

        public Scope {
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(clientId);
            Objects.requireNonNull(environment);
            Objects.requireNonNull(purpose);

            if (!tenantId.matches("tenant-[0-9]{1,12}")
                    || !clientId.matches("[A-Za-z0-9._-]{1,80}")
                    || !"PRODUCTION".equals(environment)
                    || !"PAYMENT_REQUEST_AUTH".equals(purpose)) {
                throw new IllegalArgumentException(
                        "Invalid tenant credential scope");
            }
        }
    }

    public record KeyVersion(
            Scope scope,
            String keyId,
            String authenticatedPrincipal,
            String trustedSecretLocator,
            KeyState state,
            Instant verifyFrom,
            Instant verifyUntil,
            long version) {

        public KeyVersion {
            Objects.requireNonNull(scope);
            Objects.requireNonNull(keyId);
            Objects.requireNonNull(authenticatedPrincipal);
            Objects.requireNonNull(trustedSecretLocator);
            Objects.requireNonNull(state);
            Objects.requireNonNull(verifyFrom);
            Objects.requireNonNull(verifyUntil);

            if (!keyId.matches("[A-Za-z0-9._-]{1,80}")
                    || authenticatedPrincipal.isBlank()
                    || trustedSecretLocator.isBlank()
                    || !verifyFrom.isBefore(verifyUntil)
                    || version < 0) {
                throw new IllegalArgumentException(
                        "Invalid key metadata");
            }
        }
    }

    public static boolean canVerify(
            KeyVersion key, Instant serverNow) {
        Objects.requireNonNull(key);
        Objects.requireNonNull(serverNow);
        return (key.state() == KeyState.CURRENT_SIGNER
                    || key.state() == KeyState.VERIFY_ONLY)
                && !serverNow.isBefore(key.verifyFrom())
                && serverNow.isBefore(key.verifyUntil());
    }

    public static boolean isCurrentSigner(
            KeyVersion key, Instant serverNow) {
        return key.state() == KeyState.CURRENT_SIGNER
                && canVerify(key, serverNow);
    }
}
```

### 13.1. Use the Server Clock, Never the Signed Timestamp to Extend Key Lifetime

`canVerify` takes `Instant serverNow`. The request timestamp is checked **in a separate freshness step**. Even if a request has a valid HMAC with an older timestamp, it cannot revive a revoked or expired key.

### 13.2. Never Use a Raw Tenant ID as a Physical Key Path

`Scope` provides only **syntax-checked metadata**. Fetching secret material must go through the trusted catalog and IAM. Concatenating `tenantId + "/keys/" + keyId` to hit Vault directly without checking ownership lets an attacker supply another tenant and turn the verifier into a confused deputy.

### 13.3. Selector for a Current Signer

```java
import java.time.Clock;
import java.util.List;
import java.util.Objects;

public final class TenantSignerSelectionV1 {
    private TenantSignerSelectionV1() {}

    public static TenantCredentialPolicyV1.KeyVersion choose(
            TenantCredentialPolicyV1.Scope expectedScope,
            List<TenantCredentialPolicyV1.KeyVersion> candidates,
            Clock clock) {

        Objects.requireNonNull(expectedScope);
        Objects.requireNonNull(candidates);
        var now = Objects.requireNonNull(clock).instant();

        TenantCredentialPolicyV1.KeyVersion found = null;

        for (var candidate : candidates) {
            if (candidate == null) {
                throw new IllegalStateException(
                        "Invalid catalog candidate");
            }

            if (!expectedScope.equals(candidate.scope())
                    || !TenantCredentialPolicyV1.isCurrentSigner(
                            candidate, now)) {
                continue;
            }

            if (found != null) {
                throw new IllegalStateException(
                        "Multiple current signers in one tenant scope");
            }
            found = candidate;
        }

        if (found == null) {
            throw new IllegalStateException(
                    "No current signer in requested tenant scope");
        }
        return found;
    }
}
```

If `tenant-42` is rotating keys while `tenant-99` uses a key ID of the same name, `tenant-42`'s selector **will never** select `tenant-99`'s record. One current key per scope is an invariant of this policy; systems allowing multiple active signing keys must define an explicit selector rather than picking arbitrarily.

## 14. Java 17: Canonical Request with Protected Tenant ID

The `HMAC-TENANT-ROTATION-V1` profile uses exactly 11 lines. The implementation validates one illustrative endpoint, **not a general canonicalization library for arbitrary URIs**.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class TenantHmacV1 {
    private TenantHmacV1() {}

    public record Request(
            String tenantId,
            String clientId,
            String keyId,
            String method,
            String publicRawPath,
            String rawQuery,
            String contentType,
            String timestampSeconds,
            String nonce,
            byte[] rawBody) {

        public Request {
            Objects.requireNonNull(rawBody);
            rawBody = rawBody.clone();
        }

        @Override public byte[] rawBody() {
            return rawBody.clone();
        }
    }

    public static byte[] canonicalBytes(Request r)
            throws GeneralSecurityException {

        Objects.requireNonNull(r);
        if (r.tenantId() == null
                || !r.tenantId().matches("tenant-[0-9]{1,12}")
                || r.clientId() == null
                || !r.clientId().matches("[A-Za-z0-9._-]{1,80}")
                || r.keyId() == null
                || !r.keyId().matches("[A-Za-z0-9._-]{1,80}")
                || !"POST".equals(r.method())
                || !("/v1/tenants/" + r.tenantId()
                        + "/payments").equals(r.publicRawPath())
                || r.rawQuery() == null
                || !r.rawQuery().matches("merchantId=m-[0-9]{1,12}")
                || !"application/json".equals(r.contentType())
                || r.timestampSeconds() == null
                || !r.timestampSeconds().matches(
                        "0|[1-9][0-9]{0,11}")
                || r.nonce() == null
                || !r.nonce().matches("[A-Za-z0-9_-]{22}")) {
            throw new IllegalArgumentException(
                    "Invalid signed request fields");
        }

        byte[] nonceRaw;
        try {
            nonceRaw = Base64.getUrlDecoder()
                    .decode(r.nonce());
        } catch (IllegalArgumentException invalid) {
            throw new IllegalArgumentException(
                    "Invalid nonce encoding", invalid);
        }

        if (nonceRaw.length != 16
                || !Base64.getUrlEncoder().withoutPadding()
                    .encodeToString(nonceRaw).equals(r.nonce())) {
            throw new IllegalArgumentException(
                    "Noncanonical nonce");
        }

        String bodyDigest = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256")
                        .digest(r.rawBody()));

        String canonical = String.join("\n",
                "HMAC-TENANT-ROTATION-V1",
                r.method(),
                r.publicRawPath(),
                r.rawQuery(),
                "content-type:" + r.contentType(),
                "tenant-id:" + r.tenantId(),
                "client-id:" + r.clientId(),
                "key-id:" + r.keyId(),
                "x-timestamp:" + r.timestampSeconds(),
                "x-nonce:" + r.nonce(),
                bodyDigest);

        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    public static byte[] hmacSha256(
            byte[] rawSecret,
            byte[] canonicalBytes)
            throws GeneralSecurityException {

        Objects.requireNonNull(rawSecret);
        Objects.requireNonNull(canonicalBytes);

        if (rawSecret.length != 32) {
            throw new IllegalArgumentException(
                    "V1 requires 32-byte HMAC secret");
        }

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(
                rawSecret, "HmacSHA256"));
        return mac.doFinal(canonicalBytes);
    }

    public static String sign(
            byte[] rawSecret, Request request)
            throws GeneralSecurityException {

        return Base64.getEncoder().encodeToString(
                hmacSha256(rawSecret, canonicalBytes(request)));
    }

    public static boolean matchesFullTag(
            byte[] expected,
            String suppliedBase64) {

        if (expected == null || expected.length != 32
                || suppliedBase64 == null
                || !suppliedBase64.matches(
                        "[A-Za-z0-9+/]{43}=")) {
            return false;
        }

        final byte[] supplied;
        try {
            supplied = Base64.getDecoder().decode(suppliedBase64);
        } catch (IllegalArgumentException malformed) {
            return false;
        }

        // Decode + re-encode to ensure canonical
        // Base64 Basic padded format per profile.
        if (supplied.length != 32
                || !Base64.getEncoder()
                    .encodeToString(supplied)
                    .equals(suppliedBase64)) {
            return false;
        }

        return MessageDigest.isEqual(expected, supplied);
    }
}
```

### 14.1. Responsibility Boundaries of the Class

- `TenantHmacV1` does not parse HTTP wire framing; ingress must **reject duplicate signed headers**, CRLF/header smuggling, non-canonical public paths/queries, and body size overflows.
- `Request.publicRawPath` must come from the **actual received request target** or gateway-protected metadata, never a spoofed header.
- `tenantId` in the request must match the tenant route; in this profile, `canonicalBytes` checks it against the fixed path.
- `HmacSHA256` uses the **32-byte** raw secret, not the characters of a Base64-encoded secret string.
- `matchesFullTag` accepts only a **full 32-byte HMAC-SHA-256** encoded in canonical padded Base64 Basic; Base64URL, MIME, and truncated tags are rejected.
- When the server receives body bytes differing from what the client signed, body SHA-256 differs and the MAC must fail.

**Moving to the next section**, the verifier uses the tenant-scoped catalog, key policy, and replay store to decide whether the request is truly authenticated.

## 15. Java 17: Verifier Looks Up the Exact Tenant Key Before Verifying HMAC

A multi-tenant verifier **must not** select a key by `keyId` alone, or fetch another tenant's secret to "retry if the signature fails."

Ports for the example:

```java
import java.util.Optional;

public final class TenantVerifierPortsV1 {
    private TenantVerifierPortsV1() {}

    @FunctionalInterface
    public interface Catalog {
        // Lookup by exact scope and keyId; no global fallback.
        Optional<TenantCredentialPolicyV1.KeyVersion> find(
                TenantCredentialPolicyV1.Scope scope,
                String keyId);
    }

    @FunctionalInterface
    public interface SecretStore {
        // Return owned raw 32-byte key. Throw when unavailable.
        // Locator must come from trusted catalog, never HTTP.
        byte[] readOwned(String trustedSecretLocator);
    }

    @FunctionalInterface
    public interface ReplayStore {
        // Atomic insert-if-absent across all verifier nodes.
        boolean reserveOnce(String tenantId,
                String authenticatedPrincipal,
                String nonce, long ttlSeconds);
    }
}
```

Verifier checking HMAC, key state, freshness, and nonce:

```java
import java.security.GeneralSecurityException;
import java.time.Clock;
import java.time.Instant;
import java.util.Arrays;
import java.util.Optional;

public final class TenantVerifierV1 {
    private static final long MAX_PAST_SECONDS = 300;
    private static final long MAX_FUTURE_SECONDS = 60;
    private static final long NONCE_MARGIN_SECONDS = 60;

    private TenantVerifierV1() {}

    public record AuthContext(
            String tenantId,
            String authenticatedPrincipal,
            String keyId) {}

    public static Optional<AuthContext> verifyAndReserve(
            TenantHmacV1.Request req,
            String suppliedSignatureB64,
            Clock clock,
            TenantVerifierPortsV1.Catalog catalog,
            TenantVerifierPortsV1.SecretStore secrets,
            TenantVerifierPortsV1.ReplayStore replay)
            throws GeneralSecurityException {

        if (req == null || clock == null
                || catalog == null || secrets == null
                || replay == null) {
            throw new IllegalArgumentException(
                    "Missing verifier dependency");
        }

        // HTTP adapter must extract signed fields from actual received
        // request and reject duplicate/malformed headers beforehand.
        final byte[] canonical;
        try {
            canonical = TenantHmacV1.canonicalBytes(req);
        } catch (IllegalArgumentException malformed) {
            return Optional.empty();
        }

        Instant now = clock.instant();
        // Tenant ID comes from validated route, and signed header
        // must match route via canonicalBytes().
        // Environment/purpose are server-derived constants.
        var scope = new TenantCredentialPolicyV1.Scope(
                req.tenantId(), req.clientId(),
                "PRODUCTION", "PAYMENT_REQUEST_AUTH");

        var candidate = catalog.find(scope, req.keyId());
        if (candidate.isEmpty()) return Optional.empty();

        var key = candidate.get();
        if (!scope.equals(key.scope())
                || !req.keyId().equals(key.keyId())
                || !TenantCredentialPolicyV1.canVerify(
                        key, now)) {
            return Optional.empty();
        }

        // Independent key material of exact tenant/client/key version.
        byte[] secret = secrets.readOwned(
                key.trustedSecretLocator());
        if (secret == null) {
            throw new IllegalStateException(
                    "Secret backend returned no key");
        }

        final byte[] expectedTag;
        try {
            expectedTag = TenantHmacV1.hmacSha256(
                    secret, canonical);
        } finally {
            // Best-effort zeroization; JVM may retain copies.
            Arrays.fill(secret, (byte) 0);
        }

        if (!TenantHmacV1.matchesFullTag(
                expectedTag, suppliedSignatureB64)) {
            return Optional.empty();
        }

        // Timestamp is already in the MAC. Do NOT treat it as
        // server clock to extend key verifyUntil/revocation.
        long signedSeconds = Long.parseLong(
                req.timestampSeconds());
        long nowSeconds = now.getEpochSecond();

        final long ttlSeconds;
        try {
            long earliest = Math.subtractExact(
                    nowSeconds, MAX_PAST_SECONDS);
            long latest = Math.addExact(
                    nowSeconds, MAX_FUTURE_SECONDS);

            if (signedSeconds < earliest
                    || signedSeconds > latest) {
                return Optional.empty();
            }

            long signedExpires = Math.addExact(
                    signedSeconds, MAX_PAST_SECONDS);
            ttlSeconds = Math.max(1L, Math.addExact(
                    Math.subtractExact(signedExpires, nowSeconds),
                    NONCE_MARGIN_SECONDS));
        } catch (ArithmeticException invalidTime) {
            return Optional.empty();
        }

        if (!replay.reserveOnce(scope.tenantId(),
                key.authenticatedPrincipal(),
                req.nonce(), ttlSeconds)) {
            return Optional.empty();
        }

        // Return principal ONLY after HMAC/freshness/replay.
        // Merchant/resource authorization happens AFTERWARD.
        return Optional.of(new AuthContext(
                scope.tenantId(),
                key.authenticatedPrincipal(),
                req.keyId()));
    }
}
```

### 15.1. Why Not Let `keyId` Select a Key from Any Tenant?

For a request `tenant-42/client-api/k-2026-11`, the catalog must return **`tenant-42`'s key B**, never `tenant-99`'s D. If key B is missing or the secret store is down, the request **is rejected or fails closed**, never trying identically named keys elsewhere.

That is why `Catalog.find` takes **`Scope + keyId`**, not a bare `String keyId`.

### 15.2. Why Return `AuthContext` Containing Tenant ID?

A principal ID can be an opaque string or live in its own namespace. The security context should carry **the authenticated tenant ID alongside the principal** so downstream layers have everything required for tenant authorization, auditing, and replay namespacing.

Never treat `req.tenantId()` as the authenticated tenant merely because it arrived in a header; publish the context only after `verifyAndReserve` succeeds.

### 15.3. Intentional Limitations of the Demo

- Input `TenantHmacV1.Request` must be constructed by a **trusted HTTP adapter** preserving exact public raw path/URI/headers/body.
- Servers and gateways must reject **duplicate `X-Tenant-Id`, `X-Client-Id`, `X-Key-Id`, `X-Timestamp`, `X-Nonce`, or signature headers**.
- `Scope` is locked to `PRODUCTION/PAYMENT_REQUEST_AUTH`; multi-purpose systems must map policy from routes rather than accepting arbitrary purposes from the Internet.
- `KeyVersion` only illustrates states; production needs a revocation ledger and cache-consistency contract.
- Secret store or MAC system failures must **throw/fail closed**, never returning a default secret or accepting.
- `ReplayStore` must be **atomic** and shared across nodes/regions under a consistency policy.
- `AuthContext` does not authorize payments: authorization must verify that the merchant belongs to the tenant and the principal holds the right scope.

## 16. Java 17 + JUnit 5: Testing Multi-Tenant Golden Vectors

Unit tests must pin raw bytes, body, and canonical contracts. Never use production secrets or rely on system wall-clock time.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;
import org.junit.jupiter.api.Test;

class TenantHmacGoldenV1Test {
    static TenantHmacV1.Request request(
            String tenantId,
            String clientId,
            String keyId,
            String merchantId,
            String orderId) {

        byte[] body = (
                "{\"orderId\":\"" + orderId
              + "\",\"amountMinor\":250000,"
              + "\"currency\":\"VND\"}"
        ).getBytes(StandardCharsets.UTF_8);

        return new TenantHmacV1.Request(
                tenantId, clientId, keyId,
                "POST",
                "/v1/tenants/" + tenantId + "/payments",
                "merchantId=" + merchantId,
                "application/json",
                "1795856400",
                "AAAAAAAAAAAAAAAAAAAAAA",
                body);
    }

    static byte[] secret(String hex) {
        return HexFormat.of().parseHex(hex);
    }

    @Test
    void sameClientGetsDifferentTagAfterRotation()
            throws Exception {

        var oldReq = request(
                "tenant-42", "client-api",
                "k-2026-10", "m-42", "O-42");
        var newReq = request(
                "tenant-42", "client-api",
                "k-2026-11", "m-42", "O-42");

        byte[] keyA = secret(
                "00112233445566778899aabbccddeeff"
              + "00112233445566778899aabbccddeeff");

        byte[] keyB = secret(
                "ffeeddccbbaa99887766554433221100"
              + "ffeeddccbbaa99887766554433221100");

        assertEquals(56, oldReq.rawBody().length);
        assertEquals(282, TenantHmacV1.canonicalBytes(
                oldReq).length);
        assertEquals(282, TenantHmacV1.canonicalBytes(
                newReq).length);

        assertEquals(
                "ZxisYWQBWmm46FScHB4WJJaUCmaTLN7LLvWWXIvxhUQ=",
                TenantHmacV1.sign(keyA, oldReq));

        assertEquals(
                "JzGFagKkcLV1aydmAPHLMgf0GyIhxihvMrleu+x1mhQ=",
                TenantHmacV1.sign(keyB, newReq));
    }

    @Test
    void sameTextKeyIdIsSafeOnlyWithScopedKeyLookup()
            throws Exception {

        var batchReq = request(
                "tenant-42", "client-batch",
                "k-2026-11", "m-42", "O-42");
        var tenant99Req = request(
                "tenant-99", "client-api",
                "k-2026-11", "m-99", "O-99");

        byte[] keyC = secret(
                "102132435465768798a9bacbdcedfe0f"
              + "102132435465768798a9bacbdcedfe0f");
        byte[] keyD = secret(
                "0123456789abcdef0123456789abcdef"
              + "0123456789abcdef0123456789abcdef");

        assertEquals(284,
                TenantHmacV1.canonicalBytes(batchReq).length);
        assertEquals(282,
                TenantHmacV1.canonicalBytes(tenant99Req).length);

        assertEquals(
                "uwTWewPyupopMuceXiqe4Vb1qmBu9bdixkIOtF+bZt0=",
                TenantHmacV1.sign(keyC, batchReq));
        assertEquals(
                "p/dVK0oby0hP+a09pDxsPnv/PjTC65ErQEgVdDwKk4c=",
                TenantHmacV1.sign(keyD, tenant99Req));
    }

    @Test
    void foreignTenantSecretCannotReplaceOwnKey()
            throws Exception {

        var tenant99Req = request(
                "tenant-99", "client-api",
                "k-2026-11", "m-99", "O-99");

        byte[] foreignB = secret(
                "ffeeddccbbaa99887766554433221100"
              + "ffeeddccbbaa99887766554433221100");
        byte[] tenantD = secret(
                "0123456789abcdef0123456789abcdef"
              + "0123456789abcdef0123456789abcdef");

        byte[] canonical = TenantHmacV1
                .canonicalBytes(tenant99Req);
        byte[] expectedD = TenantHmacV1
                .hmacSha256(tenantD, canonical);

        assertEquals(
                "grbB1PEKJg3qZtEoBBopDmvcwMXUiYS36HsjtgqJID8=",
                TenantHmacV1.sign(foreignB, tenant99Req));

        assertFalse(TenantHmacV1.matchesFullTag(
                expectedD,
                TenantHmacV1.sign(foreignB, tenant99Req)));
    }
}
```

**Limitation:** pure HMAC tests prove only bytes/algorithms/encodings. They **do not prove** that the real catalog enforces tenant isolation or that Secret Manager IAM is correct; those require integration tests.

### 16.1. Testing Tenant ID Tampering

A request signed with:

```text
/v1/tenants/tenant-42/payments
tenant-id:tenant-42
```

whose path and header are both changed to `tenant-99` **while keeping the old signature** must be rejected. If an attacker holds `tenant-42`'s secret, they can recompute the MAC for the new payload, yet **`tenant-99`'s resolver must never return `tenant-42`'s key**; authorization further restricts resource ownership.

## 17. JUnit 5: Verifying Exact Tenant Scope and State

These are unit tests for policy/selector code, not database transaction tests.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class TenantCredentialPolicyV1Test {
    static final Instant NOW =
            Instant.parse("2026-11-28T00:00:00Z");

    static final Clock FIXED =
            Clock.fixed(NOW, ZoneOffset.UTC);

    static TenantCredentialPolicyV1.KeyVersion key(
            String tenantId, String clientId,
            String keyId,
            TenantCredentialPolicyV1.KeyState state) {

        var scope = new TenantCredentialPolicyV1.Scope(
                tenantId, clientId,
                "PRODUCTION", "PAYMENT_REQUEST_AUTH");

        return new TenantCredentialPolicyV1.KeyVersion(
                scope, keyId,
                "principal-" + tenantId + "-" + clientId,
                "vault://test-only/" + tenantId
                        + "/" + clientId + "/" + keyId,
                state,
                Instant.parse("2026-11-01T00:00:00Z"),
                Instant.parse("2026-12-15T00:00:00Z"),
                1L);
    }

    @Test
    void rotationSelectsOnlyOwnTenantCurrentKey() {
        var old42 = key(
                "tenant-42", "client-api", "k-2026-10",
                TenantCredentialPolicyV1.KeyState.VERIFY_ONLY);

        var new42 = key(
                "tenant-42", "client-api", "k-2026-11",
                TenantCredentialPolicyV1.KeyState.CURRENT_SIGNER);

        var other99 = key(
                "tenant-99", "client-api", "k-2026-11",
                TenantCredentialPolicyV1.KeyState.CURRENT_SIGNER);

        var selected = TenantSignerSelectionV1.choose(
                new42.scope(),
                List.of(old42, new42, other99), FIXED);

        assertEquals("tenant-42",
                selected.scope().tenantId());
        assertEquals("k-2026-11", selected.keyId());

        assertTrue(TenantCredentialPolicyV1.canVerify(
                old42, NOW));
        assertTrue(TenantCredentialPolicyV1.canVerify(
                other99, NOW));
    }

    @Test
    void revokedKeyCannotVerifyEvenIfWithinTime() {
        var revoked = key(
                "tenant-42", "client-api", "k-2026-10",
                TenantCredentialPolicyV1.KeyState.REVOKED);

        assertFalse(TenantCredentialPolicyV1.canVerify(
                revoked, NOW));
    }

    @Test
    void twoCurrentSignersInSameScopeFailClosed() {
        var a = key(
                "tenant-42", "client-api", "k-2026-10",
                TenantCredentialPolicyV1.KeyState.CURRENT_SIGNER);
        var b = key(
                "tenant-42", "client-api", "k-2026-11",
                TenantCredentialPolicyV1.KeyState.CURRENT_SIGNER);

        assertThrows(IllegalStateException.class,
                () -> TenantSignerSelectionV1.choose(
                    a.scope(), List.of(a, b), FIXED));
    }

    @Test
    void wrongTenantCatalogRecordMustBeRejected() {
        var foreign = key(
                "tenant-99", "client-api", "k-2026-11",
                TenantCredentialPolicyV1.KeyState.CURRENT_SIGNER);
        var requested = new TenantCredentialPolicyV1.Scope(
                "tenant-42", "client-api", "PRODUCTION",
                "PAYMENT_REQUEST_AUTH");

        // Fake catalog intentionally returns record from another tenant.
        TenantVerifierPortsV1.Catalog catalog =
                (scope, keyId) -> Optional.of(foreign);

        var found = catalog.find(requested, "k-2026-11");
        assertTrue(found.isPresent());

        assertNotEquals(requested, found.orElseThrow().scope());
        // Verifier must reject before calling SecretStore.readOwned().
    }
}
```

In particular, for `wrongTenantCatalogRecordMustBeRejected`, add an **actual integration test** calling `TenantVerifierV1.verifyAndReserve` and asserting that **`SecretStore` was never invoked**, rather than only asserting unequal record scopes.

### 17.1. Testing Invalid Inputs and Negative Security Paths

Add cases:

- `X-Tenant-Id` disagrees with public URL path.
- Identical `clientId/keyId` for a different tenant returns a distinct record.
- `PENDING`/`READY`/`REVOKED` key with mathematically valid MAC is still rejected.
- Nonexistent `tenant-42` key ID: **no fallback** to `tenant-99`.
- Modified `X-Tenant-Id` retaining original signature.
- Base64 HMAC missing padding or truncated tag.
- Expired timestamp or future timestamp beyond policy.
- Non-canonical Base64URL nonce.
- Replay already stored for same nonce/tenant/principal.
- HTTP adapter receiving duplicate signed headers.
- Secret store timeout, catalog outage, or replay store outage.

## 18. Nonce Replay Scope Must Include Tenant ID

In a multi-tenant system, the same short principal ID (e.g., `svc-api`) can exist across two tenants. If the replay cache is keyed only by `nonce` or `principalId + nonce` when principal IDs are not globally unique, `tenant-42` requests could accidentally block `tenant-99`.

Example replay identity:

```text
ReplayKey = (
    "HMAC-TENANT-ROTATION-V1",
    authenticatedTenantId,
    authenticatedPrincipalId,
    nonce
)
```

**Do not** include key ID if policy requires nonces to remain **single-use across rotation** for the same principal within the same tenant; adding key ID would allow a nonce to be reused across `A→B`.

### 18.1. Replay TTL Must Match the Timestamp Window

With a 300-second past window, 60-second future skew, and 60-second safety margin:

```text
serverNow=1000
signedTimestamp=1060 (future boundary)
last acceptable time=1360
remaining=360
TTL=420 seconds
```

Never set TTL equal to "tenant credential lifetime" (which can be months) or to the tenant campaign deadline. Nonce TTL exists to block **request replay within the timestamp window**.

### 18.2. Why Reserve the Nonce After HMAC?

If an attacker knows only the tenant ID, client ID, and nonce without knowing the secret, they could send forged requests to pre-occupy nonces if the server reserves before checking the MAC.

Order:

```text
strict parse/format + optional timestamp precheck
  -> lookup key candidate within exact tenant
  -> compute and compare HMAC
  -> validate timestamp freshness
  -> atomic reserve nonce under authenticated tenant/principal
  -> expose authenticated context
  -> authorize resource
```

**Never** record a nonce or create business side effects for a request that has not proven possession of the secret.

### 18.3. Clock Skew and Multiple Regions

The replay store must use **atomic insert-if-absent** with consistency appropriate across verifier regions. Local in-memory maps do not suffice in a cluster receiving the same signed request. If Redis/DB failover loses nonce state prematurely, replays can succeed despite valid HMACs; policies for sensitive operations must **fail closed** when replay uniqueness cannot be guaranteed.

## 19. Tenant Rotation and Business Idempotency

Suppose `tenant-42/client-api` sends a payment, hits a timeout, and retries after key rotation `A→B`.

| Field | Attempt A | Retry B | Meaning |
| --- | --- | --- | --- |
| Tenant | `tenant-42` | `tenant-42` | Stable business owner |
| Authenticated principal | `svc-payments-42` | `svc-payments-42` | Identity unchanged |
| Key ID | `k-2026-10` | `k-2026-11` | Rotation version |
| HMAC key bytes | Secret A | Secret B | Independent key material |
| Timestamp | `T1` | `T2` | Fresh per attempt |
| Nonce | `N1` | `N2` | Fresh per attempt |
| Signature | `HMAC(A, C1)` | `HMAC(B, C2)` | Recomputed |
| `Idempotency-Key` | `PAY-O42` | `PAY-O42` | Constant for the same business intent |
| Merchant | `m-42` | `m-42` | Resource unchanged |

**Business idempotency scope** should tie to **`tenant + authenticated principal/operation + Idempotency-Key`**, or the API's official scope—**never keyed by key ID**. If a retry under a rotated credential creates a new transaction, rotation has broken idempotency.

### 19.1. Cached Responses Never Bypass Authentication or Authorization

`tenant-99` must not use a guessed `Idempotency-Key` of `tenant-42` to read a cached payment. Even on an idempotency hit, the system must **authenticate the caller** and **authorize reading the outcome** within the tenant scope before returning a response.

### 19.2. HMAC and Idempotency Do Not Replace Each Other

- **HMAC** proves the sender knows the secret and protects signed data integrity.
- **Timestamp/nonce** limits replay of the same HTTP attempt.
- **Idempotency** prevents duplicate side effects for the same business intent.
- **Authorization** restricts the principal to permitted tenants/merchants/resources.

Never treat a valid HMAC as permission to create a payment for a merchant in another tenant.

## 20. Tenant Migration, Ownership Transfer, and How It Differs from Rotation

An easily confused scenario:

```text
Client client-api moves from tenant-42 to tenant-99
```

This is a **tenant migration / ownership transfer**, not simple key rotation within the same tenant.

Mandatory questions:

- Does the client identity continue representing the same business principal?
- Can the old secret move to the new tenant? **No by default**, since the old secret belongs to the old trust domain.
- Which business resources transfer? Who approves?
- Do old nonces, idempotency ledgers, and audit logs still apply?
- Do gateway routing, hostnames, or public paths change?
- Should **a new credential in the target tenant** be issued and the source tenant credential revoked?

**Design recommendation:** treat ownership transfer as a dedicated workflow with authorization and auditing; typically **issue a new key in the target tenant**, verify the exact principal/resources, and avoid copying raw old secrets across a tenant boundary merely because the `clientId` text matches.

### 20.1. Tenant Suspension and Tenant-Wide Emergency Revocation

A tenant may be suspended due to abuse or compliance. If policy requires **blocking the entire tenant immediately**, individual child rotations may be too slow. An **authoritative tenant-level deny/suspension check** may be needed before accepting any principal for that tenant.

```text
HMAC valid using key B
tenant state = SUSPENDED
-> authentication may be cryptographically valid
-> platform policy/business authorization DENIES operation
```

Never overwrite a global secret or blindly delete thousands of records to represent tenant suspension. Clearly separate **suspension policy** from **credential revocation policy** and their required consistency guarantees.

### 20.2. Tenant Master Key and Derived Keys

If an architecture uses a tenant root key to derive child HMAC keys, compromising the tenant root exposes the ability to forge many child credentials. Tenant rotation may then require **rotating the root + re-deriving all child keys**, carrying higher risk than independent per-client CSPRNG keys.

Do not mix this model into per-client key examples without explicitly documenting blast radius, key derivation contracts, and provisioning APIs.

## 21. Gateways, HTTP/2, Reverse Proxies, and Signed Tenant Identity

An HMAC with the right secret can still fail if a proxy alters the request before verification:

```text
Client signer
    |
    v
CDN / WAF
    |
    v
API Gateway (public path: /v1/tenants/tenant-42/payments)
    |
    +-- verifies HMAC here? --> trusted identity assertion
    |
    v
Backend (internal path: /payments)
```

### 21.1. Choosing the Verification Boundary

**Option A — Verify at the gateway** before rewriting: the gateway builds the canonical request from the public URI/body/signed headers and verifies HMAC; the backend trusts a **protected internal identity assertion**, ignoring forged Internet headers.

**Option B — Verify at the backend**: the gateway must forward the public request target metadata in a way that is **authenticated and unspoofable by clients**; the backend must never trust a client-supplied `X-Original-URI` as truth.

### 21.2. Duplicate Headers and Tenant Ambiguity

Reject these inputs at the HTTP adapter:

```http
X-Tenant-Id: tenant-42
x-tenant-id: tenant-99
```

```http
X-Client-Id: client-api
X-Client-Id: client-batch
```

```http
X-Key-Id: k-2026-10
X-Key-Id: k-2026-11
```

HTTP field names are case-insensitive. Never let the gateway pick the first value while the backend picks the last; one layer could verify `tenant-42` while another processes `tenant-99`. Enforce **exactly one value per contract** with no implicit header merging.

### 21.3. HTTP/2 Lowercases Field Names, Not Values

In HTTP/2, field names are lowercase; the verifier must recognize `x-tenant-id`/`x-client-id`. However, **client/key IDs and Base64 signature values** can be case-sensitive; never lowercase values wholesale.

### 21.4. Double Verification and Double Nonce Reservation

If the gateway verifies and reserves the nonce and then the backend runs the same verifier against a shared replay store, valid requests will be flagged as replays at the backend. Establish **one clear authentication boundary** or an internal proof trusted by the backend after gateway verification; avoid two uncoordinated places **consuming the same nonce**.

## 22. Caching, Multi-Region, and Revocation SLOs

### 22.1. Caching Key Ownership Is Not Enough If State Is Stale

```text
Correct cache key:
  (tenant-42, client-api, PRODUCTION,
   PAYMENT_REQUEST_AUTH, k-2026-11, immutableVersion)

Yet cached value:
  state=READY (stale)
  while catalog is already CURRENT_SIGNER
```

A region may reject valid key B. Conversely, a cache holding A as `VERIFY_ONLY` after the catalog revoked A can let dangerous requests pass.

Use versioning, short TTLs, invalidation events, and a **fail-closed** policy when key state freshness cannot be confirmed.

### 22.2. Cross-Tenant Cache Pollution

If a cache is keyed solely by `keyId=k-2026-11`, a `tenant-99` request might pull `tenant-42`'s secret B. An HMAC mismatch is the mild outcome; if the identity mapping is also confused, a cross-tenant authorization flaw can result.

Test **every cache layer**: metadata caches, secret material caches, KMS reference caches, signer-side caches, and gateway policy caches.

### 22.3. Multi-Region Campaigns Lack Automatic Global Atomicity

A campaign may be `ROLLING_OUT` in region A while region B has not prewarmed key B. You need:

- A designated writer/authority for current pointers and revocations.
- Secret/key metadata distribution before client traffic ramps up.
- Per-region readiness management.
- Propagation lag measurements per tenant/child key.
- A revocation SLO for compromised keys.
- Protection against outdated replicas overwriting newer authoritative versions.

Never claim "instant revocation" with a 30-minute cache TTL and no invalidation/fencing.

### 22.4. KMS/Vault Outage

When the secret store is unavailable and no valid key material is cached:

```text
cannot verify MAC
-> do not issue authenticated principal
-> no business operation
```

Any policy permitting cache failover must document staleness and revocation-risk bounds. Never fall back to a default key or skip HMAC to avoid 5xx errors.

## 23. Planned Campaigns and Tenant Incident Response

### 23.1. Planned Rotation

```text
tenant-42:
  child client-api   A -> B (24h grace per policy)
  child client-batch C -> D (12h grace per policy)

tenant-99:
  no action
```

These grace durations are only **illustrative operational choices**, not universal standards or anti-replay guarantees. Pick durations based on rollout speed, network delays, partner SLAs, and operation sensitivity.

### 23.2. Emergency Compromise of One Client

If only `tenant-42/client-api` leaked key A, you can revoke A for that child while `tenant-42/client-batch` and `tenant-99` keep running—**provided** secret material/IAM are properly isolated and there are no signs of wider intrusion.

### 23.3. Compromise of an Entire Tenant

If an attacker compromises `tenant-42`'s root IAM/Vault partition, you may need to revoke **multiple credentials** in `tenant-42`, disable access paths, audit all accessed key material, and re-provision over a fresh channel.

Never apply a long grace period by default to a confirmed compromised key. If an authoritative tenant-wide deny is needed, trigger it per the incident runbook before provisioning new child credentials one by one.

### 23.4. Bounded Rollback

If B has a configuration error while A is uncompromised and still permitted by policy, you can roll back to A via **CAS, auditing, and sender coordination**. Never resurrect a key A revoked due to compromise; provision a brand-new key C instead.

### 23.5. Backups Must Not Resurrect Credentials

Restoring an old catalog snapshot can revert `REVOKED` back to `CURRENT_SIGNER`. Maintain an authoritative revocation ledger, post-restore reconciliation, and integration tests ensuring restores/failovers never accidentally re-accept compromised keys.

## 24. Per-Tenant Monitoring and Auditing

A multi-client campaign must be able to answer **who has not migrated, which keys are still in use, and whether other tenants are impacted**.

Signals to record:

| Metric / Audit | Purpose |
| --- | --- |
| `tenant_rotation_campaigns_total` | Campaigns created / completed / `partial_failed` |
| `tenant_rotation_children_pending` | Child scopes not yet cut over |
| `hmac_verify_by_key_state_total` | Attempts against `current` / `verify-only` / `revoked` |
| `hmac_bad_mac_total` | Signature mismatches before/after rotation |
| `hmac_unknown_key_total` | Key lookup failures by route/service |
| `secret_store_lookup_latency` | KMS/Vault latency and availability |
| `key_cache_invalidation_lag_seconds` | Stale cache / revocation SLA tracking |
| `old_key_traffic_rate` | Clients still signing with A during grace |
| `replay_reject_total` | Nonce reuse by region |
| `tenant_authorization_denied_total` | Cross-tenant access attempts |
| `rotation_cas_conflict_total` | Concurrent modifications within the same scope |

**Cardinality and privacy:** avoid putting raw `tenantId`/`clientId` as Prometheus labels on every request when tenant counts are large. Use aggregated metrics, access-controlled audit logs, and opaque ID mappings per policy.

**Never log:** raw HMAC secrets, Base64/hex secrets, full expected MACs, secret manager tokens, or complete signed requests that may still be replay-valid.

### 24.1. Rotation Audit Event

Illustrative record:

```json
{
  "operationId": "rot-tenant-42-202611",
  "tenantId": "tenant-42",
  "clientId": "client-api",
  "oldKeyId": "k-2026-10",
  "newKeyId": "k-2026-11",
  "oldState": "CURRENT_SIGNER",
  "newState": "CURRENT_SIGNER",
  "scopeVersionBefore": 12,
  "scopeVersionAfter": 13,
  "outcome": "CUTOVER_COMMITTED"
}
```

Contains no secret material. This event also does not prove every sender has switched or every region has invalidated caches; independent metrics and acknowledgements are required.

## 25. Multi-Tenant Rotation Test Matrix

### 25.1. Unit Tests for Scope, Canonicalization, and Key Policy

| ID | Scenario | Expectation |
| --- | --- | --- |
| U01 | `tenant-42/client-api` old `VERIFY_ONLY` / new `CURRENT` | Selector picks new; verifier accepts old during grace |
| U02 | `tenant-99/client-api` uses same textual key ID | Does not collide with `tenant-42`'s key record or secret |
| U03 | `tenant-42/client-batch` shares new key ID | Scope includes client ID; distinct from `client-api` |
| U04 | Two `CURRENT_SIGNER` keys in one scope | Fails closed; never picks randomly |
| U05 | No `CURRENT_SIGNER` present | Never uses `VERIFY_ONLY` to sign new requests |
| U06 | `PENDING`/`READY` key with mathematically valid MAC | Never verifies business requests |
| U07 | `REVOKED` key still within verify time window | Never verifies |
| U08 | `serverNow == verifyFrom` | Inclusive start per policy |
| U09 | `serverNow == verifyUntil` | Reject exclusive end |
| U10 | Tenant header mismatches public path | Reject |
| U11 | Tenant ID modified in canonical input | MAC changes or lookup rejects |
| U12 | Client ID modified while key ID kept | MAC changes or lookup rejects |
| U13 | Key ID modified after signing | MAC changes or lookup rejects |
| U14 | Body bytes or raw query altered | MAC mismatch |
| U15 | Base64 Basic signature wrong padding | Reject |
| U16 | Truncated 16-byte HMAC tag | Reject |
| U17 | Non-canonical Base64URL nonce | Reject |
| U18 | Timestamp/nonce altered while keeping signature | MAC mismatch |
| U19 | Golden vectors A/B/C/D | Expected Base64 tags match |
| U20 | Foreign secret B signs `tenant-99` | Does not match expected MAC for key D |
| U21 | Scope with wrong environment/purpose | Lookup finds no key |
| U22 | Key resolver returns metadata for a different scope | Reject before secret read |

### 25.2. Integration/Security Tests for Workflows and Tenant Isolation

| ID | Scenario | Expectation |
| --- | --- | --- |
| I01 | `tenant-42` admin rotates `tenant-99` | Authorization denies before key generation |
| I02 | `tenant-42` and `tenant-99` campaigns in parallel | Independent; no global state overwrite |
| I03 | Two campaigns on same tenant/client scope | One CAS wins, the other conflicts |
| I04 | Two child rotations for different clients of same tenant | Do not overwrite each other |
| I05 | Campaign snapshots then new client joins | Late-join policy applies |
| I06 | Secret B saved, catalog update fails | Orphan reconciliation; not yet `ACTIVE` |
| I07 | Catalog `READY` while secret B missing | Cannot activate/verify B |
| I08 | Delivery response lost | Idempotent operation; never expose unlimited `GET` secret |
| I09 | CAS cutover commits yet response lost | Operation ID retry reads authoritative state |
| I10 | Region 2 cannot yet read new key B | Fails closed; rollout/prewarm resolves |
| I11 | Region 2 still verifies revoked A | Test detects revocation SLA violation |
| I12 | Cache keyed only by key ID | Test detects cross-tenant contamination |
| I13 | `tenant-42` valid MAC targeting `tenant-99` merchant | Authorization denies |
| I14 | Header tenant ID and public route differ | HTTP adapter rejects |
| I15 | Duplicate Tenant/Client/Key headers | Rejected without first/last wins |
| I16 | Gateway rewrites signed URL/body | MAC fails unless supported by contract |
| I17 | Gateway verifies and backend reserves nonce a second time | Test catches double-consumption |
| I18 | Replay `N1` with key A then key B for same principal | Rejected under cross-rotation single-use nonce policy |
| I19 | Nonce `N1` used by two distinct principals | No collision when replay scope is proper |
| I20 | Payment retry `A→B` with same `Idempotency-Key` | Single business operation |
| I21 | `tenant-99` uses `tenant-42`'s `Idempotency-Key` | Cannot read `tenant-42`'s result |
| I22 | KMS/Vault unavailable | No HMAC bypass |
| I23 | Replay store unavailable/timeout | No business execution |
| I24 | Backup restore with stale revoked key A | Does not reactivate A |
| I25 | `tenant-42` emergency suspension | Tenant-wide policy denial within SLO |
| I26 | Cross-tenant secret manager IAM read | IAM denies when unauthorized |
| I27 | HSM quota hit during 100-client campaign | Controlled throttling/retries; never fail open |
| I28 | Clock skew at `verifyUntil` boundary | Obeys server clock/consistency policy |
| I29 | Tenant migration keeps textual client ID | New tenant ownership/key enrollment; never reuse old key silently |
| I30 | Old A traffic after grace deadline | Rejected; alert/support client |

### 25.3. Fault Injection Across Stages

```text
F1. After recording campaign, before snapshotting clients
F2. After inserting PENDING B, before secret-store put
F3. After secret-store put, before catalog READY
F4. After delivering B, before client acknowledgement
F5. After ack, before CAS cutover
F6. After CAS commit, before returning response to operator
F7. Region B cache has not received CURRENT_SIGNER state
F8. Emergency revoke A while one node uses stale metadata
F9. Snapshot restored from before revocation
F10. New client joins mid-campaign
F11. Two tenants share clientId/keyId text in cache
F12. Gateway rewrites tenant route after client signs
```

For each fault, verify: **which tenant is affected**, **which keys are verify-eligible**, whether anything failed open, whether secrets/keys leaked across tenants, whether business side effects duplicated, and how the campaign reconciles.

## 26. Tenant Rotation Operations Runbook

Runbook for a tenant with dozens or hundreds of clients:

1. **Confirm operator permissions** for target tenant, environment, and purpose.
2. Create an idempotent `rotationCampaignId`; record reason, deadline, and approval.
3. Snapshot child client scopes; define late-join policy and rate limits.
4. Check current signers, key owners, secret manager readiness, Vault/KMS quotas, and IAM.
5. Provision **independent new key material per child**; save secrets and `PENDING/READY` metadata.
6. Deliver over a protected channel to each client sender; collect acknowledgements or enrollment proofs.
7. Run canary HMAC checks before cutover; prewarm verifier fleets and tenant-specific caches.
8. Execute CAS current `A→B` **per scope**, placing old keys in `VERIFY_ONLY` with a grace deadline.
9. Monitor key A/B traffic, bad MACs, replays, authorization errors, and regional parity.
10. Reconcile failed child scopes without blindly rolling back successful children.
11. After grace ends, expire/revoke old keys and confirm **every region rejects** requests signed with A.
12. Verify `tenant-99` and non-campaign tenants **had zero state changes**.
13. Confirm zero open child rotations, zero stale caches violating SLA, complete audits, and mark `COMPLETED`.
14. If compromise is detected, switch to **emergency revocation** rather than keeping planned grace.
15. Store incident/rollback/troubleshooting documentation **without raw secrets**.

### 26.1. Code Review Checklist

- [ ] Key catalog is scoped by `tenantId, clientId, environment, purpose, keyId`.
- [ ] Independent senders have distinct key material; no default tenant-global secret.
- [ ] `X-Tenant-Id`/`X-Client-Id`/`X-Key-Id` are untrusted lookup hints before HMAC.
- [ ] Signed canonical request binds public path, tenant ID, client ID, key ID, and raw body hash.
- [ ] Tenant header, route tenant, and trusted key record owner **must match**.
- [ ] Current key pointer/CAS updates **per child client scope**.
- [ ] Multi-client campaign state is never mistaken for a tenant-wide atomic transaction.
- [ ] New clients joining mid-campaign follow an explicit key-epoch policy.
- [ ] Secret lookup uses trusted catalog locators and tenant-scoped IAM.
- [ ] Caches are never keyed solely by key ID; include immutable version and revocation staleness checks.
- [ ] Planned grace has a deadline; compromised keys are revoked immediately.
- [ ] No fallback secrets or legacy HMAC algorithms on key lookup failure.
- [ ] Full 32-byte HMAC-SHA-256 tag and canonical Base64 Basic compared via `MessageDigest.isEqual`.
- [ ] Timestamp and nonce are signed; nonces are atomic per tenant/authenticated principal.
- [ ] Key rotation never changes business `Idempotency-Key` for the same intent.
- [ ] Merchant/resource authorization runs independently and never leaks cross-tenant cached results.
- [ ] Gateway distrusts client-supplied identity assertions and forged public raw URIs.
- [ ] Unit golden vectors, tenant isolation, CAS concurrency, multi-region revocation, and failure tests all exist.
- [ ] Logs/audits never expose raw secrets, Base64 secrets, or full expected HMACs.

## 27. Practice Exercise: Rotating `tenant-42` in a 500-Tenant Platform

You administer a payment API with **500 tenants**. Each tenant has 3–50 client applications. The infrastructure runs two regions, a gateway, a secret manager, a key catalog, a replay store, and a payment idempotency ledger.

Scenario: `tenant-42` is preparing to rotate while `tenant-99` stays unchanged; both have a client named `client-api` and textual key ID `k-2026-11`.

**Questions:**

1. How does a tenant differ from a client? Why might one tenant need multiple child rotations?
2. Why not issue the same HMAC secret to every client in `tenant-42`?
3. Can two tenants share the same `clientId/keyId` strings? What lookup key does the resolver need?
4. Does a request claiming `X-Tenant-Id: tenant-42` prove tenant identity?
5. Why must both the tenant ID and the public request path be signed?
6. If the path says `tenant-99` while the header says `tenant-42`, what should the verifier do?
7. Should `X-Secret-Path` from the Internet drive Vault lookups?
8. How does `CURRENT_SIGNER` differ from `VERIFY_ONLY`?
9. Why does a secret existing in Vault not mean it is `ACTIVE`?
10. Can a 100-client rotation campaign complete in a single SQL transaction?
11. If 99 child rotations succeed and 1 fails, should you roll back all 99?
12. What policy must a client joining the tenant mid-campaign follow?
13. Two operators run CAS `A→B` and `A→C` on the same client; what is the valid outcome?
14. Do two tenants rotating concurrently need a global lock?
15. If secret B is saved yet the catalog update fails, how do you handle the orphan?
16. If an operator retries a request after a timeout, why is `rotationOperationId` needed?
17. Should grace periods apply to a confirmed compromised key?
18. Key A is revoked while a cache still holds `VERIFY_ONLY`; what is the risk?
19. How many bytes is a full HMAC-SHA-256 tag? How many chars in padded Base64 Basic?
20. If `client-42` switches from key A to B, should the nonce replay key include the key ID?
21. Does the replay store stop an attacker who already holds the secret from sending a request with a new nonce?
22. When retrying a payment across rotation, which authentication fields change and which business key stays constant?
23. `tenant-42` HMAC is valid yet the merchant belongs to `tenant-99`; which layer rejects?
24. What is the golden HMAC tag for `tenant-99/client-api/key D` in the example?
25. Does HTTP/2 lowercasing header names also lowercase tenant/key IDs?
26. Gateway rewrites the path after signing: where should verification happen or how should metadata be passed?
27. How does a tenant root key differ from per-client random keys in blast radius?
28. If `tenant-42` is suspended, must you wait for every child key to expire before blocking operations?
29. Which integration test proves `tenant-99` was unaltered after `tenant-42`'s campaign?
30. During a backup restore, how do you stop revoked key A from being marked `CURRENT` again?

### Answer Hints

1. A tenant is the trust/ownership domain; a client is a sender; each client has its own keyset.
2. A shared secret allows compromise of one client to spread across the whole tenant.
3. Yes, if the namespace supports it; look up by `tenant/client/environment/purpose/keyId`.
4. No; the header is only a lookup hint before MAC verification.
5. Binds identity and target into the MAC, preventing substitution.
6. Reject the mismatch per contract.
7. No; use only trusted catalog/secret manager policies.
8. `CURRENT` signs and verifies; `VERIFY_ONLY` only verifies during grace.
9. `READY`/activation metadata, validity intervals, and readiness are required.
10. No; a SQL transaction cannot span client apps, secret stores, and regions.
11. Not by default; reconcile per child with campaign state `PARTIAL_FAILED`.
12. Late-join policy / new epoch or an additional child rotation.
13. One CAS succeeds; the other conflicts.
14. Not by default; scope locks by tenant/client and manage quotas separately.
15. Reconcile / idempotent put and cleanup; do not mark `ACTIVE`.
16. Prevents generating endless new keys or overwriting post-commit state.
17. No; emergency revocation per policy.
18. Nodes may accept the leaked key, violating the revocation SLO.
19. 32 bytes; 44 padded Base64 Basic characters.
20. No, if policy requires single-use nonces per tenant/principal across key rotation.
21. No; an attacker with the secret computes a new MAC with a fresh nonce.
22. Key ID, secret, timestamp, nonce, and signature change; `Idempotency-Key` stays the same for the same intent.
23. Business authorization, not the HMAC parser.
24. `p/dVK0oby0hP+a09pDxsPnv/PjTC65ErQEgVdDwKk4c=`.
25. No; field names are case-insensitive while values obey the contract.
26. Verify before rewriting or pass protected metadata from the gateway.
27. Root compromise impacts many derived credentials; per-client keys limit scope.
28. You can enforce a separate authoritative tenant-wide deny/suspension policy.
29. Compare authoritative key catalog/status and `tenant-99` HMAC acceptance before and after.
30. Authoritative revocation ledger/reconciliation and post-restore tests.

## 28. Summary

**Tenant rotation** coordinates replacing HMAC credentials **within a single tenant**, not swapping one global secret system-wide. In a multi-client-per-tenant model, a campaign orchestrates **multiple child rotations**: each client receives new key material/key ID, its own current selection, grace, and controlled revocation lifecycle. Rotating `tenant-42` **must never** affect `tenant-99`, even when both tenants share identical textual `clientId/keyId` values.

A trustworthy design requires a **tenant-aware key catalog, secret manager, and caches**, per-tenant operator permissions, atomic CAS on current pointers, reconciliation between DB and Vault/KMS, a late-join strategy, multi-region propagation, and a revocation SLO. Never mistake campaign state for a tenant-wide atomic transaction or for business access permissions.

On every HTTP request, the verifier must bind **tenant ID + client ID + key ID + method + public URI + signed headers + body bytes** into the canonical HMAC, select the exact secret of that tenant/client, compare the full HMAC-SHA-256 tag, check timestamp and atomic nonce, and only then establish the authenticated tenant/principal. **Authorization and business idempotency** remain independent of key rotation.

Technical proof goes beyond one valid MAC: it requires **golden vectors, cross-tenant key confusion tests, CAS concurrency tests, replay/idempotency tests, gateway ambiguity checks, cache/revocation propagation checks, and incident drills**. Those tests ensure that rotating one tenant's keys preserves every security boundary across the platform.

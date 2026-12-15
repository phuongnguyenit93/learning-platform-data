# Credential Metadata in the Key Lifecycle of HMAC HTTP Request Authentication

## 1. Problem: A Valid Signature Alone Is Not Enough to Prove a Credential Is Valid

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, the client uses a **shared secret** to compute an HMAC over a **canonical request** containing the HTTP method, raw URI/query, signed headers, and/or body digest. The server receives `keyId` from the request, finds the corresponding secret, reconstructs the canonical bytes, verifies the tag, checks timestamp/nonce for replay prevention, and then evaluates **authorization** on the actual resource.

An easily overlooked point: a secret does not exist in isolation. An HMAC tag can match a secret that has been **revoked**, a credential from a **staging environment**, a key belonging to a **disabled client**, or a **deprecated canonical contract version** that is no longer permitted. The server needs trustworthy information to decide whether that key is **authorized for verification right now**, not just the secret's raw value.

This structured collection of attributes—not the plaintext secret—is called **credential metadata**. That is the direct subject of this lesson in the **"Credential lifecycle"** chapter.

Example illustrative HTTP request:

```http
POST /v1/tenants/t-42/payments?mode=instant HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-HMAC-Key-Id: kid_m42_checkout_v7
X-HMAC-Timestamp: 1767268800
X-HMAC-Nonce: 7d46b2dd65d618a32ba74de99da88d80
X-HMAC-Signature: <base64-of-full-hmac-sha256-tag>

{"amountMinor":125000,"currency":"VND"}
```

The server might look up metadata:

```yaml
# Illustrative example; not a mandatory system config file.
keyId: kid_m42_checkout_v7
clientId: cli_checkout_42
principalId: service:merchant-42-checkout
audience: payments-api/prod
algorithm: HmacSHA256
canonicalVersion: HMAC-REQUEST/CRED-META-V1
secretRef: vault://payments/prod/hmac/kid_m42_checkout_v7
status: ACTIVE
verifyNotBefore: '2026-10-01T00:00:00Z'
verifyUntil: '2027-01-01T00:00:00Z'
revision: 27
```

`X-HMAC-Key-Id` **is an unauthenticated selector**. A client or attacker can submit someone else's real key name. Only after the server verifies the HMAC with the right secret, checks freshness/nonce, and confirms the key/client are still permitted to operate can the metadata be used to construct an **authenticated principal**. Metadata about the key's owner tenant or scope **does not replace** the authorization decision.

```mermaid
flowchart TD
    A[Untrusted HTTP request and keyId] --> B[Validate HTTP parser, header occurrences, limits]
    B --> C[Exact keyId lookup in trusted registry]
    C --> D[Candidate key metadata, not yet authenticated]
    D --> E[Trusted secretRef via Vault/KMS/HSM]
    E --> F[Rebuild canonical and verify HMAC]
    F --> G{Full tag valid?}
    G -- No --> X[Reject, do not bind principal]
    G -- Yes --> H[Timestamp, clock health, current key/client state]
    H --> I{Eligibility pass?}
    I -- No --> X
    I -- Yes --> J[Atomic reserve nonce]
    J --> K{Nonce fresh and store healthy?}
    K -- No --> X
    K -- Yes --> L[Authenticated principal from registry]
    L --> M[Authorize actual action and resource]
    M --> N[Business/idempotency workflow]
```

**Goal:** model an accurate credential record that is immutable in identity and explicit in state/revision/time windows; feed metadata into signing/verifying workflows without letting clients control policy.

### Learning Outcomes

After studying this lesson, you will be able to:

1. Distinguish `keyId`, `clientId`, `principalId`, `ownerTenantId`, `secretRef`, and the **raw HMAC secret**.
2. Design a credential metadata schema with owner, audience, algorithm, canonical version, status, timestamps, revision, and auditing.
3. Categorize **immutable identity/bindings**, **mutable lifecycle state**, and **derived eligibility**; know which fields must never be mutated after provisioning.
4. Define the `STAGED → ACTIVE → VERIFY_ONLY → REVOKED` state machine, validity windows, and rotation rules.
5. Use **exact key lookup + metadata trust boundaries** rather than inferring clients from key ID prefixes or client-asserted headers.
6. Write Java 17+ code to validate records, resolve key→client mappings, evaluate policy, and supply the right secret to HMAC verification.
7. Explain caching/revisions/consistency, mid-upload revocation, multi-region behavior, KMS failures, and nonce replay across key versions.
8. Design tests for stale metadata, key state transitions, audience mismatches, parser differentials, resource permissions, and storage failures.

## 2. What Is a Credential, and How Does Metadata Differ from the Secret?

A **credential** in this lesson is an entity used to authenticate HTTP clients. It comprises **key material** and **information specifying who may use the key, where, during what timeframe, and under which protocol**.

```text
Logical credential
  |
  +-- Public / selector metadata:
  |     keyId, clientId (trusted binding), algorithm, version, audience
  |
  +-- Lifecycle / policy metadata:
  |     status, time bounds, revision, issuance/revocation audit
  |
  +-- Trusted secret reference:
  |     secretRef -> secret manager / encrypted envelope / HSM handle
  |
  +-- Sensitive material:
        raw shared secret bytes (NEVER inside HTTP records)
```

**Credential metadata** consists of attributes used to **select, control, and monitor** the credential; it is not another term for "secret." A metadata record should not store `secretBase64` in the same row alongside client names if doing so allows audit/analytics tables to export the secret.

### 2.1 Eight Entities That Must Be Named Correctly

| Entity | Example | Trusted Source | Proof that sender is authenticated? |
| --- | --- | --- | --- |
| `keyId` | `kid_m42_checkout_v7` | Server-issued and stored; value in HTTP is an **untrusted selector** | **No**. |
| `clientId` | `cli_checkout_42` | Trusted client directory / credential record | Not before MAC passes. |
| `principalId` | `service:merchant-42-checkout` | IAM/client directory, with its own lifecycle | Only the identity *that may be assigned* after authentication. |
| `ownerTenantId` | `t-42` | Registration flow, IAM/tenant directory | **No** grant on `/tenants/t-42/*`. |
| `secretRef` | `vault://.../kid_m42_checkout_v7` | Trusted key registry | No, merely a reference to cryptographic material. |
| Raw HMAC secret | 32 random bytes per example policy | Provisioning + secret service | Ability to compute valid HMAC, not yet resource permissions. |
| `audience` | `payments-api/prod` | Service policy and key metadata | Service/environment constraint on the credential. |
| `revision` | `27` | Registry mutation/transaction | Proves a versioned metadata snapshot, **not** an HMAC signature. |

Here, **Client** means a **logical application/service/partner**. One tenant may register multiple clients; one client may own multiple key versions. Never infer a principal from IP addresses, HTTP user-agents, or filenames prefixed like a tenant.

### 2.2 Cardinality and Ownership

In a clean design:

```text
RegisteredClient (clientId) 1 ---- N HmacCredential (keyId)
HmacCredential.keyId      UNIQUE across registry
HmacCredential.clientId   immutable owner
HmacCredential.secretRef  points to this credential's dedicated secret
RegisteredClient          -> IAM principal / owner tenant
IAM principal             -> grants / resource-specific permissions
```

- One **client has multiple credentials** for rotation or serving multiple audiences per policy.
- One credential belongs to **exactly one provisioned client owner**.
- Multiple clients within the same tenant **does not imply** those clients share a secret.
- Two key IDs of two different clients **must not** point to the same raw secret if signers must be cryptographically distinguishable.
- **Do not reuse key IDs** after revocation/deletion, because caches and historical audits may retain the old meaning.

If someone transfers ownership of a client/tenant, never silently reassign a credential already known to the old owner to the new owner. Require admin authorization, compromise assessment, revocation/reissuance of key material, and auditing.

### 2.3 Claims from Requests Are Untrusted Data

```http
X-HMAC-Key-Id: kid_m42_checkout_v7
X-Client-Id: cli_admin
X-Tenant-Id: t-99
X-HMAC-Algorithm: HmacSHA1
X-HMAC-Version: legacy
```

The server **must not** use `X-Client-Id` as the principal, `X-Tenant-Id` as permission, or allow `X-HMAC-Algorithm` to override the algorithm in metadata. If an endpoint accepts a claim affecting semantics, that claim must be **signed per the contract version** and **verified** against a trusted source; an HMAC signature on a claim **does not make the claim true** if the client has signing capability yet lacks authority to assert it.

## 3. Anatomy of Credential Metadata: What Should a Record Contain?

A good schema must unambiguously answer before every request: *which key, who owns it, where is it used, under what algorithm/protocol, when can it verify, has it been revoked, and which revision is the current record?*

### 3.1 Core Fields Table

| Field | Example | Immutable or Mutable? | Security Rule |
| --- | --- | --- | --- |
| `keyId` | `kid_m42_checkout_v7` | **Immutable** | Unique, opaque/exact, never reused. |
| `clientId` | `cli_checkout_42` | **Immutable ownership binding** | Looked up from registry; never taken from HTTP claims. |
| `secretRef` | `vault://payments/prod/hmac/kid_m42_checkout_v7` | **Immutable material identity** (provider envelope may rewrap) | Accessed only by permitted services; never concatenate path from key ID. |
| `algorithm` | `HmacSHA256` | **Immutable** per credential | Reject algorithm downgrades from clients. |
| `canonicalVersion` | `HMAC-REQUEST/CRED-META-V1` | **Immutable** | Server pins exact canonical bytes/signed fields. |
| `audience` | `payments-api/prod` | **Immutable** or reissue on change | Never verify staging keys in production. |
| `status` | `STAGED`, `ACTIVE`, `VERIFY_ONLY`, `REVOKED` | **Mutable via state machine** | Controlled transitions; revocation irreversible per protocol. |
| `verifyNotBefore` | `2026-10-01T00:00:00Z` | Lifecycle policy, audited changes | Inclusive bound, checked against server clock. |
| `verifyUntil` | `2027-01-01T00:00:00Z` | Lifecycle policy, audited changes | Exclusive bound, deny verification after expiration. |
| `issuedAt` | `2026-09-28T10:00:00Z` | Immutable | Server-determined issuance timestamp. |
| `revokedAt` | `null` or revocation timestamp | Write-once audit/state | Never reset to null to resurrect a key. |
| `revision` | `27` | Monotonically incremented on update | Detects stale caches / concurrent updates. |
| `purpose`/`usage` | `REQUEST_HMAC_VERIFY` | Immutable or versioned policy | Prevents misusing a key for encryption/JWT/other MACs. |
| `metadataIssuer` | `credential-registry-prod` | Immutable provenance | Identifies trust domain, never from client headers. |

In a real product, additional fields may be necessary: `lastUsedAt` (telemetry, not for auth), `rotationGroupId`, old key's `verifyUntil`, `ownerOrgId`, `createdBy`, `approvedBy`, `secretMaterialVersion`, `kmsKeyRef`, `revocationReasonCode`, `policyRevision`. Every added field must answer: **does it affect security decisions, who is its authoritative source, must it be immutable, and must it be signed/preserved across caching/replication?**

### 3.2 Split Metadata into Three Groups Instead of Making Every Field Freely Editable

**A. Immutable identity/cryptographic bindings:**

```text
keyId
clientId
secretMaterialIdentity / trusted secretRef
algorithm
canonicalVersion
audience
issuedAt
purpose
```

**B. Lifecycle policy, updated via authorized workflows:**

```text
status
verifyNotBefore
verifyUntil
revokedAt
revision
rotation deadlines
```

**C. Derived/runtime facts, never used as trusted mutable input:**

```text
mayVerifyNow = f(status, notBefore, until, serverNow,
                 clientEnabled, keyPolicy, audience, revision)
isExpired = serverNow >= verifyUntil
requestAuthenticated = (MAC && timestamp && nonce && key/client-current)
resourceAuthorized = authorize(principal, action, resource)
```

`isExpired` can be a **computed value** from `verifyUntil`, without necessarily requiring a database `EXPIRED` status updated every second by a job. Even if a materialized `EXPIRED` status exists for operations, the verifier must still check **real time** so it never accepts an expired key just because a scheduled job lagged.

### 3.3 Metadata Can Be Sensitive Even Without Secrets

Key ID, client ID, owner tenant, `secretRef`, expiry, revocation status, and usage counts can reveal org structure, environments, rotation schedules, or operational capacity. Restrict read/export privileges on these tables; **never log full `secretRef` or all metadata attributes** merely because they are not raw secrets. And certainly never let untrusted `keyId` values become unbounded-cardinality metric labels.

## 4. Credential Lifecycle and States Must Have Clear Semantics

A credential should transition through explicit states updated by an **authenticated and authorized management-plane workflow** — never by client HTTP requests.

### 4.1 Illustrative State Machine

```mermaid
stateDiagram-v2
    [*] --> STAGED: Provision secret + metadata
    STAGED --> ACTIVE: Approve + deliver + enable
    STAGED --> REVOKED: Cancel provisioning
    ACTIVE --> VERIFY_ONLY: Rotation cutover
    ACTIVE --> REVOKED: Compromise / admin revoke
    VERIFY_ONLY --> REVOKED: End grace / compromise
    REVOKED --> [*]: Tombstone retained
```

| State | Allowed to **verify requests**? | Allowed to sign **new attempts**? | Notes |
| --- | --- | --- | --- |
| `STAGED` | **No** | **No** | Metadata/secret in preparation; provisioning/approval incomplete. |
| `ACTIVE` | **Conditionally yes** | **Yes**, while client enabled and within validity | MAC, audience, canonical version, time, and nonce still required. |
| `VERIFY_ONLY` | **Conditionally yes** | Client **should stop creating new attempts** with old key | Allows verifying valid requests during migration grace per policy. |
| `REVOKED` | **No** | **No** | Immediate revocation; cannot "resurrect" via old timestamps. |
| `EXPIRED` (derived) | **No** if `now >= verifyUntil` | **No** | Need not be a persisted state. |

**Conditional "yes" to verify** means: state permits it, server time is within the key validity window, key/client are current, algorithm/version/audience are valid, HMAC matches, and timestamp/nonce are valid. `VERIFY_ONLY` does not mean "anyone holding the secret can authenticate forever"; it remains bounded by `verifyUntil` and revocation.

### 4.2 Which State Transitions Should Be Forbidden?

- `REVOKED → ACTIVE`: avoid reusing a revoked credential; issue a **new key ID and new secret**.
- `VERIFY_ONLY → ACTIVE` via a self-declared HTTP header: clients have no authority over lifecycle.
- `STAGED → ACTIVE` before the secret is protected, provisioned to the client, or owner-approved: never issue half-baked credentials.
- `Client A's ACTIVE key → Client B's ACTIVE key` via owner update: changing identity while keeping material already known to A.
- Ignoring `verifyUntil` because cached status says `ACTIVE`: persisted status never overrides the time window.

Real designs may include additional states like `SUSPENDED`, `PENDING_DELETE`, `COMPROMISED`, or `DESTROYED`. Distinguish **recoverable suspension under a process** from **irreversible revocation**; this lesson uses a four-state model to minimize ambiguity.

### 4.3 A Revocation Is a Security Event, Not Just an SQL UPDATE

Revocation workflow:

```text
Authenticated, authorized security operator
  -> verify tenant/client ownership, approvals, reason
  -> atomic status=REVOKED, revokedAt=serverNow, revision++
  -> append immutable audit event
  -> publish cache invalidation / revocation event
  -> enforce revocation SLO across verifiers and gateways
  -> prevent future HMAC acceptance with this key
  -> rotate/reissue credential if client remains legitimate
```

If the registry in region A writes `REVOKED` while region B keeps caching `ACTIVE` for minutes, a state machine on paper **is insufficient**. You need consistency/invalidation/authoritative rechecks, fail-closed behavior if freshness cannot meet the SLO, and integration tests for revocation occurring mid-flight on long requests.

## 5. Time: `issuedAt`, `notBefore`, `verifyUntil`, and Signed Timestamp

There are multiple distinct clocks/bounds:

- `issuedAt`: when the server issued metadata; for audit, not necessarily when the key starts verifying.
- `verifyNotBefore`: **earliest instant** the server allows the key to verify (inclusive).
- `verifyUntil`: **first instant** the key is no longer allowed to verify (exclusive).
- `revokedAt`: revocation event at any time, **taking precedence over** all time bounds.
- `X-HMAC-Timestamp`: **client-signed** timestamp per request; used for freshness, **not data that rewrites key state history**.
- `serverNow`: trusted clock at **the instant the server makes the authentication decision**.

### 5.1 Key Validity Window Is a Half-Open Interval

```text
Valid key time:
    verifyNotBefore <= serverNow < verifyUntil

Example:
    verifyNotBefore = 2026-10-01T00:00:00Z
    verifyUntil     = 2027-01-01T00:00:00Z

At 2026-10-01T00:00:00Z  => time condition PASS
At 2027-01-01T00:00:00Z  => time condition FAIL
```

Using a half-open interval `[notBefore, until)` makes rotation transitions unambiguous and rejects keys at the exact expiration instant. If a system picks different boundary conventions, document them **precisely in the contract** and write boundary tests.

### 5.2 A Fresh Timestamp Does Not Legalize a Revoked Key

A particularly dangerous bug:

```text
key.status = REVOKED at 12:00:00
request.signedTimestamp = 11:59:50
serverNow = 12:00:05

Wrong:
    signedTimestamp < revokedAt
    => "client signed while key active, accept"

Correct:
    key is REVOKED at verification decision
    => reject regardless of signedTimestamp
```

The server cannot be sure the client **actually signed** at the time written in the request; an actor holding the secret can re-sign and fill in any timestamp within the freshness window. Especially after compromise, "grandfathering" requests by declared timestamp extends the abuse window.

### 5.3 Do Not Confuse Key Verify Window with Request Freshness Window

| Policy | Used to | Example |
| --- | --- | --- |
| Credential `verifyNotBefore`/`verifyUntil` | Determine **whether the key is eligible to verify now** | Validity over days/months. |
| HMAC request timestamp | Bound **the age of an individual signed request** | Accept skew `[-300s,+30s]`. |
| Nonce retention TTL | Remember reserved attempts across the entire freshness lifetime | `>=360s` in the illustrative skew/margin model. |
| Metadata cache TTL | Bound staleness of key/client status data | Governed by revocation propagation SLO, not nonce TTL. |
| Idempotency retention | Prevent duplicate **business intent** across multiple signed attempts | Per business contract, often much longer. |

If an API widens its freshness window, recalculate the nonce TTL; **never** use key expiration as the nonce TTL. If a key is revoked, still never blindly wipe the nonce store in a way that compromises security state for other keys or replay domains.

### 5.4 Clock Skew and Verification Timing

Illustrative freshness acceptance:

```text
serverNow - 300 <= signedEpochSeconds <= serverNow + 30
```

Timestamps are normalized to Unix epoch **seconds**, ASCII decimal with no leading zeros except `0`, and included in the HMAC. Clock health must be monitored; if a replica jumps backward by minutes, "still ACTIVE" might be misjudged against `verifyUntil` or nonce retention. When the clock is untrustworthy, **fail closed**.

For large uploads, verify-time policy usually rechecks key status and freshness **after computing the body digest**, right before nonce reservation/admission. If a key is revoked during streaming, a lookup at request start alone is insufficient.

## 6. Metadata Is Server Policy, Not a Client Suggestion

### 6.1 Key ID Is Only for Exact Lookup

Wrong:

```java
String keyId = request.header("X-HMAC-Key-Id");
String client = keyId.split(":")[0]; // WRONG: untrusted mapping
String algorithm = request.header("X-HMAC-Algorithm"); // WRONG: downgrade input
var secret = vault.load("keys/" + keyId); // WRONG: path from raw header
securityContext.setPrincipal(client); // WRONG: MAC not verified
```

Architecturally right:

```text
untrustedKeyId
  -> syntax/length validation
  -> exact lookup in trusted credential registry
  -> immutable key record: clientId, algorithm, version, audience, secretRef
  -> current client directory: principalId + client status
  -> trusted secret provider by secretRef (NOT caller-supplied path)
  -> HMAC verification with precisely this key
  -> timestamp/nonce + current key/client state
  -> authenticated principal and independent authorization
```

**Never try multiple secrets** when HMAC fails: if key ID A fails tag verification, iterating over keys B/C or legacy algorithms to "save the request" blurs identity, increases timing/DoS exposure, and may accidentally use a revoked key.

### 6.2 Domain Separation via Audience and Canonical Version

A key with metadata `audience=payments-api/prod` must not verify requests on `payments-api/staging` or `orders-api/prod` merely because the client knows the secret.

The canonical contract should sign an **audience line** determined by **server service policy** and verify `credential.audience == expectedAudience`. Never use client-declared `Host`, `X-Forwarded-Host`, or `X-Audience` to replace the server audience.

Likewise, metadata must pin:

```text
algorithm = HmacSHA256
canonicalVersion = HMAC-REQUEST/CRED-META-V1
tagLength = 32 raw bytes (full HMAC tag)
signatureEncoding = standard padded Base64
signedFields = method + raw target + selected headers
               + keyId + timestamp + nonce + body digest
```

If a client also sends `X-HMAC-Algorithm: HmacSHA1` or `X-HMAC-Version: legacy`, the server must not downgrade. To upgrade algorithms/versions, issue explicit version/key policies and validate with cross-language golden vectors.

### 6.3 Having `ownerTenantId` in Credential Metadata Does Not Grant Permission

Suppose a client belonging to `t-42` holds a valid HMAC key. The client signs:

```http
POST /v1/tenants/t-99/payments HTTP/1.1
X-HMAC-Key-Id: kid_m42_checkout_v7
X-HMAC-Signature: <valid-hmac-tag-from-secret-holding-client>
```

The MAC may **pass** because the client knows the secret; the request must still be **denied by authorization** if the principal lacks permission to create payments for tenant `t-99`. `ownerTenantId` identifies the credential's administrative owner, **not an automatic role**, especially when delegation, resource ownership, and business limits exist.

## 7. An HMAC Canonical Contract Using Credential Metadata

To illustrate where metadata fields sit in authentication, this lesson uses the educational contract `HMAC-REQUEST/CRED-META-V1`. This is a **custom-defined protocol**, not a default wire standard for all services.

### 7.1 Contract Rules

| Component | CRED-META-V1 Rule |
| --- | --- |
| HTTP method | Actually received `POST`; method override forbidden. |
| Raw target | Origin-form `/v1/tenants/t-42/payments?mode=instant`, do not auto-decode/sort query. |
| Audience | `payments-api/prod` from server config, must match credential metadata. |
| Content-Type | Exactly one `Content-Type: application/json` header. |
| Key ID | Exactly one `X-HMAC-Key-Id`, ASCII allowlist; put raw value into canonical. |
| Timestamp | `X-HMAC-Timestamp`, canonical ASCII Unix epoch seconds; signed in HMAC. |
| Nonce | `X-HMAC-Nonce`, 16 random bytes / 32 lowercase hex; signed in HMAC. |
| Body | Raw application body bytes after HTTP framing, before transforms; demo forbids `Content-Encoding`. |
| Digest | SHA-256(raw body bytes), 64 lowercase hex chars. |
| Encoding | **11 lines** UTF-8 separated by LF `0x0A`, **no trailing LF**. |
| MAC | `HmacSHA256`, full 32-byte tag, standard Base64 with padding. |
| Secret | Retrieved via `secretRef` on trusted key record, **never** sent over HTTP. |
| Policy | Metadata algorithm/version/audience/status/client/current state verified independently. |

### 7.2 11-Line Canonical Bytes

```text
HMAC-REQUEST/CRED-META-V1
HMAC-SHA256
POST
/v1/tenants/t-42/payments?mode=instant
audience:payments-api/prod
content-type:application/json
x-hmac-key-id:kid_m42_checkout_v7
x-hmac-timestamp:1767268800
x-hmac-nonce:7d46b2dd65d618a32ba74de99da88d80
body-size:<actual-raw-body-byte-count>
body-sha256:<lowercase-hex-sha256-exact-body>
```

The two lines `body-size`/`body-sha256` contain **placeholders**, which must be replaced with the actual byte length and digest before signing. `1767268800` corresponds to **2026-01-01T12:00:00Z**, serving strictly as a fixture timestamp, not a valid production request at any other time.

A client signs:

```text
bodyBytes      = stable snapshot of exact serialized body
bodyDigest     = SHA256(bodyBytes)
canonicalBytes = UTF8(joinLF(exact_11_lines_without_final_LF))
macBytes       = HMAC_SHA256(clientSharedSecret, canonicalBytes)
signature      = BASE64_STANDARD_PADDED(macBytes)
```

The server reconstructs canonical bytes from **the actual request received at the trust boundary**, never trusting a precomputed `canonicalRequest` string sent by the client. Because `x-hmac-key-id`, timestamp, and nonce are signed, someone without the secret cannot alter them while keeping a valid MAC. However, **a client with the secret can still sign an unauthorized claim**; trusted metadata and authorization remain separate barriers.

### 7.3 Why Not Sign Raw `status`/`revision` in Every HTTP Request?

A tempting option is requiring clients to include `keyStatus=ACTIVE`, `keyRevision=27` in the HMAC. However, those are **server metadata** that change on revocation or rotation, and the client has no authority to dictate them. In this contract:

- The client signs the **key ID**, not a self-asserted status demanding acceptance.
- The server reads **current** key status/revision and client status from the trusted control plane.
- The server uses its pinned policy version to build canonical bytes and verify the HMAC.
- If another signed hint is needed, a new protocol version must define its semantics and **still recheck** against the registry.

A client signing the string "ACTIVE" only proves they know the secret; it does not prove the key is still `ACTIVE` on the server.

## 8. SQL Schema: Enforcing Uniqueness, Ownership, and Auditing

The following SQL illustrates **a suggested PostgreSQL model**; it does not automatically provide IAM/KMS protection and is not a verified production migration.

### 8.1 Client Directory and Credential Registry

```sql
CREATE TABLE registered_api_clients (
    client_id             VARCHAR(96) PRIMARY KEY,
    principal_id          VARCHAR(128) NOT NULL,
    owner_tenant_id       VARCHAR(96) NOT NULL,
    status                VARCHAR(16) NOT NULL
                          CHECK (status IN ('ENABLED', 'DISABLED')),
    revision              BIGINT NOT NULL CHECK (revision >= 1),
    created_at            TIMESTAMPTZ NOT NULL,
    updated_at            TIMESTAMPTZ NOT NULL
);

CREATE TABLE hmac_credentials (
    key_id                VARCHAR(96) PRIMARY KEY,
    client_id             VARCHAR(96) NOT NULL
                          REFERENCES registered_api_clients(client_id),
    key_version           INTEGER NOT NULL CHECK (key_version >= 1),
    secret_ref            VARCHAR(256) NOT NULL UNIQUE,

    algorithm             VARCHAR(32) NOT NULL
                          CHECK (algorithm = 'HmacSHA256'),
    canonical_version     VARCHAR(64) NOT NULL
                          CHECK (canonical_version =
                          'HMAC-REQUEST/CRED-META-V1'),
    audience              VARCHAR(128) NOT NULL,
    usage_purpose         VARCHAR(32) NOT NULL
                          CHECK (usage_purpose = 'REQUEST_HMAC_VERIFY'),

    status                VARCHAR(16) NOT NULL
                          CHECK (status IN
                          ('STAGED','ACTIVE','VERIFY_ONLY','REVOKED')),
    verify_not_before     TIMESTAMPTZ NOT NULL,
    verify_until          TIMESTAMPTZ NOT NULL,
    issued_at             TIMESTAMPTZ NOT NULL,
    revoked_at            TIMESTAMPTZ,

    revision              BIGINT NOT NULL CHECK (revision >= 1),
    updated_at            TIMESTAMPTZ NOT NULL,
    UNIQUE (client_id, key_version),
    CHECK (verify_not_before < verify_until),
    CHECK (status <> 'REVOKED' OR revoked_at IS NOT NULL)
);

CREATE INDEX idx_hmac_credentials_client
    ON hmac_credentials (client_id);
```

**Note:** SQL `CHECK(status <> 'REVOKED' OR revoked_at IS NOT NULL)` only enforces that a revoked record has a timestamp. It **does not** prevent `REVOKED → ACTIVE`, does not keep owner bindings immutable, and does not guarantee `secret_ref` points to the right material. Those invariants require restricted write privileges, transactional workflows, audit/event logs, constraints/triggers, or an append-only registry.

### 8.2 Immutable Audit Events

```sql
CREATE TABLE credential_lifecycle_audit (
    event_id              UUID PRIMARY KEY,
    key_id                VARCHAR(96) NOT NULL,
    previous_revision     BIGINT,
    new_revision          BIGINT NOT NULL,
    action                VARCHAR(40) NOT NULL,
    actor_principal_id    VARCHAR(128) NOT NULL,
    reason_code           VARCHAR(64),
    occurred_at           TIMESTAMPTZ NOT NULL,
    request_correlation   VARCHAR(128)
);
```

An audit trail should prove **who** provisioned/activated/rotated/revoked, **when**, for **which credential**, from/to which revision, and with what owner/client mapping. Never store raw shared secrets, raw DEKs, KEKs, expected HMACs, or full HTTP Authorization headers in audit records.

### 8.3 Data Bugs That Make Identity Ambiguous

| Schema/workflow bug | Consequence |
| --- | --- |
| Two records share `keyId` | Exact lookup no longer selects a unique credential. |
| Key's `clientId` can be arbitrarily changed | Old secret known to owner A can impersonate owner B. |
| `secretRef` mutable without version/audit | Cache reads old material while metadata points to new material. |
| `algorithm`/`canonicalVersion` changed on the same `keyId` | Same credential allows conflicting signature interpretations, downgrade risk. |
| Missing `revision` or out-of-order updates | Stale regions/caches go undetected. |
| No tombstone retained after revoke/delete | Old key ID could be reused after delete/restore. |
| Write permissions on credential table granted to API verifier | Runtime compromise can self-issue keys/principals. |
| Storing raw HMAC secret in columns readable by analytics/DBAs | Data leak enables attackers to sign new requests. |

**A single transaction updating metadata is insufficient** if key registry, client directory, secret store, and audit reside in different systems. You need consistency boundaries, choreography/outbox for events, fail-closed handling, and appropriate reconciliation.

## 9. Java 17+: Immutable Metadata Model and Verification Conditions

The Java 17 example below separates **key metadata** from **client metadata**, while distinguishing a **candidate for HMAC checking** from an **authenticated principal**. The code illustrates types/policy rather than implementing a database/KMS adapter.

### 9.1 `CredentialMetadataV1`

```java
import java.time.Instant;
import java.util.Objects;
import java.util.Optional;
import java.util.regex.Pattern;

public final class CredentialMetadataV1 {
    private static final Pattern KEY_ID =
            Pattern.compile("[A-Za-z0-9._:-]{1,96}");
    private static final Pattern CLIENT_ID =
            Pattern.compile("[A-Za-z0-9._:-]{1,96}");

    public enum KeyState { STAGED, ACTIVE, VERIFY_ONLY, REVOKED }
    public enum ClientState { ENABLED, DISABLED }

    public record KeyRecord(
            String keyId,
            String clientId,
            String secretRef,
            String audience,
            String algorithm,
            String canonicalVersion,
            String usagePurpose,
            KeyState status,
            Instant verifyNotBefore,
            Instant verifyUntil,
            Instant issuedAt,
            Instant revokedAt,
            long revision) {

        public KeyRecord {
            if (keyId == null || !KEY_ID.matcher(keyId).matches()
                    || clientId == null
                    || !CLIENT_ID.matcher(clientId).matches()
                    || secretRef == null || secretRef.isBlank()
                    || !"payments-api/prod".equals(audience)
                    || !"HmacSHA256".equals(algorithm)
                    || !"HMAC-REQUEST/CRED-META-V1"
                            .equals(canonicalVersion)
                    || !"REQUEST_HMAC_VERIFY".equals(usagePurpose)
                    || status == null
                    || verifyNotBefore == null || verifyUntil == null
                    || !verifyNotBefore.isBefore(verifyUntil)
                    || issuedAt == null || revision < 1
                    || (status == KeyState.REVOKED
                        && revokedAt == null)) {
                throw new IllegalArgumentException(
                        "Invalid trusted key metadata");
            }
        }

        public boolean mayVerifyAt(Instant now) {
            Objects.requireNonNull(now);
            return (status == KeyState.ACTIVE
                    || status == KeyState.VERIFY_ONLY)
                    && !now.isBefore(verifyNotBefore)
                    && now.isBefore(verifyUntil)
                    && revokedAt == null;
        }
    }

    public record ClientRecord(
            String clientId,
            String principalId,
            String ownerTenantId,
            ClientState status,
            long revision) {

        public ClientRecord {
            if (clientId == null
                    || !CLIENT_ID.matcher(clientId).matches()
                    || principalId == null || principalId.isBlank()
                    || ownerTenantId == null || ownerTenantId.isBlank()
                    || status == null || revision < 1) {
                throw new IllegalArgumentException(
                        "Invalid trusted client metadata");
            }
        }

        public boolean enabled() {
            return status == ClientState.ENABLED;
        }
    }

    // CANDIDATE is a record eligible to try MAC, not a granted identity.
    public record Candidate(
            KeyRecord key,
            ClientRecord client) {
        public Candidate {
            Objects.requireNonNull(key);
            Objects.requireNonNull(client);
            if (!key.clientId().equals(client.clientId())) {
                throw new IllegalArgumentException(
                        "Key/client owner mismatch");
            }
        }
    }

    public interface KeyRegistry {
        Optional<KeyRecord> exactLookup(String keyId);
        // Must verify revision/status/immutable bindings against
        // authoritative state and revocation SLO; outage => throw.
        boolean stillCurrentAndAllowed(KeyRecord observed, Instant now);
    }

    public interface ClientDirectory {
        Optional<ClientRecord> exactLookup(String clientId);
        boolean stillCurrentAndEnabled(ClientRecord observed);
    }

    private final KeyRegistry registry;
    private final ClientDirectory clients;

    public CredentialMetadataV1(
            KeyRegistry registry, ClientDirectory clients) {
        this.registry = Objects.requireNonNull(registry);
        this.clients = Objects.requireNonNull(clients);
    }

    public Optional<Candidate> selectCandidate(
            String untrustedKeyId, Instant now) {

        Objects.requireNonNull(now);
        if (untrustedKeyId == null
                || !KEY_ID.matcher(untrustedKeyId).matches()) {
            return Optional.empty();
        }

        // Exact lookup: DO NOT derive client from keyId prefix.
        Optional<KeyRecord> found =
                registry.exactLookup(untrustedKeyId);
        if (found.isEmpty()) return Optional.empty();
        KeyRecord key = found.get();

        if (!untrustedKeyId.equals(key.keyId())
                || !key.mayVerifyAt(now)) {
            return Optional.empty();
        }

        Optional<ClientRecord> clientFound =
                clients.exactLookup(key.clientId());
        if (clientFound.isEmpty()) return Optional.empty();

        ClientRecord client = clientFound.get();
        if (!client.enabled()) return Optional.empty();

        return Optional.of(new Candidate(key, client));
    }

    public boolean recheckAtAdmission(
            Candidate candidate, Instant now) {
        Objects.requireNonNull(candidate);
        Objects.requireNonNull(now);
        return candidate.key().mayVerifyAt(now)
                && registry.stillCurrentAndAllowed(
                        candidate.key(), now)
                && clients.stillCurrentAndEnabled(
                        candidate.client());
    }
}
```

### 9.2 Read the Code as Policy, Not as a Security "Certificate"

1. `selectCandidate` only returns a record to **attempt HMAC verification**. It never produces an `AuthenticatedPrincipal`.
2. Each `KeyRecord` pins `algorithm`, `canonicalVersion`, `audience`, and `usagePurpose`. Never accept client-declared version values to override metadata.
3. `KeyRecord.mayVerifyAt(now)` checks `[notBefore, until)` and verifiable states; `revokedAt != null` always blocks.
4. `ClientRecord.enabled()` is a separate check; an `ACTIVE` key does not override a `DISABLED` client.
5. `Optional.empty()` represents not-found or policy denial when the store **is healthy**. Registry/Vault outages must throw and be handled **fail-closed** by the pipeline; adapters must not convert timeouts into empty and fall back.
6. `recheckAtAdmission` requires comparing snapshots against authoritative revision/status; interfaces alone do not prove DB/cache consistency. Stale caches across replicas and revocation timing require explicit control.
7. `Candidate` holds trusted data but **carries no proof that the MAC passed**. In production, restrict constructor/API visibility of the final authenticated context so business code cannot fabricate principals from candidates.
8. `secretRef` is a trusted string from the registry. Only IAM-authorized secret providers may resolve it; **never** build Vault paths from raw `X-HMAC-Key-Id`.
9. The snippet pins `payments-api/prod` because the lesson showcases one service. In multi-audience systems, validate the expected audience from **server endpoint configuration**, never letting requests pick the audience.
10. `ClientRecord.principalId`/`ownerTenantId` do not automatically become resource permissions: authorization must still query current grants.

### 9.3 Why Java Record Immutability Is Not Enough

Java `record` ensures field references do not change after construction, but it **does not** make the database immutable, does not prevent conflicting records with the same `keyId` from emerging via replication, and does not prevent callers from constructing fake records in unit tests.

Real security immutability requires:

- Unique/tombstone policy in the registry, never reusing key IDs.
- Administrative/DB write restrictions on key owner/algorithm/version/secret material.
- Revision/CAS and event logging whenever status/time policies change.
- Metadata serialization/versioning with validators on both producer and consumer.
- Integrity-protected channels for metadata across registry, cache, gateway, and verifier.
- Testing stale replicas/restores and change audits.

**Linking to the verification step:** Only after obtaining a `Candidate` from trusted metadata may the server load the **exact `secretRef`**, compute the HMAC over the received request, check freshness/nonce, and decide whether to attach a principal.

## 10. Java 17+: Using Metadata to Build the Canonical Request and Verify the MAC

The next step after `CredentialMetadataV1.selectCandidate` is retrieving the **exact HMAC secret from the trusted reference**, without placing the raw secret into metadata or HTTP responses.

### 10.1 `CredentialCanonicalV1`: 11-Line Canonical Builder

This example class supports **one fixed endpoint** of the `CRED-META-V1` contract. For multiple routes/proxies, an independent raw-target parser and tested URI canonicalization contract are required. `Content-Encoding` is unsupported in this illustration; ingress must reject if this header appears, even with value `identity`, before hashing the body.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.HexFormat;
import java.util.Objects;

public final class CredentialCanonicalV1 {
    public static final String RAW_TARGET =
            "/v1/tenants/t-42/payments?mode=instant";

    private CredentialCanonicalV1() {}

    public static byte[] build(
            CredentialMetadataV1.KeyRecord trustedKey,
            String actualMethod,
            String actualRawTarget,
            String actualContentType,
            String wireKeyId,
            String signedTimestampSeconds,
            String signedNonceHex,
            byte[] actualRawBody) {

        Objects.requireNonNull(trustedKey);
        Objects.requireNonNull(actualRawBody);

        if (!"POST".equals(actualMethod)
                || !RAW_TARGET.equals(actualRawTarget)
                || !"application/json".equals(actualContentType)
                || !trustedKey.keyId().equals(wireKeyId)
                || !"payments-api/prod".equals(trustedKey.audience())
                || !"HmacSHA256".equals(trustedKey.algorithm())
                || !"HMAC-REQUEST/CRED-META-V1"
                        .equals(trustedKey.canonicalVersion())
                || signedTimestampSeconds == null
                || !signedTimestampSeconds.matches(
                        "(0|[1-9][0-9]{0,11})")
                || signedNonceHex == null
                || !signedNonceHex.matches("[0-9a-f]{32}")) {
            throw new IllegalArgumentException(
                    "Invalid CRED-META-V1 signed request");
        }

        final String bodyDigest;
        try {
            bodyDigest = HexFormat.of().formatHex(
                    MessageDigest.getInstance("SHA-256")
                            .digest(actualRawBody));
        } catch (GeneralSecurityException providerUnavailable) {
            throw new IllegalStateException(
                    "SHA-256 unavailable", providerUnavailable);
        }

        String canonicalText = String.join("\n",
                "HMAC-REQUEST/CRED-META-V1",
                "HMAC-SHA256",
                actualMethod,
                actualRawTarget,
                "audience:" + trustedKey.audience(),
                "content-type:" + actualContentType,
                "x-hmac-key-id:" + wireKeyId,
                "x-hmac-timestamp:" + signedTimestampSeconds,
                "x-hmac-nonce:" + signedNonceHex,
                "body-size:" + actualRawBody.length,
                "body-sha256:" + bodyDigest);

        return canonicalText.getBytes(StandardCharsets.UTF_8);
    }
}
```

**Analysis points:**

- `trustedKey` came from an **exact registry lookup**, yet is not yet treated as an authenticated identity. It supplies trusted audience/algorithm/version rather than letting the request choose them.
- `wireKeyId` must **exactly** match `trustedKey.keyId` and appears in the canonical request, so tampering with the wire key selector alters the MAC.
- `actualRawTarget` and `actualRawBody` must come from **the request at the trust boundary after HTTP framing checks**; never use a URI/body transformed by another parser or a client-supplied canonical string.
- The endpoint is **pinned** because the example does not attempt to model every URL-encoding quirk. Real systems must test encoded slashes, percent casing, duplicate query params, dot segments, HTTP/2 `:path`, and routing semantics.
- The body's SHA-256 is a **64-char lowercase hex digest** bound into the HMAC. It digests raw bytes, not a re-serialized JSON semantic object.
- No trailing LF. `String.join` with 11 elements produces the 11 lines mandated by the contract.
- `body-size` counts bytes, not trusting `Content-Length` or `String.length()`.
- Metadata `status`, `revision`, and `clientId` **are not inside the canonical string**: the server evaluates them against current state; never allow clients to demand old-state restoration.

### 10.2 `CredentialMacVerifierV1`: Strict Decode and Full Raw Tag Comparison

```java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

public final class CredentialMacVerifierV1 {
    private CredentialMacVerifierV1() {}

    public static boolean verifyFullTag(
            SecretKey trustedHmacKey,
            byte[] canonicalBytes,
            String suppliedBase64) {

        if (trustedHmacKey == null
                || canonicalBytes == null
                || suppliedBase64 == null
                || !suppliedBase64.matches("[A-Za-z0-9+/]{43}=")) {
            return false;
        }

        final byte[] supplied;
        try {
            supplied = Base64.getDecoder().decode(suppliedBase64);
        } catch (IllegalArgumentException badBase64) {
            return false;
        }

        // Full HMAC-SHA256 tag = 32 bytes; Base64 must be canonical.
        if (supplied.length != 32
                || !Base64.getEncoder().encodeToString(supplied)
                        .equals(suppliedBase64)) {
            Arrays.fill(supplied, (byte) 0);
            return false;
        }

        final byte[] expected;
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(trustedHmacKey);
            expected = mac.doFinal(canonicalBytes);
        } catch (GeneralSecurityException unavailable) {
            Arrays.fill(supplied, (byte) 0);
            // Infrastructure/provider failure is not authentication success.
            throw new IllegalStateException(
                    "HMAC provider unavailable", unavailable);
        }

        try {
            // 32-byte fixed-length comparison, no early-exit String MAC.
            return expected.length == 32
                    && MessageDigest.isEqual(expected, supplied);
        } finally {
            Arrays.fill(expected, (byte) 0);
            Arrays.fill(supplied, (byte) 0);
        }
    }
}
```

`MessageDigest.isEqual` is appropriate for comparing **MAC bytes**, rather than `String.equals` or a hand-written loop returning on the first mismatched byte. `String.equals` during re-encoding only checks **the caller-supplied format** against bytes decoded from that same input, not the secret-dependent expected tag.

**More important than the cryptographic primitive:** Never allow the verifier to try another secret or algorithm on tag mismatch. When metadata specifies `HmacSHA256` and `CRED-META-V1`, verify strictly against that single contract. If the key registry or vault is unavailable, **fail closed**; never return `true` or fall back to a "default secret."

### 10.3 Full Pipeline Integration (Application Pseudocode)

Types/services like `ValidatedRequest`, `secretProvider`, `clockHealth`, and `authorization` below **are not part of the Java JDK**, serving only as architectural illustration. Real code requires an HTTP adapter that handles duplicates and resolves actual routes/resources properly.

```java
// PSEUDOCODE: reject ambiguous framing, duplicate signed headers,
// unsupported Content-Encoding and method override.
ValidatedRequest req = ingress.parseStrict(http);

// Wire keyId is not yet an identity.
String claimedKeyId = req.uniqueHeader("X-HMAC-Key-Id");
Instant preflightNow = clock.instant();
Optional<CredentialMetadataV1.Candidate> selected =
        credentialMetadata.selectCandidate(
                claimedKeyId, preflightNow);

if (selected.isEmpty()) {
    rejectAuthenticationGenerically();
    return;
}
CredentialMetadataV1.Candidate candidate = selected.get();

// secretRef comes from trusted metadata, NOT from raw keyId.
SecretKey secret = secretProvider.loadTrustedHmacKey(
        candidate.key().secretRef());

// HMAC bytes computed from the actually received request.
byte[] canonical = CredentialCanonicalV1.build(
        candidate.key(),
        req.actualMethod(),
        req.actualRawOriginFormTarget(),
        req.uniqueHeader("Content-Type"),
        claimedKeyId,
        req.uniqueHeader("X-HMAC-Timestamp"),
        req.uniqueHeader("X-HMAC-Nonce"),
        req.rawBodyBytes());

if (!CredentialMacVerifierV1.verifyFullTag(
        secret, canonical,
        req.uniqueHeader("X-HMAC-Signature"))) {
    rejectAuthenticationGenerically();
    return;
}

// Verify-time: signed timestamp NEVER resurrects a revoked key.
Instant verifiedNow = clock.instant();
if (!clockHealth.healthy()
        || !timestampPolicy.accepts(
                req.uniqueHeader("X-HMAC-Timestamp"), verifiedNow)
        || !credentialMetadata.recheckAtAdmission(
                candidate, verifiedNow)) {
    rejectAuthenticationOrUnavailable();
    return;
}

// NONCE scope server-defined: (clientId, audience, nonce).
// Atomic Redis SET NX EX / DB unique insert with sufficient TTL.
// Unknown storage outcome -> FAIL-CLOSED.
NonceReserveResult nonceResult = nonceStore.reserveAtomically(
        candidate.client().clientId(),
        candidate.key().audience(),
        req.uniqueHeader("X-HMAC-Nonce"),
        nonceRetentionPolicy.seconds());

if (nonceResult != NonceReserveResult.INSERTED) {
    rejectReplayOrUnavailable(nonceResult);
    return;
}

// Create trusted principal ONLY after authn + replay pass.
AuthenticatedPrincipal principal = identityFactory.fromVerified(
        candidate.client().clientId(),
        candidate.client().principalId(),
        candidate.key().keyId(),
        candidate.key().revision());

// Independent authorization on the ACTUAL resource the backend uses.
if (!authorization.canCreatePayment(
        principal, req.actualTenantId(), req.actualResource())) {
    rejectForbidden();
    return;
}

// AUTHN does not guarantee idempotency; never read an unsigned
// Idempotency-Key from a client to disclose results/skip side effects.
paymentsService.processAuthorized(principal, req);
```

**Ordering must be preserved:** metadata candidate → exact secret → HMAC → freshness/current state → nonce reserve → authenticated principal → authorization → business logic. Any reordering for performance must be re-threat-modeled and must guarantee **no side effects or privileged data disclosure before authentication/replay/authorization**.

`CredentialMetadataV1` and the classes above can be unit-tested for functional logic, yet they do not prove the correctness of the HTTP parser, secret store, Redis replication, IAM, or database transactions. That belongs to integration/security tests.

## 11. Mutating Metadata: Optimistic Locking, Revisions, and Atomic Auditing

Metadata can be updated concurrently by rotation workers, operators, and expiration automation. If a worker reads revision 27 while an operator revokes at revision 28, the worker **must not write back an `ACTIVE` state from its stale snapshot**.

### 11.1 Lost-Update Race to Prevent

```text
t1 Rotation worker reads key K: ACTIVE, revision=27
t2 Security admin REVOKES K -> REVOKED, revision=28
t3 Worker uses stale snapshot to write K=VERIFY_ONLY, revision=28
t4 Key K is "resurrected" despite revocation: SECURITY BUG
```

The solution is conditional state transitions and **compare-and-swap on revision** within a consistency boundary. PostgreSQL example:

```sql
-- Only ACTIVE revision 27 can transition to VERIFY_ONLY.
UPDATE hmac_credentials
SET status = 'VERIFY_ONLY',
    revision = revision + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE key_id = :key_id
  AND revision = :expected_revision
  AND status = 'ACTIVE'
  AND revoked_at IS NULL
RETURNING key_id, revision, status;
```

If zero rows are returned, **do not** blindly force an overwrite. Re-read authoritative state and check whether the transition is still valid. Revocation takes precedence over rotation; this lesson's policy forbids `REVOKED → ACTIVE`.

### 11.2 Atomic Revocation Transition

```sql
BEGIN;

UPDATE hmac_credentials
SET status = 'REVOKED',
    revoked_at = CURRENT_TIMESTAMP,
    revision = revision + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE key_id = :key_id
  AND status <> 'REVOKED'
RETURNING key_id, revision, revoked_at;

-- Based on UPDATE result and authorized actor:
-- INSERT audit event with exact revision in the SAME transaction.
-- If emitting invalidation, INSERT outbox event in the same transaction.

COMMIT;
```

The comments indicate that real **audit/outbox inserts** must be implemented; the snippet is not a complete migration or revocation feature. You must handle idempotent revocation when already revoked, worker retries, revision constraints, and rollbacks. When audit or outbox records are critical, write them **in the same DB transaction**; if events are published externally, consumers must still deduplicate.

### 11.3 Transactional Invariants Do Not Instantly Solve Multi-Region Propagation

A primary DB may commit `REVOKED`, yet verifiers in another region reading an **unreplicated** replica still see `ACTIVE`. You must specify:

- The **authoritative** source for authentication decisions;
- Whether reading from an eventually consistent replica is allowed;
- Measurable revocation SLO and cache-lag handling;
- TTL/invalidation, read-your-writes, and consistency tokens/versions;
- Fail-closed behavior when key/client currency cannot be proven;
- Security decision points for in-flight requests.

**`revision` is a detection/coordination mechanism**, not a magic field that turns eventual consistency into linearizability. You cannot claim every node "received revision 28" just because one node created revision 28.

### 11.4 Reconciliation Between Registry and Secret Store

Provisioning a new key might write metadata in the DB while uploading the encrypted secret to Vault fails, or vice versa. Never leave a record `ACTIVE` when `secretRef` points to nonexistent material.

Safe pattern:

```text
allocate keyId + immutable owner/policy
  -> create STAGED metadata record
  -> store/encrypt raw HMAC secret, verify accessible via trusted ref
  -> secure provision secret to authorized client
  -> approve and transition STAGED -> ACTIVE with revision/audit
  -> invalidate caches / announce active state
```

If step three fails: stay `STAGED`, clean up orphan material per workflow; **never** fall back to another key or treat an empty secret as valid. KMS/Vault outages are infrastructure failures; return 503/fail-closed rather than creating wrong principals.

## 12. Key Rotation Means Replacing the Credential, Not Editing One Secret Field

The goal of HMAC rotation is migrating the client to a **new raw secret**, preserving service continuity per policy, and retiring the old key on schedule.

### 12.1 Illustrative Timeline

```text
2026-11-01   key v7 ACTIVE, secret S7
2026-11-20   provision key v8 STAGED, secret S8 (S8 != S7)
2026-11-25   activate v8; v7 -> VERIFY_ONLY
2026-12-01   v7 verifyUntil reached, no longer verifies
2026-12-02   revoke/tombstone v7; retain audit
```

| Attribute | Credential v7 | Credential v8 |
| --- | --- | --- |
| `keyId` | `kid_m42_checkout_v7` | `kid_m42_checkout_v8` |
| `clientId` | `cli_checkout_42` | `cli_checkout_42` |
| Raw secret | `S7` (dedicated) | `S8` (new, dedicated) |
| `secretRef` | `vault://.../v7` | `vault://.../v8` |
| `algorithm` | `HmacSHA256` | `HmacSHA256` |
| `canonicalVersion` | `CRED-META-V1` | `CRED-META-V1` or new version per policy |
| `status` during grace | `VERIFY_ONLY` | `ACTIVE` |
| `audience` | `payments-api/prod` | `payments-api/prod` |
| Principal | `service:merchant-42-checkout` | Same principal if ownership unchanged |

**Separate two kinds of changes:**

- **Key version rotation:** add a new credential for the same client with secret `S8` and a new `keyId`. The old key keeps its own status/deadline.
- **Protocol canonical version upgrade:** changes how canonical bytes, signed field lists, or algorithms are built; requires compatibility policies, golden vectors, and endpoint migration. Never mutate `canonicalVersion` on *the same key ID*, causing old requests to be interpreted under a different contract.

### 12.2 Never Use a Dynamic Alias Like "Current Secret of Client" as Verification Material

Wrong:

```text
Request says keyId=v7
registry: v7 -> alias "current-key-of-client"
today alias resolves S8
```

A `keyId` must select a **stable material identity**. If `v7` silently shifts to `S8`, the server does not know which secret the client signed with, audit attribution breaks, rotation becomes opaque, and cache lag can open bypass windows.

When `keyId=v8`, the verifier must not "fall back to v7" if the MAC under `S8` fails. **A signature failure remains a signature failure**, not a reason to try multiple secrets or bypass status.

### 12.3 Nonce Uniqueness Across Key Versions

When credentials `v7`/`v8` share the same client/audience, this lesson chooses replay domain:

```text
(clientId, audience, nonce)
```

rather than `(keyId, nonce)`. Thus, a nonce already reserved under `v7` cannot be reused under `v8` merely because the key ID changed. If two different clients belong to the same tenant, namespaces remain separated per client, matching the lifecycle model.

**This is a contract choice**, not mandated for every HMAC implementation. If a system scopes at the principal level, document why and test principal-sharing/alias permissions.

### 12.4 Revocation Cannot Be "Nullified" by an Old Timestamp

A signed request created by a client holding secret `v7` with timestamp `T` prior to revocation, yet arriving **after** revocation, must be rejected. Never use `T < revokedAt` as an exemption; timestamps are client-supplied and only validate freshness once the MAC passes.

### 12.5 Do Not Confuse KEK Rotation with HMAC Credential Rotation

If raw HMAC secret `S7` is stored via AES-GCM envelope encryption in KMS/Vault, **rewrapping the DEK under a new KEK** does not alter `S7`. An attacker who already knows `S7` can still sign new requests as long as key `v7` is accepted. When a raw key leaks: generate **an independent random `S8`**, `keyId=v8`, revoke `v7`, and clean up leaked plaintext copies. Rewrapping KMS alone **does not remediate a compromised client signing secret**.

## 13. Metadata Caching, Revocation Freshness, and Multiple Replicas

Verifiers need fast metadata access, yet unconstrained caches can allow the system to keep accepting revoked keys.

### 13.1 Three Categories of Caches

| Cache Type | Data | Risk |
| --- | --- | --- |
| `keyId → KeyRecord` | Owner, `secretRef`, algorithm/version/audience/status/revision | Stale `ACTIVE` after revoke, stale owner binding, version errors. |
| `clientId → ClientRecord` | Principal, owner tenant, enabled/revision | `DISABLED` client still receives a principal, or new owner mapping missed. |
| `secretRef → key handle/raw secret` | Material used for `Mac` | Plaintext cached in JVM, stale secret, lack of zeroization, key used post-revoke. |

Never equate metadata cache TTL with nonce TTL or key `verifyUntil`. A record whose `verifyUntil` is 60 days out **does not** mean caching it without refresh for 60 days is safe: an admin might revoke the key right now.

### 13.2 Cache Keys Must Have Immutable Semantics

Never cache `clientId → currentSecret` and use it when a request names key ID `v7`: multiple keys per client make it impossible to tell which secret signed. Cache by **exact key ID + revision/material identity** to prevent mix-ups.

If `secretRef` points to a Vault secret version, ensure the **material version** is pinned rather than aliasing to a new secret under the same key ID. If using an HSM handle, IAM/policy on the handle must still respect key status and current client state.

### 13.3 A Realistic Revocation Race

```text
12:00:00  Region A/B both cache key K ACTIVE rev=27
12:00:01  Security admin revokes K -> REVOKED rev=28 at registry
12:00:02  Region A receives invalidation
12:00:03  Region B drops the invalidation message
12:00:04  Attacker signs with K and sends to B (K is compromised)
12:00:05  Region B uses cached rev=27, HMAC PASS...
```

If region B admits it, **the revocation SLO has been violated**. You need a mechanism matching the threat model: authoritative rechecks, bounded freshness leases, acknowledged/retried event invalidations, security epoch/version watermarks, or shedding traffic on nodes lagging behind the required revision. For near-immediate revocation requirements, a 30-minute TTL alone is inadequate.

### 13.4 Fail Closed on Stale/Unknown Metadata

| State | Security Behavior |
| --- | --- |
| Key metadata absent while registry is healthy | Generic authentication reject; never use a default secret. |
| Key lookup timeout/DB error | Fail closed, optionally 503 per API policy. |
| Key metadata `ACTIVE` in cache but freshness cannot be proven within SLO | Fail closed or reject admission per policy; do not proceed merely because it is "cached." |
| Client directory unreachable | Do not assign a principal from unverified data. |
| KMS/Vault fails to load pinned `secretRef` | Fail closed, never try another key ID's secret. |
| Nonce store fails to reserve or outcome ambiguous | Fail closed; valid MAC alone does not prevent replay. |
| `KeyRecord`/`ClientRecord` revision mismatch | Reject/reload authoritative state, emit integrity audit alert. |
| Gateway supplies verified metadata over an untrusted channel | Reject; verify at the trusted boundary. |

Fail closed **does not necessarily** mean returning 401 for every error; infrastructure outages may return unavailable. What cannot change is **never creating an authenticated principal or business side effect** when security dependencies cannot be proven.

### 13.5 Multi-Region Conflicts and Restores

In an active-active registry, two regions must not **simultaneously issue the same key ID** to different owners. Blindly syncing status via last-write-wins can let an `ACTIVE` update in B overwrite a `REVOKED` status from A. You need unique namespaces/allocators, a single source of truth, revision/transition rules, conflict resolution that **prioritizes revocation**, and auditing.

Restoring an old DB backup can turn a `REVOKED` key back to `ACTIVE`; you must reconcile against the authoritative revocation log, secret status, and cache invalidations **before serving traffic**. Never treat a DB snapshot timestamp as the latest security-policy truth.

## 14. Secret Metadata, KMS, and Protecting Control-Plane Integrity

### 14.1 Secret Reference Is Metadata; Plaintext Secret Is Not

A registry may store:

```text
keyId      = kid_m42_checkout_v7
clientId   = cli_checkout_42
secretRef  = vault://payments/prod/hmac/kid_m42_checkout_v7
```

but must never store:

```text
secretPlaintext = "HMAC_SUPER_SECRET_..."
```

With a **managed secret store**, `secretRef` is a pointer to an encrypted secret version governed by access policies. With **application envelope encryption**, the record may hold the encrypted raw secret, wrapped DEK, IV, and AAD metadata; the KEK is managed in KMS.

**Only the key registry defines the right `secretRef` for a key ID**; never let an HTTP header supply a lookup path. Adding a `secretRef` header for "debugging" increases the risk of an attacker directing the verifier to another client's secret (confused deputy).

### 14.2 Cryptographic Binding to Metadata

If an attacker gains write access to secret envelopes in the DB, they might attempt to **swap ciphertext** between key A and key B. To detect this, bind AES-GCM AAD or encryption context to:

```text
encryptionFormatVersion
keyId
clientId
audience
algorithm
canonicalVersion
```

These fields come from the **trusted immutable registry binding** and are unambiguously encoded. If ciphertext or binding is altered without authorization, AEAD verification must fail; never use a plaintext secret from a decryption with a bad tag.

Do not include **frequently mutated** fields like `status`, `revision`, or `lastUsedAt` in AAD unless re-encryption is designed for every update: revoking a key could otherwise accidentally make envelopes undecryptable, obscuring the cause of failure.

### 14.3 KMS/Wrapped DEK Rotation Differs from Signing-Key Rotation

| Event | Changes raw HMAC secret? | Changes `keyId`? | Metadata Impact |
| --- | --- | --- | --- |
| KMS KEK rewraps wrapped DEK | No | No | Encryption metadata/KEK reference may change via controlled migration. |
| DEK re-encrypts same raw secret | No | No | Ciphertext/IV/wrapped DEK change; trusted credential identity unchanged. |
| HMAC secret rotation | **Yes** | **Yes**, new record issued | Owner/client may stay; old status → `VERIFY_ONLY`/`REVOKED`. |
| Client ownership transfer | Likely must reissue new credential | Usually **issue new key ID** | IAM/owner state and audit must change with approval. |

**Encryption at rest does not determine HTTP authorization.** A secret that decrypts cleanly with a valid MAC, yet belongs to a `REVOKED` key or `DISABLED` client, must still **not** be accepted. And an `ACTIVE` client still might not hold a grant to create payments on the target resource.

## 15. Proxy/Gateway, HTTP Parsers, and Metadata Provenance

Credential metadata is often evaluated **at the gateway**, **at the backend**, or both. Choose an explicit trust boundary.

### 15.1 Verifying at the Gateway

```text
Internet client
  -> gateway parses HTTP strictly
  -> exact keyId registry, HMAC/timestamp/nonce verify
  -> inject protected authenticated context
  -> backend authorization on actual action/resource
```

The gateway must:

- Reject duplicate `X-HMAC-Key-Id`, timestamp, nonce, signature, and signed business headers (including differently cased field names).
- Strip/overwrite client-supplied `X-Verified-Client`, `X-Principal`, `X-Tenant-Id` if they are internal headers.
- Pass authenticated principal/`keyId`/`credentialRevision` over a **protected internal channel**, such as mTLS with service-to-service authorization, or a signed context per architecture.
- Never let the backend trust **Internet-asserted `clientId`/key status**.
- Ensure the resource executed by the backend matches the request verified/authorized by the gateway; any path rewrite affecting route semantics requires a clear contract.

### 15.2 Verifying at the Backend

If the backend verifies the HMAC, the proxy must preserve raw signed bytes or supply the original target with **trusted provenance**. Never trust a client-sent `X-Original-URI` as the verification source.

Example risk:

```text
Client signs:
  /v1/tenants/t-42/payments?ref=a%2Fb

Gateway transforms to:
  /v1/tenants/t-42/payments?ref=a/b
```

If the contract signs raw URI, the two strings **differ byte-for-byte**. An HMAC mismatch is the right outcome, not a reason to fall back to the decoded URI. HTTP/2 `:path` → HTTP/1.1 origin-form, duplicate queries, encoded slash/dot segments, proxy normalization, and body decompression all need interop tests.

### 15.3 Credential Status Is Not an HTTP Authorization Decision

A gateway may authenticate the client, yet only the backend knows the actual resource, ownership, and business constraints. Metadata may show `ownerTenantId=t-42`, but if a request targets `t-99` without a grant for that principal, the backend must **DENY**. `ACTIVE` key + valid HMAC + fresh nonce grants **authenticated identity**, never permissions.

## 16. Observability, Auditing, and Metadata Incident Response

### 16.1 Useful Metrics and Events

| Signal | What to Track | What to Avoid |
| --- | --- | --- |
| `hmac_unknown_key_total` | Key ID lookup misses after syntax check | Using raw attacker `keyId` as an unbounded metric label. |
| `hmac_key_policy_denied_total` | Wrong status/version/audience/time | Public responses revealing whether a key exists. |
| `hmac_client_disabled_total` | Disabled client blocking all credentials | Treating a client as enabled from a stale cache. |
| `hmac_key_revocation_lag_seconds` | SLO for `REVOKED` propagation to all verifiers | Measuring only event publish rather than actual decisions. |
| `hmac_metadata_cache_stale_total` | Revision mismatches / stale cached status | Logging full `secretRef` or raw credentials. |
| `hmac_credential_transition_total` | `STAGED`/`ACTIVE`/`VERIFY_ONLY`/`REVOKED` transitions | Letting Internet requests trigger fake audit events. |
| `hmac_secret_unavailable_total` | Vault/KMS decrypt permission/outage errors | Falling back to a default plaintext secret. |
| `hmac_nonce_duplicate_total` | Duplicate signed attempts after MAC pass | Confusing with business duplicates when nonces differ. |
| `hmac_authorization_denied_total` | MAC passes yet principal lacks permission | Treating this as an authentication failure. |
| `hmac_audit_integrity_failure_total` | Ownership/revision/event inconsistencies | Ignoring and continuing to accept requests. |

Policy-permitted investigation logs can record `requestId`, **verified `keyId`** or pseudonymized identifier, `clientId`, `keyRevision`, `clientRevision`, `canonicalVersion`, `audience`, outcome category, and correlation ID. Never log raw secrets, plaintext DEKs, expected MACs, full signatures, raw bodies, or unredacted PII.

### 16.2 When a Key Still Verifies After Revocation

Runbook:

1. **Contain blast radius:** which key ID, which client, which region/gateway, revocation timestamp, and which requests were admitted afterward.
2. Check authoritative `status=REVOKED`, `revokedAt`, and revision; verify whether outbox/invalidation was delivered or lost.
3. Inspect metadata caches, secret caches, registry read replicas, clock health, and all ingress routes.
4. Never alter `revokedAt` or use client timestamps to "prove a request was valid because it was signed earlier."
5. Stop further key usage, invalidate/flush the proper namespaces, and fail closed on nodes unable to prove current state.
6. Audit business effects that occurred post-revocation; if payments are involved, reconcile rather than merely counting HTTP 200s.
7. Issue a new credential to the legitimate client with a new secret, new key ID, approval, and audit trail.
8. Add regression tests for **revocation mid-HMAC body streaming** and **stale caches across failovers**; establish/fix the revocation SLO.

### 16.3 When Metadata Was Swapped Between Clients

An incident may stem from directly updating `client_id` or restoring the wrong snapshot. Evaluate:

- Was a credential moved from client A to B while A still knows the raw secret?
- Do other key records share the same secret bytes or `secretRef`?
- Does GCM AAD properly bind immutable identity/owner?
- Did the HMAC verifier treat candidate lookup as authenticated prior to MAC verification?
- Did audit logs capture the key owner **at verification time** rather than joining only against the current owner?
- Were cross-tenant requests mis-authorized or `X-Verified-Principal` headers spoofed?

If a secret previously belonged to A and is now treated as B's credential, **updating the mapping does not erase A's knowledge**. The safe course is typically revoking/reissuing and restoring ownership/audit history, rather than "fixing `clientId`" and letting the old secret continue working.

## 17. Credential Metadata Test Matrix

Each case should assert **authentication verdict, nonce-store writes, authenticated principal, and business side effects**, not just HTTP status codes. Test across three layers: unit (`record/policy`), integration (`registry/cache/KMS/replay`), and end-to-end (`HTTP gateway + authorization + business logic`).

| Case | Scenario | Expected Outcome |
| --- | --- | --- |
| C01 | `keyId` exists, key `ACTIVE`, client `ENABLED`, valid HMAC/time/nonce. | Candidate → right authenticated client, then authorization. |
| C02 | Attacker sends real `keyId` with forged MAC. | No principal bound, no nonce reserved, no side effect. |
| C03 | Key ID does not exist. | Generic authentication reject, no secret fallback. |
| C04 | Key ID contains Unicode, control chars, slash, or trailing space. | Rejected by allowlist before registry lookup. |
| C05 | Key IDs differ only in ASCII casing. | Exact case-sensitive lookup per contract, no aliasing. |
| C06 | Two `X-HMAC-Key-Id` occurrences with different case. | Ingress rejects duplicate, no first/last-wins. |
| C07 | Key ID parsed as client ID via `split(":")`. | Security test catches untrusted identity mapping. |
| C08 | One client has `v7`/`v8` during rotation. | Each key ID selects its own secret/record under the same client owner. |
| C09 | Two keys of different clients in same tenant share one raw secret. | Provisioning test flags impersonation risk, revoke/reissue. |
| C10 | Key ID reused for another client after `DELETE`. | Tombstone/historical uniqueness policy blocks it. |
| C11 | `KeyRecord` `clientId` mutated. | Immutable-binding enforcement rejects; never transfers principal. |
| C12 | `KeyRecord` `secretRef` changed without migration revision. | Rejects inconsistent material identity/cache. |
| C13 | `KeyRecord` algorithm mutated to `HmacSHA1`. | Rejects; pins algorithm/credential version. |
| C14 | `KeyRecord` `canonicalVersion` mismatches endpoint's allowed version. | Rejects, no format fallback. |
| C15 | Staging key metadata sent to production endpoint. | Rejects cross-audience, ignores `Host` overrides. |
| C16 | `KeyRecord` usage purpose differs from `REQUEST_HMAC_VERIFY`. | Rejects out-of-purpose key usage. |
| C17 | Key `STAGED`, MAC computed properly using provisioned secret. | Refuses verification; client is not `ACTIVE` yet. |
| C18 | Key `ACTIVE` at exact `verifyNotBefore`. | Time eligibility PASSES if other checks pass. |
| C19 | Key `ACTIVE` 1 ns before `verifyNotBefore`. | Time eligibility FAILS. |
| C20 | Key `ACTIVE` just before `verifyUntil`. | Time condition PASSES (exclusive upper bound). |
| C21 | Key `ACTIVE` at exact `verifyUntil`. | Time eligibility FAILS. |
| C22 | Key `VERIFY_ONLY` in grace, not expired. | May verify per policy; discourages signing new attempts. |
| C23 | Key `REVOKED`, valid signature. | Authentication immediately rejects based on current status. |
| C24 | Key `REVOKED` yet signed timestamp precedes `revokedAt`. | Still rejects; timestamp cannot backdate key validity. |
| C25 | Key `ACTIVE` while client `DISABLED`. | Rejects, creates no principal. |
| C26 | Client `principalId` changes between candidate lookup and admission. | Revision/identity recheck prevents stale principal. |
| C27 | Client `ownerTenantId` differs from requested tenant. | HMAC may pass; authorization decides from actual grants. |
| C28 | Client has valid HMAC yet lacks `createPayment` permission. | Authenticated then 403/404 per policy, no side effect. |
| C29 | Raw `X-Client-Id` claims `admin` differing from trusted client. | Ignored as principal; rejected if contract forbids. |
| C30 | Gateway receives Internet-supplied `X-Verified-Principal`. | Stripped/overwritten; only trusted authenticated context accepted. |
| C31 | Key registry times out during exact lookup. | Fail closed, never returns a default key/client. |
| C32 | Client directory times out. | Fail closed, never defaults status to `ENABLED`. |
| C33 | KMS/Vault denies `secretRef`. | Fail closed, never tries another key ID's secret. |
| C34 | Secret envelope AES-GCM tag/AAD invalid on load. | Fail closed, integrity alert, never uses bad plaintext. |
| C35 | `KeyId` selects `v8`, yet MAC was computed with `v7` secret. | Mismatch, never falls back to `v7`. |
| C36 | Client sends `X-HMAC-Algorithm` requesting `HmacSHA1`. | Does not override server policy; rejects if unsupported header. |
| C37 | HTTP method altered after signing. | HMAC fails or method override rejected. |
| C38 | Proxy decodes `%2F` inside signed raw target. | Canonical mismatch/reject, never tries decoded variant. |
| C39 | Gateway sorts query params differently from client signing order. | MAC mismatch, tests raw target provenance. |
| C40 | JSON body re-serialized with different whitespace after signing. | Body SHA-256/HMAC fails. |
| C41 | HTTP body gzip-compressed after signing. | Rejects unsupported `Content-Encoding` in `CRED-META-V1`. |
| C42 | Base64 signature missing padding / truncated 16-byte tag. | Strict transport/full-tag check rejects. |
| C43 | Timestamp at `[-300,+30]` window boundaries. | PASSES exact boundaries if key/current/nonce valid. |
| C44 | Timestamp too old or too far in future. | Freshness rejects, never reserves nonce. |
| C45 | Identical signed request replayed. | Atomic nonce store rejects duplicate. |
| C46 | Same client reuses nonce across `v7` and `v8`. | `clientId+audience` scope blocks reuse. |
| C47 | Two different clients in same tenant randomly generate same nonce. | No cross-blocking if replay domains differ. |
| C48 | Nonce TTL 300s when timestamp window is 300+30s. | Test catches early expiry/replay gap. |
| C49 | Nonce store disconnects/times out after ambiguous commit. | Fail closed, never treats nonce as fresh. |
| C50 | Independent active-active multi-region Redis stores. | Test exposes double reservation; requires consistency/routing. |
| C51 | Admin REVOKES key revision 27→28 while rotation worker holds rev 27. | CAS prevents lost update/resurrection. |
| C52 | Region B caches `ACTIVE` post-revoke beyond SLO. | Must not accept; invalidate/recheck/fail-closed per policy. |
| C53 | Key revoked mid-way through a 500 MB upload. | Recheck before admission rejects after HMAC completes. |
| C54 | Key revocation event lost or delayed. | Test bounded freshness/authoritative recheck; no unbounded cache. |
| C55 | Restoring old backup overwrites `REVOKED` with `ACTIVE`. | Reconcile revocation state, blocking key resurrection. |
| C56 | Provision `STAGED` metadata succeeds while secret store upload fails. | Never activates key; cleans up per workflow. |
| C57 | Provisioning creates two key IDs sharing the same `secretRef`. | Unique constraint/policy prevents material reference reuse. |
| C58 | Ownership transfers from tenant A to B while A still knows secret. | Reissue/revoke; never edit `clientId` on existing key. |
| C59 | Cached idempotency result exists for new key ID while principal lost permissions. | Current authorization denies, never leaks result. |
| C60 | Client retries with fresh nonce and same payment intent. | Authn/replay may pass; separate idempotency blocks duplicate business effect. |
| C61 | Adding a signed header to protocol without changing `canonicalVersion`. | Golden vector catches ambiguity; version migration must be explicit. |
| C62 | Empty replay store after restart while key metadata remains intact. | Security test exposes replay gap if store lacks TTL durability. |
| C63 | Key metadata has duplicate owner from registry conflict. | Reject ambiguous mapping; emit integrity alert. |
| C64 | Attacker probes many random key IDs to enumerate existing clients. | Generic error, rate limit/bounded negative cache; never leak key owner. |
| C65 | Audit event missing previous/new revision on status update. | Reconciliation/audit integrity test catches it. |
| C66 | Java/Go/Node use same test-only key and raw request. | 11-line canonical/full HMAC tag match; metadata verdicts align. |

### 17.1 Test Fixtures Must Include Both Metadata and HTTP

```text
metadata:
  keyId                = kid_m42_checkout_v7
  clientId              = cli_checkout_42
  principalId           = service:merchant-42-checkout
  ownerTenantId         = t-42
  algorithm             = HmacSHA256
  canonicalVersion      = HMAC-REQUEST/CRED-META-V1
  audience              = payments-api/prod
  status                = ACTIVE
  verifyNotBefore       = 2026-10-01T00:00:00Z
  verifyUntil           = 2027-01-01T00:00:00Z
  revision              = 27
  secret                = exact_test_only_random_bytes

http:
  method                = POST
  rawTarget             = /v1/tenants/t-42/payments?mode=instant
  contentType           = application/json
  timestamp             = 1767268800
  nonce                 = 7d46b2dd65d618a32ba74de99da88d80
  body                  = UTF8(exact_json_no_final_lf)
  canonical             = exactly_11_UTF8_LF_lines_no_final_LF
  expectedMac           = HMAC_SHA256(testSecret, canonical)
  signature             = standard_padded_base64(expectedMac)

expected:
  candidate             = correct key/client binding
  authenticatedPrincipal= service:merchant-42-checkout
  replay                = INSERTED for first use
  authorization         = evaluated separately for actual tenant/resource
```

This is a **fixture structure**, not yet a numeric cryptographic vector: `testSecret` and expected digest/MAC must be populated with **independently computed test-only bytes**. Client and server sharing a single canonical function can **both be wrong** while tests still pass. At minimum, maintain independent golden vectors for raw path/query, JSON bytes, UTF-8, duplicate headers, and cross-language implementations.

### 17.2 Assertions Must Cover State and Side Effects

```text
assert INVALID_MAC -> NO_AUTHENTICATED_PRINCIPAL
assert INVALID_MAC -> NO_NONCE_RESERVATION
assert REVOKED_KEY -> NO_AUTHENTICATED_PRINCIPAL
assert DISABLED_CLIENT -> NO_AUTHENTICATED_PRINCIPAL
assert STALE_REVISION -> RECHECK_OR_FAIL_CLOSED
assert WRONG_AUDIENCE -> NO_AUTHENTICATED_PRINCIPAL
assert NONCE_DUPLICATE -> NO_NEW_BUSINESS_EFFECT
assert UNAUTHORIZED_TENANT -> NO_RESOURCE_MUTATION
assert RETRY_NEW_NONCE -> BUSINESS_IDEMPOTENCY_POLICY_APPLIES
```

Do not observe HTTP status alone. A 500 after DB commit could already have caused a side effect; a 401 after revocation must guarantee no payment mutation occurred without authentication/authorization.

## 18. Case Study: Rotation Racing with Revocation and Client Owner Change

A payments API has three components: `credential-registry`, `HMAC-verifier` across two regions, and `payments-service`. Partner `cli_checkout_42` has `ACTIVE` key `v7` and is preparing key `v8`.

Timeline of events:

```text
09:00:00  Key v7 ACTIVE, revision 27; client C ENABLED
09:00:02  Rotation worker reads v7 rev27
09:00:03  Security detects suspected leak of v7, REVOKES => rev28
09:00:04  Region A receives REVOKED event
09:00:05  Region B misses event; caches v7 ACTIVE rev27
09:00:06  Rotation worker writes from stale snapshot: v7 VERIFY_ONLY
09:00:07  Attacker knowing S7 signs request with fresh timestamp T, fresh nonce N
09:00:08  B verifies valid HMAC and treats v7 as still valid
09:00:09  Request reaches backend, targeting resource tenant t-99
```

The system also allowed updating `v7`'s `clientId` during a tenant ownership transfer; an admin wants to reassign it from `cli_checkout_42` to `cli_checkout_99` "to avoid handing over a new secret."

### 18.1 Identify Each Bug and Consequence

1. **Lost update:** The rotation worker writes `VERIFY_ONLY` onto `v7` after the admin already wrote `REVOKED`, reopening a compromised credential. Must use CAS revision and state-transition rules; revocation takes precedence.
2. **Stale cache:** Region B trusts revision 27 even though authoritative state is rev 28. Revocation SLO requires recheck/invalidation/fail-closed mechanisms, not merely a fire-and-forget event.
3. **Client-signed timestamps cannot backdate key validity:** An attacker holding `S7` can sign new requests anytime the key is accepted; `T < revokedAt` or "valid MAC" does not make a `REVOKED` key valid.
4. **Owner rebind:** Moving key `v7` to `client 99` while retaining raw secret `S7` allows the previous owner to impersonate the new client. Must revoke/reissue credentials rather than updating `clientId` on an existing record.
5. **`SecretRef` identity:** If `v7` uses a dynamic alias like "current secret," rotation can cause MAC verification to run with the wrong key ID's material. Each `keyId` must pin its material identity, transitioning only status/validity across the lifecycle.
6. **Cross-tenant authorization:** Even for a request genuinely signed by a valid `t-42` client, the backend must deny operations on `t-99` lacking grants; HMAC does not grant permissions.
7. **Fresh nonces are not enough:** An attacker with the secret can sign fresh `N`. Nonces stop exact attempt replays, **not** compromised signers; must revoke secret + rate-limit + audit.
8. **Multi-region:** If two regions still use independent nonce stores, the same signed request can be admitted twice; requires replay consistency and business idempotency.
9. **Audit provenance:** If forensic tracing joins `keyId` `v7` only with *the current client owner*, history can attribute the wrong identity. Must persist revision/snapshot and event details at verification time.
10. **Incident response:** Revoke, invalidate all caches, assess business effects, issue an independent `v8` secret via secure provisioning, and add revoke-vs-rotate regression tests before re-enabling traffic.

### 18.2 A Reviewable Remediation Design

```text
PROVISION:
    authorize admin
    create immutable new keyId + independent raw secret
    bind trusted clientId/audience/algorithm/canonicalVersion
    store secret in KMS/Vault via trusted secretRef
    create STAGED record, audit, activate with CAS

VERIFY:
    strict HTTP parser + signed fields validation
    exact keyId lookup -> candidate key/client
    key policy/status/audience/current time check
    load exactly one trusted secret
    canonical bytes + HMAC full tag compare
    timestamp freshness + clock health + current revisions
    atomic nonce reserve (scoped client+audience)
    create authenticated principal
    authorize actual action/resource
    business idempotency if side effects require it

REVOKE:
    authorized management transition to REVOKED
    audit + outbox + monotonic revision
    invalidate/recheck across all regions
    enforce admission cut-off/revocation SLO
    never restore ACTIVE from stale snapshot

RECOVER:
    reconcile revoked keys against backup/replicas
    rotate compromised material to new keyId
    verify storage/clock/replay/authorization integrity
```

### 18.3 Self-Check Questions

1. Is `keyId` an authenticated identity or merely a selector? Why?
2. Which attributes in an HMAC credential record should be immutable?
3. How do `clientId` and `principalId` differ from `ownerTenantId` and resource grants?
4. If a client has two HMAC key versions, how does the server pick the right secret to verify?
5. Why shouldn't `X-HMAC-Algorithm` or `X-HMAC-Version` from a request be accepted as policy?
6. Why must `secretRef` come from a trusted registry rather than building a path from the raw key ID?
7. Can a `STAGED` key verify requests? What conditions are required to transition to `ACTIVE`?
8. What is the purpose of the `VERIFY_ONLY` state during rotation grace?
9. How does `REVOKED` differ from time-derived `EXPIRED`?
10. Why does `verifyUntil` in this lesson have an **exclusive** boundary?
11. If a request timestamp precedes `revokedAt` yet verification happens after revocation, what is the verdict?
12. What bugs does metadata `revision` help detect, and why doesn't it create strong consistency by itself?
13. How does CAS revision prevent a rotation worker from overwriting a revocation?
14. Does HMAC credential metadata need to store raw secret bytes? If not, where does the server fetch the key?
15. Why is a self-declared client ID, even when signed, insufficient to prove ownership?
16. Why must the HMAC canonical request sign `x-hmac-key-id` yet not sign raw `keyStatus`?
17. Why must `audience` be pinned by the server and included in canonical bytes?
18. Does a valid HMAC automatically allow creating payments on a tenant different from the owner tenant?
19. Why should the nonce replay domain be scoped by client/principal rather than `keyId` during rotation in this policy?
20. When a server handles clock skew with freshness window `[-300,+30]`, why is a 300-second nonce TTL insufficient?
21. How can a stale key metadata cache in region B cause revocation to fail?
22. May the backend trust `X-Verified-Principal` sent by an Internet client?
23. If the raw URI is rewritten by a gateway from `%2F` to `/`, should the server try the decoded URI to rescue the HMAC?
24. Why does KMS KEK rewrapping not replace rotating a compromised shared HMAC secret?
25. If restoring an old database backup flips a `REVOKED` key to `ACTIVE`, what controls are required?
26. When the secret store, key registry, or nonce store is unavailable, why must the verifier fail closed?
27. Which metadata and byte fields should golden vectors contain to test interoperability?
28. During a client ownership transfer, why must `clientId` never be edited on an existing key?
29. Can a client retrying with a fresh nonce and the same business intent cause a double payment? What prevents it?
30. Where would you place the **current key/client state** check inside a large upload pipeline?

**Key takeaway:** **Credential metadata** is the trusted contract specifying which **client/principal** a `keyId` belongs to, which **`secretRef`** it uses, and under what **algorithm, canonical version, audience, status, and validity window**. Clearly separate **credential immutables** from **revisioned/audited lifecycle state**, never allowing clients or proxies to assert overriding permissions or schemes. The verifier must exact-lookup metadata, use the exact secret to compute HMAC over the canonical request, check timestamp/nonce and **current key/client state**, and only then instantiate an authenticated principal; **authorization** still governs permissions on the actual resource. Rotation requires new key IDs/secrets; revocation must defeat stale caches and lost updates. KMS, gateways, multi-region replay, backup/restore, and idempotency are all boundaries that must be tested **fail-closed**, never assuming security from a valid HMAC tag alone.

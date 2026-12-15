# Client Inventory in Multi-Client HMAC HTTP Request Authentication Systems

## 1. Why is “Client Inventory” a security control, not just an app list?

The `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module teaches how to design HTTP request authentication based on **HMAC with a shared secret** and a **canonical request** containing method, URI, signed headers, or body per signing contract. Learners practice signature verification, replay protection with timestamps/nonces, key rotation management, proxy/gateway testing, and **distinguishing authentication from authorization**.

When an API serves only one client, operations might rely on remembering a single `keyId` or one environment config. When a system serves **hundreds or thousands of clients**, each with multiple keys, workloads, regions, owners, audiences, and update schedules, that informal approach is no longer safe.

The **“Client inventory”** topic in the **“Multi-client”** chapter answers the question:

> How do you prove **which logical clients are registered, which credentials they own, where they are deployed, how they actually authenticated, who owns them, and which credentials need rotation, revocation, or investigation** without exposing shared secrets or misattributing identity from an unverified HTTP request?

Consider a payment system with three registered clients:

```text
Client A: cli_checkout_42
  principal: service:merchant-42-checkout
  ownerTenant: t-42
  prod key: kid_m42_checkout_v8 ACTIVE
  old key:  kid_m42_checkout_v7 VERIFY_ONLY
  workloads: checkout API x24 replicas, DR standby x4

Client B: cli_reconcile_42
  principal: service:merchant-42-reconciliation
  ownerTenant: t-42
  prod key: kid_m42_recon_v3 ACTIVE
  workloads: nightly batch x5, weekly backfill x1

Client C: cli_partner_99
  principal: service:merchant-99-partner
  ownerTenant: t-99
  prod key: kid_m99_partner_v2 ACTIVE
  workloads: external partner connector, unknown instance count
```

A request arrives:

```http
POST /v1/tenants/t-99/payments HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-HMAC-Key-Id: kid_m42_checkout_v8
X-HMAC-Timestamp: 1796083200
X-HMAC-Nonce: 7d46b2dd65d618a32ba74de99da88d80
X-HMAC-Signature: <test-placeholder>

{"amountMinor":125000,"currency":"VND"}
```

You **cannot** glance at `X-HMAC-Key-Id` and conclude “Client A called the API”: an attacker can copy a real key ID and send a forged signature. You must exact-lookup the key ID, verify the HMAC with the trusted secret record, check clock/nonce/key-client status, and only then record **authenticated usage** for client A. And even when client A signs validly, it is not automatically **permitted** to create payments in tenant `t-99`.

### Learning objectives

After this lesson, you can:

1. Distinguish **registered client**, **HMAC credential**, **deployment/workload**, **principal**, **tenant**, **key version**, and **observed request**.
2. Design trusted data sources for inventory without treating unverified headers/key IDs as proof a client exists or is active.
3. Build reconciliation across **client registry ↔ credential registry ↔ workload inventory ↔ authenticated usage**.
4. Classify clients as active, dormant, unmanaged, orphaned, pending onboarding, suspended, plus overdue or unowned keys.
5. Include proper fields for auditing, ownership, environment, audience, expiry, rotation due date, last verified use, and policy revision.
6. Design periodic reconciliation, gap alerts, owner attestation, deprovisioning, and key rotation workflows.
7. Use SQL and Java 17+ to generate inventory reports **without loading or leaking raw shared secrets**.
8. Account for proxies/gateways, multiple regions, replay stores, client-to-key mappings, and resource permissions when collecting evidence.
9. Test inventory coverage and integrity under key compromise, client disabling, network outages, stale caches, and migrations.

**Scope:** This lesson focuses on *governing and observing clients using HMAC request authentication*. It is not about sales CRMs, browser cookie inventories, or end-user identity management. Database and Java examples illustrate architecture, not a complete inventory product.

## 2. Object model: do not count key IDs as client count

A multi-client system has several distinct entity types with different relationships:

```mermaid
flowchart TD
    O[Tenant / business owner] --> C[Registered client: immutable clientId]
    C --> P[Security principal in IAM]
    C --> K[HMAC credential keyId, status, audience, version]
    C --> W[Expected workloads / partner integrations]
    K --> S[Trusted secret reference: Vault / KMS / HSM]
    W --> D[Deployments and config generations]
    K --> U[Verified HTTP usage evidence]
    D --> R[Runtime attestation / heartbeat]
    P --> Z[Authorization grants and resource policies]
    A[Untrusted keyId in HTTP] -->|candidate only| K
```

### 2.1 Entities that must be identified separately

| Entity | Example | Identity rule |
| --- | --- | --- |
| **Registered client** | `cli_checkout_42` | Logical application/partner registered by the control plane; **not** a process or HTTP header. |
| **Client owner** | Security owner + team/tenant `t-42` | Person/org accountable for lifecycle, incident response, and secret approval. |
| **Security principal** | `service:merchant-42-checkout` | Identity used for authorization/auditing **after authentication passes**. |
| **HMAC credential** | `kid_m42_checkout_v8` | One key ID and **one** separate raw secret/key handle, plus algorithm/version/audience/status. |
| **Secret reference** | `vault://payments/prod/hmac/...` | Trusted pointer, never plaintext secret; readable only by authorized services. |
| **Workload** | `checkout-api` or `settlement-cron` | Operational entity expected to use this credential/client. |
| **Deployment instance** | `vn-prod/pod-028` | Live running instance; ephemeral and frequently churns. |
| **Config generation** | `cfg-129` | Evidence that a workload received the new profile/secret (requires integrity). |
| **Verified usage** | `clientId+keyId+audience+timestamp` passing full pipeline | Technical evidence the client **authenticated** on a request, not necessarily authorized. |
| **Resource tenant** | `t-99` from path/DB | Target resource tenant, **distinct from owner tenant**, requiring separate authorization. |

For example, client A has two keys v7/v8: **one client, two credentials**. Client A runs 28 pods and several batch jobs: **one client, many instances**. Within tenant `t-42`, checkout and reconciliation are **two separate clients, two principals, and independent keys**, even with the same owner tenant.

**Wrong:** using `COUNT(DISTINCT key_id)` as client count, `COUNT(DISTINCT IP)` as client count, or `COUNT(X-HMAC-Key-Id)` as active clients.

**Right:** registered client count comes from the **trusted client directory**; credential count from the key registry; workload count from **deployment/owner inventory**; and active authenticated clients from **verified** usage.

### 2.2 Cardinality and immutable ownership

```text
Tenant 1 -> N RegisteredClient
RegisteredClient 1 -> N HmacCredential
RegisteredClient 1 -> N ExpectedWorkload
ExpectedWorkload 1 -> N DeploymentInstance
HmacCredential 1 -> N authenticated attempts over time
HmacCredential -> exactly one immutable owner clientId
```

Never share **raw HMAC secrets** across independent clients if you need to distinguish signers cryptographically. If clients A and B both know secret S, A can sign with B's key ID whenever it knows the format and key ID; the system cannot use HMAC to prove who computed the MAC. That breaks attribution, scoped revocation, and per-client inventory.

### 2.3 Logical clients differ from workload instances

A Kubernetes pod is not by default a client. If 1,000 pods share one credential issued to one logical service, inventory may show:

```text
registered clients: 1
active credential versions: 2
expected workload types: 3
running instances: 1000
distinct authenticated key IDs over 24h: 1
```

To shrink blast radius, some organizations issue credentials **per workload** or **per partner integration**. That shifts the logical client boundary by policy, which must be **explicitly defined** rather than inferring cardinality from pods.

## 3. “Client inventory” has three layers: source of truth, expected state, observed evidence

Inspecting only a keys table misses workloads running old secrets or partners without owners.

### 3.1 Layer 1 — Registered inventory (source of truth for ownership)

Managed by the client registry/credential control plane:

```text
clientId, principalId, administrativeOwner, ownerTenantId
clientStatus, environment, allowedAudiences
keyId, secretRef, canonicalVersion, algorithm, keyStatus
issuedAt, verifyNotBefore, verifyUntil, revocationState
keyRevision, clientRevision, managementAuditReference
```

This record is verifiable and editable **only through an authorized control plane**. It answers “which key *was issued* to which client” and “is it *permitted to verify* right now”, **not** whether a workload is actively using the key.

### 3.2 Layer 2 — Expected deployment inventory (workloads that ought to exist)

Sources typically include a governed deployment registry/CMDB, CI/CD attestations, owner confirmations, partner onboarding records, scheduled jobs, and DR runbooks.

```text
clientId, workloadId, environment, region
deploymentKind, ownerTeam, deploymentRevision
expectedKeyFamily / approved primary key version
configurationGeneration, lastAttestedAt
activationSchedule, nextExpectedUseAt, availabilityState
```

Do not collect raw secrets or secret-environment contents. You may record **secret handle references/classes**, never reading `getEncoded()` values into inventory.

### 3.3 Layer 3 — Observed usage (activity evidence)

Evidence varies in trustworthiness:

| Evidence | What can be concluded? | What cannot be concluded? |
| --- | --- | --- |
| HTTP request claiming `X-HMAC-Key-Id` | An untrusted request **claimed** some key ID | That the key's owner called, or the key is actively in use. |
| Registry `key.status=ACTIVE` | Key is permitted by policy to verify (if snapshot current) | That the client is actively sending traffic. |
| Config report `primaryKey=v8` from authenticated channel | Workload received/reported applying config v8 | That v8 requests pass HMAC across all gateways. |
| HMAC tag matches yet timestamp expired | Sender may hold the key material if uncompromised, yet request was **not accepted** | That authentication succeeded or business logic ran. |
| MAC + timestamp + nonce + current key/client PASS | Request passed authentication admission | That resource authorization or business commit succeeded. |
| Authz PASS, business operation committed | Principal authorized and effect persisted in transaction | That the response reached the client; retries may occur. |
| Signed/approved partner owner attestation | Owner confirmed inventory per process | Does not replace runtime proof of HMAC requests/secret freshness. |

In this lesson, **`lastAuthenticatedAt` must update only from events where the verifier fully passed HMAC, freshness, nonce, and current key/client checks**, never from a pre-MAC header claim or a forged 401/403. An authentication pass that ends in authorization denial is still **authenticated usage**, yet not a successful business operation.

### 3.4 Inventory is not merely observing traffic

A client **never seen in logs** could be:

- A newly provisioned `STAGED` client that has not run yet;
- A monthly cron job;
- A DR standby activated only during outages;
- A partner temporarily paused under contract;
- A dead workload whose key was never revoked;
- A broken metrics pipeline or a new gateway failing to emit events;
- A client migrated to another service outside observation scope.

Therefore **absence of events is insufficient to declare a client dead**. Distinguish **dormant with reason/owner** from **unowned orphan**, reconciling schedules, history, attestations, and retention.

## 4. Naming standards for client and key inventory

### 4.1 Client ID is a system identifier, not self-asserted data

Examples:

```text
clientId = cli_checkout_42
keyId    = kid_m42_checkout_v8
```

`clientId` must be assigned in an approved onboarding workflow; `keyId` is assigned separately when minting a credential. Both should be stable, unique, and never reused after soft-deletion/expiry.

A key ID may include hints of the client/version, yet **never use `keyId.split("_")` or `split(":")` to infer the client owner**. The trusted registry must maintain an exact mapping:

```text
HTTP keyId (untrusted)
  -> exact keyId lookup in controlled registry
  -> immutable keyRecord.clientId
  -> exact lookup client directory
  -> HMAC verification using the mapped secret
  -> authenticated client identity
```

`keyId` is not a secret, not a tenant grant, and not an authorization token. Never turn raw key IDs into paths like `vault/clients/<keyId>` where attackers can steer paths or namespaces.

### 4.2 Set client boundaries before issuing credentials

A key question: **if a partner has 5 services, should it have 1 client or 5 clients?**

Decision guidelines:

- If the services share the **same owner, privilege level, and lifecycle**, and one incident can revoke the whole group, one logical client with multiple workloads can be acceptable.
- If the services have **different access rights, risk profiles, or owners**, separating registered clients and keys supports least privilege, auditing, rate limiting, and incident containment.
- If a partner shares raw secrets across unrelated applications, inventory can accurately record “2 clients registered” yet **cannot cryptographically prove** which application sent a given request.

There is no universal “right number of clients”. What must remain consistent is that each client identity reflects **actual trust, ownership, and administrative boundaries**.

### 4.3 Environment and audience are mandatory attributes

Never mix:

```text
cli_checkout_42 + payments-api/prod + kid_v8_prod
cli_checkout_42 + payments-api/staging + kid_v8_staging
```

When the same logical client exists in two environments, the inventory must separate keys, audiences, and secret material by environment and policy. A staging key **must never** authenticate in production, even if the client sends a production Host header or a gateway rewrites domains.

**Audience pinning** from trusted key metadata and service configuration reduces cross-service reuse risk. An inventory lacking audience/environment makes it hard to catch prod keys used in sandboxes or sandbox keys granted overly broad scopes.

## 5. Minimum inventory fields to maintain and why

A unified inventory must answer real operational questions: who owns it, is it still used, how is it used, when should it rotate, who approves it, and can it be revoked immediately?

### 5.1 Client-level fields

| Field | Suggested type/values | Meaning |
| --- | --- | --- |
| `clientId` | Unique stable ASCII ID | Primary key of logical client, never reused. |
| `principalId` | IAM principal | Identity for post-HMAC authz. |
| `ownerTenantId` | Administrative tenant | Owning organization, not automatically a resource grant. |
| `ownerTeam` / `securityContact` | Internal team/approved channel | Responds to incidents, approves rotation/disabling. |
| `clientStatus` | `ONBOARDING/ENABLED/SUSPENDED/DECOMMISSIONED` | Client lifecycle; disabling blocks all keys. |
| `allowedAudiences` | Server-side allowlist | Services/environments where the client is registered. |
| `registeredAt` / `updatedAt` | Trusted server time | Onboarding and update audit trail. |
| `clientRevision` | Monotonic counter | Cache consistency, optimistic locking. |
| `lastAttestedAt` | Owner-confirmed date | Whether inventory ownership is still attested. |
| `nextAttestationDueAt` | Policy-based date | Periodic inventory review schedule. |
| `dataClassification` | Internal/partner restricted | Controls who can view and export inventory. |

### 5.2 Credential-level fields

| Field | Example | Why needed? |
| --- | --- | --- |
| `keyId` | `kid_m42_checkout_v8` | Exact selector, unique, historical tombstone. |
| `clientId` | `cli_checkout_42` | Immutable owner binding. |
| `secretRef` | `vault://.../v8` | Trusted reference, **never** raw/Base64 secret. |
| `algorithm` | `HmacSHA256` | Prevents downgrade/key-purpose confusion. |
| `canonicalVersion` | `HMAC-REQUEST/INVENTORY-V1` | Ensures client/server sign the exact byte contract. |
| `audience` | `payments-api/prod` | Blocks cross-service/cross-env acceptance. |
| `keyStatus` | `STAGED/ACTIVE/VERIFY_ONLY/REVOKED` | Rotation/verification eligibility. |
| `verifyNotBefore` / `verifyUntil` | UTC instants | Validity window; bounds `[notBefore,until)`. |
| `issuedAt` / `revokedAt` | UTC instants | Provenance/incident audit. |
| `keyRevision` | Monotonic integer | Cache invalidation and event ordering. |
| `rotationGroupId` | `rg_checkout_42` | Groups key versions in the same rollout. |
| `lastAuthenticatedAt` | Aggregated verified time | Usage evidence, **never from raw claims**. |
| `lastAttemptObservedAt` | Optional untrusted trace | Separates claimed attempts from verified usage. |
| `credentialRiskFlags` | `OVERDUE/UNOWNED/STAGING_IN_PROD` | Derived from facts/policy, never client-editable. |

`lastAuthenticatedAt` should update via a **validated security event stream** or rolling aggregation rather than updating the credential row on every request (which causes write hotspots). Use minute/hour buckets, watermarks, and retention instead of storing every request forever.

### 5.3 Workload- and rollout-level fields

```text
clientId
workloadId
environment
region
ownerTeam
deploymentKind               = api / cron / serverless / partner / DR
artifactOrSdkVersion
expectedSchedule             = always-on / weekly / monthly / standby
configGeneration
approvedSigningKeyId
secretHandleLocationClass    = vault / OS-keystore / HSM / managed
lastTrustedAttestationAt
lastVerifiedUsageAt
nextExpectedUsageAt
retirementDeadline
```

**Never** store raw shared secrets in inventory, never put `SecretKey.getEncoded()` into dashboards, and never record `Authorization` or full `X-HMAC-Signature` in events. Exposed HMAC signatures can be replayed inside the freshness window if nonces were not reserved or shared stores fail.

### 5.4 Field provenance is part of inventory quality

Every critical value should track **who/what source asserted it**:

| Source | Example | Trustworthiness |
| --- | --- | --- |
| Security registry | `keyId→clientId, keyStatus, audience` | Authoritative for credential ownership/policy given read consistency. |
| Client/IAM directory | `principalId, enabled, ownerTenant` | Authoritative for client identity/grant metadata. |
| CI/CD attestation | `workloadId, configGeneration` | Trusted if agent/build identity is verified. |
| Partner owner approval | `nextExpectedUseAt`, contact | Business owner confirmation; does not replace runtime proof. |
| Authenticated HMAC gateway event | `verifiedClientId, verifiedKeyId, audience` | Evidence of one request admission passing. |
| Raw HTTP header | `claimedKeyId` | **Untrusted**, never proves a client is active. |
| IP/User-Agent | Network observation | Subject to NAT/proxy/spoofing; not trusted client identity. |

When sources disagree, never blindly pick whichever timestamp is “newest” regardless of provenance. For instance, an `X-Client-Id=cli_admin` header at 12:00 is newer than an 11:59 IAM record, yet **has zero authority to overwrite trusted identity**.

## 6. End-to-end inventory process

Run periodic inventories daily or weekly according to risk, alongside event-driven reconciliation whenever keys are issued, rotated, or revoked.

### 6.1 Seven-step workflow

```mermaid
flowchart TD
    A[1. Freeze inventory snapshot/watermark] --> B[2. Enumerate registered clients]
    B --> C[3. Join key registry and current lifecycle]
    C --> D[4. Join expected workloads and owner attestations]
    D --> E[5. Aggregate authenticated usage by client/key/audience]
    E --> F[6. Reconcile gaps, stale and orphan states]
    F --> G[7. Risk report, owner confirmation and controlled actions]
    G --> H[Audit result and schedule next reconciliation]
```

**Step 1 — Freeze snapshot and scope.**

Pin environment, audience, server time, read consistency, retention, and watermarks. Record `snapshotAt`, `usageCompleteThrough`, and `sourceRevision` so sources with different latencies are compared honestly. Never conclude “unused” if the usage pipeline has only ingested through yesterday.

**Step 2 — Enumerate registered clients.**

Pull `clientId`, owner/principal/status/revision from the authoritative client directory. Never auto-create clients from unknown raw `keyId`s in access logs.

**Step 3 — Join credentials.**

For each client, list active, verify-only, staged, and revoked keys, expiries, and canonical/audience attributes. Flag duplicate key IDs, material reuse, missing `secretRef`, verified usage on revoked keys past deadline, or ACTIVE keys on DISABLED clients.

**Step 4 — Join expected workloads.**

Pull deployment/cron/serverless/partner/DR inventories, config generations/owners, next expected run times, and secret-delivery status. Clients lacking workloads may be pending, dormant, or orphaned — classify them rather than auto-revoking.

**Step 5 — Join authenticated usage.**

Aggregate events **that passed HMAC, freshness, nonce, and key/client status** by `clientId, keyId, audience`. Separate `authzDenied`/business commits from authn, and distinguish verified usage from unverified attempts. Group by key/owner only after verification.

**Step 6 — Reconcile.**

Highlight meaningful discrepancies: e.g., workloads claim v8 while verified traffic remains all v7, revoked keys still show traffic, clients lack owners, keys have no accountable team, or wrong-audience usage appears.

**Step 7 — Owner review and controlled actions.**

Send reports with severity, evidence, deadlines, and owners. Actions like revoke/delete/rotate/disable **must go through an authenticated control plane with authorization, auditing, and approval**; an inventory job must **never** auto-revoke based on incomplete metrics.

### 6.2 Inventory snapshots never replace the online verifier

An inventory report might snapshot at 09:00 while a key is revoked at 09:05. The **online HMAC verifier must enforce live state** per the revocation SLO; never accept a request because the 09:00 report showed the key ACTIVE.

Conversely, inventory validates governance processes through alerts from event streams and revision reconciliation. The two serve distinct goals:

```text
Inventory = coverage, ownership, lifecycle oversight, evidence.
Verifier  = security decision for THIS request NOW.
```

## 7. Classifying clients and credential gaps accurately

### 7.1 Client-level classifications

| Inventory label | Condition (illustrative) | Action |
| --- | --- | --- |
| **REGISTERED_ACTIVE** | Client ENABLED, has owner, valid key, and authenticated traffic in expected window | Track rotation/attestation. |
| **REGISTERED_DORMANT** | Client ENABLED, no traffic yet schedule/owner confirms planned idle | Do not treat as orphan; schedule review. |
| **PENDING_ONBOARDING** | Client/key not yet ACTIVE, provisioning incomplete | Never mint ad-hoc credentials; track blockers. |
| **UNOWNED_CLIENT** | Owner/contact missing or invalid | Escalate, restrict management actions, deprovision per policy. |
| **DISABLED_WITH_ACTIVE_KEYS** | Client DISABLED while credential rows stay ACTIVE | Keys must not verify; fix control-plane consistency. |
| **UNEXPECTED_VERIFIED_USAGE** | Verified requests from unexpected workload/region/version outside plan | Investigate actual source / possible key sharing; never auto-assign to a workload. |
| **MISSING_EXPECTED_USAGE** | Scheduled workload missed verified events in a complete window | Check pipeline/availability/config; insufficient alone to delete key. |
| **DECOMMISSION_PENDING** | Client has no remaining business owner/use case, keys still exist | Approve, revoke, clean up, tombstone/audit. |
| **REVOKED_BUT_OBSERVED** | Usage recorded **after** revocation admission cutoff | Incident: stale cache, bypass, event ordering, or data quality. |

### 7.2 Credential-level classifications

| Credential finding | Meaning / risk |
| --- | --- |
| `KEY_EXPIRING_SOON` | `verifyUntil` approaching while client rollout/new key unconfirmed. |
| `KEY_OVERDUE_ROTATION` | Raw signing secret retained past policy; expands blast radius and lifetime. |
| `KEY_WITHOUT_CLIENT` | FK/integrity violation; never pick a fallback owner. |
| `KEY_OUTSIDE_ALLOWED_AUDIENCE` | Credential violates environment/service policy; block cross-env verification. |
| `DUPLICATE_SECRET_MATERIAL` | Two clients could impersonate each other if sharing raw secrets. |
| `ORPHANED_SECRET_REF` | Secret store holds material unused by any record, or record points to missing secret. |
| `VERIFY_ONLY_TOO_LONG` | Old key accepted beyond grace/approved retirement. |
| `CLIENT_DISABLED_BUT_KEY_ACTIVE` | DB key status alone does not deny the key; verifier must enforce client status. |
| `VERIFIED_OLD_KEY_AFTER_CUTOVER` | Un-upgraded signer, in-flight replay, or unknown workload. |
| `REGISTRY_USAGE_INCONSISTENCY` | Verified event for nonexistent key or altered owner mapping. |

A finding is a **risk to investigate**, not proof of a breach. For example, verified old-key traffic may be legitimate in-flight queues during grace; duplicate material is only concluded from provisioning/secret-manager evidence (never decrypt secrets in bulk just to compare them).

### 7.3 Never apply a blanket “30 days unused” threshold to every workload

Some clients run 24/7, some in monthly batches, and some only for disaster recovery. Thresholds must depend on **`expectedSchedule`** and business criticality.

```text
online API expected every 10 minutes
    no verified traffic 2 hours -> investigate

monthly settlement expected at month-end
    no verified traffic 2 days mid-month -> normal

DR standby expected to stay idle
    no business traffic 90 days -> normal,
    but attestation/credential health test overdue -> investigate
```

A key with zero verified traffic **must not** be assumed “safe to delete”; the secret might belong to an unmonitored workload or one about to activate. Require owner attestation and retention policy before decommissioning.

## 8. Per-client key rotation: inventory is a prerequisite

With thousands of clients, rotation cannot “swap every key at once” across varying partner releases, regions, and workload cycles. Inventory provides an **accountable rollout manifest**.

### 8.1 Safe rotation sequence

```text
1. Verify client owner and approved audience.
2. Inventory all expected workloads/cohorts using old key v7.
3. Provision fresh secret S8 with NEW keyId v8; trusted mapping.
4. Server receives v8 in all verifier regions, can verify it.
5. Distribute S8 securely to authorized client workloads.
6. Canary selected cohorts; observe authenticated v8 requests.
7. Progressively switch to v8 across workloads.
8. Confirm no active legitimate v7 signers, including batch/DR.
9. Old v7 moves to bounded VERIFY_ONLY grace if uncompromised.
10. Revoke/expire v7; invalidate caches; cleanup old material.
11. Update inventory with evidence, audit and next rotation due.
```

A client may have **two ACTIVE keys** during overlap if server policy permits and different client cohorts sign with v7 and v8. Yet each request declares one `keyId` and the server verifies with **exact single-secret metadata** — never trying keys sequentially on signature mismatch.

### 8.2 Inventory prevents destructive decommissions

Suppose a dashboard reports 98% of client A's requests use v8. The remaining 2% come from a cron worker running every 48 hours. Revoking v7 prematurely breaks the batch job. Inventory needs to know:

- Which `workloadId` still emits v7;
- Who has permission to update secrets on that workload;
- When it next runs;
- Whether its config generation was attested over a trusted channel;
- Which requests actually HMAC-verified with v8;
- Whether any pending retries/in-flight requests were signed with v7.

**Never treat request percentage as workload coverage.** One high-QPS API can hide a critical low-volume batch job.

### 8.3 Compromise changes priorities

If S7 leaks, inventory identifies **affected clients/workloads** and whom to notify. Never keep v7 ACTIVE/VERIFY_ONLY indefinitely waiting on a slow partner: an attacker holding S7 can mint fresh timestamps/nonces, so you must **emergency revoke** per incident policy even at the cost of downtime.

If the same secret S7 was ever issued to two clients, treat both as impacted; never swap just one key ID and assume the other client is safe.

## 9. Canonical HMAC contract for the multi-client example: INVENTORY-V1

To verify that identities recorded in inventory **came from genuine authenticated requests**, this lesson defines an illustrative contract `HMAC-REQUEST/INVENTORY-V1`. It is not a universal HTTP HMAC standard; SDKs and verifiers must share an exact byte contract and independent golden vectors.

### 9.1 Wire request

```http
POST /v1/tenants/t-42/payments?mode=instant HTTP/1.1
Host: payments.example.test
Content-Type: application/json
Idempotency-Key: m42-payment-00017
X-HMAC-Key-Id: kid_m42_checkout_v8
X-HMAC-Timestamp: 1796083200
X-HMAC-Nonce: 7d46b2dd65d618a32ba74de99da88d80
X-HMAC-Signature: <base64-standard-padded-full-tag>

{"amountMinor":125000,"currency":"VND"}
```

`1796083200` is a fixture timestamp for `2026-12-01T00:00:00Z`, not valid at arbitrary other times. `X-HMAC-Signature` is a placeholder, not a verifiable tag; the body is defined as the **exact UTF-8 bytes of the JSON above, with no final LF**.

### 9.2 Contract rules

| Component | Illustrative rule |
| --- | --- |
| Method | Actually received `POST`, no method override. |
| Raw target | Origin-form `/v1/tenants/t-42/payments?mode=instant`, no auto-sorting queries or decoding. |
| Audience | `payments-api/prod` from trusted service config/key metadata, never self-asserted Host. |
| Content-Type | Single exact header `application/json`; reject duplicates. |
| Idempotency-Key | Single header `[A-Za-z0-9._:-]{8,128}`, stable across retries of the same business intent. |
| Key ID | `[A-Za-z0-9._:-]{1,96}`, a signed selector; key ID is **not** client ID. |
| Timestamp | Canonical ASCII Unix epoch seconds, signed. |
| Nonce | 16 random bytes (128-bit) as 32-char lowercase hex, signed. |
| Raw body | SHA-256(raw application body bytes) post HTTP framing, pre-transform; example forbids `Content-Encoding`. |
| Canonical serialization | **12** UTF-8 lines joined by LF `0x0A`, no final LF. |
| Signature | Full 32-byte HmacSHA256 tag, 44-char padded standard Base64, strict decode. |
| Replay scope | `(authenticatedClientId, audience, nonce)`, atomic shared store across the client's keys. |
| Business idempotency | `(authenticatedClientId, audience, idempotencyKey)` + method/target/content-type/body fingerprint. |
| Authentication evidence | Emit accepted event only after MAC, clock, nonce, and current key/client pass. |

### 9.3 Exact 12-line canonical request

```text
HMAC-REQUEST/INVENTORY-V1
HMAC-SHA256
POST
/v1/tenants/t-42/payments?mode=instant
audience:payments-api/prod
content-type:application/json
idempotency-key:m42-payment-00017
x-hmac-key-id:kid_m42_checkout_v8
x-hmac-timestamp:1796083200
x-hmac-nonce:7d46b2dd65d618a32ba74de99da88d80
body-size:<actual-raw-body-byte-count>
body-sha256:<sha256-lowercase-hex-of-raw-body>
```

Both `<...>` placeholders must be replaced with the actual byte count and digest before signing. **Never sign raw `X-HMAC-Signature`**, as it is the HMAC output and creates a circular dependency.

```text
client:
    serialize/freeze exact body bytes
    compute SHA-256(body)
    canonical = UTF8(joinLF(12 lines, no final LF))
    tag = HMAC_SHA256(S8, canonical)
    signature = Base64.standard.padded(tag)

server:
    parse HTTP strictly, reject duplicate signed headers
    exact lookup keyId -> trusted key metadata -> secretRef
    derive canonical from ACTUAL request bytes
    compare full HMAC tag timing-safe
    check freshness, nonce, current key/client status
    emit authenticated inventory usage event
    authorize actual action and resource
```

To keep forged requests out of inventory, **events must be emitted only after full authentication admission**, never from a request carrying a valid `keyId` with an invalid signature. If the secret itself is compromised, a valid HMAC does not prove the caller is the original workload owner; the inventory event proves **the credential was used** and must be correlated with network sources and device attestations.

### 9.4 Never infer clientId from a signed key ID

A request signing `x-hmac-key-id:kid_m42_checkout_v8` proves only that the signer knows the secret mapped to that key in the registry (assuming no compromise). It **does not prove** a header claim `clientId=cli_admin` is valid. Inventory must take `clientId` from trusted metadata **after authentication**, never from key ID prefixes or claimed `X-Client-Id`.

Similarly, the same key can sign a request targeting tenant `t-99`; the HMAC may be valid yet authorization must deny if the principal under `t-42` lacks permission. Inventory can record **authentication pass / authorization denied** for incident detection without incrementing “successful business operations”.

## 10. Designing an inventory schema with data constraints

A trustworthy registry must know its rows come from an **authorized control plane**. The PostgreSQL tables below express relationships and do not replace production migrations, IAM policies, encryption-at-rest, or integration testing.

### 10.1 Registered clients and HMAC credentials

```sql
CREATE TABLE registered_clients (
    client_id             VARCHAR(96) PRIMARY KEY,
    principal_id          VARCHAR(128) NOT NULL,
    owner_tenant_id       VARCHAR(96) NOT NULL,
    owner_team            VARCHAR(128) NOT NULL,
    security_contact_ref  VARCHAR(256) NOT NULL,
    client_status         VARCHAR(32) NOT NULL
                          CHECK (client_status IN (
                              'ONBOARDING','ENABLED',
                              'SUSPENDED','DECOMMISSIONED')),
    revision              BIGINT NOT NULL CHECK (revision >= 1),
    registered_at         TIMESTAMPTZ NOT NULL,
    updated_at            TIMESTAMPTZ NOT NULL,
    last_attested_at      TIMESTAMPTZ,
    next_attestation_due  TIMESTAMPTZ
);

CREATE TABLE hmac_credentials (
    key_id                VARCHAR(96) PRIMARY KEY,
    client_id             VARCHAR(96) NOT NULL
                          REFERENCES registered_clients(client_id),
    key_version           INTEGER NOT NULL CHECK (key_version >= 1),
    secret_ref            VARCHAR(256) NOT NULL UNIQUE,
    algorithm             VARCHAR(32) NOT NULL
                          CHECK (algorithm = 'HmacSHA256'),
    canonical_version     VARCHAR(64) NOT NULL
                          CHECK (canonical_version =
                                 'HMAC-REQUEST/INVENTORY-V1'),
    audience              VARCHAR(128) NOT NULL,
    key_status            VARCHAR(24) NOT NULL
                          CHECK (key_status IN
                                 ('STAGED','ACTIVE',
                                  'VERIFY_ONLY','REVOKED')),
    verify_not_before     TIMESTAMPTZ NOT NULL,
    verify_until          TIMESTAMPTZ NOT NULL,
    issued_at             TIMESTAMPTZ NOT NULL,
    revoked_at            TIMESTAMPTZ,
    revision              BIGINT NOT NULL CHECK (revision >= 1),
    updated_at            TIMESTAMPTZ NOT NULL,
    rotation_group_id     VARCHAR(96),
    UNIQUE (client_id, key_version),
    CHECK (verify_not_before < verify_until),
    CHECK (key_status <> 'REVOKED' OR revoked_at IS NOT NULL)
);

CREATE INDEX idx_credentials_owner
    ON hmac_credentials (client_id);

CREATE INDEX idx_credentials_audience_status
    ON hmac_credentials (audience, key_status);
```

**Invariants beyond SQL CHECK:**

- `key_id` must be **never-reused**, even after decommission; tombstones and audit trails matter.
- A key's `client_id`, `algorithm`, `canonical_version`, `audience`, material identity, and `secret_ref` binding must be **pinned per credential**; disallow arbitrary updates transferring a key to a new client.
- Having a `key_id` row does not prove the secret was delivered to the right client. Provisioning workflows require approval and delivery attestation.
- `UNIQUE(secret_ref)` blocks reusing the same reference, yet **cannot detect** two provider references holding the same raw secret. Secret generation must be independent.
- Foreign keys keep clients existing in the DB, yet if the directory/IAM lives elsewhere, reconciliation and consistency policies are required.
- `client_status=SUSPENDED` or `DECOMMISSIONED` means the verifier **must not** treat the client as ENABLED, even while the key row stays ACTIVE.
- An `ACTIVE` key still expires at `verify_until`; **EXPIRED** can be a derived state from server time.

### 10.2 Expected workloads/instances as a separate table

```sql
CREATE TABLE expected_client_workloads (
    workload_id            VARCHAR(128) PRIMARY KEY,
    client_id              VARCHAR(96) NOT NULL
                           REFERENCES registered_clients(client_id),
    environment            VARCHAR(32) NOT NULL,
    region                 VARCHAR(64) NOT NULL,
    deployment_kind        VARCHAR(32) NOT NULL,
    owner_team             VARCHAR(128) NOT NULL,
    expected_schedule      VARCHAR(64) NOT NULL,
    approved_primary_key   VARCHAR(96),
    config_generation      BIGINT,
    next_expected_use_at   TIMESTAMPTZ,
    last_trusted_attest_at TIMESTAMPTZ,
    workload_status        VARCHAR(24) NOT NULL
                           CHECK (workload_status IN (
                               'ACTIVE','STANDBY',
                               'MAINTENANCE','RETIRED')),
    FOREIGN KEY (approved_primary_key)
        REFERENCES hmac_credentials(key_id)
);

CREATE INDEX idx_workload_client
    ON expected_client_workloads (client_id);
```

**Referential integrity warning:** the FK on `approved_primary_key` checks only that the key ID **exists**, not that it **belongs to the same client** or matches audience/environment. Production requires composite ownership constraints, matching composite FKs, or audited transactional application checks.

If 200 pods share one workload, never store 200 copies of raw secrets to inventory them. One workload inventory row holds deployment metadata and an instance summary; instance-level health requires its own attestation source, retention, and access controls.

### 10.3 Authenticated usage must enter only via the trusted verifier pipeline

Store **aggregated evidence**, never raw `Authorization` headers or bodies:

```sql
CREATE TABLE hmac_verified_usage_hourly (
    bucket_start          TIMESTAMPTZ NOT NULL,
    client_id             VARCHAR(96) NOT NULL,
    key_id                VARCHAR(96) NOT NULL,
    audience              VARCHAR(128) NOT NULL,
    ingress_region        VARCHAR(64) NOT NULL,
    verified_count        BIGINT NOT NULL CHECK (verified_count >= 0),
    authz_denied_count    BIGINT NOT NULL CHECK (authz_denied_count >= 0),
    last_authenticated_at TIMESTAMPTZ NOT NULL,
    ingestion_watermark   TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        bucket_start, client_id, key_id, audience, ingress_region
    )
);
```

In production:

- Only the **trusted HMAC verifier** emits `AuthenticationAdmitted` after **MAC + freshness + nonce + current key/client** pass. Raw HTTP gateway logs are insufficient.
- Events need `eventId`/request correlation for consumer deduplication. Under at-least-once delivery, never double-count `verified_count` on replayed events.
- `clientId`/`keyId` come from **verified trusted metadata**, never client-supplied and arbitrarily reassigned.
- `ingress_region` requires platform provenance/integrity, never a client-sent `X-Region` header.
- Event time is server-determined; distinguish `eventAt`, `ingestedAt`, and **watermark** so missing telemetry is never mistaken for zero traffic.
- Never infer running workload instance count from `verified_count`: one credential may serve many pods or a partner.
- When a key/client is disabled post-admission, past accepted events remain valid history and **must never** resurrect status.

### 10.4 SQL inventory queries using trusted metadata

Query listing clients and key counts by status:

```sql
SELECT
    c.client_id,
    c.owner_team,
    c.client_status,
    c.revision AS client_revision,
    COUNT(k.key_id) AS total_key_records,
    COUNT(*) FILTER (WHERE k.key_status = 'ACTIVE')
        AS active_key_records,
    COUNT(*) FILTER (WHERE k.key_status = 'VERIFY_ONLY')
        AS verify_only_key_records,
    COUNT(*) FILTER (
        WHERE k.key_status IN ('ACTIVE','VERIFY_ONLY')
          AND k.verify_until <= CURRENT_TIMESTAMP
    ) AS expired_key_records
FROM registered_clients c
LEFT JOIN hmac_credentials k
    ON k.client_id = c.client_id
GROUP BY
    c.client_id,
    c.owner_team,
    c.client_status,
    c.revision
ORDER BY c.client_id;
```

**Caution:** `active_key_records` counts **persisted status**, not keys eligible to verify *right now*. Eligibility also checks `verify_not_before/verify_until`, client status, audience, current revision, and secret availability. Name report fields accurately so operators never confuse that count with active safe keys.

Finding keys expiring within 14 days (example horizon):

```sql
SELECT
    k.key_id,
    k.client_id,
    k.audience,
    k.key_status,
    k.verify_until,
    c.owner_team,
    c.security_contact_ref
FROM hmac_credentials k
JOIN registered_clients c
    ON c.client_id = k.client_id
WHERE k.key_status IN ('ACTIVE','VERIFY_ONLY')
  AND k.verify_until >= CURRENT_TIMESTAMP
  AND k.verify_until < CURRENT_TIMESTAMP + INTERVAL '14 days'
ORDER BY k.verify_until ASC, k.key_id ASC;
```

This query **must never auto-revoke keys**. It feeds evidence to owners for rollouts/rotations. Time bounds must use a trusted clock and explicit snapshot timestamp for reproducibility; replica lag can skew findings.

### 10.5 Never store secrets in inventory to “check for duplicates”

Do not add a column like:

```sql
-- NOT recommended:
ALTER TABLE hmac_credentials ADD COLUMN raw_secret_base64 TEXT;
```

`Base64` is merely encoding. Anyone with SELECT access or an inventory export could mint HMACs for clients. `secret_ref` requires tight read ACLs and redaction on exports; a managed secret store holds encrypted secrets or wrapped DEKs in a separate vault.

To prevent secret material reuse, rely on independent CSPRNG generation during provisioning, non-exportable key handles where appropriate, and issuance-policy audits. Never decrypt production secrets in bulk just to build a comparison table.

## 11. Java 17+: modeling inventory data from trusted sources

The following classes are **pure Java 17 examples** without DB/Vault connections. Production systems may use different records/entities/DTOs while preserving **explicit data sources and trust levels**.

### 11.1 Types: `RegisteredClient`, `KeyRecord`, `Workload`, and `VerifiedUsage`

```java
import java.time.Instant;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public final class ClientInventoryModelV1 {
    private ClientInventoryModelV1() {}

    public enum ClientStatus {
        ONBOARDING, ENABLED, SUSPENDED, DECOMMISSIONED
    }

    public enum KeyStatus {
        STAGED, ACTIVE, VERIFY_ONLY, REVOKED
    }

    public enum WorkloadStatus {
        ACTIVE, STANDBY, MAINTENANCE, RETIRED
    }

    public record RegisteredClient(
            String clientId,
            String principalId,
            String ownerTenantId,
            String ownerTeam,
            ClientStatus status,
            long revision,
            Instant lastAttestedAt) {

        public RegisteredClient {
            Objects.requireNonNull(clientId);
            Objects.requireNonNull(principalId);
            Objects.requireNonNull(ownerTenantId);
            Objects.requireNonNull(ownerTeam);
            Objects.requireNonNull(status);
            if (clientId.isBlank() || principalId.isBlank()
                    || ownerTenantId.isBlank() || revision < 1) {
                throw new IllegalArgumentException(
                        "Invalid trusted client record");
            }
        }
    }

    public record KeyRecord(
            String keyId,
            String clientId,
            String audience,
            String algorithm,
            String canonicalVersion,
            KeyStatus status,
            Instant verifyNotBefore,
            Instant verifyUntil,
            long revision) {

        public KeyRecord {
            Objects.requireNonNull(keyId);
            Objects.requireNonNull(clientId);
            Objects.requireNonNull(audience);
            Objects.requireNonNull(algorithm);
            Objects.requireNonNull(canonicalVersion);
            Objects.requireNonNull(status);
            Objects.requireNonNull(verifyNotBefore);
            Objects.requireNonNull(verifyUntil);

            if (!keyId.matches("[A-Za-z0-9._:-]{1,96}")
                    || !"HmacSHA256".equals(algorithm)
                    || !"HMAC-REQUEST/INVENTORY-V1"
                          .equals(canonicalVersion)
                    || !verifyNotBefore.isBefore(verifyUntil)
                    || revision < 1) {
                throw new IllegalArgumentException(
                        "Invalid trusted key record");
            }
        }

        public boolean eligibleAt(Instant now) {
            return (status == KeyStatus.ACTIVE
                    || status == KeyStatus.VERIFY_ONLY)
                    && !now.isBefore(verifyNotBefore)
                    && now.isBefore(verifyUntil);
        }
    }

    public record Workload(
            String workloadId,
            String clientId,
            String environment,
            String region,
            WorkloadStatus status,
            String approvedPrimaryKeyId,
            Instant nextExpectedUseAt,
            Instant lastTrustedAttestationAt) {

        public Workload {
            Objects.requireNonNull(workloadId);
            Objects.requireNonNull(clientId);
            Objects.requireNonNull(environment);
            Objects.requireNonNull(region);
            Objects.requireNonNull(status);
        }
    }

    /**
     * MUST come only from a trusted admission event aggregator.
     * Event itself was emitted AFTER HMAC/freshness/nonce/key status PASS.
     */
    public record VerifiedUsage(
            String clientId,
            String keyId,
            String audience,
            long admittedCount,
            Instant lastAuthenticatedAt) {

        public VerifiedUsage {
            Objects.requireNonNull(clientId);
            Objects.requireNonNull(keyId);
            Objects.requireNonNull(audience);
            Objects.requireNonNull(lastAuthenticatedAt);
            if (admittedCount <= 0) {
                throw new IllegalArgumentException(
                        "Expected positive verified usage count");
            }
        }
    }

    public record InventorySnapshot(
            Instant snapshotAt,
            Instant usageCompleteThrough,
            List<RegisteredClient> clients,
            List<KeyRecord> keys,
            List<Workload> expectedWorkloads,
            List<VerifiedUsage> verifiedUsage) {

        public InventorySnapshot {
            Objects.requireNonNull(snapshotAt);
            Objects.requireNonNull(usageCompleteThrough);
            clients = List.copyOf(clients);
            keys = List.copyOf(keys);
            expectedWorkloads = List.copyOf(expectedWorkloads);
            verifiedUsage = List.copyOf(verifiedUsage);

            if (usageCompleteThrough.isAfter(snapshotAt)) {
                throw new IllegalArgumentException(
                        "Usage watermark cannot be after snapshot");
            }
        }
    }
}
```

**No raw secret bytes appear in the model.** `KeyRecord` intentionally omits `secretRef` from the reporting DTO because reporting never calls KMS. The online verifier stores key/`secretRef` metadata in a properly permissioned service, while report consumers receive only IDs, audiences, status/revisions, and hashed/pseudonymized identifiers when policy requires.

### 11.2 Why `VerifiedUsage` cannot be instantiated arbitrarily

Records can be constructed with `new` in Java, so the type **does not self-verify provenance**. Production should restrict constructing/emitting usage evidence to a trusted ingestion adapter **that verified the event source**. Exposing an unauthenticated endpoint:

```http
POST /inventory/usage
{"clientId":"cli_checkout_42","keyId":"kid_v8","count":1000000}
```

that bumps dashboards without authn/authz allows attackers to fake adoption and hide old keys. Never treat client self-reported metrics as verified facts.

**Distinction:** A signed workload attestation/heartbeat evidences which config it received; it **is not the same** as a verifier event for a successful HTTP request. Track each evidence type, provenance, and attribution properly.

## 12. Java 17+: reconciling inventory and finding orphans/overdue keys without decrypting secrets

`ClientInventoryReconcilerV1` illustrates a **read-only report**. It checks ownership, client status, key expiry, workload declarations, and usage inconsistencies. It **never revokes credentials**, **never edits IAM**, and **never authorizes HTTP requests**.

### 12.1 `ClientInventoryReconcilerV1`

```java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class ClientInventoryReconcilerV1 {
    private ClientInventoryReconcilerV1() {}

    public enum Severity { INFO, REVIEW, HIGH, CRITICAL }

    public record Finding(
            String code,
            Severity severity,
            String clientId,
            String keyId,
            String detail) {}

    public record Report(
            Instant snapshotAt,
            Instant usageCompleteThrough,
            int registeredClients,
            int registeredKeys,
            int expectedWorkloads,
            List<Finding> findings) {

        public Report {
            findings = List.copyOf(findings);
        }
    }

    /**
     * Trusted inputs only. The producer of verifiedUsage must have
     * attested that these requests passed full authentication.
     */
    public static Report reconcile(
            ClientInventoryModelV1.InventorySnapshot snap,
            String targetAudience) {

        Objects.requireNonNull(snap);
        Objects.requireNonNull(targetAudience);

        Instant now = snap.snapshotAt();
        Instant usageThrough = snap.usageCompleteThrough();

        // Report is incomplete if the usage pipeline is too far behind.
        // Do not turn missing telemetry into "the client is dormant".
        boolean usageFresh = !usageThrough.isBefore(
                now.minus(Duration.ofHours(2)));

        Map<String, ClientInventoryModelV1.RegisteredClient>
                clientsById = new HashMap<>();
        Map<String, ClientInventoryModelV1.KeyRecord>
                keysById = new HashMap<>();

        List<Finding> findings = new ArrayList<>();

        for (var client : snap.clients()) {
            if (clientsById.putIfAbsent(
                    client.clientId(), client) != null) {
                findings.add(new Finding(
                        "DUPLICATE_CLIENT_ID", Severity.CRITICAL,
                        client.clientId(), "", "Registry conflict"));
            }
            if (client.ownerTeam().isBlank()) {
                findings.add(new Finding(
                        "CLIENT_WITHOUT_OWNER", Severity.HIGH,
                        client.clientId(), "", "No accountable team"));
            }
        }

        for (var key : snap.keys()) {
            if (keysById.putIfAbsent(key.keyId(), key) != null) {
                findings.add(new Finding(
                        "DUPLICATE_KEY_ID", Severity.CRITICAL,
                        key.clientId(), key.keyId(),
                        "Ambiguous key selector"));
            }

            var owner = clientsById.get(key.clientId());
            if (owner == null) {
                findings.add(new Finding(
                        "KEY_WITHOUT_CLIENT", Severity.CRITICAL,
                        key.clientId(), key.keyId(),
                        "Credential owner missing"));
            } else if (owner.status()
                    != ClientInventoryModelV1.ClientStatus.ENABLED
                    && key.status()
                    == ClientInventoryModelV1.KeyStatus.ACTIVE) {
                findings.add(new Finding(
                        "DISABLED_CLIENT_ACTIVE_KEY", Severity.HIGH,
                        owner.clientId(), key.keyId(),
                        "Credential active but client not enabled"));
            }

            if (!targetAudience.equals(key.audience())
                    && (key.status()
                        == ClientInventoryModelV1.KeyStatus.ACTIVE
                        || key.status()
                        == ClientInventoryModelV1.KeyStatus.VERIFY_ONLY)) {
                // Informational only in a multi-audience registry;
                // could be expected if targetAudience is only one scope.
                findings.add(new Finding(
                        "OUT_OF_SCOPE_AUDIENCE", Severity.INFO,
                        key.clientId(), key.keyId(),
                        "Key belongs to another audience"));
            }

            if ((key.status()
                    == ClientInventoryModelV1.KeyStatus.ACTIVE
                    || key.status()
                    == ClientInventoryModelV1.KeyStatus.VERIFY_ONLY)
                    && !key.eligibleAt(now)) {
                findings.add(new Finding(
                        "INELIGIBLE_KEY_STATE", Severity.REVIEW,
                        key.clientId(), key.keyId(),
                        "Status permits verify but time does not"));
            }

            if (key.status()
                    == ClientInventoryModelV1.KeyStatus.ACTIVE
                    && !key.verifyUntil().isAfter(
                            now.plus(Duration.ofDays(14)))) {
                findings.add(new Finding(
                        "KEY_EXPIRING_SOON", Severity.REVIEW,
                        key.clientId(), key.keyId(),
                        "Rotation deadline within policy horizon"));
            }
        }

        // Expected workloads are not proof of actual HMAC usage.
        Set<String> clientsWithDeclaredWorkload = new HashSet<>();
        for (var workload : snap.expectedWorkloads()) {
            clientsWithDeclaredWorkload.add(workload.clientId());
            if (!clientsById.containsKey(workload.clientId())) {
                findings.add(new Finding(
                        "WORKLOAD_WITHOUT_CLIENT", Severity.HIGH,
                        workload.clientId(),
                        workload.approvedPrimaryKeyId(),
                        workload.workloadId()));
            }

            String approved = workload.approvedPrimaryKeyId();
            if (approved != null && !approved.isBlank()) {
                var key = keysById.get(approved);
                if (key == null || !key.clientId()
                        .equals(workload.clientId())) {
                    findings.add(new Finding(
                            "WORKLOAD_WRONG_KEY_OWNER",
                            Severity.HIGH,
                            workload.clientId(), approved,
                            workload.workloadId()));
                }
            }
        }

        // Separate validated usage evidence from untrusted key claims.
        Set<String> clientsWithVerifiedUsage = new HashSet<>();
        for (var usage : snap.verifiedUsage()) {
            clientsWithVerifiedUsage.add(usage.clientId());

            var client = clientsById.get(usage.clientId());
            var key = keysById.get(usage.keyId());

            if (client == null || key == null
                    || !key.clientId().equals(usage.clientId())
                    || !key.audience().equals(usage.audience())) {
                findings.add(new Finding(
                        "VERIFIED_USAGE_MAPPING_CONFLICT",
                        Severity.CRITICAL,
                        usage.clientId(), usage.keyId(),
                        "Verified event and registry disagree"));
            }

            if (usage.lastAuthenticatedAt().isAfter(
                    usageThrough)) {
                findings.add(new Finding(
                        "USAGE_AFTER_WATERMARK",
                        Severity.HIGH,
                        usage.clientId(), usage.keyId(),
                        "Event time beyond completed window"));
            }
        }

        if (!usageFresh) {
            findings.add(new Finding(
                    "USAGE_PIPELINE_STALE", Severity.HIGH,
                    "", "", "Do not infer dormancy"));
        }

        for (var client : snap.clients()) {
            if (client.status()
                    == ClientInventoryModelV1.ClientStatus.ENABLED
                    && !clientsWithDeclaredWorkload.contains(
                            client.clientId())) {
                findings.add(new Finding(
                        "NO_DECLARED_WORKLOAD", Severity.REVIEW,
                        client.clientId(), "",
                        "Require owner attestation"));
            }

            if (usageFresh
                    && client.status()
                    == ClientInventoryModelV1.ClientStatus.ENABLED
                    && !clientsWithVerifiedUsage.contains(
                            client.clientId())) {
                findings.add(new Finding(
                        "NO_VERIFIED_USAGE_IN_WINDOW",
                        Severity.INFO,
                        client.clientId(), "",
                        "Check expected schedule before action"));
            }
        }

        return new Report(
                now, usageThrough, snap.clients().size(),
                snap.keys().size(), snap.expectedWorkloads().size(),
                findings);
    }
}
```

### 12.2 Why does the report only emit findings rather than calling `revoke()`?

A key flagged `NO_VERIFIED_USAGE_IN_WINDOW` might belong to a monthly end-of-month workload. Auto-revoking without consulting the owner can cause **availability outages** on the next run. Furthermore, the usage pipeline may lag, drop events, or miss gateways.

**Rule:** The reconciler only **reads and analyzes**; actions altering security state must flow through the **authenticated management plane with authorization, approval, auditing, CAS revisions, and propagation SLOs**.

Thresholds (2h usage watermark, 14d key expiry) are **Java configuration examples**. Production should externalize policies by audience and client criticality with review tests, never hardcoding one threshold for both monthly batches and 24/7 APIs.

### 12.3 Explicit code limitations

- `Map.putIfAbsent` catches duplicate IDs **within the snapshot**, whereas production needs **database unique constraints** and a never-reuse allocation policy.
- `OUT_OF_SCOPE_AUDIENCE` is not automatically a bug: if analyzing prod in a multi-audience registry holding staging rows, filter by scope or keep as INFO. Never auto-revoke staging keys.
- `usage.lastAuthenticatedAt > usageCompleteThrough` may reflect ingestion semantics mismatch, clock skew, or a corrupt event; the report flags it without asserting an attack.
- `NO_VERIFIED_USAGE_IN_WINDOW` checks only presence in the given snapshot; it **does not know workload schedules**, so it never labels a key `DORMANT`.
- `client.ownerTeam().isBlank()` is a minimal heuristic and does not verify the team/contact still exists; production must join the owner directory and attestations.
- Never treat `authz denied count` as authentication failures; a request can **pass HMAC and replay while failing authorization**.
- The code has no method creating an authenticated principal; that belongs to the **online verifier**, not the inventory job.
- When a snapshot misses a source, never publish a “complete report” or trigger automated destructive actions.
- `Report` holds no raw shared secrets, wrapped DEKs, full Authorization headers, signatures, or HTTP bodies.

### 12.4 Safe report consumption example

```java
var report = ClientInventoryReconcilerV1.reconcile(
        trustedSnapshot,
        "payments-api/prod");

for (var finding : report.findings()) {
    // Emit finding code and client/key IDs per data-access policy.
    // Never write secretRef/secret bytes/full HTTP signatures.
    publishRedactedFinding(
            finding.code(),
            finding.severity(),
            finding.clientId(),
            finding.keyId());
}

// Important: never auto-revoke just because no verified use
// appears in a limited or delayed telemetry snapshot.
```

`trustedSnapshot`/`publishRedactedFinding` are conceptual adapters not provided by the JDK. Reporting systems need tenant/team RBAC, export audits, and isolation preventing partner A from viewing partner B's inventory/keys.

## 13. From HTTP HMAC admission to authenticated inventory events

### 13.1 Starting at the trusted HTTP boundary

If the gateway acts as verifier:

```text
Incoming request
   |
   v
Strict HTTP ingress parser
   - reject ambiguous Content-Length/Transfer-Encoding framing
   - exactly one each of signed headers, no case duplicate
   - enforce method/raw target/Content-Type/body limits
   |
   v
Untrusted keyId -> exact trusted registry record
   - key status, client enabled, audience, version, secretRef
   |
   v
Load ONLY matching secret -> server canonical request
   |
   v
HMAC-SHA256 full tag compare + strict encoding
   |
   v
Timestamp freshness + clock health + current key/client
   |
   v
Atomic nonce reservation in shared replay store
   |
   v
Authentication ADMITTED
   - derive verifiedClientId and verifiedKeyId
   - emit trusted usage event (deduplicable)
   |
   v
Authorization actual action+resource
   |
   v
Business/idempotency workflow
```

If an HTTP stack merges duplicate headers, ingress must catch them before occurrences are lost. Never take client-provided `X-Original-URI` as the raw target; if a gateway rewrites paths before backend verification, preserve signed bytes with trusted provenance or verify prior to rewriting. HTTP/2 `:path`/`:authority` also require interoperability tests.

### 13.2 Server pipeline pseudocode

```java
// PSEUDOCODE: service types below are application-defined.
ValidatedRequest req = ingress.parseStrict(http);

String untrustedKeyId = req.uniqueHeader("X-HMAC-Key-Id");
KeyRecord key = keyRegistry.exactLookup(untrustedKeyId);
if (key == null || !key.mayVerifyNow()
        || !"HmacSHA256".equals(key.algorithm())
        || !"HMAC-REQUEST/INVENTORY-V1"
            .equals(key.canonicalVersion())
        || !"payments-api/prod".equals(key.audience())) {
    rejectAuthenticationGeneric();
    return;
}

ClientRecord client = clientDirectory.exactLookup(key.clientId());
if (client == null || !client.enabled()) {
    rejectAuthenticationGeneric();
    return;
}

// Trusted secretRef, never derive path from untrusted wire keyId.
SecretKey trustedHmacKey = secretProvider.getTrusted(
        key.secretReference());

byte[] canonical = canonicalizer.inventoryV1(
        req, key); // EXACT 12 lines, raw target/body, no final LF.

if (!hmacVerifier.fullSha256TagMatchesConstantTime(
        trustedHmacKey, canonical, req.signature())) {
    rejectAuthenticationGeneric();
    return;
}

Instant admissionNow = clock.instant();
if (!clockHealth.isHealthy()
        || !freshness.accepts(req.signedTimestamp(), admissionNow)
        || !keyRegistry.stillCurrentAndVerifiable(key)
        || !clientDirectory.stillCurrentAndEnabled(client)) {
    rejectAuthenticationOrUnavailable();
    return;
}

NonceDecision nonce = nonceStore.atomicReserve(
        client.clientId(), key.audience(),
        req.signedNonce(), nonceRetentionTtl);
if (nonce != NonceDecision.INSERTED) {
    rejectReplayOrUnavailable();
    return;
}

Principal principal = identityFactory.fromVerified(key, client);

// Evidence comes from TRUSTED RECORDS after full authentication.
// Separate async telemetry from core replay/authorization decisions.
auditPipeline.enqueueAuthenticatedUsage(
        requestId,
        principal.clientId(),
        key.keyId(),
        key.audience(),
        key.revision(),
        admissionNow);

if (!authorization.canCreatePayment(
        principal, req.actualTenant(), req.actualResource())) {
    rejectForbidden();
    return;
}

businessIdempotency.executeOrReturnExisting(
        principal, req.signedIdempotencyKey(),
        req.actualAction(), req.actualResource(),
        req.rawBodyBytes());
```

**Audit delivery note:** `enqueueAuthenticatedUsage` illustrates **producing events from the trusted verifier boundary**, not an assumption that the event bus never loses messages. Where telemetry is not an admission gate per policy, an outage may leave **inventory incomplete** yet **must never** make the verifier skip HMAC/nonce/authorization. If compliance mandates durable security auditing before acceptance, document a transactional/outbox or fail-closed design in policy. Never use “the inventory event queue is down” as an excuse to auto-grant access or bypass replay checks.

### 13.3 When should `lastAuthenticatedAt` be updated?

Table:

| Processing stage | Should `lastAuthenticatedAt` update? | Why |
| --- | --- | --- |
| `keyId` header parsed | **No** | Untrusted selector only. |
| Key record found in registry | **No** | An attacker may know a valid key ID. |
| Bad HMAC | **No** | Fails to prove secret possession. |
| HMAC passes yet timestamp too old | **No** per this lesson's admission definition | Request did not fully authenticate per policy. |
| HMAC passes yet nonce duplicate | **No** for a new admission | Replays are rejected. |
| HMAC + freshness + atomic nonce + current key/client PASS | **Yes** | Authenticated request admitted. |
| Authorization denies post-admission | **Yes**, yet track `authzDenied` separately | Credential authenticated; resource permissions insufficient. |
| Business commit fails post-admission | **Yes** | Authn passed even though business commit failed. |

All updates must use **server-side timestamps** and verified sources. An attack firing thousands of bad-MAC requests with `keyId=known-client` **must never** make that client appear “continuously active” in inventory.

### 13.4 Never infer workload identity from the HMAC key alone

If 10 pods share a single raw HMAC secret for `cli_checkout_42`, the verifier proves only that **someone knowing the secret** signed; it cannot tell whether pod 03 or pod 07 signed from the HMAC tag alone.

Instance-level inventory requires additional evidence:

- mTLS workload identity (if in the trust model) or service-mesh attestation;
- Signed or access-controlled runtime/deployment inventories;
- Platform-assigned metadata/provenance from ingress, never arbitrary client headers;
- Separate keys per workload if cryptographic per-workload attribution is required;
- Restricted read access to endpoint/location/owner metadata.

Never treat client-sent `X-Instance-Id`, NAT IPs, or `User-Agent` as cryptographic proof of a specific pod. A verified HMAC event evidences **key/client usage**, not automatically **workload instance proof**.

## 14. Multi-client isolation: authentication, replay, quotas, and authorization

An accurate inventory gives visibility across all clients, yet **does not** by itself make a multi-tenant system secure. The online verifier must maintain strict boundaries between each client's credentials and permissions.

### 14.1 One right client, one right key, and one right principal

```text
Request keyId=kid_m42_checkout_v8
  -> trusted key record owner=cli_checkout_42
  -> trusted client directory principal=service:merchant-42-checkout
  -> HMAC verified with secret belonging to that exact key
  -> full freshness and atomic nonce
  -> authentication PASS for that principal
  -> authorize(createPayment, actualTenant=t-99, resource=...)
  -> DENY unless principal has a valid grant
```

If `t-42`'s client self-signs a request targeting `t-99`, the signature may be **valid** because it holds its secret. **HMAC protects the integrity of the signed request; it does not prove the request is authorized.** Inventory tracks `ownerTenantId` for accountability, never to bypass authorization.

### 14.2 Replay scope by client/principal, not user-controlled key

This lesson chooses:

```text
replay domain = (authenticatedClientId, audience, nonce)
```

This means:

- Rotating `cli_checkout_42` v7→v8 and reusing nonce N is blocked within the same namespace.
- Two independent clients in the same tenant, even if they accidentally generate the same nonce, do not block each other when scoped by `clientId`.
- A key presented to the wrong audience is rejected before touching another nonce domain.
- Unverified `X-Client-Id` or query `tenant` cannot alter the nonce namespace.

If key versions of one client map to **multiple principals** during a legacy migration, define replay identity policy explicitly and avoid namespace splits. If using `(principalId, audience, nonce)` instead of `clientId`, codify it in the contract and test across client aliases; never infer from keyId prefixes.

### 14.3 Nonce TTL must cover the freshness window

Example timestamp policy:

```text
serverNow - 300 <= signedEpochSeconds <= serverNow + 30
```

With max ±5s server clock drift and a 20s margin, one illustrative conservative choice:

```text
nonceRetention >= 300 + 30 + 2*5 + 20 = 360 seconds
```

The nonce store must reserve atomically—e.g., Redis `SET key 1 NX EX 360` within the same replay domain. Never split `GET` and `SET`; on Redis timeouts/unknown outcomes, **fail closed**. Never wipe the nonce store on rotation or client inventory rescans. Two regions with independent nonce stores risk duplicate admissions even when inventory shows “one record per client”.

### 14.4 Rate limiting and quotas must not confuse credential with client

Different quotas require different scopes:

| Quota type | Appropriate scope | Notes |
| --- | --- | --- |
| Pre-auth flood protection | Network edge/route/IP fingerprint with bounds and privacy policy | IPs sit behind NAT/proxies and are not reliable principals. |
| Failed HMAC lookups | Ingress/global bounded budget, validated key selector where appropriate | Attackers pick keyIds: avoid locking out a victim just for having its keyId claimed. |
| Authenticated per-client requests | Verified `clientId + audience` | Rotating v7→v8 never resets client quota. |
| Per-key operational load | Verified `keyId` | Useful to spot old-key usage/compromise; never replaces per-client quotas. |
| Resource-sensitive business quota | Principal + actual tenant/action/resource | Requires separate authorization and accounting. |
| Vault/KMS decrypt budget | Workload identity + key service policy | Defends against DoS via floods of bad-MAC requests. |

If quotas key only on `(keyId, requestsPerMinute)`, a client can scale throughput simply by rotating or holding many keys; business quotas must not scale with credential count. Conversely, rate-limiting on raw unverified `keyId` lets attackers **lock out a victim**. Separate pre-auth abuse controls from post-auth verified client quotas.

### 14.5 Idempotency does not replace anti-replay, and inventory does not replace idempotency

One payment intent with two attempts:

```text
Attempt A:
    client=cli_checkout_42, keyId=v7, nonce=N7
    Idempotency-Key=I, body=B

Attempt B after client key rollout:
    client=cli_checkout_42, keyId=v8, nonce=N8 (new)
    Idempotency-Key=I, body=B (same business intent)
```

HMAC and replay can both PASS because N7 ≠ N8. The server needs durable business idempotency keyed by:

```text
(authenticatedClientId, audience, Idempotency-Key)
+ fingerprint(method, rawTarget, contentType, rawBody)
```

**Do not** include `keyId` in idempotency scope when v7/v8 retries represent the same business intent. If a retry times out after commit, look up/reconcile the committed outcome rather than creating a second payment. Inventory counts authenticated attempts; it is **not** a business ledger proving effect counts.

## 15. Operations: dashboards, owner attestation, risk, and incident response

### 15.1 What questions should a dashboard answer?

A useful dashboard groups by registered `clientId`, `ownerTeam`, `audience`, and **key status**:

| Question | Data source | Action |
| --- | --- | --- |
| How many registered clients are ENABLED? | Trusted client directory | Review owner/attestation. |
| Which clients lack a valid owner? | Owner directory + client inventory | Owner remediation; never auto-assign an arbitrary owner. |
| How many keys are ACTIVE past `verifyUntil`? | Credential metadata + server snapshot time | Fix lifecycle/status/retirement policy. |
| Are old VERIFY_ONLY keys past grace? | Key status + rotation audit | Escalate/revoke per approved security policy. |
| Which workloads have not received secret v8? | Authenticated config attestation + fleet inventory | Canary/cutover coordination. |
| Which clients verified v7 after cutover? | Trusted verified usage + cutover record | Distinguish in-flight, batch, or unauthorized unknown usage. |
| Which clients have zero traffic? | Verified usage + watermark + expected schedule | Owner review; never auto-disable. |
| Does a prod credential have staging audience? | Trusted registry + service policy | Block cross-env misuse and fix provisioning. |
| Is there usage after revocation admission cutoff? | Security audit/key revisions + verified events | Incident response; inspect caches/replicas. |
| Which gateways lost telemetry? | Heartbeat/watermark/ingestion health | Never conclude zero usage from blind spots. |

Protect dashboards with **tenant/team RBAC/ABAC**; partner A must never view partner B's keys, volumes, regions, contacts, or expiries. Key IDs are not passwords, yet inventory metadata is operationally sensitive.

### 15.2 Inventory reports require watermarks and confidence

Example report:

```text
ReportId               = inv-payments-prod-2026-12-01
RegistrySnapshotAt     = 2026-12-01T03:00:00Z
RegistryRevision       = 4901
UsageCompleteThrough   = 2026-12-01T02:57:00Z
IngestionRegions       = vn, sg, eu
MissingRegions         = none
ClientDirectoryHealthy = true
KeyRegistryHealthy     = true

REGISTERED_CLIENTS        = 415
ENABLED_CLIENTS           = 387
ACTIVE_KEY_RECORDS        = 462
VERIFIED_CLIENTS_24H      = 340
DORMANT_CANDIDATES        = 17 (owner review required)
UNOWNED_CLIENTS           = 3  (high)
EXPIRING_KEYS_14D         = 11 (review)
UNKNOWN_WORKLOAD_ROLLOUT = 5  (needs attestation)
```

**All figures are hypothetical**, not live system statistics. Reports must state **scope** (audience, time window, regions, sources) and **completeness** of event ingestion; never claim 340/387 clients are “currently active” if many clients run monthly jobs.

### 15.3 Periodic owner attestation

An inventory cycle should ask each owner at least three questions:

1. Does this client still serve a valid business purpose? Who is accountable and reachable for incidents?
2. Are credentials scoped to the right audience, environment, privileges, and expiry? Are any workloads/partners missing from inventory?
3. Which workloads actually sign requests, what is the current config revision, and what is the rotation/retirement plan?

Attestations need actor/approval, date, evidence, exception deadlines, and audit events. Never assume approval from silence; enforce escalations or temporary restrictions per policy. Before revoking a low-traffic client, review criticality, next expected use, DR plans, and replacement credential availability.

### 15.4 Event-driven inventory alongside periodic scans

Valuable events to record:

```text
ClientRegistered
ClientEnabled / ClientSuspended / ClientDecommissioned
CredentialStaged
CredentialActivated
CredentialVerifyOnly
CredentialRevoked
CredentialExpiredDerived
CredentialOwnerAttested
WorkloadRegistered / WorkloadRetired
WorkloadConfigGenerationAttested
HmacAuthenticationAdmitted
HmacAuthenticationRejectedAggregated
AuthorizationDeniedAggregated
CredentialMappingIntegrityAlert
```

Management-plane events need `eventId`, actor, previous/new revision, trusted timestamp, and causal correlation. **Never** embed raw secrets in event payloads. Events may arrive out of order and at least once; consumers must deduplicate idempotently and reconcile against authoritative snapshots, never overwriting `REVOKED` with `ACTIVE` due to a delayed message.

### 15.5 Incident response when inventory detects anomalies

Suppose a report shows `kid_m42_checkout_v7` HMAC-verified after revocation time.

1. Check event source, `eventAt`, `ingestedAt`, and watermark; rule out false positives where a delayed event was **admitted before** revocation.
2. Inspect authoritative key status/revision at decision time, proxy/gateway, client status, and which region admitted it.
3. Check whether replay stores, clocks, or key caches were stale or failed open; if the secret leaked, the attacker can sign fresh requests.
4. Halt admission for the revoked key, invalidate caches, and quarantine gateways unable to prove revocation freshness.
5. Investigate business effects and authorization outcomes — a **MAC pass** never proves valid permissions, and an HTTP 500 never proves nothing committed.
6. Locate workloads/owners still holding S7; deliver a **fresh S8 with a new keyId** over a secure channel if needed; never reuse secrets.
7. Record the incident timeline, trusted audit snapshots, revisions, and event correlations without exporting plaintext secrets.
8. Update reconciler rules, integration tests, and owner attestations; check aliases and sibling keys of the same client.

**Never** use an inventory finding to automatically restore `VERIFY_ONLY` on a revoked key. Once a key leaks, there is no “completely safe” grace window: an attacker holding the secret can sign fresh timestamps and nonces.

## 16. Multi-client inventory test matrix

Test across four layers: **(a) metadata/ownership**, **(b) trusted event provenance**, **(c) reconciliation/rollout**, and **(d) HTTP HMAC/replay/authorization**. For each case, assert **findings**, **authenticated principal state**, **nonce reservation**, **business side effects**, and **audits** in context, not just SQL row counts.

| Case | Scenario | Expected result |
| --- | --- | --- |
| I01 | Two clients with distinct `clientId`s under the same tenant. | Inventory counts two logical clients; never merges by tenant. |
| I02 | One client holds v7/v8 keys simultaneously during rotation. | One client, two credential records, unique key IDs. |
| I03 | One client runs 30 pods sharing a key. | One client, one key, 30 instances per deployment source. |
| I04 | Two keys share the same keyId across different owners on import. | Unique constraint/reconciler flags CRITICAL; ambiguous identity rejected. |
| I05 | Key record lacks a valid client owner. | `KEY_WITHOUT_CLIENT` + integrity alert; never invents an implicit client. |
| I06 | Client owner team empty or contact no longer exists. | Owner remediation/attestation; never assigns an arbitrary owner. |
| I07 | Revoked key ID reissued to a new client. | Never-reuse/tombstone policy prevents identity confusion. |
| I08 | Clients A and B provisioned with the same raw secret S. | Provisioning check flags impersonation risk; rotate/reissue. |
| I09 | Client A sends B's `X-HMAC-Key-Id` with forged MAC. | Zero authenticated usage recorded for B. |
| I10 | Client B knows its valid secret yet calls A's tenant without grant. | Authn passes, authz denies; inventory never counts business success. |
| I11 | Request has valid key ID yet bad timestamp. | Does not increment `lastAuthenticatedAt` admitted count. |
| I12 | Request has valid MAC yet already-reserved nonce. | Rejects replay; never records a new admission. |
| I13 | Valid MAC, timestamp/nonce/current key pass, authz denies. | Records authenticated usage + separate `authzDenied`. |
| I14 | HMAC passes yet client disabled by re-check. | Never emits accepted authenticated principal/event. |
| I15 | Key ACTIVE yet past `verifyUntil`. | Online rejects; report flags INELIGIBLE. |
| I16 | Key STAGED even though raw secret was provisioned. | Does not verify; never counts credential as active usage. |
| I17 | Key VERIFY_ONLY has valid in-flight request inside grace. | Admissible per policy; flags migration status per cutover evidence. |
| I18 | Key REVOKED; client signs timestamp earlier than `revokedAt`. | Rejects regardless of timestamp. |
| I19 | Verified usage event has keyId matching yet clientId violates trusted binding. | CRITICAL mapping conflict; never auto-mutates registry from event. |
| I20 | Duplicate event ingested due to at-least-once delivery. | Deduplicates by `eventId`; never double-counts verified usage. |
| I21 | Late event arrives with `eventAt` pre-revoke yet `ingestedAt` post-revoke. | Separates event time vs. processing time; avoids false post-revoke alert. |
| I22 | Region B loses telemetry while still serving valid requests. | Usage watermark reports incomplete; never marks whole region dormant. |
| I23 | `usageCompleteThrough` is after `snapshotAt`. | Rejects snapshot/watermark inconsistency. |
| I24 | Attacker sends millions of fake raw key IDs. | Never creates clients, never inflates adoption metrics/labels. |
| I25 | Partner sends `X-Client-Id=cli_admin` with HMAC key from another client. | Never uses claim as principal/owner; rejected per policy. |
| I26 | Duplicate `X-HMAC-Key-Id` headers with differing case. | Ingress rejects before exact registry lookup. |
| I27 | Key ID contains Unicode confusables/CRLF/trailing whitespace. | Syntax reject; never normalizes into another valid key. |
| I28 | Staging client key attempts to authenticate in production. | Audience metadata mismatch; zero prod verified usage. |
| I29 | Workload configured with `approvedPrimaryKeyId` belonging to another client. | `WORKLOAD_WRONG_KEY_OWNER` finding; never grants access. |
| I30 | Workload `ACTIVE` yet missing client record. | `WORKLOAD_WITHOUT_CLIENT` finding; escalates. |
| I31 | Monthly batch workload has zero HTTP activity for 20 days. | Never auto-marks dormant/revoked; checks `nextExpectedUseAt`. |
| I32 | DR standby has never sent production business traffic. | Retained in inventory/attestation; never inferred as orphan. |
| I33 | 24/7 API has zero verified traffic for 4 hours with complete telemetry. | Incident/availability finding per workload schedule. |
| I34 | HMAC-verified v8 appears while client config attestation still reports v7. | Investigates provenance/config drift; never auto-overwrites. |
| I35 | Stale config generation 128 arrives after 129. | Control plane never silently downgrades primary key. |
| I36 | Canary client v8 not yet provisioned to server region B. | Readiness fails, pauses rollout; never tries v7 instead of v8. |
| I37 | Client A verifies v7 after cutover; batch B un-upgraded. | Flags old-key cohort; never blindly revokes if uncompromised. |
| I38 | v7 compromised during overlap while partner is offline. | Emergency revoke per policy; prioritizes security over grace. |
| I39 | KMS KEK rewrapped while raw HMAC secret S7 leaked. | Not treated as signing-key rotation; revoke/reissue. |
| I40 | Client v7→v8 retries payment with same intent ID and body. | New authn attempts; business result deduplicated across key versions. |
| I41 | Idempotency store uses `keyId` as namespace. | Test catches duplicate effects across v7/v8; fix domain. |
| I42 | Client retry generates fresh nonce AND new `Idempotency-Key`. | Test flags business duplicate risk; never treats nonce as idempotency. |
| I43 | Two clients in same tenant collide on random nonce. | Client+audience scope isolates; no false replay if policy permits. |
| I44 | Same client uses same nonce on v7 and v8. | Shared replay store rejects duplicate across key versions. |
| I45 | Redis nonce store times out / unknown result. | Fails closed; never emits authenticated usage admission. |
| I46 | Independent regional Redis stores both reserve same nonce. | Integration catches double admission; requires consistency. |
| I47 | Nonce TTL < freshness acceptance lifetime. | Test catches replay gap prior to rollout/revocation. |
| I48 | Gateway decodes `%2F` to slash before backend verifier. | Canonical mismatch/reject; never tries multiple URI variants. |
| I49 | Proxy merges two signed `Content-Type` headers. | Rejects ambiguous framing/headers; no first/last-wins. |
| I50 | Client re-serializes JSON body after HMAC signing. | Digest mismatch; authenticated usage never recorded. |
| I51 | HTTP/2 `:path` translates raw target incorrectly on another ingress. | Integration test catches byte mismatch; fix trust boundary. |
| I52 | Gateway accepts `X-Verified-Principal` from Internet. | Strip/overwrite; never inject principal from untrusted headers. |
| I53 | Usage event producer holds permission to insert client registry rows. | IAM test flags over-privileged role; separate data/control planes. |
| I54 | Inventory export leaks raw secret or Base64 secret. | Security test/scan blocks; rotate if leaked. |
| I55 | Dashboard lets partner A see partner B's keys/owners/usage. | RBAC/ABAC denies cross-tenant inventory disclosure. |
| I56 | Untrusted key ID used as unbounded metric label. | Cardinality DoS test; bucket/redact/rate-limit. |
| I57 | `KeyRecord` missing key revision; cache stays ACTIVE post-revoke. | Integrity/revocation SLO finding; online fails closed. |
| I58 | Restoring old backup turns REVOKED back into ACTIVE. | Reconcile authoritative revoke log before opening traffic. |
| I59 | Metadata owner reassigned A→B while A still retains secret. | Reject owner mutation; revoke/reissue material and audit. |
| I60 | `SecretRef` points to missing Vault record. | Fails closed online, alerts inventory; never uses default key. |
| I61 | KMS outage stops reports from loading client usage. | Online authentication not bypassed; telemetry gap explicitly flagged. |
| I62 | Client DECOMMISSIONED while active key still exists. | Finding flags approved lifecycle cleanup; online client status denies. |
| I63 | Client enabled yet has no declared workload. | Owner review; never auto-delete solely from missing row. |
| I64 | Authenticated request arrives from region outside expected deployment. | Investigate potential key copying/compromised workload; do not assume attacker. |
| I65 | Raw IP/`User-Agent` used to identify signing pod. | Test blocks unsupported attribution; require workload attestation/per-workload keys. |
| I66 | Report combines 03:00 registry with 02:00 usage watermark. | Flags window/incompleteness; never reports zero usage as fact. |
| I67 | `AUTHZ_DENIED` post-authn counted as authn failure. | Metric contract test separates authentication vs. authorization. |
| I68 | Business HTTP 500 after DB commit; client retries. | Inventory records authn event; separate idempotency/reconciliation prevents double effect. |
| I69 | Reconciler auto-revokes “idle” clients when telemetry is down. | Test blocks destructive automation; requires approval. |
| I70 | Golden vectors Java/Go/Node for INVENTORY-V1 with test secret. | 12 canonical lines, body hash, full MAC, and key owner match consistently. |
| I71 | Revoked audit event arrives after activated event despite earlier emission. | Consumer deduplicates/orders by revision; never revives key. |
| I72 | Key material shared between unrelated clients via local backup. | Incident inventory scopes all owners and rotates. |
| I73 | Valid HMAC v8 yet client disabled mid-body stream. | Verify-time re-check denies admission after disable. |
| I74 | Workload owner attests S7 deleted while DR image still holds S7. | Inventory cross-checks artifacts; clean up before retirement. |
| I75 | Onboarding client has STAGED key with zero verified usage. | Normal pending state; never mislabeled dormant or orphan. |

### 16.1 Golden vectors must verify both identity and request bytes

A helpful fixture:

```text
Registry:
  clientId = cli_checkout_42
  principalId = service:merchant-42-checkout
  ownerTenant = t-42
  keyId = kid_m42_checkout_v8
  algorithm = HmacSHA256
  canonicalVersion = HMAC-REQUEST/INVENTORY-V1
  audience = payments-api/prod
  keyStatus = ACTIVE
  secret = exact_test_only_32_random_bytes

Request:
  method = POST
  rawTarget = /v1/tenants/t-42/payments?mode=instant
  contentType = application/json
  idempotencyKey = m42-payment-00017
  timestamp = 1796083200
  nonce = 7d46b2dd65d618a32ba74de99da88d80
  body = exact_UTF8_JSON_bytes_without_final_LF

Crypto:
  canonical = exactly_12_UTF8_LF_lines_no_final_LF
  digest = lowercase_hex_SHA256(body)
  expectedTag = HMAC_SHA256(testSecret, canonical)
  signature = standard_padded_base64(expectedTag)

Expected:
  clientSelector = trusted keyId lookup
  authenticatedClient = cli_checkout_42 after MAC/time/nonce
  authenticatedUsage = one event, deduplicated
  authorizedResource = evaluated independently
```

`exact_test_only...` is a fixture description, **not a precomputed numeric vector**. A real test suite stores concrete SHA-256/MAC/encoded signatures computed **independently** of the SDK/verifier under test. Never share one canonical builder function across client and server and assume matching proves interoperability.

### 16.2 Property-based and failure-injection tests

Key properties:

```text
For every unverified input:
    NO trusted "client active" usage event is produced.

For every accepted event:
    source is a trusted verifier,
    clientId maps to exactly one credential owner,
    keyId is the exact verified selector,
    audience is server-pinned,
    MAC/freshness/nonce/current key state PASSED.

For every registry inconsistency:
    online verifier FAILS CLOSED;
    reconciler emits a non-destructive finding.

For every usage pipeline outage:
    report indicates incomplete watermark/coverage;
    lack of events is NOT proof of dormancy.

For every HMAC-valid but unauthorized request:
    authenticated usage may be recorded;
    no business resource mutation occurs.

For every v7/v8 retry of same intent:
    keyId/nonce may differ;
    clientId + idempotencyKey remains same business domain.
```

To test timing/replay/rotation, use `Clock.fixed`, a real Redis instance or equivalent test container, injected faults, and multiple concurrent senders. Assert final **business effect counts**, not just response statuses.

## 17. Case study: a system has 600 credentials yet nobody knows how many clients remain

A company runs a multi-partner HMAC API. The database holds **600 key rows**, and the dashboard reports “600 active clients”. However:

- Logical partner `cli_checkout_42` has three key versions: v6 revoked, v7 VERIFY_ONLY, and v8 ACTIVE.
- Batch service `cli_reconcile_42` runs every 45 days and had no requests in the past 30 days.
- Clients `cli_partner_10` and `cli_partner_11` were issued the same shared secret during a legacy onboarding.
- One partner terminated its contract yet its key stays ACTIVE because no owner contact exists.
- The gateway logs `X-HMAC-Key-Id` **before** verification; an attacker sends tens of thousands of forged requests using a major partner's key ID.
- Region B lost telemetry connectivity for 6 hours; event-log reports mark hundreds of clients as having zero traffic.
- Client A still keeps secret S7 on a DR standby image, while rollout records list only running pods.
- A security admin revoked key v7, yet gateway B's cache stayed ACTIVE and accepted a request signed with S7.
- The backend trusts `X-Verified-Client` from Internet callers; a request validly signed for tenant `t-42` routes to tenant `t-99` without checking grants.
- Retries across v7/v8 key rotation namespace idempotency by `(keyId, idempotencyKey)`, creating duplicate payment intents.

### 17.1 Accurately diagnosing the counts

**600 key rows does not mean 600 clients.** To answer registered client count, run `COUNT(DISTINCT registered_clients.client_id)` against the authoritative directory, then map keys by `client_id`. To answer “currently active”, define an observation window and verified admission evidence with complete watermarks/coverage.

A REVOKED v6 key does not count as a verifiable credential; VERIFY_ONLY v7 serves only a deadline-bounded grace window; ACTIVE v8 may be provisioned without any live workload signing yet. Inventory must represent each state accurately.

### 17.2 Mistakes and fixes

| Mistake | Why it is wrong | Fix |
| --- | --- | --- |
| Counting key IDs as client count | 1 client holds multiple key versions | Count clients from registered directory; join credentials 1:N. |
| Counting raw keyId claims as active clients | Attackers knowing key IDs can fake traffic | Use only full HMAC-authenticated usage events. |
| Zero traffic in 30 days → revoke | Batch/DR expected schedules are longer | Owner attestation + schedule + telemetry watermark. |
| Two clients share raw secret | Cannot distinguish cryptographic signer | Issue independent secrets, revoke/reissue, audit provisioning. |
| Key active yet owner gone | Nobody accountable for rotation/incidents | Escalate/controlled decommission per policy. |
| Region B lost telemetry → mark inactive | Missing data is not zero activity | Health/watermark checks; mark report INCOMPLETE. |
| Gateway still caches ACTIVE post-revoke | Breaks revocation SLO/consistency | Authoritative re-check, invalidation, fail-closed. |
| Trust `X-Verified-Client` from Internet | Identity spoofing | Strip/overwrite, protected context, and backend authz. |
| Owner tenant == resource tenant → allow | Ownership is not a grant | Authorize principal/action/actual resource. |
| Idempotency scope includes `keyId` | Cross-rotation retry creates two intents | Scope by authenticated client, audience, and intent key. |

### 17.3 Actionable remediation plan

**Phase 1 — Contain and preserve evidence:**

1. Pause destructive inventory automation and verify authoritative data sources.
2. Snapshot watermarks per region, explicitly marking the 6-hour telemetry gap in B.
3. Preserve client/key mappings, status-change audits, and event IDs **without exporting raw secrets**.
4. Audit the v7 cache-revocation gap and business effects, treating post-cutoff acceptances as a security incident.
5. Where shared secrets across clients are discovered, rotate/revoke affected keys and restrict traffic per incident policy.

**Phase 2 — Restore the data model and attribution:**

1. Build/validate unique client registry IDs, principal/ownerTenant/ownerTeam/contacts.
2. Lock immutable `keyId→clientId/secretRef/algorithm/version/audience`; retain historical tombstones.
3. Inventory workloads across APIs, batches, DR, serverless, and external partners; collect trusted attestations.
4. Emit `AuthenticationAdmitted` only after HMAC/clock/nonce/key-client-current pass; deduplicate event IDs.
5. Add watermarks/ingress coverage and owner-scoped reporting RBAC.

**Phase 3 — Governed operations:**

1. Review unowned clients, scheduled dormant workloads, overdue VERIFY_ONLY keys, and audience mismatches.
2. Roll out new keys server-first with per-client canaries; never share secrets or scan keys on MAC failure.
3. Test replay scoping across key versions and durable idempotency by client ID.
4. Enforce authorization on the actual resource after HMAC; strip forged internal headers at gateways.
5. Run periodic reconciliation and owner attestations, auditing findings, approvals, and deadlines.

### 17.4 Target outcome

After remediation, the organization can state:

```text
"Within audience payments-api/prod, as of snapshot S,
there are N registered logical clients managed by identified owners;
each client has key records with exact ownership/metadata;
all critical instances/workloads hold deployment attestations
or approved exceptions;
usage is verified through watermark W across all ingress regions;
clients without traffic are classified by schedule rather than
inferred as 'orphans' from empty logs;
revoked/expired keys are rejected; and every finding has an
owner, severity, deadline, and evidence."
```

That is a **scoped, evidence-backed inventory conclusion**, unlike “the database has 600 keys, so there are 600 clients”.

## 18. Practice exercises and summary

### Exercise 1 — Classify an inventory

Given snapshot `2026-12-01T03:00:00Z`:

| Client | Key | Status | Workload | Verified usage | Owner |
| --- | --- | --- | --- | --- | --- |
| `cli_checkout_42` | v8 | ACTIVE | Online API every minute | 2 minutes ago | Yes |
| `cli_checkout_42` | v7 | VERIFY_ONLY | No remaining declared workload | 2 days ago | Yes |
| `cli_reconcile_42` | v3 | ACTIVE | Batch every 45 days | 20 days ago | Yes |
| `cli_partner_99` | v2 | ACTIVE | External connector | No events for 60 days | Unconfirmed |
| `cli_dr_77` | v1 | ACTIVE | DR standby | Zero business usage | Yes |

Answer:

1. How many **registered logical clients** and how many **credential rows** exist?
2. Can `cli_reconcile_42` be concluded inactive?
3. Which client urgently needs owner attestation?
4. Must key v7 VERIFY_ONLY be revoked immediately, or should deadline/in-flight/revocation policy be checked?
5. What evidence shows `cli_dr_77` remains a valid workload despite zero authenticated business requests?
6. If region A's event pipeline drops for 3 hours, how must the report status change?

**Hint:** There are four registered clients and five credential rows in the table. Do not declare a 45-day batch dormant after 20 days without traffic. The unconfirmed partner needs escalation. v7 retirement checks approved grace; DR standby relies on attestation and appropriate health probes. Region A's gap requires marking the report **INCOMPLETE**.

### Exercise 2 — Write tests for the reconciler

Construct `ClientInventoryModelV1.InventorySnapshot` from test fixtures with:

```text
clients:
    C1 = ENABLED, valid owner
    C2 = SUSPENDED, valid owner
    C3 = ENABLED, ownerTeam=""

keys:
    K1 -> C1, ACTIVE, verifyUntil far in future
    K2 -> C2, ACTIVE, verifyUntil far in future
    K3 -> missing client C9, ACTIVE

workloads:
    W1 -> C1, approved K1
    W2 -> C2, approved K1   // WRONG KEY OWNER

verifiedUsage:
    U1 -> C1, K1, audience=payments-api/prod
    U2 -> C2, K1, audience=payments-api/prod  // MAPPING CONFLICT
```

Expected findings:

```text
CLIENT_WITHOUT_OWNER (C3)
DISABLED_CLIENT_ACTIVE_KEY (C2/K2)
KEY_WITHOUT_CLIENT (C9/K3)
WORKLOAD_WRONG_KEY_OWNER (C2/W2/K1)
VERIFIED_USAGE_MAPPING_CONFLICT (C2/K1)
NO_DECLARED_WORKLOAD (C3)
```

Try another snapshot with `usageCompleteThrough` lagging 24 hours. `NO_VERIFIED_USAGE_IN_WINDOW` must not be used to conclude client activity during missing telemetry; `USAGE_PIPELINE_STALE` must indicate “data incomplete”.

### Exercise 3 — Assert security boundaries

An HTTP request claims client A's key ID and client B's `X-Client-Id`. Write assertions:

```text
assert rawKeyIdClaim != authenticatedIdentity
assert keyRegistry.exactLookup(keyId).clientId == trustedOwner
assert HMAC_INVALID => NO_AUTHENTICATED_USAGE
assert KEY_REVOKED => NO_AUTHENTICATED_USAGE
assert CLIENT_DISABLED => NO_AUTHENTICATED_USAGE
assert REPLAY_NONCE => NO_NEW_AUTHENTICATED_USAGE
assert HMAC_VALID_AND_REPLAY_OK => VERIFIED_USAGE_FOR_TRUSTED_OWNER
assert AUTHORIZATION_DENIED => NO_BUSINESS_SIDE_EFFECT
assert UNKNOWN_KEY_ID => NO_IMPLICIT_CLIENT_CREATED
```

Explain why an `HMAC_VALID_AND_REPLAY_OK` event still does not identify **which specific pod/device** signed if multiple instances share one raw secret.

### Self-check questions

1. Why is `COUNT(DISTINCT keyId)` not the registered client count?
2. How does a logical client differ from a deployment instance and an IAM principal?
3. Why does a client's owner tenant not automatically grant permissions on a resource tenant?
4. Can an unverified key ID prove a client is active?
5. What is a trusted `AuthenticationAdmitted` event and at which step should it be emitted?
6. Why do raw `User-Agent`/IP headers not prove which pod signed?
7. Why does one client hold multiple keys during rotation while one key should never change owners?
8. What inventory and attribution risks arise when two clients share a raw secret?
9. How do you separate key inventory, workload inventory, and verified usage?
10. What misinterpretations do `UsageCompleteThrough` and `snapshotAt` prevent?
11. When an event pipeline goes down, may clients with zero events be auto-revoked?
12. Why do monthly crons and DR standbys need separate expected schedules/attestations?
13. Does `keyStatus=ACTIVE` guarantee a workload is actively using the key?
14. May an ACTIVE key past `verifyUntil` verify requests?
15. When a client is DISABLED while its key stays ACTIVE, what must the verifier do?
16. Why does `secretRef` come from the trusted registry rather than an HTTP selector?
17. In INVENTORY-V1, which fields are signed into the canonical request?
18. Why does the signature text itself never appear in the canonical string?
19. Why should you never try multiple clients' secrets on a MAC mismatch?
20. Why is `(clientId,audience,nonce)` a sound replay scope across rotation?
21. Why must nonce TTL never be derived from key metadata cache TTL?
22. Should idempotency scope use `keyId` or `clientId` when one client has v7/v8?
23. How do you distinguish authenticated usage, authorization denial, and business commit?
24. What evidence should owner attestation require beyond traffic logs?
25. Give an example of metric-label cardinality DoS using raw key IDs.
26. What risks arise if partner A can view partner B's inventory?
27. Why can an out-of-order event bus resurrect a revoked key if consumers are flawed?
28. In an inventory report, what data proves full coverage across all regions?
29. What bug does a gateway rewriting `%2F` to `/` cause for HMAC raw targets?
30. How should a `VERIFIED_USAGE_MAPPING_CONFLICT` finding be handled without silently mutating mappings?

**Key takeaway:** **Client inventory** in a **multi-client HMAC request authentication** system must manage **logical clients, trusted credential ownership, workloads, config generations, and verified usage evidence** as separate entities. **A Key ID on HTTP is merely an untrusted selector**, usable neither as identity nor active-client telemetry before **full HMAC + freshness + nonce + current key/client** pass. A valuable inventory needs **owners, audiences, statuses/expiries/revisions, workload schedules, evidence provenance, snapshots/watermarks/coverage, and an audited reconciliation process**. It helps detect orphan/stale/compromised keys, coordinate cohort rollouts, and revoke the exact target, yet **never replaces the online verifier, replay guard, idempotency, or authorization on actual resources**. When telemetry is missing, report **INCOMPLETE** rather than declaring a client dead; when secrets leak or keys are revoked, keep admission **fail-closed**, never trading security for availability via default keys, fallback scanning, or reviving old credentials.

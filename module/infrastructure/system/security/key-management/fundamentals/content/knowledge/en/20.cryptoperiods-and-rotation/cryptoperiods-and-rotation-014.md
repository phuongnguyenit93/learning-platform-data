# Pre-Production Rotation Testing — Verifying Safe Cryptographic Key Rotation

In the **Cryptoperiods and Rotation** chapter of **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, **pre-production rotation testing** is the discipline of proving with repeatable evidence that a system **shifts new cryptographic operations onto new keys or key versions** without breaking historical data reads, accidentally widening permissions, reusing nonces, violating cryptoperiods, or lacking incident recovery paths.

This goes far beyond "calling `RotateKey` returns success." A rotation can pass cleanly inside **KMS/HSM** yet fail across **applications, ciphertext metadata, caches, signers/verifiers, backups, DR regions, or access controls**. Because encryption and signatures are high-sensitivity paths, compatibility bugs trigger outages while security bugs leave old keys minting new data or expose cross-tenant decryption.

**Core principle:** rotation testing must simultaneously prove **safety** (*forbidden operations fail, no wrong key/nonce misuse, no integrity loss*), **liveness/availability** (*valid operations continue or fail closed safely*), **recoverability** (*historical data and trust restore accurately*), and **auditability** (*clear evidence for approvals, forensics, and operations*).

This lesson focuses on **pre-production testing methodology**, complementing lessons on key generation and time/usage triggers. It ties together **symmetric/asymmetric cryptography, digital signatures, KMS/HSMs, envelope encryption, IAM, auditing**, and the entire key lifecycle from creation, distribution, storage, and usage through revocation and destruction.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **functional rotation tests**, **cryptographic safety tests**, **authorization tests**, and **operational/DR recovery tests**.
2. Build **test plans grounded in cryptoperiods and lifecycles**, not single rotate commands.
3. Design **test fixtures** covering pre- and post-rotation ciphertexts/signatures, real key IDs, AAD, tenants, versions, and backups.
4. Verify **old data decrypt / new data encrypt**, **old signature verify / new signature sign**, **HMAC overlap**, **KEK rewrap**, and **DEK re-encrypt** accurately.
5. Validate **KMS/HSM IAM, key-state semantics, alias/version mappings, grants, audits, and non-exportability**.
6. Inject **stale caches, concurrency races, retries, partial cutovers, isolated regions, nonce reuse, rollbacks, and data/key dependencies**.
7. Separate **traffic-routing rollback** from **cryptographic state reversal**; recognize when you must **roll forward** instead of reverting to old keys.
8. Define **Go/No-Go gates**, canary guardrails, production blockers, and test evidence bundles.
9. Read a **Java 17** dual-layer AES-GCM test harness demonstrating KEK rotation, DEK rewrap, tamper detection, and fail-closed KMS outages.
10. Draft acceptance checklists and DR runbooks without leaking raw secrets into logs or fixtures.

## 2. Why Rotation Easily Passes Naive Tests Yet Fails Dangerously

A superficial test often runs:

```text
1. Create key-v2.
2. Switch "current" alias to key-v2.
3. Encrypt a test string.
4. Decrypt it cleanly.
=> Conclude "rotation works."
```

That misses critical failure modes:

- **Old workers keep using key-v1** due to stale caches or configs.
- **Historical ciphertexts fail decryption** because key-v1 was disabled/deleted or lost encryption context.
- **Another region lacks the new policy** and continues wrapping new DEKs under key-v1.
- **JWT verifiers lack public key-v2**, rejecting valid new tokens.
- **Over-broad KMS grants** let tenant A's service decrypt tenant B's ciphertexts.
- **Immutable backups still rely on key-v1**, even after active rows rewrapped.
- **KEK rewrapping alters data AAD**, breaking GCM tag checks.
- **Usage-budget rotations** move aliases without blocking direct `Encrypt` calls against key-v1.
- **Restoring older snapshots** re-issues spent nonces under the same AES-GCM DEK.

Thus the **unit of testing** is a **system-wide state transition**, not a single API call.

### 2.1. Four Mandatory Verification Properties

| Property | Question to answer | Typical evidence |
| --- | --- | --- |
| **Safety** | Past cutoff, do any new `Encrypt/Sign/Wrap` calls hit old keys? Any nonce/key misuse? | Audits by actual key ID, deny tests, nonce-ledger assertions. |
| **Correctness** | Do pre- and post-rotation records/signatures read and verify cleanly? | Positive/negative fixtures, AAD/tags, public trust validation. |
| **Recoverability** | If primary drops or old backups restore, do policies hold cleanly? | Isolated restore drills, historical key dependency checks. |
| **Auditability** | Can we prove who approved, which keys rotated, and which tests passed? | Change IDs, test runs, policy revisions, KMS operation IDs, outcomes. |

**Never trade away safety for availability:** when keys leak or pass hard cryptographic limits, the system may need to **fail closed** rather than reverting temporarily to an unsafe key.

## 3. Scope Test Plans Around Key Type and Operation

Rotation tests for **DEKs**, **KEKs**, **signing keys**, and **HMAC secrets** cannot share identical expected outcomes.

| Key type | New operation migrating | Historical capability preserved | Critical checks |
| --- | --- | --- | --- |
| **AES-GCM DEK** | `Encrypt` under new DEK, fresh nonce domain. | `Decrypt` old ciphertexts per retention. | GCM tags/AAD, exact key IDs, zero nonce reuse, non-reset usage counters. |
| **KEK / KMS wrapping key** | `Wrap/GenerateDataKey` under new KEK. | `Unwrap/Decrypt` old wrapped DEKs. | Rewrap leaves payload invariant if designed; exact KEK refs, IAM. |
| **RSA/ECDSA/Ed25519 private signing key** | `Sign` with new private key. | `Verify` with historical public key/certificate. | Publish-before-use, verifier caches, issuer, `kid`/algorithm allowlists. |
| **HMAC secret** | Sender MACs with new secret. | Receiver verifies old secret across bounded overlap. | Anti-replay, MAC framing, dual-verify window, non-infinite old acceptance. |
| **RSA-OAEP/KEM recipient key** | Encrypt/encapsulate to new public key. | Decrypt/decapsulate old ciphertexts per policy. | Recipient public-key trust, key references, KDF/AEAD context. |
| **Root/CA key** | Issue certificates/manifests per ceremony. | Trust chains and historical checks. | Dual control, HSM ceremonies, trust-anchor rollouts, cert status. |

**KMS automatic rotation** can rotate **backing cryptographic material** beneath a single logical key ID while decoding historical blobs transparently. **Application-level key ID/alias swaps** behave differently: if ciphertexts omit exact key versions or providers lack automatic history tracking, readers may lose historical decryption paths. Test plans must match **exact provider and key semantics** rather than assuming uniform `RotateKey`, `ReEncrypt`, `DisableKey`, and `DeleteKey` behavior.

## 4. Reference Test Architecture

Consider an invoicing service using **envelope encryption**:

- **Writer** creates invoices using **AES-GCM DEKs** for payloads.
- **KEKs** live inside **KMS/HSM**; wrapped DEKs persist alongside ciphertexts.
- **Reader** authorizes tenant/object, unwraps the right DEK, and verifies tags/AAD.
- **Key registry** tracks real key IDs, versions, states, owners, protection cryptoperiods, policies, and dependencies.
- **Rotation controller** provisions new keys, orchestrates cutover, and confirms old-key quiescence.
- **Audit/monitoring** captures events containing zero raw secrets.
- **Backup/DR** preserves ciphertexts and historical key access across retention.

```mermaid
flowchart LR
    C["Caller"] --> W["Authorized Writer/Reader"]
    W --> G["Key policy & usage gate"]
    G --> R["Trusted key registry / revision"]
    W --> K["KMS/HSM old/new keys"]
    W --> S["Object store: envelope + ciphertext"]
    R --> O["Rotation controller"]
    O --> K
    O --> G
    K --> A["Audit + provider logs"]
    W --> A
    S --> B["Backup / replica"]
    R --> B
```

**"Pass" means every participating component aligns on exact old/new key IDs, permissions, and metadata.** An alias switch alone never proves workloads cut over.

### 4.1. Trust Boundary Assumptions

Cover threat scenarios where:

- Attackers read/write object storage without KMS permissions.
- Attackers inject forged envelope metadata into API requests.
- A compromised workload holds narrow KMS privileges.
- A region becomes partitioned from key registries or KMS.
- Operators misconfigure IAM grants or mistype key IDs.
- Snapshots roll back stale key states or nonce ledgers.

**Never grant staging broader raw-KEK export privileges than production and conclude production is safe.** Likewise, low staging traffic masks concurrency failures; run dedicated concurrency and load tests.

## 5. Preparing Environments and Evidence Before Testing

### 5.1. How Must Staging Mirror Production?

You need not copy production customer data, yet staging must mirror **all security mechanisms affecting rotation**:

| Dimension | Staging / pre-prod requirement |
| --- | --- |
| **KMS/HSM capabilities** | Same key types, ciphers, APIs, critical key-state semantics, or explicit delta profile. |
| **Key policies/IAM** | Same principal models, grants, denials, tenant/resource scopes; test both direct and gateway paths. |
| **Envelope format** | Same schema, canonical AAD, key version refs, nonce/tag layouts, serialization. |
| **Writer/reader code** | Real encrypt/decrypt paths; never test controllers against mocks alone. |
| **Versioning/caches** | Same cache TTLs, rollout mechanics, signer/JWKS refreshes, service discovery. |
| **Replication** | Realistic multi-zone/region layout or accurate partition/lag simulation. |
| **Auditing** | Captures correlation IDs, key IDs, policy revisions, provider results, deny events. |
| **DR** | Separate backup snapshots and isolated restores independent of live primary. |

Never extrapolate **HSM hardware behavior** or real IAM constraints from mocks alone. Conversely, organize a sensible **test pyramid** so unit tests run fast while integration/DR suites test real boundaries.

### 5.2. Test Fixtures Must Contain Zero Production Secrets

Generate dedicated artifacts:

- **Test-only DEKs/KEKs** created via CSPRNG or test KMS tenants.
- Synthetic payloads matching structural variety (UTF-8, binary, large files, multiple tenants).
- Ciphertexts and wrapped DEKs carrying **real test key refs** and **AAD**.
- Test signatures (JWTs/manifests) generated by test private keys.
- Clean backup snapshots with isolated metadata, never mixing prod and staging.
- Test identities exercising scoped roles and **deny** paths.

**Never copy private keys, KEKs, HMAC secrets, or real customer records into test fixtures "for realism."** Approved special validations follow separate governance; this lesson assumes strictly non-production keys and synthetic data.

### 5.3. Identifiers to Pin per Test Run

Record:

```text
testRunId
changeId / rotationJobId
policyVersion
sourceActualKeyId / sourceMaterialVersion
targetActualKeyId / targetMaterialVersion
tenantId + objectId + contentVersion
envelopeSchemaVersion
algorithm/profile
KMS provider + region + key-state semantics
writer/reader build versions
registry revision / rollout epoch
backup snapshot ID
expected trust/JWKS version (if applicable)
```

These IDs serve **governance traceability**, not trust decisions. Assertions must verify against **trusted sources of truth**, not unverified request envelopes.

## 6. Layering Tests to Isolate Faults

### 6.1. Unit Tests

Verify pure decision logic:

- Rotation triggers on time/count/bytes/nonce and **earliest-trigger-wins**.
- Soft thresholds, hard stops, off-by-one boundaries.
- Permission checks separating new protection from historical reads.
- Key reference and policy revision validation.
- Controller state transitions, idempotency, retries.
- Rejecting downgrades or invalid schemas during deserialization.

Unit tests execute fast yet **cannot prove** real provider IAM or HSM hardware behavior.

### 6.2. Cryptographic Contract Tests

Validate:

- AES-GCM round-trips with exact nonces, tags, and AAD.
- Wrong keys, tampered ciphertexts, and mismatched AAD/tags fail closed.
- Wrapped DEKs under old/new KEKs matching exact key IDs.
- Rewraps leaving payload ciphertexts/tags intact when allowed by schema.
- Data re-encryption under new DEKs producing updated ciphertexts/nonces/key IDs.
- Tampered signatures/MACs, algorithm allowlists, and context validation.

**Never roll custom crypto primitives or disable tag verification for tests.** Use chosen vetted libraries/providers and independent verification harnesses.

### 6.3. Integration Tests

Exercise real KMS/HSM endpoints or staging tenants:

- Real API creation, activation, wrapping, unwrapping, signing, verification, and re-encryption.
- IAM policies/grants denying forbidden calls cleanly.
- Disabled/deactivated behavior and recovery semantics.
- Exact key IDs, aliases, encrypted-DEK formats, and contexts.
- Quota errors, throttling, timeouts, missing keys, and access denials.

### 6.4. End-to-End / Chaos / DR Tests

Verify whole-system behavior:

- Writer v1 → reader v1/v2 → writer v2 → reader v2.
- Stale caches and lingering v1 writers.
- Canaries, partial rollouts, routing rollbacks, and drains.
- Multi-region replication lag, failovers, and split-brain checks.
- Offline backup restores with primary unavailable.
- Alerts, audit trails, and Go/No-Go gates.

These suites take more time and compute yet provide indispensable **operational evidence** unmatched by mocked unit tests.

## 7. State Map for Authoring Test Cases

Rotation spans more than "old" and "new":

```mermaid
stateDiagram-v2
    [*] --> BASELINE
    BASELINE --> PREPARING: approve plan / trigger
    PREPARING --> READY: new key + IAM + tests PASS
    READY --> CANARY: limited new writes
    CANARY --> CUTOVER: canary PASS
    CUTOVER --> DRAINING: active pointer switched
    DRAINING --> HISTORICAL: old new-protection denied
    HISTORICAL --> RETAINED: dependencies remain
    RETAINED --> DESTRUCTION_REVIEW: retention/legal hold cleared
    DESTRUCTION_REVIEW --> [*]: approved destruction
    PREPARING --> BLOCKED: prepare fails
    READY --> BLOCKED: policy or key invalid
    CANARY --> BLOCKED: safety invariant fails
    CUTOVER --> BLOCKED: consistency or IAM fails
    BLOCKED --> PREPARING: approved recovery/forward-fix
```

**These represent application-plane workflow states**, not literal vendor KMS state names. Tests should verify state coherence across **controllers, key registries, KMS/HSMs, and effective privileges**.

### 7.1. Minimum Invariants per Phase

| Phase | Minimum invariant |
| --- | --- |
| **BASELINE** | Old key works within scope; sample payloads/signatures validate. |
| **PREPARING** | New key stays confined to staging/prep without unauthorized usage; algorithm/provenance/grants verified. |
| **READY** | New key eligible for protection; old keys and legacy data intact. |
| **CANARY** | Bounded writes use new key; supported readers unlock/verify both old and new. |
| **CUTOVER** | All new operations target the new key version at enforcement boundaries. |
| **DRAINING** | In-flight reservations complete per policy without breaching hard limits; banned old writes stay blocked. |
| **HISTORICAL** | Old keys block new protection; historical decrypt/verify/unwrap obeys permissions. |
| **RETAINED** | Backups, offline consumers, legal holds, and dependencies are inventoried. |
| **DESTRUCTION_REVIEW** | Zero active dependencies proven, approvals secured, evidence complete. |

**Critical rule:** never run destructive deletion tests on live production keys merely to check off test coverage. Use **test-only keys** and non-destructive precheck audits in production.

## 8. Smoke Test Matrix: Before, During, and After Rotation

| ID | Phase | Test | Expected result |
| --- | --- | --- | --- |
| R01 | Baseline | Encrypt under old DEK, decrypt with matching AAD. | PASS; tag verifies. |
| R02 | Baseline | Wrap/unwrap DEK with old KEK. | PASS; metadata/key ref exact. |
| R03 | Prepare | Mint new KEK with matching algorithm/purpose. | Key staged without unintended usage. |
| R04 | Prepare | Principal without `Decrypt` calls unwrap. | DENY; audited cleanly. |
| R05 | Prepare | Tenant A caller requests Tenant B's key. | DENY; client-supplied key IDs ignored. |
| R06 | Ready | New writer emits ciphertext under new key. | PASS; new actual key ID recorded. |
| R07 | Canary | New reader loads old and new ciphertexts. | PASS on both, exact AAD and versions. |
| R08 | Canary | Old reader reads new-key record. | PASS if compatibility planned; otherwise **hold new write rollout**. |
| R09 | Cutover | Advance active pointer via registry revision. | At most one version active per writer scope. |
| R10 | Cutover | Stale-cache old writer tries new `Encrypt/Wrap`. | DENY or fenced at policy boundary. |
| R11 | Drain | Pre-cutoff in-flight operation finishes. | Completes per policy without exceeding hard bound. |
| R12 | Historical | Decrypt/unwrap old ciphertext post-cutoff. | PASS within permissions/retention. |
| R13 | Historical | Attempt new `Encrypt/Sign/Wrap` under old key. | DENY per policy. |
| R14 | Historical | Revoked/compromised old key access. | Follows incident policy; never auto-allowed. |
| R15 | Recovery | New KMS outages; app attempts forbidden old key fallback. | FAIL CLOSED; zero plaintext writes. |
| R16 | Backup | Restore snapshot carrying old wrapped DEKs. | PASS while key dependency stays valid. |
| R17 | Audit | Reconcile new vs. old key operation counts. | Zero unauthorized new old-key uses post-cutoff. |
| R18 | Gate | Inspect evidence bundle and approvals. | GO only if every safety criterion passes. |

**`DENY` tests count as successes** when forbidden paths genuinely block. Reports should distinguish **"expected denial observed"** from test failures.

## 9. Testing DEK Rotation: Ciphertexts and Nonces

### 9.1. Pre-Rotation

Build fixtures:

```text
record-old-1:
  tenant = tenant-a
  object = invoice-101
  DEK = dek-v1
  dataAlgorithm = AES-GCM
  nonce = validly allocated
  ciphertext + tag = fixture

record-old-2:
  tenant = tenant-b
  object = invoice-202
  DEK = dek-v1 or scoped DEK per architecture
  isolated context
```

Avoid committing **raw key bytes** into fixture files; keep test keys in test keystores/KMS tenants or generate ephemerally at runtime. Record enough metadata for policy-driven version selection.

### 9.2. Post-Rotation

Mint the **new DEK** via approved CSPRNG/KMS and verify:

- Every **new Encrypt** uses the actual new DEK ID/version.
- Nonces under the new DEK obey policy; **old DEK counters never reset for reuse**.
- Data nonces, tags, and AAD match schema.
- Authorized reads still decrypt old-DEK records cleanly.
- Wrong-key decryptions fail authentication without brute-forcing alternative keys.
- Tampered tenant/object/version fields are rejected by AAD and trusted registries.
- Test logs emit zero raw DEKs or plaintexts.

### 9.3. Rotating Only the KEK

When rotating **KEK** without changing DEKs:

```text
BEFORE:
  dataCiphertext = AEAD_Encrypt(DEK-1, payload)
  wrappedDEK-old = Wrap(KEK-v1, DEK-1)

AFTER REWRAP:
  dataCiphertext = UNCHANGED (when schema allows)
  wrappedDEK-new = Wrap(KEK-v2, DEK-1)
```

Verify **payload ciphertext/nonce/tag stay bit-identical** when rewrap-only applies, while the new wrapped DEK opens under KEK-v2 and the old wrapped DEK cannot silently bypass checks.

**Rewrap never resets a DEK's usage budget** and never fixes an exposed or nonce-reused DEK. Unhealthy DEKs demand a **full payload re-encryption** test suite.

## 10. Testing KEK Rotation and Envelope Encryption

### 10.1. Layers to Verify

Envelopes authenticate two distinct domains:

```text
Payload layer:
  dataCiphertext, dataNonce, dataTag
  dataAAD = canonical(tenantId, objectId, contentVersion, dataKeyId)

DEK protection layer:
  wrappedDEK, wrappingAlgorithm, actualKekRef, wrapRevision
  wrapAAD = canonical(tenantId, objectId, dataKeyId,
                      actualKekRef, wrapRevision)
```

Field names illustrate **design structure**, not a single standard KMS schema.

Rewrapping updates **`actualKekRef`/`wrapRevision`**, leaving payload tags intact whenever data AAD avoids mutable KEK fields. Tests must validate **integrity across both wrapped DEKs and payload ciphertexts**.

### 10.2. Rewrap Test Matrix

| ID | Condition | Expectation |
| --- | --- | --- |
| E01 | `Unwrap` old DEK under old KEK with matching context. | Succeeds when authorized. |
| E02 | `Wrap` identical DEK under new KEK with updated wrap context. | Produces valid new wrapped blob. |
| E03 | Payload bytes/nonce/tag before vs. after rewrap. | **Bit-identical** if data layer stayed untouched. |
| E04 | Reader unwraps rewrapped DEK with new KEK. | Succeeds; payload tag verifies. |
| E05 | Reader tries wrong KEK or wrong encryption context. | Denied; zero unapproved fallback. |
| E06 | Tamper with `wrappedDEK`, `actualKekRef`, or tenant ID. | Integrity/policy check FAILS. |
| E07 | Data ciphertext corrupted before rewrap. | Rewrap may finish, yet **end-to-end decrypt catches bad tag**. |
| E08 | Rewrap succeeds partially; registry fails commit. | Never exposes inconsistent envelope; reconciles cleanly. |
| E09 | Backups still hold old-KEK wrapped DEKs. | Restores cleanly per policy, or tracked in migration backlog. |
| E10 | Old KEK past new-wrap expiration. | Blocks new wraps; permits historical unwraps per vendor semantics. |

### 10.3. Never Confuse KMS Automatic Rotation with Manual Rewrap

Some providers rotate **key-material versions** internally beneath one logical key so historical blobs continue unlocking via the same logical reference. Others or other key modes require **explicit DEK rewrapping**. Before writing assertions, confirm:

- Which API actually rotates underlying material?
- Does the ciphertext blob embed version metadata, or must you pass explicit key IDs?
- Do aliases, ARNs, or key resource IDs change?
- Which IAM policies and key states govern older material generations?
- Does `ReEncrypt` work across your exact keys, regions, and accounts?
- Must encryption context/AAD remain identical or transform?
- Are provider updates eventually consistent across caches?

Never hardcode one cloud vendor's assumptions across every KMS/HSM.

## 11. Testing Cryptoperiods, Key States, and Authorization

### 11.1. New Protection vs. Historical Processing

Typical policy distinction:

| Key lifecycle state | New `Encrypt/Wrap/Sign` | Historical `Decrypt/Unwrap/Verify` |
| --- | --- | --- |
| **PRE-ACTIVE** | Deny outside preparation tests. | Depends on approved migrations. |
| **ACTIVE** | Allow if IAM, purpose, and limits pass. | Allow per permissions. |
| **Logical DEACTIVATED** | **Deny** new protection. | May allow per retention and threat model. |
| **COMPROMISED** | **Deny**; incident response. | Never auto-allowed; re-evaluate trust and scopes. |
| **DESTROYED** | Material gone, unusable. | Decrypt/unwrap impossible; public verify records may remain separately. |

**These reflect business policy**, not universal KMS states. Vendor `DisableKey` often cuts off both decryption and encryption. Test against **actual target APIs** and document behavior deltas.

### 11.2. Negative IAM Tests

Confirm rejection across all forbidden calls:

1. Reader holding object `Decrypt` picks another tenant's key.
2. Writer holding `Encrypt` tries `DisableKey` or policy edits.
3. Migration worker holding scoped `ReEncrypt/Wrap` tries `ExportKey`.
4. Old writer reuses stale token/grant after cutover.
5. User accesses object storage without KMS unwrap permission.
6. Service holds KMS `Decrypt` without **business authorization** on that object.
7. Revoked principal continues decrypting via infinite DEK caching.
8. Key administrator tries reading business plaintext.
9. Rotation controller tries swapping keys outside allowed regions/tenants.
10. Public-only verifier tries calling private signing operations.

**IAM testing goes beyond reading policy JSON.** Execute real test calls with actual test principals and test whether **direct KMS/HSM bypasses** around crypto gateways are blocked.

### 11.3. SoD and Approval Controls

Where **separation of duties** or **dual control** applies:

- Key creators cannot self-approve key destruction.
- Security and Compliance approvers hold distinct identities per policy.
- Automation controllers cannot mint self-approvals.
- Emergency break-glass tokens enforce tight TTLs, auditing, alerts, narrow scopes, and post-review.
- Key deactivation/destruction blocks whenever dependencies remain active.

**Two role names claimed by one human operator do not satisfy dual control.** Verify independent identities via trusted identity/approval services.

## 12. Testing Rotation for Digital Signatures, JWTs, and Public Trust

Signing rotations break often because **signers** and **verifiers** span distributed services, regions, and caches.

### 12.1. Publish-Before-Use Sequence

```mermaid
sequenceDiagram
    participant KeyOps as Key Owner/KMS
    participant Trust as JWKS/Certificate service
    participant Verifier as Verifier fleet
    participant Signer as Signing service
    participant Client as Caller
    KeyOps->>KeyOps: Generate signing key v2
    KeyOps->>Trust: Publish public verification key v2
    Trust-->>Verifier: Refresh trust cache v1+v2
    Verifier-->>KeyOps: Readiness evidence
    KeyOps->>Signer: Switch new Sign to private v2
    Signer-->>Client: Token/Signature with key ID v2
    Client->>Verifier: Validate signature / claims
    Verifier-->>Client: Accept only valid issuer, alg, key, claims
    KeyOps->>Signer: Deny new Sign with v1
    KeyOps->>Trust: Retain v1 verify while policy requires
```

Test cases:

- Verifiers obtain the **new public key before signers switch to the new private key**.
- New tokens specify exact `kid`/issuer/algorithm; `kid` acts purely as a selector, never establishing trust by itself.
- Still-valid older tokens verify cleanly per TTL and trust policy.
- Invalid issuers, wrong audiences, expired tokens, and disallowed algorithms all fail.
- Key injection via untrusted URLs or embedded JWK headers fails.
- Stale JWKS caches obey planned guardrails: pause cutover, force refresh, or fail closed.
- Post-cutoff, the old private key performs zero **new Sign calls** while public keys remain retained as needed.
- If the old private key is **compromised**, revocation/trust updates fire immediately rather than blindly preserving legacy verification.

### 12.2. Certificates and Timestamps

For PKI/document signing, also test:

- Certificate chains, key usage / extended key usage, and issuer anchors.
- Certificate validity at signing time.
- CRL/OCSP or equivalent status checking.
- Trusted timestamps and archival validation where long-term verification applies.
- Separation of private key rotation, certificate renewal, and key destruction.

**Never equate "mathematically valid signature" with "accepted under current trust policy."** Test both layers.

## 13. Testing HMAC Rotation and Shared-Secret Overlap

HMAC has no public verification key. Both sender and receiver hold secrets, demanding tighter coordination.

```text
Before:
  Sender -> HMAC key-v1
  Receiver -> verify key-v1

Overlap phase:
  Sender -> new MAC with key-v2
  Receiver -> verify key-v2; accept key-v1 only within window

After cutoff:
  Sender -> key-v2
  Receiver -> rejects key-v1 (absent approved exceptions)
```

### 13.1. Mandatory Test Cases

| Scenario | Expectation |
| --- | --- |
| Valid MAC v2 while receiver sits in overlap. | PASS. |
| Valid MAC v1 inside permitted overlap window. | PASS if policy permits. |
| Valid MAC v1 past trust cutoff. | DENY. |
| MAC altered by 1 bit/byte. | DENY. |
| Replayed request ID/timestamp with valid MAC. | DENY via replay protection. |
| Caller specifies another partner's key ID. | DENY without accessing sibling tenant secrets. |
| Receiver holds two keys and tries all keys unboundedly. | Test flags oracle/abuse vulnerability. |
| Secret compromised mid-overlap. | Emergency revocation test and alert. |

**Rate-limiting `MAC_VERIFY`**, enforcing tag lengths, and canonicalizing inputs are distinct from key cutover. Stale cached old secrets can keep validating forged MACs—explicitly test cache invalidation.

## 14. Testing Concurrency, Caching, and In-Flight Operations

### 14.1. Race Between Active-Key Pointer and Workers

```text
T0: Worker A reads activeKey = v1.
T1: Controller advances registry activeKey = v2.
T2: Worker A still encrypts under v1.
T3: Audit only checks alias 'current' and sees zero errors.
```

Tests must log and assert the **exact actual key ID executed**. Two governance modes apply:

- **Graceful draining:** pre-cutoff reservations may finish within strict approved limits.
- **Strict fencing:** advancing epochs/states immediately rejects old-key writes at the backend, even for pre-issued leases.

Pin down exactly which event marks **cutoff**: registry commit, enforcement rollout, epoch increment, or timestamp deadline. Under compromise or hard crypto limits, **never permit grace windows past mandatory constraints**.

### 14.2. Specific Concurrency Scenarios

1. Concurrent threads racing for the final reservation on the old key.
2. Rotation controller and writers updating active pointers concurrently.
3. Two controllers hitting soft thresholds simultaneously → only one rotation proceeds.
4. Retrying identical requests after timeouts → idempotency avoids double-spending nonce/usage budgets.
5. Worker killed mid-way between encrypting and committing ciphertext.
6. Cached key IDs/DEKs surviving past policy revocation.
7. Stale-cache reader receiving new-key ciphertexts.
8. Clock skew across servers near cryptoperiod deadlines.
9. Key state mutating between IAM check and crypto execution (**TOCTOU**).
10. Batch jobs retaining raw DEKs too long or skipping cleanup after completion.

**Do not trust app-counter logs alone**; verify enforcement at the provider/crypto boundary and durable ledgers.

### 14.3. AES-GCM Nonce Uniqueness

Rotations and failovers must never yield:

```text
Writer A: DEK-v1, nonce 00000001
Writer B: DEK-v1, nonce 00000001   <-- uniqueness violation
```

Test nonce allocators across:

- Snapshots, restarts, and restores.
- Concurrent writers sharing material.
- Partitions and leader failovers.
- Byte/nonce budget exhaustion.
- Post-timeout retries.
- Alias moves v1→v2 before backing material switches.
- New DEKs establishing independent key identities and nonce domains.

**Never induce deliberate nonce reuse on production data.** Use mock allocators, test keys, and isolated sandboxes to prove uniqueness invariants.

## 15. Testing Count/Volume-Based Rotation and Cryptoperiods

Tests must confirm **earliest-trigger-wins** among:

- Time-based protection cutoff.
- Total `Encrypt/Sign/Wrap` calls.
- Total bytes/blocks processed.
- Nonce issuance budget.
- Compromise or policy overrides.
- Provider constraints.

**Illustrative** thresholds:

```text
softCalls = 850
hardCalls = 1000
softBytes = 8 GiB
hardBytes = 10 GiB
protectionUntil = policy deadline

Expected:
  At 849 calls   -> no mandatory soft trigger.
  At 850 calls   -> one rotation preparation event.
  At 1000 calls  -> cannot reserve call 1001.
  At 9 GiB       -> bytes soft already triggered.
  At deadline    -> no new protection even if calls remain.
```

**These illustrative numbers are not universal AES-GCM or KMS defaults.** Real caps come from cipher analysis, nonce/tag modes, message sizes, security reviews, and policy.

### 15.1. Test Off-by-One and Atomicity

| Test | Outcome |
| --- | --- |
| Exactly 1 call left; two writers race to reserve. | At most 1 reservation succeeds. |
| Single message exceeds byte limit while calls remain. | Denied prior to crypto. |
| Hard call count hit while key time stays ACTIVE. | Next call denied. |
| Post-cutover, alias points new yet request names old actual key ID. | New protection denied. |
| KMS quota remains yet cached DEK exhausted usage budget. | Denied at crypto gate. |
| Post-timeout retry might have spent a nonce. | Never refund/reissue without proof. |
| Snapshot restore lowers counter below actual ledger. | Detects rollback; blocks new Encrypts under old key. |

**Keep async metric counters for alerting**, never as **authoritative enforcement of hard bounds** unless atomic.

## 16. KMS/HSMs: Test Real Behavior, Not API Names

Providers diverge across:

- Key types, ciphers, import/export, non-exportability.
- Automatic material rotation and historical decryption behavior.
- Alias propagation, replica consistency, key versions, quotas.
- `DisableKey`, `ScheduleDeletion`, cancellation, waiting periods.
- `Encrypt`/`Decrypt`, `GenerateDataKey`, `ReEncrypt`, `Sign`.
- Grants and encryption contexts.
- Audit log formats and retention.

### 16.1. Provider Contract Matrix

| Behavior | How to test |
| --- | --- |
| Does new key have exact purpose/algorithm? | Describe/inspect attributes; test allowed and forbidden ops. |
| Is KEK truly non-exportable? | Test permissions/capabilities; never try illicit extraction. |
| Do old ciphertexts decrypt after automatic provider rotation? | Store fixture before test-only rotation; decrypt afterward. |
| Which operations does `DisableKey` block? | Test `Encrypt`/`Decrypt`/`Wrap`/`Unwrap` on a test key. |
| Do alias switches propagate instantly across clients/regions? | Measure propagation/caches and trace actual key IDs. |
| Must encryption contexts match on unwrap? | Test matching vs. mismatched contexts; check errors. |
| Does the API support cross-region rewrap? | Validate provider contract with scoped integration tests. |
| Do KMS outages/quotas fail closed? | Fault injection, retries/backoff, audits. |
| Does key deletion require waits/approvals? | Dry-runs/prechecks; never delete keys holding real data. |
| Which metadata lands in provider audits? | Verify zero plaintext, keys, or sensitive contexts leak. |

**Critical rule:** test **KMS IAM and business authorization** together. KMS `Decrypt` succeeding never implies the caller had business authority over the encrypted object.

## 17. Multi-Region, Disaster Recovery, and Failure Injection

### 17.1. Active-Passive

For failover region B:

- Data, metadata, and key refs replicate within RPO.
- KEKs/DEKs or unwrap capabilities meet DR plans.
- B holds valid grants, trust, and policies.
- If A drops, B decrypts legacy data and protects new writes with **valid active keys**.
- Nonce counters and usage ledgers for shared keys never reset.
- Failing back to A never causes **split-brain writers** colliding on nonce ranges.

### 17.2. Active-Active

When A and B both write:

- Enforce a **global usage budget** or non-overlapping budget partitions if sharing key material.
- Guarantee cross-region nonce uniqueness.
- Synchronize registry/cutover epochs with strict fencing.
- Account for IAM/policy propagation delays.
- Neither region emits new `Encrypt/Sign/Wrap` under revoked keys past hard cutoffs.

### 17.3. Fault Injection Matrix

| Fault injected | Behavior to prove |
| --- | --- |
| Old KMS key unavailable during historical read. | Reader fails cleanly / routes to DR; never fabricates plaintext. |
| New KMS key outage before cutover. | Controller halts unsafe cutover. |
| New KMS key outage after cutover. | Fails closed / rolls forward; never reverts to banned old key. |
| Replica region B missing a key version. | Readiness gates block failover failing RTO/RPO. |
| Stale registry in one region. | New writes refuse revoked keys past policy. |
| Network split between controller and KMS. | Never commits "rotation completed" lacking evidence. |
| Slow audit pipeline. | Safety stays enforced; buffering matches audit policy. |
| Crash mid-rewrap before object commit. | Never publishes half-old/half-new envelopes; idempotent reconcile. |
| Stale snapshot restored. | Anti-rollback blocks reissuing consumed key/nonce budgets. |
| Concurrent controllers trigger rotation. | Single cutover revision wins; orphan keys tracked. |

### 17.4. RPO/RTO Must Cover Keys

**RPO** includes data, wrapped DEKs, registries, trust manifests, IAM/grants, and nonce/usage ledgers. **RTO** includes restoring KMS/HSM access, approvals/quorums, rewraps, and loading trusted metadata.

**A restored backup object lacking its unwrapping KEK is not a successful backup restore.**

## 18. Rotation Rollbacks: Safe Reversal vs. Mandatory Roll-Forward

"Rollback" carries three distinct meanings:

1. **Deployment rollback:** reverting application binaries.
2. **Routing/cutover rollback:** pointing new writes back from the new key to the old key.
3. **Cryptographic/data state rollback:** reusing old key material, counters/nonces, trust stores, or record versions.

These three are not interchangeable.

### 18.1. When Can Traffic Roll Back to the Old Key?

Consider only if **all** hold:

- Old key was never compromised or revoked.
- Hard cryptographic usage, nonce, and cryptoperiod bounds remain intact.
- IAM/policies explicitly authorize new writes under approved change control.
- Old writers/readers can still read objects created under the new key.
- Nonce and usage states suffered zero loss or divergence.
- Change carries formal approvals and audits.

**Never use traffic rollbacks to evade hard bounds.** Once an old key expires or hits limits, **roll forward to a fresh key version** or halt new writes cleanly.

### 18.2. Data Encrypted Under New Keys Never Reverts Automatically

Suppose v2 encrypted 1,000 records. Even if writers flip back to v1, readers must still support **both v1 and v2**. Neither binary rollbacks nor pointer reversals may delete v2 keys or metadata.

For signing keys, tokens signed under v2 still need public key v2 trusted; dropping v2 from JWKS breaks just-issued tokens.

### 18.3. When Must You Strictly Roll Forward?

- Old key was compromised.
- Old usage/nonce state became uncertain post-DR.
- Hard cryptographic limits exhausted.
- Old KEK destroyed or unrecoverable.
- New data schema breaks older writers.
- Issued signatures/ciphertexts cannot safely reverse without breaking trust or data.

Sound test plans verify **roll-forward recovery** rather than merely flipping aliases back to v1.

## 19. Java 17 Test Harness: Verifying KEK Rotation and DEK Rewrap

This standalone **Java 17** harness models two in-memory KEKs (v1/v2) using **AES-256-GCM** across two layers:

- Payloads encrypt under **per-object DEKs**.
- DEKs wrap under KEK-v1 or KEK-v2 using AES-GCM and scoped AAD.
- `PREPARED` → `ACTIVE` → `HISTORICAL_ONLY` models key states.
- **New writes post-cutover** enforce v2.
- **Historical reads keep passing** even once v1 stops wrapping new DEKs.
- **Rewrap** leaves payload ciphertext, tag, and nonce invariant.
- Ciphertext tampering, mismatched identity expectations, and forbidden old-key new wraps all fail.
- Simulated KMS outages confirm **fail-closed behavior without falling back to forbidden old keys**.

**Warning:** this teaches behavioral contracts only. In-JVM raw KEKs are **illustrative only**, not production architecture. It proves **neither KMS IAM nor HSM non-exportability**; run separate integration tests against your actual provider.

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public final class PreproductionRotationContractDemo {
    private static final SecureRandom RNG = new SecureRandom();
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;

    enum KeyMode {
        PREPARED, ACTIVE, HISTORICAL_ONLY, DISABLED
    }

    record Blob(byte[] nonce, byte[] ciphertextAndTag) {
        Blob {
            nonce = Objects.requireNonNull(nonce).clone();
            ciphertextAndTag =
                    Objects.requireNonNull(ciphertextAndTag).clone();
            if (nonce.length != NONCE_BYTES
                    || ciphertextAndTag.length < 16) {
                throw new IllegalArgumentException("Invalid GCM blob");
            }
        }
        @Override public byte[] nonce() { return nonce.clone(); }
        @Override public byte[] ciphertextAndTag() {
            return ciphertextAndTag.clone();
        }
    }

    record Envelope(
            String tenant,
            String objectId,
            long contentVersion,
            String kekRef,
            Blob data,
            Blob wrappedDek) {}

    static SecretKey newAesKey() throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, RNG);
        return generator.generateKey();
    }

    static byte[] aad(String domain, String... fields) throws Exception {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(buffer)) {
            put(out, domain);
            for (String field : fields) {
                put(out, field);
            }
        }
        return buffer.toByteArray();
    }

    static void put(DataOutputStream out, String value) throws Exception {
        byte[] encoded = Objects.requireNonNull(value)
                .getBytes(StandardCharsets.UTF_8);
        if (encoded.length == 0 || encoded.length > 1024) {
            throw new IllegalArgumentException("Invalid AAD field");
        }
        out.writeInt(encoded.length);
        out.write(encoded);
    }

    static byte[] dataAad(
            String tenant, String objectId, long version)
            throws Exception {
        return aad("invoice-data:v1",
                tenant, objectId, Long.toString(version));
    }

    static byte[] wrapAad(
            String tenant, String objectId,
            long version, String kekRef) throws Exception {
        return aad("dek-wrap:v1",
                tenant, objectId, Long.toString(version), kekRef);
    }

    static Blob seal(
            SecretKey key, byte[] plaintext, byte[] associatedData)
            throws Exception {
        byte[] nonce = new byte[NONCE_BYTES];
        RNG.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key,
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(associatedData);
        return new Blob(nonce, cipher.doFinal(plaintext));
    }

    static byte[] open(
            SecretKey key, Blob blob, byte[] associatedData)
            throws Exception {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, key,
                new GCMParameterSpec(TAG_BITS, blob.nonce()));
        cipher.updateAAD(associatedData);
        return cipher.doFinal(blob.ciphertextAndTag());
    }

    // FakeKms simulates APIs and policy solely to run standalone tests.
    static final class FakeKms {
        private final Map<String, SecretKey> keys = new HashMap<>();
        private final Map<String, KeyMode> states = new HashMap<>();
        private boolean available = true;

        void create(String keyRef, KeyMode initial) throws Exception {
            if (keys.containsKey(keyRef)) {
                throw new IllegalArgumentException("Duplicate key");
            }
            keys.put(keyRef, newAesKey()); // Test only, not an HSM
            states.put(keyRef, initial);
        }

        void setMode(String keyRef, KeyMode mode) {
            if (!keys.containsKey(keyRef)) {
                throw new IllegalArgumentException("Unknown key");
            }
            states.put(keyRef, mode);
        }

        void setAvailable(boolean value) {
            available = value;
        }

        Blob wrap(String keyRef, byte[] dek, byte[] context)
                throws Exception {
            requireAvailable();
            if (states.get(keyRef) != KeyMode.ACTIVE) {
                throw new SecurityException("New wrap forbidden");
            }
            return seal(keys.get(keyRef), dek, context);
        }

        byte[] unwrap(String keyRef, Blob wrapped, byte[] context)
                throws Exception {
            requireAvailable();
            KeyMode state = states.get(keyRef);
            if (state != KeyMode.ACTIVE
                    && state != KeyMode.HISTORICAL_ONLY) {
                throw new SecurityException("Unwrap forbidden");
            }
            return open(keys.get(keyRef), wrapped, context);
        }

        private void requireAvailable() {
            if (!available) {
                throw new SecurityException("KMS unavailable");
            }
        }
    }

    static final class App {
        private final FakeKms kms;
        private String activeKekRef;

        App(FakeKms kms, String activeKekRef) {
            this.kms = kms;
            this.activeKekRef = activeKekRef;
        }

        void switchWriter(String targetRef) {
            activeKekRef = targetRef;
        }

        Envelope write(
                String tenant, String objectId,
                long version, byte[] plaintext) throws Exception {
            SecretKey dek = newAesKey();
            Blob data = seal(
                    dek, plaintext, dataAad(tenant, objectId, version));

            // Plaintext DEK appears in demo JVM; production keeps it inside KMS boundary where supported.
            byte[] rawDek = dek.getEncoded();
            try {
                Blob wrapped = kms.wrap(
                        activeKekRef, rawDek,
                        wrapAad(tenant, objectId, version, activeKekRef));
                return new Envelope(
                        tenant, objectId, version,
                        activeKekRef, data, wrapped);
            } finally {
                Arrays.fill(rawDek, (byte) 0);
            }
        }

        byte[] read(
                Envelope envelope, String expectedTenant,
                String expectedObjectId, long expectedVersion)
                throws Exception {
            // Expected identity must originate from trusted registry and authz.
            if (!envelope.tenant().equals(expectedTenant)
                    || !envelope.objectId().equals(expectedObjectId)
                    || envelope.contentVersion() != expectedVersion) {
                throw new SecurityException("Identity/version mismatch");
            }

            byte[] rawDek = kms.unwrap(
                    envelope.kekRef(), envelope.wrappedDek(),
                    wrapAad(expectedTenant, expectedObjectId,
                            expectedVersion, envelope.kekRef()));
            try {
                if (rawDek.length != 32) {
                    throw new SecurityException("Wrong DEK length");
                }
                SecretKey dek = new SecretKeySpec(rawDek, "AES");
                return open(dek, envelope.data(),
                        dataAad(expectedTenant,
                                expectedObjectId, expectedVersion));
            } finally {
                Arrays.fill(rawDek, (byte) 0);
            }
        }

        Envelope rewrap(Envelope old, String newKekRef)
                throws Exception {
            byte[] rawDek = kms.unwrap(
                    old.kekRef(), old.wrappedDek(),
                    wrapAad(old.tenant(), old.objectId(),
                            old.contentVersion(), old.kekRef()));
            try {
                Blob newWrapped = kms.wrap(
                        newKekRef, rawDek,
                        wrapAad(old.tenant(), old.objectId(),
                                old.contentVersion(), newKekRef));

                // Swap DEK wrapping only; data ciphertext stays identical.
                return new Envelope(
                        old.tenant(), old.objectId(),
                        old.contentVersion(),
                        newKekRef, old.data(), newWrapped);
            } finally {
                Arrays.fill(rawDek, (byte) 0);
            }
        }
    }

    @FunctionalInterface
    interface ThrowingAction {
        void execute() throws Exception;
    }

    static void expectDenied(ThrowingAction action) throws Exception {
        try {
            action.execute();
            throw new AssertionError("Expected failure was not raised");
        } catch (AEADBadTagException | SecurityException expected) {
            // Expected failure observed: test PASS.
        }
    }

    static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) throws Exception {
        FakeKms kms = new FakeKms();
        kms.create("kek-v1", KeyMode.ACTIVE);
        kms.create("kek-v2", KeyMode.PREPARED);
        App app = new App(kms, "kek-v1");

        byte[] message = "Hoa don thu nghiem"
                .getBytes(StandardCharsets.UTF_8);
        Envelope before = app.write("tenant-a", "invoice-7", 1, message);
        require("kek-v1".equals(before.kekRef()), "Wrong old key");
        require(Arrays.equals(
                message, app.read(before, "tenant-a", "invoice-7", 1)),
                "Old record failed before rotation");

        // Staging cutover: new key ACTIVE, writer pointer switched,
        // old key allows historical unwrap only.
        kms.setMode("kek-v2", KeyMode.ACTIVE);
        app.switchWriter("kek-v2");
        kms.setMode("kek-v1", KeyMode.HISTORICAL_ONLY);

        Envelope after = app.write("tenant-a", "invoice-8", 1, message);
        require("kek-v2".equals(after.kekRef()), "New writes use old key");
        require(Arrays.equals(
                message, app.read(after, "tenant-a", "invoice-8", 1)),
                "New record failed");
        require(Arrays.equals(
                message, app.read(before, "tenant-a", "invoice-7", 1)),
                "Old record became unreadable");

        // Bypassing app alias, attempt direct new wrap under v1.
        expectDenied(() -> kms.wrap(
                "kek-v1", new byte[32],
                wrapAad("tenant-a", "invoice-7", 1, "kek-v1")));

        // Rewrap old DEK to KEK v2; preserve data bytes/nonce/tag.
        Envelope migrated = app.rewrap(before, "kek-v2");
        require(Arrays.equals(
                before.data().nonce(), migrated.data().nonce()),
                "Rewrap changed data nonce");
        require(Arrays.equals(
                before.data().ciphertextAndTag(),
                migrated.data().ciphertextAndTag()),
                "Rewrap changed payload");
        require(Arrays.equals(
                message, app.read(migrated, "tenant-a", "invoice-7", 1)),
                "Rewrapped record failed");

        // Alter ciphertext while preserving tag: must reject.
        byte[] changed = migrated.data().ciphertextAndTag();
        changed[0] ^= 1;
        Envelope tampered = new Envelope(
                migrated.tenant(), migrated.objectId(),
                migrated.contentVersion(), migrated.kekRef(),
                new Blob(migrated.data().nonce(), changed),
                migrated.wrappedDek());
        expectDenied(() ->
                app.read(tampered, "tenant-a", "invoice-7", 1));

        // Trusted expected identity mismatch: blocked before decrypt.
        expectDenied(() ->
                app.read(migrated, "tenant-b", "invoice-7", 1));

        // KMS outage: fail closed, NEVER fall back to KEK-v1.
        kms.setAvailable(false);
        expectDenied(() ->
                app.write("tenant-a", "invoice-9", 1, message));
        kms.setAvailable(true);

        System.out.println("Old/new decrypt: PASS");
        System.out.println("Old new-wrap denied: PASS");
        System.out.println("Rewrap keeps payload: PASS");
        System.out.println("Tamper/identity rejected: PASS");
        System.out.println("KMS outage fail-closed: PASS");

        Arrays.fill(message, (byte) 0);
    }
}
```

Expected output:

```text
Old/new decrypt: PASS
Old new-wrap denied: PASS
Rewrap keeps payload: PASS
Tamper/identity rejected: PASS
KMS outage fail-closed: PASS
```

### 19.1. Conditions Verified by the Demo

- Pre-cutover records wrap under **KEK-v1** and decrypt cleanly.
- Post-cutover writes use **KEK-v2**, while legacy records stay readable.
- **New wraps under KEK-v1** fail due to `HISTORICAL_ONLY` state.
- Rewrapping under v2 **leaves data ciphertext/tag/nonce unchanged** while producing a fresh wrapped DEK.
- Ciphertext tampering fails via **GCM authentication tag verification**.
- Readers validate **expected tenant/object/version** before unwrapping.
- KMS outages refuse to fall back to disallowed old keys.

### 19.2. What the Demo Does NOT Prove

1. **Real IAM:** `FakeKms` omits principals, grants, key policies, and tenant isolation; run integration tests against real KMS/HSMs.
2. **Cryptoperiods & usage budgets:** models key states without durable time, count, or byte limits.
3. **Multi-process consistency:** `activeKekRef` is a single JVM field lacking fleet-wide atomic registries/cutovers.
4. **Atomic publication:** omits files/DBs, transactions, and CAS around migration updates.
5. **Cross-node nonce uniqueness:** random demo nonces do not prove zero collisions at high traffic.
6. **KMS semantics:** `HISTORICAL_ONLY` is fake-provider logic **that may not exist as a native vendor state**.
7. **Key erasure:** `Arrays.fill` clears one array rather than proving all JVM/provider copies vanished.
8. **Provider outages:** a fake boolean cannot replace network/quota/throttle fault injection.
9. **Anti-rollback:** `expectedVersion` illustrates trusted registries without an external version store.
10. **Audit & approvals:** omits compliance logging, dual control, break-glass, and Go/No-Go gates.
11. **Chunked streaming:** processes one tiny payload without modeling huge files, manifests, or finalization.
12. **Key destruction:** avoids testing `DESTROYED` with lingering dependencies; production needs inventories/retention checks.

**Never copy `FakeKms` into production.** Use official vendor SDKs, verified API contracts, workload identities, KMS/HSM-protected keys, and real integration test suites covering everything mocks cannot prove.

## 20. Test Data Matrix: Sizes, Encodings, and Versions

Beyond short ASCII happy paths, test diverse inputs:

| Data shape | Expectation |
| --- | --- |
| Empty payload (if schema permits) | Encrypts/decrypts cleanly with valid tag and zero parser errors. |
| Binary containing `0x00`, `0xFF` | Zero encoding mangling; byte-exact round-trip. |
| Accented UTF-8 / Unicode | Zero encoding drift across AAD or plaintext. |
| Records near per-message size limit | Enforces bounds cleanly and fails closed past cap. |
| Large / chunked files | Nonces, chunk indices, ordering, and finalization markers authenticate cleanly. |
| AAD carrying swapped tenant/object ID | Rejected. |
| Objects on supported older schemas | Decrypt per allowlist and retention policy. |
| Objects on unsupported schemas or banned ciphers | Rejected without weak fallbacks. |
| Records under older actual KEK versions | Unwraps cleanly with exact historical key. |
| Freshly rewrapped records | Payloads intact; registry metadata consistent. |
| Older backups holding old-KEK wrapped DEKs | Restore per policy; old KEK kept intact. |
| Records swapped with valid older revisions | Trusted anti-rollback state rejects unauthorized replays. |

### 20.1. AEAD and AAD Encoding

When data AAD encodes tenant/object/version, writers and readers must produce **bit-identical byte sequences**. Tests should catch:

- Field reordering.
- Integer-to-string or timestamp formatting drift.
- Unicode normalization differences.
- Incompatible schema bumps.
- Unprefixed string concatenation causing ambiguity.
- Client-tampered metadata diverging from trusted registry state.

**AAD protects context byte integrity** without deciding access control. Only **trusted version state** catches full-envelope replays.

## 21. Pre-Production Go/No-Go Criteria

Criteria must be **locked prior to testing**, never relaxed afterward to hide failures.

### 21.1. Safety Gates — Zero Unapproved Exceptions

- Zero new `Encrypt/Sign/Wrap` calls under old keys **past mandatory cutoffs**.
- Zero **nonce reuse** under any key and zero nonce-range re-issuance on failover.
- IAM/KMS denies unauthorized principals cleanly, including direct API calls.
- Wrong keys, wrong AAD, and tampered ciphertexts/wrapped DEKs are always rejected.
- Zero plaintext DEKs, KEKs, or private keys in logs, object metadata, traces, or test artifacts.
- Zero fallback paths to **plaintext, weak ciphers, or forbidden keys**.
- Zero breaches of hard cryptographic usage/cryptoperiod limits.
- Zero destructive actions or key disables breaking required historical data access.

**One failing mandatory safety gate warrants a NO-GO**, regardless of throughput or pass percentages elsewhere.

### 21.2. Correctness / Availability Gates

- Baseline historical decryption and signature verification pass.
- New encryption and signature checks succeed across all supported readers/verifiers.
- Canary traffic reports exact target key versions.
- Stale caches behave per plan without spawning banned old-key writes.
- Error rates, latencies, and KMS quotas stay within **approved SLOs**, never guessed thresholds.
- DR restores pass without live primary connectivity.
- Backup/key dependencies are inventoried with historical rights intact.
- Key registries and provider key states reconcile cleanly.

### 21.3. Audit / Evidence Gates

- Test runs capture correlation IDs, change IDs, and expected vs. actual key versions.
- Negative tests record **expected denial observed**.
- Provider audit logs captured where applicable.
- Rotation controller state and policy revisions logged.
- Security, Key Owner, and Ops sign off honoring separation of duties.
- Rollback/roll-forward runbooks specify activation conditions and on-call owners.
- Zero unresolved high-severity findings or unapproved exceptions remain.

```mermaid
flowchart TD
    A["Test suite: contract + integration + e2e + DR"] --> B{"Safety tests PASS?"}
    B -->|"No"| N["NO-GO: hold / restore safe state"]
    B -->|"Yes"| C{"Correctness & recovery PASS?"}
    C -->|"No"| N
    C -->|"Yes"| D{"Evidence + approvals complete?"}
    D -->|"No"| N
    D -->|"Yes"| E["Controlled GO: canary -> rollout"]
    E --> F["Monitor key version usage + errors"]
    F --> G{"Invariant violated?"}
    G -->|"Yes"| H["Halt rollout / forward-fix or permitted rollback"]
    G -->|"No"| I["Complete cutover, retain history"]
```

**GO never implies "zero risk"**; it certifies documented evidence that acceptance gates passed and residual risks are governed.

## 22. Sample Test Case Template for Test Management

```text
Test ID: ROT-KEK-017
Name: Historical unwrap after new-wrap cutoff

Given:
  - KEK-v1 wrapped the DEK for object A.
  - KEK-v2 is ACTIVE and writers cut over.
  - v1 no longer permits new WRAP calls.
  - Historical UNWRAP on v1 is permitted by policy.

When:
  1. An authorized reader for object A requests decrypt.
  2. Reader calls KMS unwrap on v1 with exact encryption context.
  3. Reader decrypts payload with DEK and exact AAD.
  4. A writer tries wrapping a new DEK using KEK-v1.

Then:
  - Reader receives matching plaintext; authentication tag passes.
  - New WRAP under v1 returns DENY.
  - Audits capture actualKekRef, requestId, actor, and outcomes.
  - Zero raw keys or plaintext enter logs.

Evidence:
  - Test run ID, KMS operation refs, registry revision.
  - Ciphertext fixture reference, policy version.
  - Assertions + denial event.

Rollback/recovery:
  - Do not delete v1; handle per dependency/retention review.
```

### 22.1. Artifacts Retained per Test Suite

| Document | Contents |
| --- | --- |
| **Threat model** | Trust boundaries and adversary capabilities. |
| **Key inventory snapshot** | Old/new key types, algorithms, IDs, states, cryptoperiods, dependencies. |
| **Rotation plan** | Scope, owners, triggers, cutover, canary, drain, and rollback criteria. |
| **Test case matrix** | IDs, Given/When/Then, expected allow/deny, enforcement layer. |
| **Provider contract** | KMS/HSM API semantics, key-state/grant behavior, staging-vs-prod deltas. |
| **Results/evidence** | Test runs, timestamps, correlation IDs, sanitized logs. |
| **Incident/DR runbook** | Halt rollout, fail closed, forward-fix, restore, approvals. |
| **Go/No-Go record** | Sign-offs, risk exceptions, open items. |

## 23. Pre-Production Rehearsal Schedule

### 23.1. Phase A — Design Review

Audit threat models, cryptoperiods, usage limits, cipher profiles, key policies, ownership, retention, and dependency maps. Start testing only once you know **everything that must keep working** post-rotation.

### 23.2. Phase B — Offline / Unit / Contract Tests

Use non-sensitive fixtures to verify formats, AAD, tags, wrong-key denials, state transitions, off-by-one limits, counters, idempotency, and parser compatibility.

### 23.3. Phase C — KMS/HSM Integration

Run against test tenants/keys matching real types, real test principals, encryption contexts, IAM policies, key states, and auditing—covering behavior mocks miss.

### 23.4. Phase D — Staging End-to-End and Simulated Canary

Run multi-version writers/readers/verifiers, concurrent workers, caches, batches, varied payload sizes, and quotas. Trigger rotation, measure cutover, and verify zero banned old-key usage. Track SLOs and correctness alongside API success rates.

### 23.5. Phase E — Chaos and DR

Isolate regions/KMS endpoints, inject network latency, kill processes mid-publish, restore snapshots, test stale policies, and stress nonce/usage ledgers. Confirm **fail-closed** behavior whenever safety guarantees drop.

### 23.6. Phase F — Approval and Controlled Rollout

Once Go/No-Go clears, schedule production canaries with monitoring, on-call staff, pinned key IDs, and verified kill switches. **Never run destructive tests against production keys.** Continue tracking historical dependencies and key retirement post-rollout.

## 24. Common Anti-Patterns in Rotation Testing

| Mistake | Consequence | Right practice |
| --- | --- | --- |
| Only asserting `RotateKey` returns success. | Misses apps, aliases, readers, backups. | E2E + provider contracts + DR. |
| Only writing and reading post-rotation ciphertexts. | Fails to catch broken legacy reads. | Pin pre/post fixtures and verify both. |
| Treating alias changes as full writer cutover. | Stale workers still write with old keys. | Audit actual key IDs; block old writes. |
| Using production secrets inside staging. | Exposes live keys and customer data. | Test-only keys and synthetic payloads. |
| Mocking IAM and assuming role boundaries hold. | Prod grants may remain overly broad or bypassable. | Integration tests with real KMS principals. |
| Invoking vendor `DisableKey` without checking legacy decrypt. | Breaks historical reads and backups. | Verify real semantics on test keys. |
| Checking only rewrap API success. | Silent payload corruption or broken AAD escapes detection. | Full end-to-end decrypt/tag and registry checks. |
| Resetting DEK usage counts after KEK rewrap. | Old DEKs stay active past safe bounds. | Track usage by actual DEK material. |
| Omitting wrong-tenant/wrong-context tests. | Cross-tenant confused deputy risks. | Test AAD + IAM + object authz together. |
| Switching JWT signer to v2 before publishing public v2. | Verifiers reject unknown `kid`. | Enforce publish-before-use readiness gates. |
| Dropping old public keys right at cutover. | Valid unexpired tokens/signatures fail. | Retain per trust and token TTL policies. |
| Accepting HMAC v1 indefinitely at receivers. | Old secrets remain live forgery vectors. | Enforce finite overlap TTLs and anti-replay. |
| Checking average latency only. | Rollout bursts hit KMS quotas and tail SLOs. | Load/burst tests and SLO gates. |
| Skipping race/DEK-cache/stale-policy tests. | Banned old-key writes or nonce reuse past cutoff. | Test concurrency, fencing, and usage gates. |
| Restoring DB backups without restoring key capability. | Ciphertexts restore but fail to unlock. | Full DR drills covering refs, contexts, and grants. |
| Replicating data without replicating nonce state. | Failover collides nonces under shared DEKs. | Enforce DR nonce/usage invariants. |
| Treating AEAD tags as complete anti-rollback. | Old valid envelopes replay silently. | Add trusted monotonic versions/state. |
| Assuming rollback scripts can always reuse old keys. | Old key may be revoked, leaked, or exhausted. | Document strict rollback rules; favor roll-forward. |
| Neglecting negative admin-privilege tests. | Separation of duties broken silently. | Add negative IAM/key-policy tests. |
| Signing GO despite open safety failures. | Cryptographic flaws hit production. | Enforce hard No-Go gates and Security sign-off. |
| Discarding test evidence and correlation IDs. | Root-cause analysis stalls post-rollout. | Persist test reports, provider refs, and audits. |
| Testing key destruction while backups still rely on it. | Loses historical readability. | Use test-only keys, dependency prechecks, dry-runs. |

## 25. Pre-Sign-Off Go/No-Go Checklist

1. **Trigger and scope:** Is rotation time-, count-, volume-, or incident-driven? Which key types, tenants, and regions apply?
2. **Key identifiers:** Are actual old/new key IDs, material lineage, and policy versions recorded?
3. **Approvals:** Did Key Owner, Security, SRE, and Business stakeholders acknowledge residual risks?
4. **Test environment:** Do KMS/HSM, IAM, and crypto formats faithfully match production?
5. **Test data:** Are only synthetic plaintexts, test-only keys, and isolated fixtures used?
6. **Baseline:** Do historical decrypts, signature verifications, and HMAC validations pass?
7. **New key:** Do algorithm, key purpose, entropy/provider attributes, states, and grants match policy?
8. **Denied paths:** Are export, deletion, policy tampering, and cross-tenant unwraps blocked?
9. **Envelope compatibility:** Do actual key refs, wrapped DEKs, AAD, nonces, tags, and versions align?
10. **DEK rotation:** Do new writes use fresh DEKs, fresh nonce domains, and updated usage ledgers?
11. **KEK rotation:** Does rewrap preserve payloads when intended while keeping older wrapped DEKs recoverable?
12. **Signing rotation:** Did v2 public keys/JWKS/certificates publish before new signing began?
13. **HMAC rotation:** Do dual-verify flows enforce bounded TTLs, anti-replay, and scoped keys?
14. **Multi-version readers:** Do readers handle every supported legacy/new schema properly?
15. **Cache behavior:** Are stale aliases, DEKs, and JWKS handled per rollout plans?
16. **Concurrency:** Were in-flight writes, retries, timeouts, CAS/fencing, and dual-controller races tested?
17. **Nonce uniqueness:** Are key–nonce pairs unique across restarts, clones, and failovers?
18. **Usage bounds:** Are hard call/byte/time caps unbypassable?
19. **Old-key new use:** Are zero unapproved `Encrypt/Sign/Wrap` calls reaching old keys post-cutoff?
20. **KMS semantics:** Were `DisableKey`, auto-rotation, and grants verified against test keys?
21. **Negative crypto:** Do wrong keys, AAD, tags, ciphers, and tenants fail cleanly?
22. **Anti-rollback:** Do expected current versions derive from trusted registries rather than envelope metadata alone?
23. **Multi-region:** Are replica keys, policies, grants, trust stores, data, and cutover epochs ready?
24. **DR:** Can historical data restore **with primary offline** without resetting usage state?
25. **Fault injection:** Do KMS outages, network splits, partial commits, and registry lag behave safely?
26. **Rollback policy:** Are binary revert, routing revert, and crypto state separated, banning unsafe key reuse?
27. **Logs/audits:** Do actor, key ID, event, outcome, and policy version appear without raw secrets?
28. **Metrics:** Are canary errors, latency/SLOs, old-key ops, and migration backlogs monitored?
29. **Retention:** Are backups, legal holds, and offline consumers needing old keys inventoried?
30. **Destruction:** Are zero destructive actions run on production keys lacking dependency clearance and approvals?
31. **Evidence:** Are test logs, provider refs, and security sign-offs archived securely?
32. **Open issues:** Are all safety failures closed or governed by formal risk exceptions?
33. **Rollout:** Do production canaries include kill switches, on-call owners, and forward-fix runbooks?
34. **Post-cutover:** Are post-rollout observation and historical-use reviews scheduled and owned?

## 26. Self-Check Questions

1. Why is a passing KMS `RotateKey` call insufficient proof of production readiness?
2. Within rotation, how does **safety** differ from **availability** and **recoverability**?
3. Which records should pre-cutover test fixtures include?
4. How do **DEK**, **KEK/rewrap**, and **signing key** rotations differ?
5. Why can KEK rewrapping leave payload ciphertexts and tags untouched?
6. Why cannot rewrapping restore security after DEK exposure or nonce reuse?
7. Why might binding `actualKekRef` inside data AAD break payload-preserving rewrap?
8. Does KMS `DisableKey` always block only new protection?
9. How do you verify old writers stopped using the actual old key ID rather than trusting alias status alone?
10. How must a caller holding KMS `Decrypt` yet lacking business authorization on an invoice be handled?
11. Why must suites include wrong-tenant, wrong-AAD, tampered ciphertext, and wrong wrapped-DEK tests?
12. Do AEAD tags catch replays of valid older envelopes? Which extra state is needed?
13. Why must JWT signers publish public key v2 prior to signing v2 tokens?
14. For HMAC, why shouldn't receivers maintain v1/v2 overlap forever?
15. If a hard usage cap expired, may traffic roll back to the old key when v2 hits trouble?
16. Once JWTs are signed under v2, what breaks if app binaries roll back blindly?
17. What conflict arises if two controllers trigger rotation simultaneously at a soft threshold?
18. How do DEK/alias/JWKS caches impact consistency and cutoff timing?
19. Under active-active multi-region writes, which tests detect nonce-collision risks on shared DEKs?
20. When restoring an older DB snapshot, which cryptographic states must never roll back with the database?
21. Why doesn't a ciphertext backup existing guarantee data recovery?
22. During a post-cutover KEK-v2 outage, why is falling back to KEK-v1 potentially forbidden?
23. What did this lesson's Java 17 test harness prove about AES-GCM tags and rewrapping?
24. Which KMS/HSM traits cannot be proven by mocks and demand real provider integration tests?
25. Write Given/When/Then criteria for "old KEK blocks new wraps while permitting historical unwraps."
26. Identify the five most critical **No-Go safety conditions** for a payment service.
27. When key-v1 leaks, why is rolling forward often mandatory over rolling back?
28. What evidence proves zero new `Sign` operations occurred under the old key after cutoff?
29. Why shouldn't the role creating new keys automatically hold permission to delete old keys?
30. Design a test plan covering **AES-GCM envelope encryption + JWT signing + DR region**, spanning happy paths, negative tests, chaos, and Go/No-Go gates.

**Key takeaway:** **Pre-production rotation testing must prove the safety of the full key transition journey**: verifying historical baselines, provisioning and scoping new keys, publishing metadata/trust prior to cutover, writing/signing new data with exact new versions, denying post-cutoff old-key writes, preserving policy-compliant legacy reads/verifies, and recovering cleanly under faults. **AEAD/AAD, KMS/HSMs, IAM, nonce uniqueness, atomic cutovers, caches, backups, DR, auditing, and Go/No-Go evidence** all belong in scope. **Never destroy keys merely because rotation finished**, never roll back onto compromised or usage-exhausted keys, and never declare GO while unresolved safety failures persist.

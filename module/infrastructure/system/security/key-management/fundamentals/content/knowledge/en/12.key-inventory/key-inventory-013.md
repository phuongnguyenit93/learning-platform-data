# Version and Predecessor – Tracking Key Versions and Lineage in Cryptographic Inventories

**Version** and **predecessor** are two concepts enabling a **key inventory** to record accurately **which key material was used, which version it replaced, and which systems or data still depend on older versions**. Upon rotation, a new key may be provisioned for new encryption or signing operations while its predecessor remains governed under controlled rules to decrypt historical data or verify past signatures.

In the **Key inventory** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, tracking version and predecessor underpins the **create → provision → store → use → rotate → revoke → destroy** lifecycle. These two fields connect symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing to prevent **wrong-key usage, post-rotation data loss, or continued trust in compromised keys**.

> **Core point:** Version identifies **which generation of key material** is referenced; predecessor captures the **direct succession relationship within a system-defined replacement chain**. Both are **governance metadata**—they neither guarantee key strength by themselves, constitute secrets, nor imply the new key was cryptographically derived from the old key.

## 1. Why Does a Key Inventory Need Version and Predecessor?

Suppose Billing Service uses **KEK v3** in KMS to wrap 50,000 DEKs for invoice records. Upon creating KEK v4, the system must answer:

- Which version is **permitted to wrap new DEKs**?
- Which DEKs remain protected under **KEK v3**, including in backups?
- **Does KEK v4 replace v3, or belong to a separate key group?**
- If v3 is disabled, can running services still **unwrap** legacy records?
- If v4 is suspected compromised, must v4 and which other versions be investigated?
- Can you prove **who approved and when** the transition from v3 to v4?

With only an alias `billing-kek-current`, these questions are hard to answer because the alias has already shifted from v3 to v4. Inventory must store **immutable version identifiers, predecessor links, per-version states, and remaining data dependencies**.

Another example: Payment Service rotates its signing key from **S1** to **S2**. Once S2 signs new events, Ledger Service may still need to verify older events with **public key S1** within an authorized window. Dropping S1 from all trust stores too early rejects valid historical events; trusting S1 indefinitely after private-key compromise lets attackers pass forged signatures.

**Version and predecessor separate two distinct questions:** which key **is preferred for new operations**, and which key **is still needed for historical operations**.

## 2. Four Commonly Confused Identification Layers

A key management system often uses **logical key**, **key object**, **material version**, and **alias** simultaneously.

| Concept | Example | Characteristics |
| --- | --- | --- |
| **Logical key family** | `billing-invoice-kek` | Group of keys sharing purpose, owner, and business scope; governance-defined. |
| **Provider key object** | KMS/HSM ID or resource URI | Provider-managed object; may hold multiple internal material versions or spawn new objects per rotation. |
| **Key material version** | `v3`, `v4`, or an immutable version ID | Identifies a specific **generation of cryptographic material**; critical for data and usage forensics. |
| **Alias / current pointer** | `billing-kek-current` | Convenient pointer to the key/version used for new operations; changes target over time. |

**There is no universal versioning convention across all KMSes.** Some providers rotate material internally under one key ID and decrypt old ciphertexts automatically; others mint a new key object or expose version IDs explicitly. Inventory should persist the **exact immutable identifiers the provider actually exposes**, plus an internal **logical version** where helpful, while clearly distinguishing the two layers.

### 2.1. Example Records Over Time

| Illustrative Effective Phase | Logical Family | Material Version | Predecessor | Used for New Operations? |
| --- | --- | --- | --- | --- |
| Initial phase | `billing-invoice-kek` | `v1` | None | Yes, while v1 is active. |
| After rotation 1 | `billing-invoice-kek` | `v2` | `v1` | Yes, once v2 activates. |
| After rotation 2 | `billing-invoice-kek` | `v3` | `v2` | Yes, once v3 activates. |
| Current phase | `billing-invoice-kek` | `v4` | `v3` | Yes, once v4 is active and cut over. |

When v4 activates, v1–v3 do not vanish. They may persist for **historical decrypt/unwrap/verify**, or transition to revoked/disabled per incident policy. **State** is an independent governance dimension, never inferred purely from version numbers.

### 2.2. Version Does Not Measure Algorithm Strength

**v4 is not inherently stronger than v3:** a new version could be generated from a misconfigured RNG, receive overly broad permissions, or use a weak algorithm. Assess security from **algorithm, key size, key usage, custody, access policy, provenance, and known exposure**.

Likewise, `AES-256` states algorithm and key size yet **does not specify DEK version**. Two AES-256 DEKs remain completely distinct key material.

## 3. What Is Predecessor and How Does It Differ from Dependency?

**Predecessor** is a **directed historical link** from a newer key version to the **immediately preceding version in the same replacement chain** defined by the application.

~~~mermaid
flowchart LR
    V1["KEK v1"] --> V2["KEK v2"]
    V2 --> V3["KEK v3"]
    V3 --> V4["KEK v4: active"]
~~~

Read chronologically: **v4's predecessor is v3**, v3's is v2, and v2's is v1. This records **operational replacement lineage**; it does not mean v4 was derived via KDF from v3.

**Distinguishing predecessor from other relationships:**

| Relationship | Example | Meaning |
| --- | --- | --- |
| **PREDECESSOR_OF / SUCCESSOR_OF** | `v3 → v4` | Version history and key replacement chain. |
| **WRAPS / WRAPPED_BY** | `KEK v4 → DEK-A` | Which key material protects which key. |
| **ENCRYPTS / ENCRYPTED_BY** | `DEK-A → invoice-2026` | Which data is encrypted under which key. |
| **SIGNS / VERIFIED_BY** | `signing S2 → event-batch` | Which private key signed a record and which public key verifies it. |
| **TRUSTS** | `Ledger Service → signing S1` | Which public keys a consumer still accepts. |
| **OWNED_BY** | `KEK v4 → Billing Security` | Governance accountability, not a cryptographic relation. |
| **REPLICATED_TO / BACKED_UP_IN** | `wrapped DEK → archive` | Which copies still depend on ciphertexts/keys. |

**A key can have a predecessor yet zero recorded data dependencies.** Conversely, an active KEK can wrap thousands of DEKs with no predecessor if it is the family's first version.

### 3.1. Must Predecessor Always Be Version `n − 1`?

**Not as a universal rule.** Organizations enforcing sequential integers over **one linear chain** may use `n → n+1`. In practice, however:

- Provider-issued version IDs may be UUIDs or non-numeric strings.
- A staged test version may **never have activated**.
- A migration may jump to a **new key object** with a different versioning scheme.
- Rollbacks may revert to a previously trusted version; pointing an alias back **does not mint new key material**.
- Post-incident recovery can create **branches or parallel generations** requiring distinct governance.

Predecessor must therefore be an **explicit reference to the prior record**, never calculated by subtracting 1 from a version integer. If your model requires a strict linear chain, **enforce that invariant explicitly** rather than assuming it holds.

### 3.2. Branches, Rollbacks, and Migrations

Some organizations adopt a **graph lineage model** instead of a linked list:

~~~mermaid
flowchart TD
    A["v1: initial"] --> B["v2: production"]
    B --> C["v3: planned rotation A"]
    B --> D["v3b: recovery plan B"]
    C --> E["v4: chosen replacement"]
    D --> E
~~~

When **two predecessor branches** converge into one node, a single `predecessor` field cannot describe full history. Use typed **lineage edges**, or keep one primary chain plus `migrationFrom/relatedVersions`. Never force arbitrary migration links into direct predecessor fields.

**Rolling back an alias** from v4 to v3 does not make "v3 the successor of v4." Record **alias history / activation events** rather than rewriting key-material generation history.

**Practical simplification for most services:** give each logical family **one active branch for new operations**, immutable versions, **single-step predecessors**, and dedicated rollback/migration event logs. Expand into a full DAG only when business needs demand it.

## 4. Metadata for Describing Version and Predecessor

A key inventory record can include:

| Illustrative Field | Purpose | Recommended Constraints |
| --- | --- | --- |
| **familyId** | Groups keys sharing owner, scope, and purpose. | Never shared across unrelated tenants or environments. |
| **materialVersionId** | Immutable identifier of key material. | Unique within defined family/provider scope. |
| **providerKeyRef** | Real reference inside KMS/HSM. | Verified against provider with controlled read access. |
| **predecessorRef** | Key record directly replaced by this version. | Must exist or carry verified migration state; forbid cycles. |
| **algorithm / keyUsage** | AES/Ed25519/RSA..., WRAP/UNWRAP/SIGN... | Explicit version-transition and purpose rules. |
| **createdAt / activatedAt / retiredAt** | Lifecycle timestamps. | Separate creation time from traffic cutover time. |
| **lifecycleState** | PREPARED, ACTIVE, RETIRED, REVOKED... | Never inferred from version number; updated via approved workflows. |
| **custody / exportability** | Private/secret storage location and protection boundary. | Never record secret bytes in inventory. |
| **rotationReason / approvalRef** | Why rotated and who approved. | Audit trail with separation of duties. |
| **dependencies** | Ciphertexts, wrapped DEKs, consumers, backups. | Reconciled from authoritative sources, not blind counts. |
| **observationSource / observedAt** | Data provenance and freshness. | Separate observed state from attested state. |

Illustrative **simulated** metadata document:

~~~yaml
familyId: billing-invoice-kek
materialVersionId: v4
providerKeyRef: "kms://prod/billing/keys/kek-v4"
predecessorRef:
  familyId: billing-invoice-kek
  materialVersionId: v3
algorithm: AES-256
keyUsage: [WRAP, UNWRAP]
owner: billing-security
environment: production
state: ACTIVE
createdAt: "2026-11-18T08:00:00Z"
activatedAt: "2026-11-20T10:00:00Z"
rotation:
  reason: scheduled-cryptoperiod
  approvalRef: "change-request-example"
dependencies:
  wrappedDekIndexRef: "metadata://billing/dek-index"
observation:
  source: verified-kms-metadata
  observedAt: "2026-11-28T00:00:00Z"
~~~

This is **not a specific vendor's schema**. A KMS may return only a key ID and current state; never fabricate `materialVersionId` or pretend the provider exposes full generational mappings when it does not. Where details are absent, record **unknown/not exposed** alongside evidence references instead of asserting unverified lineage.

**Never place KEKs, DEKs, or private keys in inventory YAML.** Store only metadata and authorized references; even paths, owners, and dependency graphs are sensitive and merit RBAC.

## 5. Invariants to Maintain When Building a Version Chain

Never treat predecessor as an unconstrained text field editable by callers. Enforce invariants to prevent bugs and tampering:

1. **Immutable identity:** once created, `materialVersionId` and `familyId` never mutate arbitrarily.
2. **No self-reference:** a version cannot be its own predecessor.
3. **Acyclic:** `v2 → v3 → v4` must never loop back from v2 to v4.
4. **Scope consistency:** predecessor belongs to the same logical family, owner, tenant, and environment unless an approved migration explicitly spans boundaries.
5. **Clear replacement semantics:** clarify which role the successor takes over (new SIGN, new ENCRYPT, new WRAP) without implicitly granting unrelated operations.
6. **Single active write pointer:** under linear-chain policies, at most one version is designated for new creations at a given instant.
7. **Never overwrite history:** never reassign a version ID to different key material or erase prior transition audits.
8. **Source integrity:** only authorized actors/pipelines may register successors and flip the current pointer.
9. **Dependent-data binding:** ciphertext/signature metadata must resolve the exact version or use provider-guaranteed historical decryption/verification.
10. **Concurrency safety:** two rotation jobs starting from the same predecessor must never race to overwrite the current pointer unpredictably.

### 5.1. Why Idempotency and Compare-and-Swap Matter

Suppose two workers simultaneously detect **KEK v4** needs rotation. Worker A creates successor **v5a**; Worker B creates **v5b**. If both overwrite the `current` alias unchecked, services interleave new writes across two keys with conflicting approvals.

Solutions include:

- **Idempotency keys** per rotation plan so retries do not spawn redundant versions.
- **Optimistic concurrency / compare-and-swap (CAS):** switch `current` from v4 to v5 only if `current` **still equals v4**.
- **Transactions or compensating workflows:** because inventory metadata, KMS policies, and trust stores rarely share one atomic transaction, use explicit **PREPARED/ACTIVATING** states for observability and recovery.
- **Full auditing:** log proposer, plan ID, source/target versions, cutover timestamp, and outcome.

**Never update `current` before the successor is ready for production traffic.** For signing keys, verify verifiers hold the new public key; for KEKs, confirm apps hold permissions on the new version and legacy recovery paths work.

## 6. Version Transitions in Envelope Encryption

In **envelope encryption**, data is encrypted with a **DEK** (typically AES-GCM), while the DEK is protected by a **KEK** in KMS/HSM. Two independent version chains can evolve simultaneously.

~~~mermaid
flowchart TD
    K3["KEK v3: predecessor"] --> K4["KEK v4: active"]
    K3 -. "rewrap DEK-A" .-> WK4["DEK-A wrapped under KEK v4"]
    K4 --> WK4
    D1["DEK-A v1"] --> C1["Historical invoice ciphertexts"]
    WK4 --> D1
    D1 --> D2["DEK-A v2: DEK replacement"]
    D2 --> C2["Re-encrypted ciphertexts"]
~~~

This illustrates two **distinct** transitions:

- **KEK rotation / DEK rewrap:** DEK-A v1 can **keep its secret value**; only the DEK's wrapper moves from KEK v3 to KEK v4. Payloads encrypted under DEK-A v1 **normally need no re-encryption**.
- **DEK rotation:** DEK-A v2 introduces **fresh key material**; replacing old data protection requires **re-encrypting/migrating ciphertexts** per plan. Simply updating a DEK alias or editing version metadata without touching ciphertexts is broken.

**KEK v4's predecessor is KEK v3**, not DEK-A v1. `KEK v4 WRAPS DEK-A v1` is a separate dependency edge; **DEK-A v2's predecessor** (if tracked as a family) is DEK-A v1.

### 6.1. What Ciphertexts Must Carry

Encrypted records or linked metadata need enough context for deterministic decryption, such as:

- **Algorithm/mode:** AES-GCM and parameters.
- **Nonce/IV and authentication tag** per format.
- **DEK ID/material version** or reference to an object carrying decryption metadata.
- **Wrapped DEK** and **KMS key reference/version** where required by protocol/provider (some KMS blobs embed internal version metadata).
- **AAD/encryption context** plus integrity protection for context-sensitive attributes.
- **Schema/format version** so old and new code interoperate smoothly during cutovers.

**Not every KMS lets or requires applications to select an explicit material version on decrypt.** Some vendors resolve the right historical version directly from the ciphertext blob. Inventory must capture **actual observable lineage** rather than assuming every ciphertext exposes a separate provider version to app code.

### 6.2. Dual-Read and Single-Write

During migration windows, a standard pattern is:

1. **Single-write:** all new records encrypt/wrap using the active current version.
2. **Dual-read or multi-version read:** readers still resolve legacy versions from metadata or provider capabilities.
3. **Background migration/rewrap:** incrementally move records off predecessor versions.
4. **Reconciliation:** inventory identifies which ciphertexts, archives, and backups still rely on predecessors.
5. **Retire then destroy:** revoke old write/read grants and destroy material only after resolving recovery, retention, and incident checks.

**Dual-read does not mean "try every secret key until one decrypts."** Always look up verified key references and versions; blind trial decryption breaks least privilege, muddies audits, and widens Decrypt API abuse surfaces.

### 6.3. Risks When a Predecessor Leaks

If **DEK v1 leaked**, rewrapping **that same DEK v1** under KEK v4 does not re-secure old ciphertexts. Provision **DEK v2 and re-encrypt** sensitive data.

If **KEK v3 is suspected compromised**, determine which DEKs could have been extracted or unwrapped via v3, who called Unwrap, and which historical copies remain. Minting KEK v4 is part of containment—**it does not undo past exposure**.

## 7. Version and Predecessor for Digital Signing Keys

For Ed25519/ECDSA/RSA-PSS signing keys, **version chains** transition signers onto new key pairs while keeping verifiers aligned.

~~~mermaid
sequenceDiagram
    participant K as KMS / Key registry
    participant S as Payment Service
    participant V as Ledger Service
    K->>K: Generate signing key S2, predecessor S1
    K->>V: Publish public key S2 over trusted channel
    V->>K: Confirm trust policy / S2 Verify readiness
    K->>S: Cut over signer to S2
    S->>V: New event + signature + key ID S2
    V->>V: Verify using authenticated public key S2
    Note over V: S1 may stay valid for old events per policy
    K->>K: Retire Sign on S1, assess revocation/destruction
~~~

**Key ID/`kid`** helps verifiers choose the **right key inside a trusted key set**, yet **never establishes trust alone**. Verifiers must still validate issuer, algorithm, audience, purpose, expiry, and public-key origin (e.g., trusted JWKS, certificates, or registries).

**Important nuance:** Destroying **private signing key S1** does not mathematically stop public key S1 from verifying past signatures. Whether **a signature under S1 remains acceptable** depends on revocation status, signing timestamp, certificates, time evidence, and business policy.

### 7.1. Never Derive Trust Policy Solely from Predecessor

Avoid rules like "if S2 is trusted, automatically trust every predecessor of S2." A predecessor could be **compromised**, use a banned algorithm, or exceed its lifetime. A valid successor never rehabilitates a compromised predecessor.

Trust policy must explicitly state:

- Which version is **allowed to sign new data**.
- Which versions remain **allowed to verify historical records**, under what bounds and conditions.
- Which versions are **fully revoked** or restricted strictly to specific timestamped historical evidence.
- Which consumers still hold old public keys and which versions they have synced.

## 8. Versions Across KMS/HSM and Multi-Provider Environments

KMS/HSMs handle versioning differently:

| Model | Characteristics | Appropriate Inventory Design |
| --- | --- | --- |
| **One key object, internal material generations** | Provider auto-rotates internally and handles legacy decryption transparently. | Track key object + version/rotation metadata **only as exposed**; never invent internal version IDs. |
| **New key object per rotation** | Alias/current pointer switches from old object to new object. | Use a **logical family** linking predecessor across distinct provider key objects. |
| **HSM slot/label + object ID** | Identifiers tied to device/cluster and backup topology. | Record HSM-scoped immutable references; distinguish mutable labels. |
| **BYOK / imported key material** | Externally generated/imported material with custom lifecycles. | Track provenance, exportability, expiry, and rotation/backup differences vs. provider-generated keys. |
| **Cross-region / cross-provider migration** | Data and key references change namespaces. | Use explicit migration edges or approved predecessors with transparent mappings. |

**Never force apps to read raw keys to compute versions.** Public-key fingerprints are safe public metadata, yet for symmetric keys, never call `ExportKey` or hash raw secrets just for identification. Rely on **provider key IDs, authoritative versions, and verified registries**.

A **KMS non-exportable key** curbs material extraction, yet cannot stop an over-privileged service from abusing **Sign/Decrypt/Unwrap** APIs. Inventory must track **policies and authorized principals**, not just versions.

## 9. Java 17: Modeling a Key Version Chain and Safe Current Cutover

This example manages **metadata only** within a logical family—it never creates, exports, encrypts, or copies key material. It illustrates:

- Every version holds an **immutable identifier** and **direct predecessor**.
- A successor can only be staged when its predecessor **is currently active**.
- Successors start in **PREPARED**, barred from new traffic.
- **Activate** flips `current` only if the expected predecessor still holds; the old version becomes **RETIRED** for policy-governed historical use.
- Older version records remain lookup-addressable by ID even after the `current` pointer advances.

~~~java
import java.time.Instant;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public class KeyVersionInventoryDemo {
    enum State { PREPARED, ACTIVE, RETIRED, REVOKED }

    record KeyRef(String family, int version) {
        KeyRef {
            if (family == null || family.isBlank() || version < 1) {
                throw new IllegalArgumentException("Invalid key reference");
            }
        }
    }

    record KeyRecord(KeyRef ref, KeyRef predecessor, String custodyRef,
                     String purpose, State state, Instant createdAt) {
        KeyRecord withState(State next) {
            return new KeyRecord(ref, predecessor, custodyRef,
                    purpose, next, createdAt);
        }
    }

    static final class Inventory {
        private final Map<KeyRef, KeyRecord> records = new HashMap<>();
        private final Map<String, KeyRef> current = new HashMap<>();
        private final Map<String, KeyRef> prepared = new HashMap<>();

        synchronized void registerFirst(String family, String custody,
                                        String purpose) {
            if (current.containsKey(family)) {
                throw new IllegalStateException("Family already exists");
            }
            KeyRef first = new KeyRef(family, 1);
            records.put(first, new KeyRecord(
                    first, null, custody, purpose, State.ACTIVE, Instant.now()));
            current.put(family, first);
        }

        synchronized KeyRef prepareSuccessor(KeyRef expectedPredecessor,
                                             String newCustodyRef) {
            if (!expectedPredecessor.equals(
                    current.get(expectedPredecessor.family()))) {
                throw new IllegalStateException("Current version changed");
            }
            if (prepared.containsKey(expectedPredecessor.family())) {
                throw new IllegalStateException("Rotation already prepared");
            }
            KeyRecord old = records.get(expectedPredecessor);
            if (old == null || old.state() != State.ACTIVE) {
                throw new IllegalStateException("Predecessor is not active");
            }

            KeyRef next = new KeyRef(
                    expectedPredecessor.family(),
                    expectedPredecessor.version() + 1);
            if (records.containsKey(next)) {
                throw new IllegalStateException("Version already reserved");
            }
            records.put(next, new KeyRecord(
                    next, expectedPredecessor, newCustodyRef,
                    old.purpose(), State.PREPARED, Instant.now()));
            prepared.put(next.family(), next);
            return next;
        }

        synchronized void activate(KeyRef successor,
                                   KeyRef expectedPredecessor) {
            KeyRecord next = records.get(successor);
            if (next == null || next.state() != State.PREPARED
                    || !Objects.equals(next.predecessor(), expectedPredecessor)
                    || !Objects.equals(current.get(successor.family()),
                                       expectedPredecessor)
                    || !Objects.equals(prepared.get(successor.family()),
                                       successor)) {
                throw new IllegalStateException("Invalid rotation state");
            }

            // Simulates single-process CAS. Production requires durable
            // transactions/CAS + KMS policy sync and consumer readiness.
            records.put(expectedPredecessor, records.get(
                    expectedPredecessor).withState(State.RETIRED));
            records.put(successor, next.withState(State.ACTIVE));
            current.put(successor.family(), successor);
            prepared.remove(successor.family());
        }

        synchronized KeyRef currentForNewUse(String family) {
            return current.get(family);
        }

        synchronized KeyRecord historical(KeyRef ref) {
            // Metadata lookup only; Decrypt/Verify still requires policy checks.
            return records.get(ref);
        }
    }

    public static void main(String[] args) {
        Inventory inventory = new Inventory();
        inventory.registerFirst(
                "billing-kek", "kms://prod/billing/kek-v1", "WRAP_UNWRAP");

        KeyRef v1 = inventory.currentForNewUse("billing-kek");
        KeyRef v2 = inventory.prepareSuccessor(
                v1, "kms://prod/billing/kek-v2");
        System.out.println("Before activate: " +
                inventory.currentForNewUse("billing-kek")); // v1

        // In production: verify v2 readiness, KMS permissions,
        // consumer readiness, and data plans prior to activating.
        inventory.activate(v2, v1);
        System.out.println("After activate: " +
                inventory.currentForNewUse("billing-kek")); // v2
        System.out.println("v2 predecessor: " +
                inventory.historical(v2).predecessor());    // v1
        System.out.println("v1 state: " +
                inventory.historical(v1).state());          // RETIRED
    }
}
~~~

### 9.1. Why Doesn't This Example Call Decrypt or Destroy?

`RETIRED` here is strictly metadata: live policy might allow **historical UNWRAP**, or block everything immediately during an incident. **Never derive cryptographic permissions solely from a Java enum** while bypassing ACLs and live KMS/HSM state.

Furthermore, single-process `synchronized` and `HashMap` cannot protect against concurrent writers across instances, mid-step crashes, network retries, consumer race conditions, or lagging KMS policy propagation. Production requires **idempotency keys, DB-level CAS/revisions**, durable event logs, access policies, and crash-recoverable rotation orchestration.

### 9.2. Additions Needed for Real Deployments

- **Separate permissions for PREPARE, APPROVE, ACTIVATE, and DESTROY.**
- Record `rotationRequestId`, actor, reason, approval, expected old/current, and timestamps.
- Use verified `providerKeyRef` from KMS rather than caller-supplied paths.
- Validate successor **owner, tenant, environment, key usage, and algorithm** before activation.
- Enforce **multi-node safe current-pointer updates** with tamper-evident auditing.
- Provide **rollback procedures** on activation failure without altering already-recorded predecessor lineage.
- Link **ciphertexts/DEKs/signing consumers** to confirm readability and traffic cutover.
- Never auto-destroy the predecessor simply because the successor activated.

## 10. Auditing Versions and Tracing Rotation Events

Inventories must retain the full event sequence, not merely the latest state.

| Event | Fields to Record | Risks to Avoid |
| --- | --- | --- |
| **KeyCreated / KeyImported** | Key ref, owner, algorithm, purpose, origin, timestamp, actor. | Never log private/secret key material. |
| **VersionRegistered** | Material version, predecessor, approval, provenance. | Never let confirmed predecessors be edited later. |
| **RotationPrepared** | Old/new refs, plan, consumer status, request ID. | Never treat `PREPARED` as `ACTIVE`. |
| **TrustPublished / ConsumerReady** | Signing public key/cert and verified consumer readiness. | Registration alone does not prove public key trustworthiness. |
| **VersionActivated** | CAS expected/current, old/new, actor, timestamp, policy revision. | Prevent two concurrent successors both becoming current. |
| **KeyRetired / Disabled / Revoked** | Reason, impact scope, historical read/verify policy. | Never conflate retire with destroy or revoke. |
| **Rewrap / ReencryptProgress** | Processed counts, remaining backlog, reconciliation source. | Never write plaintext/DEKs into audit logs. |
| **KeyDestroyed** | Destruction evidence, inventoried copies and dependencies, approval. | Never report destroyed simply because an inventory row was deleted. |

Maintain **append-only or tamper-evident event history**, strictly limiting who can modify lineage. If a record is deleted or a predecessor swapped, forensics must recover prior values and the acting identity.

**Key timelines span more than one clock:** `createdAt`, `approvedAt`, `activatedAt`, `firstUsedAt`, `retiredAt`, and `destroyedAt` all differ. For signing keys, signing time and certificate/policy validity windows are separate dimensions too.

## 11. Operational Scenarios to Handle

### 11.1. Predecessor Destroyed While Backups Remain

**Scenario:** Inventory keeps only active KEK v4; predecessor v3 was destroyed after live DEKs rewrapped, yet older snapshots still hold DEKs wrapped only under v3.

**Impact:** Restoring a snapshot fails to **unwrap DEKs**, causing permanent data loss.

**Defense:** Prior to destruction, inventory **backups/replicas/archives**, execute restore drills, verify retention policies, and run migration/rewrap plans. **Never assume migrating live data migrates every backup copy.**

### 11.2. New Signing Key Used Before Verifiers Update

**Scenario:** Payment Service switches from signing key S1 to S2 right after creation; Ledger Service holds only public key S1.

**Impact:** Valid signatures fail verification at Ledger due to missing trust mapping or key version.

**Defense:** **Publish and confirm consumer readiness for public key S2 first**, then activate signing on S2. Check issuer, key usage, algorithm, and audience; keep S1 verifiable during transition per policy.

### 11.3. Two Pipelines Mint Competing Successors

**Scenario:** From v4, two pipelines create v5a and v5b. With only an integer `version=5`, inventory cannot tell which key material is live.

**Defense:** Assign **immutable material IDs** per key, idempotency, CAS, approvals, and branch controls. If valid forks ever occur, model lineage cleanly to support **related versions** without assuming one predecessor tells all.

### 11.4. Deleting an Alias Mistaken for Destroying a Key

**Scenario:** An admin deletes alias `billing-kek-current`, while the KMS key object and older material versions survive intact.

**Impact:** Alias-dependent apps error out, yet key material remains un-erased. Conversely, deleting an inventory row never destroys HSM private keys.

**Defense:** Distinguish **alias updates, permission disables, scheduled key deletion, crypto-shredding, and destruction evidence**—each carries distinct effects and prerequisites.

### 11.5. Migrating Algorithms or KMS Providers

**Scenario:** Moving from RSA signing to Ed25519, or moving a KEK from KMS A to KMS B.

**Defense:** Create a **logical successor** for the purpose while capturing **migration type**, old/new algorithms and providers, consumer compatibility, key import/export rules, and rewrap/re-encrypt flows. Never assume a successor can decrypt predecessor ciphertexts or verify signatures with identical APIs/encodings.

## 12. Common Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Storing only `current` alias instead of used version | Cannot locate keys for historical decrypt/verify | Persist immutable material version/ref and compatibility policy |
| Inferring predecessor as `version − 1` | Breaks on gaps, rollbacks, UUID versions, migrations | Store explicit predecessor links verified from sources |
| Confusing predecessor with DEK-wrapping key | Corrupts dependency graphs; risks deleting wrong KEK/DEK | Separate `SUCCEEDS`, `WRAPS`, `ENCRYPTS`, and `TRUSTS` edges |
| Using predecessor as secret to derive next key | Mixes governance metadata with crypto; risks weak keys | Generate fresh material via CSPRNG/KMS/HSM or approved KDFs |
| Letting callers edit predecessor/owner/version | Forged history, privilege escalation, hidden compromises | RBAC, invariant checks, tamper-resistant audits |
| Activating successor before consumers are ready | New signatures rejected; new data undecryptable | `PREPARED` → readiness checks → CAS activation |
| Treating active v4 as permission to destroy v3 | Breaks remaining ciphertexts, backups, or signed events | Reconcile dependency graph and retention pre-destruction |
| Only rotating/rewrapping KEK when DEK leaked | Old ciphertexts remain decryptable | Replace DEK and re-encrypt sensitive data |
| Trusting all predecessors automatically | Compromised/expired legacy keys stay trusted indefinitely | Per-version trust policies bounded by time and incidents |
| Reusing AES-GCM key and resetting nonce counter after alias flip | Catastrophic key+nonce collisions | Track nonces strictly per physical key material |
| Updating `current` via last-write-wins | Concurrent rotations overwrite and skew metadata | Idempotency, DB CAS/transactions, orchestration |
| Equating a KMS key ID with one material version | Misses provider-internal auto-rotation | Store logical family plus version where exposed; note gaps honestly |
| Assuming providers always decrypt by explicit version ID | Integration errors or broken lookups | Track actual provider API contracts and ciphertext formats |
| Deleting predecessor history upon retirement | Loses incident forensics and migration lineage | Retain lineage and metadata per retention rules |
| Omitting private-key custody and API permissions | Non-exportable keys still abused for unauthorized Sign/Decrypt | Least privilege, KMS/HSM policies, usage monitoring |

## 13. Version Lineage Design Checklist

Before implementing version and predecessor tracking in key inventory, check:

1. Does **logical family** clearly bind owner, environment, tenant, and key purpose?
2. Are **key object**, **material version**, and **alias** distinct across schema and APIs?
3. Does predecessor model **direct replacement** or broader migrations, and is that contract explicit?
4. When providers hide internal versions, does inventory record that gap honestly without inventing fake IDs?
5. Are **immutable identities, cycle prevention, and unintended-branch protections** enforced?
6. Do CAS/idempotency controls stop two pipelines from activating competing successors?
7. Are **PREPARED, ACTIVE, RETIRED, REVOKED/COMPROMISED, and DESTROYED** tracked separately per policy?
8. Do encrypted payloads and signatures carry exact key refs and schemes for historical processing?
9. In envelope encryption, is **KEK rotation/rewrap** separated from **DEK rotation/re-encrypt**?
10. For signing keys, do verifiers receive new public keys before signers switch to the successor?
11. Can you list all **ciphertexts, wrapped DEKs, certificates, tokens, releases, consumers, and backups** tied to a predecessor?
12. Are incident plans clear on **private key, DEK, vs. KEK compromise** without confusing material replacement and legacy data protection?
13. Do audits capture actor, approval, old/new refs, timestamps, and policy/current-pointer transitions?
14. Does destroying a predecessor require **recovery tests and retention clearance**, never version numbers alone?
15. Do documentation and alerts specify **source-of-truth** state from KMS/HSM/trust registries?

## 14. Self-Check Questions

1. How does version differ from **logical key family**, **provider key ID**, and **`current` alias**?
2. What does KEK v4's predecessor tell you? Does it prove KEK v4 was cryptographically derived from KEK v3?
3. Why isn't **predecessor necessarily `version n − 1`**?
4. How does predecessor differ from **WRAPS** or **ENCRYPTS** relationships?
5. Once an alias switches to v4, can v3 be purged immediately? Why or why not?
6. Why does **KEK rewrapping** typically avoid re-encrypting data, whereas **DEK rotation** typically requires it?
7. If DEK v1 leaked, is rotating the KEK enough to protect legacy ciphertexts?
8. Why should **public key S2** be published before switching the signer to S2?
9. After private signing key S1 is destroyed, what data lets the system verify historical signatures?
10. How should two workers racing to create a successor from the same predecessor be synchronized?
11. If a KMS hides internal version IDs, should the inventory fabricate IDs to look complete?
12. If v4 is revoked, do all predecessors automatically become trusted or untrusted?
13. What separates **alias rollback**, **registering a successor**, and **destroying key material**?
14. Is an inventory knowing only the current version sufficient to crypto-shred an old key safely?

**Takeaway:** **Version** pinpoints which generation of key material is governed; **predecessor** links that generation to the historical version it replaced. Together they help **key inventories** trace rotations, choose exact keys for new vs. legacy data, and manage impact across DEKs/KEKs, signatures, consumers, and backups. Still, **lineage never replaces key-usage policies, KMS/HSM protections, public-key authentication, access control, auditing, or live dependency inventories**. Only combining all of these lets you rotate, revoke, and destroy keys **without losing data or trusting unsafe keys**.

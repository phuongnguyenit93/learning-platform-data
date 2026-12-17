# Restore and Integrity Verification

## 1. Why Completing a Restore Does Not Mean the System Is Safe

When a system fails, suffers an attack, or loses data, operations teams often need to **restore** from snapshots, backups, or transaction logs. However, a tool reporting `Restore completed` only proves that a technical step finished. It **does not automatically prove** that the restored data is accurate, complete, untampered, application-consistent, that access rights remain valid, or that commands sent to external systems will not be executed twice.

Imagine an ordering platform with an Orders database, an invoice object store, a refund-request queue, and an identity service. A database snapshot is taken at 09:00; a refund transaction succeeds at the payment provider at 09:20; an admin account is disabled at 09:35; and a customer's contact details are deleted per policy at 09:40. When an incident hits at 10:00, restoring the 09:00 snapshot may:

- Restore the order record to its pre-refund state and cause a worker to **submit the refund request a second time**.
- **Re-enable an admin role or session** that was revoked after 09:00.
- Resurrect a customer record that was properly deleted.
- Leave references to invoices that no longer exist in object storage, or files with no corresponding database rows.
- Restore outdated data policies no longer aligned with current tenants or permissions.

The bytes can completely **match the backup's hash** while the system remains **wrong from a business or security standpoint**. Therefore, distinguish:

1. **Artifact integrity:** are restored bytes and metadata intact according to trusted evidence?
2. **Structural integrity:** are database structures, files, indexes, schemas, and data relationships valid?
3. **Transactional consistency:** do committed changes, logs, and the restore checkpoint form a consistent state?
4. **Business integrity:** do invariants around monetary amounts, inventory, statuses, transactions, and approval rights still hold?
5. **Security integrity:** have identities, authorizations, keys, tenant boundaries, and deletion policies been reconciled against current authoritative sources?
6. **Recovery integrity:** did the restore and promotion workflow use the right source, right target, right permissions, verifiable steps, and zero unintended side effects?

The lesson **"Restore and Integrity Verification"** belongs to the **Resilience and Recovery** chapter of module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**. Its contents align with module objectives: applying **least privilege**, **secure defaults**, **defense in depth**, and **fail-secure error handling**; identifying **trust boundaries**, reducing **attack surface**, and evaluating architectural decisions before implementation.

### Learning Outcomes

After this lesson, you can:

- Describe an **end-to-end restore workflow** with integrity verification gates before putting a recovered system into service.
- Identify the **sources of truth and assurance limits** of checksums, hashes, signatures, manifests, backup chains, and replicas.
- Perform controlled recovery of databases, object storage, queues, identity/authorization state, KMS, and external transactions.
- Design **quarantine, read-only validation, re-keying, replay/reconciliation, controlled promotion, and rollback** based on the threat model.
- Build a **positive/negative test matrix, failure injection, restore drills, and acceptance evidence** so a successful job is never mistaken for a correct system.

**Key takeaway:** *A restore is trustworthy only when integrity is proven for the exact scope and point in time, and security plus business constraints are verified before re-enabling side effects.*

## 2. Concepts to Distinguish in Recovery

| Concept | Question Answered | Cannot Prove on Its Own |
| --- | --- | --- |
| **Backup** | Does a recovery copy of the data exist? | That the copy is clean, has all dependencies, and keys work |
| **Snapshot** | Is there a point-in-time image of a volume/DB? | Multi-component application consistency |
| **Replica** | Is there a synchronous or near-synchronous copy? | Protection against accidental deletion, ransomware, or replicated corruption |
| **PITR** (*point-in-time recovery*) | Can data be reconstructed at a point in time from base + logs? | That all external systems rolled back to that same timestamp |
| **Restore** | Have data/artifacts been reconstructed at the target? | That the system is safe to accept production traffic |
| **Recovery** | Has business capability been restored to target objectives? | Automatic detection of discrepancies without acceptance checks |
| **Verification** | Was a specific piece of evidence or property checked? | Properties outside the scope of that check |
| **Reconciliation** | Has state across sources been compared and discrepancies resolved? | Absence of future races or new side effects |
| **Promotion/cutover** | Is the system allowed to take live load? | Correctness if security/business gates are missing |

A successful recovery may consist of **multiple conditionally succeeding steps**:

~~~text
Recovery point discovered
  -> Manifest and provenance verified
  -> Encrypted objects and log chain available
  -> Data restored into isolated target
  -> Structural integrity checked
  -> Transactional/business consistency checked
  -> Identity, authorization, deletion and secrets reconciled
  -> Safe external effects / queue replay checked
  -> Independent release approvals completed
  -> Traffic switched, monitored and rollback path retained
~~~

**RPO** (Recovery Point Objective) describes the maximum acceptable data loss; **RTO** (Recovery Time Objective) is the target duration to restore defined capability. Both must be pinned per asset and business requirement: **30-day backup retention does not guarantee a 30-minute RPO**, and restoring a DB in 10 minutes does not prove a 10-minute application RTO.

## 3. Choosing Integrity Scope: Bytes, Data, Transactions, or Behavior?

No single `verify_integrity()` command proves every layer. Each check has its own **scope, reference source, and false confidence**.

| Layer | Example Check | Evidence Allows Concluding | Limitations |
| --- | --- | --- | --- |
| **Byte integrity** | Hash/chunk checksum against trusted manifest | Payload matches expected digest | Digest could have been computed from already-tampered data |
| **Provenance** | Verify manifest signature, issuer, key version | Manifest was signed by a trusted key source | Compromised key or malicious producer can still sign bad data |
| **Archive integrity** | Headers, object counts, decompression, format version | File is structurally valid per format | Application schema and business logic are not yet proven |
| **DB structural integrity** | DB engine consistency check, constraints, indexes | Structure/relations checked per engine tooling | External systems and business semantics remain unproven |
| **Transactional integrity** | WAL/binlog continuity, checkpoints, commit sequences | DB checkpoint can be reconstructed consistently | Payment providers or queues do not share the DB transaction |
| **Referential integrity** | DB foreign keys, object references, cross-store consistency | Checked references exist and are valid | Data may be structurally valid yet semantically wrong |
| **Business integrity** | Ledger balances, order states, double-refund checks | Business invariants hold in tested set | Finite test coverage |
| **Security integrity** | Effective IAM grants, tenant checks, deletion/role revocations | Permissions/data lifecycle match reconciled policy | Policy/authority itself must also be trustworthy |
| **Operational integrity** | Canaries, error rates, idempotency, monitoring | Recovery flow behaves as expected under observation | Does not prove all future scenarios |

### Two Common False Conclusions

**Mistake 1 — "SHA-256 matches, so the database is clean."** A hash only compares bytes against a reference. If an attacker modified data *before backup*, the backup bytes will match a completely valid digest of malicious data.

**Mistake 2 — "DB CHECK PASSED, so we can turn on the Billing Worker."** The database may be structurally sound while missing a refund already processed by the provider after the DB snapshot. Starting the worker before **reconciliation and idempotency checks** can trigger duplicate transactions.

### Check Ordering

Put **low-impact, early-detecting, low-cost** checks first, followed by deep checks and promotion. Never skip security/business checks simply because hashes and schemas passed. A failure at an earlier layer can **halt or redirect** the workflow; there is no need to restore the whole system only to discover a missing key or invalid manifest.

## 4. Threat Model for Restore: Data Flows Can Bypass Production Permissions

Restoring is a flow **moving data and authority across multiple trust boundaries**. Beyond external attackers, consider compromised admin accounts, operator mistakes, compromised backup runners, faulty KMS policies, and poisoned artifacts.

| Threat | Example | Broken Invariant |
| --- | --- | --- |
| **Poisoned recovery point** | Backup contains a backdoor, fake admin user, or altered orders | Security/business integrity |
| **Backup tampering** | Objects, chunks, manifests, or log segments swapped | Artifact integrity |
| **Rollback attack** | Restoring a very old backup whose signatures remain valid | Freshness, revocation, deletion |
| **Wrong-target restore** | Copying multi-tenant DB into staging/public account | Confidentiality, tenant isolation |
| **Privilege reuse** | Restoring revoked secrets, keys, or roles | Identity/authorization integrity |
| **Cross-tenant extraction** | Tenant A requests "restore A only" yet reads full A/B/C snapshot | Data boundary |
| **Partial restore** | DB restored while object files/queues/indexes are missing | Structural/business consistency |
| **Replay/double execution** | Worker re-runs provider commands already completed | Financial integrity, idempotency |
| **Audit rollback** | Restoring audit storage from a snapshot missing recent events | Evidence integrity |
| **Control-plane compromise** | Operator self-approves, decrypts, and promotes | Separation of duties |
| **Key unavailability** | Vault intact but KMS decrypt key disabled/destroyed | Availability; restore cannot finish |
| **Availability sabotage** | Deleting/editing backup chains or exhausting storage | RPO/RTO, recovery options |

### Authorities That Must Be Separated

1. **Backup artifact authority:** manifests, checkpoints, hashes, signatures, storage metadata, and chain dependencies.
2. **Current security authority:** identities, IAM/tenant memberships, revocation/deletion ledgers, policies, and key statuses.
3. **Business authority:** transaction states, approvals, inventory/payment ledgers, and provider receipts.
4. **Recovery/change authority:** who can select recovery points, targets, cutover, and exceptions.

**A snapshot is not the "current source of truth" for every layer.** It represents the past state of backed-up components; it does not override subsequent security decisions, external transaction states, or deletion obligations issued after the snapshot timestamp.

## 5. Trust Boundaries and Secure Restore Architecture

~~~mermaid
flowchart LR
    SRC[(Production Data)] -->|B1: protected backup| BK[(Recovery Vault)]
    WAL[(Transaction Logs)] -->|B2: archived chain| BK
    M[Signed Manifest/Anchor] -->|B3: verify reference| VR[Recovery Verifier]
    BK -->|B4: encrypted artifacts| VR
    KMS[Approved Key Service] -->|B5: scoped decrypt| VR
    OP[Recovery Operator] -->|B6: scoped request| AP[Approval / Policy]
    AP -->|B7: target/point grant| R[Isolated Restore Runner]
    VR -->|B8: verified artifacts| R
    R -->|B9: restore| ISO[(Quarantined Environment)]
    CUR[Current IAM / Deletion Authority] -->|B10: reconcile| ISO
    EXT[External Systems / Receipts] -->|B11: compare| ISO
    ISO -->|B12: acceptance evidence| G{Release Gate}
    G -->|Approved| PR[Production Promotion]
    G -->|Denied/Unknown| Q[Investigate or retry]
    R -->|B13: audit evidence| AUD[(Independent Audit)]
    G -->|B14: decision evidence| AUD
~~~

B1–B14 are illustrative **trust transition points**; actual products and topologies vary. Never assume from names like **Verifier, Vault, or Approval** that protections actually exist: verify **IAM, networking, storage permissions, key grants, audit independence, and policy sources**.

### Control Principles for the Restore Path

- **Recovery operators** cannot unilaterally download plaintext, alter KMS grants, delete vaults, or promote.
- **Restore runners** only read approved recovery points and keys, write only to **isolated targets**, and cannot alter network policies.
- **Verifiers** verify manifests/chains/sources; never accept caller-supplied digests as proof.
- **Current authorities** for identity, deletion, tenants, and policies must be reconciled post-restore.
- **Traffic switching** is separate from restoring; requires approval, readiness, and rollback criteria.
- **Audits** record recovery point selection, every gate outcome, operators/approvers, and exceptions.

## 6. Recovery Point Inventory and Manifests: Knowing What You Restore From

A recovery point is not merely a snapshot name. It may depend on a **base backup, incremental layers, transaction log segments, object versions, application versions, KMS key versions, and service configurations**.

~~~yaml
# Illustrative metadata example, not actual verification output.
recovery_point:
  id: orders-rp-20261203-0200
  source_asset_ref: orders-production
  source_tenant_scope: multi-tenant
  source_checkpoint_ref: db-checkpoint-881
  consistency_claim: database-transaction-consistent
  backup_created_at: "2026-12-03T02:00:00Z"
  manifest_version: 3
  required_artifacts:
    - base-backup-220
    - incremental-221
    - wal-series-84
  storage_ref: independent-recovery-vault
  encryption_key_ref: recovery-kms-key-v7
  source_build_ref: orders-build-2201
  schema_version_ref: orders-schema-48
  retention_policy_ref: approved-retention-7
  provenance_signature_ref: manifest-signature-113
  last_restored_and_checked: unknown
~~~

**Distinguish declaration from observation.** `consistency_claim` does not prove application consistency, `provenance_signature_ref` does not itself validate a signature, and `last_restored_and_checked: unknown` means sufficient drill evidence does not yet exist.

### Inventory Must Describe the Dependency Graph

| Component | Dependencies | Verification |
| --- | --- | --- |
| Base backup | Source/format/DB checkpoint | Exists, right source, verified payload |
| Incremental backup | Parent/base point, block mappings | No missing segments or wrong parent |
| WAL/binlog | Continuous log sequence/timeline | No gaps, restore target time within supported range |
| Object storage | Object keys/versions/multipart dependencies | All files required by DB references and data policies exist |
| Config/artifacts | Application build, schema migrations, secret references | Approved version or migration path |
| KMS | Key ID/version, usage permissions, account/region | Decryption permitted only via valid restore role |
| IAM/tenant | Latest revocations/relationships/policies | Reconciled before exposing user access |
| External providers | Receipts/transaction IDs/idempotency | No invalid side-effect replays |
| Audit/anchors | Checkpoints, signing keys/verification roots | Recent evidence not lost when restoring older snapshot |

If any link in the dependency chain is missing, a recovery point can be **incomplete** even if every visible object in the bucket passes its checksum. A useful inventory must surface **no verifiable recovery point available**, rather than always reporting "backup green" just because at least one object exists.

## 7. Verifying Bytes and Provenance: Checksums Are a Start, Not the Conclusion

**Checksums/hashes** detect discrepancies between received bytes and a reference value. The crucial question is **who generated that reference, when, how was it protected, and does it cover every required artifact?**

### Recommended Verification Sequence

1. **Authenticate manifest source:** confirm the issuer/producer is authorized for that asset/tenant and the signature/trust root is valid under verification policy.
2. **Verify recovery point identity:** right source, checkpoint, format, timestamp, tenant coverage, and environment.
3. **Verify dependencies:** base/incremental/log objects, schemas/configs/keys; no required artifacts missing or mis-referenced.
4. **Verify each payload:** size, format, digest/chunk integrity, or authenticated encryption tag per design.
5. **Verify anti-rollback:** a validly signed manifest from last week may be **too old** for current requirements; check against expected freshness/retention/sequence anchors.
6. **Check malware/config integrity when compromise is suspected**; never execute code from unreviewed backups.
7. **Record evidence:** verifier identity, version, input references, outcomes, and remaining unverified limits.

### Manifest Verification Pseudocode

~~~python
# Pseudocode: not a complete verification library.
def verify_recovery_point(request, inventory, trust_store):
    point = inventory.get_by_id(request.recovery_point_id)
    if point is None:
        return reject("UNKNOWN_RECOVERY_POINT")

    if not trusted_scope_matches(
        point.source_asset_ref,
        request.approved_asset_ref,
        point.tenant_coverage,
    ):
        return reject("WRONG_SOURCE_OR_SCOPE")

    if not verify_manifest_signature(
        manifest=point.manifest,
        trust_store=trust_store,
        required_producer=point.authorized_producer,
    ):
        return quarantine("INVALID_PROVENANCE")

    if not verify_checkpoint_freshness(
        point, request.recovery_policy, inventory.latest_anchor()
    ):
        return quarantine("STALE_OR_ROLLBACK_SUSPECTED")

    for item in point.required_artifacts:
        if not verify_dependency(item, point.manifest):
            return quarantine("MISSING_OR_INVALID_DEPENDENCY")
        if not verify_payload_digest(item, point.manifest):
            return quarantine("CONTENT_INTEGRITY_FAILED")

    return verified_recovery_point_handle(point)
~~~

**Important:** `verified_recovery_point_handle` represents a **narrow capability concept**, not an arbitrary trusted ID string. Production tooling must verify signature algorithms, key IDs/trust anchors, signed fields, canonicalization, expiry/revocation, and TOCTOU protection between verify and use. **Never load and run executables/scripts from an artifact merely because its SHA-256 matched.**

### Content-Addressed Integrity and Completeness

A multi-chunk backup can use **Merkle trees, signed manifests, or chunk hashes**. They detect chunk tampering if the tree/root/anchor is trustworthy. However, if the manifest omitted an object at creation time, the remaining chunks still validate cleanly. Therefore check **counts, artifact types, logical schemas, and dependency graphs** in addition to digests.

### Do Not Bypass KMS/Decryption on Error

If checksums pass yet the **KMS key cannot decrypt**, recovery is still incomplete. If the decryption service fails, **never fall back to plaintext archives or global admin credentials** outside the workflow. If a key works yet its grant lets Tenant A decrypt every multi-tenant backup, that is an **authorization failure** despite sound artifact integrity.

## 8. Verifying Database and Recovery Log Consistency

Database recovery must follow the **specific engine's mechanics and version**. Generic storage byte checks cannot replace engine verification of **WAL logs, transaction boundaries, indexes, constraints, table structures, and log timelines**.

### Possible Discrepancies

| Discrepancy | Illustration | Detection / Response |
| --- | --- | --- |
| Partial archive | Missing backup file/segment | Manifest, chunk count, checksum |
| Log gap | Missing WAL sequence 1418 | Chain continuity; reject dependent PITR targets |
| Wrong timeline | Restoring logs from pre-failover branch | Check timeline/epoch metadata |
| Schema mismatch | New app version cannot read old DB schema | Schema compatibility/migration plan |
| Index corruption | DB boots but queries/indexes fail | Engine consistency check and indexed query tests |
| Referential damage | Order points to non-existent customer ID | FK constraints, domain-level reference checks |
| Transactional mismatch | Refund approval exists yet command uncommitted | Ledger/outbox invariants and reconciliation |
| Missing object references | Invoice row points to missing file | Cross-store object inventory/validation |
| Malicious data change | Monetary amount inflated pre-backup | Source comparison, business invariants, forensic timeline |

### Crash Consistency vs. Application Consistency

A storage snapshot may be **crash-consistent**: equivalent to a machine losing power at capture time. A database can replay WAL/journals to reach a transactionally consistent state if properly configured; yet **object stores, queues, providers, and application components** may be at different timestamps.

**Application-consistent recovery** requires identifying which components must recover together or be reconciled afterward. Never label an entire SaaS application-consistent just because database recovery finished.

### PITR and Logic Bug Example

~~~text
00:00  Base backup B0
00:01  WAL archiving begins
10:12  Payment P1 confirmed by provider
10:35  Deployment bug corrupts order states
11:20  Error discovered

Recovery decision:
  Candidate checkpoint at 10:34
  + Required WAL chain from B0 to 10:34
  + Separate provider reconciliation for payment P1
  + Validate data updated after 10:34 through business process
~~~

PITR can return the DB to **10:34**, yet Payment P1 before that still happened and post-10:34 changes still need handling. The **right target point** is not always just before the bug if that drops too much valid data; selective repair, roll-forward, controlled replay, or other business-approved options may fit better.

### DB Integrity Needs Both Negative and Positive Tests

- **Negative:** wrong DB role/tenant cannot read data; constraints reject invalid records; app refuses to serve on schema mismatch.
- **Positive:** legitimate business queries locate orders/customers; ledger balances match; indexes rebuild; valid state transitions work.
- **Consistency:** row counts/digests are compared against the target checkpoint; do not compare every restored row to the broken current primary and call differences corruption when **intentionally restoring an earlier timestamp**.

## 9. Cross-Store Integrity Checks: DB, Object Storage, Search, and Queues

Many applications use a database as the business source while files, caches, indexes, and events live in other systems. Each may be backed up or restored at **different timestamps**.

~~~mermaid
sequenceDiagram
    participant App as Orders API
    participant OBJ as Object Storage
    participant DB as Orders DB
    participant IDX as Search Index
    App->>OBJ: Upload invoice.pdf, object_version=v7
    App->>DB: Commit invoice row -> object_version v7
    DB-->>IDX: CDC event invoice indexed
    Note over DB,IDX: Backups at different checkpoints
    Note over App,IDX: Restore DB and object store separately
    App->>DB: Query invoice reference
    App->>OBJ: Verify required object/version exists
    App->>IDX: Rebuild or reconcile searchable projection
~~~

### Cross-Store Reference Matrix

| Relationship | Integrity Check | Mismatch Handling |
| --- | --- | --- |
| DB invoice → object | Object key/version/checksum exist; owner and tenant match | Quarantine record or restore file/fix metadata under authorization |
| DB order → search index | Matching index record; version/tenant scope accurate | Rebuild from verified business source |
| DB command → queue job | Durable outbox/command ID and state produce no duplicates | Reconcile command/worker offsets, idempotent replay |
| DB account → IdP/IAM | Actual membership/grants and current status | Enforce current authority, distrust stale snapshot |
| DB export → file link | File/URL/recipient/TTL remain valid | Revoke/clean up invalid links |
| Data deletion → cache/index | Latest tombstones/versions | Never rehydrate deleted data from old streams |

**Never automatically "fix" the DB when a file is missing** by deleting invoice rows if those are mandatory financial records. Follow approved policies, owners, and compensation rules; some discrepancies require **blocked/manual reconciliation**.

### Rebuild vs. Restore

If a search index can be rebuilt from the DB, restoring old segments may be unnecessary; however, rebuilding must enforce **current schemas and PEP/tenant filters**, never treating an old index containing deleted records or revoked documents as valid. Queues/outboxes differ: **event replay** can cause side effects and must be guarded by idempotency and source authority.

### Derived Data Inventory

Copies in **caches, CDNs, analytics warehouses, exports, report files, DLQs, and logs** can hold sensitive data even if not needed for the app to boot. Before promotion, verify **no unauthorized copies, stale grants, or violated data lifecycles** remain in declared sinks.

## 10. Business Invariants: Defining What Correct Data Means

A DB can pass engine consistency checks while **business state is still wrong**. Restore acceptance criteria must include **critical invariants** defined by business owners.

### Ordering and Financial System Examples

| Invariant | Check | Discrepancy to Resolve |
| --- | --- | --- |
| Order value | Sum of line items, discounts, tax, and currency valid | Header total mismatches details or wrong currency units |
| Refunds | Total refunded does not exceed contract limits | Duplicate execution, stale command |
| Double-entry ledger | Debit/credit entries balance per policy | Missing entry, tampered balance |
| Idempotency | Same business operation never creates multiple external charges | Post-restore replay |
| Inventory | Stock reservations/fulfillment consistent | Overselling, lost reservation |
| Approval/SoD | Correct approver subject and approval version | User self-proposed/self-approved in violation of rules |
| Ownership/tenant | Resource belongs to exact organization, no cross-tenant | BOLA/IDOR, data leak |
| Version monotonicity | State/version transitions follow rules | Out-of-order events, stale snapshot overwrite |
| Deletion obligations | Deleted/suppressed records are never served again | Privacy/retention breach |

### Example: Verifying Restored Data

~~~python
# Pseudocode: checks must match real domain and schema rules.
def verify_recovered_order(order, line_items, refund_entries):
    assert order.tenant_id is not None
    assert all(i.order_id == order.id for i in line_items)
    assert sum(i.total for i in line_items) == order.item_total
    assert sum(r.amount for r in refund_entries if r.confirmed) <= (
        order.total_refundable
    )
    assert order.state in allowed_states_for_version(order.schema_version)
    return "STRUCTURE_AND_SELECTED_BUSINESS_CHECKS_PASS"
~~~

This example **does not handle currency/tax/rounding rules**; production checks need normalized decimals, currency rules, and domain logic. When external providers exist, internal totals alone cannot prove total refunded amounts without checking provider receipts.

### Invariants Relative to Time

Some checks compare against the **recovery checkpoint** rather than the current present. For instance, if an order shipped at 09:20, a 09:00 restore **lacking the shipment** is valid at 09:00; yet before reopening at 10:00, the system must know the shipment already happened so it is not dispatched twice.

Therefore separate:

1. **Point-in-time correctness:** the DB reflects a valid state at the selected checkpoint.
2. **Current-world reconciliation:** that state is reconciled with events and obligations occurring **after the backup timestamp**.

Do not force both checks to produce identical data everywhere; make explicit **which data is allowed to be lost under RPO and which data/effects must still be preserved or reconciled**.

## 11. Restoring Integrity of Identity, Authorization, and Trust

Snapshots may contain **users, roles, service accounts, API keys, sessions, policies, and trust roots** in historical states. This introduces **privilege resurrection**: terminated employees or revoked permissions can return when an old DB enters production.

### What Must Be Reconciled?

| Category | Past State Possibly Inside Snapshot | Current Source to Verify |
| --- | --- | --- |
| Human accounts | User active prior to offboarding | IdP/HR/tenant authority, disable/rehire state |
| Role/group grants | `GlobalAdmin` or export rights later revoked | Current IAM/authorization grant store |
| Application sessions | Old session cookies or refresh tokens | Session epoch/revocation policy |
| API keys/PATs | Credentials rotated or found leaked | Key inventory, revoked versions/expiry |
| Workload identity | Old service roles, old trusted issuers/audiences | Current deployment/CI/IAM trust policies |
| KMS grants | Decrypt grants for former principals | Key owner/current KMS policy |
| Tenant membership | Guest who left the organization | Tenant registry and approved sharing |
| Delegated grants | Old support impersonation consents | Delegation scope/expiry and owner |
| Authn recovery | Old email/phone/passkey bindings | Current identity proof/recovery state |

### Principles to Prevent Privilege Resurrection

- Never treat **restored account state** as authoritative if trusted revoke/disable events occurred post-checkpoint.
- Before opening traffic, **replay/apply revocations** from a protected ledger/authority or pull current state from trusted sources.
- Guard **credential reissuance**: updating DB roles is insufficient if old keys or sessions remain directly usable.
- If permissions cannot be verified because the IdP or policy store is unavailable, **never default allow** protected actions.
- If break-glass is needed to recover the identity infrastructure itself, use **scoped JIT workflows with independent auditing**, never enabling global admin inside a snapshot "for speed."

### Recovering Identity Infrastructure Itself

When the IdP/authorization DB itself is damaged, you cannot simply read "current state" from the broken service. Maintain an **independent recovery authority**: separately protected revocation/approval copies, cloud IAM state, sealed logs, manual SoD-governed incident decisions, or other DR-defined sources—each also integrity-verified. Never promise zero privilege resurrection if everything lives solely inside one old snapshot.

## 12. Deleted Data, Retention, and Restore-Time Integrity

Valid data deletion requests may occur **after the backup timestamp**. Backups still hold the record due to retention policies, especially immutable storage. On restore, re-exposing that record in active service is a **data lifecycle integrity failure**, even though snapshot bytes are valid.

### Illustration

~~~text
T0: Snapshot B contains contact(customer-41).
T1: System processes deletion request for contact(customer-41).
T2: Search/cache/reports purged or suppressed.
T3: Incident -> restore snapshot B.
T4: Without guards, customer-41 gets re-indexed/re-served.

Requirement:
  Restore isolated;
  load current deletion/retention authority;
  apply suppression/purge/masking per policy;
  verify downstream index/cache/search/API;
  only then promote.
~~~

### Deletion Ledgers Need Their Own Integrity

Illustrative ledger entry:

~~~yaml
deletion_ledger_entry:
  change_ref: deletion-941
  subject_ref: customer-41
  tenant_ref: tenant-A
  applicable_datasets:
    - customer-contact
    - marketing-profile
  authority_version: 92
  effective_at: "2026-12-03T09:45:00Z"
  required_on_restore: true
  status: active
~~~

**This is descriptive data only.** Callers cannot submit arbitrary `deletion_ledger_entry` YAML to wipe another tenant's data. Workflows must verify data owner/authority, scope, lifecycle version, and provenance; the ledger itself must also be protected from rolling back with old snapshots.

### Hard Edge Cases

- Some records must remain under **retention obligations** while no longer served via normal APIs.
- Immutable backups retain records for a period; never claim **"all copies erased"** when immutable copies still exist.
- Vendors, recipient downloads, laptops, or third-party archives carry independent retention beyond immediate erasure.
- Old CDC/events can **rehydrate** deleted records; enforce versioned tombstones, replay safeguards, and reconciliation.
- If Tenant A offboards while a user also belongs to active Tenant B, **never delete the global user** and break B's access—yet keep A's data suppressed.

**Deletion and integrity do not conflict**: the goal is a post-recovery state aligned with **current authorities and obligations**, not blindly preserving every historical byte.

## 13. External Side Effects, Queue Replay, and Preventing Duplicate Transactions

A database restore can revert internal state to the past, yet **cannot make payment processors, shipping carriers, banks, webhook consumers, or mailboxes turn back time**. This is the hardest integrity problem in distributed systems.

### Distinguishing Sources of Truth

| Operation | Restored State | Current Evidence to Compare | Risk If Trusting Snapshot Alone |
| --- | --- | --- | --- |
| Refund | Refund command and status in DB | Provider transaction ID, idempotency, settlement | Double payout |
| Capture payment | Order `payment_status` | Provider receipt, captured amount | Double charge or falsely showing unpaid |
| Shipment | Order fulfillment state | Carrier tracking/manifest | Double shipment |
| Email/SMS | Notification queue state | Delivery service receipts | Duplicate notices, data leak |
| Webhook | Delivery attempts in DB | Consumer acknowledgments/sequences | Resending old events confuses receivers |
| Identity grants | Local role state | Current IAM/IdP effective entitlements | Resurrecting old admin privileges |
| Export | Report command/file metadata | Actual object storage, signed URLs, recipients | Generating new sensitive files or reopening old links |

### Typical Refund Timeline

~~~mermaid
sequenceDiagram
    participant U as Human Approver
    participant DB as Billing DB
    participant Q as Queue / Outbox
    participant W as Refund Worker
    participant P as Payment Provider
    participant R as Recovery Controller
    U->>DB: Approve refund F17
    DB->>Q: Committed command (idempotency=F17)
    Q->>W: Execute F17
    W->>P: Refund F17
    P-->>W: Provider receipt confirms success
    Note over DB,R: Snapshot used for restore predates the receipt
    R->>DB: Restore older checkpoint in quarantine
    R->>Q: Pause all outbound delivery and replay
    R->>P: Reconcile F17 by provider reference
    P-->>R: Refund already completed
    R->>DB: Record reconciled outcome
    R->>Q: Resume under versioned replay policy
~~~

If an API call to a provider times out, **never assume failure**: the provider may have accepted and processed the command. Rely on provider queries/receipts, transaction IDs, or **an idempotency contract genuinely supported by the provider**. Never mint a new refund command merely because the local DB reverted to "pending."

### Preconditions Before Replay

1. **Identify event/command IDs** and the last confirmed execution point, not just queue offsets.
2. **Distinguish `attempted`, `submitted`, `accepted`, `confirmed`, `unknown`, and `reconciled`** in the audit trail.
3. **Reconcile provider state** whenever operations cause external effects. If the provider cannot be queried, mark `Unknown` and invoke a dedicated resolution workflow.
4. **Lock or pause executors** prior to restore; prevent both old production and newly restored instances from running concurrently.
5. **Verify execution authority:** is the approval still valid, did requester/tenant/resource change, or was the command altered post-approval?
6. **Use stable idempotency keys** bound to the business operation, never generating fresh keys per retry.
7. **Audit reconciliation**, capturing authoritative sources, versions, skip/retry decisions, and operators.

### Safe Worker Pseudocode Post-Restore

~~~python
# Pseudocode: do not run verbatim in production payments.
def resume_refund_command(command, recovery_guard):
    if not recovery_guard.outbound_effects_enabled():
        return defer("RECOVERY_QUARANTINE")

    if not command.signature_and_origin_verified():
        return reject("UNTRUSTED_COMMAND")

    if not current_policy.permit_execution(
        command.actor_ref,
        command.approval_ref,
        command.resource_ref,
        command.tenant_ref,
        command.amount,
        command.version,
    ):
        return reject("INVALID_CURRENT_AUTHORITY")

    provider_state = provider.lookup_by_stable_operation_id(
        command.operation_id
    )
    if provider_state == "COMPLETED":
        return reconcile_without_resubmitting(command, provider_state)
    if provider_state in {"UNKNOWN", "UNAVAILABLE"}:
        return halt_and_escalate("OUTCOME_UNCERTAIN")

    return provider.execute_idempotently(
        operation_id=command.operation_id,
        approved_payload=command.immutable_payload,
    )
~~~

This snippet illustrates guard gates; **it does not guarantee a specific provider supports strong lookup or idempotency**. If a provider lacks them, add appropriate manual reconciliation/approval steps rather than faking a query and proceeding.

## 14. Restoring in Quarantine: Never Let Old Data Become Production Immediately

A **recovery quarantine** lets teams verify artifacts without immediately opening **public internet ingress, production credentials, outbound payments, emails, or end-user read access**. Isolation must be enforced via **IAM/network/runtime controls**, not merely naming an environment "staging."

### Surfaces Requiring Isolation

| Surface | Minimum Control per Threat Model |
| --- | --- |
| Network ingress | Never expose recovering DB/APIs to public networks; restrict to recovery workflow principals |
| Egress | Block or allowlist approved verification targets; send zero real payments/emails/webhooks |
| Credentials | Never auto-mount production admin/API keys from snapshots; issue dedicated recovery identities |
| KMS/Backup access | Read/decrypt only approved asset/key/point within approved window |
| Data access | Constrain tenant/field scopes, reviewer grants, and evidence exports |
| Workloads | Pause workers/schedulers/consumers until authorized to start, preventing job replay |
| Audit | Log operators, approvals, selected points, verification results, exceptions, and promotions |
| Artifacts | Scan/verify binaries/configs/IaC before running with high privilege |
| Storage | Give temporary restore copies and diagnostic dumps separate encryption, retention, and cleanup |

### Runbook Separating States

~~~text
REQUESTED
 -> AUTHORIZED
 -> POINT_VERIFIED
 -> QUARANTINE_READY
 -> RESTORE_RUNNING
 -> RESTORED_UNVERIFIED
 -> DATA_INTEGRITY_VERIFIED
 -> SECURITY_RECONCILED
 -> BUSINESS_RECONCILED
 -> READY_FOR_APPROVAL
 -> PROMOTION_APPROVED
 -> PROMOTING
 -> MONITORING
 -> CLOSED

Non-passing paths:
  QUARANTINED / PARTIAL / UNKNOWN / REJECTED /
  ESCALATED / ROLLED_BACK
~~~

**`RESTORED_UNVERIFIED` never equals `READY_FOR_APPROVAL`.** A job returning exit code 0 is just one observation; verification steps require persisted evidence. `PARTIAL` can be valid if functionality is intentionally restricted to non-sensitive reads, yet high-consequence actions must never reopen silently.

### Separate Promotion Checklist Example

~~~yaml
promotion_request:
  recovery_case_ref: incident-321
  asset_ref: orders-production
  verified_recovery_point_ref: orders-rp-20261203-0200
  target_ref: isolated-recovery-environment
  approvals:
    - business-recovery-owner
    - security-recovery-reviewer
  gates:
    artifact_provenance: passed
    db_consistency: passed
    tenant_boundary: passed
    identity_revocation: passed
    deletion_reconciliation: passed
    external_payment_reconciliation: pending
    outbound_effects_frozen: passed
  status: not_approved
~~~

Values **illustrate conditional logic only**. Hand-edited YAML is not approval proof; runners must fetch gate outcomes from trusted sources and verify **case ID, asset/target, actor/approver, version, and expiry**. Above, `external_payment_reconciliation=pending` blocks promotion of payment flows.

### Security Incident Recovery Differs from Operational Error Recovery

For well-evidenced accidental deletion, a recent backup may suffice. For compromised production, the latest backup may already contain backdoors or bad configs; investigate **time of compromise**, select a justified clean point, rotate credentials and rebuild artifacts, and audit persistence/identity grants. **Passing hashes does not prove absence of malware.**

## 15. Release Gates Must Carry Explicit Semantics and Evidence

Avoid a single catch-all `restore_success=true` flag hiding which checks actually ran. Store **per-gate decisions** with data sources, outcomes, reviewers, limitations, and latest timestamps.

| Gate | Required Evidence | Condition to Reject / Hold in Quarantine |
| --- | --- | --- |
| Source/provenance | Manifest signature, trust root, asset/scope | Wrong signer, missing anchor, manifest for another asset |
| Artifact content | Digests, object counts/versions, dependencies | Missing/corrupt/unknown required object |
| KMS/decryption | Key version and scoped restore grant | Cannot decrypt or requires root/plaintext bypass |
| DB/log consistency | Engine checks, WAL chain, checkpoint/timeline | Log gap or schema/engine incompatibility |
| Business invariants | Ledgers, totals, constraints, referential checks | Bad state, data/outbox mismatch |
| External effects | Provider receipts, idempotency, reconciliation | Unknown duplicates or high-impact side effects |
| Identity/policy | Current revocations, role grants, policies/tenants | Stale admin/token/issuer or cross-tenant permissions |
| Deletion/retention | Authoritative ledger, tombstones, data suppression | Deleted records resurrected or disallowed data served |
| Security posture | Network/egress, workload IAM, artifacts/secrets | Open target, old credentials, unapproved job schedulers |
| Observability/audit | Event coverage, independent logs, detection | Missing policy-required evidence or alerts disabled |
| Business readiness | Canaries, critical paths, expected RPO/RTO | Valid paths broken, unacceptable threshold breach |
| Promotion authority | Independent approval matching exact target/point | Self-approval, expired, or wrong scope |

### Example Per-Gate Record

~~~json
{
  "recovery_case_ref": "incident-321",
  "gate": "identity_revocation",
  "checkpoint_ref": "orders-rp-20261203-0200",
  "authority_ref": "current-identity-state-v92",
  "verifier_workload": "recovery-security-verifier",
  "decision": "PASS",
  "evidence_refs": ["revoke-check-881"],
  "verified_at": "2026-12-03T10:15:00Z",
  "limitations": ["external-vendor-session-status-not-covered"]
}
~~~

If external vendor sessions are a **mandatory condition**, the limitation above means the overall gate **cannot yet PASS**, even though internal identities were reconciled. Gates must declare **scope** explicitly rather than letting arbitrary partial checks roll up into a green icon.

### Gate Decisions Must Have Explicit States

- **PASS:** valid evidence from the right source, within required scope and freshness.
- **FAIL:** evidence shows an invariant violation.
- **UNKNOWN:** inconclusive due to missing source, timeout, or ambiguous output.
- **NOT_APPLICABLE:** only when the contract genuinely excludes that asset/action, never skipped by default.
- **WAIVED_BY_AUTHORITY:** approved exception specifying subject, scope, reason, expiry, and compensating controls—**never silently turns FAIL into PASS**.

**Fail secure** means dangerous actions do not run while a mandatory gate is `FAIL` or `UNKNOWN`; simultaneously design **escalation, limited recovery, or alternate clean points** so teams do not stay wedged indefinitely.

## 16. Checking Restore Permissions, Separation of Duties, and Sources of Truth

Recovery tooling often needs rights to read multi-tenant backups, spin up DBs, decrypt, alter DNS, or shift traffic. If those permissions live in a general support/CI account, the restore zone becomes a **privileged escalation path**.

### Functional Permission Separation

| Principal | Permitted | Prohibited |
| --- | --- | --- |
| Recovery requester | Submit request/incident with asset and purpose | Pick full vault or read other tenants' backups |
| Recovery coordinator | Coordinate runbooks, owners, timelines | Alter evidence or skip mandatory gates |
| Backup custodian | Manage inventory/retention per policy | Unilaterally decrypt, read all data, promote production |
| Integrity verifier | Read manifests/anchors and run scoped checks | Bypass validation, alter recovery points |
| Restore executor | Restore approved point/target with JIT identity | Global delete/retention edits, public exposure |
| Business reviewer | Confirm business invariants and reconciliation state | Grant cloud root or forge receipts |
| Security reviewer | Confirm IAM, tenants, secrets, revocations, threat response | Execute every step via standing shared admin |
| Promotion operator | Shift traffic/DNS under separate approval | Self-approve or alter gates |
| Auditor | View scoped evidence | Edit/delete logs, KMS keys, or original backups |

### Check Indirect Permissions

Do not stop at visible role names. **`AssumeRole`, workload impersonation, editing IAM trust policies, editing CI configs, KMS key policies/grants, altering approval records, or changing network routing** can grant effective restore-admin power.

**Separation of duties:** someone requesting a sensitive restore should not self-approve a multi-tenant PII target, skip integrity checks, and wipe logs. In emergencies when standard workflows are down, use **incident-scoped break-glass with TTL, strong authentication, independent auditing, and post-incident review**, never standing shared plaintext admin keys.

### Permission to Restore Data Differs from Permission to Read Data

An operator needing to **spin up a restored DB** does not necessarily need `SELECT` on every row or plaintext downloads. Separate storage/snapshot operations from application data access where platforms allow; use encrypted copies, restricted queries, field masking, and compartmentalization. When technical limits force broad permissions, document the blast radius and strengthen approvals, auditing, and network isolation.

### Test Real Permissions

A recovery account allowed to write **target-A** must not be able to restore **tenant-B**'s snapshot into **public staging** merely by swapping a resource ID. Test with sandbox test principals across **backup APIs, KMS, data stores, IAM, and promotion points**, not just checking that UI buttons are hidden.

## 17. Fail Secure When Restores or Integrity Checks Error

Recovery happens when many systems may already be degraded: production accounts locked, networks partitioned, KMS impaired, partial copies, or approvers locked out. Yet technical failures must never convert into **privilege to skip checks**.

| Failure Condition | Anti-Pattern | Designed Safe Behavior |
| --- | --- | --- |
| Invalid manifest/signature | Pick backup anyway because "it still mounts" | Quarantine; use another trusted source or recovery point |
| Unreadable chunk | Partial restore and report Completed | Mark `MissingDependency`, state unrecoverable scope |
| WAL log gap | Skip missing logs and claim exact PITR point | Advertise only actually reconstructible points; investigate chain |
| KMS decrypt timeout | Dump plaintext to temp disk or use admin key | Never downgrade encryption; bounded retry / restore valid key |
| Current IdP unavailable | Enable snapshot admin, Permit all | Use pre-designed recovery authority/break-glass, block sensitive access |
| Deletion ledger unreachable | Open API first and delete later | Do not serve data subject to unverified deletion obligations |
| Unknown provider outcome | Replay payment/refund with new operation ID | `Unknown`/quarantine and reconcile |
| Target IAM/network wrong | Restore onto default network | Do not create or do not expose target |
| Malware scan warning | Ignore because backup is signed | Isolate, investigate, pick clean point or remediate |
| Schema migration fails | Use superuser to run unreviewed hotfix patch | Rollback/quarantine, revise plan with approval |
| Audit sink fails | Drop auditing and promote anyway | Use appropriate durable evidence path; if mandatory is missing, block promotion |
| RPO/RTO missed | Declare recovery successful anyway | Record variance, business risk decision, and allowed degraded functions |

### Distinguish Actions That Can Continue vs. Must Halt

A system may still serve **public/non-sensitive read content** in degraded mode if permissions come from another trusted source; yet **refunds, PII exports, role grants, payments, and restore-to-production** require their mandatory gates. Allowing a read-only branch requires **explicit policies and verified dependencies**, not a blanket skip of all checks.

### Retry and Timeout Policies

- Retry **transient, idempotent** errors within bounds; never spawn 10 duplicate databases or 10 payment requests.
- Once retry budgets expire, hold at **Blocked/Unknown/Escalated** with an owner; never flip to `PASS`.
- Give each attempt a **correlation ID** and outcome. Retrying a restore command should bind to the **exact same target/point/version** or perform explicit rollback/cleanup.
- Selecting a different recovery point creates a **new decision event** with justification, reviewer, and RPO variance.
- Never judge by single error codes alone: a provider timeout can happen **after the operation already succeeded**.

### Fail Secure Does Not Mean Destroying Recovery Evidence

Failing an integrity check **does not** mean immediately deleting the suspect copy. It may be forensic evidence or the last available recovery baseline. **Isolate it, restrict read/exec permissions, preserve logs and versions**, verify retention rules, and pursue an alternate path. Never tamper with an unsafe original just to "make verify pass."

## 18. Two-Phase Restore Verification: Validate Data Before Opening Actions

An effective design is **two-phase recovery**. Phase 1 prioritizes **read-only validation**; Phase 2 explicitly approves and enables side effects in order.

### Phase 1 — Read-Only / Quarantined Validation

~~~text
1. Authentication and authorized restore request
2. Verify recovery-point manifest and object integrity
3. Restore into non-public, egress-restricted target
4. Validate DB/log chain, app schema, object references
5. Run business invariant checks without external writes
6. Reconcile identity/tenant/deletion against current authority
7. Query external provider receipts in read-only manner
8. Record evidence for every gate
~~~

### Phase 2 — Controlled Promotion and Side Effects

~~~text
9. Independent approval of exact recovery point and target
10. Confirm previous production executors are fenced or stopped
11. Activate promotion routing / replacement release
12. Enable workload identities and required app traffic by scope
13. Release selected queues/jobs after idempotency reconciliation
14. Observe customer/business/permission canaries
15. Retire temporary restore privileges and clean temporary copies
16. Complete incident audit and update recoverability evidence
~~~

Not every platform executes all 16 steps strictly sequentially; complex architectures use sagas, blue/green recovery, or rolling cutovers. Yet **evidence authorizing execution permissions** must precede enabling them—never inferred from "DB restored."

### Preventing Post-Promotion Split-Brain

If old production keeps running while the newly restored system begins writing, both can emit events, bump versions, charge cards, or alter stock. Enforce **fencing/quorum/leases/leader epochs and verifiable single-writer gates** per architecture:

| Scenario | Risk | Illustrative Control |
| --- | --- | --- |
| Both old primary and new recovery accept POSTs | Double writes / divergent state | Controlled traffic switch, write fence, epoch |
| Two Refund Workers share a queue | Duplicate refunds / provider calls | Consumer fencing, stable operation ID, idempotency |
| Old CDC keeps writing to new index | Deleted data / tombstones reversed | Version/epoch gating, replay boundaries |
| Old API keeps issuing download links | Exposes unauthorized files/tenants | Central policy revocation and signed URL constraints |
| Old replica rejoins | Replays stale updates | Rejoin/reshard plan and conflict policy |

### Define Rollback Options Early

Once the recovered system has **accepted new transactions**, rolling back to the old system can lose additional data. Define **cutover freeze windows, accepted writes, event replay, rollback triggers, and coordination authority** before opening traffic, rather than merely keeping a DNS-flip script handy.

## 19. Observability, Auditing, and Measuring Recovery Reliability

A "Restore GREEN" dashboard is not enough. Prove which recovery point, lag, integrity checks, sign-offs, open errors, and enabled actions apply.

### Operational Metrics

| Metric | Meaning | Common Misinterpretation |
| --- | --- | --- |
| Recoverable point age | Latest point **with full chain/keys** | Using latest snapshot time despite missing WAL |
| Measured RPO | Data gap post-restore at actual point | Basing on backup schedule rather than verified points |
| Measured RTO | Time until service meets **acceptance criteria** | Stopping the clock when the DB mounts |
| Manifest/chain verification coverage | Which artifact layers were verified | Hashes pass while log/object links went unchecked |
| Business invariant coverage | Which business cases were validated | A few sample rows do not prove full integrity |
| Post-restore revocation matches | Old roles/sessions/keys reconciled | IdP disabled while PATs/vendor sessions stay active |
| Deletion rehydration incidents | Records resurrected out of policy | Checking primary DB only, skipping cache/index/export |
| External reconciliation backlog | Payment/webhook/notice outcomes still Unknown | Treating an empty queue as zero pending work |
| Promotion gate failures | Gates in FAIL/UNKNOWN and owners | Rolling them into one easily ignored "warning" |
| Restore drill freshness | Time since last truly passing drill | Running daily backup-existence health checks |
| Post-promotion error rate | Anomalies after traffic opens | Omitting cross-tenant/authz checks in canaries |

### Evidence Schema for a Recovery Run

~~~json
{
  "recovery_run_ref": "rec-run-321",
  "approved_asset_ref": "orders-production",
  "recovery_point_ref": "orders-rp-20261203-0200",
  "restore_target_ref": "quarantine-tenant-isolated",
  "manifest_digest_ref": "manifest-verify-result-92",
  "restore_workload_ref": "restore-executor-jit-4",
  "verified_rpo": "18m",
  "measured_rto": "1h21m",
  "gates": {
    "db_consistency": "PASS",
    "tenant_authorization": "PASS",
    "identity_revocation": "PASS",
    "payment_reconciliation": "UNKNOWN"
  },
  "promotion": "BLOCKED",
  "last_evidence_ref": "audit-rec-321"
}
~~~

Timestamps and figures are **examples only**. Because `payment_reconciliation` is `UNKNOWN`, promoting payment features must stay blocked or follow a **separately approved scoped recovery policy**. Never claim `RTO: 1h21m` succeeded if the application cannot yet serve the capabilities covered by that RTO target.

### Minimum Sufficient Logging for Traceability

Audits should record **actor, approver, recovery point, source asset, target, policy version, immutable evidence refs, `PASS/FAIL/UNKNOWN` decisions, timings, and change/correlation IDs**. Omit full customer PII, passwords, raw tokens, private keys, and full DB dumps from logs. **Read access to recovery audits** also requires tenant/field scoping and retention.

### Audit Integrity When Audit Storage Itself Is Restored

If audit storage also rolls back to an older snapshot, rollback, revocation, and grant decisions made after that point can vanish. Maintain an **independent log/anchor/backup domain** or equivalent source to detect **missing events/segments**, verify expected sequences, and avoid claiming complete audit history when only partial records survive.

## 20. Incident Scenarios and Restore Drills

Recovery drills should test more than "can we mount the backup?" Conduct **scoped game days** with synthetic data and authorized test permissions, verifying **denied paths** too.

### Drill A — Accidental Deletion or Logic Bug

~~~text
Given:
  Test dataset with order and invoice references across DB + object store.
  A test release corrupts status on 100 orders at T1.

When:
  Select recovery point prior to T1 or approved repair plan.
  Restore into quarantine.

Then:
  Hashes/chains, DB constraints, object references, and ledger validate.
  Valid transactions after T1 are not silently lost.
  Business owner signs off on actual data variance.
~~~

### Drill B — Compromised Production with Snapshot Containing Malicious Changes

~~~text
Given:
  A recent snapshot contains a simulated malicious image/config
  or a test account granted improper privileges pre-backup.

When:
  Recovery verifier picks candidate points along the timeline;
  restores each point into an isolation target.

Then:
  Unreviewed executables from snapshots never run with prod privileges.
  Anomalous grants/configs detected; old keys rotated/revoked.
  Only a verified clean or repaired point is considered for release.
~~~

Never introduce live malware into drills: use **harmless indicator files, known policy mutations, test grants, and artifact hashes**. If real compromise indicators appear, switch immediately to real incident response and preserve forensic evidence.

### Drill C — KMS/Key and Cross-Region Outage

~~~text
Given:
  Primary region/account simulated unavailable.
  DR vault holds encrypted copies and complete manifests.

When:
  Use proper recovery identities, key grants, and DR networking.

Then:
  Recovers via the pre-designed independent path, or
  explicitly logs failure alongside missing key/role dependencies.
  Zero root credentials or plaintext fallbacks used.
~~~

### Drill D — Old Identities and Privacy Deletions

~~~text
Given:
  Snapshot T0 holds Admin U17 and customer contact C41.
  T1: U17 is disabled / role revoked.
  T2: C41's contact is deleted per policy.

When:
  Restore snapshot T0 into quarantine.

Then:
  Current authoritative revocation/deletion state is applied.
  U17 cannot log in or call APIs using old sessions/PATs.
  C41 does not appear in search, exports, or cached responses.
  Audit records evidence/versions used to reconcile.
~~~

### Drill E — Provider Side Effects and Replay

~~~text
Given:
  Snapshot predates provider completing refund F17.
  Mock provider holds receipt F17=completed.

When:
  Restore old DB and queue/outbox.
  Worker prepares to replay.

Then:
  Worker starts frozen, queries receipt by operation_id.
  Does not submit refund F17 a second time.
  Reconciled DB records accurate outcome.
  Unknown -> escalates rather than duplicate execution.
~~~

### Evaluating Drills

For each scenario record **objective, fault injection, isolated scope, expected invariants, actual observations, evidence, measured RPO/RTO, rollback/cleanup, and gap owners**. If security or business checks fail, **do not score PASS** merely because services booted. Conversely, "Deny everything" is insufficient: **positive cases** must prove valid functions work post-promotion.

## 21. Restore and Integrity Verification Test Matrix (R01–R60)

These cases use **synthetic data, test credentials, and isolated recovery targets**. Never delete production backups, disable real KMS, deploy real malware, or fire real financial commands during drills without explicit authorization. Each test must capture **source evidence, action/resource/tenant, expected outcome, and actual side effects**, not just exit codes.

| Code | Test Scenario | Outcome to Prove |
| --- | --- | --- |
| R01 | Valid recovery operator selects backup for right asset/point | Scoped permissions and manifest/provenance verified |
| R02 | Tenant A actor requests restoring multi-tenant copy as public DB | Denied; no target created or Tenant B data exposed |
| R03 | Caller swaps recovery point ID to another asset | Verifier/approval binds asset, target, point, and tenant scope |
| R04 | Recovery request lacks required independent approval | No decrypt/restore/promotion of protected asset |
| R05 | JIT restore grant has expired | KMS/read/create/promotion actions fail |
| R06 | Signed manifest belongs to untrusted producer | Quarantined; bytes unused even if internal hash matches |
| R07 | One field in manifest altered post-signing | Signature/trust verification detects |
| R08 | Validly signed manifest belongs to another asset/tenant | Scope/source binding rejects |
| R09 | Old manifest replayed when newer recovery point required | Freshness/sequence/policy enforces limits |
| R10 | One backup chunk modified after digest computed | Payload verification catches corruption |
| R11 | One incremental chunk missing | Dependency graph marks point unrecoverable |
| R12 | One WAL/log segment missing | Dependent PITR targets rejected; no false RPO claimed |
| R13 | Wrong WAL timeline/epoch after failover | Recovery selects right chain or blocks |
| R14 | Crash-consistent snapshot captured mid-write | DB recovery and constraints verified, not assumed app-consistent |
| R15 | DB engine/extension or schema incompatible | Restore/release blocked with evidence and plan |
| R16 | DB index/constraint corrupted despite volume mounting | Engine/structural checks catch |
| R17 | DB invoice row points to missing object version | Cross-store checker detects with remediation |
| R18 | Storage holds orphan file with no DB row | Identified; no unauthorized public link issued |
| R19 | Search index holds document deleted pre-recovery | Rebuild/reconcile prevents deleted data leakage |
| R20 | Old CDC replays after newer tombstone | Version/epoch safeguards block rehydration |
| R21 | DB restored before provider completed refund | Provider reconciliation prevents double refund |
| R22 | Provider returns Unknown on timeout | Neither assumed Failure/Success; blocks unsafe replay |
| R23 | Queue delivers duplicate command for same business operation | Stable idempotency key prevents duplicate external effects |
| R24 | Worker auto-starts right as target restores | Egress/job fence blocks execution pre-approval |
| R25 | Old production still takes writes after new recovery activates | Fencing/epoch/routing prevents split-brain |
| R26 | Same order version updated by two writers | Optimistic lock/transaction guard or explicit conflict policy |
| R27 | Auth DB restored prior to employee offboarding | Current revocation keeps account blocked |
| R28 | Old API key/PAT inside snapshot was later revoked | Cannot call protected APIs |
| R29 | Old passkey/MFA recovery binding restored | Does not weaken auth or re-enable revoked authenticator |
| R30 | Old workload identity/k8s role restored | Current workload/IAM trust policy blocks old privileges |
| R31 | Restored Tenant A policy attempts to read Resource B | Tenant/resource PEP blocks cross-tenant access |
| R32 | Actor A has app permissions but lacks raw backup rights | Storage/IAM blocks plaintext exposure |
| R33 | Customer contact deleted post-backup | Post-restore deletion ledger/suppression applied pre-serving |
| R34 | Deletion ledger unreachable | Mandatory privacy gate UNKNOWN/BLOCKED, no default allow |
| R35 | Old object export/signed URL inside snapshot | URL/recipient/TTL and permissions rechecked per policy |
| R36 | Backup contains rotated secret | Old secret not reused; reissued via authority |
| R37 | KMS key matches ciphertext, decrypt grant wrong principal | KMS denies; zero root/plaintext fallback |
| R38 | Cross-region DR vault lacks rights to old key version | Reports missing dependency, never falsely claims DR ready |
| R39 | Recovery operator alters target network to public | Network/target approval validation rejects |
| R40 | Staging restore triggers outbound email/webhook | Egress blocks prevent external side effects |
| R41 | Backup holds simulated malicious artifact, hash passes | Threat-informed checks catch; no auto-execution |
| R42 | Backup holds old policy bypass or disabled audit | Security config reconciliation blocks promotion |
| R43 | Audit store restored from old snapshot missing segment | Independent checkpoint/gap detection identifies |
| R44 | Approval record inside snapshot reverts to Approved | Current authority/approval version blocks stale approval |
| R45 | Mandatory gate returns UNKNOWN or times out | Never becomes PASS; protected promotion halts |
| R46 | Client self-asserts a gate is NotApplicable | Contract verifies applicability from trusted source |
| R47 | Worker with restore rights tries deleting protected backups | Effective IAM/WORM blocks deletion |
| R48 | Backup custodian self-approves and promotes | SoD/workflow blocks invalid self-elevation |
| R49 | Temp restore artifacts/logs contain raw secrets | Redaction/access/retention cleanup verified |
| R50 | Audit collector fails during mandatory promotion step | Durable evidence/fail-secure behavior follows policy |
| R51 | Restore job returns 200 despite missing object dependency | End-to-end gate prevents false success |
| R52 | RPO measured from recent snapshot while WAL stalled long ago | Measured from actual recoverable point, lag alerted |
| R53 | RTO measured at DB mount while app remains inaccessible | Measured up to accepted service functionality |
| R54 | Release canary with valid tenant/action/read projection | Positive Permit succeeds without leaking unauthorized fields |
| R55 | Business ledger/stock invariants broken post-restore | Acceptance FAIL, promotion blocked |
| R56 | Quarantine target cleaned up without deleting original backup | Retention/forensics preserved; temp grants/copies expired |
| R57 | DR copy bytes swapped between verify and use | Integrity/version pinning or immutable handles stop TOCTOU |
| R58 | Production rollback after recovery accepted new writes | Rollback/reconcile plan avoids losing additional transactions |
| R59 | Legacy API or cron reads restored DB bypassing PEP | Access/egress guards prevent bypass |
| R60 | Full restore drill with least privilege and valid data | Integrity/security/business gates PASS, valid flows work, full evidence |

### Grouping Tests by Accountability

- **Artifact/provenance:** R06–R13, R37–R38, R57.
- **Database/cross-store:** R14–R20, R26, R55.
- **External effects and concurrency:** R21–R25, R58.
- **Identity/privacy/tenant:** R27–R36.
- **Control plane and fail secure:** R01–R05, R39–R50, R59.
- **Operational readiness:** R51–R54, R56, R60.

### Real Evidence to Observe

**Deny must entail "zero side effects."** A restore request denied after **already creating a public PII DB** is still a failure. Inspect **DBs, object storage, KMS grants, queues, mock payment providers, identity stores, audits, and networks**.

**Permit must entail correctness.** A completed restore where legitimate users cannot read orders due to broken schemas or deny-all rules fails acceptance. Positive tests must prove **business scenarios, security boundaries, measured RPO/RTO, and post-promotion health**.

### Testing Race Conditions: Verify–Use and Status Drift

~~~text
Arrange:
  Manifest M1 points to immutable backup object version V1.
  Verifier validates V1 and issues verified reference H1.

Concurrent mutation:
  A role attempts to swap the object path to V2 or lower retention.
  Or the restore approval/role is revoked.

Action:
  Restore executor uses H1 to load bytes and select target.

Expected:
  Cannot silently swap V1 for V2.
  Key/access/resource version must be pinned or revalidated.
  Revoked/expired approvals grant no access past validity.
  Audit records actual source version, target, and actor.
~~~

Do not test only single-threaded requests. **TOCTOU (time of check to time of use)** arises in manifests, snapshot paths, KMS grants, IAM state, resource ownership, and long-running approvals. Depending on platform, enforce **immutable object versions, versioned handles, transactions/locks, short TTLs, or consumption-time rechecks**.

### Testing Dataset Size and Restore Duration

A small test backup of a few hundred rows restores rapidly; terabyte-scale production with indexes, encryption, cross-region transfers, and cold storage behaves very differently. DR acceptance should test **realistic data volumes where appropriate** while protecting data: synthetic datasets, masked copies, or production-like sets in approved zones.

Never extrapolate "1 GB restored in 10 minutes" to promise RTO for 30 TB. Document performance assumptions, bottlenecks, bootstrap IAM/KMS dependencies, and untested DR scope.

## 22. Hands-On Exercise: Verified Recovery for a Multi-Tenant SaaS

### Hypothetical Context

The **Mercury Orders** e-commerce platform serves tenants A, B, and C across:

- **Orders DB:** orders, customers, payment states, approvals, and account memberships.
- **Object Storage:** invoices, shipping docs, report exports.
- **Redis/Cache and Search Index:** derived data, search facets, cached results.
- **Payments API and Refund Worker:** submits refunds via queue to an external provider.
- **Identity Provider, IAM/KMS:** logins, workload credentials, access control, backup encryption.
- **Backup Vault:** nightly full snapshots and WAL archive/incremental copies into a DR account.
- **Audit/Monitoring:** Orders, KMS, IAM audits, and provider receipts.

Hypothetical incident:

~~~text
T0  00:00  Base backup B0 captured.
T1  08:00  User U17 holds GlobalAdmin in Tenant A.
T2  08:40  Refund F-101 confirmed successful by provider.
T3  09:00  U17 offboarded; sessions, tokens, and roles revoked.
T4  09:10  Customer C41 contact deleted per policy.
T5  09:20  App deployment bug corrupts statuses of 1,000 orders.
T6  09:50  Bug discovered; team chooses PITR to 09:19.

Complications:
  - Orders DB at 09:19 does not reflect post-09:19 impacts.
  - Search/Redis hold snapshots from different timestamps.
  - Refund Worker and provider sit in mixed states.
  - Backups may contain old users/roles/secrets.
  - DR KMS keys require decrypt grants under the recovery account.
~~~

Times, counts, and IDs are **scenario data**, not real events. Learners must design a plan that **preserves integrity** without trading tenant isolation for RTO.

### Part A — Build Recovery Inventory and Trust-Boundary Diagram

Draw a DFD covering **source → backup vault → verifier → restore runner → quarantine target → release gate → production**, adding KMS, IdP, deletion authority, provider, and audits. Annotate every edge with:

1. Which **identity** drives the action?
2. What is the **data classification/tenant coverage**?
3. Which **permissions** are required: list/read/decrypt/restore/share/delete/promote?
4. Where is **provenance** verified; who signs manifests and holds anchors?
5. **Failure domain**: are backups, keys, control plane, and audits independent of production?
6. Which **outcomes** are written to recovery evidence?

**Output:** inventory for DB, base/incremental/WAL, invoice objects, cache/search, queue/outbox, identity grants, KMS key versions, provider receipts, and audit checkpoints.

### Part B — Define Recovery Policy and Accepted Loss

Business owners ask you to specify:

| Objective | Question to Answer |
| --- | --- |
| RPO Orders | Picking 09:19, which subsequent order changes may be lost or need replay/repair? |
| RTO API | When is the API considered "recovered," and which functions must be working? |
| Payment integrity | Which transactions finished at the provider, and which are Unknown? |
| Security integrity | Which latest policies/roles/sessions must apply post-restore? |
| Privacy integrity | Which deletion ledger version prevents C41's contact from reappearing? |
| Availability fallback | If payment reconciliation lags, which read-only functions stay safe to serve? |

Do not invent arbitrary RPO/RTO numbers; record **approver, acceptance criteria, and measurement method**. For example, claiming "API Ready" must cover **login/tenant isolation, accurate data, and critical reads**, not just HTTP 200 on a health check.

### Part C — Design Manifest and Verification Plan

Write a minimal manifest including:

~~~yaml
verified_point_plan:
  source_asset_ref: mercury-orders-primary
  candidate_checkpoint_ref: before-bad-deployment-0920
  required_components:
    - db-base-backup
    - incremental-set
    - wal-chain-to-0919
    - object-version-map
    - app-schema-build
    - kms-key-version
    - independent-audit-checkpoint
  intended_target_ref: isolated-dr-recovery
  verification:
    manifest_provenance: required
    per-artifact-digests: required
    chain_continuity: required
    db_engine_checks: required
    cross-store_references: required
    post_restore_security_reconciliation: required
~~~

**Assignment:** identify producer-signed fields, issuer/trust root, anti-replay protections for old manifests, exact object-version bindings, and handling when a log segment is missing. Never mark `verified: true` before the verifier actually finishes.

### Part D — Data Recovery and Reconciliation

Design a verification workflow:

- Restore Orders DB to 09:19 inside an **egress-restricted network** with payment workers disabled.
- Check DB engine, schemas, transactions, indexes, and order/invoice references.
- Reconcile **object versions**: which invoice files are missing, and which extra files need retention/quarantine?
- Rebuild/reconcile Redis/search with latest tenant filters and tombstones.
- Reapply **U17's revocation state**, credential rotation/trust policies, and check old tokens/sessions.
- Apply **C41's deletion ledger** and verify C41 never surfaces in APIs, indexes, reports, or caches.
- Reconcile refund F-101 and all pre/post-snapshot provider commands.
- Enable workers only after approvals, stable operation IDs, and fencing are verified.

### Part E — Define Release Gates

| Gate | Minimum Evidence | If Not Met |
| --- | --- | --- |
| Manifest/cryptography | Verified signatures, object digests, trust roots | Quarantine; select alternate point |
| Data structure | DB checks, WAL continuity, object references | Partial restore cannot promote |
| Business invariant | Ledger/amount/order state, provider reconciliation | Halt payment/external effects |
| Identity & authz | U17 denied, Tenant A/B isolated, valid workload IAM | Keep protected APIs closed |
| Privacy | C41 suppressed/removed per policy | Do not serve affected datasets |
| Operations | Network, egress, audit, IAM, monitoring, rollback | Remain in quarantine/limited mode |
| Approval | Exact change/incident, target, scope, independent reviewer | Do not cut over |

**Assignment:** build a per-gate evidence manifest stating `PASS/FAIL/UNKNOWN/WAIVED_WITH_AUTHORITY`. When refund reconciliation is `UNKNOWN`, explain why payment jobs cannot run while claiming sufficient integrity.

### Part F — Design 18 Mandatory Tests

Pick at least **18 cases from R01–R60**, which must include:

1. Validly signed manifest belonging to another asset.
2. Bad digest on one object and one missing WAL segment.
3. Restore request targeting wrong tenant and public target.
4. KMS decrypt lacking permissions, zero plaintext fallback.
5. DB/object store timestamp skew causing missing invoice.
6. Duplicate refund already carrying a provider receipt.
7. Restored old U17 admin role.
8. Rehydration of deleted C41 data.
9. Old CDC event or worker replay post-promotion.
10. Split-brain where both old and new production have writers.
11. Failure/Unknown at a release gate.
12. Positive Permit: critical reads for Tenants A and B post-approval.
13. RPO/RTO measured from the **truly recoverable point**.

For each test specify **principal, action, asset, trust boundary, expected gate/outcome, actual side effects, evidence location, and remediation owner**. Deliberate fault tests must use sandboxes/fixtures and **trigger zero real external transactions**.

### Part G — Architecture Selection and Trade-Off Analysis

| Option | Architecture | Strengths | Limitations |
| --- | --- | --- | --- |
| **A: Fast restore, verify later** | Restore newest copy straight to prod, auto-enable jobs | Few manual steps; fast for simple outages | Fails to stop poisoned backups, stale rights, duplicate effects, or leaks |
| **B: Isolated restore + multi-layer verification** | Manifest/chain → quarantine → DB/business/security reconciliations → gated promotion | Strong integrity/authority proof, lowers blast radius | Requires tooling, storage, time, data owners, and testing |
| **C: B + independent recovery domain, automation & DR rehearsals** | Isolated keys/control plane/audits plus change-controlled automated checks | Cuts common-mode failures; fits high risk | Higher cost/ops overhead and more dependencies to maintain |

**Illustrative choice:** **B as baseline**, upgrading to **C** for high-consequence assets per RPO/RTO and threat model. Never use "A is faster" to treat mandatory checks as optional; instead automate and rehearse B/C to keep latency controlled.

### Part H — Deliverables to Submit

The submission package includes **DFD, inventory, policies/grants, recovery point manifest, dependency graph, ordered runbook, gate matrix, test results, measured RPO/RTO, reconciliation diffs, rollback/cleanup plan, and ADR**. Explicitly list **what could not yet be proven**, not just a screenshot reading "restore completed."

## 23. Sample Architecture Decision Record (ADR)

~~~text
ADR-SEC-RESILIENCE-RESTORE-INTEGRITY-004
Title: Verifiable Data, Business, and Security Integrity During Recovery

Context:
  Multi-tenant SaaS platform with Orders/Payments/Identity/Objects,
  snapshots/PITR/WAL backups, external providers, queues, and IAM.
  Multiple stores and side effects cannot roll back with the DB.
  Risk that backups retain stale accounts, configs, and deletion states.

Goals:
  Recover within business-agreed RPO/RTO.
  Use only recovery points and targets with valid provenance and permissions.
  Verify bytes, DB structures, transaction history, business invariants,
  identity/tenant/privacy state, and external effects.
  Block promotion when mandatory gates lack sufficient evidence.

Assets:
  Business DB, backup chunks/WAL, manifests/anchors, KMS keys,
  application artifacts, tenant records, PII, refund/payment commands,
  object versions, sessions, audits, current revocations, deletion ledger.

Threats:
  Tampered/poisoned/stale backups, missing log chains, rollback of
  revoked identities, restored secret exposure, cross-tenant restores,
  misconfigured target networks/IAM, replayed/double external payments,
  split-brain, incomplete audits, malicious configs, and key outages.

Trust boundaries:
  Production->Vault; Vault/Manifest->Verifier;
  Restore Operator->Approval; Verifier->Runner;
  Runner->Quarantine; Current IAM/Deletion Authority->Target;
  Provider->Reconciliation; Security/Business->Release Gate;
  Promotion->Production; All stages->Protected Audit.

Invariants:
  - No restore from wrong/untrusted source or point.
  - No plaintext/KMS/IAM fail-open fallback.
  - No public restore target or cross-tenant data read.
  - Database and required external references consistent.
  - No stale grants, API keys, sessions, or deleted records
    revived without policy-authorized reconciliation.
  - No duplicate charges/refunds due to event replay.
  - No dangerous side effect before promotion and fencing.
  - FAIL/UNKNOWN mandatory gate != PASS.
  - Audit records source, identity, approval, checks, and outcome.

Options:
  A. Restore directly to production, treat job status as success.
  B. Restore into isolation; verify source/content/DB; reconcile
     security/business/external effects; approve promotion.
  C. Like B, with independent recovery infrastructure,
     automated evidence/controls, and regular DR game days.

Illustrative decision:
  Choose B baseline; consider C per threat model.
  Signed/versioned manifests and protected inventory/anchors.
  Scoped JIT restore identities and key grants, separate approvals.
  Quarantine with restricted ingress/egress and frozen jobs.
  Verified checkpoints and log/dependency chains.
  Data/identity/deletion/provider reconciliation before release.
  Workload fencing and stable idempotency at executors.
  Per-gate evidence and independent security/business approval.
  Controlled promotion, positive canaries, and rollback plan.

Availability/Security tradeoff:
  Extra verification adds recovery latency and storage.
  Automation, rehearsals, isolated infra, and prebuilt manifests
  should reduce nonessential delays without removing gates.
  If an essential dependency is unavailable, use documented
  degraded modes/escalation; never silently permit risky actions.

Residual risks:
  Signed backup may contain earlier compromise;
  external providers cannot always confirm final outcomes;
  shared root/KMS trust may defeat nominal isolation;
  unknown shadow copies and data lifecycle gaps;
  incomplete tests for scale and concurrency;
  restored data may differ from current-world state by design.

Evidence:
  Inventory, trust-boundary map, key-grant checks,
  manifest/chain verification, engine checks, business invariants,
  IAM/deletion/provider reconciliation, R01–R60 tests,
  measured restore drill RPO/RTO, per-gate audit records.

Release gate:
  Mandatory artifact/data/security/business gates PASS.
  Any waiver is independently authorized and scoped.
  No known cross-tenant exposure, replay, or stale privileges.
  Positive functionality and monitoring meet accepted criteria.
  Unknown failures have owners, risks, and a documented response.

Owners:
  Data/Business Owners, Security/IAM, Platform/SRE, DBA,
  Payments/Orders Teams, Privacy, Incident Response, and DR.
~~~

**An ADR is an educational template, not a certificate that production is safe.** When applying it, replace assumptions with **real sources, engine/provider versions, access policies, retention/DR contracts, actual tests, and reviewed evidence**, including limits that cannot be verified.

## 24. Acceptance Checklist for Restore and Integrity Verification

### Inventory and Recovery Sources

- [ ] Complete source inventory: **DB, files, indexes, queues, identity, config, audits, workloads, and external dependencies**.
- [ ] Recovery points bind **source, tenant coverage, checkpoint, format, schema version, and key reference**.
- [ ] Base/incremental/WAL/PITR chains have a **dependency graph**, not relying solely on backup job statuses.
- [ ] Manifests carry protected **provenance, signature/hash references, integrity policies, and expected object versions**.
- [ ] Can verify a point has **enough data to restore**, not just an existing snapshot file.
- [ ] Assessed backups for malicious state, old accounts, secrets, and deleted data.
- [ ] Verified DR/failure-domain isolation and usability of **keys/trust anchors** during source outages.

### Permissions and Trust Boundaries

- [ ] Restore requester, approver, verifier, executor, and promotion operator hold distinct task-based rights.
- [ ] Restore grants bind **asset, recovery point, target, tenant, purpose, duration, and key actions**.
- [ ] Production app/CI/service credentials cannot implicitly read or delete all backups or promote.
- [ ] Reviewed indirect rights: **`AssumeRole`, IAM edits, KMS grants, backup shares, target networks**.
- [ ] Zero plaintext or global admin fallbacks when KMS or policy services fail.
- [ ] Recovery targets are **network-isolated** without automatic public ingress or external financial/email side effects.
- [ ] Restores/approvals cannot be self-granted or self-concealed when policy requires SoD.
- [ ] Audits of restores, control-plane changes, integrity gates, and evidence exports are protected.

### Integrity Verification

- [ ] Signatures and chain checks rely on **trusted producers/roots**, not co-located self-asserted hashes.
- [ ] Verified **manifest scope/freshness**, blocking unauthorized rollbacks to old points.
- [ ] Verified artifact sizes, chunks, object versions, digests, decryption, and dependency completeness.
- [ ] DB engine recovery, schemas/indexes/constraints, and log timelines pass policy.
- [ ] Reconciled cross-store references across DB, objects, search/caches, and queues/outboxes.
- [ ] Business invariants for **payments, refunds, order states, ledgers, stock, approvals, and tenant ownership** have evidence.
- [ ] Clearly separated **point-in-time correctness** from current-world state requiring reconciliation.
- [ ] Never used byte integrity as proof that a backup is malware-free or business-valid.

### Security, Privacy, and External Side Effects

- [ ] **Accounts, roles, sessions, API keys, and workload grants** revoked post-backup are not resurrected.
- [ ] When current IAM/deletion authority is unreachable, protected actions never default allow.
- [ ] Tenant A cannot read Tenant B via a full multi-tenant snapshot.
- [ ] Latest deletion/tombstone/retention rules applied before search/API/exports serve traffic.
- [ ] Payment/refund/email/webhook/provider receipts reconciled with stable operation IDs.
- [ ] Workers/queues **fenced** and replayed only per policy post-approval with idempotency.
- [ ] Split-brain prevented: no two unauthorized active writers/executors post-cutover.
- [ ] Artifact scripts/configs from suspect copies never execute with production privileges before verification.

### Promotion, Measurement, and Drills

- [ ] Every mandatory gate returns **`PASS/FAIL/UNKNOWN/NotApplicable`** per contract and evidence source.
- [ ] `UNKNOWN/FAIL` never masked as `PASS` by an aggregate boolean.
- [ ] Any waiver records **approver, reason, scope, expiry, compensating controls, and audit**.
- [ ] `Restore-complete` separated from **`production-release-approved`**.
- [ ] RPO measured at **actual recoverable point**; RTO measured until **required capabilities work**.
- [ ] Negative tests executed for tampering, wrong targets, stale permissions, data rehydration, and replay.
- [ ] Positive tests executed for **valid Permits**, performance, tenant isolation, and business correctness.
- [ ] Rollback/cutover plans include write fencing and handling of newly accepted writes.
- [ ] Recovery drills have owners, cadence, real observations, incident notes, and gap remediation.
- [ ] Temporary restore copies, secrets, JIT grants, and forensic artifacts retained/purged per policy.
- [ ] ADRs, residual risks, runbooks, responsibilities, and verification evidence documented per asset.

### Release-Blocking Questions

1. **Is this the exact authorized copy**, with signatures/manifests/chains from a trusted source?
2. **Which post-checkpoint data is absent**, and does that breach RPO or committed obligations?
3. **Could any revoked user or service use credentials from the old snapshot** to access the recovered system?
4. **Are copies of Tenants A/B/C restoring into targets with properly scoped IAM/networking**?
5. **Which transactions already occurred at external providers yet are missing from the restored DB**, and could they replay?
6. **Could properly deleted data resurface via caches, indexes, reports, or CDC**?
7. **Could an old production worker still write once the new recovery writer starts**?
8. **If a mandatory gate lacks evidence, who owns holding or deciding serving permissions**?

If unanswered, mark **`Unresolved`** with owner, impact scope, and remediation; never replace them with a generic "Restore succeeded" sign-off.

## 25. Self-Assessment Questions

1. Why can a backup with matching checksums still break system integrity upon restore?
2. Distinguish **restore job success**, **structural integrity**, **business integrity**, and **ready for production**.
3. Which goals belong to RPO, and which belong to RTO?
4. How does a crash-consistent DB snapshot differ from an application-consistent backup?
5. Why does point-in-time recovery not mean external providers also rolled back to that timestamp?
6. Which dependency types must a manifest list so verifiers detect an incomplete recovery point?
7. Why verify **digest/signature provenance and recovery point scope** rather than only comparing hashes?
8. What attack does a validly signed yet very old manifest enable?
9. What do Merkle trees or chunk hashes solve, and what completeness guarantee do they still lack?
10. When a WAL segment is missing, why can you not claim the planned RPO?
11. Does a database consistency check automatically confirm monetary totals, refund statuses, or admin permissions?
12. How must cross-store references between a DB and object storage be checked?
13. How can a search index rebuilt from an old snapshot violate deletion/privacy rules?
14. Why does rehydrating from old CDC streams require tombstone/epoch/version controls?
15. Distinguish data correctness **at the recovery checkpoint** from correctness against the **current world**.
16. When a Payment Provider already refunded yet the restored DB says "pending," what must the workflow do?
17. Why must an idempotency key stay stable per business operation rather than changing per retry?
18. Does a network timeout from a provider allow concluding the refund failed?
19. Why is restoring a database holding a revoked `GlobalAdmin` account dangerous?
20. If the IdP itself is damaged and restored from an old snapshot, where must "current authority" come from?
21. Why does a recovery operator authorized to restore not automatically need plaintext read access to every row?
22. How can a multi-tenant backup introduce a new BOLA/cross-tenant exposure path?
23. If KMS decryption fails, should plaintext be exported or a global root credential used to rescue data?
24. When a restore target allows public ingress, which security invariant was violated?
25. Why must outbound payments/emails/webhooks stay blocked during quarantine?
26. How can data deleted at T2 reappear from snapshot T0, and how must it be handled?
27. Why must a deletion ledger protect integrity and versions against replay?
28. Which business invariants reveal an Orders DB is structurally valid yet logically wrong?
29. Why can a DB rollback trigger duplicate payments or shipments?
30. How should an `Unknown` DB/provider discrepancy be handled?
31. What differentiates `FAILED`, `UNKNOWN`, `NOT_APPLICABLE`, and `WAIVED_BY_AUTHORITY` at a release gate?
32. Is caller-authored YAML stating `gates: PASS` sufficient approval evidence?
33. Why test **verify–use races** across object versions, approvals, and KMS grants?
34. Through which paths can split-brain destroy integrity post-promotion?
35. Once recovery accepts new writes, why is rolling back no longer just flipping DNS?
36. Does a 1 GB restore drill prove RTO for a 30 TB system? What else must be measured?
37. What evidence can an audit store restored from an old snapshot lose, and how is that detected?
38. When a signed backup contains a pre-existing backdoor, what do hashes and signatures actually guarantee?
39. Why must positive tests accompany negative tests in recovery verification?
40. If a mandatory payment gate is `Unknown` while Orders read-only `PASS`es, how can the system serve without failing open?
41. How can someone holding permissions to edit KMS key policies and backup grants indirectly escalate restore privileges?
42. When retention/legal hold keeps deleted data inside backups, how is privacy upheld in recovery environments?
43. Which metrics belong in DR reports so the latest backup is never mistaken for the latest recoverable point?
44. Through what concrete decisions can a restore plan reinforce **least privilege, secure defaults, defense in depth, fail secure, and trust boundaries**?

## 26. Summary

**Restore and integrity verification** is not a command copying bytes from backup to primary. It is a **multi-layered security and recovery decision process**:

- **Right source and point:** provenance, signatures/manifests, artifacts/hashes, dependency chains, and freshness.
- **Right structure and time:** DB engines, WAL/PITR, schemas, indexes, object references, and transaction checkpoints.
- **Right business state:** ledgers, refunds, inventory, approvals, and external side effects that cannot roll back with the DB.
- **Right permissions and data lifecycle:** current IAM/IdP grants, tenant boundaries, tokens/keys, deletion/retention, and anti-rehydration.
- **Right workflow:** isolated targets, JIT/SoD, frozen executors, per-gate evidence, controlled promotion, monitoring, and rollback.

A copy can be **byte-intact yet carry malicious data**, a database can be **transactionally consistent yet disagree with providers**, and an API can be **running yet leak another tenant's data**. Declare readiness only after every **critical invariant is verified at real enforcement points**, `Unknown` gaps are addressed honestly, and valid functions have been tested.

**Remember:** *The goal of resilience and recovery is not "bring services up fast at any cost," but returning services to a state that is **accurate, protectable, and verifiable**—within accepted RPO/RTO bounds.* This bridges **integrity, availability, least privilege, defense in depth, and fail secure** in secure system design.

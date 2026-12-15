# Snapshot cleanup — Cleaning up data snapshots in Development and testing

## 1. What is snapshot cleanup?

**Snapshot cleanup** is the process of **identifying, evaluating, restricting access to, deleting, or expiring data/state snapshots** that are no longer needed, while preserving snapshots that retain a valid purpose or retention obligation. In development and testing, snapshots can hold all or part of a database, filesystem, container volume, virtual machine, test result set, notebook, test failure artifact, or data copied from production.

Within the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, snapshot cleanup is not merely about saving disk space. It ensures **classification, purpose specification, reduction of copied data, permission boundaries, retention enforcement, deletion, and protection of copies/logs/test data across the entire lifecycle**.

Example:

~~~text
Production orders DB
   -> approved temporary DB snapshot
   -> restricted test environment restore
   -> Docker local volume
   -> failed test artifact + screenshot
   -> object storage copy
   -> cloud backup / device sync
~~~

Deleting the initial snapshot does not automatically delete data restored into a test database, or other exports, volumes, logs, and backups. Conversely, an apparently “old” snapshot might still support disaster recovery, an investigation, or an approved regression reproduction. Therefore **cleanup eligibility** is a decision based on purpose, dependencies, retention, and holds—not creation date alone.

### 1.1. Learning objectives

After this lesson, learners will be able to:

1. Distinguish snapshots, backups, clones, images, checkpoints, test artifacts, and exports.
2. Inventory snapshots across cloud services, databases, developer machines, CI/CD, Kubernetes, and AI systems.
3. Evaluate **purpose, owner, classification, environment, tenant, retention, holds, and dependencies** prior to deletion.
4. Design snapshot lifecycles to curb production data copies in dev/test.
5. Delete snapshots strictly within scope and handle parent/child links, reference counting, clones, versions, and shared storage.
6. Prevent pipelines, restores, replays, or scheduled jobs from recreating validly deleted data.
7. Write manifests, policy as code, pseudo-orchestrators, and per-target verification workflows.
8. Test that cleanup never accidentally deletes backups/evidence tied to active purposes.
9. Protect access permissions, encryption keys, audits, and data residing inside snapshots.
10. Build runbooks for forgotten snapshots, snapshots containing PII, accidental deletions, and policy-compliant recovery.

### 1.2. Lesson scope

This lesson focuses on **snapshot cleanup in development and testing**, and does not replace the full data backup/disaster recovery strategy. Snapshots preserved for DR, business continuity, records management, or legal holds must follow dedicated policies. When speaking of “deletion,” distinguish **removing a logical reference**, **deleting the current version/file**, **reclaiming physical blocks/bytes per backend**, and **destroying decryption capability**; these states are not equivalent.

## 2. Snapshot types to distinguish

| Type | Example | Where it lives | Risk |
|---|---|---|---|
| **Database snapshot** | Managed DB snapshot/PITR point | DB service/object backend | Contains full records and historical logs |
| **Database dump** | `pg_dump`, SQL/CSV/Parquet export | Local disk, bucket, CI artifact | Independent copy, easy to disseminate |
| **Filesystem snapshot** | Copy-on-write volume/filesystem | Workstation, NAS, cloud disk | Retains files deleted from current view |
| **VM snapshot/image** | VM disk/memory image | Hypervisor/cloud account | May contain credentials, memory/secrets |
| **Container volume snapshot** | Snapshot of test-stack DB volume | Container host/cloud volume | Survives container shutdown |
| **Container image layer** | Image containing fixtures/files | Registry/cache/worker | Old layers persist after new builds |
| **Kubernetes VolumeSnapshot** | CSI snapshot of a PVC | Cluster/storage provider | Depends on `VolumeSnapshotContent`/retention |
| **CI test snapshot** | Golden output, HAR, test-report attachment | CI artifact store | May hold response bodies/tokens |
| **UI snapshot** | Screenshot, visual regression baseline | Repo, image storage | Exposes on-screen information |
| **IDE/debug snapshot** | Heap dump, profiler trace, notebook output | Local workspace/tool cache | Raw memory/data and secrets |
| **Analytics/ML snapshot** | Training/evaluation snapshot, feature export | Lakehouse/notebook/model registry | Record linkage, long retention |
| **RAG/vector snapshot** | Chunk/index backup | Vector DB/object store | Chunks/embeddings/metadata persist |
| **Application checkpoint** | State file, queue consumer checkpoint | Staging/event systems | Can replay/recreate deleted records |
| **Backup/archive** | Restore point, immutable archive | DR vault/provider | Separate retention obligations |

### 2.1. “Snapshot” has no universal definition across platforms

A “snapshot” may be metadata referencing shared data blocks, a copy-on-write chain, a full copy, an incremental changeset, or an application state capture. **Never assume deleting a snapshot immediately reclaims all bytes**, nor assume every snapshot can restore independently.

### 2.2. A snapshot can hold both data and access credentials

VM/disk snapshots or heap dumps can hold `.env` files, private keys, database credentials, cookies, session tokens, query results, and log files. Accordingly, a snapshot's classification must reflect **the most sensitive data it could contain**, never labeled “Internal” solely because it belongs to staging.

### 2.3. A “golden snapshot” is not always fake data

A golden test fixture may have started from production data with a few fields masked. Require provenance and linkability checks. Even a screenshot or HAR with synthetic usernames can still carry **real tokens** if the test used production credentials.

## 3. Snapshots, backups, clones, and checkpoints differ

| Object | Typical purpose | What to check before cleanup |
|---|---|---|
| Test snapshot | Reproduce state for a test/release | Test still active, owner, retention |
| Recovery snapshot | Restore service | Recovery objectives, dependency chain |
| Clone | Environment with separate logical copy | Active consumers? New data written? |
| Backup | Recovery after failure/data loss | DR policy, immutability, legal holds |
| Checkpoint | Resume pipeline/job | Job still running? Replay needs old data? |
| Export | Transfer data to another tool/recipient | Recipients, links, downloaded copies |
| Cache | Speed up processing/rendering | TTL, invalidation, regenerable data |
| Test evidence | Explain build/regression failure | Keep raw copy or minimal metrics only? |

### 3.1. An old snapshot is not automatically unneeded

A snapshot taken before a major migration may be an approved rollback point. A debug snapshot after a bug is closed may no longer have a purpose, yet if tied to an active incident investigation, it may require retention under a separate evidence mechanism. Require **owner + decision + retention**, never just an `old` label.

### 3.2. Modified clones must be treated as separate assets

A DB clone may start from a source snapshot yet accumulate migrations, writes, and test results. Deleting the source snapshot does not delete the clone; deleting the clone does not necessarily free snapshots the clone referenced. Copy inventories and lifecycles must track them separately.

### 3.3. Cleanup differs from retention policy enforcement

A daily snapshot cleanup job cannot decide on its own whether each object is eligible for deletion. **Retention policy** defines conditions/exceptions; the **cleanup worker** executes within scope; **verification** proves the result.

## 4. Purposes of snapshots in development/testing

### 4.1. Potentially valid purposes

- Reproducing a complex bug under an owned case.
- Validating migrations and rollbacks within an approved deployment window.
- Testing recovery, chaos scenarios, or availability on synthetic data.
- Establishing visual regression baselines using fake accounts.
- Testing data contracts, schema/feature flags, and backward compatibility.
- Measuring performance on a synthetic dataset modeling target distributions.
- Reproducing security bugs with synthetic secrets/actors.
- Preserving evidence for a specific incident or obligation in a protected vault.

### 4.2. Weak or insufficient rationales

- “We might need it again later.”
- “The previous team left it here, so keep it.”
- “Storage costs are negligible.”
- “It's encrypted, so retention doesn't matter.”
- “The filename says `sanitized`, so it's probably safe.”
- “Keeping all production data on a laptop makes debugging easier.”
- “Just delete every snapshot older than 30 days because nobody queried it.”

**Every purpose must have scope, an owner, and an end condition**. When purpose cannot be determined, record `REVIEW_REQUIRED` or apply temporary access restrictions—never guess at keeping forever or blindly delete data that might be under a hold.

## 5. Data classification and necessity matrix for snapshots

A snapshot can be a **multi-category data container**. Inspect which records/fields are actually captured and what can be minimized before taking the snapshot.

| Data category | Needed in tests? | Preferred approach | Watch out for |
|---|---|---|---|
| Customer name/email | Usually no | Synthetic unique identities | Masked values remain linkable |
| Phone/address | Only for validation/flow tests | Dummy/sandbox contacts | Never send real SMS/parcels |
| Transaction IDs | When testing concurrency | Synthetic IDs | Stable IDs enable joins |
| Order events | Testing state transitions | Deterministic event fixtures | Old events can replay |
| Payment tokens | Never use prod tokens | Sandbox/payment stubs | Tokens inside images/logs |
| Access tokens/secrets | No | Disabled test secrets | Memory/core dumps remain sensitive |
| Session cookies | Testing auth | Synthetic isolated sessions | HAR/headers holding cookies |
| SQL schema/indexes | Often yes | Schema-only export | SQL comments or seeds holding PII |
| Histograms/perf stats | Sometimes needed | Approved aggregated stats | Rare cohorts can identify individuals |
| Support chat/free text | Usually no | Synthetic content | Regex masking easily misses PII |
| ML training records | Approved research cases | Synthetic/approved benchmarks | Model snapshots, embeddings keep copies |
| Audit/evidence | Only when authorized | Minimal protected metadata | Never dump an entire incident |

### 5.1. Minimize data **before taking the snapshot**

Taking a full database snapshot with hundreds of sensitive columns when tests need only monthly row-count distributions is excessive. Where supported, build a **filtered and transformed test dataset projection inside a protected zone**, then snapshot that minimized dataset. Never pull raw data to a dev machine to mask afterward.

### 5.2. Avoid treating de-identification as safe by default

Dropping email while keeping customer ID, rare locations, granular timestamps, and event chains can still permit re-identification. An output is anonymous only after evaluation against a threat model; otherwise, continue enforcing classification and retention.

### 5.3. Synthetic data still needs realistic scenarios

Synthetic snapshots for integration tests should cover NULLs, duplicate keys, timezones, stale versions, race conditions, RLS/tenant scopes, and retention holds. A snapshot packed with production rows does not inherently test better than a compact fixture with clear expected outcomes.

## 6. Threat model: snapshots no longer belong to “one system”

### 6.1. Risk paths

~~~mermaid
flowchart LR
  A["Production/test source"] --> B["Snapshot job"]
  B --> C["Primary snapshot store"]
  C --> D["Restore to dev/staging"]
  D --> E["Local DB/VM/volume"]
  E --> F["IDE/debug/log/export"]
  C --> G["Replica/backup/version"]
  C --> H["External sharing or vendor"]
  F --> I["Git/CI/AI tools"]
  G --> J["Restore/replay paths"]
~~~

### 6.2. Actors and permissions

| Actor | Capabilities | Risk |
|---|---|---|
| Developer | Create/restore snapshots in test env | Accidentally copying production or sharing |
| CI/CD runner | Auto-create artifacts/test snapshots | Copies persisting in long-lived artifacts |
| DBA/cloud admin | Snapshot DBs and restore broadly | High privilege, overly broad tenant scope |
| Platform operator | Delete snapshots/volumes/storage | Accidentally deleting DR chains or legal holds |
| Support engineer | Download reproducer files | Uploading to tickets/chat/SaaS |
| ML engineer | Cache dataframes/checkpoints | Long-lived training snapshots |
| External vendor | Receive snapshot copies or logs | Different retention/subprocessors |
| Attacker | Access workstation, CI, or storage | Recovering PII/secrets from old snapshots |

### 6.3. Typical threats

1. A production snapshot used in QA without equivalent access controls.
2. Snapshots containing decrypted secrets surviving in disk blocks/heap dumps.
3. Test snapshots retained past their purpose or after project closure.
4. Snapshot deletion breaking a mandatory DR/rollback restore point.
5. Logical snapshot deletion leaving dependent clones/versions intact.
6. Cleanup script wildcards deleting another tenant's or project's data.
7. Restoring an old snapshot resurrecting validly deleted data.
8. CI artifacts or visual snapshots inadvertently publishing PII in a PR.
9. Snapshots shared externally with no recipient register.
10. Cleanup audits copying the raw snapshot “as proof.”

## 7. Inventory: knowing which snapshots exist, who owns them, and what depends on them

### 7.1. Minimum metadata

~~~yaml
snapshot_asset:
  snapshot_ref: snap-opaque-42
  snapshot_type: database_test_snapshot
  provider_ref: approved-cloud-project-A
  account_ref: test-environment-account
  region_ref: approved-region-1
  storage_resource_ref: protected/snapshots/snap-opaque-42
  source_asset_ref: catalog/commerce-orders-test
  source_version_ref: source-version-7
  environment: non-production
  tenant_scope_refs: [TENANT-TEST-A]
  classification: restricted_pending_review
  owner_ref: qa-platform-team
  creator_workload_ref: approved-test-snapshot-job
  purpose_ref: migration-regression-2026
  approved_case_ref: case-opaque-42
  created_at: 2026-11-30T08:00:00Z
  last_review_ref: review-opaque-42
  retention_policy_ref: policies/test-snapshot-retention
  hold_registry_ref: records/snapshot-holds
  dependent_restore_refs: []
  clone_refs: []
  replica_refs: []
  external_copy_register_ref: snapshot-copy-register-42
  status: active
~~~

This YAML is an **illustrative governance schema**, not a direct cloud/Kubernetes/DB API. Snapshot refs and object names can still be sensitive internal data, requiring restricted permissions and retention on the registry itself.

### 7.2. Discovery sources

- Cloud provider inventories, tags, and snapshot listing APIs.
- Database system catalogs, managed DB snapshot/PITR configs.
- Kubernetes CSI `VolumeSnapshots`/PVC bindings and cloud volumes.
- CI pipeline artifacts, build retention settings, and test reports.
- Docker/Podman volumes and container image registries.
- IDE/DB client/notebook workspace file inventories **within authorized scope**.
- Object versioning, lifecycle rules, replication, and DR vaults.
- Tickets/approval records, export/recipient registers, and data lineage.

### 7.3. The map must include “unknown” and “external”

An inventory cannot claim to discover every downloaded CSV, local disk image, or externally sent file. When information is incomplete, record `UNKNOWN_NEEDS_REVIEW` or `RECIPIENT_CONFIRMATION_PENDING`—never equate “not found” with “does not exist.”

## 8. Snapshot lifecycle: from creation, sharing, and use to deletion

~~~mermaid
flowchart TD
  A["Use case + data minimization"] --> B["Approval / owner / source scope"]
  B --> C["Snapshot created and classified"]
  C --> D["Registered with copy/clone lineage"]
  D --> E["Scoped access / use / monitoring"]
  E --> F{"Purpose active and retention valid?"}
  F -->|"Yes"| E
  F -->|"Unknown"| G["Restrict / review"]
  F -->|"No"| H["Deletion candidate"]
  H --> I["Hold + dependency + backup review"]
  I --> J{"Eligible scope approved?"}
  J -->|"No"| G
  J -->|"Yes"| K["Stop creators / freeze version"]
  K --> L["Delete eligible snapshot & copies"]
  L --> M["Verify per target + restore barriers"]
  M --> N["Case closed for declared scope"]
~~~

### 8.1. Useful states

~~~text
ACTIVE
PURPOSE_REVIEW_REQUIRED
RETENTION_OR_HOLD_REVIEW
ELIGIBLE_FOR_DISPOSITION
DEPENDENCY_REVIEW
CREATORS_DISABLED
DELETE_REQUESTED
ACTIVE_SNAPSHOT_REMOVED
COPY_OR_VERSION_PENDING
RETAINED_WITH_REASON
PARTIALLY_VERIFIED
VERIFIED_FOR_DECLARED_SCOPE
FAILED_NEEDS_RECONCILIATION
~~~

A snapshot may legitimately require continued retention, yet must be moved to restricted storage. `RETAINED_WITH_REASON` differs from `DELETED`; never conflate their counts.

### 8.2. TTL must come from an authoritative policy

TTLs for test snapshots can anchor on job completion, case closure, or `created_at` per policy. Never use an arbitrary day count to override DR/hold obligations. When retention dates depend on transaction dates or incident schedules, verify timezones/UTC and clock sources.

### 8.3. Stop snapshot-creating sources

If a nightly cron still generates `debug-snapshot` or a CI job keeps uploading PII screenshots, cleanup only treats symptoms. Fix the pipeline at the point of creation, disable retired jobs, and enforce the snapshot creation contract.

## 9. When is deleting a snapshot permitted?

### 9.1. Preconditions before irreversible action

1. Accurately identify the snapshot resource/version, environment, account/region, and tenant.
2. Source/copy lineage covers the action scope, avoiding confusing a snapshot with a live disk.
3. Purpose, owner, and retention policy checked at the appropriate time.
4. No legal holds/records/recovery obligations conflict with deletion.
5. Clones/child snapshots, dependent restores, jobs, images, and recovery chains evaluated.
6. Backup windows, rollback plans, and approved DR objectives considered.
7. Writers/schedules at risk of recreating the snapshot handled within scope.
8. Scope/action approval and least-privilege worker identity in place.
9. Expected resource version or equivalent guard present if supported by the backend.
10. Method in place to verify deletion, pending versions/replicas, and metadata-only auditing.

### 9.2. Decision matrix

| Purpose | Hold/retention | Dependency | Action |
|---|---|---|---|
| Retired | Expired, no hold | None | Eligible for deletion |
| Active migration | Within approved window | Rollback required | Retain with owner review |
| Unknown | Unknown | Unknown | Restrict/investigate |
| Retired test copy | Expired | Clone still used | Review clone/copy, do not assume full cleanup |
| Active DR snapshot | Valid DR policy | Restore chain | Retain under DR policy |
| Retired | Legal hold scoped to data | May be evidence | Retain held scope/review |
| Retired | Expired | Old CI artifacts in vendor | Delete eligible local + follow-up recipient |
| Retired | Backup still retained | No active use | Remove eligible active/copies, control backup restore |
| Tenant A expired | Tenant B still needed | Shared volume | Granular action; no blind whole-volume deletion |

### 9.3. “Snapshot unused for 90 days” is only a signal

Not querying a snapshot for 90 days does not prove it is unneeded: a restore point may be reserved for failures or quarterly/annual reporting. Combine owner confirmation, DR catalogs, scheduled jobs, access logs, holds, and purpose state.

## 10. Deletion manifest: delete only approved targets

A snapshot cleanup case should have a **manifest** prior to deletion, listing known targets, dependency reviews, actions, versions, and verification methods. Never place raw payloads inside the manifest.

~~~yaml
snapshot_cleanup_case:
  case_ref: CLEANUP-SNAPSHOT-OPAQUE-42
  requester_ref: test-platform-owner
  authorization_ref: approved-disposition-42
  purpose_ref: completed-migration-test
  policy_version: snapshot-lifecycle-v3
  requested_at: 2026-11-30T08:00:00Z

  target:
    snapshot_ref: snap-opaque-42
    snapshot_type: managed_database_snapshot
    environment: test
    cloud_account_ref: approved-test-account
    region_ref: approved-region-1
    expected_snapshot_version: opaque-version-3
    tenant_scope_ref: tenant-test-A
    classification: restricted

  eligibility:
    purpose_review_ref: closed-purpose-42
    retention_review_ref: retention-cleared-42
    hold_review_ref: holds-none-for-approved-scope-42
    dependent_clone_review_ref: clone-reviewed-42
    recovery_impact_review_ref: dr-reviewed-42
    approved_action: delete_eligible_snapshot_only

  related_targets:
    - ref: db-snapshot
      action: provider_specific_snapshot_delete
      state: pending
    - ref: restored-qa-db
      action: separate_disposition_review
      state: review_required
    - ref: ci-artifact
      action: delete_expired_ci_artifact
      state: pending
    - ref: object-version-copies
      action: reconcile_versions_and_replicas
      state: pending
    - ref: provider-backups
      action: controlled_retention_and_restore_gate
      state: retention_governed

  execution:
    stop_recreation_jobs: required
    revalidate_hold_and_version: true
    stable_operation_key: snapshot-case-42
    retries: bounded_with_reconciliation

  audit:
    raw_snapshot_payload_in_event: false
    per_target_verification_required: true
    completion_scope: explicit
~~~

### 10.1. A manifest is not automatic approval

A script setting `approved_action: delete` does not grant authority to delete. The case must reference an authentic approval source and be validated before any irreversible action.

### 10.2. Granularity must be checked

If a volume/snapshot holds both tenants A and B, a decision to delete only A does not permit deleting the whole volume. Execute scoped logical deletion, migrate B first, or architect per-tenant snapshots to fit policy.

### 10.3. Metadata can also be sensitive

A file path with an email/tenant ID or a screenshot name can disclose information. Prefer opaque IDs and protected manifests, and keep secrets out of tickets, labels, and CI logs.


## 11. Database snapshots, PITR, and managed database clones

Database snapshots are frequently used to test schema migrations or reproduce bugs. However, a **database-level snapshot** can preserve every source record at a point in time, including PII/secrets and data under legal hold. Using production snapshots “to have realistic data” in dev/test should not be the default choice.

### 11.1. Know the actual backend

Managed PostgreSQL/MySQL/NoSQL services, storage snapshots, point-in-time recovery, and read replicas behave differently:

- Manual snapshots may have separate lifecycles from automated backups.
- PITR uses log history/WAL/binlog and retention policies, not necessarily a standalone snapshot object.
- Clones may use shared storage blocks/metadata or physical copies depending on the backend.
- Restoring from a snapshot creates a new database that must be governed as an **active data copy**.
- Deleting a snapshot reference may not immediately delete shared physical blocks.
- Snapshot deletion can be asynchronous and blocked by resource/hold dependencies.

**Never use one generic CLI command across all providers**. Verify account, resource ID, region, version, locks/retention, and actual provider semantics before deletion.

### 11.2. PostgreSQL schema-only example to replace data snapshots

~~~bash
# Demo of a schema-only approach; not a command to run blindly in production.
pg_dump --schema-only --no-owner --no-privileges \
  --dbname="$APPROVED_TEST_DB_URL" \
  --file="test-schema.sql"
~~~

A schema-only dump can still contain comments, function definitions, default values, extension/config details, or internal identifiers; review the output before committing to a repo. Never put passwords in shell arguments or echo DB URLs containing secrets into logs. For migration data, pair with a synthetic seed script instead of a full production dump.

### 11.3. When a snapshot must be restored for an approved case

~~~text
approved test case
  -> check purpose and eligibility
  -> restore into isolated, short-lived environment
  -> restrict IAM/network/export
  -> apply current deletion/tenant/field restrictions
  -> execute test without raw dumps to logs
  -> stop workloads and dispose restored DB/volumes
  -> reconcile source snapshot and backup lifecycle
~~~

A snapshot may be permitted only inside a secure remote workspace; permission to restore does not automatically grant permission to download to a laptop.

### 11.4. Shared source record risks

If a snapshot holds records for multiple tenants, a test case involving tenant A does not grant developers permission to view tenant B. App-level RLS may not enforce on a DBA-level restore or SQL dump; apply row/field minimization **before taking the snapshot**, or use isolated test data.

### 11.5. Do not use `DROP DATABASE` as a substitute for scoped cleanup

Dropping an entire restored DB may be right if the environment holds only one test case and has no other users/retention needs. Yet when multiple jobs share a staging database, dropping destroys valid data. Require environment ownership, dependency locks, and explicit approval.

## 12. Filesystem snapshots and local developer machines

Operating systems and filesystems can retain versions, restore points, or backups. A developer deleting `customer.csv` from a workspace cannot assume old copies vanished from OS snapshots, cloud sync, or external drives.

### 12.1. Areas to inventory within authorized scope

- Test-workspace directories and registered Downloads folders.
- VM images, disk backup folders, and workspace snapshots.
- IDE local history, database client export histories, and notebook checkpoints.
- Temporary files, crash/heap dumps, and debugger outputs.
- Browser caches, cookies, IndexedDB, and HAR exports used in testing.
- Mobile emulator/app test databases and screenshots.
- Managed device backups, synced work folders, and shared drives.
- Development container bind mounts and persistent volumes.

Never scan personal data on unmanaged devices outside your authority/scope. Endpoint management/DLP may be used within organizationally permitted scope, with proper notice and metadata minimization.

### 12.2. Rules for local snapshots

1. Default to **synthetic fixtures** so no PII snapshots are created.
2. When an exceptional local snapshot is created, attach owner, purpose, classification, and expiry.
3. Use managed encrypted storage, screen locks, EDR, and least-privilege file permissions.
4. Block unapproved cloud-drive sync on folders holding sensitive data.
5. Never commit snapshots/binary dumps to Git/LFS.
6. Restrict app/IDE plugins and remote-support tools from accessing sensitive workspaces.
7. Cleanup must include files, imported DBs, exports, temp files, and in-scope snapshots/backups.
8. Verify residual status at system snapshot/sync providers as practically feasible.

### 12.3. File deletion differs from secure deletion

On SSDs, copy-on-write filesystems, encrypted volumes, or cloud-backed folders, overwriting a file with traditional tools may **not overwrite the physical blocks**. Never promise “physical secure erase” just because a delete/overwrite command succeeded. Rely on platform lifecycle mechanisms, encryption/key management, and avoiding raw local storage from the start; describe outcome scope accurately.

## 13. VM snapshots, images, and block storage volumes

### 13.1. VM images can contain substantial unintended data

A dev VM built from a production-like image can hold:
- Application secrets/configs and cached credentials.
- SSH keys, cloud CLI profiles, or service-account tokens.
- SQL dumps, heap dumps, test data, and log files.
- Browser sessions, cached objects, and local notebooks.
- User home files, package manager configs, and shell histories.

**Machine-level snapshots** usually have broader scope than a specific dataset, so classify them by the data they could contain rather than by resource name alone.

### 13.2. Dependency chains and incremental snapshots

In many storage systems, snapshots share blocks; deleting one snapshot may shift dependencies or let the provider reclaim blocks without breaking surviving snapshots. Conversely, some systems require keeping parent/child chains for restores. Inspect actual semantics—**never automatically delete “parent snapshots”** by creation-age heuristics.

### 13.3. Decisions by resource lifecycle

| Resource | Checks |
|---|---|
| VM instance | Test/owner still active? Running jobs? |
| Boot/data volumes | Still attached, retained, shared? |
| Manual snapshots | Purpose/hold, consumers, version |
| Golden images | Used for CI base, DR, or test baseline? |
| Image layers | Secrets/PII in older layers? |
| Cross-account share | Who still holds restore rights? |
| Cross-region replica | Copy needs separate lifecycle? |

### 13.4. Snapshot sharing is data sharing

Sharing a disk snapshot with another account/partner lets that party **restore all underlying data**, even if intended only as a debug image. Track recipients, access scope/expiration, encrypted snapshot sharing constraints, and downstream confirmation on removal.

## 14. Docker/Podman volumes, container images, and compose stacks

### 14.1. Stopping a container does not delete its volume

A local PostgreSQL/Redis/Elasticsearch container commonly uses a named volume. Once the container is removed, the volume can persist and hold rows/logs/indexes. Docker image layers can also retain files copied into the build context at an earlier step.

### 14.2. Compose template using synthetic fixtures

~~~yaml
services:
  test-db:
    image: postgres:16
    environment:
      POSTGRES_DB: app_test
      POSTGRES_USER: test_user
      POSTGRES_PASSWORD: synthetic_local_only
    volumes:
      - test_db_state:/var/lib/postgresql/data
    ports:
      - "127.0.0.1:55432:5432"
    networks:
      - isolated_test

networks:
  isolated_test:
    internal: true

volumes:
  test_db_state:
~~~

This is an **illustrative learning example**: the plaintext password in Compose is a test-only value, never a production secret; an internal Docker network also does not replace authentication if a service has other access paths. `test_db_state` persists until cleaned per authority and policy.

### 14.3. Never run indiscriminate broad deletion commands

Volume/image prune commands or `docker compose down -v` can wipe test data another project still needs if poorly scoped. Clean only the **exact stack, volume, project label, and owner** after dependency review. Cleanup commands need target-list previews, version/resource guards, and reconciliation.

### 14.4. Docker builds and layer retention

If a Dockerfile `COPY`s a file containing secrets/PII into a layer and deletes it in a later `RUN`, the data can still reside in the image's older layer. **Never put raw dumps/secrets into the build context**; use synthetic fixtures, build secrets, and proper ignore rules. For exposed images, review registry tags/digests, caches, mirrors, and old layers—not just the current file.

### 14.5. Container logs are copies

A failed test can print SQL query results, bearer tokens, or PII to container logs; cleaning up the DB volume does not erase logs if a log driver or CI already shipped them elsewhere. Enforce logging minimization at the source and retention on runtime/container logs as well.

## 15. Kubernetes PVC, VolumeSnapshot, and ephemeral environments

### 15.1. Kubernetes involves multiple linked objects

- `PersistentVolumeClaim` (PVC): storage claim for a workload.
- `PersistentVolume` (PV): underlying volume/lifecycle.
- `VolumeSnapshot`: logical snapshot object (when CSI supports it).
- `VolumeSnapshotContent`: maps snapshot to backend and deletion policy.
- StorageClass/CSI drivers, cloud snapshots, and backup operator resources.
- Helm releases, ephemeral namespaces, secrets, logs, and job artifacts.

Deleting a namespace does not mean every PV/backend snapshot disappeared, especially when reclaim/deletion policies are set to retain or a backup operator copies snapshots separately. Verify the specific **driver/version/policy**.

### 15.2. Cleanup by ownership graph

~~~mermaid
flowchart TD
  A["Ephemeral test namespace"] --> B["Workload/Job"]
  B --> C["PVC"]
  C --> D["PV / cloud disk"]
  C --> E["VolumeSnapshot"]
  E --> F["VolumeSnapshotContent"]
  F --> G["Backend storage snapshot"]
  B --> H["Logs, reports, artifacts"]
  G --> I["Backup/replica/restore"]
~~~

### 15.3. Policy for test namespace snapshots

~~~yaml
ephemeral_test_snapshot_policy:
  namespace_pattern_ref: approved-test-envs
  purpose_ref: integration-regression
  owner_label_required: true
  classification_label_required: true
  default_fixture_source: synthetic
  snapshot_creation:
    authorization_ref_required: true
    source_pvc_scope_required: true
  cleanup:
    triggers:
      - approved_test_run_complete
      - environment_retired
    review:
      - restore_dependency
      - legal_hold
      - snapshots_shared_across_namespaces
      - volume_and_content_deletion_policy
    delete_targets:
      - approved_volume_snapshots
      - eligible_backend_snapshot_resources
      - eligible_pvc_pv_after_workload_end
    unknown: review_not_force_delete
  audit:
    record_resource_refs_not_snapshot_contents: true
~~~

This is a sample policy, **not an automatic Kubernetes configuration**. Never blindly set `deletionPolicy: Delete` on every `VolumeSnapshotClass` without reviewing its impact on needed recovery points.

### 15.4. Namespace-scoped cleanup is insufficient across namespaces/clusters

A backup operator may ship snapshots from a test cluster to another object store or DR account. Those artifacts need their own owner/retention. If data is restored into another cluster, that is an active copy requiring inventory.

## 16. CI/CD pipeline snapshots, build artifacts, and test failure captures

### 16.1. CI readily retains data longer than a single test

Unit/integration tests can emit:
- Screenshots/videos from browser automation.
- HAR/network traces holding headers, cookies, and response data.
- XML/HTML test reports and attachment dumps.
- Local DB test snapshots or exported tables.
- Application debug logs, heap dumps, and stack traces.
- Build caches, Docker layers, and machine images.
- Failed-job artifacts uploaded to vendor-hosted CI storage.
- PR comments or issue attachments containing raw output.

### 16.2. Never capture raw production by default

CI must use test credentials and synthetic fixtures. If a pipeline receives production data, fix the architecture/permissions immediately rather than merely slapping a TTL onto artifacts. A test job on a public fork/PR has a different threat model than a protected internal branch.

### 16.3. Snapshot-on-failure must filter prior to storage

~~~text
test fails
  -> collect error code, sanitized stack, test run ID
  -> redact/restrict screenshots and DOM captures
  -> omit Authorization/Cookie from HAR/network logs
  -> avoid writing full request/response bodies
  -> store limited artifacts in protected CI workspace
  -> enforce retention and access policy
~~~

Automated redaction can make mistakes, especially on images/DOM/nested JSON. For sensitive data, it is better **not to capture** or to capture strictly against proven synthetic test fixtures.

### 16.4. CI artifact retention differs from complete object deletion

Deleting an artifact in the UI or shortening a retention setting generally affects provider-managed copies per platform semantics. Account for caches, runner workspaces, external artifact mirrors, downloads, and backups. Never claim bytes were physically reclaimed just because an artifact disappeared from the UI.

### 16.5. Test reports are also data requiring classification

Test case names containing emails/IDs, output SQL parameters, screenshot filenames, or serialized expected responses can leak data. Audit/CI logs must not hold raw PII even if the artifact zip is deleted later.

## 17. IDE, debugger, heap dumps, and notebook checkpoints

### 17.1. Automatically generated snapshots

| Tool | Potential snapshot | Control |
|---|---|---|
| IDE local history | Versions of files/dumps | Workspace/data minimization |
| DB client | Query result grids, saved SQL/exports | Do not query raw unless needed |
| Debugger | Variables, memory watches | Never capture secrets |
| JVM heap dump | Object memory with PII/tokens | Restricted access and lifecycle |
| Profiler | Request names, SQL/call stacks | Sanitize attributes |
| Jupyter notebook | Serialized output cells, checkpoints | Clear sensitive outputs and review copies |
| Notebook autosave | Old copies in checkpoints/cloud sync | Retention/cleanup |
| Terminal/shell | History, scrollback, transcripts | Never enter plaintext credentials in commands |
| Clipboard | Copied rows/passwords | Device policies and user training |

### 17.2. Heap dumps are highly sensitive

A JVM heap dump generated on OOM can contain tokens, passwords, customer records, and intermediate serialization buffers. Never download production dumps to personal machines by default; use restricted diagnostics or synthetic reproduction. When collected for an incident, treat as high-classified evidence with access controls, retention, and an approved analysis workspace.

### 17.3. Notebook checkpoints are not harmless files

Deleting a source CSV while keeping a notebook with `df.head()` output can still preserve rows, plots, text snippets, and customer-linkable metadata. Cleanup must cover output cells, notebook checkpoints, exported figures, local caches, and cloud notebooks within authorized scope.

### 17.4. “Clear output” does not erase Git history

If a notebook already committed sensitive output to Git, clearing output in the working tree does not erase existing commits or remote clones. Follow a response workflow: restrict access, evaluate exposure, rotate credentials if present, and review history rewrites and recipients—never delete an entire repo unilaterally to “clean up.”

## 18. Browser, mobile emulator, and visual regression snapshots

### 18.1. Browser storage and HAR

Browsers used in tests can retain cookies, `localStorage`, IndexedDB, service worker caches, saved passwords, devtools network logs, and HAR captures. Sharing a profile across tests/tenants can leak data between sessions. Prefer isolated ephemeral browser profiles and synthetic users.

### 18.2. Screenshots can expose both foreground and background

Visual regression snapshots can capture customer names, addresses, QR/barcodes, tokens in URLs, or internal dashboards. Before saving test artifacts, render fake fixtures, use UI test mode, and avoid screenshotting real users. Never rely on drawing a black rectangle after uploading an image to SaaS if the raw original remains on the backend.

### 18.3. Mobile emulators/simulators hold state

Mobile tests can store app databases, keychain/session tokens, photos, notification contents, and screenshot captures. Uninstalling an app does not always prove emulator snapshots or CI-managed device images were erased. Enforce reset lifecycles, isolated test accounts, and retention reviews.

### 18.4. Local test profiles and remote browser providers

A remote browser testing SaaS may retain videos, network logs, and screenshots. That is a new **recipient** requiring a contract/copy inventory—never assume “it's just running cloud tests” permits sending PII.

## 19. Test database seeds, migration snapshots, and rollback points

### 19.1. Snapshots used to test migrations

A pre-migration snapshot can serve as a rollback point per the deployment plan. Retain it until migration exit criteria are approved, but never extend indefinitely “in case we ever need to roll back.”

### 19.2. Safe exit criteria

- Migration/rollback validation passed in synthetic/staging.
- Data owner and deployment owner confirm the snapshot is no longer needed for the plan.
- DR/backup provides an alternative valid recovery path.
- No open incident/hold or active agreed rollback window remains.
- Dependent environments or PITR requirements have been reviewed.
- Copy/clone/backup inventory is clear and a deletion manifest exists.

### 19.3. Test data snapshots do not automatically belong in permanent regression storage

If tests have deterministic seeds/scripts, **regenerating fixtures from code** is usually better than keeping binary snapshots for months. Ensure reproducibility and pinned dependency versions; if a snapshot holds complex state not yet easily simulated, document the rationale and a review deadline.

### 19.4. SQL seeds can contain real data

A seed file generated from a production query and committed to a repository is a snapshot in text form. When testing uniqueness/dates/amounts, generate synthetic rows. Never use real phone numbers/emails as “demo examples” merely because they look like test data.

## 20. Data science, ML training, and vector/RAG snapshots

### 20.1. An ML snapshot is not just a raw CSV

A pipeline may store data shards, train/validation splits, cached tokenizations, embeddings, feature snapshots, labels, evaluation prompts/responses, model checkpoints, and experiment tracking artifacts. Each copy has its own retention and purpose/recipient; never assume deleting the source file removes all derivatives.

### 20.2. Model weights and data snapshots differ

Deleting a training dataset from object storage **does not automatically make a trained model forget the data's influence**. Resolving a deletion request affecting training data requires reviewing provenance, dependencies, technical feasibility of retraining/unlearning, and applicable obligations. Never promise “unlearned” solely from snapshot cleanup.

### 20.3. Feature stores and serving state

Deleting an offline feature snapshot can leave online feature rows, model caches, or deployed model dependencies intact. If a feature still serves a valid model, do not break availability merely because it has `old` in its name; conduct consumer/retention reviews and migration planning.

### 20.4. RAG corpus snapshots

A RAG document can expand into extracted text, chunks, embeddings, vector indexes, rerank caches, and source versions. A vector DB snapshot holds not only vectors, but often raw chunk text/metadata as well. When a purpose ends, cleanup must address those representations and index backups.

### 20.5. Evaluation datasets should also use fake data when possible

Evaluation sets built from real support tickets, emails, or messages can contain PII for many people. Prefer synthetic cases; if evaluation on real records is necessary, apply dedicated approved purpose, classification, access scope, retention, deletion, and provider policies.

## 21. Object storage versions, archives, and external copies

### 21.1. Deleting the current object is insufficient with versioning

A snapshot file written to an object store can have current and noncurrent versions, delete markers, replicas, and lifecycle history. Calling delete by key may only hide the current view or insert a marker, depending on the provider. Implement a **version-aware deletion plan** and check object locks/retention.

### 21.2. Object storage cleanup flow

~~~text
resolve snapshot_ref and object manifest
  -> check purpose/hold/retention and version
  -> block new writes or snapshot regeneration
  -> list current and eligible noncurrent versions
  -> inspect replicas and dependent clones
  -> invoke scoped provider-specific deletes
  -> reconcile listing/operation states
  -> record pending provider-backup retention
~~~

Never delete immutable/locked objects against policy. Never assume every cloud provider shares identical APIs or consistency guarantees.

### 21.3. Archives and cold storage are not deletion

Moving a test snapshot from a hot bucket to cold archive still retains the data. Once purpose expires with no retention obligation, a multi-year archive can become overretention. Set clear expiry/reviews rather than using “cheap archive” as a substitute for a retention decision.

### 21.4. Recipient copies

Snapshots shared with a QA vendor, managed CI service, or external data-science workspace do not vanish when the source bucket is emptied. Maintain a recipient register, revoke access, request confirmation, reconcile provider backups, and track status as **pending/confirmed/not-verifiable**.

### 21.5. Never store snapshots at public URLs

A signed URL to an object snapshot can leak via chat/tickets/logs. Token expiry/revocation does not delete copies downloaded earlier. Use short-lived purpose-scoped URLs, restrict recipients, track data copies, and never embed raw customer IDs in object keys.


## 22. Encryption, key lifecycle, and crypto-erasure

### 22.1. Encryption protects data; it does not justify long retention

A snapshot encrypted at rest lowers risk if raw storage read access is lost, yet if developers/runners hold decrypt access, the snapshot still exposes original data. Encryption never replaces purpose/retention, source minimization, or copy/recipient controls.

### 22.2. Data and keys can be shared

One encryption key may protect multiple DB snapshots, volumes, and data required to be kept. **Destroying a key to “erase” one snapshot** can render other snapshots or held records unrecoverable. Maintain key-to-data lineage covering DEKs, KEKs, escrow, key versions, and backups.

### 22.3. Crypto-erasure requires strict conditions

| Condition | Why required |
|---|---|
| Encryption domain matches exact scope | Avoids destroying out-of-scope data |
| No surviving plaintext exports/copies | Deleting a key does not delete plaintext |
| No recoverable key copies/escrow | If decryptable, not crypto-erased |
| Key deletion actually completed | Disabled/scheduled is not destroyed |
| No hold/DR requirements | Avoids destroying evidence/recovery |
| Metadata and old logs reviewed | PII may remain outside ciphertext |
| Outcome reported at verified level | Never promise physical overwrite |

### 22.4. Key deletion is usually a separate operation

Some KMS platforms enforce a waiting period or pending deletion; never treat a “scheduled” status as complete. For vendor/cloud-encrypted snapshots, know who holds the keys and which copies remain decryptable.

## 23. Dependency graph and cleanup order

### 23.1. A snapshot has hidden dependencies

~~~mermaid
flowchart TD
  A["Source dataset"] --> B["Snapshot S1"]
  B --> C["Restored test DB R1"]
  B --> D["Incremental snapshot S2"]
  B --> E["Shared image I1"]
  C --> F["Notebook export N1"]
  C --> G["CI screenshot/log L1"]
  D --> H["DR restore chain"]
  E --> I["Ephemeral test VM"]
  F --> J["Cloud sync copy"]
~~~

Deleting S1 does not automatically delete R1, I1, notebook outputs, or external copies; yet S1 may affect S2/the restore chain depending on storage semantics. Before deletion, query **upstream references, downstream consumers, clones/replicas, and restore requirements**.

### 23.2. Recommended order in principle

1. Verify purpose and legal/records holds.
2. Stop or reconfigure jobs that create new snapshots.
3. Inventory snapshots, restored clones, and downstream copies.
4. Identify resource IDs/versions and dependency edges.
5. Assess whether partial/field/tenant deletion is possible or partial retention is required.
6. Revoke unnecessary shares/access links.
7. Execute deletion on **eligible targets** per provider semantics.
8. Clean up derivatives/restored environments separately.
9. Reconcile object versions, replicas, backups, and recipients.
10. Verify that snapshots or deleted data are not recreated after restores/replays.

No single order fits every backend. If a dependency requires parent retention, or deleting the source first loses the mapping needed to locate copies, adjust and review the orchestration order.

### 23.3. Can deletion be replaced by detach/restrict?

If a snapshot is under hold yet overly broadly shared, the proper action may be **revoking external access and retaining it inside a restricted vault**. Revocation is not deletion; its status must be `RESTRICTED_RETAINED` with evidence and a review date.

### 23.4. Governing cross-tenant snapshots

A whole-database snapshot holding tenants A and B cannot delete only A at the snapshot level via a whole-resource delete API. Solutions include (a) targeted deletion inside a restored active copy, (b) rebuilding a separate scope-minimized snapshot, (c) a guarded retention exception, or (d) tenant-isolated snapshot architecture from the outset. Never drop a whole shared snapshot merely because A's purpose ended.

## 24. Restores and replays: preventing snapshots from resurrecting deleted data

### 24.1. Restoring an old snapshot can violate newer decisions

A test restore from last week's snapshot can bring back data for a subject deleted yesterday, or reinstate outdated permissions/labels. This is **data resurrection**, not merely a backup glitch.

### 24.2. Restore gate

~~~mermaid
flowchart TD
  A["Approved snapshot restore"] --> B["Isolated recovery workspace"]
  B --> C["Fetch latest deletion ledger,<br/>tenant ACL, classification and retention"]
  C --> D["Reapply approved deletes/restrictions"]
  D --> E["Refresh indexes, cache, search,<br/>RAG and feature stores when allowed"]
  E --> F["Validate purpose, test identities and DLP"]
  F --> G{"Safe to expose to test users?"}
  G -->|"No"| H["Quarantine + investigate"]
  G -->|"Yes"| I["Time-bound test access"]
  I --> J["Dispose restored copy and related artifacts"]
~~~

A snapshot may need retention for DR/holds, yet restoring it for testing cannot bypass **current deletion/authorization policies**. Without an up-to-date ledger and reapplication capability, never open the environment to arbitrary users.

### 24.3. Snapshots and CDC/event archives

Restoring an old test database can trigger consumers to replay old events and recreate deleted customers. Enforce version-aware deletion barriers, purpose checks, queue isolation, and idempotency. Never rely solely on client-supplied timestamps to judge event recency.

### 24.4. Test restores with synthetic subjects

~~~text
T0: Snapshot contains synthetic subject TEST-A.
T1: Approved deletion for TEST-A; ledger updated.
T2: Restore T0 snapshot into isolated test zone.
T3: Apply ledger before opening API or BI.
Expected: TEST-A is not served; other test data remains usable.
~~~

Testing only that snapshot restoration succeeds while skipping current permissions/deletions misses data resurrection.

### 24.5. The deletion ledger also needs minimization

A ledger may hold opaque subject/tenant refs and effective versions, which remain linkable data. Apply classification, access controls, and retention long enough for restore windows without keeping it indefinitely.

## 25. Deletion orchestration: multiple systems, no atomic transaction

Deleting a cloud snapshot, local volume, CI artifact, object version, and SaaS copy rarely happens inside one transaction. Use a **per-target state machine**, retries, idempotency, and reconciliation.

### 25.1. Orchestration pseudocode

~~~text
function cleanUpSnapshot(caseRef):
    case = loadAuthorizedCleanupCase(caseRef)
    verifyRequesterAndTargetScope(case)

    current = loadCurrentPurposeRetentionHoldAndVersion(case)
    if current.unknownOrChanged:
        markReviewRequired(case)
        return

    graph = resolveSnapshotDependenciesAndCopies(case.snapshotRef)
    if graph.hasUnknownCriticalDependency:
        restrictAsApproved(case)
        markReviewRequired(case)
        return

    stopOrReconfigureSnapshotCreators(case)

    for each target in case.approvedManifest:
        eligibility = revalidateTarget(case, target)
        if not eligibility.approvedForIrreversibleAction:
            recordTargetRetainedOrReview(case, target)
            continue

        key = stableOperationKey(
            case.id,
            target.systemRef,
            target.resourceRef,
            target.expectedVersion,
            target.approvedAction
        )

        outcome = target.adapter.execute(
            authorizedScope=target.scope,
            operationKey=key,
            expectedVersion=target.expectedVersion
        )

        if outcome.unknownOrPending:
            scheduleTargetReconciliation(case, target)
            continue

        evidence = target.adapter.verifyOutcome(
            target.scope,
            target.backendSemantics
        )
        recordMinimalEvidence(case, target, evidence)

    verifyRestoreBarriersAndNoRecreation(case)

    if allRequiredTargetsResolvedForApprovedScope(case):
        markVerifiedForDeclaredScope(case)
    else:
        markPartialWithOpenTargets(case)
~~~

This pseudocode is not an API for Kubernetes, Docker, managed DBs, or cloud storage. Real implementations require provider adapters, version/ETag preconditions where available, locks, retry budgets, timeouts, credential scoping, and error handling.

### 25.2. Use a stable operation ID

When a delete API times out, it is unknown whether the backend executed it. Do not change targets or mint a new operation key for blind retries; check operation status/listings/versions and retry idempotently only when semantics allow.

### 25.3. Never create a new backup just to roll back a hard delete

A worker exporting a full snapshot “just in case” before deletion creates **a brand-new sensitive copy**. If business continuity requires protection, use an approved mechanism with clear scope/retention—never self-copy raw data after retention ends.

### 25.4. Never roll back by resurrecting validly deleted data

If CI artifact deletion succeeds while a vendor copy fails, the case may be **`PARTIALLY_VERIFIED`**. Never restore a raw snapshot into the test workspace “to resync” and re-delete later. Complete the remaining pending target via its own workflow.

### 25.5. Batching, rate limits, and throttling

Cleaning thousands of snapshots/versions requires pagination, provider rate limits, retry-with-backoff, and blast-radius controls. Never use wildcards without an expected resource set. Set batch sizes, dry-run counts, run budgets, and circuit-breakers on large discrepancies.

## 26. Cleanup evidence and auditing without creating sensitive copies

### 26.1. Verification levels

| Evidence | What it can confirm | What it does not prove |
|---|---|---|
| Snapshot API delete acknowledged | Provider accepted/executed per contract | Physical bytes reclaimed |
| Catalog absent | Logical resource gone from listings | Backups/replicas/downloads gone |
| Version list reconciled | In-scope versions processed | External copies deleted |
| CI artifact missing | Artifact gone via CI UI/API | Runner caches/vendor backups erased |
| PVC/VolumeSnapshot absent | K8s object handled | Cloud backend disk deleted if policy retains |
| Docker volume absent | In-scope named volume gone | Host backups/image layers erased |
| Clone inventory resolved | Active/retired dependencies clear | Zero shadow copies exist |
| Restore gate test passed | Test scope does not serve deleted data | Every restore scenario was tested |
| SaaS receipt | Provider confirmed per terms/scope | All internal backup bytes gone |
| KMS key destroyed | Key material in scope unusable | Plaintext exports gone |

### 26.2. Metadata-only event

~~~yaml
snapshot_cleanup_event:
  event_ref: EVT-SNAPSHOT-CLEANUP-42
  case_ref: CLEANUP-SNAPSHOT-OPAQUE-42
  occurred_at: 2026-11-30T08:30:00Z
  actor_ref: approved-snapshot-cleanup-worker
  owner_ref: qa-platform-team
  target_ref: snap-opaque-42
  target_type: database_test_snapshot
  environment: test
  policy_version: snapshot-lifecycle-v3
  action: delete_approved_snapshot
  api_state: acknowledged
  verification_state: logical_snapshot_absent
  copy_states:
    restored_db: review_required
    ci_artifact: verified_removed
    backup: retained_per_approved_dr_policy
  evidence_ref: protected/snapshot-cleanup/42
  raw_snapshot_data_in_audit: false
  case_state: partially_verified
~~~

Never log connection strings, signed URLs, raw filenames containing emails, unmasked query rows, or snapshot payloads. Opaque refs can remain linkable and still require retention/ACLs.

### 26.3. Record partial states accurately

A case where the active snapshot is deleted while a copied QA database and provider backups remain pending must be reported as **partially verified**. `DELETE_REQUESTED`, `ACKNOWLEDGED`, `ACTIVE_ABSENT_VERIFIED`, `RETAINED_WITH_REASON`, and `CLOSED_FOR_SCOPE` are distinct states.

### 26.4. Audits must separate candidates, approved, executed, and verified

If a job discovers 50 “old snapshots,” do not report 50 deleted. Report: candidate count, approved count, active resources deleted, verified targets, retained-with-reason count, and pending external copies. Counting units must remain consistent (logical snapshots vs physical versions vs restored clones).


## 27. Policy as code for snapshot cleanup

An automated snapshot cleanup policy must define **creation declarations, retention deadlines, permissions, exceptions, dependencies, storage types, and verification levels**—not just a cron script deleting old files.

~~~yaml
snapshot_cleanup_policy:
  id: development-testing-snapshot-governance
  version: 2026-11-30-v1
  owner: data-governance-and-platform-security

  scope:
    environments:
      - approved-local-dev
      - test
      - staging
      - isolated-ci
    asset_types:
      - database_snapshot
      - database_dump
      - volume_snapshot
      - vm_image
      - ci_artifact
      - screenshot
      - har_capture
      - notebook_checkpoint
      - feature_or_rag_snapshot

  defaults:
    production_copy_to_local: prohibited_unless_exception_approved
    source_data_minimization: required
    synthetic_fixtures: preferred
    classification: inherit_highest_sensitivity_until_review
    unknown_owner_or_retention: restrict_and_review
    unknown_deletion_result: pending_reconciliation

  snapshot_create:
    purpose_ref: required
    owner_ref: required
    source_asset_ref: required
    tenant_and_field_scope_ref: required
    data_classification: required
    destination_and_recipient_ref: required
    retention_policy_ref: required
    copy_registry_ref: required
    production_source_exception_ref: required_if_applicable
    no_raw_credentials_in_artifacts: true

  disposition:
    trigger:
      - test_case_closed
      - migration_rollback_window_closed
      - test_environment_retired
      - approved_retention_deadline
      - privacy_minimization_review
    prerequisites:
      - source_and_snapshot_identity_verified
      - active_purpose_review_complete
      - retention_and_legal_hold_review_complete
      - clone_and_dependency_graph_resolved
      - recovery_chain_review_complete
      - recipient_and_copy_inventory_review_complete
      - expected_version_matches
    hard_denies:
      - unapproved_tenant_or_environment_scope
      - active_hold_in_target_scope
      - required_dr_or_restore_dependency
      - missing_irreversible_action_authority
    stop_recreation_jobs_before_delete: true
    object_version_awareness: required_if_supported
    provider_specific_deletion_semantics: required
    unknown_scope: do_not_force_delete

  execution:
    separate_snapshot_creator_and_deletion_roles: true
    least_privilege: required
    dry_run_target_manifest: required
    stable_operation_key: required
    idempotent_retry_or_reconciliation: required
    bounded_concurrency: required
    per_target_verification: required

  restore:
    isolated_recovery_zone: required
    current_deletion_ledger: required
    current_tenant_acl_and_label_policy: required
    do_not_serve_before_gate: true
    test_reproduction_cleanup: required

  evidence:
    raw_snapshot_content_in_audit: prohibited
    log_credentials_or_signed_urls: prohibited
    retain_opaque_target_and_policy_refs: true
    partial_and_exception_states: explicit
    evidence_retention_ref: policies/snapshot-deletion-audit

  change_review_on:
    - new_snapshot_provider_or_storage_class
    - backup_or_replication_policy_change
    - snapshot_sharing_enabled
    - data_classification_or_purpose_changed
    - new_ci_or_ide_artifact_capture
    - device_or_cloud_sync_policy_changed
    - new_ml_or_ai_snapshot_workflow
    - legal_hold_or_retention_policy_changed
    - restore_gate_or_cleanup_test_failed
~~~

This is a **reference DSL**, not a configuration that can be loaded directly into cloud/Kubernetes/CI systems. Each rule takes effect only when backed by resolvers, authorization decisions, provider adapters, and enforcement tests.

### 27.1. Creation and deletion permissions must be separated

A developer may create test snapshots inside an isolated environment without holding permission to delete organization-wide DR backups. A cleanup worker should only delete **approved targets**, lacking permissions to enumerate/download all production data or disable object locks.

### 27.2. TTL is insufficient without checking holds

A short-expiration lifecycle rule cleans up valid data cleanly in many cases. Yet if a snapshot sits under an approved evidence hold, retention rule, or migration rollback window, backend-compatible exceptions are required. If current TTL mechanisms cannot support selective holds, review the storage architecture before turning the rule on.

### 27.3. DLP scans assist discovery; they do not replace policy

A snapshot file matching no email regex can still contain binary tokens, hashes, or indirect identifiers. Source/provenance-based inventory and classification must be the foundation; DLP serves to supplement monitoring and catch data drift.

### 27.4. Metadata and policy versions are part of traceability

A deletion case approved under policy v2 may no longer be valid if a provider changes snapshot backends, owner/tenant changes, or a new hold is placed. Revalidate immediately before irreversible actions; if conflicts arise, stop/review rather than forcing through with `force=true`.

## 28. Testing snapshot cleanup and preventing accidental deletion

Tests must prove **eligible targets are deleted, obligated targets are preserved, real copies are handled, and restored snapshots never resurrect deleted data**. Use synthetic fixtures and negative test cases.

### 28.1. Decision and authorization test matrix

| Test | Scenario | Expectation |
|---|---|---|
| Retired test snapshot | Purpose closed, retention expired, no dependencies | Eligible per policy |
| Active test case | Test still under investigation | Do not delete |
| Migration rollback window | Rollback period still active | Retain |
| DR restore point | Snapshot is a recovery dependency | Retain/review |
| Unknown owner | Snapshot lacks an owner | Restrict/review |
| Missing purpose | Labeled only `temporary` | Do not auto-delete |
| Unused telemetry | Zero reads in 90 days | Do not infer eligibility |
| Expired retention | Past deadline, no hold | Clean within scope |
| Active legal hold | Snapshot holds preserved evidence | Do not delete held scope |
| Hold applied after approval | Job pending, hold appears | Recheck and stop |
| Hold release | Hold released with proper authority | Recompute eligibility |
| Retention time boundary | UTC/timezone cutoff | Do not delete prematurely |
| Wrong tenant | Tenant A requests deleting B | Deny |
| Wrong environment | Test case, production target | Deny |
| Wrong account/region | Similar resource name in another account | Deny |
| Stale snapshot version | Object changed since review | Precondition mismatch |
| Shared tenant volume | A expired, B still valid | Never delete whole volume |
| Unauthorized worker | Role lacks permission | Deny/alert; no admin fallback |
| Expired approval | Approval past deadline | Re-review |
| Unknown dependency | Unclear clone/restore chain | Review; never force delete |

### 28.2. Database, cloud, and storage tests

| Test | Scenario | Expectation |
|---|---|---|
| DB snapshot API accepted | Deletion job is asynchronous | Do not mark verified immediately |
| PITR still retained | Active snapshot gone, logs remain | Explicit retention exception |
| Restored database copy | Source snapshot deleted, restored DB persists | Copy target pending |
| Incremental chain | Parent/child dependency | Do not break required restore chain |
| Clone uses shared blocks | Parent snapshot referenced | Platform semantics reviewed |
| VM terminated | Disks/snapshots still exist | Inventory catches residuals |
| Final snapshot | DB deletion emits final backup | Explicit disposition |
| Docker container stopped | Named volume persists | Volume handled separately |
| Docker image layer | Synthetic marker in older layer | Scan/clean lineage |
| Compose cleanup | Command targets whole stack | Guard target scope |
| Kubernetes namespace deleted | PV/VolumeSnapshot retained | Backend object reconciled |
| CSI `deletionPolicy: Retain` | K8s snapshot object absent | Never report physical backend removed |
| Cross-region replica | Primary absent, replica remains | Pending/verify |
| Versioned object | Delete marker present, noncurrent file persists | Version-aware check |
| Object lock | Version locked by policy | Retain without bypass |
| Archive file | Object moved to cold tier | Never report deleted |
| Backend API throttling | Cleanup hits quota/rate limit | Bounded retry/backoff |
| API timeout | Delete outcome unknown | Reconcile |
| Parallel deletion workers | Same snapshot/version | Idempotent; no double-delete errors |
| Pagination | Multi-page snapshot list | No missed or duplicated targets |

### 28.3. Development artifacts and recipients

| Test | Scenario | Expectation |
|---|---|---|
| CI screenshot | Capture contains synthetic email | Never upload outside contract |
| CI HAR | Header contains synthetic token | Redaction/no capture |
| Test failure logs | SQL bind values hold marker | Never log raw |
| CI runner cache | Artifact deleted in UI, runner copy remains | Copy review |
| Git history | Text snapshot committed | Incident/copy review |
| Notebook saved output | CSV deleted, `.ipynb` retains rows | Checkpoint cleanup |
| IDE local history | Query result file persists | Managed local policy |
| Browser HAR/profile | Session tokens in test browser | Isolated cleanup |
| Mobile emulator | App data survives uninstall | Snapshot reset/verify |
| Build layers | Secret in earlier image layer | Remove vulnerable images/cache lineage |
| Cloud sync | Test dump auto-uploaded | Prevent/remediate recipient |
| Vendor CI platform | Provider retains artifacts per terms | Report pending/verified |
| Shared snapshot | Another account cloned it | Recipient confirmation |
| Direct URL | Snapshot link revoked, old download persists | Never claim gone everywhere |
| Masked-but-linkable fixture | Stable identifiers remain identifying | Classification controls remain |

### 28.4. Restore, privacy, and AI tests

| Test | Scenario | Expectation |
|---|---|---|
| Old snapshot restore | Deleted synthetic subject exists at T0 | Barrier enforced before serving |
| Deletion ledger unavailable | Restore lacks current state | Quarantine |
| CDC replay | Old event recreates record | Versioned barrier blocks |
| Old ACL in snapshot | User access since revoked | Apply current authorization |
| RAG vector backup | Document deleted, chunks/vectors remain | Target-specific cleanup |
| Feature snapshot | Offline gone, online store remains | Pending online reconciliation |
| Model-training copy | Dataset file gone, checkpoint remains | No unlearning claim |
| Shared encryption key | KMS key shared across datasets | Do not destroy |
| Key pending deletion | Key still recoverable | Never mark crypto-erasure completed |
| Audit event leak | Snapshot path/raw data in logs | Metadata-only |
| Unknown external copy | Incomplete copy inventory | Reopen/reconcile |
| Case partial | Active removed, vendor pending | Never mark fully completed |
| Synthetic DLP marker | Marker in out-of-scope artifact | Test fail/contain |
| Classification changed | Snapshot upgraded in sensitivity | Trigger access/review |
| Retention exception | Legal evidence must stay | Accurate retained state |

### 28.5. Reference synthetic test suite

~~~yaml
snapshot_cleanup_test_fixture:
  environment: isolated
  datasets:
    - ref: SYNTHETIC-TEST-A
      tenant: TENANT-TEST-A
      classification: restricted_test_marker
      contains_marker: SYNTHETIC_TEST_SECRET
    - ref: SYNTHETIC-TEST-B
      tenant: TENANT-TEST-B
      classification: internal
  snapshots:
    - ref: snap-test-A-old
      source: SYNTHETIC-TEST-A
      purpose: retired-regression
      hold: none
      replicas: [snap-test-A-replica]
      derivatives: [restored-db-A, ci-artifact-A]
    - ref: snap-test-B-needed
      source: SYNTHETIC-TEST-B
      purpose: active-dr-simulation
      hold: required_for_test
  expected:
    delete_snap_test_A_old_if_authorized: true
    preserve_snap_test_B_needed: true
    known_derivative_targets_reconciled: true
    backup_restore_applies_deletion_barrier: true
    test_secret_not_logged: true
    wrong_tenant_cannot_delete_B: true
    provider_pending_not_reported_as_verified: true
~~~

Never use production PII, real tokens, or snapshots holding real evidence to test deletion. All values belong to an isolated environment where deletion is safe and carries no business impact.

### 28.6. Testing invariants

~~~text
for each cleanup_case:
    assert requester_authorized_for_exact_environment_and_tenant()
    assert purpose_retention_hold_review_complete()
    assert snapshot_and_dependent_copy_manifest_exists()
    assert expected_version_matches_current_target()

for each irreversible_delete:
    assert target_is_approved_and_not_shared_outside_scope()
    assert no_unresolved_critical_recovery_dependency()
    assert worker_has_least_privileged_identity()
    assert retry_is_idempotent_or_requires_reconciliation()

for each required_copy_or_backup:
    assert status_is_explicit_and_evidence_supported()
    assert unknown_or_pending_is_not_marked_verified()

for each restore_or_replay:
    assert current_deletion_and_access_policy_applied_before_serving()
    assert cleanup_of_ephemeral_restored_environment_is_scheduled()
~~~

Pseudo-invariants are not an executable test framework; translate them into positive/negative tests, provider API mocks, and end-to-end checks on the relevant adapters.

## 29. Case study: cleaning up snapshots on a multi-tenant commerce platform

### 29.1. Context

A commerce platform operates production, staging, developer workstations, a managed PostgreSQL database, local Docker, a Kubernetes test cluster, CI artifacts, BI, and AI evaluation. This month QA completed a migration and discovered many old snapshots.

~~~text
Production orders + customers
  -> managed DB snapshot for migration
  -> staging restored DB
  -> exported QA test CSV
  -> developer local Docker volume
  -> CI screenshot/HAR
  -> object store versioned archive
  -> model evaluation notebook
  -> DR snapshot in protected vault
~~~

Assume data spans multiple tenants, includes contact/payment refs, one invoice under hold, and one subject with an approved deletion request dated after the snapshot. Each case requires independent review.

### 29.2. Ten scenarios

**A — Old regression snapshot:** Test snapshot taken when migration began; all tests passed and the rollback window closed. No known consumers remain; retention/holds reviewed.

**B — DR snapshot:** Same age, stored in the DR vault and still bound to active recovery objectives.

**C — Surviving Docker volume:** A developer deleted the SQL dump from `Downloads`, yet a local PostgreSQL volume holds all restored data.

**D — CI screenshot:** A failed test captured a screenshot holding customer info and uploaded it to an external CI vendor; the PR is closed.

**E — Retained VolumeSnapshot:** The Kubernetes namespace was deleted, yet `VolumeSnapshotContent`/cloud backend snapshots persist due to retention/reclaim policy.

**F — Shared snapshot:** One database snapshot holds tenants A and B. Owner A requests cleanup while B retains a valid purpose/hold.

**G — Old data resurrection:** After a subject received an approved deletion, QA restores an old snapshot and the test app serves the old profile again.

**H — Object versions:** A snapshot archive object was deleted by key, yet noncurrent versions and replicas persist.

**I — Evaluation notebook:** The ML team stopped an experiment; notebook checkpoints, feature snapshots, and evaluation outputs still hold linkable IDs.

**J — Key cleanup:** An engineer proposes destroying a KMS key shared across multiple snapshots to save deletion time.

### 29.3. Exercises

1. Classify A–J into **eligible, retain, review, restrict, pending** with concrete reasoning.
2. Build a snapshot inventory by `owner/source/purpose/classification/region/tenant/retention/hold/copies`.
3. Draw a dependency graph covering DB snapshot, restored DB, Docker volume, CI artifact, object versions, and DR vault.
4. Propose how to build a synthetic migration fixture instead of a production snapshot next time.
5. Contrast A and B: why is snapshot age insufficient to decide cleanup?
6. For C, explain why deleting the dump does not delete the volume and related logs/exports.
7. For D, propose containment steps and follow-up with the external CI vendor.
8. For E, distinguish Kubernetes API object deletion from the cloud backend resource.
9. For F, propose an action that does not delete tenant B's data.
10. For G, describe a restore gate applying the deletion ledger before test access.
11. For H, design version/replica reconciliation.
12. For I, distinguish notebook snapshots, vector/feature state, and model weights.
13. For J, explain shared-key blast radius.
14. Write a deletion manifest for A with case approval, expected version, copies, and verification states.
15. Propose 20 tests covering wrong tenant, hold changes, API timeouts, replays, and audits.
16. Write an honest status report when the active snapshot is deleted while vendor CI remains pending.

### 29.4. Guided solutions

| Case | Primary decision | Rationale |
|---|---|---|
| A | Eligible after verified review | Purpose/rollback window closed |
| B | Retain with reason | DR dependency still valid |
| C | Clean local imported data/volume separately | Deleting dump leaves DB state intact |
| D | Contain + recipient lifecycle review | Screenshot sent data to external SaaS |
| E | Reconcile CSI/backend snapshot | API object deletion ≠ storage removal |
| F | Retain/rebuild granularly | Shared tenants and active hold |
| G | Restrict restore + reapply deletion ledger | Must not serve deleted subject |
| H | Version-aware deletion + replica review | Noncurrent copies exist |
| I | Dataset/artifact lifecycle + ML provenance review | Cannot assume model unlearned |
| J | Do not destroy shared KMS key | Protects other retained data |

### 29.5. Accountable case report

~~~yaml
snapshot_case_report:
  case_ref: CLEANUP-SNAPSHOT-COMMERCE-42
  purpose: migration-regression-closed
  reviewed_targets: 7
  eligibility_approved_targets: 4
  outcomes:
    active_snapshots_verified_removed: 2
    restored_test_databases_removed: 1
    local_volumes_verified_removed: 1
    ci_vendor_artifact: confirmation_pending
    dr_snapshot: retained_with_reason
    object_noncurrent_versions: reconciliation_pending
  backup_restore_gate:
    last_test_ref: restore-gate-test-42
    state: passed_for_test_scope
  case_status: partially_verified
  raw_data_in_report: false
~~~

Numbers are illustrative; `reviewed_targets` need not equal the sum of copies if units differ. Real reports must state **logical assets, target resources, and outstanding actions** clearly to avoid double counting.

## 30. Snapshot incident response runbook

### 30.1. Classification

| Incident | Example | Objective |
|---|---|---|
| Overretention | Test snapshot persists after purpose ends | Scope-accurate review and cleanup |
| Unexpected sensitive copy | Production dump found in QA bucket | Restrict, trace lineage/recipients |
| Data exposure | Public CI artifact holds customer/credential | Contain, assess actual scope, respond |
| Wrong-target delete | Deleted another tenant's snapshot | Stop worker, assess impact, recover |
| Restore failure | Cleanup broke a restore chain | Recovery/DR incident response |
| Data resurrection | Restore/replay brings back deleted data | Quarantine, reapply deletions |
| Vendor pending | CI SaaS fails to confirm purge | Escalation/contract review |
| KMS mistake | Key disabled/destroyed impacting other data | Key/DR incident management |

### 30.2. Detecting an unauthorized production copy

~~~text
detect unexpected snapshot/copy
  -> isolate or revoke unauthorized access
  -> identify source, owner, scope, classification
  -> determine whether access/exfiltration actually occurred
  -> preserve minimal incident evidence if required
  -> review retention/hold and deletion eligibility
  -> enumerate known derivatives and recipients
  -> execute authorized cleanup/restrictions
  -> verify and monitor re-creation/restore paths
  -> update tests, data map and prevention policy
~~~

Do not turn incident response into **destroying evidence** under a preservation obligation. Equally, never leave uncontrolled raw data in tickets/Slack/CI logs merely because an investigation is open.

### 30.3. Accidental snapshot deletions must still respect current deletions

If restoring due to an accidental cleanup, restore into a restricted zone, check whether the snapshot holds validly deleted records, and apply the ledger/ACLs/labels before cutover. Never create a new recovery copy without an owner and retention.

### 30.4. Do not treat every unexpected snapshot as a confirmed breach

A snapshot created in violation of policy does not prove an attacker read it. Evaluate permissions, access logs, sharing, actual exposure, copies, and timelines. However, if a snapshot holds sensitive shared credentials, respond urgently per risk without waiting for perfect evidence before containment.

### 30.5. Root-cause remediation

- Why did tests need production data?
- Who enabled auto-snapshots or kept old images?
- Why were owner/purpose/TTL/holds missing?
- Why did CI capture raw screenshots/logs?
- Why were snapshots shared cross-account?
- Why did resource cleanup miss backend volumes?
- Why did the restore gate fail to apply the deletion ledger?
- Which policies/automation/tests need fixes to prevent recurrence?


## 31. Common mistakes

| Mistake | Consequence | Right practice |
|---|---|---|
| Treating all snapshots >30 days as junk | Accidentally deletes DR/rollback/evidence | Purpose, retention, hold, and owner review |
| Assuming test snapshots are non-sensitive | Production PII/secrets remain | Classify by source/content |
| Encryption means keeping forever is fine | Data overretention | Enforce lifecycle and purpose |
| Deleting snapshot = deleting restored DB | Active data copy persists | Copy inventory/derivative cleanup |
| Removing container deletes named volume | Local DB state survives | Separate volume lifecycle |
| Deleting secret file in a later Docker `RUN` | Older image layer still holds it | Never copy secrets into build context |
| Deleting K8s namespace deletes all snapshots | PV/CSI backend retains them | Reconcile `VolumeSnapshotContent`/provider |
| CI artifact gone from UI = physical erase | Runner/provider caches remain | Scoped evidence and retention |
| Deleting new screenshot, forgetting Git history | Committed snapshots survive | Repo/remote copy review |
| Deleting CSV, forgetting notebook outputs | Data serialized in notebook | Checkpoint/figure/output cleanup |
| Masking emails makes data anonymous | Linkable IDs/rare records survive | Risk assessment and synthetic fixtures |
| Using production snapshots for easier testing | Over-copying beyond purpose | Synthetic/remote restricted debugging |
| Wildcard cleanup across a whole bucket | Cross-tenant data loss | Explicit approved manifests/versions |
| Skipping legal hold checks | Destroys evidence | Revalidate holds before delete |
| Skipping backup chain checks | Breaks recovery | Dependency/DR review |
| Deleting primary snapshot, forgetting replicas | Copies survive | Region/version reconciliation |
| Moving to archive = deleted | Data still retained | Retention/expiry and purpose |
| Disabling key = crypto-erasure complete | Key may be recoverable | Key state + copies review |
| Destroying shared encryption key | Loses other valid data | Key-to-data mapping |
| Using root/admin roles for cleanup convenience | Huge blast radius | Least privilege and target scope |
| Enabling TTL without exceptions | Deletes held snapshots | Policy-aware lifecycle |
| Failing to stop snapshot cron | Data recreates itself | Stop producers/monitor |
| Missing restore gate | Deleted data reappears | Apply deletion ledger before serving |
| Relying on HTTP/API 202 as success | Async deletion incomplete | Poll/reconcile |
| Retrying with a new operation key blindly | Duplicate actions/side effects | Stable IDs, idempotency |
| Logging raw snapshot filenames and contents | Audit logs leak PII | Protected opaque metadata |
| Creating a full backup to prove cleanup | New sensitive copy created | Minimal evidence |
| Assuming unknown copies do not exist | False completion reporting | Explicit unknown/pending states |
| Ignoring SaaS recipients | Incomplete scope cleanup | Recipient register/confirmation |
| Measuring TB deleted as success | May reflect accidental deletions | Safety/coverage/verification KPIs |
| Restoring whole snapshot after accidental cleanup | Resurrects deleted subjects | Restricted restore + current policy |
| Cleaning employee laptops beyond authority | Invades personal data | Scoped inventory/device policy |
| Testing only the happy path | Misses holds/races/wrong tenants | Negative end-to-end tests |

### 31.1. Lesson on “completion”

A snapshot cleanup job can return API success while data survives in cloned volumes, noncurrent versions, external CI providers, or backup retention. **Never close a case by guesswork**: outcomes must accurately reflect scope, target lists, evidence, and exceptions.

## 32. Snapshot cleanup implementation checklist

### 32.1. Inventory and snapshot creation

- [ ] Dataset/source has an owner, purpose, classification, and retention policy.
- [ ] Snapshot records resource ID/version, environment, account/region, and creation time.
- [ ] Separate approval exists if sourced from production or holding PII/secrets.
- [ ] Synthetic/mock/schema-only options evaluated before production snapshots.
- [ ] Snapshot scope includes only genuinely needed fields/rows/tenants.
- [ ] Test environment enforces IAM, encryption, network isolation, and egress controls.
- [ ] No production credentials inside images, heap dumps, fixtures, or CI artifacts.
- [ ] Snapshot registered in catalog/copy registry at creation time.
- [ ] Clear lifecycle/TTL derived from purpose and policy, never guessed by age.
- [ ] Known recipients, shares, downloads, clones, and restores listed.
- [ ] Snapshot names/filenames/tags avoid exposing raw subject identities needlessly.

### 32.2. Pre-cleanup evaluation

- [ ] Active vs closed purpose confirmed with the owner.
- [ ] Retention and legal holds reviewed for the exact scope.
- [ ] Dependency graph built for parents, children, clones, and restore chains.
- [ ] DR, migration rollback windows, and incident evidence evaluated.
- [ ] Exact target ID/version/tenant/environment identified—no wildcards.
- [ ] Explicit decision made for shared/multi-tenant snapshots.
- [ ] Approved deletion manifest and proper authority in place.
- [ ] Dry-run target list/size/count generated without raw PII.
- [ ] Schedules/snapshot creators with no remaining purpose stopped or updated.
- [ ] Plan in place to block non-compliant re-creation/restores.
- [ ] Cleanup worker holds strictly least-privilege permissions.
- [ ] Holds, versions, and owner revalidated immediately before irreversible deletion.

### 32.3. Technology-specific copy handling

- [ ] Database snapshots and PITR/automated backups governed by separate policies.
- [ ] Restored QA DBs/clones carry separate disposition; never rely on source deletion.
- [ ] Local dumps and imported DB volumes inventoried within authorized scope.
- [ ] Docker volumes, images/layers, and container logs have lifecycles.
- [ ] Kubernetes PVC/PV/`VolumeSnapshots`/`VolumeSnapshotContent`/backend snapshots reconciled.
- [ ] VM images, disks, incremental chains, and cross-account shares reviewed.
- [ ] CI artifacts, runner caches, screenshots, HARs, and test reports governed.
- [ ] Git history, IDE local history, and notebook checkpoints reviewed where relevant.
- [ ] Browser/mobile emulator sessions and snapshots cleaned per policy.
- [ ] Object storage current/noncurrent versions, locks, and replicas inspected.
- [ ] AI/ML feature, training/evaluation, and RAG/vector snapshots have lineage/retention.
- [ ] External recipients and SaaS copies tracked with requests/confirmations or pending states.
- [ ] Shared encryption keys never destroyed to erase one small dataset.
- [ ] Physical erasure never claimed when backends confirm only logical deletion.

### 32.4. Verification and operations

- [ ] Asynchronous delete APIs polled/reconciled.
- [ ] Retries are idempotent with stable operation IDs, expected versions, and rate limits.
- [ ] Unknown outcomes are never treated as success.
- [ ] Evidence is metadata-only, never dumping snapshot contents or secrets.
- [ ] Per-target statuses tracked: verified, pending, retained, exception, unknown.
- [ ] Restore gate applies current deletion ledger, tenant ACLs, and classification.
- [ ] Snapshot restore tested not to resurrect deleted records prior to serving.
- [ ] Tested not to accidentally delete DR/held/shared-tenant resources.
- [ ] Tested that Docker/Kubernetes/backend snapshots do not persist after logical deletion.
- [ ] Tested object versions/replicas, CI vendors, and notebook outputs.
- [ ] Tested API timeouts, stale approvals, hold changes, and parallel workers.
- [ ] Audits/cases include owners, statuses, and review triggers for pending targets.
- [ ] Metrics tracked: eligible, active deleted, verified, copies pending, exceptions.
- [ ] Runbooks exist for data exposure, wrong-target deletion, and recovery.
- [ ] Cleanup policies re-reviewed whenever sources, recipients, storage drivers, backup policies, or CI tools change.
- [ ] Cleanup never executed on files outside the assigned/approved target scope.

## 33. Summary: Snapshot cleanup is copy-lifecycle governance

A dev/test snapshot can be a file, DB image, volume, CI artifact, notebook checkpoint, or storage snapshot; **sharing a name does not mean sharing deletion mechanisms or retention obligations**. Start by asking: **why was the snapshot created, what data is truly needed, who is authorized to use it, who received it, and when does the need end?**

~~~text
Purpose and classification
  -> synthetic/minimized snapshot creation
  -> inventory of snapshot IDs, versions and copies
  -> active use / retention / hold / recovery review
  -> approved scoped deletion manifest
  -> stop re-creation jobs and disable unnecessary shares
  -> delete eligible active snapshots and derivatives
  -> reconcile versions, clones, volumes, backups and recipients
  -> apply deletion and access gates on restores
  -> per-target evidence and honest case status
~~~

**Key takeaway:** *Snapshot cleanup* is not just deleting old files to reclaim storage. It is how you **minimize sensitive data retained beyond its purpose across the entire development/testing lifecycle**, while protecting snapshots under valid obligations, avoiding broken dependencies, and preventing restores from resurrecting deleted data. A credible outcome states clearly **where deletion occurred, where retention remains and why, and which copies still require reconciliation**—rather than claiming “erased everywhere” without evidence.

# Backing Up and Restoring Configurations, Metadata, Permissions, and Execution State

A bad policy change ships across the entire Internal Developer Platform (IDP), causing several teams to lose service creation permissions and assigning wrong owners to several services. At the same time, an administrative operation accidentally deletes the template registry, and the workflow database is restored from an older snapshot. The portal still runs and current Kubernetes workloads keep serving, yet the platform no longer has complete information to know which service belongs to which team, which workflows provisioned which resources, or which policy version was active. Restoring only the database while ignoring configurations, permissions, encryption keys, templates, and audits lets the IDP start up without being able to operate safely.

An IDP stores many interconnected types of control data. Configurations describe how the platform operates; metadata describes services, owners, dependencies, and resources; permissions/policies govern who may do what; execution state tracks changes that started, are running, or finished. These datasets must be backed up and restored under a coordinated plan. A catalog record without an owner mapping, a workflow record missing a provider resource reference, or an encrypted backup missing its decryption key can all cause recovery to fail.

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, the IDP is an internal product helping developers create services, provision resources, and deploy via golden paths. The service catalog, templates, policy bundles, role bindings, approval records, workflow checkpoints, provider references, and audit history are critical control assets. This lesson covers classifying data, scoping backups, creating recovery points, protecting backups, restoring configs/metadata/permissions/execution state, managing consistency and dependency ordering, validating integrity, running restore drills, and measuring recoverability.

Backup frequencies, retentions, RPO/RTOs, and configurations in this lesson are design examples, not default thresholds. Tailor them to criticality, rate of change, reconstructibility, compliance requirements, provider capabilities, and cost. A backup only holds value when it can be decrypted, restored, verified for relational integrity, and brought back into proper operation.

## 1. Why an IDP Must Back Up More Than Just Databases

An IDP relies on multiple datastores and control services:
- Git or configuration repositories.
- Service catalog databases and search projections.
- Template/artifact registries.
- Policy engines and role/permission stores.
- Identity provider integration metadata.
- Approval/change records.
- Workflow orchestration databases.
- Queues, outbox/inbox tables, and execution histories.
- Resource inventories/provider mappings.
- Secret manager/KMS metadata.
- Audit logs and operational configurations.
- Deployment manifests, controller settings, and scheduler definitions.

Each source has distinct lifecycles, retention needs, and consistency semantics. Backing up individual databases independently does not guarantee cross-references stay valid.

### 1.1. Data Classes to Protect

| Data class | Examples | Impact of loss | How to recover |
|---|---|---|---|
| Platform configuration | Feature flags, endpoints, quotas, routing | Control services misbehave | Versioned source + backup |
| Service metadata | Service ID, owner, lifecycle, dependencies | Loss of ownership and catalog links | DB/PITR + event history |
| Resource metadata | Provider IDs, regions, tags, bindings | Unable to reconcile resources | Inventory backup + provider discovery |
| Templates/artifacts | Golden paths, scaffolding, image references | Cannot reproduce standardized services | Immutable versioned artifacts |
| Policy/RBAC | Roles, bindings, policy bundles, exceptions | Wrong permissions or locked operations | Signed versions + access-controlled backup |
| Approval records | Actor, decision, scope, policy version | Lost evidence of approved changes | Durable audit/approval store |
| Execution state | Workflow steps, attempts, checkpoints | Wrong retries or missed side effects | Transactional state backup + reconciliation |
| Secrets/keys | Key metadata, references, rotation states | Cannot decrypt backups or issue credentials | KMS recovery/escrow procedures |
| Audit history | Actor, action, before/after, timestamps | Loss of investigative capability | Immutable/isolated archives |
| Derived projections | Search indexes, dashboard views | Stale UI or broken queries | Rebuild from authoritative sources |

### 1.2. A Backup Is Not a Single File

A recovery point for an IDP may span:
- Database snapshots and transaction logs.
- Git commits/tags and release manifests.
- Object storage version IDs.
- Policy/template bundle digests.
- Role bindings and ownership mappings.
- Workflow state plus queue/outbox checkpoints.
- KMS key references and recovery metadata.
- Audit sequence watermarks.
- Schema/application versions.

Manage these together as a **recovery set** with a manifest and timestamp. You cannot call a single database snapshot an "IDP backup" if other critical dependencies sit outside scope.

## 2. Distinguishing Sources of Truth, Configurations, and Projections

Before designing backups, identify which datasets are authoritative.

| Data | Possible source of truth | Projection/consumer |
|---|---|---|
| Platform configuration | GitOps repository/config registry | Runtime config cache |
| Template definitions | Immutable template repository/registry | Portal template catalog |
| Policy bundles | Signed policy repository | Local policy caches |
| Role assignments | IAM/authorization store | Token claims/caches |
| Service ownership | Service catalog primary DB | Search index/portal views |
| Resource inventory | Catalog + actual provider state | Cost/observability projections |
| Workflow state | Workflow database | Status API projections |
| Queue messages | Durable broker or transactional outbox per contract | Worker consumers |
| Audits | Append-only audit store | Search/reporting indexes |

A projection can be rebuilt from its source of truth, provided the source, schemas, event histories, and transformation versions remain intact.

### 2.1. Configuration-as-Code

Configuration-as-code provides:
- Version history and reviews.
- Pull request approvals.
- Reproducible promotion across environments.
- Rollbacks to known commits.
- Diffs and change audits.
- Automated validation.

However, Git repositories do not automatically back up everything. Protect repository access, branch protections, signing keys, release artifacts, external secrets, and metadata linking commits to runtime deployments.

### 2.2. Runtime Configuration Differs from Desired Configuration

A commit may have merged without yet reaching every control service. Track:
- Desired config version.
- Validated version.
- Approved version.
- Released version.
- Applied version per service/region.
- Last successful reconciliation.
- Rollback target.

When restoring, do not blindly grab the latest commit; know which version was actually applied at the time of the incident.

## 3. Designing Backup Inventories and Ownership

Every dataset needs a record in the backup catalog.

~~~yaml
backupInventory:
  dataset: service-catalog-primary
  owner: team-developer-platform
  sourceOfTruth: postgres/catalog-db
  classification: internal-critical
  backupMethod: snapshot-plus-wal
  frequency: hourly
  retention: 35d
  immutableCopy: true
  crossAccountCopy: true
  encryptionKeyRef: kms://recovery/catalog
  targetRpoMinutes: 5
  targetRtoMinutes: 30
  restoreRunbook: runbook://idp/catalog-restore
  validation: schema-integrity-and-reference-check
~~~

This is a pseudo-schema. Backup catalogs should be automatically validated; missing owners or runbooks should raise findings prior to production.

### 3.1. Mandatory Inventory Fields

- Dataset/service identifier.
- Owner team and escalation path.
- Source of truth.
- Data classification.
- Backup method and schedule.
- Retention/legal holds.
- Encryption key reference.
- Immutability/access boundaries.
- Recovery region/account.
- RPO/RTO targets.
- Restore dependencies/order.
- Schema/version compatibility.
- Last successful backup/restore test.
- Integrity validation.
- Runbook reference.

### 3.2. Backup Coverage

Measure coverage by criticality:
- Critical datasets have backups and passing restore tests.
- Datasets have key recovery paths.
- Datasets have cross-account/region copies.
- Datasets have owners/runbooks.
- Datasets enforce policy-compliant retention.
- Datasets document consistency relationships.

Do not count a successful backup job as complete coverage if restore tests have never run or decryption keys are inaccessible.

## 4. Defining RPO, RTO, and Retention per Data Class

**Recovery Point Objective (RPO)** is the maximum acceptable data loss; **Recovery Time Objective (RTO)** is the target duration to restore a capability. Retention governs how long recovery points remain retrievable.

| Dataset | Illustrative RPO | Illustrative RTO | Illustrative retention | Rationale |
|---|---:|---:|---:|---|
| Platform config/release manifests | Per commit/release | 30 minutes | 1 year or per policy | Must know exact applied versions |
| Service catalog metadata | 5 minutes | 30 minutes | 90 days PITR + archive | Owner/dependency/resource mappings |
| Role bindings/authorization | 5 minutes | 30 minutes | Per audit/security policy | Wrong permissions pose major risk |
| Policy bundles | Per release | 15 minutes | All approved versions | Rollbacks/reproducing decisions |
| Templates/artifacts | Zero loss of released versions | 1 hour | Per lifecycle/retention | Reproducibility |
| Workflow execution state | 0–1 minute or durable commit | 15–30 minutes | Per workflow/audit lifecycle | Avoid repeating side effects |
| Queues/outbox/inbox | Per durable ack contract | Per workflow deadline | Per replay horizon | Neither lose nor duplicate work |
| Audit records | Per compliance contract | Per incident requirement | Per legal retention | Investigation and accountability |
| KMS/secret metadata | Per KMS recovery contract | Per security tier | Per key lifecycle | Safe decryption and rotation |
| Search projections | Rebuildable | 2 hours | May not need long snapshots | Derived data |

Values are illustrative. RPO=0 requires explicit commit/ack durability, replication, and failure scope definitions—not merely writing "zero data loss" in documentation. Retention must balance legal holds, privacy deletions, data minimization, and cost.

### 4.1. RPO Does Not Equal Backup Frequency

Hourly snapshots paired with 1-minute WAL archiving enable PITR with a much lower RPO than the snapshot interval. Conversely, if transaction logs drop or break chain continuity, actual RPO grows dramatically.

### 4.2. RTO Covers the Entire Restore Path

\[
T_{\text{restore}} =
T_{\text{detect}} +
T_{\text{select}} +
T_{\text{access}} +
T_{\text{restore}} +
T_{\text{validate}} +
T_{\text{reconcile}} +
T_{\text{enable}}
\]

Include time to acquire recovery access, decrypt, restore, run schema migrations, check references, restore identity, run reconciliations, and reopen traffic. Measure via drills rather than estimating from snapshot creation speed.

## 5. Backup Methods by Data Type

| Method | Fits | Limitations |
|---|---|---|
| Git commits/tags | Config, policy, template definitions | Excludes runtime DB state or external secrets |
| Database snapshots | Catalog, workflow, IAM metadata | Point-in-time only; needs log chains for PITR |
| WAL/binlog archives | Database point-in-time recovery | Depends on chain continuity and base backups |
| Object versioning | Artifacts, manifests, exports | Versioning alone does not stop shared-admin deletions |
| Immutable/WORM archives | Audits, compliance, backup copies | Needs clear lifecycle/legal hold rules |
| API exports | SaaS configs/role assignments | Exports may omit hidden/system metadata |
| Provider inventory snapshots | Resource references and observed states | Does not replace actual provider state |
| Event log archives | Approval/audit/workflow events | Schema evolution and replay semantics |
| Secret/KMS recovery | Key metadata and encrypted material | Requires key custody and restore authority |

### 5.1. API Exports Need Completeness Verification

With SaaS providers or identity systems, export APIs may omit:
- System-managed roles.
- Nested groups/indirect memberships.
- Conditional access rules.
- Service principals/credentials.
- Webhooks/integration settings.
- Audit sequence metadata.
- Provider-specific immutable IDs.

Compare exports against live API inventories and test restoring into sandboxes. Never assume a JSON export is a complete backup.

### 5.2. Never Back Up Plaintext Secrets Arbitrarily

Secrets can be backed up as encrypted payloads or recovered via secret managers/KMS through controlled procedures. Distinguish:
- Secret values.
- Secret metadata/versions.
- Key encryption keys.
- Key-encryption-key recovery.
- Reference/rotation states.
- Access policies and audits.

Backing up ciphertext without keys renders data unrecoverable. Backing up keys alongside production credentials under identical account permissions lets attackers compromise both at once.

## 6. Consistency Groups: Backing Up Related Datasets Together

A catalog record may reference owner groups, template versions, policy decisions, and workflow IDs. Restoring these sources from mismatched timestamps breaks referential integrity.

### 6.1. Consistency Groups

A recovery set might group:
- Catalog DB + event/outbox watermarks.
- Workflow DB + execution history + inbox/dedup records.
- Queue offsets + outbox/inbox state.
- Config commit + release manifest + applied-version inventory.
- Policy bundle + signatures + approval records.
- IAM role bindings + group membership snapshots + identity mappings.
- Secret metadata + KMS key references + rotation versions.
- Resource ledger + provider inventory snapshots + catalog references.
- Audit stream + sequence/checkpoint metadata.

### 6.2. Establishing Consistency Points

Depending on the system:
- Transaction-consistent database snapshots.
- Brief write quiescing.
- Recording high-watermarks/sequence numbers.
- Capturing queue offsets and consumer checkpoints.
- Writing manifests of component versions.
- Distributed snapshot protocols where genuinely needed.
- Recording timestamps and clock skew assumptions.

You do not always need to freeze the entire IDP. Logical watermarks and event sourcing allow post-restore reconciliation. Still, explicitly define consistency guarantees instead of calling loosely timed backups atomic.

### 6.3. Recovery Manifests

~~~yaml
recoverySet:
  id: idp-control-2026-12-01T1000Z
  capturedAt: "2026-12-01T10:00:00Z"
  components:
    configCommit: "git-sha-abc123"
    releaseManifest: "release-2026.12.01.4"
    catalogSnapshot: "catalog-snap-8821"
    catalogEventWatermark: 918201
    workflowSnapshot: "workflow-snap-7731"
    workflowEventWatermark: 551204
    queueOffsets:
      provisioning: 781100
      deployment: 330912
    policyBundle: "policy-v42"
    policySignature: "sha256:..."
    iamSnapshot: "iam-export-209"
    templateRegistry: "template-index-2026.12.01"
    resourceInventory: "provider-inventory-1000"
    auditWatermark: 992010
    keyRecoverySet: "kms-recovery-18"
~~~

Manifests describe recovery points; they are not secret bundles. Never include key material, tokens, or private keys in manifests.

## 7. Backing Up Configurations and Release History

IDP configurations cover:
- API endpoints, routing, and provider adapter settings.
- Feature flags and capability gates.
- Quotas/rate limits/concurrency.
- Queue topics, retention, and consumer settings.
- Scheduler definitions.
- Worker pool sizes.
- SLO/alert policies.
- Network/DNS/TLS configurations.
- Environment and region mappings.
- Schema and migration versions.

### 7.1. Versioning and Promotion

Use a clear progression:
1. Draft.
2. Validated.
3. Reviewed/approved.
4. Released.
5. Applied.
6. Verified.

Every release needs:
- Immutable commit/artifact digest.
- Author/reviewer/approver.
- Change ticket.
- Environment/region scope.
- Policy validation results.
- Rollout status.
- Rollback target.
- Applied version evidence.

### 7.2. Backing Up Config and Runtime State Together

If config version 42 ran alongside workflow schema version 8, restoring config version 39 against schema version 7—or vice versa—can cause incompatibilities. Recovery manifests should document compatibility matrices and migration/rollback paths.

### 7.3. Rollback Differs from Restore

Rollback reverts to a known config/release version; restore recovers data from a recovery point. Config rollbacks do not undo modified catalog/approval/workflow records. Database restores do not automatically pick matching config versions.

## 8. Backing Up the Service Catalog and Metadata Relationships

The service catalog holds far more than service names:
- Stable service IDs.
- Owner/team/group mappings.
- Lifecycles/environments.
- Repository and artifact references.
- Runtime/deployment locations.
- Dependencies and consumers.
- Resource inventories.
- SLO/on-call metadata.
- Compliance classifications.
- Links to workflow/change records.

### 8.1. Referential Integrity

Restores must verify:
- Every service has a valid owner or explicit owner-missing status.
- Dependency references resolve to valid service IDs.
- Resource mappings never point to provider resources in wrong tenants/regions.
- Repository/artifact references exist or are flagged unavailable.
- Lifecycle states align with execution states.
- SLO/on-call metadata has assigned owners.
- Deleted/retired records retain tombstones per policy.

### 8.2. Stable IDs and Tombstones

Never reuse service IDs after restores or imports. Tombstones distinguish:
- Services/resources that never existed.
- Properly retired/deleted items.
- Records missing due to older restore points.
- Records awaiting reconciliation.

Restoring an older snapshot drops records created afterward. Event logs or provider inventories must detect and recover them per policy.

### 8.3. Rebuilding Search Projections

Search indexes are typically derived data:
1. Restore primary catalog.
2. Verify schemas and referential integrity.
3. Determine event watermark.
4. Rebuild index from source of truth.
5. Replay events past the watermark in order.
6. Verify document counts, tenant scoping, and freshness.
7. Cut traffic over after validation.

Never overwrite the primary DB from an old search index unless proven authoritative.

## 9. Backing Up Templates, Artifacts, and Golden Paths

Templates generate repositories, pipelines, manifests, and resource defaults. Losing released versions breaks service reproducibility.

Protect:
- Template source repositories.
- Immutable release tags.
- Rendered artifact digests.
- Dependency lockfiles.
- Container/build artifacts if required for reproducibility.
- Template input schemas/versions.
- Validation/test results.
- Deprecation and compatibility metadata.
- Signing keys/certificate references.

### 9.1. Do Not Back Up Only Template Source

A template release may rely on remote actions, generator images, package versions, or policy bundles. Recovery sets should record:
- Exact template commit.
- Generator/tool version.
- Dependency versions.
- Output manifests.
- Artifact digests.
- Policy version active at creation.
- Required secret references (not secret values).

### 9.2. Reproducibility

Previously created services need to know which template version generated them. Never auto-regenerate old services from "latest" templates during restores; that alters configurations unexpectedly. Preserve immutable provenance.

## 10. Backing Up Policies, Role Bindings, and Access Permissions

Permission data is critical. Bad restores can over-privilege users or lock operators out of recovery.

### 10.1. Permissions to Protect

- User/group/service principal identity mappings.
- Role definitions.
- Role bindings and scopes.
- Tenant/team ownership.
- Resource-level permissions.
- Policy bundles/constraints.
- Exceptions/waivers and expirations.
- Approval rules.
- Break-glass identities.
- Service-to-service credential metadata.
- Revocation/disabled states.

### 10.2. Distinguishing Desired Access from Effective Access

Desired role bindings in Git do not always equal active effective permissions. Effective access depends on:
- Group memberships.
- Nested group resolution.
- Identity provider claims.
- Conditional access rules.
- Token/session expirations.
- Resource policies.
- Emergency denies/revocations.

Recovery must verify both source configs and effective access using test identities/scoped canaries.

### 10.3. Restoring Permissions Under Least Privilege

Do not restore all bindings at once. A safe order:
1. Restore emergency recovery identities.
2. Restore security/admin owners with approval.
3. Restore minimum essential platform service identities.
4. Restore tenant/team ownership.
5. Restore application/service roles.
6. Restore delegated roles and temporary grants.
7. Reapply exceptions/waivers after validation.
8. Revoke stale/expired grants.
9. Verify effective access and audit.

Restoring older permission snapshots can resurrect grants revoked afterward. Merge revocation events/tombstones occurring after the recovery point.

### 10.4. Deny/Revocation Precedence

In many security models, denies/revocations take precedence over allow snapshots. Retain revocation watermarks or event streams to avoid reviving revoked permissions. When revocation state cannot be verified, hold sensitive actions in fail-safe mode.

## 11. Backing Up Approvals and Change History

Approvals are more than a boolean column. Retain:
- Requester/actor identity.
- Reviewer/approver identity.
- Decision and timestamp.
- Scope/resource/environment.
- Policy version.
- Change diff/hash.
- Expiry/conditions.
- Evidence and ticket references.
- Revocation/supersession events.

When restoring change records, never automatically treat past approvals as valid for new configurations. Approvals must bind to exact payloads/versions and scopes.

### 11.1. Approval Replay

- Preserve decision histories.
- Never reuse approvals across different payloads.
- Confirm approvers remain valid at action time.
- Check whether approvals were revoked/superseded.
- Re-evaluate policies if recovery altered context.
- Audit all manual decisions made during restoration.

## 12. Backing Up Execution State and Workflow Checkpoints

Execution state is often hardest to restore because it links directly to external side effects.

A workflow record should keep:
- Workflow/request ID.
- Step graph/version.
- Current state/step.
- Desired input digest.
- Idempotency key reference.
- Attempt history.
- Provider operation/resource IDs.
- Checkpoints and state versions.
- Started/completed timestamps.
- Deadlines/expiry.
- Retry budgets.
- Approval references.
- Outbox/inbox IDs.
- Last verified evidence.
- Compensation state.
- Owner/tenant/environment.

### 12.1. Execution State Snapshots

Execution state backups must stay consistent with:
- Queue offsets and messages.
- Outbox/inbox/dedup records.
- Resource ledgers.
- Provider operation references.
- Worker schemas/versions.
- Policy/config versions used.

If the workflow DB restores to prior to side effects, never start workers immediately. Reconcile provider state and event histories first.

### 12.2. Event Sourcing and Snapshots

If the workflow engine uses event logs:
- Back up event streams and schema registries.
- Preserve event sequences/watermarks.
- Back up snapshots with aggregate versions.
- Test replay against compatible code/schema versions.
- Maintain upcasters/migration logic.
- Never skip events past snapshot watermarks.

If using a state-machine DB, back up state histories/transition audits and checkpoints—not merely current state if side effects must be explained.

## 13. Backing Up Queues, Outbox, Inbox, and Audit Checkpoints

Queues act as transport or sources of truth depending on architecture. Define:
- Message durability/ack semantics.
- Retention/expiry.
- Consumer offsets.
- Outbox delivery states.
- Inbox/dedup states.
- DLQs.
- Ordering/partition keys.
- Schema versions.
- Replay authorization.

### 13.1. Queues and Workflow State Must Recover Together

Restoring queue offsets newer than the workflow DB makes workers skip jobs the DB still shows as QUEUED. Restoring offsets older than the DB makes workers re-receive completed messages. Reconcile message IDs against workflow state and dedup records.

### 13.2. Audit Watermarks

Audit streams append continuously. Recovery manifests need watermarks/sequences and integrity proofs. Post-restore, identify potential gaps or duplicate windows; never stitch two streams solely by timestamp when clock skew or ordering differs.

## 14. Backing Up Secrets, Certificates, and Encryption Keys

This layer carries high risk: backups become useless if keys are lost, yet key recovery can expose broad sensitive access.

### 14.1. Separating Key Material from Key Metadata

- Key material/managed keys.
- Key IDs/versions.
- Key policies and grants.
- Rotation states.
- Recovery/escrow procedures.
- HSM/KMS configurations.
- Certificate chains/trust anchors.
- Secret references/versions/lease metadata.

Do not export raw key material if KMS/HSM offers approved native recovery mechanisms. Where escrow is required, split custody and enforce dual control.

### 14.2. Recovery Dependencies

Encrypted backups need keys. Key services need identity/networking. Identity recovery may need emergency credentials. Break circular dependencies:
- Offline/independent recovery identities.
- Key recovery procedures.
- Dual authorization.
- Break-glass audits.
- Network paths to KMS/HSM.
- Sample decryption checks inside restore drills.

Never store break-glass credentials inside the very backup they are meant to decrypt.

### 14.3. Secret Values and Rotation

Restoring old secrets may be unnecessary when rotation is safer. Track:
- Which secret versions workloads currently use.
- Which credentials remain valid.
- Which revocations occurred post-backup.
- Whether new credentials can be issued.
- How long workload rollouts take.
- Audit mappings to consumers/services.

After recovery, consider rotating credentials if the incident risked key exposure or the restore point is untrusted.

## 15. Protecting Backups from Accidental Deletion and Compromise

Backups must sit outside the blast radius of production administrators and workload identities.

Controls:
- Separate accounts/projects/subscriptions.
- Dedicated backup operator roles.
- Immutable retention/WORM.
- Object locks/legal holds where appropriate.
- Cross-region/cross-account copies.
- Encryption with separate key custody.
- MFA/dual approval for retention changes.
- Audits on every restore/delete/export.
- Alerts on backup policy modifications.
- Periodic tests of backup account isolation.
- Restricted write access for production workloads.
- Malware/ransomware scanning of artifacts where applicable.

### 15.1. Immutable Does Not Mean Unchecked

Immutability protects against certain edits/deletes, yet does not guarantee:
- Backups hold uncorrupted data.
- Backups are complete.
- Keys remain accessible.
- Schemas are compatible.
- Restore paths still function.
- Backup accounts retain access.
- Retention matches legal/privacy rules.

Run periodic restores and validations.

### 15.2. Backup Deletion and Retention Controls

Modifying retention, object locks, or backup vault policies requires:
- Change requests.
- Independent approvals.
- Audit logging.
- Minimum retention guardrails.
- Alerts when coverage drops.
- Legal hold precedence.
- Independent recovery copies.

## 16. Cross-Account and Cross-Region Recovery Copies

Cross-region copies protect against regional loss; cross-account copies isolate permissions. Both complement each other.

| Pattern | Benefit | Must verify |
|---|---|---|
| Same account, multi-AZ | Survives zone loss | Does not survive account compromise |
| Cross-region, same account | Survives region loss | Account-level deletion still affects copies |
| Same region, cross-account | Permission isolation | Does not survive region outage |
| Cross-region + cross-account | Separates both failure domains | Keys, network, identity, and restore access |
| Offline/immutable archive | Resists destructive attacks | Retrieval times and key custody |

Never copy backups into a second account and hand production administrators delete rights in both accounts. Recovery accounts require independent access policies.

## 17. Restore Ordering and Dependency Graphs

Restoring components out of order corrupts permissions, replays workflows prematurely, or starts workers before state is ready.

A reference order:
1. Recovery identities, networking, DNS/time, and KMS/key access.
2. Backup catalogs/manifests and integrity checks.
3. Platform configuration required to boot recovery services.
4. IAM/role baselines and emergency access.
5. Policy bundles/signatures and approval metadata.
6. Primary catalog/resource metadata.
7. Workflow databases/execution state.
8. Queue/outbox/inbox/offset checkpoints.
9. Resource ledgers and provider inventories.
10. Templates/artifacts and release manifests.
11. Audit archives/watermarks.
12. Rebuild search/status projections.
13. Start control services in read-only/recovery mode.
14. Reconcile external resources and workflow side effects.
15. Resume workers by cohort.
16. Gradually re-enable write/admission paths.

~~~mermaid
flowchart TD
    A[Recovery identity and key access] --> B[Backup manifest and integrity]
    B --> C[Config and IAM baseline]
    C --> D[Policy and approval metadata]
    D --> E[Catalog and resource metadata]
    E --> F[Workflow state and queue checkpoints]
    F --> G[Resource ledger and provider inventory]
    G --> H[Rebuild projections]
    H --> I[Read-only control services]
    I --> J[Reconcile external side effects]
    J --> K[Resume workers by cohort]
    K --> L[Gradually enable writes]
~~~

Order varies by architecture. For example, workflow DBs may precede catalog projections; policy services must start early enough to guard restore actions. Map your real dependency graph and rehearse it.

### 17.1. Restoring Permissions Neither Too Early Nor Too Late

Restoring application roles before emergency admins leaves no one able to finish recovery. Restoring broad admin roles before verifying policies expands blast radius. Start with minimal recovery identities, then expand under control.

### 17.2. Restoring Workers Last

Workers can create/delete resources. Resume them only when:
- State stores are consistent.
- Idempotency/dedup data is ready.
- Provider credentials are valid.
- Policy/config versions are accurate.
- Leases/fencing are active.
- Reconciliation has classified unknown outcomes.
- Admission/concurrency limits are configured.

## 18. Controlled Restore Procedure

Divide restore runbooks into phases.

### Phase 1 — Declare and Preserve

- Declare incident and appoint an incident commander.
- Pause destructive automation where needed.
- Record recovery scope and target timestamp.
- Preserve current state/logs for investigation.
- Identify restore approvers.

### Phase 2 — Select Recovery Point

- Pick backup set matching RPO.
- Verify backup age and integrity.
- Verify log chains/PITR.
- Verify key recovery.
- Check component versions/schema compatibility.
- Quantify the data loss window.

### Phase 3 — Restore Isolated

- Restore into an isolated account/namespace/network.
- Preserve current production alongside for comparison when possible.
- Check schemas, counts, constraints, and checksums.
- Check identities, owners, references, and policies.
- Check event/queue watermarks.

### Phase 4 — Reconcile

- Compare catalog against provider inventories.
- Compare workflow state against provider operation/resource state.
- Merge post-recovery-point revocations/approvals if available.
- Detect duplicates/orphans/unknowns.
- Build recovery cohorts and manual review tasks.

### Phase 5 — Cutover and Verify

- Fence old writers.
- Enable read-only/status endpoints.
- Resume critical control services.
- Run canary workflows.
- Resume workers by cohort under bounded concurrency.
- Enable write traffic gradually.
- Verify user journeys, audits, security, and SLIs/SLOs.
- Document actual RPO/RTO and residual gaps.

## 19. Validation: Can Backups Restore and Is Data Still Accurate?

Technical restore completion is insufficient. Validate per data class.

| Dataset | Validation |
|---|---|
| Configuration | Commits/signatures, schema validation, applied-version inventories |
| Catalog | Primary key uniqueness, foreign keys, owner/dependency references |
| Resource metadata | Provider ID/tag/tenant/region matching |
| Templates | Digests/signatures, generator versions, reproducible renders |
| Policies | Signatures, versions, policy test suites, deny/allow canaries |
| IAM/RBAC | Group mappings, role bindings, effective-access tests, revocation checks |
| Approvals | Actors, exact payload hashes, scopes, expirations, and supersession |
| Workflows | State transition invariants, checkpoints, provider references |
| Queues | Offset/message consistency, dedup/inbox/outbox, DLQs |
| Secrets/KMS | Decrypt tests, key policies, rotation/version states |
| Audits | Sequence continuity, integrity proofs, retention |
| Projections | Rebuild counts, freshness, tenant isolation, and query correctness |

### 19.1. Referential Integrity

Checks:
- Every owner/team reference exists or is flagged unresolved.
- Role bindings point to valid principals/resources.
- Workflow steps reference valid template/policy versions.
- Resource ledgers point to provider IDs in the right tenant/region.
- Approvals bind to exact config hashes.
- Outbox events match corresponding workflow states.
- Audit watermarks neither regress nor duplicate.
- Secret references point to recoverable versions.

### 19.2. Effective Permission Tests

Use test identities for:
- Platform recovery admins.
- Service owners.
- Tenant developers.
- Read-only auditors.
- Automation workers.
- Break-glass identities.

Test both positive and negative access. A broken restore can make everyone an admin or lock everyone out; both are failures.

### 19.3. Config Drift Validation

Compare:
- Desired config commits.
- Released manifests.
- Runtime applied versions.
- Actual feature flags/quotas.
- Provider adapter configs.
- Region/tenant overrides.
- Policy versions.

Never overwrite runtime config merely because Git differs. Classify drift, establish authority, and apply through change control.

## 20. Backup Monitoring and Alerting

Track:
- Last successful backup timestamp.
- Backup age against RPO.
- Snapshot/WAL chain continuity.
- Cross-account/region copy lag.
- Encryption/decryption validation.
- Immutable retention policies.
- Backup storage capacity.
- Restore test age/results.
- Dataset inventory coverage.
- Missing owners/runbooks.
- Key/certificate expirations.
- Audit watermark lag.
- Schema compatibility.

| Alert | Suggested trigger | Owner |
|---|---|---|
| Backup stale | Age exceeds RPO budget | Dataset owner |
| Backup job failed | Job failure or retry exhaustion | Backup platform |
| WAL/log gap | Broken archive chain | Database owner |
| Cross-region copy lag | Replication exceeds RPO | DR owner |
| Key recovery failure | Sample decryption fails | Security/KMS owner |
| Immutable policy changed | Retention/lock reduced | Security/backup owner |
| Restore drill failed | Integrity or RTO missed | Dataset owner |
| IAM export incomplete | Missing roles/groups/service principals | Identity owner |
| Catalog reference drift | Invalid owner/dependency/resource references | Catalog owner |
| Workflow checkpoint mismatch | Queue/state/provider misaligned | Workflow owner |
| Audit watermark gap | Sequence discontinuity | Audit/security owner |
| Backup coverage gap | Critical dataset missing owner/backup | Platform governance |

Do not page on every backup retry if jobs still finish within RPO. Page when recovery objectives face violation or restore paths lose reliability.

### 20.1. SLIs for Backups and Restores

Operational indicators can include:

\[
\text{Backup coverage} =
\frac{\text{Critical datasets with valid backups and passing restore tests}}
{\text{Total critical datasets in inventory}}
\]

\[
\text{Restore success rate} =
\frac{\text{Restore drills passing integrity and application validation}}
{\text{Total restore drills executed}}
\]

Beyond success rates, track backup age vs. RPO, restore duration vs. RTO, ratio of consistency groups fully restored, decryption validation failures, and critical datasets lacking owners/runbooks. Never mark a dataset covered simply because a snapshot job exited 0; require valid backups, key recovery, and restore evidence.

### 20.2. No-Data and Failed Validations

If backup monitors or restore evaluators lack data, report UNKNOWN/NO DATA instead of healthy. If the latest backup passes checksums yet fails decryption, it fails backup readiness. If a database restores cleanly yet IAM effective-access tests fail, the consistency group is not restored.

## 21. Runbook: Restoring Configs and Policies

1. Identify incident scope and affected config/policy versions.
2. Freeze promotion/apply pipelines for affected scope.
3. Preserve current configs, applied-version inventories, and audits.
4. Pick the approved release prior to the faulty change.
5. Verify commit/artifact digests and signatures.
6. Restore repository/registry metadata if lost.
7. Validate schemas, dependencies, and policy tests.
8. Restore emergency identities and least-privilege access.
9. Promote configs/policies into staging or canary scope.
10. Compare desired vs. applied versions.
11. Roll out region by region/service by service.
12. Verify effective access and user journeys.
13. Reopen promotions after approval.
14. Record actual recovery time and audits.

Never roll back policies by copying old files while discarding newer revocation/deny events.

## 22. Runbook: Restoring Catalog, Permissions, and Workflow Metadata

1. Select recovery set and timestamp.
2. Restore databases into isolated targets.
3. Validate schemas, keys, foreign references, and event watermarks.
4. Restore owner/team/group mappings.
5. Restore role bindings under least privilege.
6. Merge post-snapshot revocation/tombstone events.
7. Restore workflow state, attempts, checkpoints, and approval references.
8. Restore resource ledgers and provider mappings.
9. Compare provider inventories with restored records.
10. Classify missing/duplicate/orphan/unknown items.
11. Rebuild search/status projections.
12. Run effective permission and workflow canaries.
13. Resume workers by cohort.
14. Reopen write traffic and watch for drift.
15. Record audits, RPO/RTO, and unresolved findings.

## 23. Runbook: Recovering Execution State and Queue Checkpoints

- Pause affected consumers.
- Preserve current offsets, outbox/inbox, and DLQs.
- Select a consistent recovery point across workflow DB and queues.
- Check schema/event compatibility.
- Restore execution state and dedup history.
- Reconcile provider side effects.
- Filter already-applied/expired/superseded messages.
- Run canary replays.
- Ramp consumer concurrency within quotas.
- Verify terminal states and resource ledgers.
- Keep unknown outcomes in manual review.
- Close recovery only once queues and workflow state align.

Never restore execution DBs and immediately boot all workers before reconciling actual provider state.

## 24. Restore Drills and Testing

| Test | Scenario | Expected outcome |
|---|---|---|
| Config rollback | Faulty config released | Restores exact approved version, verifies applied state |
| Config repo loss | Git/config registry unavailable | Restores mirrors/exports and signing metadata |
| Catalog PITR | Accidental delete of owner/service | Restores point, recovers later events, valid references |
| IAM restore | Lost role/group mappings | Least-privilege access restored |
| Revocation post-snapshot | Grant revoked after recovery point | Revocation never resurrected |
| Policy signature | Tampered bundle | Signature validation fails |
| Template recovery | Registry deleted | Restores immutable versions and renders cleanly |
| Workflow DB rollback | State older than provider | Reconciles before workers resume |
| Queue offset mismatch | Offsets misaligned with workflow DB | Accurate dedup/replay plan |
| Outbox restore | Unpublished events | Relay publishes without losing intent |
| Inbox restore | Consumer already processed event | Duplicates cause zero side effects |
| KMS recovery | Primary KMS unavailable | Decrypts sample via approved recovery path |
| Secret rotation | Older metadata restored | Revoked/expired credentials stay disabled |
| Audit integrity | Archive modified | Integrity checks detect tampering |
| Cross-account restore | Production account unavailable | Recovery account restores cleanly |
| Cross-region DR | Primary region lost | Actual RPO/RTO measured |
| Partial backup set | One component missing | Restore blocked or controlled degraded mode |
| Schema incompatibility | Backup older than app | Migration/upcaster paths tested |
| Search rebuild | Projections lost | Rebuilt from source and watermarks |
| Resource ledger check | Provider IDs mismatch | UNKNOWN/manual review; no wrongful adoption |
| Approval recovery | Approval records restored | Exact payload/scope/expiry verified |
| Break-glass access | Normal identity unavailable | Dual control, audited, time-bounded access |
| Restore drill timing | Full control-plane restore | End-to-end RTO measured |
| Backup deletion attack | Production role attempts delete | Immutability/separate-account controls block it |

### 24.1. Layered Restore Testing

- **File/artifact level:** retrievable with verified digests.
- **Database level:** schemas, constraints, and data integrity.
- **Application level:** services boot and read/write cleanly.
- **Control-plane level:** catalog, policy, IAM, and workflows coordinate.
- **Journey level:** developers create services in sandboxes.
- **Security level:** tenant isolation, revocations, and audits hold.
- **Operational level:** on-call executes runbooks within RTO.

### 24.2. Restore Drill Cadence

Frequency depends on criticality and change rates. A reference schedule:
- Daily: backup jobs/ages/integrity signals.
- Weekly: sample restores or decryption checks on critical datasets.
- Monthly: restore one consistency group into an isolated environment.
- Quarterly: full control-plane recovery exercise.
- After major changes: retest backup schemas/keys/permission dependencies.

These are examples; compliance and risk appetite may require different cadences.

## 25. Governance, Ownership, and Change Control

| Activity | Primary owner | Collaborating |
|---|---|---|
| Backup inventory | Platform reliability | Data owners |
| Config repositories/releases | Platform engineering | Service owners |
| Catalog backup/restore | Catalog owner | Developer platform |
| IAM/RBAC backups | Identity/security owner | Platform admins |
| Policy bundles/signatures | Policy owner | Security |
| Template/artifact backups | Golden path owner | Build platform |
| Workflow state/queues | Orchestration owner | Messaging platform |
| KMS/key recovery | Security/key custodians | Backup/DR |
| Audit archives | Security/compliance | Platform |
| Restore drills | Dataset owner/DR lead | Incident command |
| RPO/RTO exceptions | Service owner/risk owner | Engineering leadership |

Every dataset needs a primary and fallback owner. Permission and policy restores need dual control matching risk. Changing backup retention, key policies, cross-account access, or recovery regions requires independent review.

### 25.1. Change Management for Backup Contracts

When schemas, services, role models, or workflow engines change:
- Update the backup inventory.
- Test migrations/upcasters.
- Update restore ordering.
- Test appropriate backward/forward compatibility.
- Update RPO/RTOs if behavior changes.
- Rehearse before dropping support for old versions.

### 25.2. Do Not Use Backups to Retain Data Indefinitely

Retention must match data classification, privacy, legal holds, and deletion policies. Backups can retain primary-deleted data until retention expires; define processes for handling deletion requests and legal exceptions. Avoid retaining secrets/PII longer than necessary.

## 26. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Backing up only databases | Missing configs, roles, keys, queues, and audits | Full control-plane backup inventory |
| Component backups without manifests | Misaligned restore times/versions | Consistency groups and recovery manifests |
| Treating Git as sole backup | Loses runtime metadata and external state | Git + DB + audits + provider references |
| Not backing up revocation events | Revoked permissions come back | Tombstones/revocation watermarks |
| Restoring all admin roles at once | Privilege escalation | Staged least-privilege restores |
| Backing up ciphertext without keys | Unrecoverable data | KMS recovery and decrypt drills |
| Applying old approvals to new payloads | Unapproved changes ship | Bind approvals to exact hashes/scopes |
| Restoring workflow DB without provider reconciliation | Duplicate or orphan resources | Provider inventory reconciliation |
| Queue offsets out of sync with workflow state | Erroneous skips/replays | Restore consistency groups |
| Treating snapshots as restore proof | Apps fail to run post-restore | Application/journey validations |
| Treating config rollbacks as data restores | Metadata stays broken | Separate rollbacks from restores |
| SaaS exports omitting hidden objects | Incomplete IAM/policies | Completeness tests against live APIs |
| Immutable backups never restore-tested | Unusable backups | Periodic restore drills |
| Sharing recovery account permissions with prod | Attackers wipe both | Separate accounts/roles |
| Not preserving schema versions | Old backups incompatible | Versioned schemas/upcasters |
| Treating projections as sources of truth | Corrupted rebuilds | Authority maps |
| Starting workers too early | Repeated side effects | Restore state, reconcile, then resume |
| Retention ignoring privacy | Over-retained sensitive data | Data lifecycle/legal policies |
| Missing owners/runbooks | Failed backups go unhandled | Catalog ownership validation |
| Measuring only backup job success | Unknown actual RTO | Restore validations and drills |

## 27. IDP Backup and Restore Checklist

Before promoting control-plane datasets to production, confirm:

1. **Inventory:** Are configs, metadata, permissions, execution states, audits, secrets, and projections listed?
2. **Authority:** Are sources of truth and derived projections clear?
3. **Ownership:** Do datasets have primary/fallback owners and runbooks?
4. **RPO/RTO:** Are per-data-class targets approved and measured?
5. **Methods:** Appropriate mix of Git, snapshots, PITR, object versioning, API exports, and event archives?
6. **Consistency:** Do recovery sets capture manifests, watermarks, and component versions?
7. **Retention:** Aligned with compliance, privacy, legal holds, and replay horizons?
8. **Integrity:** Checksums, signatures, schemas, and reference validations?
9. **Encryption:** Key recovery, dual control, and decrypt tests?
10. **Isolation:** Backup accounts/regions isolated from production permissions?
11. **Immutability:** Guardrails around deletions/retention edits?
12. **Configs:** Desired/released/applied versions and rollback targets?
13. **Catalog:** Owners, dependencies, resource references, and tombstones?
14. **IAM:** Group memberships, role bindings, denies/revocations, and effective access?
15. **Approvals:** Exact payload hashes, actors, scopes, expirations, and supersession?
16. **Templates:** Immutable versions, generators, dependencies, and artifact digests?
17. **Workflows:** Checkpoints, attempts, provider IDs, idempotency, and schema versions?
18. **Queues:** Offsets, outbox/inbox, dedup, DLQs, and replay semantics?
19. **Secrets:** Secret metadata, KMS/HSM, certificates, and rotation states?
20. **Audits:** Sequence watermarks, integrity, retention, and access?
21. **Restore order:** Identity/KMS, configs, IAM, policies, catalog, workflows, queues, projections, workers?
22. **Validation:** Effective permissions, provider reconciliation, and end-to-end journeys?
23. **Drills:** Sample restores, consistency-group restores, and full DR exercises?
24. **Evidence:** Actual RPO/RTOs, restore results, and unresolved gaps recorded?

### Hands-On Exercise: Recovering the Control Plane After Losing Catalog, Policy, and Workflow Metadata

An IDP serves 40 development teams and comprises:
- Config-as-code repository storing feature flags, quotas, and provider settings.
- Service catalog PostgreSQL storing service owners, dependencies, and resource mappings.
- Policy registry holding signed policy bundles and exception records.
- IAM store holding groups, roles, and resource bindings.
- Template registry storing published golden paths.
- Workflow database and message broker storing execution state.
- KMS/secret manager managing encryption keys and credential versions.
- Audit store capturing approvals, actors, and administrative changes.

A bad administrative action wipes part of the catalog records and role bindings. Simultaneously, the workflow database is restored from a snapshot taken 45 minutes prior to the incident. A new policy release had already rolled out to two regions; a newer template version created repositories for several services; the cloud provider may have provisioned databases after the snapshot. Search projections still exist yet may be stale. The backup account in another region remains healthy.

Design:

**A — Backup inventory:** Classify each dataset, source of truth, owner, backup method, retention, encryption key, RPO/RTO, and restore runbook.

**B — Recovery set:** Build a manifest covering config commits/releases, catalog snapshots/WAL, policy signatures/versions, IAM exports, template digests, workflow checkpoints, queue offsets, audit watermarks, and KMS recovery references.

**C — Consistency:** Identify which components must restore together; handle the 45-minute workflow rollback and post-snapshot provider side effects.

**D — Permission recovery:** Restore emergency identities first; restore roles/groups under least privilege; merge revocation events so revoked grants never resurrect.

**E — Policy/config:** Determine which policy releases applied per region; verify signatures, approvals, and applied versions; roll back selectively if needed.

**F — Catalog/resource metadata:** Restore owner/dependency/resource references; reconcile provider inventories; resolve missing, duplicate, orphan, and tombstone records.

**G — Execution state:** Restore workflow checkpoints, outbox/inbox, and offsets; reconcile provider operations before resuming workers.

**H — Key/secret recovery:** Verify decrypt paths, key policies, certificate/secret versions, and rotation states; decide when rotation is required.

**I — Restore order:** Build dependency graphs and cutover ordering; open read-only first, workers second, and cohort write admission last.

**J — Validation:** Write at least fifteen tests covering PITR, config rollbacks, policy signatures, IAM effective access, revocations, approval hashes, template digests, KMS decryption, queue offsets, workflow/provider mismatches, catalog references, audit integrity, cross-account restores, and full journeys.

Deliverables should include a backup inventory, RPO/RTO matrix, recovery manifest, consistency map, permission restore plan, config/policy release map, restore runbook, validation matrix, alert policy, and drill schedule. Success is achieved when the IDP restores **correct config versions, relationally valid metadata, accurate permissions, and execution state reflecting real side effects**, while preserving audits and never reopening revoked grants.

**IDP backup and restore is a problem of recovering interconnected control-plane state, not copying a single database.** When configurations, catalogs, permissions, approvals, templates, execution checkpoints, queue metadata, secrets, and audits are inventoried, versioned, protected via independent recovery copies, and restored as consistency groups, the platform can restore both its operations and the change history developers and operators trust.

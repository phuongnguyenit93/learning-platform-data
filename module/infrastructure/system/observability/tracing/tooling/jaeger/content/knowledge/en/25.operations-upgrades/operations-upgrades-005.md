# Limitations of an Archive Compared to an Independent Backup

In Jaeger, trace archiving and backup are two data-protection mechanisms with different purposes. An archive helps retain a subset of traces longer than online retention or for post-incident investigation. A backup creates a copy usable to restore data and services when storage, clusters, cloud accounts, or the production environment fail. An archive can be very helpful for retrieving traces, yet it does not automatically become an independent backup.

The critical difference lies in **recoverability when the primary failure domain is lost**. If the archive and primary storage sit on the same cluster, under the same admin account, or use the same encryption key, a broad outage can wipe out both. A backup is trustworthy only when it can be restored in an independent environment, contains all required data and metadata, and has been validated via a restore drill.

Jaeger v2 uses a component architecture built on the OpenTelemetry Collector; storage backends, configuration, and archiving capabilities depend on the specific distribution and deployed version. Do not assume every Jaeger v2 build shares the same archive button, archive API, or archive storage config. Before operating, verify the actual capabilities of your release and backend. The principles in this lesson apply to long-term trace storage and storage backups even when archiving is implemented through a separate export pipeline.

## 1. Distinguish Retention, Archive, Export, and Backup

These terms are often used interchangeably, yet they address distinct needs:

| Mechanism | Goal | Data Typically Kept | How It Is Used |
|---|---|---|---|
| Primary retention | Serve queries for recent traces | Traces within the operational time window | Day-to-day queries in Jaeger |
| Archive | Keep selected traces or older data longer | Subset or full set of traces per policy | Lookup, investigation, and audit on demand |
| Export | Move data to another format/store | Exported trace payloads | Offline analysis or system transfer |
| Backup | Restore data after loss or corruption | Consistent snapshot/backup of recoverable data | Restore storage or the entire service |

Retention merely governs how long data stays in active storage. Archiving typically adds a second store or an export with longer retention. Export describes only the act of transferring data; a JSON file on a laptop does not automatically become a recoverable backup. Backup requires defined storage, protection, verification, and recovery procedures.

An archive can use a secondary storage backend and support trace lookup by ID. That is useful, yet it does not prove you can recover primary storage, indices, configurations, access controls, or the entire Jaeger system after a disaster.

## 2. Archiving in the Jaeger Context

In a deployment with archive storage, the archive acts as an auxiliary trace destination alongside primary storage. Depending on version and packaging, traces may be written to the archive via user actions, APIs, a separate pipeline, or an export mechanism. Archiving can help:

- Keep critical traces beyond primary storage retention.
- Retain traces tied to incidents, audits, or security investigations.
- Reduce pressure to keep every trace in fast-query storage.
- Separate historical data from hot operational data.
- Enable retrieving a trace again for later cross-checking.

Not every deployment includes an archive UI or the same API. If your current Jaeger v2 release lacks a built-in archive feature, you can build an export pipeline or store data at the backend tier. In that case, clearly document it as a platform-implemented archive mechanism rather than mislabeling it as a built-in Jaeger feature.

### An Archive Is Not Necessarily a Complete Copy

Archives usually focus on selected trace payloads. They may exclude:

- All traces across every service and every timestamp.
- Storage indices, mappings, templates, or schemas.
- Jaeger v2 configuration and component pipelines.
- Backend settings, topics, retention, and access permissions.
- Secrets, certificates, or encryption keys.
- Deployment metadata, versions, image digests, and topology.
- Dashboards, alert rules, SLOs, or operational docs.
- Auxiliary data needed to stand up a queryable environment.

Actual scope depends on how the archive is produced. Inspect payloads and manifests rather than inferring coverage from a folder name or an Archive button.

## 3. What Must an Independent Backup Protect?

A backup designed for disaster recovery must answer: if production storage becomes unusable, can data be rebuilt and traces queried in another environment?

Backup scope typically spans multiple layers:

1. **Trace data:** span data and required records inside storage.
2. **Storage metadata:** indices, mappings, schemas, catalogs, table metadata, or backend equivalents.
3. **Configuration:** Jaeger v2 config, Collector pipelines, storage endpoints, retention, and query settings.
4. **Deployment state:** Kubernetes manifests, Helm values, image digests, resource and network configs.
5. **Security material:** secret references, certificates, identity mappings, and encryption key recovery procedures.
6. **Operational metadata:** versions, backup timestamps, source cluster, consistency points, and restore instructions.
7. **Observability assets:** dashboards, alert rules, and canary queries needed for post-restore verification.

Not every item must reside in a single backup artifact. However, an inventory must exist showing where each dataset is backed up, who owns it, how long it is kept, and the restore order.

### Data Backup and Configuration Backup Are Separate Tasks

A storage snapshot can restore traces but does not automatically restore Jaeger configuration. Conversely, a Git repository may hold complete YAML and deployment manifests without trace data. A DR plan must combine both.

If secrets are not backed up directly due to security policy, recovery docs must specify the secret manager, key vault, or credential re-provisioning procedure. Losing encryption keys can leave snapshots intact yet unreadable.

## 4. Comparing Archive and Independent Backup

| Criterion | Archive | Independent Backup |
|---|---|---|
| Primary purpose | Historical data lookup | Post-incident recovery |
| Scope | Usually selected traces or a subset | Data required to meet DR objectives |
| Consistency | May export trace by trace or ad hoc | Requires a consistency point and snapshot/backup procedure |
| Failure domain | May share cluster or account | Must be isolated from production failure domain |
| Storage recovery | Not guaranteed | Primary objective |
| Config and schema | May be omitted | Must be included or reproducible |
| Encryption keys | May depend on production keys | Requires independent key protection and recovery |
| Testing | Verify querying archived traces | Restore drill in an isolated environment |
| RPO/RTO | Usually not defined per DR | Clear RPO/RTO targets |
| Delete permissions | May share admins with production | Should separate privileges and use immutable retention |

An archive can be one layer in a backup strategy, but only if it satisfies requirements for independence, integrity, retention, protection, and restore. Saving an extra copy of traces in a secondary backend is helpful, yet insufficient to claim the system has an independent backup.

## 5. Failure Domains: How Can an Archive Be Lost Alongside Production?

A copy is truly independent only when the same incident cannot affect both. Consider these scenarios:

| Failure | Archive Sharing Environment | Independent Backup |
|---|---|---|
| Accidental index or bucket deletion | Both primary and archive can be lost | Immutable copy or separate account survives |
| Cloud account compromise | Attacker can delete both | Separate backup permissions and retention lock reduce risk |
| Region outage | Both stores in the same region become unreachable | Copy in another region remains recoverable |
| Storage cluster corruption | Archive may sit on the same cluster or depend on it | Snapshot on a separate system can be restored |
| Encryption key deletion | Both copies become unreadable if sharing one key | Independent key escrow/backup preserves decryption |
| Schema or migration bug | Archive may also be mutated or incompatible | Immutable snapshots plus version metadata allow recovery |
| Ransomware/data wiping | Shared delete permissions can destroy both | Immutable backups and separated credentials improve survival |

Simply using a different bucket or index name does not guarantee failure-domain separation. If both reside in the same account, same region, under the same admin role, and use the same key, the blast radius can remain identical.

### Independence Dimensions to Evaluate

- **Storage:** separate cluster, account, project, or subscription.
- **Location:** different zone/region when required by DR objectives.
- **Identity:** dedicated backup credentials with restricted delete privileges.
- **Control plane:** backup admins do not share production administrative privileges.
- **Encryption:** keys recoverable independently.
- **Network:** backup access path does not depend entirely on production.
- **Retention:** production lifecycles cannot delete backup copies simultaneously.

Not every system must isolate all dimensions. However, critical dimensions must be chosen based on your threat model and RPO/RTO.

## 6. Conceptual Archive and Backup Architecture

A conceptual design may look like this:

~~~text
                        Jaeger v2
                  Query / Storage pipeline
                           |
             +-------------+-------------+
             |                           |
             v                           v
       Primary storage              Archive path
       short retention              selected traces
             |                           |
             v                           v
       Operational query            Archive repository
             |                           |
             +-------------+-------------+
                           |
                      Backup process
                           |
                           v
                 Independent backup account
                           |
                  immutable/object lock
                           |
                           v
                  Secondary region/account
                           |
                           v
                  Isolated restore environment
~~~

This diagram illustrates roles, not a default Jaeger v2 component layout. The archive path may be a storage extension or export pipeline supplied by the deployment. The backup process must use backend-supported snapshot/backup methods to preserve consistency.

Key principles:

- Primary storage is optimized for query latency and operational retention.
- Archive is optimized for retention duration and historical lookup cost.
- Backup repository is shielded from routine production write/delete privileges.
- Restore environment is isolated for validation before replacing production.
- Manifests record data sources, versions, timestamps, schemas, and checksums if supported by artifacts.

## 7. Choosing Backup Methods by Storage Backend

There is no single backup command across all Jaeger backends. Use the official snapshot/backup tooling of your deployed storage engine and follow its consistency requirements.

| Backend | Common Method | Points of Attention |
|---|---|---|
| Elasticsearch/OpenSearch | Snapshot repository and snapshot API | Snapshot relevant indices, required cluster state, templates/mappings, and repository permissions |
| Cassandra | Per-node/keyspace snapshots plus commit logs or supported backup workflow | Replication, consistency, schemas, and restore topology |
| ClickHouse | Native backup tool/feature or supported volume snapshots | Table metadata, part consistency, replication, and versions |
| Object storage | Versioning, replication, retention lock, or backup copy | Bucket policies, object metadata, lifecycle, and keys |
| Other backends | Vendor-supported backup tools | Transaction boundaries, metadata, and compatibility |

Jaeger v2 does not replace the backend's native backup mechanism. A JSON archive export can preserve specific traces, yet is not equivalent to an index/database snapshot that restores directly.

### Elasticsearch and OpenSearch

The Snapshot API typically produces an index-level consistent backup inside a configured repository. Identify:

- Which indices or data streams hold traces.
- Which templates, mappings, and aliases must be restored.
- Whether the repository sits in an independent failure domain.
- Whether the snapshot completed and reports success or shard failures.
- Which backend versions support restoring that snapshot.
- Procedure to restore into a new cluster and verify index states.

Do not copy a running data node's directory directly and treat it as a valid snapshot. Use backend-supported snapshot mechanisms.

### Cassandra

Backups must coordinate schemas, SSTable snapshots, and commit logs according to consistency targets. A single snapshot file does not guarantee full keyspace recovery without the schema or necessary commit logs. Verify backup/restore steps for your exact Cassandra version and replication setup.

### ClickHouse

Backups must capture table metadata and consistent data parts. With replicated tables, understand replication states and how backup tools handle parts. Do not assume copying data directories while the server writes produces a restorable backup.

### Object Storage

Versioning or replication mitigates some accidental overwrites/deletes, but does not automatically guarantee immutable backups. If the same principal can delete versions or disable retention locks, data can still be destroyed. Use separate accounts/policies and verify object-version recovery.

## 8. Consistency Points and Live Writes

Backing up storage while the system actively ingests traces requires a clear consistency point. Inconsistent snapshots can cause:

- Index metadata captured while data segments remain incomplete.
- Partitions/tables captured at mismatched points in time.
- Snapshots missing buffered writes.
- New schema applied while data snapshot remains on the old schema.
- Backups taken mid-migration or mid-compaction.

How to obtain a consistency point depends on the backend. It may require snapshot APIs, flushes, checkpoints, or backend-supported coordination. Do not halt all ingest or copy raw files manually without storage engine guidance.

### Recording Snapshot Metadata

Each backup should have a minimal manifest:

~~~yaml
backup:
  id: jaeger-storage-2026-12-08T020000Z
  source_environment: production
  source_cluster: tracing-primary
  created_at: "2026-12-08T02:00:00Z"
  storage_backend: opensearch
  backend_version: "record-the-deployed-version"
  jaeger_version: "record-the-deployed-version"
  config_revision: "git-commit-or-release-id"
  consistency_method: "backend-supported-snapshot"
  repository: "independent-backup-repository"
  encryption_key_reference: "key-manager-reference"
  verification:
    snapshot_state: "SUCCESS"
    restore_test: "pending"
~~~

This is an illustrative manifest managed by operations, not a Jaeger config schema. Do not record secrets or private keys in the manifest.

## 9. Backups Must Include Jaeger v2 Configuration

To rebuild the query path, backing up storage data alone is insufficient. Version-control these components:

- Jaeger v2 configuration and component pipelines.
- Receiver, processor, exporter, and storage extension settings.
- Endpoints, TLS settings, and network routing.
- Kubernetes manifests/Helm values or deployment definitions.
- Image tags and image digests.
- Storage schemas, index templates, mappings, or migration metadata.
- Resource limits, autoscaling, and scheduling constraints.
- Query Service and UI configuration.
- Dashboards, alert rules, and canary definitions.

Do not place real credentials in Git. Use secret references and document recovery from the secret manager. Verify the secret manager has its own independent copy/DR and that access can be granted even if the production identity provider is down.

### Version Compatibility

A backup taken from a newer backend version may not restore directly onto an older version. Before upgrading, record versions of Jaeger, Collector components, storage backend, schema, and snapshot format. Rollback plans must rely on verified compatibility rather than merely keeping the old image around.

## 10. Encryption Keys and Backup Access Rights

A backup that is encrypted without its decryption key cannot be recovered. Conversely, if too many identities can access keys and repositories, backups become a data-leak vector.

Key management design must:

- Store keys in KMS/HSM or an approved key management system.
- Maintain key backups/recovery capability per organizational policy.
- Separate key usage permissions from backup deletion permissions.
- Control key rotation and expiration dates.
- Record key references and encryption algorithms in manifests.
- Test decryption during restore drills.
- Never store plaintext keys alongside backup artifacts.

If using envelope encryption, backup metadata must identify the required key-encryption key and how to retrieve it. Test restores using the real DR identity rather than omnipotent production admin privileges.

## 11. Immutability and Protection Against Accidental Deletion

An independent backup should restrict modification or deletion during its retention window. Options include:

- Object Lock/WORM or immutable retention.
- Bucket versioning paired with restricted version-deletion permissions.
- Separate backup account with write-only/no-delete roles.
- Cross-account or cross-region replication.
- MFA or approval gates for destructive actions.
- Independent audit logs and alerts on policy changes.

Enabling versioning alone may be insufficient: a principal permitted to delete all versions can still erase data. Placing a bucket in another region is also insufficient if the same admin credentials can delete across both regions.

Test both restore capability and delete resistance. An immutable repository lacking a working read-grant process during DR can still stall recovery.

## 12. When Should an Archive Be Used?

Archiving fits scenarios aiming to keep a valuable subset of traces longer than primary retention:

- Traces linked to incidents or postmortems.
- Critical transaction traces requiring investigation weeks or months later.
- Traces retained for audit under retention policies.
- Representative traces of hard-to-reproduce bugs.
- Traces shared between operations and engineering through controlled channels.

An archive does not need to keep every trace. At high volume, storing all traces long-term is expensive and expands sensitive-data exposure. Define trace selection criteria, retention limits, query permissions, and deletion workflows.

### Archiving by Trace ID

If an archive workflow takes a Trace ID:

1. Verify the trace exists in primary storage.
2. Fetch the complete trace via supported APIs or mechanisms.
3. Verify span counts, resources, scopes, and links.
4. Write the payload to the archive repository.
5. Write a manifest recording Trace ID, timestamps, services, and source.
6. Verify the artifact can be read back.
7. Apply retention and access policies.

An export containing only one span or a UI-filtered partial response must not be labeled a full trace. Inspect schema and scope before marking an archive complete.

## 13. Limitations of Querying an Archive

Archive storage may lack capabilities present in primary storage. For example:

- Searches by service/operation/time range may be unavailable.
- Lookups may work only by Trace ID or manifest key.
- Indices may be incomplete or unmaintained.
- Tag/attribute filtering may be slow or unsupported.
- UI may not merge primary and archive results.
- Archive backends may use distinct APIs, authentication, or formats.

Therefore, an archive is not inherently a drop-in replacement for primary storage. If investigations require searching by service/time range, determine whether the archive maintains matching indices or requires a separate catalog.

### Archive Catalog

A minimal catalog may include:

- Trace ID.
- Timestamp or time range.
- Service names.
- Environment/tenant.
- Incident or case reference.
- Storage location/object key.
- Export format and schema version.
- Jaeger/source version.
- Checksum or integrity metadata.
- Retention expiry.

The catalog must be backed up alongside the archive or be rebuildable. If the catalog is lost, payloads may survive yet be difficult to locate.

## 14. RPO and RTO for Trace Storage

Backups require quantitative recovery targets:

- **RPO (Recovery Point Objective):** maximum tolerable data loss, measured from the last backup checkpoint to the incident.
- **RTO (Recovery Time Objective):** target duration to restore the service or query capability.

Illustrative example:

| Data Tier | Target RPO | Target RTO | Approach |
|---|---:|---:|---|
| Recent operational traces | 15 minutes | 2 hours | Frequent snapshots plus storage replica/DR |
| Selected incident traces | 0 after verified archive | 4 hours | Checksummed export and independent repository |
| Long-term historical traces | 24 hours | 1 day | Periodic backups, on-demand restore |

Numbers are planning examples, not Jaeger defaults. Actual RPO/RTO must be agreed upon by system owners and business owners based on cost, traffic, audit needs, and recovery capabilities.

### Calculating the Data Loss Window

If the latest snapshot finished at 02:00 UTC and an outage strikes at 02:12 UTC, observed RPO may be 12 minutes. But if the snapshot was inconsistent or restore fails, actual RPO can be much larger. Measure RPO only from backups confirmed to be restorable.

RTO is not just data copy time. It includes granting access, provisioning the backend, restoring snapshots, applying schemas, restoring configs, verifying queries, and shifting traffic.

## 15. Backup Scheduling and Retention

Backup frequency should reflect RPO, data change rate, volume size, and snapshot duration. A strategy may combine:

- Frequent snapshots for primary storage.
- Incident- or policy-driven archiving of selected traces.
- Periodic copies to an independent account/region.
- Immutable retention for critical backups.
- Configuration and metadata captures on every release/upgrade.
- Scheduled restore tests.

Apply appropriate retention tiers:

| Tier | Purpose | Example Duration |
|---|---|---|
| Primary | Fast queries | Days or weeks |
| Archive | Investigation/audit | Weeks, months, or per policy |
| Short-term backup | Rapid recovery | Several recent cycles |
| Long-term backup | Recovery when bugs surface late | Months or per compliance requirements |

Do not use example durations as default policies. Account for cost, legal holds, data deletion requests, and sensitive data inside traces.

## 16. Verifying Integrity of Archives and Backups

A “backup job succeeded” message is only the starting point. Verify contents and readability:

### For Archives

- Artifact exists and has a plausible size.
- Trace ID matches the source.
- Span counts and critical spans are intact.
- Resource, scope, attributes, events, links, and status are preserved as required.
- JSON or other format parses cleanly.
- Checksums match if present.
- Catalog points to the right object.
- Authorized users can read it back.

### For Backups

- Snapshot/repository state reports success with no unexpected shard/table/part failures.
- Manifest records accurate source cluster, backend version, and consistency timestamp.
- Required metadata/schemas are within backup scope.
- Artifacts are readable from the DR account/region.
- Encryption keys can be retrieved.
- Restore into an isolated environment succeeds.
- Jaeger Query Service can query fixture traces post-restore.
- Dashboards/canaries and access policies function in the recovered environment.

Checksum verification proves only that bytes did not change since checksum generation; it does not prove payloads parse or storage can restore.

## 17. Restore Drill: Proving Backups Work

Restore drills must run in an isolated environment without overwriting production. Sample procedure:

1. Select a completed backup still within retention.
2. Obtain DR permissions through break-glass or an approved role.
3. Provision a compatible storage backend in an isolated environment.
4. Restore snapshots and metadata per backend instructions.
5. Restore Jaeger v2 configuration along with a compatible version.
6. Re-provision secrets/certificates from the secret manager.
7. Start Query Service pointing at the recovered storage.
8. Query a set of Trace IDs recorded in the test manifest.
9. Compare span counts, resources, timestamps, and required fields.
10. Measure restore duration and verify actual RPO/RTO.
11. Document failures, update runbooks, and re-test after fixes.

A restore drill that merely starts the cluster without querying traces fails. A restore drill that restores only a single JSON file does not prove the storage backend or Jaeger service can recover.

### Post-Restore Checks

| Check | Evidence |
|---|---|
| Backend health | Cluster/node/table health |
| Schema | Compatible index mappings/table schemas |
| Data integrity | Matching Trace IDs and span counts |
| Query | Query Service returns accurate traces |
| UI/API | Test users can access per policy |
| Security | TLS, identity, and authorization work |
| Performance | Query latency within acceptable thresholds |
| Recovery timing | Measured RTO/RPO |

## 18. Upgrading Jaeger or Storage Does Not Replace Backups

Upgrading Jaeger v2, Collector components, or storage backends can alter schemas, configs, and read paths. Before upgrading:

1. Record current versions and image digests.
2. Save config revisions and deployment manifests.
3. Take a storage backup using backend-supported mechanisms.
4. Verify snapshots and encryption keys.
5. Read release notes and compatibility requirements.
6. Test restore or migration in staging.
7. Verify querying both old and new traces after upgrade.
8. Keep a rollback plan with compatible data.

An individual trace archive cannot roll back a storage migration if the migration altered indices, mappings, or global schemas. Snapshot backups let you return to a pre-upgrade consistency point if the backend supports compatible restores.

### Do Not Recklessly Restore Old Snapshots Over Live Production

Restores can overwrite new data or alter cluster state. Before restoring production, determine:

- Scope of indices/tables that will be replaced.
- Whether data generated after the snapshot will be lost.
- Whether you can restore to a fresh cluster and shift traffic.
- Whether data must be replayed from Kafka or other sources.
- Who approves and monitors cutover.

Prefer restoring into a fresh environment and verifying before switching query traffic whenever architecture permits.

## 19. Data Protection and Compliance

Traces can contain identifiers, URLs, query strings, SQL, exceptions, headers, and internal metadata. Archives and backups extend the lifetime of that data.

Policies must specify:

- Purpose of retaining archives/backups.
- Data classification of traces.
- Which fields must be redacted prior to export.
- Who may query or download archives.
- Who may read/delete backups.
- Retention and legal holds.
- How data deletion requests are handled.
- Encryption in transit and at rest.
- Access audits and administrative change audits.
- Secure disposal procedures upon expiration.

Do not archive every trace indefinitely just because disk space is available. Limit retention according to operational and compliance needs. Do not use backups to bypass deletion policies; when data must be erased, define how backups are handled under legal and technical policies.

## 20. Monitoring the Backup and Archive Pipeline

Backups are also pipelines requiring monitoring. Signals should cover:

| Group | Signals |
|---|---|
| Job execution | Last successful backup, job duration, failure count |
| Coverage | Indices/tables/partitions/objects backed up, snapshot completeness |
| Freshness | Age of latest backup relative to RPO |
| Capacity | Repository usage, growth rate, free capacity |
| Integrity | Checksum failures, snapshot warnings, restore validation |
| Security | Access denied, policy changes, delete attempts, key status |
| Replication | Cross-account/region copy lag |
| Restore | Last successful restore drill, measured RTO |
| Archive | Export count, failed exports, missing catalog entries |

Alert when backups are overdue, snapshots miss shards, repositories become unreachable, replication stalls, or encryption keys near expiration. Do not alert solely on non-zero job exit codes; a job can exit zero while producing incomplete coverage.

### Backup SLOs to Track

- Percentage of backups completed on schedule.
- Age of latest backup.
- Percentage of snapshots successfully restored.
- Percentage of fixture traces queryable post-restore.
- p50/p95 restore duration.
- Percentage of archive artifacts passing integrity checks.

SLOs must be measured on real executions, especially restore drills. Do not treat snapshot success rate as a proxy for restore success rate.

## 21. Troubleshooting Archives and Backups

| Symptom | Possible Cause | What to Check |
|---|---|---|
| Archived trace not found | Trace not exported, wrong ID, or missing catalog entry | Compare primary Trace ID against archive manifest |
| Archive file exists but fails to parse | Truncated export or format/version mismatch | Check content type, checksum, and schema |
| Archive holds only partial spans | Export captured single span/selection instead of full trace | Compare span count and API response scope |
| Snapshot succeeded but restore fails | Missing metadata, version mismatch, or repository error | Read snapshot details and backend restore logs |
| Restore finished but Query Service cannot read | Wrong config/schema/credentials or different endpoint | Check storage config, mappings, and permissions |
| Backup exists but cannot decrypt | Lost key or KMS permission | Check key reference and DR role |
| Backup deleted alongside production | Shared account/credentials/lifecycle | Review failure domains and immutability policies |
| Snapshot missing shards/tables | Incomplete snapshot or unhealthy backend | Check per-shard/table/part status |
| Catalog out of sync with artifacts | Non-atomic catalog and object writes | Reconcile manifests, object keys, and checksums |
| Restore exceeds RTO | Large data volume, low capacity, or incomplete runbook | Time each phase and optimize the DR environment |

Do not delete old backups to free space before confirming the new backup completed, passed verification, and satisfies retention policy. Do not test restores directly against production to debug snapshots.

## 22. Runbook: Creating an Independent Backup

A recurring procedure may include:

1. Identify storage backend, index/table scope, and version.
2. Verify DR repository, account/region, and write permissions.
3. Verify encryption key and recovery access rights.
4. Establish a consistency point using backend-supported tooling.
5. Run the snapshot/backup and monitor per-component status.
6. Record manifest, config revision, and timestamp.
7. Copy backup to an immutable/independent repository if creation did not target it directly.
8. Verify checksums/metadata and artifact readability.
9. Update the backup catalog.
10. Alert if freshness exceeds RPO or snapshot is incomplete.
11. Schedule restore drills and record results.

## 23. Runbook: Archiving an Important Trace

For a trace that must be preserved separately:

1. Identify the incident/case and retention rationale.
2. Retrieve the Trace ID from Jaeger or correlated logs.
3. Verify the full trace exists in primary storage.
4. Export using the API/feature supported by your running release.
5. Inspect JSON/format, span count, and metadata.
6. Compute checksum if required by workflow.
7. Write the artifact to the archive repository.
8. Create a catalog entry with Trace ID, service, timestamp, incident, and retention expiry.
9. Test reading it back with an authorized identity.
10. Apply access control and retention policies.

If the archive supports Trace ID lookup only, state this limitation clearly to users. If searches by service/time range are needed, build an appropriate catalog/index and back up the catalog independently.

## 24. Lab Exercise: Proving Archive Does Not Replace Backup

Execute in a lab environment using synthetic trace data:

1. Send a set of traces with known Trace IDs into Jaeger.
2. Export one trace to an archive repository.
3. Verify the archive has all spans and can be read back.
4. Take a storage backup snapshot per backend instructions.
5. Copy the backup to an independent account or repository.
6. Stand up an isolated storage cluster and restore the snapshot.
7. Start Query Service with a compatible configuration.
8. Query fixture Trace IDs and compare span counts.
9. Rebuild configs from version control and secret references.
10. Measure recovery duration and list data absent from the archive/backup.

After the exercise, answer:

- Can the archive restore indices or schemas?
- Does the archive hold all traces or only selected ones?
- If the production account is lost, can the archive still be accessed?
- If the encryption key is lost, can the backup be decrypted?
- Can Query Service be rebuilt and query traces within RTO?
- Does measured RPO meet targets?

## 25. Production Checklist

Before claiming safe archiving and backups, verify:

- [ ] Primary retention, archive, export, and backup are distinguished.
- [ ] Actual archive features/APIs of the Jaeger release are verified.
- [ ] Archived trace scope and query limitations are documented.
- [ ] Archive catalog can locate artifacts and is backed up.
- [ ] Storage backups use backend-supported snapshot/backup mechanisms.
- [ ] Snapshots have clear consistency points and completion status.
- [ ] Backups include metadata/schemas needed for restore.
- [ ] Jaeger configs, deployment versions, and image digests are saved.
- [ ] Secrets/certificates/encryption keys have independent recovery procedures.
- [ ] Backup repository is isolated from production's failure domain.
- [ ] Deletion permissions and retention are protected with appropriate immutability policies.
- [ ] Cross-account/region copies exist when required by RPO/RTO.
- [ ] Manifests record source, version, timestamp, consistency, and checksums.
- [ ] Alerts exist for backup freshness, completeness, capacity, and key expiry.
- [ ] Restore drills have recovered fixture traces through Query Service.
- [ ] RPO/RTO are measured, recorded, and compared against targets.
- [ ] Upgrades/migrations have compatible backups and rollback plans.
- [ ] Retention, legal hold, redaction, and deletion policies apply to both archives and backups.

## 26. Principles to Remember

- Archives retain traces for long-term lookup; backups enable recovery after loss or corruption.
- Archives may contain only selected traces and exclude indices, schemas, configs, secrets, or deployment state.
- An archive sharing a cluster, account, region, credentials, or encryption keys can be lost together with production.
- Independent backups require a separate failure domain, isolated access privileges, and deletion-resistant retention.
- Use snapshot/backup mechanisms supported by the storage backend; never treat copying live running files as a valid snapshot.
- Record versions, consistency points, schemas, config revisions, and key references alongside backups.
- Checksums detect byte alterations but do not prove restore/query success.
- Restore drills must rebuild the backend and Query Service in an isolated environment and query fixture traces.
- RPO/RTO are credible only when measured against restorable backups.
- Both archives and backups must adhere to data classification, encryption, access auditing, and deletion policies.
- Before upgrading Jaeger or storage, take compatible backups and verify the rollback path.

Archiving preserves valuable trace evidence; an independent backup provides recovery when storage fails. Define the scope of each mechanism clearly, isolate them from production failure domains, protect metadata and encryption keys, and prove recoverability through restore drills. Only when fixture traces can be queried in an independent environment and RPO/RTO meet targets does a team have proof that its backup strategy works.

# Recording Tool Versions and Conditions to Reproduce a Restore

*Chapter: Backup and Restore*

In the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, a backup has operational value only when a team can restore it in a defined environment and prove post-restore data meets requirements. Keeping backup files without recording tool versions, configurations, dependencies, and environmental conditions can cause a later restore to fail or yield different results from a prior drill.

A restore depends on many factors: database engine version, backup/restore utilities, plugins and extensions, backup format, operating system, CPU architecture, encryption/compression libraries, configuration, schemas, encryption keys, access permissions, network topology, storage, and operation ordering. Even a minor change—such as upgrading a restore utility, changing a compression algorithm, missing an extension package, or losing KMS key permissions—can halt recovery.

Every backup and restore therefore needs a reproducibility record linking artifacts to the toolchain, environment, configuration, executed commands, dependencies, and verification outputs. The record must suffice for another operator to reconstruct conditions, perform the restore, and compare results without guesswork.

This lesson guides recording tool versions and conditions to reproduce a restore, managing compatibility, preserving metadata and configuration, retaining evidence, re-running restores in equivalent environments, verifying data integrity, and evaluating RTO/RPO.

## 1. Why Record Tool Versions and Restore Conditions?

### 1.1. Backup Success Does Not Mean Restore Is Reproducible

A backup job may finish and produce a valid artifact, yet restore still fails because:
- The restore utility is older or newer than the backup format in an incompatible way.
- The database engine does not support the catalog or transaction log version.
- Extensions, plugins, codecs, or drivers are missing.
- Encryption keys are unavailable or KMS policies changed.
- Compression/decompression utilities differ in version or lack libraries.
- The restore target uses different collation, locale, timezone, or encoding.
- Schema migrations or application builds are incompatible with the data.
- The backup chain is missing an incremental segment or log segment.
- IAM permissions, filesystem ownership, or network endpoints differ from the source environment.
- Restore scripts rely on undocumented environment variables or default values.

Saving only backup files and generic commands makes it impossible for later restores to isolate whether differences stem from artifacts, tools, configurations, or the environment.

### 1.2. Goals of a Reproducibility Record

A strong record must answer:
- From which system, database, and schema was the backup created?
- Is the backup a full, incremental, snapshot, logical export, or transaction log?
- Which tool and engine versions/builds were used?
- Which plugins, extensions, drivers, and runtimes were used?
- Which parameters affect format, consistency, encryption, and compression?
- What OS, architecture, storage, and networking does restore require?
- Which settings must stay identical and which may vary?
- Which keys, certificates, and identities are required to decrypt/access?
- In what order was restore run and under what stop conditions?
- With which queries, checksums, and invariants was post-restore data verified?
- What restore durations, recovery points, and limitations were observed?

### 1.3. Three Types of Reproducibility

| Type | Meaning | Examples |
|---|---|---|
| Procedural reproducibility | The exact procedure can be re-executed | Runbooks, commands, parameters, dependencies |
| Environment reproducibility | A sufficiently equivalent environment can be built | OS, engine, extensions, storage, network, identity |
| Result reproducibility | Equivalent outcomes can be verified | Data inventory, invariants, checksums, RPO/RTO |

Not every restore produces byte-for-byte identical output. Database engines can generate distinct internal metadata, page layouts, transaction IDs, or timestamps. Distinguish physical equality from logical/semantic equivalence. The goal is typically restoring exact data, relationships, and business behavior per contract.

## 2. Reproducibility Record for a Backup/Restore Run

### 2.1. Linking Identifiers

Each run should carry distinct identifiers:
- **Backup ID:** identifies the artifact or backup set.
- **Restore Run ID:** identifies a single restore execution.
- **Source System ID:** source database/cluster/service.
- **Target Environment ID:** environment receiving the restore.
- **Toolchain Manifest ID:** set of versions and dependencies.
- **Configuration Snapshot ID:** configuration version used.
- **Recovery Point ID:** chosen snapshot/log position.
- **Evidence Bundle ID:** set of artifacts and verification outputs.

IDs must link across manifests and logs. Never reuse a Restore Run ID across drills, as that mixes timelines and outcomes.

### 2.2. Evidence Flow

~~~mermaid
flowchart TD
    A["Source system and data"] --> B["Backup operation"]
    B --> C["Backup artifact and chain"]
    B --> D["Toolchain manifest"]
    B --> E["Configuration snapshot"]
    C --> F["Integrity and decrypt verification"]
    D --> G["Restore environment"]
    E --> G
    F --> G
    G --> H["Restore execution and runbook"]
    H --> I["Post-restore validation"]
    I --> J["Reconciliation and RPO/RTO"]
    J --> K["Evidence bundle"]
~~~

If artifacts cannot be linked to the right toolchain and configuration, restore results are hard to reproduce. Having a toolchain while missing recovery points or backup chains still leaves it unclear which data was recovered.

### 2.3. Recording Both Pre- and Post-States

Manifests should retain:
- Versions at backup creation time.
- Versions at restore time.
- Tool versions at both times.
- Source and target configurations.
- All intentional differences between the two environments.
- Compatibility check results.
- Restore and validation results.

Never overwrite original manifests when running restores on newer versions. Create a new Restore Run ID and result manifest linked back to the original Backup ID.

## 3. Recording the Complete Toolchain

### 3.1. Database Engine

Record precisely:
- Product name and edition.
- Major, minor, and patch versions.
- Build number or vendor build.
- Storage engine or database mode.
- Cluster topology and replication mode.
- Compatibility level.
- Schema version and migration level.
- Feature flags affecting format or recovery.
- Installed extensions/modules.
- Required limits or licenses.

Writing only "PostgreSQL 16" or "latest SQL Server" is usually insufficient. Record exact patch/build and distribution source when vendor packages differ.

### 3.2. Backup and Restore Utilities

Record:
- Utility name and version.
- Build/package revision.
- Vendor/distribution.
- Command path or image digest.
- Loaded plugins and modules.
- Flags affecting format.
- Compression and encryption providers.
- Parallelism/worker counts.
- Network/storage clients.
- Output of the version command or equivalent.

Do not record only the database engine version. Many systems use separate utilities for backup, restore, archiving, log replay, or object retrieval.

### 3.3. Operating System and Runtime

Record impactful attributes:
- OS distribution and release.
- Kernel version.
- CPU architecture.
- Container runtime and version.
- Runtimes such as JVM, .NET, Python, or native libraries if tools depend on them.
- Filesystem and mount options.
- Locale, encoding, and timezone.
- User/group IDs and permission model.
- Package repository or image source.

If restore runs in containers, save immutable image digests. Mutable tags like `latest`, `stable`, or `16` can resolve to different contents in later runs.

### 3.4. Extensions, Plugins, and Drivers

A backup may depend on:
- Database extensions.
- Foreign data wrappers.
- Custom types or stored procedure packages.
- Compression codecs.
- Encryption providers.
- Cloud storage plugins.
- JDBC/ODBC drivers.
- Filesystem connectors.
- Backup catalog plugins.
- HSM/KMS integrations.

Record names, versions, sources, checksums, and compatibility ranges. If an extension is absent in the target, restore may fail during schema creation or query validation even when data files are readable.

### 3.5. IaC and Automation

If the restore environment is provisioned with Infrastructure as Code, record:
- Repository and commit.
- Module/provider versions.
- Lock files.
- State reference/version.
- Parameter sets.
- Image digests.
- Deployment manifests.
- Automation runner version.
- Script entry points and checksums.
- Manual steps outside automation.

Never store secrets in manifests. Use secret references/versions and describe retrieval via approved management systems.

### 3.6. Toolchain Inventory

| Component | Fields to Record |
|---|---|
| Database engine | Product, edition, version, build |
| Backup utility | Version, build, package source |
| Restore utility | Version, build, command path |
| Compression | Codec, library version, parameters |
| Encryption | Provider, algorithm, key reference/version |
| OS/runtime | Distribution, kernel, architecture, runtime |
| Extension/plugin | Name, version, checksum, compatibility |
| Driver/client | Name, version, TLS/provider settings |
| Storage client | Version, endpoint mode, transfer parameters |
| IaC/automation | Commit, provider/module locks, runner version |
| Validation tools | Query/script version, checksum |
| Container image | Registry reference and immutable digest |

## 4. Pinning Versions and Controlling Change

### 4.1. Pin Versions Instead of Relying on Defaults

In reproducible environments, lock down versions affecting backup formats or restore behavior. Use:
- Exact package versions.
- Container image digests.
- Binary checksums.
- Dependency lock files.
- IaC provider locks.
- Extension package versions.
- Script commits.
- Configuration versions.

A version range may work for applications, yet restore toolchains require explicitly verified compatibility.

### 4.2. Avoid Mutable Tags

For instance, the `latest` image tag may point to a different image weeks later. Record digests to pinpoint the exact image executed. When upgrading versions is needed, create a new test run and document migration/compatibility paths.

### 4.3. Recording Provenance and Checksums

For critical binaries or images, record:
- Artifact source/registry.
- Version/build.
- Digest or checksum.
- Signature/provenance where available.
- Download timestamp.
- Verification outcome.
- Dependency/SBOM reference if maintained by the organization.

Checksums confirm bytes did not change; signatures/provenance help verify vendor origin. Never treat a standalone checksum as proof an artifact came from a trusted vendor.

### 4.4. Managing Toolchain Changes

When upgrading versions:
1. Record old and new versions.
2. Identify format or compatibility changes.
3. Check whether backups are readable by the new restore tool.
4. Execute restore against an isolated copy/target.
5. Run data and application validation.
6. Measure durations and resources.
7. Retain comparison results.
8. Update the approved baseline only after tests pass.

Never change the toolchain mid-run without documenting it. If a hotfix is required, log an event in the timeline and preserve pre/post versions.

## 5. Compatibility Among Backups, Engines, and Restore Utilities

### 5.1. Compatibility Matrix

Never assume backups from version A always restore into version B. Compatibility depends on formats, catalogs, logs, extensions, upgrade paths, and vendor support.

Build a matrix:

| Backup Engine/Version | Backup Tool | Restore Engine/Version | Restore Tool | Result |
|---|---|---|---|---|
| Source exact build | Pinned tool | Same build | Pinned tool | Baseline |
| Source patch N | Tool N | Patch N+1 | Tool N+1 | Verify |
| Source major N | Tool N | Major N+1 | Tool N+1 | Follow supported upgrade path |
| Source with extension X | Tool N | Target without X | Tool N | Expected failure or install extension |
| Encrypted backup | Tool N + key ref | Target with authorized key | Tool N | Decrypt/restore validation |

Populate outcomes from real testing and official engine compatibility docs. Never infer compatibility solely because a restore command threw no errors.

### 5.2. Same-Version Restore

This serves as a useful baseline:
- Same engine major/minor/patch/build where required.
- Same utility version.
- Same extensions/plugins.
- Same format and parameters.
- Same schema compatibility.
- Equivalent target environment.

The baseline confirms artifacts and runbooks work under expected conditions.

### 5.3. Cross-Version Restore

If restoring to another version is needed:
- Check supported upgrade/restore paths.
- Identify backward/forward format compatibility.
- Check system catalogs and metadata.
- Check extension ABI/API.
- Check collation, encoding, and type mappings.
- Check transaction log compatibility.
- Determine whether to restore first then upgrade, or upgrade tools first.
- Preserve the original backup to enable retries.

Never test major upgrades directly on the sole backup copy. Create copies and keep original artifacts immutable.

### 5.4. Restore Does Not Mean Upgrade

Restore returns data to a usable state per backup/recovery procedures. Upgrades change engines, schemas, or data formats. Both may be needed, yet should be recorded as distinct steps:
1. Restore into a compatible version.
2. Validate baseline.
3. Execute upgrade along a supported path.
4. Run post-upgrade migrations and validation.
5. Record results separately for restore and upgrade.

Merging both steps makes it hard to isolate whether failures come from the backup, restore tool, or migrations.

## 6. Recording Configurations That Affect Restore

### 6.1. Database Configuration

Record parameters affecting:
- WAL/redo/archive recovery.
- Checkpoints and log retention.
- Memory and parallel workers.
- Encoding and collation.
- Timezone and date parsing.
- Compatibility modes.
- Transaction isolation.
- Replication.
- Encryption.
- Extension loading.
- Storage paths.
- Recovery target/time/LSN.

There is no need to copy entire configs if they contain many secrets or irrelevant runtime values. Save a filtered config snapshot, checksum, and a list of excluded keys with rationale.

### 6.2. Backup Parameters

Record:
- Full/incremental/differential/log backup mode.
- Snapshot consistency options.
- Compression algorithm/level.
- Encryption algorithm/provider.
- Parallelism.
- Chunk/block sizes if applicable.
- Include/exclude patterns.
- Tablespace/partition selections.
- Retention policy.
- Archive/log range.
- Consistency/quiesce options.
- Output format and catalog version.

Changing a single parameter can alter restorability or execution time, so record effective defaults where impactful.

### 6.3. Restore Parameters

Record:
- Target database/cluster.
- Recovery target time/LSN/SCN.
- Restore mode and overwrite policy.
- Parallel worker count.
- Tablespace/path mappings.
- Ownership/role mappings.
- Schema remappings.
- Encryption/decryption references.
- Log replay policy.
- Post-restore scripts.
- Validation commands.
- Traffic/admission policies.

Pay special attention to parameters capable of overwriting existing data. Use isolated targets and verify database identity before execution.

### 6.4. Application and Schema Configuration

A successful database restore does not guarantee application compatibility. Record:
- Application build/commit.
- Schema migration version.
- ORM/driver versions where impactful.
- Feature flags.
- Serialization formats.
- Event schema versions.
- Database roles/permissions.
- Endpoints and connection settings.
- Timezone/locale.
- Read/write routing.

Restoring data alongside the application version compatible at backup time may be necessary before deploying newer builds.

## 7. Recording Restore Environment Conditions

### 7.1. Compute and Capacity

Record:
- CPU architecture and core count.
- RAM and memory limits.
- Disk size, IOPS, and throughput.
- Network bandwidth/latency.
- Parallel restore workers.
- Container/VM resource limits.
- Quotas and throttling.
- Temporary storage requirements.

A restore completing quickly on an oversized machine does not prove an actual DR target meets RTO. Document capacity profiles and compare against the target.

### 7.2. Storage and Filesystem

Record:
- Storage type and tier.
- Filesystem and mount options.
- Volume size/IOPS.
- Encryption at rest.
- Snapshot capability.
- Object storage class and retrieval delay.
- Paths/ownership/permissions.
- Free space prior to restore.
- Temporary working directory.

Check disk space for compressed artifacts, decompressed data, log replay, and temporary files. Restores often require more space than the backup's own size.

### 7.3. Networking and Endpoints

Record:
- Region/zone or failure domain.
- VPC/VNet, subnets, and routes.
- Firewalls/security groups.
- DNS resolvers and endpoints.
- Private endpoints/VPN/peering.
- Proxy and egress rules.
- TLS versions and trust stores.
- Storage endpoints and API versions.
- Network throughput/latency.

Never store credentials or private keys. Store references to required secrets/certificates and policies.

### 7.4. Identity, Permissions, and KMS

Record:
- Operator identity/role reference.
- Service account/workload identity.
- IAM policy version/reference.
- Storage read/write permissions.
- Database role/ownership mappings.
- KMS key ID and version/reference.
- Key policies and principals.
- HSM/quorum requirements if applicable.
- Certificate/CA references.
- Break-glass procedure reference.

A key reference does not substitute for key availability. Before restoring encrypted data, run a decrypt test under approved permissions and record the outcome without saving secret material.

### 7.5. Time, Locale, and Naming

Record:
- UTC timestamps and timezones.
- Clock synchronization sources.
- Locale and collation.
- Character encoding.
- Case sensitivity.
- Filesystem path semantics.
- DNS naming.
- Hostname/SAN and certificate trust.

Differences in locale/collation can alter index or query behavior. Timezone differences affect timestamps and scheduled jobs. Record these conditions whenever data or applications depend on them.

## 8. Preserving Backup Chains and Metadata

### 8.1. Complete Backup Set

With full + incremental + transaction logs, restore requires the exact complete chain:
- Full backup ID.
- Incremental/differential backup IDs and ordering.
- Log/archive segments.
- Catalog metadata.
- Encryption metadata.
- Snapshot dependencies.
- Manifests and checksums.
- Recovery target.

A missing segment can halt restore or force recovery to an older point.

### 8.2. Backup Catalog

Record:
- Catalog/tool version.
- Backup ID and source identity.
- Backup type.
- Start/end timestamps.
- Consistency status.
- File/object locations.
- Parent backup references.
- Log sequence ranges.
- Retention/expiry.
- Encryption/compression metadata.
- Validation status.

The catalog itself needs backup or a rebuild procedure. If the catalog is lost, a way to locate and verify backup artifacts must exist.

### 8.3. Manifests and Checksums

Each artifact should include:
- Relative path/object key.
- Byte size.
- Hash algorithm and digest.
- Capture timestamp.
- Backup ID.
- Source identity.
- Tool version.
- Log position.
- Encryption/compression references.

Recompute checksums after downloading or copying to the restore target. On hash mismatch, halt and do not continue restoring that artifact.

### 8.4. Accompanying Metadata

Beyond data files, recovery may need:
- Schemas/catalogs.
- Role/user/permission definitions.
- Tablespace/file mappings.
- Extension metadata.
- Database configuration.
- Encryption key references.
- Replication metadata.
- Object manifests.
- Application schema versions.
- Restore scripts and dependency locks.

A data backup may contain records without roles, permissions, or external objects. Document components lying outside the backup and how to restore them.

## 9. Saving Reproducible Commands, Scripts, and Parameters

### 9.1. Recording Exact Invocations

For each step, retain:
- Executable/container image.
- Version/build.
- Command or script entry point.
- Arguments and flags.
- Working directory.
- Required environment variable names, without secret values.
- Input artifact references.
- Output artifact references.
- Exit code.
- Start/end timestamps.
- Redacted stdout/stderr references.

Do not merely write "ran restore script." Record script path/commit, parameters, and interpreter/runtime version.

### 9.2. Avoiding Implicit Defaults

Defaults can shift across versions or environments. If a parameter affects outcomes, declare it explicitly. If the tool disallows overriding, capture actual defaults from help/config output.

Examples:
- Compression level.
- Parallel jobs.
- Recovery target.
- Ownership mapping.
- Tablespace mapping.
- SSL/TLS mode.
- Timeouts.
- Retry policies.
- Locale/encoding.
- Extension loading.

### 9.3. Idempotent, Checkpointed Scripts

Restore scripts should:
- Verify target identity before writing.
- Halt if the target is wrong or holds data forbidden from being overwritten.
- Verify artifacts and checksums.
- Verify dependencies/versions.
- Log run ID and phase.
- Support checkpoints for long steps.
- Avoid running migrations repeatedly beyond semantics.
- Record each phase's outcome.
- Include defined cleanup or rollback procedures.

Never assume an entire restore script can safely re-run from scratch after a failure. Document which steps are idempotent and which require cleanup or checkpoint resumption.

### 9.4. Example of Recording Command Metadata

~~~yaml
command_record:
  step_id: "restore-database"
  executable: "db-restore"
  version: "<exact-version-and-build>"
  binary_digest: "<sha256>"
  working_directory: "<path-reference>"
  arguments:
    - "--target"
    - "<isolated-target>"
    - "--recovery-point"
    - "<position-reference>"
    - "--jobs"
    - "<worker-count>"
  environment:
    DB_ENDPOINT: "<non-secret-reference>"
    SECRET_REF: "<secret-manager-reference>"
  inputs:
    - "<backup-artifact-id>"
    - "<backup-manifest-id>"
  outputs:
    - "<restore-log-reference>"
    - "<restored-database-reference>"
  exit_code: "<observed-code>"
  started_at_utc: "<timestamp>"
  completed_at_utc: "<timestamp>"
~~~

This template is not a directly runnable command. Replace placeholders with verified values and protect all secrets via a secret manager.

## 10. Reproducible Restore Procedure

### 10.1. Preflight

Before restoring:
1. Confirm Backup ID, source identity, and recovery target.
2. Verify the complete backup chain.
3. Recompute checksums and verify manifests.
4. Verify toolchain versions/builds.
5. Check the compatibility matrix.
6. Provision the target using version-pinned IaC or runbooks.
7. Verify capacity, storage, and networking.
8. Verify IAM, KMS, and certificate access.
9. Verify schema/extension dependencies.
10. Verify target identity and overwrite policy.
11. Prepare evidence capture and timelines.
12. Confirm stop conditions and owners.

If preflight fails, do not begin restore. Log specific errors to distinguish artifact issues, tool incompatibilities, permissions, and environment gaps.

### 10.2. Restore

A general sequence:
1. Initialize target database/storage.
2. Load required catalogs and metadata.
3. Decrypt and decompress artifacts.
4. Restore full/base backup.
5. Apply incremental/differential chain.
6. Replay transaction logs to recovery target.
7. Restore roles, permissions, and extensions.
8. Verify database recovery and primary/leader role.
9. Record final log position.
10. Run read-only validation.
11. Open access for the test application.
12. Run business probes.
13. Save timelines and artifacts.

Actual ordering depends on engine and tooling. Some engines require roles/extensions before or after restore; follow supported procedures and document exact versions.

### 10.3. Post-Restore

Check:
- Engine/build and schema versions.
- Recovery target/log position.
- Table/index availability.
- Row inventory and aggregate totals.
- Referential integrity.
- Extension/plugin status.
- Roles/permissions.
- Encryption state.
- Application compatibility.
- Transaction inventory.
- Object references.
- Continuation of replication/backups.
- Business probe SLIs.

Never route production traffic to a target solely because the restore command exited with 0. Validation and runbook approval are required.

### 10.4. Repeating the Restore

To verify reproducibility:
- Keep original backup artifacts immutable.
- Provision a fresh target or reset the target safely per procedure.
- Use the same manifests/toolchain/configuration.
- Re-run the runbook with a new Restore Run ID.
- Compare logical state and validation outputs.
- Compare durations and resources.
- Record all environmental differences.
- Determine whether differences affect correctness or represent internal metadata only.

Repeating a restore onto a dirty target with leftover data is not a clean reproducibility test unless the runbook defines a reset procedure.

## 11. Post-Restore Data Verification

### 11.1. Physical and Logical Validation

**Physical validation** inspects artifacts, pages/blocks, checksums, file structure, log chains, and engine recovery.

**Logical validation** inspects records, schemas, constraints, relationships, and business invariants.

Both are essential. A backup file with valid checksums that contained corrupted data prior to backup still fails logical correctness.

### 11.2. Schema and Object Checks

Verify:
- Schema migration version.
- Tables, indexes, views, and stored procedures.
- Extensions and custom types.
- Constraints, triggers, and sequences.
- Roles/permissions.
- Tablespaces/paths.
- Object/file references.
- Collation/encoding.
- Application compatibility.

### 11.3. Transaction and Business Invariant Checks

Reconcile:
- Acknowledged write inventory.
- Transaction IDs and commit positions.
- Unique business keys.
- Duplicate effects.
- Missing records.
- Orphaned references.
- Sums/control totals.
- Sequence/version gaps.
- Outbox/inbox state.
- Payment/order/inventory relationships.

A matching total record count is insufficient. Use operation IDs and business keys to verify individual operations within test scope.

### 11.4. Meaningful Checksum Checks

File or logical export checksums can be compared if formats/serialization are deterministic. When engines generate distinct internal metadata, compare logical rows by key and canonicalized content rather than demanding byte equality.

Specify:
- Hash algorithm.
- Data scope.
- Canonical ordering.
- Encoding and timezone.
- Excluded fields.
- Partition/chunk size.
- Tool version.
- Pre- and post-restore hashes.

## 12. Reproducibility Across Different Environments

### 12.1. Equivalent Environments and Intentional Differences

Targets do not always need to mirror production identically. DR environments may use different regions, storage tiers, or compute sizes. Document:
- Factors that must match for correctness.
- Factors permitted to differ.
- Expected impacts on duration/resources.
- Compatibility evidence.
- Limitations that cannot be simulated.

For example, restoring onto a machine with a different CPU architecture may break native extensions or physical backup formats. Logical exports are more portable, yet restore durations differ substantially.

### 12.2. Environment Manifest

Record:
- Region/zone/failure domain.
- OS/kernel/architecture.
- Database engine/build.
- Storage class/filesystem.
- CPU/RAM/disk/network capacity.
- Network/DNS/TLS.
- IAM/KMS.
- Locale/timezone/collation.
- Runtime/containers.
- Extensions/drivers.
- IaC/provider versions.

### 12.3. External Dependencies

Restores may require:
- License servers.
- Package registries.
- Container registries.
- KMS/HSM.
- Secret managers.
- DNS/private endpoints.
- Object storage.
- Certificate authorities.
- Schema registries.
- Artifact repositories.

Document dependencies and how to check availability. If a dependency is unreachable in a DR scenario, provide an approved bootstrap method or offline artifacts.

### 12.4. Reproducibility Boundaries

Clearly define which conditions stay fixed and which may vary. For instance:
- Toolchain and backup artifacts must stay unchanged.
- Target compute may differ yet must meet minimum capacity.
- Hostnames may change if endpoint mappings are recorded.
- Internal timestamps and transaction IDs may differ.
- Logical data and business invariants must be equivalent.

Clear boundaries prevent mistaking harmless variance for restore errors, or overlooking differences that alter data.

## 13. Measuring Restore Duration and Resources

### 13.1. Phase Timing

Record start/end for:
- Provision target.
- Fetch artifacts.
- Verify checksums.
- Decrypt/decompress.
- Restore base/full.
- Apply incrementals/logs.
- Rebuild indexes.
- Restore metadata/roles/extensions.
- Validate data.
- Business probes.
- Traffic admission if applicable.

Total duration is not only the restore command runtime. RTO must follow service-restored criteria; if provisioning, key access, or validation belong to the workflow, include them in the timeline per organizational definition.

### 13.2. Resource Metrics

Monitor:
- CPU and memory.
- Disk throughput/IOPS/latency.
- Network throughput.
- Temporary storage.
- Parallel worker utilization.
- Database waits/locks.
- KMS/API throttling.
- Object retrieval latency.
- Error/retry counts.

A fast restore on a large environment does not prove an actual DR target meets RTO. Record capacity configs and compare against the target.

### 13.3. RPO

RPO depends on the recovery point and recoverable data. Record:
- Backup/snapshot timestamp.
- Log/LSN/SCN range.
- Recovery target.
- Last acknowledged write in inventory.
- Last recovered transaction.
- Missing/unknown operations.
- Replica position if using failover.

Never infer RPO solely from backup completion time. Transaction logs can advance the recovery point beyond the backup; conversely, missing log chains can pull recovery points backward.

### 13.4. RTO

Record:
- Disruption start.
- Detection.
- Recovery decision.
- Provision start/end.
- Restore start/end.
- Validation end.
- First business success.
- Stable service.
- Fully recovered.

Separate `restore_duration` from `service_RTO`. A database restore can finish while the service remains unready due to application config, networking, credentials, or data reconciliation.

## 14. Managing Secrets and Keys While Preserving Reproducibility

### 14.1. Never Store Plaintext Secrets in Manifests

Never record:
- Passwords.
- Access/refresh tokens.
- API keys.
- Private keys.
- KMS key material.
- Connection strings containing credentials.
- Authorization headers.

Instead, record:
- Secret reference.
- Secret version.
- Issuer/secret manager.
- Principal needing permissions.
- Key ID/version.
- Policy reference.
- Access-check timestamp.
- Decrypt test outcome.

### 14.2. Key Rotation

Encrypted backups may depend on older key versions. Verify:
- The key still exists and is enabled.
- The restore principal is allowed to decrypt.
- Key policies apply properly in the DR region.
- HSM/quorum is ready if needed.
- Key version/alias mappings do not point to the wrong key.
- A procedure exists when keys rotate or are revoked.
- Decrypt test evidence exists.

Never assume a current key alias still points to the key used at backup time. Save key references/versions per artifact.

### 14.3. Secret Rotation During Restore

Credentials used to access storage or databases may change between backup and restore. Record versions at restore time, secret retrieval methods, and permission verification. Old credentials need not be preserved if policy demands revocation; only a reproducible, tested re-issuance path is required.

## 15. Handling Errors and Resuming Restores

### 15.1. Error Classification

| Category | Examples | Evidence to Retain |
|---|---|---|
| Artifact | Missing file, wrong checksum | Manifests, hashes, storage logs |
| Compatibility | Tool/engine/extension mismatch | Version inventory, error output |
| Access | IAM/KMS/permission denied | Principal, policy reference, audits |
| Environment | Disk full, network unavailable | Capacity, mounts, network metrics |
| Recovery chain | Missing log segment or wrong target | Catalog, LSN range, recovery logs |
| Data validation | Constraint/invariant failures | Queries, row inventory, reconciliation |
| Automation | Script bug, altered defaults | Script commit, args, environment |
| Performance | Restore exceeds RTO | Phase timings, resource metrics |

### 15.2. Resumption and Idempotency

Not every restore step can safely be rerun. For each phase, document:
- Can it be rerun?
- Must the target be wiped or state reset?
- Are checkpoints supported?
- Where was output committed?
- Are there side effects outside the target?
- How to verify phase completion.
- How to resume from a checkpoint.

If restore fails midway, preserve logs and target state before cleaning up. Never delete failed artifacts before understanding root causes.

### 15.3. Stop Conditions

Halt when:
- Backup checksums mismatch.
- Tool versions fall outside compatibility policies.
- Keys/permissions cannot be verified.
- Target identity is wrong.
- Backup chain misses segments.
- Restore risks overwriting out-of-scope data.
- Schemas or extensions are incompatible.
- Integrity checks detect corruption.
- RTO budget or resource thresholds exceed defined limits.
- Evidence capture breaks, preventing determination of the recovery point.

## 16. Example: Reproducing a Relational Database Restore

### 16.1. Context

A relational database is backed up daily with incremental backups and transaction log archives. Backups are encrypted and stored in object storage. A drill must restore to a specific recovery point in the DR environment.

### 16.2. What Must Be Recorded

- Engine product, exact patch/build.
- Backup utility and restore utility versions.
- Compression/encryption plugins.
- Extension list and versions.
- OS, architecture, and filesystem.
- Object storage client and endpoint mode.
- KMS key reference/version.
- Database config snapshot.
- Schema migration version.
- Backup ID, full/incremental chain, and log range.
- Restore target size, IOPS, and parallel workers.
- Restore commands/arguments.
- Validation SQL version.
- Runbook commit.

### 16.3. Sequence

1. Verify full backup and incremental chain.
2. Check checksums and run decrypt test.
3. Provision target per pinned IaC commit.
4. Install compatible engine and extensions.
5. Grant identities and KMS access.
6. Fetch artifacts and restore base backup.
7. Apply incrementals/logs up to recovery target.
8. Verify engine recovery and log position.
9. Restore roles, permissions, and configuration.
10. Run schema, integrity, and business validation.
11. Record phase timings and resources.
12. Create evidence bundle and Restore Run ID.

### 16.4. Comparing Two Runs

Re-run on a clean target with the same backup artifacts and manifests:
- Logical row inventory must be equivalent.
- Business invariants must match.
- Recovery point must match.
- Toolchain digests must match when testing the same baseline.
- Durations may differ due to infrastructure, though capacity and variance must be recorded.
- Physical file checksums may differ if the engine generates new metadata; explain differences semantically.

If the second run produces row mismatches, retain both evidence bundles and investigate the discrepancy rather than overwriting the first run.

## 17. Example: Restoring Object Storage and Referenced Data

An application stores metadata in a database and files in object storage. Restoring the database while forgetting to record versioning/lifecycle or object download tooling can leave records pointing to non-existent objects.

Records must include:
- Bucket/container identity.
- Object version IDs.
- Manifests and checksums.
- Storage classes and retrieval requirements.
- Encryption key references.
- IAM policies.
- Tool/client versions.
- Prefixes/includes/excludes.
- Metadata/tag handling.
- Retention/immutability policies.
- Database snapshot/recovery position.
- Record-to-object linking rules.

Post-restore:
- Verify object counts and checksums.
- Verify all critical references point to existing objects.
- Check metadata/content types.
- Verify versions and encryption.
- Reconcile objects created within the same recovery window against database records.
- Confirm the application can read objects using DR identity.

Do not compare total object counts alone; one missing object and one extra object can keep counts identical.

## 18. Example: Restoring When Upgrading Toolchain Versions

Suppose a team upgrades the restore utility from version N to N+1 while keeping the database engine unchanged. Certain default flags or metadata handling may change.

Scenario:
1. Select a fixed backup artifact and save its hash.
2. Restore with toolchain N as baseline.
3. Save toolchain manifest, commands, outputs, and validation.
4. Provision a clean target.
5. Restore the same artifact with toolchain N+1.
6. Log warnings/errors, phase timings, and resources.
7. Compare schemas, row inventories, invariants, sequences, and permissions.
8. Verify compatibility per vendor documentation/support.
9. Record outcomes and limitations.
10. Update the standard toolchain only after review.

Do not use "command returned exit code 0" as the sole criterion. Newer tools can ignore warnings or alter defaults while still completing.

## 19. Restore Reproducibility Manifest Template

The following YAML template describes a reproducible record. Replace placeholders with verified actual values; never place secret values in the manifest.

~~~yaml
restore_record:
  backup_id: "<immutable-backup-id>"
  restore_run_id: "<unique-restore-run-id>"
  evidence_bundle_id: "<evidence-bundle-id>"
  source_system_id: "<source-cluster-reference>"
  target_environment_id: "<dr-environment-reference>"
  recovery_point: "<timestamp-lsn-scn-or-sequence>"
  service: "<service-name>"

source:
  engine:
    product: "<database-product>"
    edition: "<edition>"
    version: "<exact-version>"
    build: "<build-number>"
    compatibility_level: "<level>"
    schema_version: "<migration-reference>"
  topology:
    primary_or_leader: "<node-reference>"
    replication_mode: "<sync-async-quorum>"
    replica_positions: ["<replica-position>"]
  backup:
    type: "full | incremental | differential | snapshot | logical"
    started_at_utc: "<timestamp>"
    completed_at_utc: "<timestamp>"
    chain: ["<backup-artifact-id>"]
    log_range: "<start-end-position>"
    catalog_version: "<version>"

toolchain:
  backup_utility:
    name: "<tool>"
    version: "<exact-version>"
    build: "<build>"
    digest: "<sha256>"
  restore_utility:
    name: "<tool>"
    version: "<exact-version>"
    build: "<build>"
    digest: "<sha256>"
  compression:
    algorithm: "<codec>"
    version: "<library-version>"
    parameters: "<settings>"
  encryption:
    provider: "<provider>"
    algorithm: "<algorithm>"
    key_reference: "<key-id-and-version>"
  extensions: ["<name-version-checksum>"]
  drivers: ["<name-version>"]
  runtime:
    os: "<distribution-release>"
    kernel: "<version>"
    architecture: "<architecture>"
    container_image_digest: "<immutable-digest>"
  automation:
    repository: "<repo-reference>"
    commit: "<commit>"
    lockfile: "<dependency-lock-reference>"
    runner_version: "<version>"

environment:
  region_zone: "<failure-domain>"
  cpu_memory: "<capacity>"
  storage: "<type-size-iops-filesystem>"
  network: "<endpoint-and-connectivity-reference>"
  locale_timezone: "<locale-and-timezone>"
  collation_encoding: "<settings>"
  identity_reference: "<workload-identity>"
  kms_policy_reference: "<policy-version>"

configuration:
  database_config_reference: "<versioned-config>"
  backup_parameters: "<parameter-set-reference>"
  restore_parameters: "<parameter-set-reference>"
  application_build: "<commit-or-version>"
  feature_flags: "<flag-snapshot-reference>"
  secret_references: ["<secret-name-and-version>"]

execution:
  runbook_commit: "<commit>"
  steps:
    - id: "preflight"
      command_reference: "<script-and-arguments>"
      started_at_utc: "<timestamp>"
      completed_at_utc: "<timestamp>"
      exit_code: "<code>"
      output_reference: "<redacted-log>"
    - id: "restore"
      command_reference: "<script-and-arguments>"
      started_at_utc: "<timestamp>"
      completed_at_utc: "<timestamp>"
      exit_code: "<code>"
      output_reference: "<redacted-log>"

validation:
  artifact_checksum_result: "pass | fail | inconclusive"
  decrypt_test_result: "pass | fail | inconclusive"
  schema_result: "pass | fail | inconclusive"
  integrity_result: "pass | fail | inconclusive"
  business_invariant_result: "pass | fail | inconclusive"
  logical_inventory_reference: "<artifact-reference>"
  reconciliation_reference: "<artifact-reference>"

timing:
  provision_duration: "<duration>"
  fetch_duration: "<duration>"
  restore_duration: "<duration>"
  validation_duration: "<duration>"
  service_restored_at_utc: "<timestamp>"
  fully_recovered_at_utc: "<timestamp>"
  rto_observed: "<duration>"
  rpo_observed: "<duration>"

assessment:
  result: "pass | fail | inconclusive"
  differences_from_baseline: ["<difference>"]
  limitations: ["<evidence-gap>"]
  owner: "<team-or-role>"
  reviewed_at_utc: "<timestamp>"
~~~

Non-applicable fields must explicitly state `not_applicable`; unverified fields state `unknown` or `unavailable` with rationale. Never mark `pass` before evidence exists.

## 20. Maintaining Records and Running Periodic Drills

### 20.1. When to Update Manifests?

Update records whenever:
- Database engine or patch changes.
- Backup/restore utilities change.
- Extensions, drivers, or codecs are upgraded.
- Container images or OS change.
- IaC providers/modules change.
- KMS keys/policies or certificates change.
- Backup formats or parameters change.
- Schema migrations change.
- Restore target topology/capacity changes.
- Runbooks or validation queries change.

Each change needs a new version; never retroactively edit a prior run's manifest.

### 20.2. Periodic Drills

A drill schedule should include:
- Same-version restore to verify baseline.
- Restore on an equivalent DR environment.
- Backup chain and key access checks.
- Post-upgrade version compatibility checks.
- Restores to specific recovery points.
- Data and application validation.
- RTO/RPO and resource measurements.
- Repeat run from the same artifacts.
- Verifying another operator can execute the runbook.

Drills must sufficiently represent the failure domains protected against. Restoring on a laptop or tiny environment can test format compatibility, yet does not prove production DR RTO.

### 20.3. Comparing and Improving

After each run:
- Compare toolchain manifests.
- Compare config/environment diffs.
- Compare phase timings.
- Compare resource utilization.
- Compare logical inventories and invariants.
- Log errors and manual interventions.
- Record non-reproducible conditions.
- Update runbooks and owners.
- Retain prior run evidence for traceability.

Never modify an old manifest to make two runs appear identical. Keep all differences in a comparison report.

## 21. Common Mistakes

- **Recording only database name without build:** patches/builds affect formats and recovery. Record exact versions/builds.
- **Using `latest` tags:** subsequent runs may pull different images. Pin digests.
- **Omitting the restore utility:** engine versions match while utilities are incompatible. Record versions of every tool.
- **Omitting extensions/plugins:** schema restores or queries can fail. Record versions and checksums.
- **Not saving commands/parameters:** shifting defaults alter outcomes. Save invocations and effective configurations.
- **Saving configs containing secrets:** exposes credentials. Save filtered configs and secret references/versions.
- **Not recording KMS key versions:** aliases can re-point to different keys. Save key references/versions and decrypt evidence.
- **Assuming backup checksums prove data accuracy:** checksums only prove unchanged bytes. Add logical validation and invariants.
- **Combining restore with upgrade:** makes isolating failing steps difficult. Separate baseline restore and upgrade tests.
- **Restoring onto non-equivalent targets without noting differences:** timings and compatibility cannot be compared. Save environment manifests.
- **Re-running on dirty targets:** leftover data makes runs non-reproducible. Use clean targets or verified reset procedures.
- **Skipping backup chain checks:** missing incremental/log segments rewind recovery points. Check catalogs and sequences.
- **Not saving outputs and exit codes:** unknown which phases completed. Retain redacted logs and phase statuses.
- **Relying solely on exit code 0:** restores may swallow warnings or drop business data. Run independent validation.
- **Demanding byte equality in all cases:** engines create distinct internal metadata. Compare logical state per contract.
- **Omitting external dependencies:** DR may lack access to registries, KMS, or license servers. Maintain a dependency inventory.
- **Having no manifest owner:** records quickly go stale. Assign owners and update on changes.

## 22. Reproducible Restore Verification Checklist

- [ ] Backup ID, Restore Run ID, and Evidence Bundle ID are linked.
- [ ] Source system/database identity and recovery point are recorded.
- [ ] Exact database engine version/build/edition is saved.
- [ ] Backup and restore utility versions/builds are saved.
- [ ] Extensions, plugins, drivers, codecs, and libraries have versions/checksums.
- [ ] OS, kernel, architecture, runtime, and container image digest are recorded.
- [ ] IaC repository/commit/provider locks and automation version are saved.
- [ ] Backup chain, catalog, and log range are complete.
- [ ] Backup parameters and effective defaults are recorded.
- [ ] Restore commands, arguments, working directory, and exit codes are saved.
- [ ] Config snapshot is versioned and stripped of secrets.
- [ ] Secret/KMS/certificate references and versions are recorded safely.
- [ ] Environment capacity, storage, networking, locale, and timezone are described.
- [ ] Compatibility matrix contains test outcomes or support references.
- [ ] Target identity and overwrite policy are verified.
- [ ] Checksums and decrypt tests pass prior to restore.
- [ ] Runbook includes phases, checkpoints, stop conditions, and resume policy.
- [ ] Post-restore schemas, extensions, permissions, and integrity are checked.
- [ ] Business invariants and logical inventories are reconciled.
- [ ] RTO/RPO and phase timings include timestamps/evidence.
- [ ] Repeat restore uses traceable artifacts and manifests.
- [ ] Differences across runs are recorded without overwriting older manifests.
- [ ] Evidence bundle has proper hashes, access controls, and retention.
- [ ] Manifest owner and review cadence are defined.

## 23. Conclusion Criteria

A restore is considered reproducible when:
1. Backup artifacts and full chains are identified, integrity-checked, and retrieved.
2. The toolchain is pinned accurately via versions/builds/digests.
3. Required environment, dependencies, and configurations are documented.
4. Compatibility across source, backup format, restore utility, and target is verified.
5. Required keys/identities/permissions can be provisioned via approved procedures.
6. Commands, parameters, runbooks, and execution sequences are retained.
7. Another operator can build the target and repeat the run without guesswork.
8. Post-restore data satisfies schemas, integrity, and business invariants.
9. RPO/RTO are measured from actual recovery points and timelines.
10. Variances across restore runs are explained and backed by evidence.

Classification:
- **PASS:** toolchain and environment are defined; backup chain is valid; restore is repeatable; data and invariants pass; RTO/RPO meet targets.
- **FAIL:** restore cannot complete due to artifact/toolchain/compatibility, or post-restore data is wrong, missing, duplicated, or exceeds targets.
- **INCONCLUSIVE:** missing versions, commands, environment metadata, or evidence needed to reproduce; data outcome cannot yet be verified.

A reliable backup must be accompanied by a reproducible restore workflow. When teams pin versions, document dependencies and configurations, preserve artifact manifests, retain commands alongside per-phase results, and verify data via invariants, subsequent restores can be executed under control and compared with evidence.

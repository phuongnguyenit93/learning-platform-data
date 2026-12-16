# Operating the Broker with Persistent Storage, Backup, and Recovery

## 1. Why Must Pact Broker Be Operated as a Stateful System?

Pact Broker is where consumer and provider teams share contracts, verification results, and release information. It answers critical questions before deployment:

- Which consumer version published the Pact?
- Which provider version verified that Pact?
- Did verification succeed or fail?
- Which application versions are recorded in staging or production?
- Can a candidate version be deployed to the target environment?

This data forms compatibility evidence between applications. If the Broker loses data, teams can lose Pact histories, verifications, branches, deployments, and release metadata. At that point, the `can-i-deploy` command lacks sufficient information to make reliable decisions, even if the applications remain running.

**Pact Broker is not merely a website for viewing Pact files. It is a state store serving integration and deployment decisions.** Therefore, operating the Broker requires persistent storage, verifiable backups, restore procedures, monitoring, and change control.

In the `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING` module, we practice contract testing for Java/Spring with Pact, Pact Broker, and Spring Cloud Contract—from consumer interactions to provider verification, version management, breaking-change detection, and CI/CD. This lesson focuses on data durability and Broker service recovery.

After this lesson, you will be able to:

1. Identify which data must be protected in Pact Broker.
2. Decouple the Broker application lifecycle from database and configuration lifecycles.
3. Select a backup strategy matching RPO/RTO.
4. Create logical backups and know when physical backups/PITR are required.
5. Restore the Broker into an isolated environment and verify data.
6. Plan disaster recovery, cutover, and rollback.
7. Keep secrets, database credentials, and encryption keys secure.
8. Integrate backup/restore evidence into operational workflows.

## 2. Architecture to Protect

In common production deployments, Pact Broker runs as a web application backed by a database storing state. PostgreSQL is typically suitable for production; the database and storage configuration must follow guidance for the deployed Broker version.

Conceptual architecture:

```mermaid
flowchart LR
    A[Consumer CI] --> B[Pact Broker application]
    C[Provider CI] --> B
    D[Release pipeline] --> B
    B --> E[(Persistent database)]
    B --> F[Optional external storage]
    G[Backup system] --> E
    G --> F
    G --> H[Encrypted offsite backup]
```

Components have distinct lifecycles:

| Component | Role | Protection approach |
|---|---|---|
| Pact Broker application/container | Serves API and UI | Rebuildable from pinned image/version |
| Database | Stores Pact Broker state | Persistent volume, backup, replication, and restore |
| External file/object storage if configured | Stores content/artifacts per deployment config | Backups or snapshots consistent with the database |
| Configuration | URL, database connection, auth, TLS, webhooks, and policies | Version-control non-secrets; secure backups |
| Secrets | Passwords, tokens, signing/encryption keys, certificate private keys | Secret manager and controlled recovery copies |
| DNS/TLS/network | Allows CI and users to reach the Broker | IaC, certificate renewal, and runbooks |

A container image is not long-term storage. If a container is deleted and recreated, data must remain intact via external database/storage.

### Broker data with operational value

Depending on version and configuration, the Broker database may hold:

- Pact content and Pact versions.
- Consumer/provider participants and version metadata.
- Provider verification results.
- Branches, tags, and version selection data.
- Environments, deployment, and release records.
- Webhook/configuration state managed in the Broker.
- Relationships and metadata required to render matrices, history, and compatibility.

Do not back up only Pact JSON files while ignoring the database. Loose Pact files cannot fully reconstruct the version, verification, and deployment relationships the Broker needs to make decisions.

If the deployment configures external storage outside the database, identify exactly what data lives there and back it up consistently at the same point in time as the database.

## 3. Classifying Data: Persistent, Reproducible, and Secret

Before designing backups, classify the data:

| Category | Examples | Reproducible? | Requirement |
|---|---|---|---|
| Contract/evidence | Pact content, verification results | Should not assume full reproducibility | Durable backup |
| Release state | Deployment/environment records | Partially re-enterable but error-prone for history | Backup and controlled restore |
| Application image | Pact Broker image | Pullable/rebuildable if version pinned | Record version/digest |
| Runtime config | Broker URL, database settings, TLS config | Reproducible from IaC | Version-control and secure backup |
| Secrets | DB password, API token, private key | Cannot be recovered from logs | Secret manager, escrow/rotation policy |
| Operational evidence | Backup logs, restore reports, alert history | Should not depend on Broker database | Store outside Broker |

Importantly, database backups do not replace configuration and secret backups. Conversely, saving Docker Compose or Kubernetes manifests does not protect Pact/verification data if the database volume is lost.

## 4. Designing a Persistent Database

In production, never store the database inside a filesystem layer that can be deleted with a container. Use a managed database or database service with clear persistent volumes, backup policies, and monitoring.

Illustrative Docker Compose architecture:

```yaml
services:
  pact-broker:
    image: pactfoundation/pact-broker:<pinned-version>
    environment:
      PACT_BROKER_DATABASE_URL: <injected-from-secret-manager>
      PACT_BROKER_BASE_URL: https://contracts.example.internal
    ports:
      - "9292:9292"
    depends_on:
      - broker-db

  broker-db:
    image: postgres:<pinned-major-version>
    environment:
      POSTGRES_DB: pact_broker
      POSTGRES_USER: pact_broker
      POSTGRES_PASSWORD: <injected-from-secret-manager>
    volumes:
      - broker-postgres-data:/var/lib/postgresql/data

volumes:
  broker-postgres-data:
```

This is an illustrative structure, not a production-ready deployment manifest. Image tags, environment variable names, database URL formats, and ports must match the Pact Broker version/distribution in use. Never commit real passwords into Compose files.

### Volume rules

- Use named volumes or persistent disks with lifecycles independent of containers.
- Never run volume-deletion commands when only recreating the Broker application.
- Maintain volume snapshot/backup policies.
- Monitor disk space and filesystem health.
- Define how to attach volumes when recovering to another host/cluster.
- Encrypt volumes or disks per organizational security standards.

`depends_on` only orders container startup in Compose; it does not replace health checks, database readiness, or Broker connection retry mechanisms.

### Managed database or self-operated?

| Option | Benefits | Remaining responsibilities |
|---|---|---|
| Managed PostgreSQL | May include built-in backups, patching, HA, and monitoring | Configure retention, restore tests, access control, and DR |
| Self-managed PostgreSQL | Control over topology, versions, and storage | Operations team handles backup, replication, patching, failover, and restore |
| SQLite/local DB | Simple for demos or tiny environments | Evaluate concurrency, durability, and scale before production use |

Choose based on scale, SLA, and operational capability. Never pick a demo database merely because containers start quickly.

## 5. Defining RPO and RTO Before Choosing Backups

Backup strategies must stem from acceptable data loss and downtime limits.

- **RPO (Recovery Point Objective):** maximum acceptable data loss, measured in time.
- **RTO (Recovery Time Objective):** maximum acceptable time to restore service to a usable state.

Illustrative target examples:

| Operational tier | Target RPO | Target RTO | Suggested strategy |
|---|---:|---:|---|
| Lab/dev | 24 hours | 1 day | Periodic backup, manual restore |
| Team shared | 4 hours | 4 hours | Daily backup + incremental/WAL per DB |
| Critical production | 15 minutes | 1 hour | Base backup + WAL/PITR or managed PITR, appropriate standby |

These numbers are design examples, not default SLAs for Pact Broker. Organizations must set targets based on the impact of losing verification/deployment history, cost, and operational capacity.

### RPO/RTO are not paper metrics

To verify targets are met, measure:

- Timestamp of the latest restorable backup.
- WAL/replication lag if using PITR/standby.
- Time to provision the database and Broker application.
- Time to verify Broker accessibility, data completeness, and working release gates.
- Time to switch DNS/traffic or update CI credentials.

If backups run nightly yet restoring takes two days, the system fails a four-hour RTO even though backup jobs always show green.

## 6. Choosing the Right Database Backup Type

With PostgreSQL, logical backups and physical backups/PITR are commonly combined depending on requirements:

| Mechanism | Description | Best suited for |
|---|---|---|
| Logical backup (`pg_dump`) | Exports schema/data logically | Portable backups, migrations, single-database restore |
| Global objects (`pg_dumpall --globals-only`) | Saves roles and global database objects | Restoring required users/roles/permissions |
| Physical/base backup | Copies data files via PostgreSQL mechanisms | Full instance recovery or PITR |
| WAL archiving | Continuously saves write-ahead logs | Point-in-time recovery |
| Managed snapshot/PITR | Provider manages snapshots/log backups | Reducing infrastructure work if restore-tested |

Logical backups suit an isolated Broker database. Physical backups and WAL/PITR fit low-RPO needs or full-instance recovery. Both approaches can complement each other.

### A logical backup is not copying a live database directory

Never arbitrarily copy the PostgreSQL data directory while the server runs and treat it as a valid backup. Use PostgreSQL-supported backup tools or consistent snapshots per storage/database procedures.

## 7. Creating Logical Backups with PostgreSQL

Example `pg_dump` in custom format:

```bash
pg_dump \
  --host <db-host> \
  --username <backup-user> \
  --dbname pact_broker \
  --format custom \
  --file pact-broker-2026-12-12.dump
```

Save global roles/objects separately:

```bash
pg_dumpall \
  --host <db-host> \
  --username <backup-user> \
  --globals-only \
  --file pact-broker-globals-2026-12-12.sql
```

These examples are operational guidelines, not commands to run while reading. Use credentials granted minimal backup privileges. Avoid passing passwords directly on the command line where they may appear in process lists or logs; prefer secret managers, protected `.pgpass` files, or platform credential mechanisms.

### Verifying backup files

Inspect archive contents:

```bash
pg_restore --list pact-broker-2026-12-12.dump
```

Verify:

- Command finishes successfully.
- File has reasonable size, not 0 bytes.
- Archive is readable and holds expected schema/data entries.
- Checksum is generated and saved with backup metadata.
- Backup is encrypted before transfer to external storage.

`pg_restore --list` only confirms structural readability; it does not prove restore succeeds or Broker data is complete.

### Metadata accompanying backups

Store a backup manifest containing:

- Start/end timestamps.
- Database name and PostgreSQL major version.
- Pact Broker application version.
- Source environment/cluster identifier.
- Backup type and tool version.
- Checksum and encryption key identifier (never store the key itself).
- WAL start/end positions if using physical/PITR.
- Backup job outcome and storage location.

Never put credentials, passwords, or private keys inside manifests.

## 8. Consistent Backups Across Multiple Data Stores

If all Broker state lives in PostgreSQL, a logical database backup may form the core of the backup set. However, if the deployment stores data in object storage, file volumes, or another external service, backing up components at arbitrary times can yield an inconsistent state.

Example:

1. Broker writes metadata referencing an artifact to the database.
2. The corresponding file/object is written to external storage.
3. Database backup runs after step 1 but before step 2.
4. Restored database sees the reference, yet the file is missing from backup.

Or the reverse: the storage snapshot is newer than the database backup, holding objects unknown to restored metadata.

### Principles for creating a backup set

- Enumerate every component holding persistent state.
- Map relationships between database and external storage.
- Use platform consistency-point snapshot/backup mechanisms.
- Without cross-system transactions, record timestamps and apply appropriate quiesce/maintenance windows.
- Store a manifest holding snapshot IDs and timestamps per component.
- Test restoring the entire set, not just the database alone.

Do not assume every Pact Broker deployment uses external object storage. Include it in the backup plan only if the deployment actually uses it.

### Should the Broker stop during backup?

With PostgreSQL, `pg_dump` creates a consistent snapshot per PostgreSQL semantics and typically does not require stopping the app for routine logical backups. Physical/volume snapshots must follow database and storage provider consistency procedures. External storage requires additional synchronization rules.

Do not routinely halt service unnecessarily; equally, never snapshot live raw database files outside supported procedures. Pick methods based on backup type and database/storage documentation.

## 9. Encryption, Retention, and Off-Failure-Domain Copies

Backups are useful only if accessible after an outage, yet they also hold internal data on APIs, consumers, providers, and releases. Both availability and confidentiality must be protected.

### Encryption

- Encrypt in transit from database to backup destination.
- Encrypt backups at rest using managed encryption keys.
- Restrict read/restore access by role.
- Never place keys alongside backup files such that one incident exposes both.
- Track key rotation and ability to decrypt older backups.
- Test restores using managed keys per recovery procedures.

If a key is lost, encrypted backups become unusable. If a key leaks, attackers can read backup data. Key management is therefore part of disaster recovery.

### Retention

Illustrative policy example:

| Backup type | Example retention | Purpose |
|---|---:|---|
| Daily logical backup | 14 days | Fast recovery from recent incidents |
| Weekly backup | 8 weeks | Recover from late-detected errors |
| Monthly archive | 12 months | Investigations and audit mandates |
| WAL/PITR window | 7–30 days | Recover to a point before an error |

Actual retention depends on security regulations, cost, RPO/RTO, and data lifecycle. Do not retain backups indefinitely without need; never delete the last backup meeting retention.

### 3-2-1 and failure domains

A simple design rule:

- Keep at least 3 copies of data.
- Use 2 distinct media/storage tiers where appropriate.
- Keep at least 1 copy in another failure domain or offsite.

In cloud environments, backups in a bucket sharing the same account/admin privileges as production can still be deleted via compromised credentials. Consider separate accounts/projects, immutable retention/object locks, and separated deletion rights.

### Immutable backups

For critical environments, apply retention locks or mechanisms preventing modification/deletion during the policy period. Separate backup creation rights from backup deletion rights; log audits whenever retention or access policies change.

## 10. Backing Up Configuration and Secrets Separately from the Database

Restoring a database without matching configuration/credentials can still leave the Broker unable to boot or CI unable to connect.

Configurations to preserve:

- Pact Broker image/version and deployment manifests.
- Database host/name/connection options (never plaintext passwords).
- Public/base URL used by CI and webhooks.
- TLS certificates and certificate chains.
- Authentication/authorization configurations.
- Webhook endpoints and integration settings.
- Network policies, DNS, ingress, and load balancer configs.
- External storage endpoints/buckets if applicable.

Secrets must reside in a secret manager or controlled escrow system. Backup policies must answer:

1. Who can recover secrets if the primary secret manager fails?
2. Is the secret manager reachable from the disaster recovery region?
3. How are keys/certificates expiring during DR handled?
4. When rotating DB passwords, how do deployment and restore procedures update?
5. How is CI access restored without sharing secrets over chat/logs?

Never back up secrets by committing them into the same repository as manifests. Never print environment variables holding credentials to consoles during debugging.

### URL and TLS during recovery

Restoring a Broker to another host or region may alter its hostname. Before switching CI:

- Check public/base URLs and callback/webhook URLs.
- Provision valid TLS certificates for the target hostname.
- Check DNS, ingress, and firewalls.
- Update CI secrets/configs via managed workflows.
- Confirm consumers/providers publish Pacts and verifications to the same Broker instance.

Do not shift traffic merely because the web UI loads; APIs and authentication used by pipelines must also work.

## 11. Monitoring Database and Capacity

A recent backup cannot help if the database ran out of disk or exhausted its connection pool, preventing the Broker from recording verifications.

Monitor at minimum:

| Signal | What to detect |
|---|---|
| Database availability | Can the Broker reach the database? |
| Connection count/pool saturation | Connection exhaustion or leaks? |
| Disk usage | Is the volume nearing capacity? |
| Database size/growth | Abnormal growth? |
| Query latency/locks | Slow or blocked transactions? |
| Backup age | Has the latest backup exceeded threshold? |
| Backup duration/size | Suddenly short, small, or failed backup? |
| WAL/archive lag | Is PITR within target RPO? |
| Restore test age | When was the last restore drill? |
| Broker API health | Can consumer/provider CI call APIs? |

### Essential alerts

- Backup job failed or produced no artifact.
- Latest backup older than RPO.
- WAL archiving or replication lag exceeds threshold.
- Low free disk space.
- Rising database connection failures.
- Rising Broker API 5xx or latency.
- Overdue scheduled restore test.
- Expiring certificates.

Do not alert solely when backup jobs exit non-zero. Jobs might report success while writing empty files, snapshotting the wrong volume, or creating undecryptable/unrestorable backups. Verify size, checksum, archive readability, and restore drills.

## 12. Scheduled Backups and Result Verification

A backup job should execute in sequence:

```text
1. Resolve source database/cluster and Broker version
2. Create database backup or managed snapshot
3. Capture required global objects and external storage snapshot
4. Encrypt and transfer backup to protected destination
5. Calculate checksum and write manifest
6. Verify archive/snapshot metadata
7. Emit backup success/failure metric and alert
8. Apply retention policy
```

A scheduler might invoke `pg_dump`, upload the file, and write a manifest. However, backup automation should use organization-approved operational tooling; this lesson omits a generic production script because credentials, database topology, encryption, and storage policies are environment-specific.

### Backup success criteria

Mark a backup successful only when:

- The command/snapshot finished.
- The artifact appeared at the protected destination.
- Size and checksum are recorded.
- Archive/snapshot metadata is readable.
- Encryption/retention policies applied.
- The manifest names source, version, timestamp, and backup type.
- Alerting/monitoring received job status.

A green backup job does not replace a restore test. Only restore tests prove the workflow can actually use the artifact.

## 13. Restoring the Database from a Logical Backup

Restores must run in an isolated environment first, unless handling a production outage under an approved runbook.

### Preparing the environment

1. Provision a new PostgreSQL instance or database.
2. Pick a PostgreSQL version compatible with the backup and verified restore procedure.
3. Create necessary roles/permissions.
4. Restore global objects if needed.
5. Create the target database with matching encoding/locale.
6. Verify disk capacity and filesystem permissions.
7. Keep the Broker application from receiving traffic during restore.

Example database creation:

```sql
CREATE ROLE pact_broker LOGIN;
CREATE DATABASE pact_broker OWNER pact_broker;
```

This is illustrative only. In production, provision passwords/roles through a secret manager and least-privilege principles; never create passwordless login roles in real environments.

### Restoring the archive

Restore a custom archive with `pg_restore`:

```bash
pg_restore \
  --host <target-db-host> \
  --username <restore-user> \
  --dbname pact_broker \
  --no-owner \
  --exit-on-error \
  pact-broker-2026-12-12.dump
```

Depending on how roles/owners were backed up, you may need to restore global objects or map owners/privileges accordingly. `--no-owner` does not automatically configure full application rights; configure grants/ownership post-restore per policy.

### Never overwrite production immediately

First restore into a separate database and separate Broker instance. This confirms:

- Archive validity.
- Successful schema/data restoration.
- Broker application version compatibility.
- API ability to read Pacts and verifications.
- Meaningful environment/deployment records.
- CI ability to authenticate to the recovered Broker.

Only after these checks pass should cutover be planned.

## 14. Post-Restore Data Verification

Technical database restoration success is insufficient. You must verify the Broker can use the restored data.

### Database-layer checks

- Database opens cleanly with no restore errors.
- Schema/migration state matches the Broker application version.
- Roles, ownership, and grants for the Broker user are right.
- No encoding/locale errors.
- Reasonable database size and indexes.
- No lingering abnormal transactions/connections post-restore.

### Pact Broker-layer checks

Start an isolated Broker instance with:

- The Broker application version recorded in the backup manifest.
- The newly restored database.
- Matching configuration.
- Secrets injected from the secret manager.
- Dedicated test-environment base URL/TLS.

Then verify:

1. Broker pages/APIs pass health checks.
2. Login works with an appropriate test account.
3. Pacticipants and versions lists contain expected data.
4. Representative Pact content opens cleanly.
5. Verification history is intact.
6. Branch/tag/environment/deployment records are readable.
7. Required webhooks/configurations are present or restored.
8. Consumer/provider test accounts can invoke required APIs.
9. `can-i-deploy` runs for a known version pair in the isolated environment.

Do not run `can-i-deploy` against production merely to test a restore. Use the staging/DR Broker and safe test participants or verified safe data.

### Data reconciliation

Sample valuable records:

- An older consumer/provider Pact.
- A Pact near backup time.
- A PASS provider verification.
- A historical FAIL verification.
- A branch and deployment record.

Reconcile IDs/versions/timestamps against the backup manifest or pre-backup reports. You do not need to manually inspect the whole Pact database; apply representative checks and proper audit procedures.

## 15. Point-in-Time Recovery with WAL

Logical backups typically restore to dump creation time. To recover to a moment just before an accidental deletion or bad edit, PostgreSQL can pair a base backup with WAL archives for point-in-time recovery (PITR).

Model:

```mermaid
flowchart LR
    A[Base backup at T0] --> C[Restore database files]
    B[WAL archive T0 to T2] --> C
    C --> D[Replay WAL]
    D --> E[Stop at target time T1]
    E --> F[Recovered database]
```

Where T1 lies between T0 and T2, preceding the erroneous event. PITR is viable only if:

- A valid base backup exists.
- Continuous WAL spans from base backup to target time.
- Archives are stored safely with no missing segments.
- Recovery config matches the PostgreSQL version.
- Operations staff know how to determine target time/LSN.

### PITR is not an undo button

Picking the wrong target time can restore after deletion occurred or before critical transactions committed. Correlate timestamps across audit logs, CI events, database logs, and operators to pick the timestamp.

### When to use PITR instead of logical restore?

| Scenario | Suitable recovery approach |
|---|---|
| Simply restoring a dump to a test environment | Logical backup |
| Loss of entire database instance | Base/physical backup and WAL or managed restore |
| Accidental deletion of recent Pacticipant/deployment metadata | PITR to before deletion, then inspect data |
| Need database clone for audit | Supported snapshot/backup restored in isolation |
| Need schema/version upgrade | Backup then migrate per upgrade procedure; do not treat PITR as migration |

If only part of the data was deleted, PITR typically rolls back the entire database to one timestamp; valid transactions after that moment could also be lost. You may need to restore to a secondary database and extract/reconcile records under controlled procedures rather than immediately replacing production.

## 16. Disaster Recovery Procedure

A DR runbook must specify who decides failover, where to fetch backups, how to stand up the Broker, and how to switch CI traffic.

General workflow:

```text
1. Declare incident and identify failure domain
2. Freeze destructive changes and record incident timeline
3. Select last known-good backup / PITR target
4. Provision database and Broker in recovery environment
5. Restore database and any required external storage
6. Restore configuration and retrieve secrets
7. Start Broker with compatible application version
8. Validate data, API, auth and representative can-i-deploy
9. Switch DNS/ingress/CI configuration
10. Monitor publish, verification and release-gate traffic
11. Reconcile deployment/environment records
12. Keep original source isolated until recovery is accepted
```

### Before cutover

- Ensure backup set and encryption keys are available.
- Confirm database restore succeeded.
- Confirm Broker version/configuration.
- Confirm TLS certificates and DNS.
- Verify CI users/roles and credentials.
- Run a Pact publish/verification smoke test in the DR environment using test participants.
- Confirm two independent Broker instances are not concurrently receiving pipeline writes.

### After cutover

- Monitor Pact publishing and verification results.
- Watch for `can-i-deploy` failures/Unknowns.
- Verify deployment records match actual environments.
- Check webhook delivery and integration endpoints.
- Record actual recovery time against RTO.
- Plan returning backup jobs and monitoring to normal operations.

Never leave write traffic open concurrently on both the old and recovered Brokers without designed synchronization/HA. Two independent databases will diverge Pact and verification histories.

## 17. Cutover, Rollback, and Data Generated During Downtime

During Broker outages, consumer/provider CI may:

- Fail to publish Pacts.
- Fail to publish verifications.
- Fail to run `can-i-deploy`.
- Still build/test locally while lacking release evidence.

Do not automatically bypass compatibility gates just because the Broker is unavailable. Organizations need a dedicated emergency release policy with approvals, audits, and scope limits; never turn infrastructure errors into a default PASS.

### Handling data generated during Broker outages

If CI still produces Pact/test reports while the Broker is offline:

1. Store Pact artifacts and build metadata securely in the CI artifact store.
2. Save provider verification reports and provider versions.
3. Do not mock deployment records in an unrecovered Broker.
4. Once the Broker operates again, republish using immutable versions.
5. Verify Pact content and verifications link correctly.
6. Re-run `can-i-deploy` before the next release.

Never reuse an application version for different content. If pipelines generated multiple Pact contents for the same version during an outage, resolve per version immutability policies before publishing.

### Rolling back the Broker application

If an incident stems from a Broker application upgrade:

- Keep a pre-migration database backup/snapshot.
- Determine whether migrations altered schema or data.
- Roll back the application image only if the old version is compatible with the current database schema.
- If migrations are not backward-compatible, restore the database snapshot or follow a supported downgrade procedure.
- Never run an older Broker version on a newer database by assumption.

## 18. Controlled Pact Broker and Database Upgrades

Upgrading the Broker application may involve database migrations. Before upgrading:

1. Read release notes and compatibility requirements for the target Broker version.
2. Check supported PostgreSQL versions.
3. Back up the database and configuration.
4. Validate backups via restore tests.
5. Test migrations on a production-like clone.
6. Measure migration duration and downtime.
7. Prepare a rollback/restore plan.
8. Perform the upgrade within a maintenance window if needed.
9. Check APIs, Pact content, verifications, and `can-i-deploy` post-upgrade.

### Why test restores before upgrading?

Untested backups may lack roles, use wrong encodings, miss external storage, or fail decryption. Discovering issues after production migrations already altered schemas makes recovery far harder.

### Separate database and Broker application upgrades

Do not upgrade the database major version, Broker application, and operating system simultaneously without strong reason and explicit testing plans. Changing one layer at a time isolates root causes when errors occur.

## 19. Security and Operational Permissions

Pact Broker can store contracts containing URLs, field names, sample payloads, and internal integration details. Backups can be just as sensitive as production databases.

Principles:

- Use dedicated service accounts for backup/restore.
- Apply least privilege across read, write, publish, administer, and delete.
- Separate backup creation rights from backup deletion rights.
- Protect secret managers and encryption keys.
- Encrypt database/backup storage transit as appropriate.
- Audit restores, deployment recordings, data deletions, and retention changes.
- Never put sensitive Pact payloads into logs or backup manifests.
- Establish break-glass access grants and post-incident revocation.

### Restores can re-expose deleted data

Database backups may hold Pacts or metadata deleted from the current Broker. When restoring into a new environment, old data can reappear. Therefore:

- Restrict access to the DR Broker.
- Never open public access just to run checks.
- Apply the same data retention/authorization policies.
- Post-restore, verify which data is permitted to return to production.
- If policy mandated data deletion, determine how to reapply deletions post-recovery.

## 20. Restore Drills: Scheduled Recovery Testing

A restore drill is a controlled practice recovery from a real backup into an isolated environment. It validates procedures, access permissions, keys, and runbook documentation together.

Suggested schedule:

| Environment | Illustrative frequency |
|---|---|
| Lab/dev | After backup procedure changes |
| Shared team Broker | Quarterly |
| Critical production | Monthly or per RTO/audit requirements |

Actual cadence depends on policy and risk. Consider running an early drill after any change to PostgreSQL, Broker images, secret managers, storage providers, or encryption keys.

### Drill scenario

1. Select a recent backup set.
2. Verify checksum and decrypt with valid keys.
3. Provision an isolated database.
4. Restore the database and external storage if applicable.
5. Stand up the matching Broker version/config.
6. Verify participants, Pacts, verifications, environments, and deployment records.
7. Run API smoke tests and safe `can-i-deploy` tests.
8. Measure RTO and determine actual recovery point/RPO.
9. Record errors, owners, and timings.
10. Tear down the drill environment securely after saving the report.

### What to record in the report

- Backup identifier and timestamp.
- Broker/PostgreSQL versions.
- Restore target and environment.
- Checksum/decryption outcomes.
- Start/end timestamps per step.
- Data checks performed.
- API/auth/`can-i-deploy` results.
- Measured RPO/RTO.
- Blockers and action items.

A restore drill is not Content QA of contracts; it verifies the ability to recover data and operational services.

## 21. High Availability Does Not Replace Backups

Replication and high availability (HA) reduce downtime when nodes/databases fail. However, replication typically copies accidental deletions, bad writes, or logical corruption straight to replicas.

| Mechanism | Handles | Does not replace |
|---|---|---|
| Database standby/replication | Failover when primary host fails | Independent historical backups |
| Multi-zone database | Reduces single-zone outage risk | Offsite backups and PITR |
| Snapshot | Restores state at snapshot timestamp | Continuous WAL if point-in-time needed |
| Logical backup | Restores logical data | Instant HA/failover |
| WAL/PITR | Recovers to prior timestamp before error | Broker/config/network provisioning workflows |

Production designs generally need both HA and backup/restore. Never delete old backups merely because the database has a replica.

## 22. Quick Runbook for Common Incidents

| Incident | Symptom | First action |
|---|---|---|
| Broker container lost | UI/API unreachable, DB healthy | Rebuild application from pinned image, keep persistent database intact |
| Database volume lost | Broker cannot connect or DB fails to start | Stop writes, identify latest backup/snapshot, restore to new instance |
| Database corruption | Query errors, unreadable data | Isolate primary, choose PITR/backup before error time |
| Accidental metadata deletion | Pacticipant/record missing | Identify timestamp and scope; consider PITR to secondary instance for extraction |
| Encryption key lost | Backups exist but cannot decrypt | Activate key recovery/escrow; never delete or overwrite backups |
| Broker URL/DNS failure | CI cannot publish or verify | Inspect DNS/TLS/ingress and endpoints; no DB restore needed if DB healthy |
| DB credentials wrong/expired | Connection/auth failures | Recover/rotate secret and safely update deployment |
| Disk full | Write failures, rising latency | Halt unnecessary load, expand disk/free space per retention policy, verify DB |
| Backup job missed | Backup age exceeds RPO | Fix scheduler/permissions/storage and take fresh backup |
| Restore failed | Archive/roles/schema mismatch | Try another backup or adjust restore mappings in isolated environment |

### Priority rules during an incident

1. Preserve intact data; avoid destructive commands.
2. Identify failure domain and start time.
3. Choose recovery point per RPO and integrity.
4. Restore into an isolated environment.
5. Verify Broker and evidence.
6. Shift traffic under control.
7. Update deployment/configuration metadata and write an incident report.

Never run volume-deletion, database-reset, or experimental migration commands on primary before confirming a recovery point.

## 23. Maintaining Contract Workflows During Broker Outages

Broker downtime affects contract sharing and release evidence, yet not all development work must halt. Distinguish internal builds/tests from deployment decisions.

While the Broker is unreachable:

- Consumers can still run local tests and store Pact artifacts in CI.
- Providers can still run unit/integration tests.
- Provider verification can produce local reports if Pact artifacts are available, though no Broker record exists until publication succeeds.
- Release gates must remain undetermined if unable to query the Broker, unless an approved emergency policy applies.
- Never mark `can-i-deploy` as PASS by skipping the step or hard-coding exit codes.

After the Broker recovers:

1. Publish pending Pact artifacts with accurate consumer versions.
2. Publish provider verification results with accurate provider versions.
3. Confirm no version was reused with differing content.
4. Synchronize environment/deployment records with actual systems.
5. Re-run `can-i-deploy` before the next release.

If an application underwent emergency deployment during Broker downtime, log an exception/audit and verify compatibility as soon as the Broker returns. Never fabricate deployment records to conceal a skipped release gate.

## 24. Practical Lab: Backing Up and Restoring a Lab Broker

The goal is proving Pact/verification data remains usable after rebuilding the Broker application and restoring its database.

### Setup

1. Use an isolated lab Pact Broker, never production.
2. Configure PostgreSQL with a persistent volume.
3. Publish at least one Pact from a sample consumer.
4. Run provider verification and confirm a result exists.
5. Record sample Pacticipant/version, branch, and deployment metadata.
6. Save the Broker image version, database version, and config needed to rebuild.

### Backup

1. Create a logical database backup using appropriate PostgreSQL tools.
2. Save global objects/roles if needed.
3. Encrypt and move the backup to separate storage.
4. Generate checksum and manifest.
5. Verify archive readability.
6. Record backup timestamp and Broker/database versions.

### Recovery

1. Provision a new PostgreSQL instance in an isolated network.
2. Restore roles/database and the logical backup.
3. Stand up the Broker application using the matching image version.
4. Inject credentials from the secret manager.
5. Use a dedicated hostname/TLS for the DR lab.
6. Boot the Broker and check health/API.
7. Open the Pact published prior to backup.
8. Inspect the provider verification result.
9. Inspect branch/environment/deployment metadata.
10. Run `can-i-deploy` with test participant/version in the isolated environment.
11. Record restore duration and outcome.

### Failure simulation and recovery

Once the backup is verified:

- Delete the Broker application container and recreate it from the pinned image; confirm database data persists.
- In a separate lab environment, restore the backup into another database and compare representative data.
- If PITR is available, test recovering to before a metadata change created in the lab.
- Practice recovering configs/secrets per DR procedures.

Never delete the persistent volume of the sole environment holding lab data before having a restore-verified backup.

### Recording matrix

| Check | Result to record |
|---|---|
| Backup archive | Pass/fail, size, checksum |
| Database restore | Pass/fail, duration |
| Broker startup | Health/API response |
| Pact content | Sample participant/version and interaction readable |
| Verification history | PASS/FAIL records still present |
| Deployment metadata | Correct environment/version |
| `can-i-deploy` | Result for known version pair |
| Actual RPO | Latest recoverable data timestamp |
| Actual RTO | Total elapsed time until Broker is ready |

Never record PASS simply because the container started without verifying data and APIs.

## 25. Operational Checklist

### Persistence

- [ ] Broker application does not store data solely inside the container filesystem.
- [ ] Database/storage has an independent persistent lifecycle.
- [ ] All external storage components (if any) are identified.
- [ ] Broker image and PostgreSQL versions are pinned.
- [ ] Volume, disk, and database capacity are monitored.

### Backup

- [ ] RPO/RTO targets are approved.
- [ ] Logical backup or physical/PITR aligns with targets.
- [ ] Global roles/permissions are protected.
- [ ] Backup set is consistent with external storage if applicable.
- [ ] Backups are encrypted with checksums and manifests.
- [ ] Offsite/immutable copies and retention policies exist.
- [ ] Backup jobs alert on failure or missed schedules.

### Restore and DR

- [ ] Restores tested in an isolated environment.
- [ ] Compatible Broker version/configuration available for database backups.
- [ ] Recovery workflows exist for secrets/encryption keys.
- [ ] Pact content and verification history verified.
- [ ] Branch, environment, and deployment records checked.
- [ ] Runbooks exist for cutover, rollback, and downtime handling.
- [ ] Actual RPO/RTO measured and reported.

### Governance

- [ ] Backup/restore have clear owners and permissions.
- [ ] Restores, retention changes, and deletions are audited.
- [ ] Broker URL/TLS/credentials are protected.
- [ ] CI never bypasses `can-i-deploy` when the Broker is unavailable.
- [ ] Deployed artifacts/versions match verified builds.
- [ ] Post-DR, deployment records reconcile with reality.

## 26. Self-Assessment Questions

1. Why does the Pact Broker database matter more than the container filesystem?
2. Which lost data can leave `can-i-deploy` lacking evidence?
3. How do logical backups differ from physical backups/PITR?
4. Why must database and external storage backups be consistent?
5. Which data measures RPO and RTO?
6. Why does replication not replace backups?
7. After restoring the database, which Broker data must be checked?
8. Why should deployments not be recorded before rollout succeeds?
9. During Broker downtime, why must unavailable `can-i-deploy` never count as PASS?
10. How do you prove a deployed artifact is the artifact verified by provider verification?

**Key takeaway:** Pact Broker durability depends on its database/storage, configuration, secrets, and rehearsed recovery capabilities. Backups are trustworthy only when checksummed, stored outside the failure domain, and successfully restore-tested. After recovery, verify Pacts, verifications, versions, environments, and `can-i-deploy` before returning the Broker to service as a release decision source.

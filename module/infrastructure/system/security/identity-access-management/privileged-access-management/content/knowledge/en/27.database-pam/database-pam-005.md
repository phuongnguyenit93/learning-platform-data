# Backup administrator

## 1. Why is backup administration a privileged role?

A backup administrator is a human or automated identity that operates backup workflows, manages copies, and supports database recovery according to assigned responsibilities.

This role name does not correspond to a technical role with identical privileges across every database management system. Some systems separate privileges to create backups, read backup files, restore, change retention, and use keys; other products bundle many capabilities into a single broad administrative account.

In Database PAM, backup privileges must be examined along two dimensions:

- **Data confidentiality:** copies can contain sensitive data, structure, configuration, or other information requiring protection.
- **Recoverability:** changing backup schedules, deleting copies, breaking log chains, or disabling keys can prevent the organization from recovering during an incident.

An account not permitted to directly query business tables can still have a path to access data if it can simultaneously obtain a copy, use the necessary keys, and restore to a location it controls. This is an analysis of combined capabilities, not an assertion that every backup privilege automatically grants plaintext read access.

Therefore, "just a backup account" is not a reason to skip inventory, least privilege, monitoring, and privilege revocation.

### Learning objectives

After this lesson, you can:

1. Distinguish privileges to create backups from privileges to retrieve copies, decrypt, restore, and delete.
2. Separate privileges among humans, agents, storage, and key systems.
3. Design scoped and time-bound access for backup and restore tasks.
4. Collect evidence regarding integrity and recoverability.
5. Assess resulting privileges and risks when terminating a privileged session.

## 2. Privilege map from database to restored copy

A high-level flow:

```mermaid
flowchart LR
    D["Source database"] --> A["Backup agent or service"]
    A --> S["Backup repository"]
    K["Key system"] --> A
    S --> R["Recovery environment"]
    K --> R
    R --> V["Data and service verification"]
    A --> L["Audit and catalog"]
    S --> L
    R --> L
```

The diagram depicts the administrative domains to evaluate. Not every product transfers data or uses keys following this exact architecture.

### 2.1. Privileges at the source database

Depending on the backup mechanism, the principal may need privileges to perform backup operations, read data, use the replication protocol, or call managed service APIs.

Determine whether the scope is one database, a group of objects, or the entire instance or cluster. Do not infer from a job name that only one application's data is being backed up.

### 2.2. Privileges of the executing process

The database login account and the operating system account running the engine or agent may differ.

An operation with sufficient SQL privileges can still fail because the executing process cannot write to the target path. Conversely, OS privileges able to read the entire data directory can create an access path outside the SQL privileges being reviewed.

### 2.3. Privileges at the backup repository

Separate the capabilities:

- Creating new objects.
- Listing catalog or metadata.
- Reading and downloading copies.
- Overwriting or creating new versions.
- Deleting copies.
- Changing retention, lifecycle, or protection locks.
- Sharing or replicating to another domain.

"Has backup write privilege" must be mapped to specific permissions. Some tools need additional permissions to verify, finalize, or clean up incomplete transfers; grant only what is needed rather than expanding into full repository administration.

### 2.4. Privileges with keys

Distinguish using a key for legitimate operations from key administration privileges.

Depending on architecture, a job may need to encrypt, decrypt, unwrap, or rely on a service-executed mechanism. Do not assume everyone running backups needs to export or administer key material.

### 2.5. Privileges in the recovery environment

Restore may require creating databases, managing files, using keys, or configuring services. Those privileges should not automatically accompany accounts running scheduled backups.

A restore environment with access to real data is also an environment containing sensitive data, even if it does not serve production users.

## 3. Inventorying by task and backup method

### 3.1. Information needed

| Information group | Questions to answer |
|---|---|
| Source | Which database or instance, which environment? |
| Method | Logical export, physical backup, snapshot, or managed service? |
| Data scope | Does it include configuration, accounts, or unexpected data? |
| Principal | Who requests, which agent runs, which identity is effective? |
| Storage location | Which repository, path, or recovery point? |
| Encryption | Which mechanism, which key or certificate reference? |
| Dependencies | Are base backups, logs, or metadata required alongside? |
| Lifecycle | Who sets retention, who can delete, who holds exception privileges? |
| Recovery | Which targets are permitted, what privileges and resources are needed? |
| Evidence | Where are catalog, audit, and restore test results? |

Do not store passwords or key contents in the inventory table.

### 3.2. Logical and physical do not have the same scope

Logical backups typically represent data and structure at the logical object level. Physical backups involve data files or blocks and the engine's recovery mechanism.

Understand the capabilities and limitations of the tool in use, including which objects are included, which are excluded, and how a consistent state is reconstructed.

Do not treat an export file of one database as a complete copy of every recovery component of the entire system.

### 3.3. Snapshots do not automatically prove application consistency

A snapshot must be evaluated according to its coordination mechanism with the database, transaction logs, and storage.

Determine the guaranteed consistency level, dependencies that must be restored together, and the procedure the engine uses when reopening data.

Do not merely see a snapshot complete and conclude all recovery objectives are met.

### 3.4. Replication does not automatically replace backups

A synchronous or asynchronous replica can receive erroneous changes, deletions, or effects of logical incidents.

A system with replicas still needs the ability to return to a state prior to an event and to protect independent recovery points.

Copies must be analyzed by failure domain and administrative domain, not merely by counting running instances.

## 4. Mapping privileges on real database management systems

### 4.1. PostgreSQL base backup

PostgreSQL documentation states that pg_basebackup uses the replication protocol and requires an identity with REPLICATION or superuser privilege, along with appropriate connection conditions.

The tool takes a base backup at the database cluster scope, rather than selecting a single table or database like a logical export. Therefore, the principal's scope and received data must be assessed according to this mechanism. [PostgreSQL — pg_basebackup](https://www.postgresql.org/docs/18/app-pgbasebackup.html).

Do not grant superuser simply because it is a technical option that makes the tool run. Evaluate minimum privileges for the actual version and deployment.

### 4.2. SQL Server backup

SQL Server provides BACKUP DATABASE, BACKUP LOG permissions, and roles granted corresponding permissions by default, including db_backupoperator at the database level.

SQL permissions and target file access permissions are two separate layers; the executing service account also needs permissions on the appropriate backup device or directory. [Microsoft Learn — BACKUP permissions](https://learn.microsoft.com/en-us/sql/t-sql/statements/backup-transact-sql?view=sql-server-ver17).

A backup role must not be interpreted as permission to restore any database to any target. Reconcile the conditions and permissions of RESTORE separately. [Microsoft Learn — RESTORE](https://learn.microsoft.com/en-us/sql/t-sql/statements/restore-statements-transact-sql?view=sql-server-ver17).

### 4.3. Cloud-managed databases

With managed services, snapshot or restore operations can be controlled via cloud IAM rather than an SQL command from an operator.

Separately inventory service administrative identities, permissions to read or copy recovery points, permissions to use keys, and permissions to create target instances.

Do not conclude that someone without a database login has no path to access data via snapshots or restores.

### 4.4. Do not use a universal grant template

Even under the name backup administrator, permissions, scope, and behavior vary by engine, version, tool, and service.

Internal role templates must be mapped and verified on the target system. Do not copy a privilege set from one database management system to another.

## 5. Division of responsibilities and separation of duties

An illustrative assignment model:

| Function | Primary privileges to consider | Privileges not included by default |
|---|---|---|
| Monitor backups | View permitted status and metadata | Download data, decrypt, delete |
| Run scheduled backups | Read source or invoke backup mechanism, write to approved target | Arbitrary restore, alter retention |
| Manage schedules and policies | Modify plans per approval | Self-export data or disable keys |
| Execute restores | Read selected copy, use key via flow, write to approved target | Restore to any account or network |
| Administer storage | Manage repository infrastructure per scope | Self-decrypt or alter data protection requirements |
| Administer keys | Manage key lifecycle and policies | Self-fetch copies to read data |
| Verify recovery | Validate results and metrics | Retain real data copies indefinitely |
| Approve deletions | Authorize eligible objects only | Delete entire repository or edit audit |

This is a responsibility model, not a permission set directly applicable to a product.

### 5.1. Separate requester and approver

Tasks such as restoring sensitive data to a new environment, altering retention, or deleting critical recovery points may require independent approval.

Approvals must bind to the exact source, copy, target, and purpose. A "backup check" ticket does not authorize restoring production to a personal machine.

### 5.2. Check upstream administrative privileges

Separating roles only matters when one person cannot easily self-grant both sides via another administrative path.

Check who can modify:

- Groups with backup or restore privileges.
- Storage repository policies.
- Key usage and administration permissions.
- PAM broker configuration.
- Backup execution pipelines.
- Approver lists.
- Audit paths.

### 5.3. Humans and agents should have separate identities

Scheduled backup jobs should not depend on an employee's personal credential.

Using an appropriate workload identity establishes owner, lifecycle, run schedule, and privilege scope. Operators manage jobs with authenticated personal identities, while agents execute with separate controlled identities.

Do not use one shared administrative service account to back up all applications if responsibilities and data domains can reasonably be separated.

## 6. Backups are a data asset

### 6.1. Classify by actual contents

A copy may contain:

- Customer and transaction data.
- Schema, stored procedures, or database functions.
- Account or privilege information, depending on method.
- System configuration and metadata.
- Data deleted from the source after the backup timestamp.
- Sensitive values stored by the application in the database.

Do not lower protection merely because files are compressed, renamed, or inconvenient to open with standard tools.

### 6.2. Source authorization does not automatically hold on every target

A restored copy may carry part of the database's privilege configuration, but the target environment also has its own administrators, cloud policies, network, and credentials.

If whoever controls the target can administer the restored data, you cannot assume query restrictions on source accounts will continue protecting data the same way.

Evaluate privileges at the target as a separate system.

### 6.3. Masking and test data

If the purpose is only functional testing, check whether synthetic data or an appropriately sanitized copy can be used.

When real data must be restored to perform masking, the pre-masking phase still contains sensitive data. Isolate and restrict access before data becomes accessible.

Do not treat "will mask later" as a reason to broaden privileges right at restore time.

### 6.4. Sharing, copying, and download links

The ability to copy backups to another repository or generate download links can expand data access scope.

This privilege must be controlled separately from backup creation. Do not place active links or repository access credentials into shared tickets and logs.

## 7. Encryption and key lifecycle

### 7.1. Encryption must go hand in hand with authorization

If a single principal can both download backups and freely use any key to decrypt at an arbitrary target, encryption does not establish the intended separation boundary.

Define who can use keys, for which tasks, and with which resource types or conditions supported by the platform.

Do not grant private key export permissions when the task only requires a service performing a controlled operation.

### 7.2. Key dependencies must also be recoverable

SQL Server notes that encrypted backups require the associated certificate or asymmetric key to be available on the restore instance; losing that dependency can render the copy unusable. The documentation also distinguishes backup encryption from TDE dependencies. [Microsoft Learn — Backup encryption](https://learn.microsoft.com/en-us/sql/relational-databases/backup-restore/backup-encryption?view=sql-server-ver17).

Therefore, recovery plans must verify the path to obtain or use the right key, not merely check that the backup file exists.

### 7.3. Rotation must not break opening older copies

Older copies may still depend on a previous key version or certificate.

When rotating, understand whether the mechanism natively supports reading older data, which key versions must be retained, and when dependencies can end.

Do not delete old keys simply because the database uses a new key. Reconcile against existing copies, retention periods, and recovery verification results.

### 7.4. Keys and copies should not share a single point of failure

Analyze scenarios involving loss of a region, account, management host, vault, or identity provider.

Keeping backup files elsewhere while every means to open them resides inside the lost component can prevent recovery.

Separating protection domains must be paired with controlled emergency access, ownership, and drills; it does not mean copying keys widely.

## 8. Protecting retention and copies against destructive actions

### 8.1. Deleting source data is not the only risk

Someone with backup administrative privileges can destroy recoverability by:

- Stopping schedules or removing sources from the plan.
- Redirecting copies to an unprotected destination.
- Shortening retention.
- Deleting base backups or dependent log segments.
- Losing catalogs or recovery information.
- Disabling keys.
- Filling storage or inducing errors so new jobs fail to complete.

Monitor both configuration and outcomes, not just file deletion events.

### 8.2. Immutability has a specific scope

A mechanism preventing modification or deletion of recovery points during a period does not automatically guarantee:

- New backups continue to be created.
- Backup contents are not corrupted prior to storage.
- The recovery chain is complete.
- Keys remain usable.
- Copies are not downloaded or shared.
- The application recovers properly.
- Every administrative domain is restricted identically.

Read precisely which object is protected and which administrative privileges can alter those conditions.

### 8.3. Example of service lock modes

AWS Backup Vault Lock distinguishes Governance mode and Compliance mode. Governance mode can be removed by someone with sufficient permissions; Compliance mode after a grace period imposes constraints that cannot be altered or removed while recovery points exist under service conditions.

This shows you cannot simply write "lock enabled" and assume all modes provide the same protection. [AWS — Backup Vault Lock](https://docs.aws.amazon.com/aws-backup/latest/devguide/vault-lock.html).

When designing, evaluate scope, effective timing, and retention before applying. This lesson does not require performing live lock modifications.

### 8.4. Deletion must account for dependencies

An artifact that is no longer the latest copy may still be required for a recovery chain.

Deletion workflows must check recovery sets, dependencies, retention, and owner-defined hold requirements. Do not rely solely on file age or directory names.

Cleanup is not an exception permitting broad deletions outside approved scope.

## 9. Designing a controlled backup job

### 9.1. Inputs must bind the right source and target

```yaml
backup_job_reference: BACKUP-JOB-DEMO-417

source:
  environment: production
  database_reference: orders-db-demo
  instance_reference: instance-demo-a

execution:
  workload_identity_reference: backup-writer-orders-demo
  approved_plan_reference: BACKUP-PLAN-DEMO-06
  tool_configuration_reference: TOOL-CONFIG-DEMO-18

destination:
  repository_reference: protected-backup-repository-demo
  artifact_namespace_reference: orders-production-demo

protection:
  encryption_profile_reference: ENCRYPTION-PROFILE-DEMO-03
  retention_policy_reference: RETENTION-POLICY-DEMO-08

verification:
  integrity_check_required: true
  recovery_set_check_required: true
  restore_test_schedule_reference: RESTORE-TEST-PLAN-DEMO

ownership:
  service_owner_reference: orders-platform
  backup_owner_reference: database-recovery-team
```

This is illustrative governance data. The names in the schema are not real engine or cloud permissions.

### 9.2. Job-running principal receives only needed privileges

Map the job to privileges at the database, agent, storage, and keys.

If the tool needs to list metadata or read partially for verification, grant the exact verified scope. Do not label a configuration "write-only" if it actually carries read-data and arbitrary-delete permissions.

Paths, endpoints, and key selections must be constrained. Do not let someone only permitted to trigger a job redirect the target to a personal store via an unchecked parameter.

### 9.3. Per-run credential management

Short-lived credentials or vault-retrieved secrets can be used per system capabilities.

Determine:

- Which identity is permitted to receive the credential.
- Which privileges and targets the credential holds.
- Whether duration fits the task.
- Whether re-issuance is possible while the job runs.
- When a grant is revoked, how running jobs and existing connections are handled.
- Whether copies of credentials exist in caches, environment variables, or logs.

Changing a password or lease expiration does not prove all open database connections are closed. Verify engine and tool behavior.

### 9.4. Separate transfer completion from backup completion

A large artifact does not prove completeness or consistency.

Workflows need clear states such as creating, transfer complete, integrity checked, recovery set complete, and ready per corresponding verification level.

Incomplete artifacts must not enter the catalog as confirmed recovery points.

### 9.5. Retries must avoid overwriting valid copies

When a job times out or loses connection, reconcile existing jobs and artifacts before re-running.

Use identification and deduplication mechanisms suited to the tool. Do not assume the same job name treats every invocation as one execution.

Cleaning up incomplete parts must preserve ownership and dependencies, without deleting other copies just to tidy a directory.

## 10. Metadata and recovery catalog

A catalog entry might look like:

```yaml
backup_reference: BACKUP-DEMO-417

source:
  database_reference: orders-db-demo
  source_identity_reference: SOURCE-ID-DEMO-18
  engine_profile_reference: ENGINE-PROFILE-DEMO

artifact:
  repository_reference: protected-backup-repository-demo
  object_reference: object-demo-417
  object_version_reference: version-demo-02
  integrity_record_reference: INTEGRITY-DEMO-71

recovery:
  backup_method_reference: approved-method-demo
  consistency_record_reference: CONSISTENCY-DEMO-04
  base_backup_reference: BASE-DEMO-390
  log_set_reference: LOG-SET-DEMO-52
  coverage_record_reference: COVERAGE-DEMO-21

cryptography:
  key_reference: protected-key-reference-demo
  recovery_dependency_record: KEY-RECOVERY-DEMO-05

status:
  transfer: complete
  integrity_check: passed
  recovery_set_check: passed
  last_restore_test_reference: RESTORE-TEST-DEMO-102
```

The catalog does not contain key material, tokens, or business data.

### 10.1. Copy identifiers must be stable

A filename like "latest.bak" or a mutable path is insufficient to pinpoint the exact verified copy.

Retain recovery point IDs, object versions, or equivalent mechanisms. During restore testing, know the exact artifact used.

### 10.2. Checksums do not automatically prove all properties

Checksums help detect changes compared to a trusted reference value.

If the same person can alter both the data and the checksum in the catalog, matching does not prove origin or absence of unauthorized tampering. Protect metadata and appropriate origin authentication mechanisms.

A valid checksum also does not prove business data correctness, a complete log chain, or that the application can recover.

### 10.3. Backups must be findable

A file that exists yet cannot be located, lacks known keys, lacks recovery order, or lacks compatible version details may be unusable in time during an incident.

Catalogs and runbooks must also be protected, backed up, and tested for accessibility under recovery conditions.

## 11. RPO, RTO, and recovery sets

### 11.1. RPO is the target for tolerable data loss

Recovery Point Objective defines acceptable data loss measured in time.

When evaluating, know the newest point of data actually recoverable, not merely when the last job turned green.

Hypothetical example:

- Incident at 12:00.
- Nearest usable recovery point corresponds to 11:40.
- RPO target is 15 minutes.

Data loss interval by these timestamps is 20 minutes, missing the target, even if a job happened to finish at 11:55.

### 11.2. RTO is the service recovery target

Recovery Time Objective relates to the time to bring required services back per defined criteria.

Do not measure only how long a restore command runs. Time can include obtaining privileges, provisioning target, locating backup, retrieving keys, transferring data, replay, verification, and bringing service live.

Start and end markers must be defined consistently with business requirements. Do not exclude time waiting for approvals or key retrieval and then report meeting the target for the entire service.

### 11.3. Having the latest file does not guarantee a recovery chain

A recovery method may need a base backup plus dependent copies or continuous logs.

For example, PostgreSQL continuous archiving uses a base backup and matching WAL; a logical dump cannot substitute for a filesystem-level backup in that exact WAL replay mechanism. [PostgreSQL — Continuous Archiving and PITR](https://www.postgresql.org/docs/18/continuous-archiving.html).

Do not mix different methods assuming every file labeled backup is interchangeable.

### 11.4. Multiple consistent systems may be needed

A service can depend on multiple databases, queues, object storage, or identity systems.

Restoring one database to a point in time does not guarantee the whole business workflow is consistent with remaining components.

Backup administrators must coordinate with application owners to define recovery criteria, rather than merely checking that the engine opens the data.

## 12. Restore testing is a separate privileged task

### 12.1. Prepare the target before opening data

Test environments must be prepared beforehand:

- Correct approved account, network, and location.
- Restricted access privileges.
- Sufficient capability to use keys.
- No automatic connection to production.
- No automatic sending of emails, payments, or external service calls from restored configs.
- Logging and plan to retain or delete data after testing.

Do not wait until restore finishes to isolate networking, because certain behaviors or jobs may start as soon as the environment opens.

### 12.2. Verify trusted backup sources

Artifacts can contain more than pure data. With logical dumps, the restore process can also execute SQL and objects defined by the source.

PostgreSQL warns that restoring a dump can execute code chosen by a superuser at the source; partial restore does not eliminate this risk. Therefore, verify trustworthiness and use an appropriate recovery environment. [PostgreSQL — pg_dump](https://www.postgresql.org/docs/18/app-pgdump.html).

Do not restore an artifact of unknown provenance into an environment with unnecessary privileged credentials or connections.

### 12.3. Verification levels

| Level | Question |
|---|---|
| Existence | Do the right artifact and version exist? |
| Accessibility | Can it be read by a permitted principal? |
| Integrity | Do contents match reference values and expected format? |
| Dependencies | Are base, logs, keys, and metadata all present? |
| Engine | Can the database be recovered and opened per procedure? |
| Data | Do controlled content checks pass? |
| Service | Do representative workflows function? |
| Timing | Does it meet defined targets? |
| Closure | Have test privileges and test data been properly handled? |

### 12.4. Verify tools do not replace all restore tests

PostgreSQL explicitly notes that pg_verifybackup does not perform all checks that a running server performs; test restores and verification that the database functions properly remain necessary. [PostgreSQL — pg_verifybackup](https://www.postgresql.org/docs/18/app-pgverifybackup.html).

Similarly, read the limitations of each verification tool on the system in use. Do not turn a file verification result into a conclusion that the entire service recovers successfully.

### 12.5. Do not publish real data in evidence

You can use controlled verification outputs such as business invariant states, appropriate aggregate counts, or owner-accepted confirmations.

Do not screenshot customer tables or print sensitive records just to prove the restore contains data.

## 13. JIT for a recovery request

### 13.1. Privilege contract must bind source and target

```yaml
restore_request_reference: RESTORE-REQUEST-DEMO-091

actor_reference: engineer-demo-minh
source_backup_reference: BACKUP-DEMO-417

destination:
  environment: isolated-recovery-test
  instance_reference: recovery-instance-demo-09
  network_profile_reference: isolated-network-demo

purpose:
  task: verify-orders-recovery
  change_reference: CHANGE-DEMO-612
  data_use_reference: APPROVED-DATA-USE-DEMO

capabilities:
  allowed_actions:
    - read-selected-backup
    - use-approved-key-through-controlled-path
    - restore-to-selected-target
    - run-approved-verification

approval:
  data_owner_reference: orders-data-owner
  recovery_owner_reference: database-recovery-lead

window:
  not_before: "2030-08-17T02:00:00Z"
  expires_at: "2030-08-17T04:00:00Z"

closure:
  target_retention_reference: TEST-RETENTION-DEMO-07
  access_cleanup_required: true
  verification_record_required: true
```

The actions in the example are internal governance language, not permissions of an engine.

### 13.2. Enforce at the authoritative point

The broker must map the grant to concrete privileges at database, storage, keys, and target.

If a destination field sits only in a ticket while the principal can still restore to any target, the restriction is not fully enforced.

You can use narrow permissions, platform conditions, or mandatory workflows executing only the approved copy. Check direct invocation paths outside the workflow.

### 13.3. Grant duration and running work

A long restore job may not finish before the grant expires. Define from the start:

- Does expiration block new work or must it stop the running job?
- Under which identity is the job running?
- Under what conditions can credentials be re-issued?
- Who monitors and cancels?
- When does read privilege on the restored data end?

Do not automatically extend administrative privileges simply because a job has not finished. Nor assume an expired token automatically cancels work already accepted by the engine or service.

## 14. Audit from request to outcome

### 14.1. Events to link

- Creating or altering backup plans.
- Running or stopping jobs.
- Issuing and using credentials.
- Writing, reading, copying, sharing, or deleting artifacts.
- Using and changing key policies.
- Restore requests and actual targets.
- Integrity, recovery-chain, and application verification results.
- Privilege revocation, test target handling, and exceptions.

Each log source has a different scope. A credential issuance event does not prove a backup was read; a file download log does not prove a restore occurred.

### 14.2. Illustrative normalized event

```yaml
event_reference: BACKUP-EVIDENCE-DEMO-214
event_type: restore-verification-completed

actor:
  original_principal_reference: engineer-demo-minh
  execution_principal_reference: restore-worker-demo

authorization:
  grant_reference: GRANT-DEMO-883
  request_reference: RESTORE-REQUEST-DEMO-091
  approval_reference: APPROVAL-DEMO-144

data_scope:
  source_backup_reference: BACKUP-DEMO-417
  source_version_reference: version-demo-02
  destination_reference: recovery-instance-demo-09

verification:
  engine_recovery: passed
  approved_data_checks: passed
  service_check: passed
  timing_record_reference: TIMING-DEMO-31

closure:
  access_cleanup: pending
  target_cleanup_or_retention: pending
```

Test results can be PASS while closure steps remain pending. Do not merge both states into "completed" before handling lifecycle closure.

### 14.3. Protecting audit

The person running backups or restores should not be able to delete all evidence of that work.

Control log source configuration, storage destinations, retention modification permissions, and upstream administrative paths.

Do not place passwords, keys, tokens, or active data download URLs into audit logs.

### 14.4. Standardize timestamps and identifiers

Keep event time and log ingestion time distinct. A late-arriving event does not prove an action occurred after revocation.

Display names of databases, instances, or artifacts must also accompany stable identifiers to avoid confusing sources and targets.

## 15. Terminating privileges and restored data lifecycle

### 15.1. Revoke new privileges and active privileges

Check separately:

- Ability to request new credentials.
- Active grants or assignments.
- Still-open database sessions.
- Running backup or restore jobs.
- Still-valid storage and key permissions.
- Credentials or assignments created during the session.

Deleting an assignment does not prove every layer has stopped.

### 15.2. Test targets must not become forgotten copies

A restored database can outlive its test purpose and still contain real data.

Assign an owner, duration, access privileges, and post-test disposition. If retained, it must have justification and appropriate approval rather than remaining by default.

### 15.3. Cleanup must select the right objects

Before deleting test artifacts, instances, or temporary credentials, identify the exact objects created by the task and their dependencies.

Do not delete source recovery points or shared keys just to clean up a restore environment.

If the organization requires keeping evidence, retain only what is necessary and protect it per classification; do not turn an entire restored dataset into "evidence" kept indefinitely.

### 15.4. Verify closure

Re-read configuration and test appropriate low-impact access paths.

Results must specify which privileges were lost, which jobs ended, which targets remain, and who owns what remains. If a step is incomplete, report the true state rather than merely recording "logout."

## 16. Detecting and responding to anomalous usage

### 16.1. Signals worth investigating

- Backups or exports outside schedule and approved requests.
- New storage targets or unapproved copy-receiving accounts.
- Downloading numerous artifacts inconsistent with the task.
- Restoring production into an unapproved environment.
- Changing retention, removing locks, or altering lifecycles.
- Stopping plans or excluding databases from protection scope.
- Unusual key usage.
- Deleting base backups or log-chain segments.
- Audit changes coinciding with data operations.
- Privileges used after expected end time.

A drill can generate substantial legitimate activity. Reconcile source, target, principal, and approval records rather than looking only at event counts.

### 16.2. When a backup principal is suspected compromised

It may be necessary to:

1. Block receiving new privileges across relevant sources.
2. Identify active sessions, jobs, and artifacts in use.
3. Preserve logs, catalogs, and critical state.
4. Block unauthorized actions via supported mechanisms.
5. Review copies downloaded, copied, shared, or restored.
6. Review modified retention, keys, and backup plans.
7. Assess remaining trustworthy recovery sets.
8. Restore legitimate operations using verified identities and environments.

Do not delete suspect copies or the entire repository to "clean up," as doing so can destroy evidence and remaining recoverability.

### 16.3. Availability and confidentiality must be handled in parallel

An incident can simultaneously expose data and destroy recovery copies.

Coordinate data owners, database, storage, key, and incident response teams. Rotating the initial credential does not address data already exfiltrated or keys already disabled.

## 17. End-to-end scenario: green backups yet failing recovery

An ordering service has a 15-minute RPO target and 45-minute RTO target per owner-defined criteria.

The latest job completed successfully. However:

- Part of the logs required for the newest recovery point is missing from the repository.
- Copies are encrypted, but key usage privileges are granted only via an unrehearsed procedure.
- Operators have permission to read any backup and restore to arbitrary environments.
- Test targets still retain configurations calling production services.
- Procedures measure only engine restore time, excluding target provisioning and verification.

### 17.1. Analysis

A green job reflects only that job's completion condition. It does not prove a complete recovery set, usable keys, controlled targets, or that the service meets time targets.

Arbitrary restore privileges open paths to access data outside the task. Bind artifacts, targets, and key usage permissions to the job.

Target networking and integrations must be handled before restore, not after the application starts running.

### 17.2. Illustrative timing measurement

Suppose a drill records:

| Phase | Duration |
|---|---:|
| Obtain privileges and prepare target | 10 minutes |
| Fetch exact artifact and obtain key capability | 10 minutes |
| Restore and replay | 20 minutes |
| Verify and bring representative workflows live | 10 minutes |
| Total | 50 minutes |

The restore command took only 20 minutes, yet the entire illustrative workflow took 50 minutes. Under the defined measurement including these phases, the 45-minute RTO is not met.

Improve processes or capacity based on real bottlenecks rather than changing reporting to hide remaining time.

### 17.3. Items to close

- Verify and fix recovery-chain issues.
- Rehearse key usage paths.
- Narrow copy retrieval and restore permissions.
- Prepare isolated targets.
- Measure end-to-end against business criteria.
- Close test privileges and test data per lifecycle.

## 18. Backup administrator privilege verification matrix

The following verifications use authorized environments and data.

| Item | Scenario | Evidence required |
|---|---|---|
| Source scope | Principal attempts to back up out-of-task source | Blocked per privilege model |
| Target scope | Switch receiving repository to unapproved target | Cannot create out-of-scope copies |
| Read artifact | Monitor-only user requests data download | Denied |
| Keys | Backup writer requests out-of-task decryption | Does not auto-acquire broad privileges |
| Restore | Attempt selecting different target in workflow | Old grant does not allow expanding target |
| Retention | Operator attempts shortening protection period | Blocked or routed through exception flow |
| Dependencies | Select recovery point missing mandatory component | Detected before reporting recovery ready |
| Integrity | Test artifact altered in controlled check | Corresponding check detects error |
| Recovery | Restore into isolated environment | Engine and approved checks pass |
| Timing | Measure entire workflow | Accurate comparison against defined RPO/RTO |
| Revocation | End grant while session or job active | Behavior observed at target |
| Cleanup | Close test environment | Remaining objects, privileges, and data have owners |

Do not use deleting real copies or disabling shared keys as an uncontrolled test.

## 19. Analysis exercise

A company grants a backup account database administrative privileges, full storage repository access, and encryption keys. This account is used by both the scheduled agent and human operators.

Backups are encrypted, yet the same account can download files, decrypt, alter retention, and restore to a new instance. The team has not run restore tests; the dashboard shows only successful jobs.

An employee argues the system is already secure because backups are encrypted and the password rotates monthly.

Answer:

1. Which privilege domains are being conflated?
2. Which protective boundary does encryption establish, and which does it fail to establish?
3. Why is password rotation insufficient?
4. What must be proven before reporting recoverability readiness?
5. How should operators and agents be separated?
6. What must be verified when closing a restore request?

### Analysis guide

The identity holds privileges over source, storage, keys, and restore targets. One principal can simultaneously access data and destroy recoverability.

Encryption can protect against certain keyless read paths, but does not adequately constrain a principal simultaneously permitted to fetch copies and use keys at arbitrary targets.

Password rotation does not narrow privileges, handle already-open sessions, or undo downloaded copies. Lifecycle management and validity verification are required for each credential type.

Before reporting recovery readiness, verify artifacts, dependencies, keys, engine, data, workflows, and timing against defined criteria.

Agents should have dedicated workload identities scoped to the plan; operators use personal identities and task-based privileges. Capabilities like restore, changing retention, and administering keys must be evaluated separately.

Closing a restore must handle grants, sessions, jobs, storage and key privileges, targets containing real data, and derived privileges. Closure evidence must reflect what is complete and what remains pending.

## 20. Key takeaways

Backup administrator is a privileged role because it can impact both organizational data and recoverability.

Privileges to create backups, read copies, use keys, restore, delete, and alter retention must be inventoried separately and mapped to each system's actual mechanisms.

A successful job, valid checksum, or encrypted copy does not by itself prove the service can recover within defined targets.

Effective PAM preserves clear identity, source-to-target scope, approvals, duration, evidence, and closure methods. The process is complete only when privileges, jobs, and restored data have been handled through their full lifecycle.

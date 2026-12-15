# Identity store backup — Backing up identity stores and access permissions

## 1. What must an identity store backup restore?

An identity store contains more than login names. It may store identifiers, account statuses, groups, membership relationships, links to external sources, and data used for authentication. In another architecture, this data sits across multiple separate services.

**Identity store backup** is creating and managing copies capable of supporting recovery of identity store data according to a defined scope, point in time, and objective.

The goal is not merely getting the service to start up again. After recovery, the system must identify the right principals and continue enforcing appropriate permissions. A restore that has the right user count yet reactivates departed employees has not met IAM security goals.

For example, an enterprise backs up the directory at 08:00. At 09:00, an employee's account is disabled and exposed credentials are revoked. If an incident at 10:00 forces restoring the 08:00 copy, restored data may carry pre-revocation state. Procedures must address that change gap before reopening related access paths.

Three separate questions need answers:

1. Is the backup intact and readable?
2. Does it restore the required data structures and relationships?
3. Is the post-recovery state permitted to be used for authentication and authorization at the current time?

In this lesson, procedures and data structures are design examples. They are not backup or restore commands to run directly on a production system.

## 2. Backup differs from replication, snapshots, and exports

| Mechanism | Typical purpose | Limits to understand |
| --- | --- | --- |
| Backup | Provides copies for point-in-time and scoped recovery | Requires protection, testing, and restore procedures |
| Replication | Maintains live copies for availability or load distribution | Can propagate wrong changes and deletions |
| Snapshot | Captures state at a storage or platform layer | Only suitable when consistency and product restore support are guaranteed |
| Data export | Exports tool-supported objects or fields | May omit config, secrets, metadata, or permissions |
| Archive | Retains data for history or archival purposes | Does not inherently satisfy post-recovery operational requirements |
| Disaster recovery | Restores services and dependencies after major incidents | Encompasses backups yet is broader than copying data back |

### 2.1. Replicas do not replace all backups

If an administrator accidentally deletes a privileged group, replication can carry that deletion to all copies. Replicas stay healthy yet no longer hold the pre-error state.

Similarly, a malicious change can sync validly at the protocol level. Returning to a point prior to the change requires history or suitable copies, not merely adding replicas.

### 2.2. Snapshots must be supported for the intended recovery method

A disk snapshot does not automatically understand all transactions of the directory, key store, and applications. It can be file-consistent while lacking business-level consistency.

For replicated systems, bringing an old image back into a cluster is also subject to product rules. Do not treat every VM rollback as a supported directory recovery method.

### 2.3. User exports are not backups of the entire IAM system

A file containing only usernames, emails, and groups can be useful for comparison. Yet it may not contain:

- Root identifiers referenced by other applications.
- Lock statuses and authentication data.
- Schema, policy, and connector configurations.
- Protection details for encrypted data.
- Metadata needed for accurate product-level restoration.

The exact tool's recoverability must be evaluated rather than labeling an export file a backup and assuming scope is complete.

## 3. Defining backup scope

Scope depends on architecture. Before choosing tools, inventory the data, ownership, and recovery methods.

| Component group | Examples | What must be defined |
| --- | --- | --- |
| Identity objects | Users, service accounts, groups | Which identifiers and source scopes are preserved? |
| Lifecycle state | Pending, active, suspended | How to restore without reopening locked accounts? |
| Relationships | Memberships, account links, tenant relationships | Are they restored alongside referenced objects? |
| Server-side auth data | Password hashes, factor enrollment data | Does it live in this store and is it included by the tool? |
| Policies and config | Schema, ACLs, group mappings, connectors | In the same DB or a separate config store? |
| Secrets and keys | Data protection keys, connector secrets | Restored under which key management mechanism? |
| Platform dependencies | Runtime, certificates, network, DNS | Available for recovered service to function? |
| Security trail | Revocation events, change history | Is there a trustworthy source to reconcile after rollback? |

Not every component is backed up by one job. Some require dedicated HSM, KMS, or managed service mechanisms. What matters is that the recovery plan maps out recovery paths for all genuinely needed dependencies.

### 3.1. Authoritative data vs. reconstructible copies

A local identity store might merely be a copy of an external directory. In that case, parts of profiles can be rebuilt from the source, yet one must know what does not exist at the source:

- Permissions granted directly inside the application.
- Links to business data.
- Local suspension decisions.
- Resource ownership and configuration info.
- Relationships created after synchronization.

"Re-syncing users" does not automatically recreate every ID and relationship the application uses.

### 3.2. Identifiers must be preserved per contract

If recovery creates new users with different IDs and ties old data via email, applications can misidentify principals or lose permissions. Identifiers must be preserved or migrated through verified workflows.

In particular, a new user with the same name as a deleted user must not automatically inherit the old person's permissions merely from matching string comparisons.

### 3.3. Ephemeral runtime state does not need keeping like long-term data

Sessions, caches, and tokens have their own management. Restoring all old sessions verbatim may be inappropriate after an incident.

Plans must decide which data must be preserved and which state should be regenerated or require re-authentication per policy. Do not decide solely based on whether a table exists in the database.

## 4. RPO and RTO in the IAM context

Two commonly used objectives are:

- **Recovery Point Objective, RPO:** the time-based data loss window an organization targets to tolerate during recovery.
- **Recovery Time Objective, RTO:** the target duration to restore defined operational capability after a disruption.

Setting objectives must tie to business impact, dependency ordering, and drill plans. NIST SP 800-34 guides building system contingency plans based on impact analysis and recovery requirements. [NIST SP 800-34 Rev. 1](https://csrc.nist.gov/pubs/sp/800/34/r1/upd1/final)

### 4.1. Run frequency does not prove RPO is met

Suppose the backup schedule is every 15 minutes, yet the last successful run was two hours before the incident because the storage repository failed. A 15-minute schedule does not make the actual recoverable copy fresher.

Monitor **the timestamp of data actually recoverable**, not just job start times or scheduler statuses.

If using backup chains or change logs, the actual recovery point also depends on that chain being complete and usable.

### 4.2. DB restore time is not the entire RTO

A DB restored in 20 minutes that must wait for decryption permissions, IdP configuration, and revocation checks cannot serve safely yet. Do not report 20 minutes as recovery time for the entire IAM service.

Milestones can be separated:

```text
Detection and recovery decision
  -> prepare environment and recovery permissions
  -> retrieve and decrypt backup
  -> restore data, config, and dependencies
  -> reconcile permission states
  -> verify access paths
  -> reopen service within scope
```

Completion milestones must be specified. "Directory accepts connections" and "valid users can use the application with accurate permissions" can be two different recovery levels.

### 4.3. Losing grant changes vs. losing revocation changes have different impacts

Losing a newly granted permission can temporarily prevent someone from working. Losing a revocation event can reactivate a removed permission.

Thus, baseline data RPO does not solve every security requirement by itself. Additional change sources or controls may be needed to preserve the effect of critical suspensions and revocations occurring after the backup point.

Lost changes cannot be reconstructed accurately without another trustworthy evidence source. Plans must acknowledge this limit and define how to restrict access while verifying.

## 5. Choosing backup types per real system

### 5.1. Logical backup

Logical backups export objects or data structures in a tool-supported format. They can be convenient for inspection and migration, yet one must check which components are excluded.

A logical export may skip data the exporting account cannot read. It may also lack server configurations or key material needed for encrypted data.

### 5.2. Physical backup

Physical backups save data at file or storage structure levels. Recoverability often depends on engine, version, format, and consistent capture methods.

Do not randomly copy files of a live database being written to and assume it is a valid backup. System-supported methods and accompanying logs or metadata are needed where required.

### 5.3. Full, incremental, and differential

A full backup is the foundation for the data scope it covers. Incremental or differential mechanisms save changes as defined by the product.

Time and space benefits come with the responsibility to preserve the recovery chain. If a needed link is lost, newer files may be insufficient to restore.

Do not call every "changes-only" copy by the same name and assume identical recovery procedures.

### 5.4. Point-in-time recovery

A system may support point-in-time recovery using base backups and logs. This capability requires the exact data chain and engine workflow.

PostgreSQL documentation distinguishes SQL dumps, file-system level backups, and continuous archiving; these are methods with different assumptions. They are examples of one engine, not a universal workflow for every identity store. [PostgreSQL 18 — Backup and Restore](https://www.postgresql.org/docs/18/backup.html)

The target point in time to select is not necessarily the latest point. If the incident began with a malicious change, the latest copy may already contain it. Yet restoring an older copy requires handling valid changes and revocations that occurred after it.

## 6. Consistency must consider business relationships too

A store may be changing while backup runs. One must know what the backup method guarantees: engine consistency, per-entry consistency, or consistency of a multi-operation workflow.

For instance, provisioning performs:

```text
Create user
  -> add membership
  -> create tenant link
  -> write completed status
```

If the backup captures mid-workflow without an appropriate consistency mechanism, restore can yield a user missing relationships or a completed status mismatching data.

OpenLDAP notes that an export taken while the server is running can be directory-consistent yet inconsistent with an application performing multiple LDAP operations. Backup methods must match backend and actual update models. [OpenLDAP 2.6 — Maintenance](https://www.openldap.org/doc/admin26/maintenance.html)

### 6.1. Multiple stores do not form one transaction just by sharing a schedule

A system may store users in a directory, roles in an app DB, and connector configs in a separate store. Three jobs running at the same hour do not automatically create a joint snapshot.

Determine how to coordinate or reconcile:

- Which objects reference each other.
- Which data or config versions are compatible.
- Whether in-progress states can resume or must be re-checked.
- When the system must be held back from serving to finish reconciliation.

Components do not necessarily have identical timestamps. What must be protected are the relationships and invariants that access decisions rely on.

### 6.2. User count alone does not prove consistency

Two datasets with the same user count can still differ in memberships, link keys, or suspension statuses.

Checks must include representative objects and relationships, especially sensitive cases: privileged accounts, locked accounts, external sources, and multi-tenancy.

## 7. Secrets, keys, and authentication factors

Identity store backups can contain data enabling account attacks or permission reconstruction. Protect them according to actual data sensitivity.

| Data or component | Considerations during recovery |
| --- | --- |
| Password hashes and algorithm metadata | Can be targets for offline attacks; must keep exact format and needed config |
| TOTP secrets or recovery data | If present on server, need protection and post-incident validity review |
| Public-key enrollment records | Must preserve links to exact users and credentials per system |
| Private keys inside user authenticators | Server backups do not recreate this material |
| Data encryption keys | Require corresponding key access permissions and recovery mechanisms |
| Signing keys or connector secrets | May sit outside the store; must have separate management plans |
| Non-exportable keys in HSM | Use platform-supported recovery mechanisms or suitable replacement plans |

Do not attempt to arbitrarily extract private keys from hardware to make a "complete backup." Some systems are designed so key material never leaves; recovery plans must respect that property.

### 7.1. Encrypted data needs the right key version

Having backup files while losing decryption keys can render backups unusable. Key rotation must also account for retained backups.

Plans must identify key references, decryption permissions, and how long old key versions must be retained per policy. Do not delete old keys simply because the running system moved to a new key.

### 7.2. Do not create an unbootstrappable dependency cycle

An example of a dependency cycle:

```text
Restoring IAM requires fetching backups.
Fetching backups requires logging into the broken IAM.
Decrypting backups also requires permissions available only via that IAM.
```

A managed recovery path is needed for authorized personnel to access stores and keys when the primary service is down. This path must be protected, tested, and audited; never let it become a way to bypass IAM for daily use.

### 7.3. Recoverability does not mean old secrets should be trusted again

If the outage was hardware failure, keeping credentials per supported mechanisms may be appropriate. If the incident involved secret exposure or compromise, evaluate which material must be revoked, rotated, or re-enrolled.

Do not back up plaintext passwords as a user recovery plan. Also do not use a shared default password for all accounts after restore.

For factor enrollment data, distinguish restoring server-side records from restoring user control of the factor. Losing data on one side may require appropriate recovery or re-enrollment flows.

## 8. Protecting the backup repository

A backup is useful only if available and unaltered when needed. Backup repositories also require separate access controls and monitoring.

Permissions to distinguish include creating backups, reading contents, decrypting, restoring, changing retention, and deleting. Do not assume a job-running operational account should be allowed to destroy all historical backups.

NCSC guidance emphasizes isolation, protection against destructive actions, retaining recoverable versions, and protecting encryption keys. [NCSC — Ransomware-resistant backups](https://www.ncsc.gov.uk/collection/ransomware-resistant-backups/principles-for-ransomware-resistant-on-premises-backups)

### 8.1. Separating blast radius

An incident on the running system should not inherently be able to destroy all backups and recovery permissions.

Depending on design, there can be network-isolated copies, independent repositories, or immutability mechanisms. Actual permissions and service conditions must be verified, not just naming a bucket immutable.

Off-host copies help with hardware failure, yet if the same account can delete both source and all backups, anti-destruction goals remain unmet.

### 8.2. Encryption and immutability solve different problems

Encryption reduces readability without decryption permissions. It does not prevent file deletion, key destruction, or overwriting data.

Immutability can restrict modifications within a scope and retention window, yet does not prove original data is valid or restorable. Both key access and restore testing must be maintained.

### 8.3. Retention must match incident scope

Keeping only the latest copy when that copy already contains errors can leave no suitable recovery point. Yet keeping every copy indefinitely expands sensitive data requiring management.

Define retention schedules, capacity, deletion permissions, and termination conditions. An unverified new copy should not force the only usable copy to be purged outside policy.

Do not quote a fixed backup count or retention period as a universal guarantee for all systems. Objectives, recoverability, and impact scope must drive design.

## 9. Catalogs and backup evidence

A large file in storage is insufficient for operators to know where and how to use it.

A catalog or manifest can record:

```yaml
backupId: identity-store-example-001
source:
  service: directory-a
  scope: organization-a
captureStartedAt: "2026-11-26T01:00:00Z"
captureFinishedAt: "2026-11-26T01:04:00Z"
recoveryPoint: "2026-11-26T01:00:00Z"
method: documented-engine-backup
formatVersion: example-format-v1
schemaVersion: example-schema-v3
artifacts:
  - name: directory-data
    digest: "<digest-generated-from-actual-artifact>"
  - name: server-configuration
    digest: "<digest-generated-from-actual-artifact>"
keyReference: approved-key-version-7
captureStatus: COMPLETE
integrityCheck: PASS
restoreTest: NOT_RUN
```

This is an illustrative structure; digests are placeholders, not real checksums. Real software must generate and verify metadata from actual artifacts.

The data recovery point is not necessarily when the job finishes. With multiple components, know which method produces a consistent point and which parts must reconcile separately.

### 9.1. Checksums do not prove total trustworthiness

Checksums help detect content mismatching expected values. If an attacker can alter both data and checksum in the same unprotected area, comparisons can still match.

Metadata sources, modification permissions, and authentication mechanisms appropriate to the system must be protected. A passing integrity check also does not prove the copy predates an incident or contains no malicious policies.

### 9.2. Backup success and restore test are two separate statuses

The manifest in the example shows capture and integrity checks passed while restore has not run. Never flip `NOT_RUN` to `PASS` simply because the file-creation job exited successfully.

A drill record should note which copy was used, environment, checks performed, and untested limits.

## 10. Controllable backup creation workflow

A general flow:

```mermaid
flowchart TD
    A["Define source, scope, and method"] --> B["Check dependencies and consistency point"]
    B --> C["Create backup via supported mechanism"]
    C --> D["Store protected artifacts and metadata"]
    D --> E["Verify completeness and integrity"]
    E --> F["Record recoverable point"]
    F --> G["Schedule restore testing and retention"]
```

Checks needed by design:

- Right source and scope, not reading the wrong tenant or environment.
- Complete required artifacts, dependency chains, and version info.
- Job has minimum required permissions and leaks no secrets into logs.
- Mid-run failures recorded as incomplete copies.
- Upload to storage repository confirmed.
- Alerts active when no sufficiently fresh backup exists or capacity nears limits.

If a backup covers only part of the data, state that scope explicitly. Never mark overall system status successful when a mandatory component was skipped.

Running backup jobs should not alter active user or membership state on their own. Coordination actions needed for consistency must belong to methods designed for the system.

## 11. Recovering in an isolated environment

Restore testing should start in an environment isolated from paths that could affect production.

An old directory copy may contain connectors, provisioning schedules, or live notification configs. If a test environment connects back out to target systems, it can overwrite newer states or cause unintended side effects.

### 11.1. Preparing before restore

Determine:

1. Incident scope and recovery objectives.
2. Chosen recovery point and why it is appropriate.
3. Authorized operators and repository/key access permissions.
4. Compatible runtime, versions, and resources.
5. Network paths, replication, and connectors to keep inactive.
6. Reconciliation sources for current permission state.

If intrusion is suspected, copy selection must coordinate with incident investigation. A copy with a valid checksum may still contain attacker changes.

### 11.2. Restoring in dependency order

An illustrative order:

```text
Compatible environment and software
  -> key access mechanisms
  -> store data and configuration
  -> check identifiers, schemas, relationships
  -> reconcile revocations and current policies
  -> verify authentication, authorization, and integrations
  -> reconnect components per plan
```

Exact ordering depends on products. Do not restore a single file alone and assume all related components are synchronized.

### 11.3. Checks before opening service

Evidence is needed for at least the conditions within defined scope:

- Services read data with appropriate permissions.
- Identifier keys and critical relationships are preserved accurately.
- Representative accounts hold expected statuses and permissions.
- Required authentication mechanisms operate per policy.
- Suspended accounts or revoked permissions do not reactivate.
- Connector and replication paths reconnect in supported ways.
- Logging and monitoring operate.

Do not test by opening the entire environment to users and waiting to see if errors happen. Service can open in phases and scoped stages once defined conditions pass.

### 11.4. Controlling test data

Production copies in drill environments still contain sensitive data. Appropriate access permissions, storage, and cleanup deadlines are required.

If using transformed data, understand which checks remain meaningful. A copy stripped of all authentication data can serve structural checks yet cannot prove real login path recoverability.

## 12. Preventing rollbacks from resurrecting old permissions

Restoring data to an earlier point in time can reverse permission changes. This is one of the key differences between recovering an identity store and recovering display data alone.

States that can roll back include:

| Change after backup point | Risk if restoring old copy alone |
| --- | --- |
| Account was suspended | Account can revert to active |
| User left a privileged group | Old membership reappears |
| Password or secret changed due to exposure | Old credential can be recognized again if related store/mechanisms apply |
| Authentication method was revoked | Old enrollment record can be restored |
| Group mapping was narrowed | Old policy grants broader permissions again |
| Account link was unlinked | Old association can be reconnected |
| Single-use recovery code was used | Old state can make code look unused |

Exact impact depends on which data is actually restored and system mechanisms. Do not assume all secret types or sessions sit in the same store.

### 12.1. Reconciling against current authoritative sources

It may be necessary to combine the copy with:

- Still-trusted organizational sources.
- Suspension or revocation state kept outside the incident domain.
- Confirmed administrative decisions.
- Change history with sufficient integrity and semantics to support reconstruction.
- Additional checks for sensitive account groups.

Not every audit log is a safely replayable journal. An event saying "sent permission removal request" does not prove the permission was successfully removed; reconciliation must understand actual semantics and outcomes.

Without sufficiently fresh evidence for critical decisions, corresponding access scopes may need to remain closed while re-verifying. Never assert the system returned to current permission state solely from a historical copy.

### 12.2. Do not enable bidirectional synchronization arbitrarily

A freshly restored store may hold old state while still holding write permissions to other sources. If connectors run immediately, they can push stale state outward.

Data direction, ownership, and restart checkpoints must be determined. For replication, follow product workflows to avoid injecting inappropriate state into the cluster.

### 12.3. Sessions, tokens, and keys must be evaluated per incident

Plans must answer which sessions may continue, which tokens must stop being recognized, and which keys remain trustworthy.

Do not treat a database restore as a global token revocation mechanism. Conversely, do not reuse suspected compromised keys merely to keep old tokens working.

If rotation or re-enrollment is needed, perform it through system-supported mechanisms scoped to the incident. Restoring availability should not inadvertently restore access paths already deemed unsafe.

## 13. Methods must match the actual product

General principles do not replace technical documentation of the running platform.

| System type | What to verify |
| --- | --- |
| Self-managed directory | Backend, config, schema, ACLs, metadata, and how to rejoin replication |
| Database-backed store | Engine backup mechanisms and application data outside DB |
| Domain services like AD DS | System state procedures and appropriate domain or forest recovery plans |
| Managed identity service | Provider-supported scope, customer export/restore capabilities, and parts customer must protect |
| Store copied from external source | Reconstructible parts vs. local parts absent from source |

Microsoft provides System State backup procedures for domain controllers and separate forest recovery guides. This illustrates why a user-list file cannot substitute for all AD DS recovery requirements. [Microsoft — Back up System State](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/manage/forest-recovery-guide/ad-forest-recovery-backing-up-system-state), [Active Directory Forest Recovery Guide](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/manage/forest-recovery-guide/ad-forest-recovery-guide)

For a managed service, read the service's actual contract and recovery capabilities. "The provider has redundancy" does not answer whether customers can restore an accidentally deleted group, to which timestamp, and in how long.

Do not infer every backup is compatible with every newer version. Upgrades, engine changes, or schema changes can alter restore workflows; re-test after related changes.

## 14. Example recovery plan for the project portal

The project portal has an internal directory, a role-mapping DB, a connector config store, and a key management service.

The example's recovery design specifies:

- Directory is the source for internal users and memberships managed there.
- Application DB holds principal links, direct grants, and project relationships.
- Connector configs and mappings are versioned.
- Encrypted data references required key versions.
- Emergency suspension decisions have a reconciliation source protected outside the store being restored.
- Restores are tested in an environment that does not automatically write out to production systems.

### 14.1. Hypothetical incident

```text
08:00: verified backup point created.
08:20: Lan suspended due to an incident.
08:30: deployment group permissions narrowed.
09:00: store corrupted, must use 08:00 point.
```

If restoring only the directory and opening the portal, Lan can become active again and the old mapping can grant broader deployment permissions.

The plan must reconcile suspension decisions, currently approved mappings, and critical relationships in the app DB before opening related operations.

### 14.2. Verification milestones

A drill record may show:

| Milestone | Evidence in example |
| --- | --- |
| Artifact retrieved | Exact backupId, scope, and manifest |
| Decrypted | Right permissions and key version |
| Store started | Data and schema readable |
| Relationships verified | Representative principals, groups, and projects match |
| Revocations preserved | Lan remains denied per current decision |
| Policies verified | Deployment group does not regain removed permissions |
| Integration paths verified | No unplanned write-back from stale state |
| Ready to serve | Required checks passed and recorded |

Milestones are design criteria, not live drill results from a deployed system.

### 14.3. Measuring time against full objectives

Suppose during a drill, restoring data takes 25 minutes yet resolving key access and reconciling takes another 35 minutes. Reports must not conclude the entire service recovered in 25 minutes.

Analyze time-consuming steps, missing dependencies, and ability to meet the organization's set RTO. Optimizing data copy speed alone may miss the real bottleneck.

## 15. Testing restores with both allow and deny cases

A successful login proves one path works. It does not prove revoked permissions or tenant boundaries remain protected.

| Check | What must be proved |
| --- | --- |
| Valid user signs in via required mechanism | Authentication path usable post-recovery |
| Suspended user attempts access | Revocation state was not reversed |
| User removed from privileged group | Old membership or policy does not re-grant permissions |
| Same-named users across two tenants | Keys and scope not mixed |
| Renamed user keeping identifier | Links to resources preserved |
| Directly granted permissions | Permission data outside directory not dropped |
| Revoked credentials | Corresponding mechanism does not recognize them outside policy |
| Backup chain missing a mandatory part | System detects insufficient restore eligibility |
| Data present yet key missing | Workflow identifies dependency and handles properly |
| Incompatible runtime or schema | Does not open service with unverified data |
| Copy with bad checksum | Rejected by integrity check |
| Test environment with real connectors | Outbound paths to production blocked per plan |
| Replication reconnecting | Follows supported procedure without overwriting wrongly |
| Operator with backup-create permission only | Does not inherently gain secret read or history delete permissions |

Tests should use managed test accounts and data. Never collect real user passwords to prove a restore.

A failure due to a network error does not prove suspension policy works. Know which layer produced the result and keep appropriate evidence.

### 15.1. Tiering verification levels

One can distinguish:

1. Check artifact presence and completeness per manifest.
2. Check integrity and decryption capability.
3. Technical restore into suitable environment.
4. Check objects, relationships, and schema.
5. Check authentication, authorization, and revocation.
6. Check dependencies, integrations, and recovery time.

Do not collapse all into a single PASS label when only the first tier ran. If a drill environment can verify only part, reports must state that part explicitly.

## 16. Backup operations and lifecycle governance

### 16.1. Backup administration permissions are privileges

Someone who can read backups can access sensitive identity data. Someone who can alter backups or catalogs can influence restored state. Someone who can delete keys can destroy decryption capability.

Hence, read, create, restore, delete, and retention-change permissions must be controlled by duty; impactful actions must be audited.

A directory admin account does not simultaneously need every permission to destroy backup history. Concrete separation depends on organization and tools, yet must account for compromise scenarios.

### 16.2. Observe recoverability, not just job success counts

Meaningful signals include:

| Signal | What it can detect |
| --- | --- |
| Age of latest usable recovery point | Actual RPO may be exceeding target |
| Broken artifact or chain link | Copies exist yet are insufficient to restore |
| Time of last successful restore test | Recoverability unverified after changes |
| Key access permission health | Encrypted data might become unusable |
| Retention changes or large deletions | Recovery history shrinking |
| Duration of drill steps | Where RTO bottlenecks sit |
| Count of unreconciled permission decisions | Insufficient basis to open access scope |

A job returning success that backed up the wrong scope fails the objective. A technically successful restore lacking revocation checks is also insufficient to declare IAM safely recovered.

### 16.3. Update plans when the system changes

Review scope and tests after changes such as:

- Adding an identity store or authentication factor type.
- Changing engines, schemas, or product versions.
- Changing key management systems.
- Adding tenants or directory sources.
- Changing token issuance, session management, or mapping approaches.
- Shifting data ownership across services.

Old plans may still produce files while missing critical new components.

### 16.4. Cleaning up backups and drill data per policy

Retention must be enforced and audited. Expired copies, test copies, and temporary decrypted copies must be handled within permitted scope.

Do not delete data still serving as a mandatory recovery point just to free disk space. Also do not keep decrypted copies on personal machines after drills assuming it is just test data.

Cleanup must be recorded per system requirements while preserving evidence needed to show which tests were executed.

## 17. Common misconceptions

| Misconception | Issue |
| --- | --- |
| Having multiple replicas means no backup needed | Bad changes can propagate to live copies |
| Exporting enough usernames restores IAM | Misses identifiers, relationships, configs, or auth data |
| Matching checksum means data is safe | Does not prove source, timing, and internal policies are right |
| Encryption alone suffices to protect backups | Can still be deleted, lose keys, or be misused |
| Latest copy is always the one to use | That copy might already contain the incident-causing change |
| Finishing DB restore meets RTO | Dependencies, reconciliation, and service checks remain |
| Restoring an old copy has no security impact | Can resurrect old accounts, memberships, and credentials |
| One successful test remains valid forever | Version, key, and architecture changes can make plans obsolete |

## 18. Analysis exercises

### Scenario 1: Have backup, yet cannot retrieve key

The store was backed up encrypted. After an outage, decryption permissions are available only through the IdP that needs that exact store to function.

**Analysis:** the plan has a recovery dependency cycle. A managed access path to repositories and keys is needed when the primary service is down, and must be rehearsed before an incident.

### Scenario 2: Restored right data, yet wrong current permissions

The backup was created before an employee was suspended. Restore succeeds and the account becomes ACTIVE again.

**Analysis:** technical success did not preserve the newer revocation decision. Trustworthy reconciliation sources are needed, or access scope kept closed while verifying; do not use historical snapshots as proof the person holds current eligibility.

### Scenario 3: User count matches, yet applications misidentify people

After import, users have new IDs and the application auto-matches with old data via email.

**Analysis:** object counts do not prove identities and relationships were preserved properly. Verified methods to retain or migrate identifiers are needed, especially for sensitive permissions and resources.

### Scenario 4: Good backups, yet broken recovery chain

The system has one base backup and multiple delta parts. One intermediate part was deleted, yet the UI still counts newer files as successful backups.

**Analysis:** recoverability depends on the chain per product mechanisms. Actually recoverable points must be verified, rather than counting files or per-part creation status.

### Scenario 5: Drill impacts production

A test directory is restored from an old copy and auto-starts write-back connectors. It pushes stale memberships into live applications.

**Analysis:** the test environment was not isolated across impact paths. Plans must govern networks, connectors, and automated jobs before running restored instances.

## 19. What learners should be able to do

Learners should define the scope of an identity store backup, distinguish backups from replication, and understand dependencies across configurations, identifiers, keys, and authentication data.

When evaluating recovery, separate artifact integrity, technical restore capability, and post-restore permission correctness. RPO and RTO must be verified on real recovery paths, not merely from job schedules.

An IAM backup plan succeeds when it brings the service back with the right principals, right relationships, and still-accepted permission decisions, without inadvertently restoring revoked access paths.

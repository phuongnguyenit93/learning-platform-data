# Rehearsing Bitbucket Migration, Recovery, and Configuration Assessment for a Team

A Bitbucket migration plan is complete only when a team proves three things: data reached the target accurately and completely within the chosen scope; the system can recover from backups or a standby within target time objectives; and essential collaboration configurations remain enforced. Seeing a repository appear in a new workspace does not prove that permissions, branch restrictions, merge checks, webhooks, CI, runners, Jira, and secrets all work.

This practice lab organizes a controlled rehearsal for a development team. The team will inventory the current environment, choose a migration scenario, build a manifest and backup plan, execute a restore or migration rehearsal, verify post-transfer configurations, and make an evidence-based go/no-go decision. The lab distinguishes three common scenarios: migrating Bitbucket Data Center to a new Data Center server; moving Bitbucket Server/Data Center to Bitbucket Cloud using the Bitbucket Cloud Migration Assistant (BCMA); and transferring repositories between two Cloud workspaces.

This lab belongs to the **Practice** chapter of the **COLLABORATION_BITBUCKET** module. Activities focus on workspace management, Git repositories, permissions, branches, pull requests, code review, merge checks, Pipelines, webhooks, runners, and security. Data Center backup/restore procedures apply to self-managed systems; Cloud uses Atlassian-managed backups and requires team-maintained Git copies when independent recovery is required.

> **Rehearsal principles:** use an isolated sandbox or copy, record state before acting, cut over writes only after checkpoints, and never declare a migration successful until critical development workflows have been tested on the target.

## 1. Practice Objectives

After completing this lab, learners will be able to:

1. Distinguish migration, backup/restore, high availability, and disaster recovery.
2. Define RPO, RTO, and RCO for the team's Bitbucket deployment.
3. Choose the right procedure for Data Center-to-Data Center, Data Center-to-Cloud, or Cloud workspace transfers.
4. Inventory repositories, projects, users, groups, permissions, integrations, and CI configurations.
5. Identify the consistent backup dataset required for Bitbucket Data Center.
6. Distinguish Zero Downtime Backup, DIY Backup, and standby replication.
7. Create mirror clones to maintain independent Git copies for Bitbucket Cloud.
8. Read a BCMA pre-migration report and distinguish migrated vs. non-migrated data.
9. Re-establish permissions, branch restrictions, merge checks, webhooks, runners, variables, and Jira connections.
10. Execute a restore rehearsal in a staging environment and verify integrity.
11. Test Git clone/fetch/push, PRs, CI, webhooks, Jira, and deployments on the target.
12. Score configurations against internal criteria and log residual risks.
13. Make a conditional go/no-go decision and prepare a rollback plan.
14. Complete a rehearsal report with evidence, owners, and remediation deadlines.

## 2. Rehearsal Scenario

A team has 4 projects and 18 repositories, including application repositories, shared libraries, and deployment tooling. The team operates Bitbucket Data Center integrated with Jira, a CI server, notification webhooks, and private runners/agents. The team needs to assess recovery readiness and prepare to move to a target environment.

Use the following sample dataset for practice:

| Attribute | Simulated Value |
| --- | --- |
| Team | Platform Engineering |
| Projects | PAY, AUTH, PLAT, OPS |
| Critical repositories | `payment-api`, `auth-service`, `deployment-config` |
| Source | Bitbucket Data Center |
| Target A | New Data Center in staging |
| Target B | Bitbucket Cloud workspace `platform-team` |
| Jira | Jira Cloud or Jira Data Center depending on lab |
| CI | Bamboo/Jenkins on source; Pipelines or integrated CI on Cloud |
| Backup owner | Platform operations |
| Migration owner | Bitbucket administrator |
| Security reviewer | Security engineering |
| Acceptance owner | Repository team representatives |

The project/repository names above are illustrative. Substitute your class sandbox if provided. Never test restores, force pushes, repository transfers, or permission changes in production.

## 3. Distinguishing Recovery Objectives

| Concept | Question to Answer | Example |
| --- | --- | --- |
| RPO — Recovery Point Objective | How much recent data loss is acceptable? | At most 30 minutes of commit/PR activity |
| RTO — Recovery Time Objective | How quickly must the service resume? | Within 4 hours of declaring an incident |
| RCO — Recovery Consistency Objective | How consistent must related data be after recovery? | Repositories, database, PR state, and permissions align at the same recovery point |
| Backup | Does a data copy exist for restoration? | Database and home directory snapshots |
| Restore rehearsal | Has rebuilding the system from that copy been tested? | Restoring into staging and running smoke tests |
| High availability (HA) | How is service maintained when one component/node fails? | Clustering and redundant components in the same environment |
| Disaster recovery (DR) | How are operations resumed when the primary site becomes unavailable? | Standby in another region/site and failover workflow |
| Migration | How are data and settings moved to a target system? | BCMA from Data Center to Cloud |

RPO/RTO/RCO are organization-defined targets based on service criticality; no single default fits all teams. Do not use backup frequency as proof RPO was met: measure the timestamp of recovered data. Similarly, measure RTO from incident declaration until users can complete essential development workflows.

### 3.1. Choosing Lab Targets

Set simulated objectives:

- Target RPO: 30 minutes for Git and database.
- Target RTO: 4 hours for core Git service.
- RCO: no PR/commit reported merged while missing its corresponding commit; permissions and branch policies must match the manifest.

These are exercise targets, not official Atlassian recommendations. Teams may replace them with internal SLAs/SLOs.

## 4. Choosing the Right Path

| Path | Tool/Method | Inspection Focus |
| --- | --- | --- |
| Data Center → new Data Center | Backup/restore or instance migration per Data Center guide | Database, shared home, Mesh, encryption keys, base URL, node configuration, plugins |
| Data Center → Cloud | Bitbucket Cloud Migration Assistant (BCMA) | Pre-migration report, migrated vs. non-migrated data, user mapping, settings to recreate |
| Cloud workspace A → Cloud workspace B | Repository transfer and post-migration cleanup | Workspace ID/URL, projects, groups, permissions, deployment variables, workspace settings |
| Cloud → repository recovery | Team's mirror clone and Atlassian support process where eligible | Independent Git refs, limits of Cloud managed backups, support restore window and scope |

Do not use Cloud workspace transfer instructions for a Data Center migration. Atlassian recommends BCMA for Server/Data Center to Cloud; Cloud workspace-to-workspace is a different procedure. <https://support.atlassian.com/migration/docs/cloud-migration-methods-for-bitbucket/> <https://support.atlassian.com/bitbucket-cloud/kb/how-to-migrate-a-bitbucket-cloud-workspace-to-another-workspace/>

## 5. Roles and Responsibilities in the Rehearsal

| Role | Responsibilities | Evidence to Produce |
| --- | --- | --- |
| Exercise lead | Coordinate timeline, checkpoints, and go/stop calls | Run sheet, go/no-go record |
| Bitbucket admin | Inspect configuration, build plans, manage workspaces/repositories | Settings inventory, migration report |
| Database/storage admin | Take snapshots/replicas and restore data | Snapshot IDs, timestamps, restore logs |
| CI/CD owner | Verify jobs, webhooks, variables, runners, and build statuses | Pipeline/build test evidence |
| Security reviewer | Audit permissions, tokens, SSH keys, SSO, and secrets | Permission diff, security findings |
| Repository owner | Verify refs, PRs, review workflows, and code contents | Repository acceptance record |
| Jira/integration owner | Verify AppLinks/OAuth, issue links, and webhooks | Integration test record |

Separate the operator from the approver on high-impact steps. For example, the person creating the migration plan should not single-handedly certify that all production permissions are correct; repository owners or security reviewers should verify independently.

## 6. Phase 1 — Inventorying the Source Environment

Before building a backup or migration plan, create an auditable inventory. Do not merely count repositories; record the relationships and configurations that govern how the team works.

### 6.1. Repository and Git Inventory

Record these fields:

| Field | Description |
| --- | --- |
| Project key/name | Project containing the repository |
| Repository slug/name | Name and clone URL |
| Default branch | Default branch |
| Branches/tags | Counts and critical refs |
| Fork relationship | Whether the repository is a fork or has child forks |
| Git LFS | Whether objects are stored via LFS |
| Submodules | Whether submodule configs and external URLs exist |
| Size/activity | Repository size and latest activity |
| Owner/criticality | Owning team and criticality tier |

For critical repositories, record commit SHAs of the default branch and key release tags for post-migration verification. A Git mirror reflects only Git refs; it does not substitute for backing up PR comments, tasks, settings, or user permissions.

### 6.2. User and Permission Inventory

Check:

- Global/system administrators and workspace administrators.
- Project/repository administrators.
- User groups, group memberships, and external directories/identity providers.
- Read, write, create repository, fork, and merge permissions.
- Branch restrictions, branch patterns, and exceptions.
- Default reviewers, merge checks, and merge strategies.
- SSH access keys, deploy keys, and service accounts.
- Tokens, scopes, owners, consumers, and expiries.

Record effective access for typical personas: developer, reviewer, release engineer, CI bot, and read-only auditor. When comparing source and target, compare actual effective access rather than merely comparing group names.

### 6.3. Integration and Operations Inventory

| Category | Examples to Record |
| --- | --- |
| Jira | Application Links/OAuth, issue keys, Development panel |
| CI | Bamboo, Jenkins, custom CI, build status publishers |
| Cloud Pipelines | `bitbucket-pipelines.yml`, variables, deployment environments |
| Runners/agents | Workspace/repository runners, labels, network access |
| Webhooks | Project/repository scope, events, endpoints, secret owners |
| Packages/artifacts | Registry, storage, credentials, retention |
| Security | SSO, SCIM, SSH keys, access tokens, secret scanning |
| Observability | Logs, metrics, alerts, audit events, health checks |
| Plugins/apps | Marketplace apps, custom hooks, external data stores |
| Network | DNS, TLS, proxy, firewall, allowlists, SMTP |

### 6.4. Sample Manifest

Create the manifest in the rehearsal documentation area. Never place tokens, private keys, passwords, or plaintext secrets into the manifest.

~~~yaml
exercise:
  name: bitbucket-migration-rehearsal
  environment: staging
  source: bitbucket-dc-source
  target: bitbucket-cloud-target
  owner: platform-operations
  objectives:
    rpo_minutes: 30
    rto_minutes: 240
repositories:
  - project: PAY
    slug: payment-api
    default_branch: main
    criticality: high
    lfs: false
    submodules: true
    owner: payments-team
  - project: AUTH
    slug: auth-service
    default_branch: main
    criticality: high
    lfs: true
    submodules: false
    owner: identity-team
integrations:
  jira: required
  ci: required
  webhooks: required
  deployment: required
evidence:
  pre_migration_report: pending
  backup_manifest: pending
  restore_test: pending
  permission_review: pending
  acceptance_tests: pending
~~~

This manifest is only an exercise template for aligning lab data; it is not a configuration schema parsed automatically by Bitbucket.

## 7. Phase 2 — Planning Backups for Data Center

Bitbucket Data Center requires consistent backups of its core data sources:

1. Shared home directory containing repository data, logs, plugins, and configuration.
2. Database containing pull requests, comments, users, groups, permissions, and metadata.
3. Each Mesh node's home directory if the instance uses Mesh.

Preserve encryption keys and secured configuration in shared home:

- `shared/keys` — encryption keys.
- `shared/secured` — secured configuration data.
- `shared/secrets-config.yaml` — encrypted secrets configuration.

If these files are lost, the instance may fail to decrypt secrets and operate improperly after restoration. Remote OpenSearch indexes can be rebuilt from home and database data; however, search can be degraded during reindexing. Plugin files stored outside these core data sources require separate backup plans per vendor guidance. <https://confluence.atlassian.com/bitbucketserver/data-recovery-and-backups-776640050.html>

### 7.1. Sample Backup Schedule

Atlassian recommends backing up at least daily, retaining for at least one month, storing copies offsite, and regularly restoring into staging to prove backups are usable. Teams with stricter RPO targets must design snapshot/replication schedules matching approved objectives.

| Activity | Sample Lab Schedule | Evidence |
| --- | --- | --- |
| Database backup/snapshot | Per chosen RPO | Snapshot ID, DB timestamp |
| Shared home snapshot | Same consistency window as database | Snapshot ID, filesystem timestamp |
| Mesh home snapshot | Each Mesh node in the same recovery set | Node, snapshot ID |
| Encryption keys/secured config | Same recovery set, stored securely | Manifest and checksum, without exposing keys |
| Offsite copy | After snapshot completes | Storage location, checksum |
| Restore rehearsal | Monthly or per policy | Restore report, elapsed time |

### 7.2. Zero Downtime Backup and DIY Backup

| Strategy | Method | Requirements/Trade-offs |
| --- | --- | --- |
| Zero Downtime Backup (ZDB) | Consistent database snapshot and block-level filesystem snapshots | Requires filesystem supporting atomic block snapshots; minimizes gap between DB and filesystem snapshots |
| DIY Backup | Briefly lock Bitbucket to take consistent snapshots/copies | Short downtime; must implement vendor scripts and workflows properly |
| Stop-and-snapshot | Stop service, then snapshot database and file data | Simpler consistency model but longer downtime |

ZDB/DIY require using filesystem and database vendor snapshot tools. Never mix a database copy from one point in time with a shared home copy from another point in time without an explicit consistency or point-in-time recovery mechanism.

### 7.3. Why Live rsync Is Not a Consistent Backup

Repositories can change while the filesystem is being copied. Copying individual files while writes occur without locking or atomic snapshots can yield an inconsistent repository state. Atlassian notes that rsync does not satisfy DR replication requirements for shared home because repositories can change mid-transfer; use atomic snapshot-level replication for filesystem data that must preserve Git state.

## 8. Phase 3 — Creating a Backup Manifest and Verifying Copies

Each backup set needs a manifest identifying which exact components belong to the same recovery point.

~~~text
Backup set: BB-2026-12-15T0100Z
Source instance: bitbucket-dc-01
Database snapshot/PITR target: db-snap-20261215-0102
Shared home snapshot: home-snap-20261215-0102
Mesh node 1 snapshot: mesh-01-snap-20261215-0102
Mesh node 2 snapshot: mesh-02-snap-20261215-0102
Encryption keys: included in secured backup package
Secrets config: included in secured backup package
OpenSearch: rebuildable; not included in this backup set
Checksum manifest: sha256-manifest.txt
Offsite copy: verified
Restore test: pending
~~~

Do not store filenames or paths containing secrets. The manifest should list snapshot IDs, timestamps, source system, Bitbucket version, included/excluded components, checksums, and owner.

### 8.1. Verifying Checksums

Example for exported backup files:

~~~bash
sha256sum database.dump
sha256sum shared-home-snapshot.tar
sha256sum mesh-node-01-snapshot.tar
sha256sum -c sha256-manifest.txt
~~~

These commands apply only when backup artifacts are hashable files. For cloud provider or storage array volume snapshots, use the provider's snapshot verification and metadata tools. Checksums prove an artifact did not change during storage/transfer; they do not prove the data inside forms a consistent recovery point.

### 8.2. Checking Retention and Access Controls

- Backups are stored separately from the source system.
- People with permission to delete production do not automatically hold permission to delete backups.
- Encryption keys remain accessible for restoration while separately protected.
- Retention meets policy and regulatory requirements.
- Logs record backup creation, copying, verification, and deletion.
- A backup set is marked unusable if any mandatory component is missing.

## 9. Phase 4 — Rehearsing Data Center Restore in Staging

Restore rehearsals must occur in an isolated environment. Never let staging connect to the production database, production shared home, real SMTP, or production Jira if side effects could occur.

### 9.1. Preparing Staging

1. Select a recovery set with a verified manifest and checksums.
2. Provision compatible Bitbucket binaries and dependencies matching the backup.
3. Prepare database, shared home, Mesh home, and key material.
4. Configure dedicated DNS/hostnames for staging.
5. Block outbound webhooks/email or route them to sandbox receivers.
6. Separate credentials and secrets from production.
7. Record the restore start time.

### 9.2. Restoring from the Exact Recovery Set

Exact restore steps depend on the backup strategy and database/filesystem vendor. For a physical move to a new Data Center server, transfer the installation and home directories, update `BITBUCKET_HOME`, prepare the target DBMS, and use the Database Migration Wizard if the instance can reach the new DB—or export/import if direct connection is impossible. The Database Migration Wizard must not run while more than one cluster node is active; follow version-specific instructions before starting multiple nodes. If using export/import, update JDBC properties in `shared/bitbucket.properties`.

1. Stop all Bitbucket nodes and related services per version documentation.
2. Restore the database from the snapshot/backup in the recovery set.
3. Restore the matching shared home snapshot.
4. Restore each Mesh node's home if Mesh is used.
5. Restore encryption keys, secured configuration, and secrets config from the secure backup.
6. Verify database, search, proxy, mail, and node endpoints point to staging.
7. Start services in the order required by version documentation.
8. Monitor application logs and integrity checks.

Do not rely on a generic restore command across all versions or vendors. Atlassian's DIY scripts are examples that must be adapted and tested for your organization's exact filesystem and database; never run unmodified examples in production.

### 9.3. Integrity Checker

On Data Center, post-restore integrity checking can be enabled with this property in `shared/bitbucket.properties`:

~~~properties
disaster.recovery=true
~~~

On startup, Bitbucket runs the integrity check on one cluster node to detect and resolve certain mismatches between the database and home directory. Watch the status banner and application logs; once checks finish and the system runs normally, set it back to:

~~~properties
disaster.recovery=false
~~~

Integrity Checker does not replace Git object integrity verification. Nor can it recreate commits, PR activity, or data absent from the backup. If internal repository corruption is suspected, run Git integrity checks such as `git fsck` per appropriate guides and support procedures. <https://confluence.atlassian.com/bitbucketserver/running-integrity-checks-in-bitbucket-data-center-834210568.html>

Integrity Checker can adjust PR states when database and filesystem mismatches are detected; adjustments are logged to PR activity and may trigger notifications. Therefore, during restore rehearsals, use staging isolated from production Jira/email/webhooks and inspect checker logs before opening the environment to users.

### 9.4. Post-Restore Smoke Tests

| Check | Action | Expected Result |
| --- | --- | --- |
| Sign-in | Admin and test users sign in | Valid identity, not hitting production SSO callbacks |
| Repository browse | Open critical repositories | Metadata and default branches display |
| Git clone/fetch | Clone or fetch test repository | Succeeds, exact commit SHA |
| Branches/tags | Compare refs with manifest | Key refs present |
| Pull requests | Open historical and test PRs | Status, comments, tasks match recovery point |
| Permissions | Test as developer/reviewer/read-only | Permissions match source snapshot |
| SSH/HTTPS | Clone via permitted protocols | Authentication and authorization succeed |
| CI integration | Run sandbox build | Agents connect only to staging |
| Jira/webhooks | Use sandbox receiver | No events sent to production |
| Search | Search repositories/code | Search works or reindexing is tracked |

### 9.5. Measuring RPO and RTO

- Actual RPO = timestamp of the latest event present in the restored system versus simulated failure time.
- Actual RTO = elapsed time from incident declaration until test users complete critical Git/PR workflows.
- RCO passes when related data shows no unacceptable contradictions and any discrepancies are documented.

Include restore wait times, integrity checks, reindexing, permission checks, and smoke tests. Never stop the RTO clock simply because the login page loads if developers still cannot clone/fetch/push.

## 10. Phase 5 — Rehearsing DR Standby for Data Center

DR standby differs from backup restore: the standby is updated continuously or periodically to reduce service cutover time. A typical topology keeps standby Bitbucket/Mesh nodes cold while shared filesystem and database replicas stay warm.

### 10.1. Components Requiring Replication

- Shared home on a filesystem supporting atomic snapshot-level replication.
- Database replica updated continuously per RPO.
- Each Mesh node's home and matching standby Mesh node if Mesh is used.
- Search server can be replicated less frequently or rebuilt when standby starts.
- Plugin data stored outside these components requires its own plan.

Never use live rsync to replicate repository data without locking/snapshot guarantees. Atlassian requires filesystem replication technologies to preserve Git repository integrity; database and Mesh homes must likewise stay properly synchronized. <https://confluence.atlassian.com/bitbucketserver/disaster-recovery-guide-for-bitbucket-data-center-833940586.html>

### 10.2. Safe Standby Testing Procedure

Before bringing up the standby for a drill:

1. Isolate the standby from the production network and integrations.
2. Pause replication to the standby database.
3. Promote the database replica to allow writes in the test environment.
4. Pause replication to shared home and promote the filesystem.
5. Do the same for each Mesh standby home.
6. Edit `bitbucket.properties` on the standby: JDBC URL, search endpoint, `disaster.recovery`, and any endpoint pointing to production.
7. Start Mesh and Bitbucket only after confirming isolation.
8. Inspect logs, consistency, and smoke tests.
9. After testing, stop Bitbucket; reset database/filesystem/Mesh back to a replicable state.

Atlassian warns that starting an unisolated standby can write to production, send notifications/emails, or corrupt recovery readiness. This is a mandatory drill checkpoint; if paused replication and separated endpoints are not proven, never start the standby. <https://confluence.atlassian.com/bitbucketserver/disaster-recovery-guide-for-bitbucket-data-center-833940586.html>

### 10.3. Failover and Failback

Real failover requires approval under the incident runbook. At a high level:

- Block writes to primary or confirm primary can no longer accept writes.
- Promote standby database and filesystem.
- Promote/start Mesh standby.
- Update Bitbucket configuration for standby endpoints.
- Start one Bitbucket node, check logs and consistency.
- Switch DNS/proxy/load balancer once verified.
- Bring up remaining nodes and verify Git operations.

Failback is not just switching DNS back to primary. Data generated on the standby must be synchronized back to primary, or primary/standby roles swapped under a tested plan. Establish a new recovery point, halt writes during the cutover window, and verify all components before routing traffic back.

## 11. Phase 6 — Backing Up Bitbucket Cloud Repositories

Bitbucket Cloud manages platform backups for disaster recovery. Atlassian describes hourly repository snapshots and support for restoring core repository content within a 7-day window. However, Atlassian-managed backups are not a self-service mechanism to recover repositories deleted by users. Teams should still maintain independent Git copies when proactive ref inspection, long-term archiving, or migration is required.

### 11.1. Mirror Cloning a Repository

~~~bash
git clone --mirror git@ssh.bitbucket.org:workspace-id/payment-api.git
cd payment-api.git
git show-ref
git fsck --full --strict
~~~

A mirror clone is a bare repository containing the remote's commit history and extended refs. It has no working directory. Store mirrors on independent, policy-encrypted storage and record timestamp, source URL, commit refs, checksums, and owner.

### 11.2. Limitations of Mirror Clones

Mirror clones back up Git history and refs, but do not back up actual Git LFS objects because LFS uses separate object storage. For repositories with LFS, fetch all LFS objects and verify them separately:

~~~bash
git lfs fetch --all
git lfs fsck
~~~

Store LFS objects on independent storage per team procedures. Mirror clones also exclude workspace/repository configurations, PR comments/tasks, user/group permissions, webhook definitions, Pipelines variables, runner registrations, and deployment environments. Inventory/export such metadata separately using supported features/APIs.

### 11.3. Platform Backups vs. Team Copies

| Type | Managed By | Used For | Key Limitations |
| --- | --- | --- | --- |
| Atlassian-managed backup | Atlassian | Platform disaster recovery | Not self-service restore for all metadata or user-deleted repositories |
| Git mirror clone | Operations team | Independent Git history/ref preservation | Excludes PR/workspace settings and secrets |
| Configuration export/inventory | Team admin/automation | Recreating permissions, branch rules, webhooks, Pipelines | Must be kept updated and checked for format/API changes |
| Marketplace app backup | Per app vendor | App-specific data | Must check each vendor's export/import capabilities |

Atlassian states Cloud backups are managed for disaster recovery; separate Git mirror documentation describes creating bare copies with history and refs. Do not confuse these two purposes. <https://support.atlassian.com/migration/docs/differences-administering-bitbucket-data-center-and-cloud/> <https://support.atlassian.com/bitbucket-cloud/kb/backup-git-repositories/>

## 12. Phase 7 — Rehearsing Data Center to Cloud Migration with BCMA

BCMA is Atlassian's recommended method for migrating from Bitbucket Server/Data Center to Cloud. The tool lets you select projects/repositories, build a migration plan, run pre-migration checks, and inspect errors/warnings beforehand. Always read the pre-migration report for your exact plan and tool version; what does or does not migrate can change.

### 12.1. Readiness Checks

- Confirm the source version meets current BCMA requirements.
- Confirm the target workspace exists and belongs to the intended organization.
- Check valid/unique user emails and user migration selections.
- Check repository slugs/names for collisions under Cloud rules.
- Remediate repositories exceeding current limits flagged by preflight reports.
- Inspect forked repositories and open PRs from forks; Atlassian recommends handling fork PRs before migration because fork associations may be lost.
- Review Marketplace apps, custom hooks, and external integrations.
- Review SSO, Git authentication, SSH, and HTTP token strategies.
- Schedule a write freeze window and communicate it to teams.

### 12.2. Reviewing Migrated Data Scope

According to current BCMA documentation, Git repositories carry over branches, tags, and commits; certain PR data such as titles, descriptions, statuses, diffs, comments, tasks, authors, and reviewers also migrate. For workspaces managed by Atlassian Administration, BCMA provides options to migrate groups, permissions, and branch permissions/branching models. Confirm actual selections inside your plan.

### 12.3. Items Requiring Separate Planning

Current Atlassian documentation lists several items not automatically migrated by BCMA, including:

- Fork relationships/associations.
- Git LFS content (requires manual migration).
- Submodule URLs inside code configuration.
- Pull request attachments and activity feeds.
- Repository settings such as default reviewers, webhooks, merge checks, and build statuses.
- User metadata such as settings, avatars, passwords, timezones, SSH keys, and app passwords.
- Marketplace app data.
- Project settings/permissions depending on workspace scope and migration options.

Teams must cross-check this list against the pre-migration report and the latest "What gets migrated" documentation at rehearsal time. Never hardcode a repository size limit from older docs; use the active BCMA preflight report. <https://support.atlassian.com/migration/docs/what-gets-migrated-with-bitbucket-cloud-migration-assistant/>

### 12.4. Running the Rehearsal Plan

1. Create a migration plan with a name, target workspace, and pilot project/repository list.
2. Connect the source base URL to the Cloud destination.
3. Authorize Atlassian access to migration data per the authentication workflow.
4. Select users/groups/permissions according to workspace type and goals.
5. Run pre-migration checks.
6. Read every error/warning; assign owners and remediation steps.
7. Execute the migration rehearsal on pilot repositories.
8. Save migration logs/reports and actual elapsed times.
9. Keep production writes disabled on the target while reconciling against the source.

### 12.5. Post-Migration Cleanup

After BCMA, check and reconfigure:

- User groups, members, and repository permissions.
- Default reviewers.
- Branch permissions/restrictions and branching model.
- Merge checks and merge strategies.
- Webhooks and receiver secrets.
- Build status integrations/CI connections.
- Jira Cloud/Data Center connections.
- SSH keys, access tokens, and credentials.
- Git LFS objects and submodule URLs.
- Marketplace apps and plugin data.
- Local remote URLs, clone instructions, and documentation.

Atlassian requires verifying repositories, commits, branches, permissions, default reviewers, branch permissions, webhooks, merge checks, and testing workflows with teams post-migration. <https://support.atlassian.com/migration/docs/after-migrating-to-bitbucket-cloud/>

## 13. Phase 8 — Rehearsing Cloud Workspace Transfers

Moving repositories between two Bitbucket Cloud workspaces follows a different process from BCMA. The destination workspace may have a new ID, changing repository URLs. Teams must record settings prior to transfer and execute post-migration cleanup.

### 13.1. Before Transferring

- Create the destination workspace and corresponding projects.
- Confirm admins for both source and target workspaces.
- Announce the transfer schedule to teams.
- Inventory user groups and project/repository permissions.
- Record deployment variables and each variable's scope.
- Record project settings: access keys, branch restrictions, branching model, merge strategies, default reviewers.
- Record workspace settings: privacy, forking, access controls, workspace SSH keys, runners, and workspace variables.
- List local clones and CI jobs needing remote URL updates.

### 13.2. Transferring the Repository

1. Open Repository settings on the source.
2. Select Repository details/Manage repository per the current UI.
3. Select Transfer repository.
4. Enter the Workspace ID of the destination workspace.
5. Submit the transfer request.
6. Destination workspace admin opens the email and accepts the repository transfer.
7. Confirm the repository appears in the target project.
8. Update remote URLs for local clones and automation.

### 13.3. Settings to Recreate

Atlassian notes that deployment variables do not transfer in workspace-to-workspace moves; teams must record and recreate them after transfer. Project settings and workspace settings such as access keys, branch restrictions, branching models, merge strategies, default reviewers, SSH keys, runners, and workspace variables also need checking/reconfiguring at the destination. <https://support.atlassian.com/bitbucket-cloud/kb/how-to-migrate-a-bitbucket-cloud-workspace-to-another-workspace/>

## 14. Phase 9 — Assessing Bitbucket Configuration After Migration

Once data reaches the target, score eight configuration domains. This is an internal exercise rubric, not an official certification score or Atlassian benchmark.

Scoring scale:

- **0 — Missing:** unconfigured or lacks evidence.
- **1 — Partial:** configured but untested, has exceptions, or lacks an owner.
- **2 — Met:** configured per approved baseline with test evidence.

| Assessment Domain | Verification Question | Evidence |
| --- | --- | --- |
| Data protection | Can backups/restores or Cloud mirrors run and be verified? | Backup manifest, restore report, checksums |
| Repository integrity | Do critical branches/tags/commits match? | SHA/ref comparison, `git fsck` |
| Identity & permissions | Are users/groups/effective permissions accurate? | Access matrix, test accounts |
| Branch governance | Are branch restrictions, reviewers, merge checks, and strategies accurate? | Settings exports/screenshots, PR test |
| CI/CD | Do builds, variables, deployments, and runners/agents work? | Pipeline logs, build status, runner test |
| Integrations | Do Jira, webhooks, CI callbacks, and package registries work? | Event deliveries, Jira panel, API responses |
| Security | Are SSH keys, tokens, SSO, secured variables, and secret rotations complete? | Secret-free credential inventory, auth tests |
| Operations | Are logs, metrics, alerts, audits, and ownership in place? | Dashboards, alert tests, runbooks |

### 14.1. Score Interpretation

| Total Score | Exercise Interpretation |
| --- | --- |
| 14–16 | Go may be recommended if no critical blockers exist and all acceptance gates pass |
| 10–13 | Conditional go; requires action owners, deadlines, and risk sign-off |
| 0–9 | No-go; weak configuration domains must be remediated before cutover |

Any critical blocker forces **no-go regardless of total score**:

- No usable backup/restore test exists.
- Database and repository data are inconsistent.
- Admin or developer permissions exceed approved levels.
- Encryption keys/secured secrets cannot be recovered.
- Production webhooks/CI could double-fire during cutover.
- Critical branch protection/merge checks were not re-established.
- No rollback path exists or decision authority is unclear.

## 15. Post-Migration Acceptance Tests

Run acceptance tests using pilot repositories and representative user groups.

| ID | Check | Action | Passing Criterion |
| --- | --- | --- | --- |
| A01 | Repository inventory | Reconcile project/repository lists | No missing repositories in scope |
| A02 | Git refs | Compare commit SHAs, critical branches, and tags | Refs match manifest or deltas explained |
| A03 | Git integrity | Run Git integrity check on copies/clones | No unresolved object errors |
| A04 | Clone/fetch | Clone over HTTPS and SSH if supported | Authentication and fetch succeed |
| A05 | Push branch | Push test branch per permission matrix | Developers push within permitted scope |
| A06 | Protected branch | Attempt prohibited action on protected branch | Server rejects per policy |
| A07 | Pull request | Create pilot PR | Source/target, reviewers, and diff accurate |
| A08 | Merge checks | Test PR missing build/approval then eligible PR | Checks block/allow per policy |
| A09 | Permissions | Test admin, developer, reviewer, read-only | Effective access matches baseline |
| A10 | Webhook | Trigger push/PR test event | Receiver gets exact event and verifies auth |
| A11 | CI | Run build on target repository | Checks out exact SHA and status appears |
| A12 | Runner | Run job on required runner/agent | Labels, network, and secrets accurate |
| A13 | Jira | Commit/PR with issue key | Development panel displays accurate data |
| A14 | Secrets | Run integration test without printing secrets | Consumers succeed, logs reveal no secrets |
| A15 | LFS/submodules | Fetch LFS objects and submodules | No missing objects or stale URLs |
| A16 | Audit/monitoring | Trigger alert or query logs | Key events recorded |

Do not treat opening a repository once in the UI as sufficient proof. Acceptance requires Git operations, permissions, PRs, CI, and integrations.

## 16. Reconciling Pre- and Post-Migration Data

Create a comparison table per repository:

| Item | Source Baseline | Target Result | Conclusion |
| --- | --- | --- | --- |
| Repository slug | `payment-api` | `payment-api` | Match |
| Default branch | `main` | `main` | Match |
| Main SHA | Source SHA | Target SHA | Match/Investigate |
| Release tags | Tag list | Tag list | Match/Investigate |
| Open PR count | PR count at freeze | PR count on target | Explain delta |
| Reviewers | Source list | Target list | Match/Remediate |
| Branch restrictions | Source policy | Target policy | Match/Remediate |
| Merge checks | Source rules | Target rules | Match/Remediate |
| Webhooks | Source endpoints/events | Target endpoints/events | Match/Remediate |
| CI status | Source jobs/keys | Target jobs/keys | Match/Remediate |

With BCMA, do not blindly compare PR counts if the migration plan excluded/closed PRs or activity happened during freeze windows. Document the chosen scope and state at the write freeze cutoff.

### 16.1. Verifying Refs with Git

On a mirror or test clone:

~~~bash
git show-ref --heads
git show-ref --tags
git fsck --full --strict
git log --oneline --decorate -10
~~~

Compare key branches/tags and commit SHAs against the source manifest. `git fsck` verifies the repository's object database; it does not verify Jira links, PR metadata, permissions, or webhooks.

## 17. Cutover Rehearsal and Freeze Window

A cutover rehearsal needs a timeline and checkpoints. Example:

| Stage | Activity | Checkpoint |
| --- | --- | --- |
| T-7 days | Inventory, cleanup, and preflight | Zero migration blocker errors |
| T-3 days | Restore/BCMA rehearsal and config testing | Pilot acceptance passes |
| T-1 day | Confirm owners, communications, backup, and rollback | Rehearsal go/no-go approved |
| T-60 minutes | Planned write freeze | Final commit SHAs recorded |
| T0 | Run migration/restore/cutover per runbook | Logs and timestamps saved |
| T+30 minutes | Verify repos, permissions, branch policy, and integrations | Smoke tests pass |
| T+2 hours | Pilot team validates workflow | Zero critical failures |
| T+1 day | Review remaining issues and sign off | Owners accept outcome |

Timings are illustrative. Adjust for repository scale, migration duration, RTO, and team availability.

### 17.1. Controlling Writes

- Announce the freeze and who holds authority to lift it.
- Block or restrict writes on source per runbook.
- Record final SHAs for critical repositories.
- Avoid letting both source and target accept writes without synchronization.
- Open target writes only after acceptance gates pass.
- Keep source read-only during the rollback window if policy allows.

## 18. Go/No-Go Decision

**Go** when:

- Migration/restore scope matches the manifest.
- Zero critical repositories or Git refs are missing.
- Access permissions and branch policies are re-established.
- PRs, merge checks, and reviewer workflows operate properly.
- CI/webhooks/Jira/runners pass testing.
- Secrets and keys work without appearing in logs.
- Backup/rollback points are preserved safely.
- Each domain owner signs off.

**Conditional go** when only non-critical issues remain, with clear workarounds, owners, deadlines, and risk acceptance.

**No-go** when critical blockers exist, data is inconsistent, recoverable backups are missing, access permissions are uncontrolled, or no rollback path exists.

### 18.1. Sample Decision Log

~~~text
Exercise: BB-MIG-REH-01
Decision: CONDITIONAL GO
Scope: PAY/payment-api, AUTH/auth-service
Evidence:
  - BCMA pre-migration report: reviewed
  - Repository refs: passed
  - Permission review: passed
  - Webhook tests: passed
  - CI tests: one runner pending
Open risks:
  - AUTH runner registration incomplete
Owner: identity-platform
Due date: 2026-12-20
Approver: migration change owner
Rollback point: source instance remains read-only
~~~

This example illustrates decision log structure only, not an actual drill result.

## 19. Rollback Plan

Rollback depends on the path:

### Data Center → New Data Center

- Keep the source instance and backup point intact until the target is accepted.
- If target fails acceptance, halt writes on target.
- Identify commit/PR activity created after cutover.
- If reverting to source, plan how to reconcile changes or restore source to an approved recovery point.
- Never automatically re-enable writes on source if target already received new commits; split-brain risk must be resolved.

### Data Center → Cloud

- Keep source read-only during the rollback window.
- If reverting to source, capture writes/PRs created on Cloud.
- Backport commits that must be retained using a tested procedure.
- Reconcile user/permission changes and integration events.
- Declare rollback complete only after Git refs and PR states are reconciled.

### Cloud Workspace A → B

- Retain the source workspace during the transition period per policy.
- Do not delete the source workspace until repos, settings, and dependencies are verified on target.
- If transferring back, confirm workspace owner, URLs, groups, variables, runners, and remotes.

Rollback is never just flipping DNS or updating a remote URL. It must account for new writes, permissions, integrations, and post-cutover data.

## 20. Troubleshooting During the Rehearsal

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Restore finishes but PR metadata is missing | Database not from the same recovery point as home | Check manifest/timestamps and integrity logs |
| Repository missing branches/tags | Wrong recovery set or migration scope selected | Compare refs and pre-migration report |
| Integrity Checker reports inconsistency | DB/home snapshots taken at different times | Inspect logs, determine recovery window, adjust snapshot strategy |
| Integrity Checker misses Git corruption | Checker only compares database against home | Run `git fsck` on suspected repositories |
| Encrypted settings fail | Missing keys/secured/secrets config | Restore exact key material from secured backup |
| Mesh push fails after DR | Mesh home replica inconsistent | Inspect node logs and repository replication |
| Search results missing | Index not rebuilt or search server unsynced | Monitor reindex; verify core Git/PR separately |
| BCMA preflight fails | User/email, repo slug, project metadata, or size issue | Fix errors per report and re-run preflight |
| Fork PR issues | Fork relationship not preserved | Merge/close fork PRs before migration per guide |
| Cloud missing webhooks | BCMA does not migrate webhook definitions | Recreate webhooks and test events |
| Cloud users lack access | Groups/permissions unmigrated or workspace type lacks option | Recreate groups/grants and test with representative users |
| Pipelines fail to deploy | Deployment variables do not transfer | Recreate variables per scope |
| Runner does not pick up jobs | Runner registration/labels/network unconfigured | Re-register and test labels/network |
| Jira Development panel empty | Integration not reconnected or issue keys unrecognized | Connect Jira, check permissions and issue-key links |
| Local clones push to old source | Remote URL not updated | Update remote URL and check with `git remote -v` |
| Cloud restore not self-service | Managed backups are not user-driven restores | Verify support eligibility and use team's mirror backups |
| Backup artifact checksum mismatch | Copy error or manifest mismatch | Quarantine artifact and recreate copy |

## 21. Lab Exercise 1 — Data Center Restore Rehearsal

**Inputs:** sandbox backup set containing database, shared home, Mesh home if used, encryption keys, and manifest.

Steps:

1. Verify checksums and timestamps of the recovery set.
2. Prepare staging isolated from production.
3. Restore database, shared home, Mesh home, and key material.
4. Configure endpoints for staging.
5. Enable integrity checks per version documentation if needed.
6. Monitor logs and checker output.
7. Run clone/fetch, PR, permission, and CI smoke tests.
8. Measure RPO/RTO and record findings.
9. Turn off integrity check afterward if enabled.
10. Save restore report and owner sign-off.

**Evidence to submit:** backup manifest, checksum results, restore timeline, Git refs comparison, integrity log summary, and smoke-test matrix.

## 22. Lab Exercise 2 — BCMA Migration Rehearsal

**Inputs:** Data Center sandbox and test Cloud workspace.

Steps:

1. Inventory projects, repositories, forks, users, groups, apps, and integrations.
2. Review the Bitbucket pre-migration checklist.
3. Create a BCMA plan for a pilot group of repositories.
4. Run pre-migration checks and save errors/warnings.
5. Categorize items as migrated/manual/unsupported.
6. Run the migration rehearsal.
7. Inspect branches, tags, commits, and PR metadata.
8. Re-establish groups/permissions, default reviewers, branch permissions, and merge checks per scope.
9. Recreate webhooks, CI connections, Jira links, SSH credentials, and required variables.
10. Run the acceptance matrix and produce a decision log.

**Evidence to submit:** pre-migration report, migration logs, repository comparison, permission diff, webhook/CI/Jira tests, and go/no-go decision.

## 23. Lab Exercise 3 — Cloud Workspace Transfer

**Inputs:** two sandbox Cloud workspaces.

Steps:

1. Create projects and user groups in the destination workspace.
2. Record deployment variables and workspace settings.
3. Record branch restrictions, merge strategies, default reviewers, and access keys.
4. Transfer a test repository and accept the request at the destination.
5. Confirm the new repository URL.
6. Recreate permissions, variables, SSH keys, runners, and project settings.
7. Update local remotes with the destination URL.
8. Run clone/fetch/push, PR, and Pipelines tests.

**Evidence to submit:** source/target workspace IDs, transfer confirmation, settings checklist, remote tests, and acceptance record.

## 24. Rehearsal Results Report

Use the template below for handover to the migration owner:

~~~text
BITBUCKET MIGRATION / RESTORE REHEARSAL REPORT

1. Scope
   Source:
   Target:
   Migration path:
   Projects/repositories:
   Exercise date:
   Participants:

2. Recovery objectives
   Target RPO:
   Measured RPO:
   Target RTO:
   Measured RTO:
   RCO result:

3. Data validation
   Repository inventory:
   Branches/tags/commits:
   Pull requests:
   Git integrity:
   LFS/submodules:

4. Configuration assessment
   Data protection: 0/1/2
   Repository integrity: 0/1/2
   Identity and permissions: 0/1/2
   Branch governance: 0/1/2
   CI/CD: 0/1/2
   Integrations: 0/1/2
   Security: 0/1/2
   Operations: 0/1/2
   Total:

5. Acceptance tests
   Passed:
   Failed:
   Blocked:
   Evidence location:

6. Risks and remediation
   Finding:
   Severity:
   Owner:
   Due date:

7. Decision
   GO / CONDITIONAL GO / NO-GO
   Approver:
   Rollback point:
   Conditions:
~~~

Do not include secrets or unnecessary personal data in the report. Links to logs/evidence must obey organizational access controls.

## 25. Checklist Before Concluding the Rehearsal

**Scope and inventory**

- [ ] Right migration/restore path selected.
- [ ] Owners assigned for repositories, backups, CI, security, and integrations.
- [ ] Manifest includes repositories, refs, users, permissions, and integrations.
- [ ] RPO/RTO/RCO agreed upon for the drill.

**Data protection**

- [ ] Data Center backup includes database, shared home, Mesh home, and encryption keys as applicable.
- [ ] Database/home snapshots belong to the same recovery set.
- [ ] Checksums/snapshot metadata verified.
- [ ] Offsite backups and retention match policy.
- [ ] Restore rehearsal executed in staging.
- [ ] Cloud mirror backup can be cloned and passes `git fsck`.
- [ ] Restore limits of Atlassian-managed Cloud backups understood.

**Migration**

- [ ] BCMA pre-migration report reviewed.
- [ ] Plans exist for forks, LFS, submodules, and Marketplace apps.
- [ ] Users/groups/permissions verified for the target workspace type.
- [ ] Default reviewers, branch rules, and merge checks verified.
- [ ] Webhooks, CI, Jira, variables, and runners re-established.
- [ ] Local remotes and automation URLs updated.

**Acceptance and governance**

- [ ] Git refs/integrity checked.
- [ ] Clone/fetch/push tests pass.
- [ ] Protected branches and merge checks work.
- [ ] CI/build status/Pipelines/runners work.
- [ ] Jira/webhook/deployment integrations work.
- [ ] Permission review and secret review pass.
- [ ] RPO/RTO measured and recorded.
- [ ] Go/no-go decision has evidence and approver.
- [ ] Rollback plan has owner and recovery point.

## 26. Self-Check Questions

1. **How does backup differ from migration?** Backup creates a recovery point; migration moves data/configuration to a target system.
2. **What does RPO measure?** The maximum amount of data loss an organization tolerates, measured in time or data points.
3. **What does RTO measure?** The target time to restore usable service.
4. **What does RCO aim for?** The degree of consistency across related data after recovery.
5. **What are the three core Data Center backup data sources?** Shared home, database, and each node's Mesh home if Mesh is used.
6. **Why must encryption keys and secured config be backed up?** To decrypt secrets and restore security configurations.
7. **Is the OpenSearch index mandatory in the core backup?** It can be rebuilt from home/database, though search is impacted during rebuilding.
8. **What critical prerequisite does ZDB require?** Atomic block-level filesystem snapshots and consistent database snapshots.
9. **Why is live rsync unsuitable for replicating repository data?** Repositories can change mid-copy, creating inconsistent copies.
10. **What does Integrity Checker inspect?** Mismatches between the database and home directory.
11. **Does Integrity Checker detect all Git object corruption?** No; internal repository corruption requires Git integrity checks like `git fsck`.
12. **Can Integrity Checker recreate commits missing from a backup?** No; data absent from backups cannot be recovered by the checker.
13. **Why must a DR standby be isolated before testing?** To prevent standby replication, notifications, or writes from affecting production.
14. **What is BCMA?** Bitbucket Cloud Migration Assistant, Atlassian's recommended tool for Server/Data Center to Cloud.
15. **Does BCMA migrate Git branches/tags/commits?** Yes, within the selected repository scope.
16. **Does BCMA migrate all webhooks and merge checks?** No; those settings must be checked and recreated per current documentation.
17. **Why must the pre-migration report be read?** It identifies errors/warnings and exact data scope for that migration plan.
18. **Does BCMA preserve fork associations?** Forked repositories can migrate but lose fork links; handle fork PRs before migration per guidance.
19. **Can a Cloud workspace transfer change repository URLs?** Yes, if the new workspace ID differs.
20. **Do deployment variables transfer during a Cloud workspace transfer?** Atlassian states they do not transfer; they must be recorded and recreated.
21. **What does a mirror clone preserve?** Git history and extended refs; it does not preserve all PR metadata or workspace settings.
22. **Is a Cloud managed backup a self-service restore for user-deleted repositories?** No; Atlassian notes managed backups serve disaster recovery, not self-service recovery of user-deleted repositories.
23. **Why must runners be tested after migration?** Runner registration, labels, network, and workspace scope may require reconfiguration.
24. **When is a no-go decision made?** When critical blockers exist such as unrestorable backups, data inconsistency, or uncontrolled permissions/secrets.
25. **Why must rollback handle post-cutover writes?** Because source and target may develop diverging histories; changing URLs alone will not merge data.

## 27. Official Atlassian Documentation Referenced

1. [Data recovery and backups — Bitbucket Data Center 10.5](https://confluence.atlassian.com/bitbucketserver/data-recovery-and-backups-776640050.html) — backup components, encryption keys, frequency/retention/offsite, and ZDB/DIY.
2. [Disaster recovery guide for Bitbucket Data Center — 11.0](https://confluence.atlassian.com/bitbucketserver/disaster-recovery-guide-for-bitbucket-data-center-833940586.html) — replication, standby, Mesh, DR testing, failover, and failback.
3. [Running integrity checks in Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver/running-integrity-checks-in-bitbucket-data-center-834210568.html) — integrity checker, limitations, and `git fsck`.
4. [Bitbucket pre-migration checklist](https://support.atlassian.com/migration/docs/plan-your-bitbucket-server-to-cloud-migration/) — preparing teams, users, apps, repositories, and Cloud migration.
5. [Cloud migration methods for Bitbucket](https://support.atlassian.com/migration/docs/cloud-migration-methods-for-bitbucket/) — migration methods and BCMA.
6. [Use the Bitbucket Cloud Migration Assistant to migrate](https://support.atlassian.com/migration/docs/use-the-bitbucket-cloud-migration-assistant-to-migrate/) — creating plans, preflight checks, and executing migration.
7. [What gets migrated with Bitbucket Cloud Migration Assistant](https://support.atlassian.com/migration/docs/what-gets-migrated-with-bitbucket-cloud-migration-assistant/) — migrated vs. non-migrated data and pre-migration reports.
8. [After migrating to Bitbucket Cloud](https://support.atlassian.com/migration/docs/after-migrating-to-bitbucket-cloud/) — verifying repositories, permissions, branch permissions, webhooks, merge checks, and Jira.
9. [Migrate a Bitbucket Cloud workspace to another workspace](https://support.atlassian.com/bitbucket-cloud/kb/how-to-migrate-a-bitbucket-cloud-workspace-to-another-workspace/) — transferring repositories, groups, variables, runners, and settings.
10. [Backup Bitbucket Cloud Git repositories](https://support.atlassian.com/bitbucket-cloud/kb/backup-git-repositories/) — mirror clones and Cloud repository backups.
11. [Differences administering Bitbucket Data Center and Cloud](https://support.atlassian.com/migration/docs/differences-administering-bitbucket-data-center-and-cloud/) — administration differences and Cloud managed backups.
12. [Migrating Bitbucket Data Center to another server — Data Center 10.1](https://confluence.atlassian.com/bitbucketserver101/migrating-bitbucket-data-center-to-another-server-1721011373.html) — moving installation/home, Database Migration Wizard, `BITBUCKET_HOME`, and `bitbucket.properties`.
13. [Connect Bitbucket to an external database — Data Center 10.1](https://confluence.atlassian.com/bitbucketserver101/connect-bitbucket-to-an-external-database-1721011360.html) — conditions and limitations of the Database Migration Wizard.

*Version note:* BCMA, repository limits, user/group/permission migration options, and Cloud workspace settings may change. Prior to an actual migration, consult the active BCMA version, the exact plan's pre-migration report, and the latest Atlassian documentation. This exercise is a rehearsal runbook; it does not replace organizational change approval, backup policies, vendor-specific restore procedures, or incident response plans.

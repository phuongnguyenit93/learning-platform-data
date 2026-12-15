# Rollback Limitations After Database Changes

## Objectives and Scope

"We still have the old image so we can roll back" is a dangerous assumption when upgrading Keycloak. An image can swap back in minutes, yet the database that the old image reads may already contain new schema, data, or migration metadata. Once the system accepts traffic, new users, credentials, permissions, and sessions also arise that a pre-upgrade backup does not hold.

Rollback must therefore be understood as deciding to bring **a compatible bundle of software, configuration, data, and trust relationships** back online. Being able to start the old binary does not prove that bundle still exists or remains acceptable from a business and security standpoint.

After this lesson, you will be able to:

- Distinguish reverting artifacts, transaction rollback, and database restore.
- Identify risk boundaries once migration starts or the system accepts new writes.
- Explain why upgrade SQL and migration metadata do not create a generic downgrade path.
- Assess data loss, resurrected permissions, skewed credentials, and tokens outside the database.
- Choose between fixing forward on target and restoring the old bundle using prepared criteria.
- Establish verification conditions before reopening the identity platform.

This content belongs to the **Backup and Upgrades** chapter and applies to Keycloak as a centralized identity platform with realms, clients, users, roles, groups, OIDC/SAML, MFA, federation, and multi-tenancy. It is independent of application languages/frameworks; specific backup/restore steps must follow the database, release, and topology in use.

## 1. Four Operations Commonly Lumped Together as "Rollback"

| Operation | What It Actually Does | What Remains Unresolved |
|---|---|---|
| Revert artifacts/config | Runs the previous image or installation | Is the database still compatible? |
| Transaction rollback | Undoes transactional changes per engine capabilities | Were all migrations and non-transactional effects covered? |
| Restore database | Recovers a state from backup/PITR | What new data is lost, and which software/dependencies must match? |
| Fix forward on target | Fixes configs, integrations, or applies a patch on the new state | Can it be fixed within acceptable time and risk limits? |

No operation automatically substitutes for all others. During incident calls, state precisely what you intend: "swapping back to the source image" differs from "restoring the pre-migration data point and rebuilding the source bundle."

Writing simply a "Rollback" button in a runbook lets responders interpret it differently from designers. Exact action names, entry conditions, target data, and verification steps must be spelled out.

## 2. Limitations Published by Keycloak

The upgrade guide states that post-upgrade schemas are incompatible with older servers and Keycloak does not support generic database rollback; when reverting is needed, restore the old installation and database from backups. It also notes that migrations can run automatically by default upon first startup of the new installation. See [Keycloak Upgrading Guide](https://www.keycloak.org/docs/latest/upgrading/index.html).

The operational consequence is never using a migrated database as an assumed input for an old server. Before starting a new version against real data for the first time, have a plan for the case where the database has already been altered.

### 2.1. Do Not Infer Compatibility from a Successful Boot Test

An old server may simply not touch the altered data during a brief smoke test. Failures may surface only when:

- An infrequent client runs refresh or logout.
- A user changes passwords, recovers MFA, or links an external IdP for the first time.
- A sync job reads or writes objects whose representation changed.
- A tenant uses different flows, mappers, or permissions than those tested.
- A node reads state created by a new-version node.

Thus, "ran for five minutes" is not a supported compatibility guarantee. Base decisions on documented version paths, configuration scope, and designed verification.

### 2.2. Rolling Updates Have Their Own Scope

Some update paths support running old and new nodes during a transition phase. [Checking if rolling updates are possible](https://www.keycloak.org/server/update-compatibility) describes compatibility checks and distinguishes rolling from recreate.

Being able to walk forward along a specific rolling path does not grant arbitrary downgrade rights afterward. Distinguish:

```text
During which phase are both sides permitted to coexist?
Which upgrade direction and version pair are supported?
Do config/feature/provider changes alter that conclusion?
Once completed, how do docs permit reverting if needed?
```

Never assume "patches always roll back" or "same major means compatible schema." Absent explicit backing for a revert path, data recovery remains mandatory to plan.

## 3. Databases Change More Than Table Structure

### 3.1. Three State Categories to Assess

An upgrade can modify:

| Category | Examples to Evaluate | Risk When Running Old Server |
|---|---|---|
| Schema | Tables, columns, indexes, constraints | Fails to read/write or misinterprets relations |
| Data and representation | Config values, object formats, converted states | Structure remains intact yet semantics shifted |
| Migration tracking metadata | Steps recorded as applied | Metadata state diverges from real schema/data |

Examples denote risk areas, not assertions that every release changes all three.

A change that looks like "just adding a column" still does not prove the old server is supported. Constraints in data, caches, features, or companion steps across the same upgrade span may exist.

### 3.2. Not Every Transformation Has an Inverse

Suppose a hypothetical migration merges two permission representations into one new format. From the new data, there may no longer be enough information to know which branch each prior value came from. A reverse script cannot regenerate lost distinction.

Similarly, dropping columns, changing data normalization, or generating credentials under a new scheme can make "renaming fields back" incapable of restoring the original state.

Therefore, any downgrade procedure must be explicitly designed and supported. You cannot manufacture one by reversing all upgrade SQL statements or tweaking table names until the old server stops complaining.

### 3.3. Never Edit Migration History to Skip Errors

Migration metadata records applied history, not full database contents. Deleting a history row does not drop new schema or restore old values. Faking a step as "done" does not generate the data that step was supposed to produce.

Ad-hoc tampering can cause servers or migration tools to draw false conclusions on subsequent runs. If a step fails, preserve evidence, determine actual state, and follow remediation guidance matching your release/engine or support provider.

## 4. Milestones That Change Rollback Decisions

### 4.1. Milestones to Track

```mermaid
flowchart LR
    A[Lock pre-upgrade recovery point] --> B[Stage target artifacts and config]
    B --> C[Begin altering database]
    C --> D[Verify on new state]
    D --> E[Open traffic and accept new writes]
    E --> F[Detect defect and choose action]
```

Steps show logical relationships. In real plans, taking consistent backups, stopping writes, and starting migration must follow supported database methods and update strategies.

### 4.2. Before Database Modification

If evidence proves the database has not been touched and the source system still has a matching state bundle, stopping target rollout and continuing on source is simpler.

Never assume the database is untouched merely because user traffic was not opened yet. A fresh startup, migration job, or prep hook may already have written to the database.

Prove untouched state via process status, logs, job history, and database evidence. If uncertain whether changes occurred, never let the old server write experimentally to find out.

### 4.3. After Migration, Before Accepting New Business Writes

Here there is usually less fresh user data to reconcile. However, the database has changed; reverting still follows a compatible path, typically restoring the pre-upgrade recovery point.

Tests themselves can generate data: test users, sessions, credentials, events, or config. Clarify whether test writes are disposable. If tests called external systems, still clean up side effects there.

### 4.4. After Opening Traffic

The critical boundary shifts from "can we restore?" to "what state will restore lose or resurrect?" Potential changes include:

- New users or new identity links.
- Password/MFA changes or consumed recovery codes.
- Role/group, admin permission, or consent updates.
- Newly created or rotated clients, secrets, and trust relationships.
- Sessions, refresh/offline access, and architectural revocation state.
- Outbound sync actions or notifications already dispatched.

Technical restore capability may still exist, yet the organization can no longer accept its data or security consequences. There is no universal "point of no return" measured purely in minutes; set criteria by state and real impact.

## 5. Startup Failure Does Not Prove Migration Did Not Happen

### 5.1. Migrations Can Complete Partially

A server can fail after altering the database: e.g., schema updated yet a provider, configuration, or post-step check failed.

Never assume the whole process sits inside a single atomic rollbackable transaction. Transaction boundaries, DDL behavior, data operations, and engine rules must be verified. An error at the end does not prove prior steps rolled back.

When state is uncertain, keep incompatible nodes from writing and gather evidence before choosing restore or fix forward.

### 5.2. Manual Migration SQL Is Not a Downgrade Script

Keycloak guides allow manual migration mode to export SQL to apply; after schema changes, first startup may still perform additional data migrations. That SQL is not an automatically reversible package. See [Upgrading Guide: Migrating the database](https://www.keycloak.org/docs/latest/upgrading/index.html#_migrating_the_database).

Store exact scripts, releases, parameters, and execution logs for change control. Yet having an upgrade script does not replace a pre-upgrade backup.

Do not assume script-export workflows perform zero writes without verifying the exact release/tool scope. Even prep or metadata management steps must execute in proper environments with scoped privileges.

### 5.3. Handling a Failed Run

1. Halt processes that could advance migration or write invalid state.
2. Record release, artifacts, config, logs, and the last observed step.
3. Identify target database/schema and any still-connected nodes/jobs.
4. Preserve error data/evidence per procedure without overwriting the sole recovery backup.
5. Assess whether retrying/fixing forward is supported and fits within remaining time.
6. If restoring, follow the rehearsed runbook using the matching source bundle.

Never run endless retry loops instead of making a decision. Each retry can mutate state further and shrink the time left to restore.

## 6. Backups, Snapshots, and PITR: Data Point Governs Compatibility

### 6.1. Pick a Point Before Unwanted Changes

To return to the source server, you need a data point compatible with it. A backup finishing after migration started is not compatible merely because its name says "pre-upgrade." Job finish time and effective recovery point can differ.

With PITR, pick the point using transaction/log positions and engine semantics. Replaying logs past the migration to avoid puts the new schema or data right back into the target database.

Never assume the newest log chain end is always right. The recovery point must match the software bundle that will run against it.

### 6.2. Restoring the Database Does Not Replace External Dependencies

Before restarting the source bundle, verify at minimum:

| Component | Recovery Question |
|---|---|
| Keycloak artifacts | Exact release/digest, build options, and feature set match? |
| Providers/themes | Compatible versions available and retrievable within RTO? |
| Configuration | What are effective hostname, proxy, database/cache, and policy values? |
| Secrets/keys | Do values match external systems, and was anything compromised? |
| Infrastructure | Do endpoints and routes truly point to the restored database? |
| Federation/IdPs | What state do external identity sources and registrations hold? |
| Applications | Are sessions, user mappings, and app-side trust out of sync? |

A credential revoked by an external IdP does not regain validity just because its old value was restored into Keycloak's database.

### 6.3. Replicas and Realm Exports Have Different Limits

Replicas replicate schema changes and logical corruption too; they do not automatically preserve a clean pre-migration point. Independent point retention depends on backup/replication architecture and designed workflows.

Realm exports are also not generic schema-downgrade tools. [Importing and exporting realms](https://www.keycloak.org/server/importExport) notes consistency limits and state excluded from export. Importing into an older server also faces format and version-pair compatibility constraints.

Never rely on taking a post-migration export and importing it backward into the source as an untested default rollback plan.

## 7. Quantifying Data Loss by Real Changes

### 7.1. An Illustrative Timeline

Suppose an upgrade proceeds as follows:

| Time | Event |
|---|---|
| 21:00 | Planned write sources blocked; recovery point P0 locked |
| 21:05 | Migration to target begins |
| 21:15 | Migration completes; verification continues |
| 21:20 | Traffic opens; target system accepts new changes |
| 21:35 | Critical defect discovered for a client group |
| 21:40 | Decision made to restore P0 |

Restoring P0 resets the database to 21:00. Changes written after P0 are not automatically kept, including both test data and production writes since 21:20. Outbound actions already dispatched may still persist on external systems even after Keycloak's database reverts.

In this scenario, minutes of live traffic tell only part of the story. Tally change types and owning systems rather than judging damage purely by elapsed clock delta.

### 7.2. RPO Objectives Do Not Auto-Sync Data

RPO states acceptable data loss. Meeting it requires real mechanisms and evidence. You cannot write zero RPO on paper, then restore an old backup after taking new writes while ignoring lost deltas.

If avoiding write loss during cutover is required, build and test a strategy achieving it. Locking only the Admin Console does not block all writes: logins, refreshes, sync jobs, and other activities can create or update state depending on release/features.

Identify all writers accurately alongside the limits of your write-reduction measures.

### 7.3. Never Blindly Re-Import Delta Data

Pulling changes from the target database and copying them to source is another migration. It demands schema mapping, ordering, consistency, and conflict rules—no universal guarantee exists across Keycloak versions.

In particular, never copy credentials, sessions, or metadata across tables manually to "keep users from logging in again." Those objects carry security relationships a column copy cannot preserve.

If certain post-restore changes must be re-applied, use supported mechanisms, trusted sources, and per-impact verification. Some situations legitimately require users to re-authenticate or re-enroll per procedure.

## 8. Security Changes That Must Not Be Forgotten

### 8.1. Revoked Permissions Can Return

Backup P0 may hold admin permissions revoked at P1. Restoring P0 brings them back unless reconciled before opening access.

Inventory sensitive post-recovery-point decisions:

```text
Accounts disabled or deleted per procedure
Revoked roles/groups and administrative privileges
Compromised/rotated credentials or keys
Modified IdP links and client trust
Consents/grants/sessions requiring revocation
Processed personal data requests
```

Reconciliation sources must be authoritative and protected. Audit records inside the restored database also roll back in time; know which independent event/evidence stores retain post-P0 changes.

### 8.2. Restore Does Not Delete Already-Issued Tokens

An access token may sit inside clients or APIs. For JWTs validated locally by APIs, changing Keycloak's database does not directly alter token payloads or acceptance policies at those APIs.

This follows from distributed validation: check signatures, issuer, audience, expiry, and revocation/state-check mechanisms the verifier actually uses. Token revocation specs likewise separate token management from propagating revocation state to resource servers; see [RFC 7009: Implementation Note](https://www.rfc-editor.org/rfc/rfc7009#section-3).

Never promise "restoring invalidates all post-upgrade tokens." When emergency access revocation is needed, coordinate across relying parties using tested mechanisms. Swapping keys alone is also not a universal instant kill switch when verifiers cache keys and hold independent trust rules.

### 8.3. Old Credentials Do Not Become Safe Again

If a password, client secret, or private key was compromised, restoring a backup containing it does not cleanse it. Execute rotation/revocation and update relying parties.

If an external credential changed after P0, the restored source bundle may fail to connect. Service restoration may require supplying current or newly issued credentials while blocking resurrection of revoked values.

These decisions underscore why identity rollback needs both functional and security verification—not merely database startup success.

## 9. Blue/Green and Dual Databases Do Not Eliminate State Problems

### 9.1. Two Server Sets Sharing One Database

If blue and green connect to one database, green's migration can alter data blue depends on. Switching routing back to blue does not revert the database.

Use this pattern only within documented compatibility limits for the exact version/config pair. Deployment colors and load balancer switches do not create a data isolation layer.

### 9.2. Two Independent Databases

A cloned database aids rehearsals or preserves source state. Yet if both sides accept writes, data diverges: the same user changes a password on one side, loses a role on the other, or client secrets differ.

When switching routes back, define which side is authoritative and how changes on the other side are handled. No generic automatic merge exists just because two databases originated from the same Keycloak backup.

To use this pattern, build supported write-ownership, synchronization if any, cutover, and verification plans. Never assume an aging clone remains an "up-to-date" source environment without an active mechanism.

### 9.3. Isolate Writers During Recovery

During restore, block unintended nodes or jobs from connecting and altering the restoring database. Check autoscaling, Operator/GitOps reconciliation, scheduled jobs, and automation—not just visible pods.

Post-restore, verify every component's live endpoint before opening. A target-version node accidentally restarting and pointing at the freshly restored source database can re-trigger the exact changes the team just worked to remove.

## 10. Choosing Fix Forward vs. Restore

### 10.1. Use Predefined Conditions

| Situation | Path to Evaluate | Required Evidence |
|---|---|---|
| Data untouched; artifact/config error | Stop target, continue matching source bundle | Confirm database untouched and writers controlled |
| Migrated; traffic not yet opened | Fix forward or restore P0 | Migration state, remaining time, fix confidence |
| New writes accepted; clearly fixable defect | Fix forward may minimize data loss | Supported fix, test coverage, strict timebox |
| Severe new-data defect or unclear fix | Restoring clean bundle may fit | Recovery point, lost/resurrected state impact, restore feasibility |
| Signs of intrusion | Coordinate incident response and recovery | Clean point, preserved evidence, keys/permissions to rotate |

This table structures assessment rather than replacing contextual judgment. No blanket rule like "always roll forward" or "always restore immediately" fits all incidents.

### 10.2. Set a Decision Deadline from Measured Recovery Time

Suppose service must return by 22:00. Rehearsals show 25 minutes to restore, 15 minutes to verify, and a 5-minute buffer. Under those assumptions, the latest restore decision deadline is 21:15.

```text
Latest decision deadline
= Target service restoration time
  - Time to restore and stand up compatible bundle
  - Time to verify/open traffic
  - Chosen buffer
```

Keep troubleshooting until 21:40 before starting restore, and having a backup still misses the original commitment. Measurements must include acquiring permissions/keys, provisioning infrastructure, updating endpoints, and running security reconciliations.

Update deadlines from rehearsals matching production data scale rather than timing tiny test databases.

### 10.3. Designate Decision Authority and Data Sources

Runbooks must identify who decides direction, who operates the database, who tests Keycloak, and who signs off for critical integrations/tenants.

Decision-makers need visibility into data state, new changes, remaining time, and option confidence. A report showing only CPU, startup logs, and pod status is insufficient for this call.

## 11. Verifiable Recovery Framework

### 11.1. Before Starting

- Confirm restore rationale and selected data point.
- Lock down all write sources and preserve relevant failure-state evidence.
- Verify backup/log chain, integrity, and decryption capability.
- Lock compatible artifact/config/feature/provider bundle.
- List permission, secret, and trust changes requiring reconciliation.

Never overwrite the sole valid backup with an unverified snapshot. Evidence and backup retention rules must be established prior to incidents.

### 11.2. Execute per Engine and Topology Runbook

High-level sequence:

1. Isolate write paths into the target recovery environment.
2. Restore the database to the selected point using supported mechanics.
3. Stand up the compatible source bundle and dependencies.
4. Verify actual connections point to the chosen database/endpoints.
5. Reconcile security changes and external non-database state.
6. Run mandatory tests before reopening traffic.
7. Monitor post-open and track follow-up data impacts.

These are not generic restore commands. Real runbooks must specify exact resource names, privileges, and environment constraints while protecting sensitive values.

### 11.3. Criteria for Reopening the Identity Platform

| Area | What Must Be Proven |
|---|---|
| Software/data bundle | Exact release, artifacts, config, and restore point match |
| Access | Hostname, proxy, TLS, and endpoints accurate |
| Authentication | Representative login, MFA, and recovery follow policy |
| Tokens/protocols | OIDC/SAML, refresh/logout, and trust match |
| Authorization | Roles/groups, delegated admin, and tenant isolation accurate |
| Sensitive changes | Revoked permissions/credentials not unintentionally resurrected |
| Integrations | Federation, IdPs, SMTP, and automation match current state |
| Operations | New nodes/failover, observability, and alerting work |
| Delta data | Scope of lost/reconciled data documented and owned |

Never accept "database restore completed" or "green health" as the sole bar. Recovery requires proving functionality and authorization across committed flows.

## 12. Applied Exercise

A team upgrades Keycloak from S to T. Twenty minutes after migration completes and traffic opens, a group of SAML clients fails to log in. During those 20 minutes, passwords were changed, an admin account was disabled, and an external IdP rotated its secret. The rollback plan says only "revert to image S"; the latest backup sits prior to migration.

**Task:** Explain why the plan is inadequate and what additional information is needed to choose next steps.

**Analysis Guide:**

1. Identify schema/data changes and any supported compatibility paths; never point S at a migrated database by assumption.
2. Investigate the SAML root cause and feasibility of fixing forward within the set timebox.
3. Verify the backup point, source bundle, restore/verification duration, and data-loss impact.
4. Inventory password changes, admin privilege changes, and other post-backup deltas from trusted sources.
5. If restoring, ensure the disabled account does not regain privileges before reopening service.
6. Reconcile current IdP secrets; never expect old backed-up values to remain valid.
7. Evaluate tokens/sessions at Keycloak and relying parties without promising automatic revocation of external state.
8. Verify SAML, OIDC, MFA, authorization, and affected tenants after executing the chosen path.

A trustworthy rollback plan identifies the **state bundle to restore**, **what is lost or must be reconciled**, **executable duration**, and **how security is proven post-recovery**. Database rollback limits do not render backups useless; they compel upgrade decisions to account for data and trust relationships before the very first migration begins.

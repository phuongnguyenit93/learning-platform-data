# Reconciling Liquibase History with Application Versions

## 1. Why Reconcile These Two Types of Versions?

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, Liquibase manages schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history. Operations also require verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. A common operational question is: **which version of the application is running, and to what state has the database been migrated so that version can operate safely?**

These two pieces of information are related but not identical:

- **Application version** describes the deployed artifact/code, typically a semantic version, build number, commit SHA, or image digest.
- **Liquibase history** describes which changesets have been processed on a specific database, along with their identity and execution metadata.

For example, **customer-service 3.8.0** might require changesets **DB-401** through **DB-417**. A staging database might already have **DB-420** from an experimental branch, while production is still at **DB-414**. Thus, the exact same application version can encounter different schema states across two environments.

Conversely, a database may already have applied all migrations for a new application version, while some replicas are still running the old binary during a rolling deployment. If a migration breaks backward compatibility, those older replicas can fail even though Liquibase reported a successful update.

This lesson explains how to link release metadata with **DATABASECHANGELOG**, determine the required changeset set for an application version, detect history divergence, and control compatibility during multi-version deployments. The core principle is **reconciling with evidence from artifacts, deployments, and the database**, rather than inferring the application version from a changeset count or a single trailing history row.

## 2. Application Version and Schema Version Are Separate Axes

Do not assume application 3.8.0 equals schema version 3.8.0. An application release can:

- Make no database changes.
- Add one or more changesets.
- Change only read/write logic while keeping the schema intact.
- Require migrations to be deployed prior to rollout.
- Stay compatible with multiple schema states during a transition period.
- Split schema changes across multiple releases to support rolling deployments.

Similarly, the schema may advance before a new binary is deployed. For instance, a pipeline runs a migration job first and rolls out the application afterward. During that window, the schema is already in the new state while old instances are still serving traffic.

| Concept | Represents | Source of Evidence |
|---|---|---|
| Application version | Application code/artifact | Build metadata, image tag/digest, commit SHA, deployment record |
| Changelog version | Packaged changelog set | Root changelog, commit/artifact, release manifest |
| Database migration history | Changesets actually recorded by Liquibase | DATABASECHANGELOG |
| Schema state | Existing structure and data | Catalog/metadata, reconciliation queries, schema diff |
| Deployment event | A specific deployment run | CI/CD run, release system, audit log |

No single source completely replaces the others. DATABASECHANGELOG can prove that a changeset was recorded, but it does not tell you which binary is running. Build metadata identifies the binary, but does not prove the database received the migration.

### 2.1. One Release May Support Multiple Schema States

During a safe rollout, the new application often needs to run against both the pre-migration schema and post-migration schema, or at least follow a well-defined deployment order.

For example:

- Application 3.7 reads the **customer.name** column.
- A migration expands the schema by adding **customer.display_name** while keeping the old column.
- Application 3.8 can read the new column while continuing to support legacy data during the transition.
- Only after all instances and consumers have switched over does a later release drop the **name** column.

Therefore, do not enforce a simplistic rule like "app version equals schema version." Define a **compatible schema range** for each application version.

## 3. What Does DATABASECHANGELOG Record?

Liquibase typically uses the **DATABASECHANGELOG** table to record changesets processed on a database. Common columns include:

| Column | Meaning |
|---|---|
| ID | Changeset ID |
| AUTHOR | Changeset author |
| FILENAME | Logical path of the changelog |
| DATEEXECUTED | Timestamp when Liquibase recorded execution |
| ORDEREXECUTED | Recorded execution order |
| EXECTYPE | Execution type such as EXECUTED, MARK_RAN, or RERAN |
| MD5SUM | Stored checksum for the changeset |
| TAG | Tag recorded in history |
| CONTEXTS / LABELS | Associated contexts/labels, if stored by the version and configuration |
| DEPLOYMENT_ID | Deployment identifier in versions that support it |

Table structure, data types, and columns may vary by Liquibase version, custom metadata table/schema names, and DBMS. Before writing audit queries, verify the actual table structure on the target database.

### 3.1. Changeset Identity

Liquibase identifies a changeset by the tuple:

```text
(id, author, logical changelog file path)
```

The checksum validates the contents of an already-identified changeset; it does not replace identity. If moving a file alters its logical path, the same ID and author can still be treated as a different changeset.

When reconciling history across environments, always examine **ID**, **AUTHOR**, and **FILENAME** together. Do not compare only IDs or filenames visible in Git.

### 3.2. DATABASECHANGELOG Does Not Store Application Versions by Default

A common misconception is looking for an `APP_VERSION` column in DATABASECHANGELOG. This table primarily manages changeset history; it is not a complete registry of rolled-out application binaries.

If you need to know which application version deployed alongside a migration, link Liquibase data with separately managed release/deployment metadata. Do not add custom columns or alter Liquibase-managed metadata tables just to store application versions.

## 4. Collecting Application Versions from Artifacts

The application version should be generated at build time and bound to an immutable artifact. Typically required metadata:

- Service/application name.
- Semantic version or release version.
- Git commit SHA.
- Build number or pipeline run ID.
- Artifact checksum or OCI image digest.
- Build timestamp.
- Root changelog path and changelog artifact version.
- Liquibase version and corresponding DBMS/driver versions when useful for auditing.

Example metadata in a `build-info` file:

```properties
build.name=customer-service
build.version=3.8.0
build.artifact=customer-service
build.group=com.example.platform
```

Spring Boot Actuator can expose build information if the artifact is built with `build-info` metadata and the **info** endpoint is configured. Some projects add Git commit/branch details via plugins or build separate manifests. Secure endpoints according to policy; do not expose internal details publicly beyond authorized scopes.

### 4.1. A Version Tag Is Not Enough to Identify an Artifact

An image tag like **customer-service:3.8.0** can be overwritten if the registry permits it. For accurate traceability, also record the image digest or artifact checksum.

Two builds with the same version label from different commits can contain different changelogs. Hence, deployment records must identify the actual artifact, not just a user-assigned version string.

### 4.2. Keeping the Changelog in the Same Release Artifact

If the application packages changelogs on its classpath, the application artifact and changelog must be linked. If a migration job is built separately, the release manifest must specify which migration artifact belongs to which application release.

Never run migrations from a developer's working tree or floating branch and then deploy a different image. During a production investigation, you must be able to retrieve the exact changelog used in that deployment.

## 5. Creating a Release Manifest Linking Applications and Changesets

A release manifest can describe the relationship between an application artifact and its expected migration set. This is metadata managed by the pipeline or release system; it is not a mandatory Liquibase table.

Illustrative YAML example:

```yaml
release:
  service: customer-service
  applicationVersion: 3.8.0
  gitCommit: 8c2d91a
  imageDigest: sha256:example-digest
  changelog:
    root: db/changelog/db.changelog-master.yaml
    artifactVersion: 3.8.0
    expectedChangesets:
      - id: DB-401-add-customer-email
        author: platform-team
        file: db/changelog/changes/DB-401-add-customer-email.yaml
      - id: DB-417-add-customer-status
        author: platform-team
        file: db/changelog/changes/DB-417-add-customer-status.yaml
  database:
    engine: PostgreSQL
    supportedSchemaRange:
      minimum: customer-schema-3.7
      target: customer-schema-3.8
```

This example illustrates the data structure only; schema milestone names and changeset lists must be generated from the actual release. Do not derive the expected changeset list merely by filtering filenames or comparing numeric IDs.

The manifest can be generated at build time or during release preparation. Version-control it, verify integrity if policy requires, and store it alongside the deployment record.

### 5.1. A Manifest Should Contain Two Kinds of Information

1. **Artifact identity:** application version, commit, image digest, changelog root, Liquibase version.
2. **Database expectations:** required changesets, schema milestones, compatible schema range, and data migration requirements.

A useful manifest must help answer: "Which artifact was deployed?" and "What database state does this artifact require?" It should not merely list a generic version number.

## 6. Determining Which Changesets an Application Version Requires

There are several ways to manage this mapping.

### 6.1. Mapping via Release Manifest

The pipeline records the expected changesets for the release, with each changeset identified by ID, author, and logical path. This is explicit when releases require auditing or span multiple branches.

The advantage is being able to compare the expected set against actual history. The drawback is that the manifest must stay synchronized with the changelog; if maintained manually, it can go stale.

### 6.2. Mapping via Schema Milestone/Tag

A tag can mark a Liquibase history milestone, such as **customer-schema-3.8**. Tags help operations name schema states by release or milestone.

However, a tag alone does not prove which application version is running. A database can be tagged before the application rollout completes; an application can also be compatible with multiple tags/schema states.

Use tags as schema milestones, and link tags to application releases in the manifest or deployment record.

### 6.3. Mapping via Commit/Changelog Artifact

If the changelog is packaged with the artifact, the commit and digest pin down the exact migration source. You can compare the artifact's root changelog with database history using Liquibase tools and metadata queries.

This reduces reliance on a manually declared version field, though you still need rules to determine which changesets are mandatory for a release.

## 7. Querying Liquibase History for Reconciliation

The following read-only query helps inspect recent changesets:

```sql
SELECT ID,
       AUTHOR,
       FILENAME,
       DATEEXECUTED,
       ORDEREXECUTED,
       EXECTYPE,
       MD5SUM,
       TAG
FROM DATABASECHANGELOG
ORDER BY ORDEREXECUTED DESC, DATEEXECUTED DESC;
```

This query is an example using default table/column names. Confirm the schema, table name, existing columns, and actual DBMS syntax before running it. Do not modify metadata tables via SQL to force results to match a release manifest.

### 7.1. Comparing Expected Changesets with Actual History

For each changeset in the manifest, check:

- Is there a record in DATABASECHANGELOG?
- Do ID, author, and logical file path match?
- Does the checksum match the released artifact?
- Does EXECTYPE align with release policy?
- Was execution time earlier than when the new application began receiving traffic?
- Were any unexpected changesets outside the expected set also executed?

If a changeset is recorded as MARK_RAN, inspect the reason and precondition; do not automatically treat it as equivalent to SQL having executed like EXECUTED. For RERAN, understand `runOnChange`/`runAlways` and history behavior in your Liquibase version.

### 7.2. Timestamps and Order Do Not Replace Identity

ORDEREXECUTED and DATEEXECUTED are helpful for sorting history. However, do not conclude "all changesets before order 120 belong to app 3.8." Environments may have different histories, tags, baselines, environment-specific changesets, or interleaved deployments.

Always tie order/timestamps to specific identities and artifacts.

## 8. Using Liquibase Commands to Check Current State

Several commands are helpful in operational workflows:

```bash
liquibase validate
liquibase status --verbose
liquibase history
liquibase update-sql
```

- **validate** checks changelog validity according to checks supported by Liquibase.
- **status --verbose** reports pending changesets against the connected database and configuration.
- **history** displays deployed history according to version capabilities.
- **update-sql** generates the planned SQL for pending changesets without executing an update.

Commands must run with the exact root changelog, URL, credentials, schema, context, label, parameters, driver, and Liquibase version of the release. Different configurations can select a different set of changesets.

Do not use `status` alone to conclude the database is compatible with an application version. Pending changesets may be migrations meant for the next release, context-specific migrations, or changes not yet approved for that environment.

### 8.1. Previews Do Not Replace Schema and Data Verification

`update-sql` shows planned SQL, but does not prove current data satisfies preconditions or that the migration will succeed in production. You still need schema/data checks and testing on a representative database.

If a release requires a specific changeset but `status --verbose` does not list it, investigate whether the changeset already ran, was filtered out by context/label/dbms, was identified under a different identity, or was omitted from the root changelog.

## 9. Using Tags as Schema Milestones

Liquibase supports tagging database history. CLI example:

```bash
liquibase tag --tag=customer-schema-3.8
```

Another approach is using the **tagDatabase** change type in a changelog following your version's syntax. Tags are useful for marking a schema milestone after a group of changesets has been applied.

Changelog example:

```yaml
databaseChangeLog:
  - changeSet:
      id: DB-417-add-customer-status
      author: platform-team
      changes:
        - addColumn:
            tableName: customer_account
            columns:
              - column:
                  name: status_code
                  type: varchar(20)
  - changeSet:
      id: DB-418-mark-schema-3-8
      author: platform-team
      changes:
        - tagDatabase:
            tag: customer-schema-3.8
```

A tag is a schema history milestone, not the running application version. If a deployment stops after the migration but before application rollout, the database may already bear tag 3.8 while all running instances are still app 3.7.

For accurate reconciliation, release records should store both the tag/schema milestone and the application deployment state.

## 10. Building an Application–Schema Compatibility Matrix

A compatibility matrix describes which application versions can work with which schema states.

Example:

| Application | Schema 3.7 | Schema 3.8-expand | Schema 3.8-contract |
|---|---:|---:|---:|
| App 3.7 | Yes | Yes | No |
| App 3.8 | Conditional | Yes | Yes |
| App 3.9 | Unsupported | Yes | Yes |

This is an illustrative example. Each cell must be grounded in actual testing and application contracts, never guesswork.

### 10.1. Why Is a Compatibility Range Needed?

During a rolling deployment, old and new applications may run simultaneously. If a migration drops an old column as soon as the new app starts, old instances can break. A compatibility range helps determine which schemas are safe during the transition.

One way to represent this in a manifest:

```yaml
application:
  version: 3.8.0
databaseCompatibility:
  minimumSchema: customer-schema-3.7
  maximumSchema: customer-schema-3.8-expand
requiredSchemaMilestone:
  - customer-schema-3.8-expand
```

Milestone names are illustrative only. Once a new schema contracts and drops old structures, the compatibility range of older apps must exclude that state.

### 10.2. Do Not Rely Only on Version Strings

A version string may bump without any migration change, or the schema may be updated independently. The matrix must describe concrete requirements such as mandatory columns, constraints, semantics, and data state. You can supplement with capability/schema marker checks instead of merely comparing version strings.

## 11. Expand–Migrate–Contract and Rolling Deployments

To let multiple application versions operate safely side by side, split breaking changes into stages:

```text
EXPAND
  Add new column/table, keep old structure
       |
       v
MIGRATE
  Backfill and reconcile data
  Deploy app compatible with both structures
       |
       v
CUTOVER
  Switch reads/writes to new structure
       |
       v
VERIFY
  Confirm no old consumers remain
       |
       v
CONTRACT
  Drop old column/table in a separate release
```

Example of renaming **customer.name** to **customer.display_name**:

1. Schema release A adds nullable `display_name`, keeping `name`.
2. App 3.8 reads/writes under compatible rules, optionally doing controlled dual-writes.
3. Backfill historical data and verify row counts/values.
4. Cut over all consumers to the new column.
5. Confirm old apps, jobs, reports, and integrations no longer read `name`.
6. A later release drops `name`.

### 11.1. Release Sequencing Must Be Explicitly Recorded

A deployment record should capture migration job start/end, final tag or changeset of the schema milestone, application rollout start/end, before/after app versions, when each replica switched versions, and smoke test/readiness results.

When an incident happens, operations will know both how far the database has progressed and which app versions are still running.

### 11.2. Dual-Writes Must Be Idempotent and Reconciled

If the application writes to both old and new columns, ensure both writes occur in the same transaction or have a safely retryable synchronization mechanism. If written as two independent operations, one may succeed while the other fails.

Include metrics/logs to detect discrepancies, rules for handling failed records, and checkpoints for backfills. Never contract old structures just because the migration job finished; verify all consumers have switched over.

## 12. Reconciling History During a Rolling Deployment

Suppose there are three replicas:

| Replica | Application version | Status |
|---|---|---|
| Pod A | 3.7.4 | Serving |
| Pod B | 3.8.0 | Ready |
| Pod C | 3.8.0 | Starting |

The database has run changeset DB-417 to add the new column. This can be a valid state if app 3.7.4 remains compatible with the expand schema. If changeset DB-418 dropped the old column at that moment, Pod A could fail.

Release state must be observed at two levels:

1. **Database state:** changeset set, schema milestone, data.
2. **Fleet state:** running app versions and rollout status.

Do not look at just one pod or one version dashboard. Confirm all critical instances/workers/consumers have switched before running a contract migration.

### 12.1. Multiple Services Sharing a Database

If multiple services share a database, one service's application version cannot represent all consumers. The compatibility matrix must list every service, batch job, ETL, and integration using the object being modified.

A migration may be compatible with `customer-service` 3.8 while breaking `reporting-job` 2.4. Require confirmation from each consumer's owner before dropping or changing schema semantics.

## 13. Detecting History Divergence Between Application and Database

### 13.1. New App Deployed but Mandatory Changesets Have Not Run

For example, app 3.8 queries column `status_code`, but DATABASECHANGELOG lacks the changeset creating that column. Causes may include a skipped migration job, disabled Liquibase, wrong root changelog, or filtered changesets.

Actions:

1. Halt rollout/traffic if the app is incompatible with the current schema.
2. Verify the target database and root changelog.
3. Run `status --verbose` with the exact configuration.
4. Compare expected changesets in the manifest against actual history.
5. Inspect the actual schema and SQL preview.
6. Run the migration through an approved workflow, then run post-checks.

### 13.2. Old App Running While Schema Has Already Contracted

If the schema has already dropped a column or table that the old app still uses, restore compatibility via a pre-designed compensating migration or rollback. Do not manually re-add an empty column to let the app limp along if semantics or data changed.

### 13.3. Right App Version but Different Changelog Artifact

Two artifacts both labeled version 3.8.0 from different commits or digests can contain different changesets. Compare image digests, build metadata, commits, and changelog artifacts—not just version strings.

### 13.4. History Contains Changesets Outside the Manifest

The database may have received a hotfix, operational migration, or changeset from another branch. Identify the source, approver, compatibility, and impact before proceeding. Never delete history rows to make the actual set match the expected set.

### 13.5. History Matches but Actual Schema Has Drifted

A DBA or out-of-band script may have modified objects after a migration. History still shows the changeset ran, yet the current schema differs. Use schema diffs or metadata/data inspections to detect drift; never treat history as a live schema snapshot.

## 14. Distinguishing Drift, Pending Migrations, and Version Mismatches

| Phenomenon | Meaning | Evidence to Inspect |
|---|---|---|
| Pending changeset | Current changelog contains unapplied changes | `status --verbose`, root changelog, and filters |
| Checksum mismatch | Content of an identified changeset disagrees with history | Logs, checksums, artifact, and commit |
| Identity mismatch | ID/author/logical path differs from history | FILENAME and changelog path |
| Schema drift | Actual structure differs from expected/historical state | `diff`, catalogs, and schema audits |
| App/schema incompatibility | Running app requires a different schema than current state | Compatibility matrix, runtime errors, and release manifest |
| Release artifact mismatch | Deployed artifact differs from tested/approved artifact | Image digest, commit, pipeline run |
| Partial migration | Part of a changeset/DDL applied before failure | Logs, history, and actual schema/data |

These phenomena can occur simultaneously. For instance, a new app might be running against a drifted schema while a changeset is also pending. Classify each issue before choosing a fix.

## 15. Release Ledger: Recording Application Deployments

If you need to trace which app version ran alongside which migrations, store deployment metadata in a separate release/audit system or a purpose-built application table. Do not turn DATABASECHANGELOG into an application release management table.

A release record can include:

| Field | Example |
|---|---|
| Service | customer-service |
| Application version | 3.8.0 |
| Commit | 8c2d91a |
| Image digest | sha256:... |
| Environment | staging |
| Deployment ID | deploy-2026-11-20-042 |
| Migration artifact | customer-service-db-3.8.0 |
| Liquibase version | pinned version |
| Schema milestone | customer-schema-3.8-expand |
| Migration started/finished | timezone-aware timestamp |
| Expected changesets | manifest or artifact reference |
| Actual result | success/failed/partial |
| Approval | release/change reference |

### 15.1. If Storing the Release Ledger in the Database

You can design a separate table owned by the application or release platform, such as `application_release_audit`. This table needs explicitly managed schema, retention, write permissions, and semantics. Do not arbitrarily add columns to Liquibase metadata tables.

If release records are written by a changeset, distinguish whether that record is part of the database migration or an application rollout event. Those two events have different timestamps and states. A deployment system may need to record completion only after the app rollout finishes.

### 15.2. Avoid Recording Application Version Too Early

If you record "app 3.8.0 deployed" right before rollout starts, the record becomes inaccurate if rollout fails. It is better to record events with status STARTED, SUCCEEDED, FAILED, or PARTIAL in the release ledger/audit system, along with timestamps and deployment ID. Update the final state only after rollout and post-checks truly complete.

## 16. Operating When Migrations Are Run by Spring Boot

Spring Boot can run Liquibase during application context initialization via the integrated `SpringLiquibase` bean.

Example:

```yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
```

In this model, application startup and migration are directly coupled. If Liquibase errors, context initialization normally fails. However, that does not mean the database is unchanged: earlier changesets may have already committed.

Operationally, record which artifact/version launched Liquibase, database URL/schema, root changelog and contexts/labels, changesets started/finished and errors, each instance's application version, and when the instance became ready.

### 16.1. A Separate Migration Job Decouples the Two Lifecycles

For multi-replica systems or workflows requiring approval, you can run a standalone migration job before rolling out the application:

```text
Build application + migration artifact
              |
              v
Validate / preview / test
              |
              v
Run Liquibase migration job
              |
              v
Verify DATABASECHANGELOG + schema
              |
              v
Record schema milestone
              |
              v
Roll out application version
              |
              v
Verify fleet version + readiness
              |
              v
Record deployment success
```

When choosing this pattern, the runtime application can disable Liquibase auto-run via profiles. However, the pipeline must guarantee the migration job succeeds prior to rollout and no alternative deployment path bypasses it.

## 17. Application Rollback Does Not Equal Database Rollback

When a new release fails, teams may roll back the application binary to an older version. The database may remain on the newer schema because the migration was already applied earlier.

If the schema migration followed the expand pattern and preserved backward compatibility, the old app can run against the new schema. This is why the expand–migrate–contract strategy is valuable: rolling back the app usually does not require rolling back the database immediately.

If the schema already contracted or changed semantics in a breaking way, app rollback can fail. Evaluate:

- Which tables/columns does the old app require?
- Does the current schema still retain those objects?
- Was data transformed or deleted?
- Could DDL rollback lose newly written data?
- Can a forward fix be deployed faster?
- Are backups/PITR or mappings available to restore data?

Never run a database rollback simply because an application deployment rolled back. Determine schema state and compatibility first.

### 17.1. Rollback Can Make History Differ from a Release Manifest

A database may have run migrations for app 3.8, after which the application binary reverted to 3.7. That does not mean Liquibase history should be deleted. The deployment record should reflect that app 3.7 is running against schema milestone `3.8-expand`, provided that pairing is supported.

Database history reflects applied schema changes; the release ledger reflects application rollouts. Keep the two timelines separate but linked via deployment ID/artifact.

## 18. Pre- and Post-Release Reconciliation Workflow

### Before Release

1. Verify application artifact version, commit, and image digest.
2. Verify migration artifact/root changelog for the same release.
3. Identify expected changesets and schema milestone.
4. Read actual history from the target database.
5. Run `validate`, `status --verbose`, and SQL preview with the exact filters.
6. Check for schema/data drift and preconditions.
7. Verify compatibility with all currently running app versions.
8. Review rollback/forward-fix plans and backups.

### During Release

1. Record the deployment ID and migration-started event.
2. Run migrations through one clearly owned mechanism.
3. Monitor logs, locks, and changeset durations.
4. If a failure occurs, halt rollout and inspect partial application.
5. After migration succeeds, reconcile actual history and schema.
6. Only then roll out the application if the workflow requires migration-first.

### After Release

1. Verify the version across all replicas/workers/consumers.
2. Verify readiness and smoke tests.
3. Reconcile the expected/actual changeset sets.
4. Record the schema milestone and application deployment result.
5. Confirm no old consumers remain before running a contract migration.
6. Archive manifests, logs, and audit records for traceability.

## 19. Common Operational Pitfalls

| Symptom | Possible Cause | Remediation |
|---|---|---|
| App 3.8 fails with missing column despite release deployed | Migration didn't run, ran on wrong DB, or was filtered out | Verify URL, root changelog, `status`, and schema |
| DATABASECHANGELOG is ahead of running app | Migration job ran prior to rollout or app rolled back | Check compatibility matrix and deployment events |
| Same app version behaves differently across DBs | Different history/branch/artifact or drift | Compare digests, manifests, identities, and schemas |
| Changelog history matches but app still fails | Schema drift, bad data, or different app mapping | Inspect catalog/data and artifact |
| Schema tag matches but app not rolled out | Tag was written in pre-rollout migration step | Inspect deployment state separately |
| Pending changesets outside the release | Newer root changelog, different context/filter, or wrong branch | Compare artifact and manifest; do not update blindly |
| Checksum mismatch | Executed changeset was edited or version differs | Reconcile artifact/commit; preserve history |
| Some replicas fail after contract migration | Old replicas still expect old schema | Coordinate rollout and verify consumers before contracting |
| App rolled back but DB did not roll back | Two processes have independent lifecycles | Verify app/schema compatibility before acting |
| Multiple services share a schema | Only one service's version was checked | Build matrix covering every consumer |
| Deployment record shows success while migration failed | Record written too early or lacks intermediate states | Emit STARTED/FAILED/PARTIAL/SUCCEEDED events accurately |
| History shows MARK_RAN while app expects object to exist | Changeset was marked without verifying actual effect | Inspect schema and baseline conditions; do not read EXECTYPE alone |

## 20. Lab Exercise: Reconciling a Release with Database History

**Scenario:** `customer-service` is preparing to release 3.8.0. The release manifest requires two changesets `DB-401` and `DB-417`, along with schema milestone **customer-schema-3.8-expand**. There are three environments: dev, staging, and production.

### Step 1. Identify the Artifact

Record application version, commit, image digest, changelog root, Liquibase version, and migration artifact. Confirm the changelog inside the artifact matches the reviewed commit.

### Step 2. Fetch Actual History

On each authorized lab/environment database, query DATABASECHANGELOG and record ID, AUTHOR, FILENAME, MD5SUM, EXECTYPE, timestamps, and tags. Do not modify records.

### Step 3. Compare Expected vs. Actual

Build a table:

| Changeset | Manifest | Dev | Staging | Production |
|---|---|---|---|---|
| DB-401 | Required | EXECUTED | EXECUTED | EXECUTED |
| DB-417 | Required | EXECUTED | EXECUTED | Pending |

This shows production has not yet reached the required changeset set. Before rolling out app 3.8.0, determine why and run the migration through an approved process.

### Step 4. Verify the Schema Milestone

Check the tag/schema state on each database. Do not use a tag in place of checking actual changesets or schema. If the tag exists while DB-417 is missing, investigate why the history milestone disagrees with the manifest.

### Step 5. Verify Compatibility

Assume app 3.7.4 is running in production. Confirm changeset DB-417 only adds a nullable column and app 3.7.4 is compatible. If the migration drops an old column, halt rollout and design expand–migrate–contract phases.

### Step 6. Run Migration and Post-Checks

Run the migration job with the approved artifact, then inspect history, schema, and data. Next, roll out app 3.8.0, confirm every replica switched versions, and record deployment success.

### Step 7. Simulate a Rollout Failure

Let the migration succeed, then intentionally make one app 3.8.0 replica fail readiness. Record database state and application fleet state. Perform a binary rollback to 3.7.4 if compatibility allows, keep Liquibase history faithful to reality, and log the failed/rollback deployment event.

**Completion criteria:** explain why application version does not equal schema version; reconcile expected/actual changesets by identity; determine schema compatibility during rolling deployments; keep history and release records accurate when a rollout fails.

## 21. Checklist for Reconciling Application Versions and Liquibase History

- [ ] Application artifact has traceable version, commit, and digest.
- [ ] Changelog/migration artifact is linked to the exact application release.
- [ ] Root changelog and Liquibase version are recorded.
- [ ] Expected changesets are identified by ID, author, and logical path.
- [ ] Actual history is read from the exact target database/schema metadata.
- [ ] Checksums and EXECTYPE are verified, not just changeset counts.
- [ ] `validate`, `status --verbose`, `history`, and SQL preview run with the exact configuration.
- [ ] Tags are used as schema milestones, not treated as application versions.
- [ ] Actual schema and data are inspected to detect drift.
- [ ] A compatibility matrix exists for every running app version.
- [ ] Rolling deployments do not contract objects while old consumers remain.
- [ ] All services/workers sharing a database are included in the matrix.
- [ ] Migration job and application rollout share a linked deployment ID.
- [ ] The release ledger records STARTED/FAILED/PARTIAL/SUCCEEDED states at the right moments.
- [ ] Application rollback is evaluated independently from database rollback.
- [ ] Post-release checks verify all replicas, readiness, history, and schema.
- [ ] DATABASECHANGELOG records are never edited/deleted/marked manually to force versions to match.
- [ ] Manifests, artifacts, logs, and audit records are retained per policy.

**Conclusion:** reconciling Liquibase history with application versions means linking two independent timelines: the running artifact and the changesets applied to the database. DATABASECHANGELOG tells you identity, checksums, and migration status; build metadata and deployment ledgers tell you binaries, commits, and rollouts. Link them via release manifests, schema milestones, and deployment IDs, then verify compatibility between all running application versions and the actual schema. This approach catches missing migrations, schema drift, inconsistent artifacts, and risks during rolling deployments or rollbacks early.

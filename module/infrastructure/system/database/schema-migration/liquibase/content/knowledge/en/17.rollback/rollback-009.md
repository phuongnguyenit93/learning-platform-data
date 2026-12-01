# Coordinating Database Rollbacks with Application Versions

## 1. The Problem: Rolling Back the Database Is Not Rolling Back the System

When an application release causes errors, operations teams often want to revert quickly to the previous application version. Yet the new application may already have used new table structures, constraints, or data semantics. If you only redeploy the old application version, it may fail to read newly created data. If you only run a Liquibase rollback, the running application may lose tables or columns it requires.

For example, application version V1 reads and writes column <code>orders.legacy_status</code>. A migration adds <code>orders.status_code</code>, application V2 starts writing the new column, and later a changeset drops <code>legacy_status</code>. When a bug surfaces and the application is reverted to V1, the old application fails if the old column was dropped. Conversely, rolling back the database to drop <code>status_code</code> while V2 instances are still running causes V2 requests to fail and can destroy data newly written into the new column.

Therefore, the critical question is not merely **"Can Liquibase run the rollback command?"**, but **"After rollback, which application version still operates properly against the live schema and data?"**.

This lesson belongs to the **Rollback** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module scope covers managing schema and data changes with Liquibase via changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson focuses on **the compatibility contract between application and database throughout release, rollback, and recovery**.

After this lesson, you will be able to:

1. Distinguish application rollback, Liquibase rollback, transaction rollback, and data restore.
2. Design a compatibility matrix across application versions, schemas, and data formats.
3. Apply the expand–migrate–contract strategy to preserve a safe rollback window.
4. Determine the order of stopping traffic, switching application versions, and handling schema during an incident.
5. Plan tag/count rollbacks, test rollback SQL, and decide when to forward fix.
6. Embed safety criteria, changeset history, backups, and testing into Spring Boot or CI/CD pipelines.

## 2. Four Operations Commonly Lumped Together as "Rollback"

| Operation | What gets changed | What does it **not** automatically do? |
|---|---|---|
| **Application version rollback** | Switches image/JAR/config from V2 back to V1 | Does not revert schema and data back to V1's state |
| **Liquibase rollback** | Executes reverse changes to undo selected changesets | Does not deploy the old JAR or restore all transformed data |
| **DBMS transaction rollback** | Discards uncommitted operations in a DBMS-supported transaction | Does not reverse implicitly committed DDL or prior commits |
| **Database restore/PITR** | Recovers data/schema state from backups or transaction logs to a point in time | Does not coordinate app versions, clients, queues, or external systems |

Key differences to remember:

- Liquibase records changeset history in <code>DATABASECHANGELOG</code>; this table is **not a database backup**.
- The <code>DATABASECHANGELOGLOCK</code> lock coordinates Liquibase processes, yet **does not block all application requests** while waiting for a rollback.
- A change like <code>DROP COLUMN</code> may have a syntactic rollback via <code>ADD COLUMN</code>, yet lost data values do not automatically reappear.
- A committed <code>UPDATE</code> does not necessarily have an inverse; pre-change data must be saved if exact recovery is required.
- Some DBMSs allow transactional DDL; others trigger implicit commits. A plan relying solely on PostgreSQL's transactional rollback behavior can fail when ported to MySQL or Oracle.

**Conclusion:** system-wide rollback is a problem of **coordinating versions, data, traffic, and release procedures**, not running a single command.

## 3. Compatibility Contract Between Application and Schema

Consider four illustrative schema stages:

- **S1:** the <code>orders</code> table has <code>legacy_status</code>, no <code>status_code</code> yet.
- **S2:** both columns exist; <code>status_code</code> is nullable and legacy data is gradually transitioned.
- **S3:** <code>status_code</code> has mandatory constraints applied; <code>legacy_status</code> still remains during transition.
- **S4:** column <code>legacy_status</code> is removed once older applications have zero dependencies on it.

Applications are designed as follows:

- **A1:** reads/writes only <code>legacy_status</code>.
- **A2:** supports both columns; reads with transition logic and writes consistently per agreement.
- **A3:** reads <code>status_code</code> as primary source, yet can still operate while the old column exists.
- **A4:** uses only the new column and carries no code for the old column.

An **illustrative** compatibility matrix, not an automatic Liquibase rule:

| Application version | S1: old column | S2: both columns, nullable | S3: new column required, old remains | S4: new column only |
|---|---|---|---|---|
| A1 — old column only | Yes | Yes, if changes do not break old behavior | Conditional: A1 writes must not violate new constraints | **No** |
| A2 — transition-capable | No if new column is required | Yes | Yes if writer satisfies constraints | No if code still needs old column |
| A3 — uses new column | No | Yes once data is ready | Yes | Yes if no old-column dependency remains |
| A4 — new column only | No | Conditional on data | Yes | Yes |

In this table, "Yes" holds only when queries, privileges, data types, business values, and write flows are all compatible. Never infer compatibility simply because an ORM boots or one UI page loads successfully.

### 3.1. Read Compatibility Differs from Write Compatibility

An A1 application might read schema S3 without errors, yet if it creates a new order filling only <code>legacy_status</code> while <code>status_code</code> has NOT NULL, writes will fail. That is **read-compatible but write-incompatible**.

When reviewing rollback readiness, evaluate at least four operation types:

1. Reading records created before the migration.
2. Reading records created by the new application.
3. Writing/updating records from the old application after reverting.
4. Background jobs, reports, triggers, batches, and external integrations still accessing the database.

If enum values, currency semantics, or key relationships changed, data valid under A3 may lose meaning for A1 even though both versions share the same column name.

### 3.2. The Matrix Must Be Proven by Testing

Do not populate the matrix by guesswork. Cases inside the **intended rollback window** must undergo integration testing with:

- The migrated schema.
- Old and new application builds.
- Old data, new data, and boundary data.
- Core read/write paths, background jobs, and direct SQL queries.
- Feature flag configs and actual ORM column mappings.

A release contract should state explicitly: "A1 can run on S2 during the transition window" rather than making a vague claim that "the migration is backward-compatible."

## 4. Foundational Principle: Expand First, Contract Later

The standard strategy to preserve an application rollback path is **expand–migrate–contract**:

~~~text
S1 + A1
  |
  | Expand: add new column without breaking old column
  v
S2 + A1
  |
  | Deploy transitional application
  v
S2 + A2
  |
  | Backfill + verify data
  v
S2 + A3 (only when data is ready)
  |
  | Enforce constraints within approved window
  v
S3 + A3
  |
  | All old versions retired and rollback window closed
  v
S4 + A4 (Contract)
~~~

A single phase may span multiple releases days or weeks apart. **Do not bundle schema expansion, app cutover, data cleanup, and old-column deletion into a single release if fast application rollback is still required.**

### 4.1. Expand: Migrations Must "Tolerate" the Old Application

YAML example adding a new column compatibly:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 101-add-orders-status-code
      author: db-team
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: orders
        - not:
            - columnExists:
                tableName: orders
                columnName: status_code
      changes:
        - addColumn:
            tableName: orders
            columns:
              - column:
                  name: status_code
                  type: varchar(24)
      rollback:
        - dropColumn:
            tableName: orders
            columnName: status_code
~~~

Here the new column is nullable and does not require A1 to write new data. A1 can normally keep running on S2 if existing queries retain their semantics. However, the <code>dropColumn</code> rollback example is only a **DDL reversal**. If A2 or A3 already wrote data into the new column, running that rollback will wipe data. Thus, during an application incident, **keeping the new column and rolling back the application** is usually far less destructive than immediately rolling back the schema.

### 4.2. Migrate: Sync Reads/Writes, Then Transition Data

During the transition phase, A2 can:

- Write both <code>legacy_status</code> and <code>status_code</code> in the same transaction where appropriate, or use a verified sync mechanism.
- Read the new column when populated with valid values, falling back to the old column for unmigrated records.
- Monitor NULL rates and mismatches between the two columns.
- Continue supporting A1 application instances still running during a rolling deploy.

If old data must map to new values, identify which values are **recoverable** and which **cannot be represented** in the old model. Mapping multiple new values onto one old value loses information; rolling back the app may fail to restore data meaning.

Backfills should run in resumable batches rather than placing a massive data update inside one long Liquibase transaction. Job completion must be confirmed by reconciliation, not merely a "job finished" status.

### 4.3. Enforce: New Constraints Must Match Remaining Writers

After transitioning data, the team wants to add <code>NOT NULL</code> to the new column. A precondition can guard enforcement:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 102-enforce-orders-status-code
      author: db-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            tableName: orders
        - columnExists:
            tableName: orders
            columnName: status_code
        - sqlCheck:
            expectedResult: "0"
            sql: SELECT COUNT(*) FROM orders WHERE status_code IS NULL
      changes:
        - addNotNullConstraint:
            tableName: orders
            columnName: status_code
            columnDataType: varchar(24)
      rollback:
        - dropNotNullConstraint:
            tableName: orders
            columnName: status_code
            columnDataType: varchar(24)
~~~

Clean data state **does not automatically prove A1 applications have stopped writing**. If A1 still creates rows setting only <code>legacy_status</code>, NOT NULL will cause A1 requests to fail. Ensure every active writer already obeys the new rule **before enforcing**, or have a tested DBMS-side compatibility strategy.

In some DBMSs, adding NOT NULL can scan the table and hold locks; assess deployment duration and staged splitting strategies. Rolling back via <code>dropNotNullConstraint</code> allows NULLs again; it **does not automatically make new data compatible with the old application**.

### 4.4. Contract: The Step That Closes Fast Reversal

Drop <code>legacy_status</code> only after:

1. No A1/A2 instances still depend on the old column.
2. Jobs, reports, consumers, and exported data feeds have been upgraded.
3. All records contain valid new data.
4. The rollback window back to A1 has closed, or an approved restore plan exists.
5. Snapshots/backups exist if dropping the column deletes irreproducible data.

<code>DROP COLUMN</code> should never appear as a "tidy up" step inside the expand changeset. **Contract is a release and data-governance decision**, not just a changelog edit.

## 5. Decision Matrix: Roll Back App, Database, or Both?

When an error occurs, first verify the exact **running application, current schema, and newly created data**.

| System state | Option worth prioritizing | Mandatory verification |
|---|---|---|
| S2 newly expanded; A2 buggy; A1 still S2-compatible | Revert A2 to A1, **keep S2** | A1 can read/write records created while A2 ran |
| S2; A2 wrote data only A2 understands | Keep schema, disable faulty feature or forward fix; clean data before running A1 | Semantic compatibility of data, not just column names |
| S3 has NOT NULL; A1 omits new column | Do not immediately roll app back to A1 | First deploy transitional app or verified write rule |
| S4 already dropped old column | Do not treat app rollback to A1 as viable | Must reconstruct data/restore structure or forward fix |
| DDL migration failed mid-way | Do not rush to roll back or rerun | Inspect DBMS metadata and <code>DATABASECHANGELOG</code> |
| Bug isolated to one A3 query/feature flag | Disable feature or hotfix without schema changes | Confirm disabled feature stops creating incompatible data |

**Priority rule:** pick the least destructive option that still returns the system to a contract-valid state. In many application incidents, rolling back the image or toggling a feature flag **requires no schema rollback**.

## 6. Operational Order During an Incident

No single "roll back DB first or app first" rule fits every incident. Ordering depends on the compatibility matrix and the ability to stop new incompatible writes.

### 6.1. Case Where Old Application Remains Compatible with New Schema

If A1 was tested on S2 and new data is readable by A1, you can:

1. Identify the issue and freeze further rollouts/changelogs.
2. Disable feature flags or restrict flows generating incompatible data.
3. Shift traffic/instances from A2 back to A1 via rolling/canary or blue–green as appropriate.
4. Verify API reads/writes, background jobs, queue messages, and data reconciliation.
5. **Keep S2** while investigating and shipping a fix; drop the new column only if certain it is unused and data need not be kept.

This is usually a shorter and lower-risk recovery path than reverting the schema simultaneously.

### 6.2. Case Where Schema Must Actually Be Rolled Back

For example, you must roll back a new constraint blocking A1 writes. Adjust the sequence to fit the system:

1. Identify all writers and readers depending on the new constraint or schema.
2. Throttle traffic, pause, or drain incompatible jobs per operational procedures.
3. Move the system to an **intermediate version compatible with both pre- and post-schemas**, if available.
4. Evaluate data written since the migration and preserve anything needing recovery.
5. Review rollback SQL, dependencies, constraints, privileges, and transaction behavior.
6. Execute rollback for the approved scope using the exact same changelog artifact.
7. Verify schema, data, history, and read/write behavior of the target application.
8. Reopen traffic gradually while monitoring errors and latency.

Never drop a column while instances still read it; never switch an old application onto a schema missing a column it requires. For systems that cannot halt writes, use an intermediate compatibility plan or forward fix rather than forcing an unsafe rollback.

### 6.3. Incident Occurring Mid-Rolling Deployment

While A1 and A2 run simultaneously:

- Both must read/write cleanly on the shared intermediate schema.
- Feature flags can prevent A2 from generating A2-only data.
- Message workers and scheduled jobs must be included in version transitions; do not look only at web instances.
- Reverting A2 to A1 does not erase messages already emitted by A2. New payloads or data may still break A1.
- Compatibility-breaking schema changes must wait for a later release after all A1 instances are gone.

An image rollback that "finishes in minutes" will not restore normal business flows if data or messages already entered a new format.

## 7. Using Scoped Liquibase Rollbacks

Liquibase provides rollback scoping by tag, changeset count, or date/time in supported versions/runners. Check **exact syntax on your active CLI**, as commands and options can vary by version.

Core concepts:

| Selection method | Meaning | Risk |
|---|---|---|
| **Rollback to tag** | Reverts changesets after the tagged marker | Misplaced tag or post-tag list includes changes not meant to roll back |
| **Rollback count** | Reverts a set number of executed changesets from history | Does not match file count or release count; easy to pick wrong changesets |
| **Rollback to date** | Reverts to a timestamp in deployment history | Depends on execution timestamps, which may not align with app deploy time |
| **Rollback SQL preview** | Outputs planned SQL for review before acting | Does not guarantee DDL or data recovery succeeds at runtime |

A Liquibase tag is a **history marker**, not a schema-and-data snapshot. Rolling back to a tag can revert multiple changesets after the tag, including changes unrelated to the application bug if deployments share a changelog.

### 7.1. Setting an Intentional Release Marker

Example marker changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 100-tag-before-orders-transition
      author: db-team
      changes:
        - tagDatabase:
            tag: release_before_orders_transition
~~~

When rolling back to a tag, verify how your Liquibase version handles the <code>tagDatabase</code> changeset and post-tag history; in principle the goal is reversing changesets applied **after the chosen marker**, not restoring the entire database to a past snapshot.

Each release should record the tag or changelog version alongside the application image, commit, migration parameters, and DBMS version. A wrong marker or missing history can cause rollback to act on an unintended scope.

### 7.2. Rollback SQL Preview and Review Workflow

**Reference** invocation on modern CLI:

~~~bash
liquibase --defaults-file=./config/liquibase-staging.properties validate
liquibase --defaults-file=./config/liquibase-staging.properties history
liquibase --defaults-file=./config/liquibase-staging.properties rollback-sql --tag=release_before_orders_transition
~~~

Verify syntax for the exact Liquibase version you run; different versions or integrations use different flag or command names. These commands illustrate inspection, **not an invitation to run directly against production**.

Before executing a real rollback, verify:

- Does the chosen marker match that release and that database's history?
- Which exact changesets will reverse, in what order, and how many?
- Does every change have a valid rollback, or does raw SQL require manual declarations?
- Does the SQL delete data, columns, indexes, foreign keys, or views, or break app compatibility?
- Does the account hold required privileges, and can the DBMS roll back that DDL?
- Will any app version, job, or client break after each step?

**Never run count-based rollback by guessing "this release had five changesets."** Changesets filtered by context, label, or DBMS—or already run earlier—make recorded history counts differ from changelog file entries.

### 7.3. Rollback Does Not Happen Automatically When the App Errors

Liquibase supports rollback commands when invoked, yet a failing API request or crashing app startup does not automatically revert the DBMS to a pre-release tag. CI/CD needs explicit orchestration and access controls for rollback operations.

In environments where multiple services share a database, picking a rollback tag solely from one service's release notes can impact other services. Verify schema ownership boundaries and the exact list of changesets about to revert.

## 8. Changes That "Have Rollback SQL" Yet Cannot Recover Data

This is the easiest detail to miss when coordinating rollbacks with application versions.

| Change | Structurally reversible? | Data and application issues |
|---|---|---|
| Add nullable column | Can drop column | Dropping destroys values written by the new app |
| Add NOT NULL | Can drop NOT NULL | Does not convert data back to types/meanings the old app expects |
| Add index | Can drop index | Changes performance and query plans; not data recovery |
| Rename column | Can rename back | Old and new apps may simultaneously query different names |
| Drop column | Can re-add empty column | Old values do not self-recover |
| Type or scale change | May have reverse ALTER | May have rounded, lost precision, or become uncastable |
| UPDATE mapping many values to one | Can write reverse UPDATE by assumption | Cannot recover lost information without saving originals |
| DELETE data | Can re-INSERT if snapshot exists | Missing rows, keys, timestamps, and relations if unsaved |
| Change enum/business meaning | Schema may stay identical | Old app misunderstands new values or misprocesses logic |

### 8.1. Example of an Irreversible Transformation

Suppose V2 collapses <code>legacy_status</code> values <code>PENDING_REVIEW</code> and <code>PENDING_PAYMENT</code> into <code>status_code = 'PENDING'</code>.

After conversion, you cannot tell which prior status a <code>'PENDING'</code> row came from. A rollback statement:

~~~sql
UPDATE orders
SET legacy_status = 'PENDING_REVIEW'
WHERE status_code = 'PENDING';
~~~

does not restore accurate data; it assigns every row to one arbitrary status. If data rollback is required:

- Keep <code>legacy_status</code> or store the original mapping and per-row identifier during transition.
- Check completeness of source data and appearance of new values never seen in V1.
- Take a pre-transformation snapshot/audit with an appropriate retention window.
- Prepare selective restore or forward-fix plans; never promise "one-step rollback" once information is lost.

### 8.2. Rollback Eligibility Depends on Post-Deploy Data

For example, V2 introduces a new status <code>REFUNDED_PARTIALLY</code> unknown to V1. Even if old tables and columns remain, rolling back A2 to A1 can break UI rendering or skew reports if V1 only handles old statuses. You may need to:

1. Pause creation of the new value type.
2. Assess whether a valid reverse mapping exists.
3. If mapping back loses meaning, keep the new application and ship a forward fix or compatibility adapter.
4. Add tests confirming the rollback version handles data created prior to the incident accurately.

**Rollback capability belongs to the data contract**, not just whether the app starts against the schema.

## 9. Backups and Point-in-Time Recovery Are Not Ordinary Release Rollbacks

When SQL cannot reverse data, you may need backups or point-in-time recovery (PITR). However:

- Restoring an entire database to a point in time can lose **all valid transactions** created after that timestamp, not merely data tied to the release.
- External systems such as queues, caches, object storage, webhooks, or payment processors do not automatically rewind to that same timestamp.
- Replicas and downstream consumers may already hold new data; you need a cross-system consistent recovery plan.
- RPO (tolerable data loss) and RTO (tolerable recovery time) must be defined upfront.

### 9.1. When Is Restore Needed Instead of Liquibase Rollback?

Restore may be the last resort if a migration wiped large datasets with no way to reconstruct them, or schema/data state was corrupted beyond safe forward-fixing. Recovery procedures must be rehearsed beforehand, never executed for the first time in production during an outage.

A lower-loss alternative in some situations is restoring the backup into a **separate** database, reconciling, and selectively restoring needed rows. Even then, locks, transactions, and new incoming writes must be handled. Never trigger a full-system restore without assessing blast radius and dependencies.

### 9.2. A Pre-Migration Backup Alone Is Not Enough

Beyond having a backup, you must know:

- Can it actually restore within the target RTO?
- Is the backup consistent, encrypted, and access-controlled?
- Which post-backup data and transactions must be preserved?
- Do non-DB systems need replay or reconciliation?
- After recovery, does <code>DATABASECHANGELOG</code> match the schema state and the changelog artifact to be used next?

Never assume "we took a snapshot" means the entire release can be safely undone in one action.

## 10. Changesets, Checksums, and History After Rollback

Liquibase identifies a changeset by <code>id</code>, <code>author</code>, and changelog path (or <code>logicalFilePath</code> if configured). The <code>DATABASECHANGELOG</code> table records execution history and checksums of changesets.

When rolling back a changeset, Liquibase normally removes or adjusts history records per supported rollback rules so a subsequent update sees the changeset as unapplied and eligible to run again. This creates design requirements:

- Changesets with rollback SQL must return the database to a **state allowing re-execution**; merely clearing history while the object still exists causes the next update to fail.
- Never edit deployed changeset contents to force new SQL to run; to change something, create a new changeset and keep checksums intact.
- Never manually edit <code>DATABASECHANGELOG</code> as a "SQL-free rollback."
- If a DDL rollback fails partway or the DBMS implicitly commits, physical state and history may require a dedicated remediation procedure.
- If a multi-change non-transactional changeset partially completes, inspect the live catalog directly before retrying.

### 10.1. Rollback Does Not Mean Redeploying the Matching Code Version Automatically

The event "Liquibase rolled back to tag T" knows nothing about which application image will deploy next. The pipeline must map **app artifact → schema contract → changelog state → supporting data**. Without that mapping, tag T is merely a marker in database history, insufficient to guarantee the system runs cleanly.

### 10.2. Avoid Confusing Rerun with Rollback

Attributes like <code>runAlways</code> or <code>runOnChange</code> serve specific roles in changeset execution. They do not replace rollbacks and can make history or data unpredictable if misused to "sync" schemas when deploying an older app. Never use these attributes as a release-revert switch.

## 11. Preconditions on Rollback and Before–After Differences

<code>preConditions</code> are normally used to guard **forward changes** in a changelog, such as:

- Table already exists.
- Column does not yet exist.
- Data satisfies conditions before adding a constraint.
- Matching DBMS/role.

Never assume all forward-change preconditions evaluate identically or suffice to protect rollbacks. For rollback SQL, verify **live state at the moment of reversal**. For instance, before dropping an index, check whether the index exists, matches the definition, is needed by the new app, or shares a name in another schema.

### 11.1. Use HALT Instead of Marking Ran on Incompatibility

If schema/metadata mismatches assumptions, the right policy for risky migrations is halting and investigating. Never use <code>MARK_RAN</code> to mark a critical change done when the object was not actually created or removed.

For a rollback plan:

1. Build the list of objects owned by each changeset.
2. Query the catalog to confirm actual definitions, not just existence by name.
3. Check new data and dependencies from running applications.
4. Review rollback SQL and test on a database clone.
5. Execute only after compatibility gates pass.

A precondition that passed earlier does not replace live checks during an actual incident; data and application versions may have changed.

## 12. Blue–Green, Canary, and Rolling Deployments

### 12.1. Blue–Green Does Not Mean the Database Is Duplicated

In many blue–green setups, blue and green app environments access **one shared database**. Shifting traffic back to the old app build is far easier than shifting the database back to an old schema, because the altered schema is a shared resource.

If A1 and A2 share the database during cutover, both must be built to run on S2. Never drop a column just because most traffic shifted to A2; stale requests, background jobs, or lingering connections may still remain.

### 12.2. Canary Is an Opportunity to Measure Compatibility Before Contract

Rolling A2 out to a small slice of requests lets you observe errors against schema S2; if it fails, you can dial down A2 traffic without rolling back the schema. However:

- Canary traffic can still create new data that A1 will read.
- Background jobs outside web traffic routing may run entirely on new code.
- Message consumers, mobile clients, or external integrations have their own lifecycles.

Therefore, canaries need a **data compatibility gate** and feature-kill/reversal strategy, not just HTTP error monitoring.

### 12.3. Rolling Deployments Require an Overlap Window

A rolling release typically has a period where A1 and A2 run side by side. The expand phase must support that overlap. The contract phase is safe only with proof that:

- No old instances remain serving requests.
- Old queues or scheduled jobs have drained or upgraded.
- External consumers support the new schema/format.
- New data does not need reverse conversion to old formats for system recovery.

If this cannot be proven, extend the compatibility phase instead of rushing due to pressure to clean up schema.

## 13. Spring Boot and Liquibase Execution Responsibility

In Spring Boot, Liquibase can run automatically on application startup. This fits some systems, yet when rolling back an application image, the old JAR may carry an older changelog in its artifact. If the database is already at a newer state, verify whether the old app attempts to run Liquibase and hits changelog mismatches.

Deployment principles:

- Never let application rollback accidentally become an automatic database rollback mechanism. Normally, Liquibase update in an old JAR **does not automatically reverse newer changesets** already recorded in the database.
- Ensure the master changelog and history stay compatible with any JAR versions eligible for redeployment.
- For risky DDL, consider running migrations via a dedicated CI/CD job and controlling <code>spring.liquibase.enabled</code> on app instances per chosen architecture.
- Bind migration versions in a release manifest independently of toggling app features.
- Prevent multiple app images from different releases from trying to run migrations simultaneously.

### 13.1. Example Dedicated-Job Strategy Config

In an architecture where CI/CD owns migrations before rollout:

~~~yaml
spring:
  liquibase:
    enabled: false
~~~

This is only an illustrative config for **application instances** when a dedicated migration job exists. Never disable Liquibase in both the job and the app without defining who updates the schema. When running Liquibase via a dedicated Spring Boot job, that job must use the exact changelog, datasource, schema, and parameter set of the release.

### 13.2. Common Errors When Rolling Back a JAR

- A1 lacks mapping for a column A2 created yet A1 can safely ignore it: schema rollback is not necessarily needed.
- A1 performs strict schema validation via ORM or tooling and rejects S2 even though business queries are compatible: test empirically instead of assuming from SQL rules.
- A1 creates records omitting values required by S3: rolling back the image causes write failures.
- A1 calls a stored procedure/view replaced under a new contract: may fail even though table/column names stayed the same.
- Multi-datasource systems point Liquibase at the wrong database when switching profiles: inspect effective configuration before deploying.

Rollback viability must be tested with **real runtime configuration**, not just old source code.

## 14. CI/CD Pipeline: Release Manifest and Gates

A manifest can record both application versions and expected database state:

~~~yaml
release: orders-service-2026.11
application:
  currentImage: orders-service:v3
  rollbackCandidate: orders-service:v2
database:
  engine: postgresql
  expectedSchemaStage: S3
  changelog: db/changelog/db.changelog-master.yaml
  lastApprovedTag: release_before_orders_transition
compatibility:
  v2WithS3: pending_verification
  v3WithS3: pending_verification
  rollbackDataMapping: pending_verification
gates:
  liquibaseValidate: pending
  rollbackSqlReviewed: pending
  compatibilityMatrixTested: pending
  restoreProcedureTested: pending
~~~

This is a **release-governance metadata template**, not a mandatory Liquibase configuration format. <code>pending</code> statuses should turn green only after concrete evidence exists.

### 14.1. Gates Before Deploying a New App

1. Pin image, commit, changelog, and Liquibase/JDBC driver versions.
2. Confirm DBMS, URL/database, schema, and resolved parameters.
3. Review changesets about to run; record the approved release checkpoint.
4. Check current data, privileges, and DDL impact.
5. Test A1 against the expanded schema S2.
6. Have a plan to disable new features or roll back the app if A2 fails.
7. Have backup/restore, RTO/RPO, and an accountable owner for data-altering changes.

### 14.2. Gates Before Rolling Back

1. Identify exactly which change caused the failure: app behavior, data, or schema.
2. Verify the target rollback image and its read/write behavior against the current schema.
3. If database rollback is required, choose tag/count/date from real history and preview SQL.
4. Check whether data written post-release must be preserved or converted.
5. Identify writers to pause, drain, or switch into compatibility mode.
6. Have approvers, execution schedule, observability, and halt thresholds.
7. Post-rollback, run smoke tests and reconcile catalog, <code>DATABASECHANGELOG</code>, data, and app metrics.

### 14.3. Why Test Rollback in a Representative Environment?

Rollback SQL that succeeds on an empty database does not prove safety when production holds new data or still runs new app instances. Test on a suitably sanitized copy in an isolated environment:

- Install old release → migrate to new release → generate new data → test app rollback.
- Test across expand-only, mid-backfill, enforced, and contracted states.
- Test both app-only rollback (unchanged DB) and controlled DB rollback.
- Check history tables, indexes, constraints, and data across retries.
- Measure lock/restore duration and impact on reads/writes.

Never use this test to delete real production data.

## 15. When Should You Forward Fix Instead of Rolling Back?

**Forward fix** means deploying a corrective changeset or application fix from the current state rather than trying to force the entire DB back to a prior state.

Forward fix is often worth considering when:

- New data cannot be converted back to the old format without losing information.
- A migration dropped/transformed data that syntactic rollback cannot recover.
- Rollback would disrupt too many services sharing the database.
- DDL triggered implicit commits or ran non-transactionally, leaving state that cannot be cleanly reversed.
- A small fix can preserve the schema contract and restore operation faster and more reliably.

Yet forward fixes carry risk too; never treat them as "always better." For severe bugs actively losing data, you may need to isolate writers, restore, or enter a protective mode before applying a fix.

### 15.1. Decision Example

Suppose after releasing A3, a new endpoint emits malformed JSON due to a serializer bug, while database S3 migrated cleanly and all writers operate normally. If A2 is S3-compatible, rolling back the application to A2 can be safe without touching the DB. If A2 is incompatible with S3, hotfixing the serializer in A3 may be far less risky than rolling back the schema.

Decisions must rest on **tested compatibility matrices, data state, and urgency**, never on a knee-jerk habit of "on error, roll back everything."

## 16. Multi-Service, Multi-Tenant, and Multi-Version Environments

In microservices architectures sharing a database, one changeset can alter a table serving multiple services. Even if Service A's release is buggy, rolling back a constraint Service B relies on can strip B of data integrity guarantees.

Required practices:

- Define schema ownership and cross-service change coordination policies.
- Maintain producer/consumer lists for each table, column, view, and data type.
- Plan pub/sub or message compatibility when data takes a new format.
- Maintain a long enough support window for older APIs/clients before contracting.
- Require rollback approval at the shared-data scope, not just one service's deployment.

### 16.1. Multiple Tenants/Schemas

If each tenant has separate migration history or schemas, never assume a rollback tag on one tenant holds for all. You must:

1. Identify which changesets each tenant executed and its current state.
2. Verify the rolled-back app supports every differing schema stage.
3. Cap migration/rollback concurrency to avoid overloading the DBMS.
4. Record checkpoints for completed and failed tenants.
5. Do not batch-roll back if a subset of tenants already created new data incompatible with the old app.

A multi-tenant system may need application support for multiple schema stages during rollouts. That is an application design constraint, not something Liquibase provides automatically.

## 17. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Rolling app back to V1 after V1's required column was dropped | V1 crashes immediately on reads/writes | Check compatibility matrix; defer contract to a later release |
| Rolling back DB while V2 instances still use the new column | V2 requests fail; risk losing new data | Drain/switch instances first or keep expanded schema |
| Treating drop/add column SQL as a full rollback | Deleted data does not auto-recover | Keep snapshots/mappings/restores or forward fix |
| Bundling expand, backfill, and drop in one changeset | No safe stop point; hard to roll back | Split into verified stages |
| Adding NOT NULL before old writers stop writing NULL | App rollback or A1 requests fail | Enforce only after all writers conform |
| Using rollback count by file count | Reverts wrong executed changesets | Review live history and SQL list before executing |
| Treating a Liquibase tag as a database snapshot | Cannot recover lost data | Combine with backup/PITR and recovery plans |
| Skipping tests of new-app-created data on the old app | Semantic mismatch; silent business bugs | Test new data samples and reverse mappings |
| Editing an executed changeset then redeploying old JAR | Checksum/historical state drift | Keep released changelogs immutable; add new changesets |
| Editing <code>DATABASECHANGELOG</code> to "roll back" | History diverges from real schema | Run proper rollback procedures; verify catalog |
| Ignoring background jobs/old consumers | Corrupt writes during transition | Inventory all writers, drain, and coordinate versions |
| Restoring whole DB without considering new transactions | Loses valid data and drifts from external systems | Assess RPO/RTO, selective restore, and reconciliation |
| Testing only old-version ORM startup | Write APIs can still violate constraints | Test reads/writes, jobs, queues, and boundary data |
| Disabling Liquibase across all deploy paths | New schemas never apply | Designate one clear migration owner |
| Rolling back whole shared schema for one service bug | Breaks compatibility for sibling services | Scope ownership and require cross-service approval |

## 18. Scenario Practice

### Scenario A — App V2 Fails After Expand

State: S2 added nullable <code>status_code</code>; A2 has a bug in one endpoint. A1 was tested on S2 and uses only <code>legacy_status</code>.

**Question:** must we run <code>rollback</code> to drop <code>status_code</code> before reverting to A1?

**Analysis:** usually no. Disable the faulty feature or revert the app to A1, **keeping S2** if the new column does not break A1. Verify whether data created by A2 can still be read/written by A1. Dropping the new column just to restore the app can lose data and add downtime.

### Scenario B — NOT NULL Enforced While V1 Writers Still Exist

State: S3 has <code>status_code NOT NULL</code>, and A1 fills only <code>legacy_status</code>; the new release fails and ops wants to roll A2 back to A1.

**Question:** is an app rollback safe?

**Analysis:** no, because A1 can write NULL into the new column. You need a transitional A2/A3 build with compatible write logic, or a reviewed plan to roll back the constraint while preserving data. Before removing NOT NULL, check whether new app flows rely on that constraint.

### Scenario C — Contract Already Executed and Old Column Dropped

State: S4 no longer has <code>legacy_status</code>, and A4 uses only the new column. Users report bugs and the team wants to revert to A1.

**Question:** is running Liquibase rollback and deploying A1 enough?

**Analysis:** usually no. Re-adding the old column via DDL does not restore old values, and some new values may not map backward. Verify whether historical/backup data exists, which clients need the new format, and plan a forward fix or business recovery.

### Scenario D — Tag Rollback Affects Multiple Services

State: after tag T, both Orders and Payments services ran changesets against the same database. Orders has a bug and wants to roll back to T.

**Question:** is tag T sufficient as an "Orders-only rollback point"?

**Analysis:** no. Rolling back to T can revert Payments' changesets too. Inspect the executed changeset list, schema boundaries, and dependencies; consider a targeted fix changeset or coordinated recovery instead of rolling everything back to T.

## 19. Cross-Version Rollback Approval Checklist

- [ ] Identified **current app, target app, current schema, and target schema**.
- [ ] Tested compatibility matrix for reads, writes, background jobs, and data created by the new build.
- [ ] If rolling back app only, confirmed new schema still supports old app.
- [ ] If rolling back database, confirmed no writers/readers need objects slated for removal.
- [ ] Verified new data is readable by the old app or covered by a mapping/preservation strategy.
- [ ] Destructive changes (drop column, delete, lossy transforms) have backup/restore or forward-fix plans.
- [ ] Liquibase tag/count/date matched against real <code>DATABASECHANGELOG</code>; rollback SQL reviewed.
- [ ] Never edited historical changesets/checksums or used <code>MARK_RAN</code> to mask state drift.
- [ ] Verified DBMS-specific transaction/DDL rollback behavior and mid-failure plan.
- [ ] Coordinated traffic, old/new instances, consumers, batches, and services sharing data.
- [ ] Approved RTO/RPO, owner, execution privileges, and halt thresholds.
- [ ] Post-rollback smoke tests, schema/catalog/data reconciliation, and observability ready.
- [ ] Release manifest records artifact, changelog, tag, parameters, test results, and execution decision.

## 20. Conclusion

In Liquibase, rolling back a changeset means **reversing the schema or data change described in the changelog**; it does not guarantee an older application version still works or that all new data can convert backward. The decisive safety boundary is **the compatibility contract across app version, schema stage, and data semantics**.

Reliable design follows **non-breaking expand → deploy transitional app → migrate data and verify → enforce once all writers are ready → contract after the rollback window closes**. During an incident, favor the tested recovery path with the smallest blast radius: roll back the application and keep the expanded schema whenever possible; run Liquibase rollback only when the changeset list, rollback SQL, data impact, and target application version are all verified. For irreversible transformations, pair with a forward fix or controlled restore. This coordination keeps migration history via changelogs/changesets/checksums trustworthy across Spring Boot and CI/CD deployments.

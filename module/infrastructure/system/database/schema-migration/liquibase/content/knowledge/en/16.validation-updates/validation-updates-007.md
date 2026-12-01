# Updating to a Tagged Milestone with update-to-tag

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, **Validation and Updates** chapter, not every deployment should run all of the latest changesets in the changelog. A release may only be approved up to a clear boundary; subsequent changesets are already committed to the same repository yet are not ready to run. Liquibase provides a mechanism to **tag a milestone in the changelog** using the **tagDatabase** change type, and then **update up to that milestone** using the **update-to-tag** command on versions/editions that support it.

This is a migration scope control tool, not a feature for arbitrarily labeling individual changesets. Misunderstanding the difference between **tagDatabase** and the **tag** command can result in the target milestone not being found; confusing update-to-tag with rollback can create the dangerous expectation that the database will automatically revert to an older version.

This lesson covers how to use update-to-tag, how to define changeset boundaries, inspect **DATABASECHANGELOG** history, handle non-uniform environments, understand version/license limitations, evaluate risks when combining with context/label filters, and integrate into Spring Boot or CI/CD. This is part of managing schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, rollbacks, and verified deployments.

## 1. The problem: deploying only up to a specific release

Suppose a changelog currently contains these steps:

~~~text
db.changelog.yaml
|
+-- 001  Create customer table
+-- 002  Add customer.status column
+-- 003  TAG: release-2026.11.1
+-- 004  Create customer_audit table
+-- 005  Add customer.region column
+-- 006  TAG: release-2026.11.2
+-- 007  Experimental change for a later release
~~~

The goal of the **release-2026.11.1** deployment is to deploy changes through step 003, **without running steps 004–007**, even though they are present in the same changelog.

- If running ordinary **update** and all changesets qualify, Liquibase considers pending changesets all the way to the end of the changelog.
- If running **update-to-tag** with tag **release-2026.11.1**, Liquibase applies the required changesets in order up to the changeset containing that tag marker and then stops.
- To advance to **release-2026.11.2** later, you can run update-to-tag to the next milestone following the deployment workflow.
- If the database has already applied changeset 007, running update-to-tag targeting tag 003 **does not remove** changes 004–007. It is a **scoped forward operation**, not a rollback.

This yields a core principle: **a tag defines the historical boundary allowed to be updated to; it does not create a snapshot copy of database state, nor does it guarantee every environment holds identical data after running**.

## 2. Three concepts to distinguish: changeset, tagDatabase, and tag

### 2.1. A changeset is the unit managed by Liquibase

A changeset is typically identified by **id + author + changelog path** (which may be influenced by logicalFilePath). Liquibase records history in **DATABASECHANGELOG**, including execution details and checksum. When running update-to-tag, the executed/unexecuted changeset tracking mechanism remains unchanged.

### 2.2. tagDatabase is a change inside the changelog

**tagDatabase** creates a **tag milestone locatable within the declared sequence of changes itself**. Normally, place it inside its own dedicated changeset rather than mixing it with other schema or data changes:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-003-tag-release-2026-11-1"
      author: "platform"
      changes:
        - tagDatabase:
            tag: "release-2026.11.1"
~~~

A tagDatabase change **does not create or alter business tables on its own**. Its role is to mark a position in the migration sequence and record the milestone in deployment history when the tag changeset runs.

Why keep it separate: a single-purpose change is easy to review, easy to reconcile as a milestone, and avoids mixing with long-locking operations, large DML, or complex rollbacks.

### 2.3. The tag command marks current state; it does not replace a declared marker

Liquibase also has a command such as:

~~~bash
liquibase tag --tag=release-2026.11.1
~~~

The **tag** command is used to **label the database's current state in history**. It does not add a tagDatabase changeset into your version-controlled changelog.

For **update-to-tag**, the target point must be defined via **tagDatabase in the changelog** per the mechanism supported by that command. Do not assume a tag created manually via the **tag** command can serve as a future boundary for update-to-tag. The two mechanisms serve different needs: one creates a declarative marker in the migration sequence, while the other labels an existing state.

**A tag is neither a label nor a context.** Label/context filters decide which changesets qualify to run; tagDatabase decides the stopping point of a scoped update command.

## 3. YAML changelog structure with two release milestones

The example below illustrates a self-contained migration sequence. Assume the database does not yet contain the example objects and the target DBMS supports the basic change types used.

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-001-create-customer"
      author: "platform"
      changes:
        - createTable:
            tableName: customer
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: full_name
                  type: VARCHAR(200)
                  constraints:
                    nullable: false

  - changeSet:
      id: "20261119-002-add-status"
      author: "platform"
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: status
                  type: VARCHAR(30)

  - changeSet:
      id: "20261119-003-tag-release-1"
      author: "platform"
      changes:
        - tagDatabase:
            tag: "release-2026.11.1"

  - changeSet:
      id: "20261119-004-create-customer-audit"
      author: "platform"
      changes:
        - createTable:
            tableName: customer_audit
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: customer_id
                  type: BIGINT
                  constraints:
                    nullable: false

  - changeSet:
      id: "20261119-005-add-region"
      author: "platform"
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: region
                  type: VARCHAR(40)

  - changeSet:
      id: "20261119-006-tag-release-2"
      author: "platform"
      changes:
        - tagDatabase:
            tag: "release-2026.11.2"

  - changeSet:
      id: "20261119-007-next-release"
      author: "platform"
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: internal_note
                  type: VARCHAR(200)
~~~

The changesets here are ordered by dependency. **The two tagDatabase markers belong to two separate changesets** and carry distinct names. On a fresh database, updating to the first tag is expected to apply changesets 001, 002, and 003, leaving 004–007 unexecuted. When advancing to the second tag, steps 004, 005, and 006 can run next; 001–003 do not re-run under normal conditions.

This example is purely instructional; do not introduce these table names/IDs into production without checking conflicts and project conventions.

## 4. update-to-tag command syntax and prerequisites

Common invocation in Liquibase versions supporting the command:

~~~bash
liquibase \
  --changelog-file=db.changelog.yaml \
  update-to-tag \
  --tag=release-2026.11.1
~~~

Database connection parameters such as URL, username, and credentials must be supplied via Liquibase configuration or pipeline secrets; never place passwords in changelogs or commits.

**Prerequisite:** verify that the exact **version and edition/license** of Liquibase running actually provides **update-to-tag**. Availability of this command can depend on product packaging and version; do not assume every Community CLI build or Liquibase dependency inside Spring Boot supports it. Check the documentation for your deployed version and the command list of the actual binary/JAR. If the command is unavailable, never "fix" it by randomly renaming flags or substituting regular update in production, as that can alter the migration scope.

Check version:

~~~bash
liquibase --version
liquibase --help
~~~

Depending on version, argument ordering and option names may vary. **--tag** here is the **target milestone name**, not a label filter. Example commands use POSIX shell line continuation; on PowerShell or CMD, write on one line or use the appropriate line continuation symbol.

Before real execution, verify that the changelog path points to the **exact version-controlled artifact**, target environment, credentials, schema, edition/license, and DBMS.

## 5. Which changesets does update-to-tag select?

The mechanism can be summarized conceptually as:

1. Liquibase reads the changelog and changeset sequence in the defined order, including included files.
2. Locates the **tagDatabase** milestone whose name matches **--tag** in the changelog.
3. Scopes execution up through the changeset containing that tag marker; changesets after the marker are outside this update-to-tag scope.
4. Within scope, Liquibase uses **DATABASECHANGELOG** history and execution rules to decide which changesets need to run.
5. Applies necessary changesets in order, records history on success, and stops at the requested milestone.

Conceptual diagram:

~~~text
Ordered changelog:
    C001 -> C002 -> TAG R1 -> C004 -> C005 -> TAG R2 -> C007
                     ^
                     |
             update-to-tag R1
                     |
            Consider only up to this marker

DATABASECHANGELOG:
    C001 not yet run? -> apply if eligible
    C002 not yet run? -> apply if eligible
    TAG R1            -> record milestone via tagDatabase mechanism
    C004 onward       -> not applied in this command
~~~

**Scoping up to a tag does not mean every changeset before the tag definitely ran.** Contexts, label filters, dbms, preconditions, history state, or runtime errors can change the actual set of changesets executed. To confirm a release reached the expected state, verify conditions and data explicitly rather than relying solely on a zero exit code.

A tagDatabase should sit at a real release boundary with clear ordering. If you alter include structure, paths, or marker order, evaluate impacts on both update scope and changeset identity.

## 6. Behavior when the database already has history

The difference between an empty database and a partially executed database is central to Liquibase.

### Case A — Database has not run any changes yet

With the section 3 example, running update-to-tag to **release-2026.11.1** normally results in:

| Changeset | Expected outcome |
|---|---|
| 001 — create customer | Applied |
| 002 — add status | Applied |
| 003 — tagDatabase R1 | Recorded |
| 004 — create audit | Out of scope |
| 005 — add region | Out of scope |
| 006 — tagDatabase R2 | Out of scope |
| 007 — next release | Out of scope |

### Case B — Already at R1, advancing to R2

When running update-to-tag **release-2026.11.2**:

- 001–003 are already recorded and will not re-run under normal rules.
- 004–006 are evaluated and applied if eligible.
- 007 still sits after the target milestone and is not applied.

Some changesets with **runAlways** or **runOnChange** have distinct re-run semantics; evaluate them per your Liquibase version and changelog conditions rather than treating every executed changeset as strictly immutable in execution.

### Case C — Database has already updated past R1

Suppose the database already ran 001–007, and an operator runs:

~~~bash
liquibase --changelog-file=db.changelog.yaml \
  update-to-tag --tag=release-2026.11.1
~~~

This command **does not roll back 004–007**. If the goal is to return the database to the state prior to those changes, you must design a **separate rollback procedure**, including data impact assessment, supportability, and application safety checks.

**Never use update-to-tag to "downgrade versions"** or treat a tag as an instant-restore snapshot.

### Case D — Changeset before the tag skipped due to filters

Suppose C002 has context **dev** while the pipeline runs with a different configuration. A tag marker may be recorded while certain conditional changes have not run; later, changing filters can make a pre-milestone changeset eligible. Thus, a tag milestone does not prove schema uniformity across dev, staging, and production. Inspect contexts, labels, and the applied status of each required changeset.

## 7. Distinguishing update, update-count, update-to-tag, and rollback

| Operation | Primary goal | Scoping mechanism |
|---|---|---|
| **update** | Applies pending changesets across the changelog | No tag stopping point; still subject to filters/conditions |
| **update-count** | Applies a limited number of changesets | Based on changeset count, not release markers |
| **update-to-tag** | Applies pending changesets up to a tagDatabase milestone in the changelog | Based on target tag name |
| **tag** | Labels the current database state | Not a forward update command to a changelog marker |
| **rollback-to-tag** or corresponding rollback workflow | Reverts changes to a historical milestone | A separate operation; requires checking rollback on each changeset |

**Do not confuse count with a business milestone.** update-count can be useful for controlled testing, yet when a team inserts a new changeset earlier in the changelog or changes contexts, "run 5 changesets" no longer automatically means "reach release R1." An explicit tagDatabase marker generally makes release scope reviews clearer.

**Do not confuse update-to-tag with rollback-to-tag.** Update moves forward; rollback moves backward and can lose data or fail if changesets lack valid rollback logic. Support, syntax, and edition requirements for rollback-to-tag must also be verified on your runtime.

## 8. Why should a tagDatabase marker be its own changeset?

Dedicated markers provide several benefits:

- **Single purpose:** the changeset name expresses closing a release milestone without mixing in DDL/DML.
- **Readable history:** the marker is easy to locate by ID and the TAG column in DATABASECHANGELOG.
- **Clear scope review:** every change intended for the release must precede the marker.
- **Easier rollback assessment:** the marker contains no business SQL that could be unintentionally inverted alongside tagging.
- **Reduced checksum churn:** the marker stays immutable post-deployment as a historical changeset.

Example naming conventions:

~~~text
tagDatabase.tag      = release-2026.11.1
changeSet.id         = 20261119-003-tag-release-2026-11-1
changeSet.author     = platform
changelog file path  = db/changelog/db.changelog.yaml
~~~

Use tag names that are **unique within the relevant changelog chain**, stable, and immutable after release. Reusing the same tag name across multiple markers makes target resolution ambiguous and potentially engine-dependent; avoid such ambiguous designs.

Do not attach a marker for every tiny change if your organization releases in batches. Tag milestones should reflect verifiable operational boundaries, not changelog decoration.

## 9. Which changelog formats support tagging?

The examples above use **YAML**, where tagDatabase is declared as a change under a changeset. XML and JSON can also express this change type in supported Liquibase versions.

XML example:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<databaseChangeLog
    xmlns="http://www.liquibase.org/xml/ns/dbchangelog"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
      http://www.liquibase.org/xml/ns/dbchangelog
      http://www.liquibase.org/xml/ns/dbchangelog/dbchangelog-4.24.xsd">

    <changeSet id="20261119-003-tag-release-1"
               author="platform">
        <tagDatabase tag="release-2026.11.1"/>
    </changeSet>
</databaseChangeLog>
~~~

In this example, **dbchangelog-4.24.xsd** is merely an illustrative reference to a specific XSD, not an upgrade requirement or compatibility guarantee for every Liquibase release. When using XML, pick the XSD matching your runtime; when using YAML/JSON, verify exact field names and structure for the change type.

With **formatted SQL**, directive support varies by version/edition. Do not assume writing a comment like **--tagDatabase** automatically creates an equivalent marker. If a project uses formatted SQL as its primary changelog yet needs tagDatabase, verify support in your Liquibase version and structure wrapper/included changelog files appropriately if needed. Never insert an arbitrary SQL line and treat it as tagDatabase history.

Similarly, an SQL file referenced via **sqlFile** inside a changeset differs from a **formatted SQL changelog**. The tagDatabase boundary belongs to the changelog structure parsed by Liquibase, not a random SQL string.

## 10. Preflight before updating to a tag

A safe deployment process should answer the following questions before invoking update-to-tag.

### 10.1. Which version/edition is running?

~~~bash
liquibase --version
liquibase --help
~~~

Confirm that **update-to-tag** is available, any required license/extension is configured if demanded by the version, and the changelog format is supported by the parser.

If local uses a different CLI than Spring Boot or CI/CD, do not use "works on the developer machine" as proof for production. Prefer verifying with the exact container/JAR/binary used for deployment.

### 10.2. Is the target marker present in the changelog?

Open the **approved changelog** and verify it contains a changeset with:

~~~yaml
- tagDatabase:
    tag: "release-2026.11.1"
~~~

Check include order and the marker's position relative to the changes that need to run. If the marker is missing from the file, or sits after changes not yet authorized to run, fix the changelog design **before release**; never use regular update to "work around" a missing marker.

Commands checking tags in database history (if supported by the version) do not prove an unapplied tag exists in the changelog. Therefore, inspecting history and inspecting the **declared marker** must remain separate checks.

### 10.3. Does database state match expectations?

Confirm:

- Target environment URL/schema/catalog.
- Changesets already recorded in DATABASECHANGELOG.
- Whether manual out-of-band edits outside Liquibase caused schema drift.
- Whether any prior release failed or applied partially.
- Whether context/label filters, DBMS, and preconditions alter the selected scope.
- Whether large data modifications or long-locking DDL have been reviewed.

Never run migrations against production without knowing **the exact database and changeset scope** that will be affected.

## 11. Validate and SQL preview

Basic verification commands can be used:

~~~bash
liquibase --changelog-file=db.changelog.yaml validate
liquibase --changelog-file=db.changelog.yaml status --verbose
~~~

**validate** checks changelog readability and validation rules supported by the version; **status --verbose** helps inspect pending changesets. However, ordinary status does not necessarily display only the subset bounded by update-to-tag, so do not treat the full pending list as a statement that updating to the tag will execute all of them.

If your version/edition provides **update-to-tag-sql** or an equivalent preview mode, use it specifically to inspect SQL **up to the tag**:

~~~bash
liquibase --changelog-file=db.changelog.yaml \
  update-to-tag-sql --tag=release-2026.11.1
~~~

This command is noted **conditionally**: check the command list and syntax of your actual version, as availability varies. If no dedicated preview exists, use a safe testing workflow on a representative database with the exact artifact/flags; **never substitute full-changelog update-sql and treat it as the same scope**.

Before real update, compare expected changes against the release manifest and check:

1. Are any post-tag changesets accidentally pulled into scope?
2. Are pre-tag changesets meant for other environments filtered properly?
3. Are there large DML changesets, dropped columns, or constraints risking application compatibility?
4. Are there preconditions or steps waiting on external backfills outside Liquibase?
5. Is the tag marker positioned accurately and named per release standards?

**SQL preview does not prove DDL/DML will run fast, avoid long locks, or roll back cleanly**. You must still test on a representative database before release.

## 12. Practice exercise: two updates to two milestones

Use the section 3 changelog on a **dedicated test database**. When possible, recreate the same starting state when testing different scenarios.

### Run 1 — Update to release-2026.11.1

~~~bash
liquibase --changelog-file=db.changelog.yaml \
  update-to-tag --tag=release-2026.11.1
~~~

Expected:

- The **customer** table is created.
- The **status** column is added.
- Tag changeset R1 is recorded.
- **customer_audit**, **region**, and **internal_note** do not exist yet.

If one of the post-R1 objects already existed beforehand, do not immediately conclude update-to-tag malfunctioned. The database may have been modified manually or had prior migrations executed; inspect DATABASECHANGELOG and actual history.

### Run 2 — Advance to release-2026.11.2

~~~bash
liquibase --changelog-file=db.changelog.yaml \
  update-to-tag --tag=release-2026.11.2
~~~

Expected:

- Changesets 004 and 005 run if not yet applied and eligible.
- Tag R2 is recorded.
- Changeset 007 remains out of scope.
- Changesets 001 and 002 do not re-execute under normal conditions.

### Run 3 — Re-invoke targeting the same tag

If you run update-to-tag to R2 again after all changesets up to R2 are complete, Liquibase normally does not re-execute completed changesets. Still, check actual logs/SQL if the changelog has **runAlways** or **runOnChange**; do not assume every call does nothing.

The goal of this exercise is comparing **expected scope**, **changeset history**, and **actual schema**, rather than trusting only the CLI exit code.

## 13. Inspecting DATABASECHANGELOG and TAG values

After each run, inspect the Liquibase history table using a query appropriate for your DBMS:

~~~sql
SELECT
    ID,
    AUTHOR,
    FILENAME,
    ORDEREXECUTED,
    DATEEXECUTED,
    EXECTYPE,
    TAG,
    MD5SUM
FROM DATABASECHANGELOG
ORDER BY ORDEREXECUTED;
~~~

In the example model, after R1 you expect to see executed changesets up to the marker and the corresponding TAG info in history. After R2, additional changes up to the new milestone appear. Unexecuted changesets do not appear as **successfully executed** records.

Understand clearly:

- **TAG** is history metadata, not a business table column.
- **MD5SUM** holds the checksum Liquibase uses to verify definitions of applied changesets.
- **FILENAME** along with ID/AUTHOR helps identify changesets; changing changelog paths without managing logicalFilePath can make Liquibase treat old changesets as new.
- **EXECTYPE** distinguishes certain execution states; read it alongside logs and schema rather than just counting rows.

Example verification query after R1:

~~~sql
SELECT ID, TAG, ORDEREXECUTED
FROM DATABASECHANGELOG
WHERE TAG IS NOT NULL
ORDER BY ORDEREXECUTED;
~~~

If the tag does not appear as expected, investigate whether the marker executed, whether filters/preconditions affected it, and whether the command ran on the right database. Never manually insert or edit DATABASECHANGELOG rows to simulate success.

## 14. Factors that can prevent a tag milestone from reflecting the desired state

A marker is not an absolute guarantee that all structures and data are right.

### 14.1. Context and label filters

Changesets with contexts or labels can be selected differently depending on runtime filters. A changeset without filters is normally considered shared; omitting filters does not necessarily mean "run nothing." If a pipeline uses different filters between staging and production, two databases both tagged R1 may still not contain the exact same set of changesets or data.

**Solution:** keep filter configuration explicit, verify the full expected change set per environment, and never use tags as a substitute for context/label policies.

### 14.2. Preconditions

A precondition may **HALT**, **WARN**, or **MARK_RAN** depending on configuration and support. MARK_RAN can record a changeset as processed without running its changes. Therefore, if critical constraints are missing while the changeset is still marked, investigate precondition configuration and actual state.

**Solution:** use HALT for mandatory prerequisites, verify schema post-update, and avoid using MARK_RAN just to bypass errors.

### 14.3. Incomplete external backfill outside Liquibase

Suppose marker R2 sits after a changeset adding NOT NULL, yet a backfill job running outside Liquibase still has incomplete rows. If release ordering is uncontrolled, `update-to-tag R2` may hit the contract step too early and fail.

**Solution:** split the release into stages with **verified job** evidence, data preconditions, and true orchestration stopping points. Only place a tag at a milestone defined as complete per release criteria.

### 14.4. DBMS and transaction differences

A changeset may succeed on one DBMS yet fail on another, or DDL may implicitly commit, complicating post-failure state. update-to-tag does not wrap all changesets into one release-wide transaction.

**Solution:** test updating to the tag on a representative DBMS and version, assess each high-risk DDL/DML changeset, and prepare recovery paths.

### 14.5. Out-of-band schema edits outside Liquibase

A DBA may have run ALTER TABLE directly before Liquibase ran. The database may hold the matching tag while the schema drifted or contains objects outside history.

**Solution:** coordinate schema inspection, database change privileges, and release history; never treat tag counts as a substitute for actual verification.

## 15. Common errors and how to investigate

| Symptom | Possible cause | Resolution path |
|---|---|---|
| CLI reports update-to-tag command unrecognized | Version/edition unsupported or different syntax name | Check --version, --help, license, and exact version docs |
| Target tag not found | No tagDatabase in changelog, typo, or marker not included | Inspect changelog artifact, tagDatabase placement, and exact tag name |
| Tag exists in DATABASECHANGELOG yet update-to-tag cannot find it | Tag created with the tag command rather than a changelog marker | Distinguish runtime tag vs. tagDatabase; use version-controlled release markers |
| update-to-tag applies more changes than expected | Marker placed after out-of-release changesets or missing filters | Review changelog/include order, contexts/labels, and SQL preview |
| Some pre-tag changes did not run | Already executed, excluded by filter/dbms/precondition, or update failed | Cross-check logs, DATABASECHANGELOG, schema, and configuration |
| Database already passed tag and does not "go back" | update-to-tag is not rollback | Follow a separate rollback workflow, assess data and app compatibility |
| Succeeds on staging, fails on production | DBMS/driver/runtime mismatch, data differences, or privileges/locks | Compare versions, preconditions, current data, and SQL |
| Tag present yet schema is wrong | MARK_RAN, manual DDL, or unfinished data job | Verify metadata, data, logs, and changeset history |
| Checksum validation error | Executed changeset edited or path/identity changed | Restore historical content, create new changeset, check logicalFilePath |
| Duplicate or ambiguous tags | Non-unique tag names used | Standardize release naming conventions; keep markers stable and independent |
| update-sql preview looks past the tag | Viewing full-changelog update SQL instead of update-to-tag-sql | Use the matching preview if available or test on a sandbox DB |

The key to diagnosis is capturing **the exact error message**, Liquibase version, requested tag, changelog path, DBMS, and filter config. Do not rely solely on whether a tag appears in the history table to conclude a single root cause.

## 16. Integrating update-to-tag into CI/CD

A controlled pipeline should explicitly define its inputs:

~~~text
RELEASE_TAG          = release-2026.11.1
CHANGELOG_ARTIFACT   = approved commit/build
LIQUIBASE_VERSION    = version verified to support update-to-tag
TARGET_DATABASE      = target environment and schema to deploy
CONTEXT_FILTER       = approved value or intentionally unset
LABEL_FILTER         = approved value or intentionally unset
~~~

This is a **configuration model**, not Liquibase syntax. Values must come from an approved release process; credentials must live in a secret manager.

Recommended workflow:

1. **Freeze artifact:** select a specific commit and changelog; never let the pipeline pull "latest main branch" uncontrolled.
2. **Verify tooling:** binary/JAR supports update-to-tag with the appropriate edition/license.
3. **Verify marker:** changelog contains exactly one tagDatabase with the requested release name at the expected position.
4. **Verify environment:** URL/schema, DATABASECHANGELOG history, contexts, labels, dbms, preconditions, and data.
5. **Validate and preview:** if update-to-tag-sql is supported, inspect changes up to the milestone; otherwise test on a representative copy.
6. **Approve scope:** reconcile changesets against the release manifest and check breaking/lock impacts.
7. **Run update-to-tag:** perform a single monitored deployment with the approved config.
8. **Post-deploy verification:** confirm TAG, changeset list, schema, and data against acceptance criteria.
9. **Archive evidence:** target tag, commit, binary version, timestamp, database identifier, logs, and test results.

If the pipeline lacks **RELEASE_TAG**, fail before calling Liquibase. Never fall back automatically from update-to-tag to full-changelog update when a tag is missing, as that can deploy beyond the approved scope.

When Liquibase runs at **Spring Boot** startup, integration normally executes the general startup update flow. Do not assume that merely setting a tag property makes Spring Boot automatically invoke update-to-tag. When that capability is needed, use a **dedicated migration job/CLI** that supports it and coordinate ordering with the application rollout. Control multiple instances starting concurrently and ensure every instance sees a compatible schema.

## 17. Limitations, rollbacks, and history preservation rules

After tag R1 is applied, inserting a new changeset **before** the R1 marker in a shared changelog can change what "R1 includes" means for environments that have not run yet. Meanwhile, databases that already hold the R1 marker will not naturally pick up that new changeset if following different history/version logic. This easily introduces cross-environment drift.

**Operational recommendations:**

- Keep released changesets and markers **stable**.
- Place new requirements into **new changesets** after the appropriate marker instead of rewriting old migrations.
- Never arbitrarily rename tags or ID/author/paths of executed changesets.
- If cherry-picking/hotfixing is required, design a separate verified changelog and tag strategy rather than just shifting markers.
- Never use **clear-checksums** to bypass errors caused by uninvestigated history edits.
- Never treat rollback-to-tag as safe by default: changesets containing data migrations, dropped columns, or non-reversible DDL may not revert accurately.

An update-to-tag command **does not promise release-wide atomicity**. A pre-marker changeset may already commit before a later changeset errors. When redeploying, Liquibase relies on history to resume, yet operators must still check whether the DBMS left partial changes from the failed changeset.

## 18. Verified practice exercise

Practice on a dedicated temporary database using the sample changelog from section 3 and a Liquibase runtime verified to support update-to-tag.

**Phase 1 — Formulate hypotheses**

- List changesets that will run up to **release-2026.11.1**.
- List changesets that will run next when advancing to **release-2026.11.2**.
- Predict what happens if running update-to-tag R1 on a database already past R2.
- Distinguish the tagDatabase marker from the tag command.

**Phase 2 — Check tooling and changelog**

- Confirm Liquibase version/edition.
- Run validate on the sample changelog.
- Verify the presence and ordering of both tagDatabase markers.
- If update-to-tag-sql is available, preview SQL for R1 and confirm no R2 changes appear.

**Phase 3 — Update to R1**

- Run update-to-tag --tag=release-2026.11.1 on a fresh database.
- Inspect the customer table and status column.
- Confirm customer_audit does not exist yet, nor do region/internal_note.
- Query DATABASECHANGELOG to verify history executed up to marker R1.

**Phase 4 — Update to R2**

- Run update-to-tag --tag=release-2026.11.2.
- Verify existence of customer_audit table and region column.
- Confirm internal_note is still not created because it sits after R2.
- Check ORDEREXECUTED, TAG, and EXECTYPE in history.

**Phase 5 — Safe error experiments**

- Strictly on a dedicated test database, request a non-existent tag name and record the error message.
- Test a pre-release misplaced marker scenario to see why scope misses expectations.
- If the environment uses contexts/labels, test a conditional changeset before the marker to understand why having the same tag does not prove identical schema state.
- Never use production to test rollbacks or potentially data-destructive scenarios.

**Phase 6 — Evaluation**

Learners should be able to answer: **where does tagDatabase live in the changelog, what does update-to-tag constrain, which conditions can still prevent a pre-tag changeset from running, and what evidence proves the database actually reached the expected state?**

## 19. Review checklist before deploying to a tag

- Confirmed the exact Liquibase version/edition and verified update-to-tag availability?
- Target tag defined via **tagDatabase** in the active changelog, not solely via the runtime tag command?
- Tag name unique, stable, and matching the exact release to deploy?
- Marker placed after all approved changes and before any changes not yet authorized to run?
- Reviewed include file order, paths, and potential logicalFilePath impacts?
- Are there context/label/dbms/precondition rules causing pre-tag changesets to be selected differently across environments?
- Reconciled DATABASECHANGELOG against actual schema/data state prior to deployment?
- Used validate and the matching preview mode if supported by the runtime?
- Verified on a database with history and config close to the real environment?
- Planned for long-running DDL/DML, locks, and phased data migrations?
- Does the pipeline fail closed when the tag is missing, artifact is wrong, or privileges/edition are invalid?
- Clearly verified that update-to-tag **does not roll back** databases already past the milestone?
- Prepared an independently verified rollback/roll-forward plan?
- Recorded update results, tag, commit, Liquibase version, and post-deploy evidence?
- Preserved released changesets and markers intact to safeguard history/checksum integrity?

**Conclusion:** **update-to-tag** is how Liquibase updates up to **a boundary declared via tagDatabase in the changelog**, helping control the change scope of each release. The command does not replace context/label filters, preconditions, DATABASECHANGELOG management, or rollback procedures. Safe deployment requires placing markers accurately, verifying runtime command support, reviewing SQL and history on the exact database, and verifying actual schema/data afterward. Combining those steps with CI/CD and Spring Boot applications turns a tag milestone into a **traceable release control point**, rather than just a label stamped onto a database.

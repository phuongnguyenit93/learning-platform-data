# Checksums in Changeset Reconciliation

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, under the **Execution Model** chapter, a checksum is the verification digest Liquibase uses to detect whether the definition of an already-deployed changeset still matches its current definition in the changelog. This mechanism helps manage schema and data changes verifiably, keeps deployment history consistent across environments, and catches edits made to already-executed migrations.

After this lesson, you will be able to explain where checksums are generated and stored, distinguish checksums from changeset identities, read checksum validation errors, trace root causes of discrepancies, and choose safe remediation approaches in projects using Liquibase, Spring Boot, or CI/CD.

## 1. Where Do Checksums Fit in the Execution Model?

A changelog is a collection of changesets. Each changeset describes a unit of database change, such as creating a table, adding a column, loading reference data, or running SQL. Liquibase reads the changelog, determines which changesets have already executed, and decides which changesets need to run in the current update.

Liquibase maintains this history in the **DATABASECHANGELOG** table. Each recorded changeset has a history row containing information such as:

- **ID**, **AUTHOR**, and **FILENAME**: identify the changeset in the changelog.
- **DATEEXECUTED** and **ORDEREXECUTED**: recorded execution timestamp and sequence order.
- **EXECTYPE**: recorded execution type, such as EXECUTED or RERAN.
- **MD5SUM**: checksum of the changeset definition stored by Liquibase for reconciliation on subsequent runs.
- **LIQUIBASE**: Liquibase version that recorded the execution.

Checksums are therefore attached to each individual changeset recorded in history, not a single hash representing the entire changelog file. When reading a checksum error, first identify the exact history row by ID, AUTHOR, and FILENAME before drawing conclusions.

Two concepts must be distinguished:

- **Changeset identity** answers the question "Which changeset is this?". Liquibase relies on ID, AUTHOR, and changelog path (which can be controlled via logicalFilePath).
- **Checksum** answers the question "Does the current definition of this changeset match the content recorded previously?".

Two distinct changesets can have identical content yet remain two separate identities. Conversely, a changeset that keeps the same identity while having its content modified after deployment can trigger a checksum error.

## 2. How Does Liquibase Generate and Compare Checksums?

Conceptually, the process follows these steps:

1. Liquibase reads the changelog, processes included files, and builds the list of changesets to evaluate.
2. For each changeset, Liquibase looks up the matching record in DATABASECHANGELOG based on the changeset identity.
3. If the changeset is not in history, Liquibase treats it as an unapplied change. Once the changeset executes and is recorded successfully, Liquibase stores the processed definition's checksum in MD5SUM.
4. If the changeset already exists in history, Liquibase calculates a checksum from the current definition and compares it with the stored value.
5. If both values are valid and match, the changeset is considered already applied. If they do not match, Liquibase can halt during the validation step with a checksum error to prevent proceeding on an inconsistent migration history.

A value in MD5SUM typically follows a format consisting of a version prefix and a hash portion, for example **9:hash-value**. The prefix number indicates the checksum algorithm version Liquibase used. Do not assume all projects use the same prefix: the exact value depends on the Liquibase version and the project's history.

Liquibase uses checksums to verify the consistency of changeset definitions in migration history. It is not a cryptographic security signature or proof that the actual database schema strictly matches the changelog. Someone with database privileges can still alter the schema manually without the checksum in DATABASECHANGELOG automatically reflecting that change. Therefore, checksums must be paired with proper database access controls, disciplined migration processes, and schema state verification in operations.

Nor is a checksum simply a byte-for-byte hash of the entire changelog file. How Liquibase computes a checksum depends on change type, changelog format, and algorithm version. Certain differences in whitespace, comments, or metadata may be normalized or ignored. Do not assume every text edit will definitely change the checksum, nor rely on reformatting to evade checks. When in doubt, use the project's exact Liquibase version to run validation and inspect the history record.

## 3. Common Reconciliation Scenarios

| Scenario | Typical Outcome | Interpretation |
|---|---|---|
| Changeset has never run | No historical checksum to compare | Liquibase can execute the changeset and record its checksum |
| Changeset has run and current definition matches | Checksums match | Liquibase treats the changeset as already applied |
| Changeset has run, yet content has checksum-affecting edits | Checksum mismatch | Validation can fail and halt the update |
| Changeset with runOnChange is edited | Liquibase can re-run the changeset per runOnChange policy | Suitable for replaceable objects such as views or stored procedures |
| Old checksum record needs handling after algorithm version change | May require compatibility handling or controlled checksum recalculation | Identify the Liquibase version and cause before taking action |

A common mistake is directly editing an already-run changeset—for instance, increasing a column length from VARCHAR(120) to VARCHAR(255) inside the original table-creation changeset. In deployed environments, the database still holds the structure created by the old version, while the current changelog describes the new content. Checksums catch this discrepancy; they do not automatically turn the new edit into a safe migration.

Another scenario occurs when two environments were deployed from two different artifacts. A test environment may have run one version of a changeset, while a release branch later modified that same changeset. When the new artifact reaches the environment that ran the earlier version, Liquibase detects a checksum mismatch. This is a signal to trace build and deployment history, not a reason to immediately wipe history.

## 4. Inspecting Checksums When an Error Occurs

When Liquibase reports a validation error, first preserve the exact error message verbatim, including the changeset identity and both checksum values if shown. Then inspect the changelog state and database history using the exact same Liquibase version that the application or pipeline uses.

Useful CLI commands:

~~~bash
liquibase validate
liquibase status --verbose
liquibase history
~~~

- **liquibase validate** checks the changelog and supported validation rules, including checksum verification.
- **liquibase status --verbose** lets you view changesets still pending application.
- **liquibase history** displays the deployment history recorded by Liquibase.

You can query the history table directly to inspect a specific changeset's checksum. SQL syntax may require adjustments for your DBMS:

~~~sql
SELECT
    ID,
    AUTHOR,
    FILENAME,
    MD5SUM,
    EXECTYPE,
    DATEEXECUTED,
    ORDEREXECUTED
FROM DATABASECHANGELOG
WHERE ID = '2026-11-19-001'
  AND AUTHOR = 'platform';
~~~

Correlate the results against the changelog packaged inside the deployed artifact and the commit used to build the artifact in the earlier environment. If an ID appears with a different FILENAME than expected, check for moved or renamed changelog files, include configurations, and logicalFilePath. Path changes can affect changeset identity, whereas checksums are only one part of history control.

An investigation sequence you can follow:

1. Record the environment, database, Liquibase version, artifact, and commit being deployed.
2. Identify the exact ID, AUTHOR, and FILENAME in the error message.
3. Read the corresponding row in DATABASECHANGELOG, especially MD5SUM and EXECTYPE.
4. Compare the current changeset against the changelog version previously deployed to that environment.
5. Check whether the change originated from a commit, merge, cherry-pick, artifact rebuild, path change, or Liquibase upgrade.
6. Choose a remediation suited to the database state and deployment history; re-run validation before proceeding.

Do not look solely at the hash string and conclude the database is corrupted. Find the root cause that created the mismatch between the migration definition and the recorded history.

## 5. Choosing the Right Remediation

### 5.1. Creating a New Changeset for Subsequent Schema Changes

For migrations already deployed to any shared environment, the standard safe practice is to leave the old changeset untouched and create a new changeset describing the next change. For example, if the first changeset created an email column with length 120, and a new requirement increases the length to 255, create a new changeset using modifyDataType.

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-19-001
      author: platform
      changes:
        - createTable:
            tableName: customer
            columns:
              - column:
                  name: id
                  type: BIGINT
                  autoIncrement: true
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: email
                  type: VARCHAR(120)
                  constraints:
                    nullable: false

  - changeSet:
      id: 2026-11-19-002
      author: platform
      changes:
        - modifyDataType:
            tableName: customer
            columnName: email
            newDataType: VARCHAR(255)
~~~

Upon deployment, Liquibase recognizes the first changeset as already run and proceeds to the second changeset. History captures both the initial change and the later adjustment. This approach supports rollbacks, incident investigations, and reproducing databases in new environments far better than rewriting history.

If the old changeset exists only in a personal environment and has not been shared or deployed, the team may agree to edit it before release. The essential condition is that all target environments share the exact same history and artifact before a changeset is considered released.

### 5.2. Restoring the Deployed Definition

If a changeset was accidentally edited after deployment, restore the changeset's content to the exact released version. Then place the new requirement into a new changeset. Restoration must be based on a verifiable commit or artifact, never by guessing the prior content.

### 5.3. Using runOnChange for Replaceable Objects

Some database objects are managed by replacing their definitions, such as views or stored procedures. In those cases, **runOnChange: true** may be appropriate because Liquibase re-runs the changeset whenever its checksum changes.

Example using formatted SQL:

~~~sql
--liquibase formatted sql
--changeset platform:active-customer-view runOnChange:true
CREATE OR REPLACE VIEW active_customer AS
SELECT id, email
FROM customer
WHERE status = 'ACTIVE';
~~~

This approach fits when the statement is designed to replace an existing object and can run repeatedly and safely under the DBMS's rules. Do not enable runOnChange across the board for table creation, column additions, or one-time data loads. For sequential structural changes, new changesets are usually easier to control.

**runAlways** serves a different purpose: it requires a changeset to run on every eligible update. It should not be treated as a checksum-error workaround. Choose attributes based on desired execution behavior and verify how your Liquibase version handles that changeset.

### 5.4. Declaring validCheckSum with an Approved Rationale

**validCheckSum** allows declaring a specific accepted checksum for a changeset. This mechanism can be useful when the team has verified an intentional historical change and needs Liquibase to accept either the old checksum or an explicitly defined checksum.

Illustrative example in XML:

~~~xml
<changeSet id="2026-11-19-001" author="platform">
    <validCheckSum>8:old-checksum-value</validCheckSum>
    <!-- Defined changes -->
</changeSet>
~~~

The example value must be replaced with the actual checksum verified from the system's history. **validCheckSum** allows validation to accept the listed value; it does not re-run the changeset or synchronize the actual database schema. Avoid wildcard values that accept any checksum, such as **1:any**, in routine operations because they disable detection of unintended edits.

### 5.5. Using clear-checksums in Controlled Cases

The **clear-checksums** command clears the checksum values stored in DATABASECHANGELOG. During the next update, Liquibase recalculates checksums and writes new values for recorded changesets.

~~~bash
liquibase clear-checksums
liquibase update
~~~

This command does not re-run all deployed changesets. It modifies checksum metadata in history so Liquibase can recompute the values. Consequently, if the current changelog was wrongly edited, clearing checksums and updating can cause the new definition to be accepted while the database still reflects the old deployment. Drift between the schema and changelog can be hidden.

Only use clear-checksums once you understand the root cause, determine the blast radius, align with the database administrator, and have a post-operation verification plan. Never edit the MD5SUM column directly with SQL to force two values to match. Likewise, never run this command as a knee-jerk reaction every time a checksum error appears.

## 6. Managing Checksums Across Multiple Environments

In a standard development workflow, the same changeset progresses through development, testing, staging, and production. When every environment uses the same artifact and the same Liquibase version, the checksum for the same changeset definition reconciles consistently. Environments may hold different data, yet differing data is no reason to edit the content of a released changeset.

Several principles help avoid discrepancies:

- Package the changelog alongside the application version or a migration artifact traceable to a specific commit.
- Use the same Liquibase version on developer workstations, CI/CD pipelines, and deployment environments; treat version upgrades as tested changes.
- Do not edit released changesets. All subsequent schema changes are added as new changesets, unless explicitly designed for runOnChange.
- Keep changelog paths and logicalFilePath stable so changeset identities do not shift unexpectedly.
- Do not maintain different changelog content per environment just to handle environment-specific data. Use contexts, labels, dbms, or preconditions as intended and verify their effects.
- Let only one deployment process be responsible for running migrations at a time. If multiple Spring Boot replicas auto-run Liquibase on startup, control deployment order and locking to avoid update contention.

The checksum prefix also reminds teams that algorithm versions can change across Liquibase releases. When upgrading Liquibase, read the target version's compatibility notes, run validation against a representative database copy, and inspect how that version handles legacy checksums. Never manually edit prefixes or hash values in DATABASECHANGELOG. Using a consistent Liquibase version in the pipeline prevents environments from interpreting history under different tool versions.

## 7. Integrating with Spring Boot and CI/CD

Spring Boot can run Liquibase automatically on startup when Liquibase is enabled and a valid changelog exists on the classpath. Common configuration:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
~~~

When the application starts, Liquibase reads the changelog and reconciles it against DATABASECHANGELOG in the configured database. If an already-deployed changeset has an invalid checksum, startup or update can fail. Therefore, a checksum error in production must be handled as a migration release issue—never resolved by automatically wiping history just to let the application boot.

For multi-instance systems, teams usually find it easier to control when migrations are separated into a dedicated deployment step: the pipeline runs validation, executes migrations via a controlled job, verifies the outcome, and only then brings new application instances into service. If you choose to let Spring Boot run migrations on startup, ensure your configuration and rollout strategy safely handle multiple instances starting concurrently.

A CI/CD pipeline can follow this sequence:

1. Check out the commit and build an artifact containing the changelog matching the application version.
2. Run **liquibase validate** using the Liquibase version pinned in the project.
3. Run migrations on a fresh test database to verify schema creation from scratch.
4. Run migrations on a database upgraded from the previous version to verify the real upgrade path.
5. On release, use the exact tested artifact and deploy migrations in a controlled step.
6. Record the artifact version, commit, Liquibase version, and deployment outcome for traceability when checksums differ across environments.

Testing on a fresh database alone is insufficient: a changelog might build a schema cleanly from scratch yet still fail when upgrading a database with existing history. Hence, testing both fresh-install and upgrade paths catches post-deployment changeset edits early.

## 8. Pre-Resolution Checklist for Checksum Errors

Before allowing the pipeline to proceed, confirm:

- Identified the exact changeset via ID, AUTHOR, and FILENAME.
- Inspected MD5SUM, EXECTYPE, and deployment timestamp in DATABASECHANGELOG.
- Identified the exact artifact and commit actually deployed to the failing environment.
- Compared the current changelog against the version previously deployed.
- Checked for Liquibase version differences and changelog path changes.
- Selected an explainable, verifiable remediation: restore old content, add a new changeset, use approved runOnChange or validCheckSum, or recompute checksums inside a controlled procedure.
- Re-ran validation and verified database state after remediation.

Checksums are the mechanism Liquibase uses to detect unexpected modifications to recorded changeset definitions. By clearly understanding the relationship between identity, checksums, and DATABASECHANGELOG, teams can protect migration immutability, detect mismatches between artifacts and deployment history, and handle Liquibase upgrades and multi-environment releases verifiably.

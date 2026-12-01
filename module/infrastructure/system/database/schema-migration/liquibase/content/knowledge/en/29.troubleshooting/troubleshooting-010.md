# Result Differences Across Developer Machines, CI, and Production

## 1. Identifying the Problem

In the DATABASE_SCHEMA_MIGRATION_LIQUIBASE module, Liquibase manages schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history. Teams also need to verify migrations, prepare rollbacks, coordinate multiple environments, and integrate Spring Boot or CI/CD. A common scenario is that the exact same change works on a developer's machine yet fails in CI, or CI reports success while production generates different SQL, skips changesets, or creates objects in an unexpected schema.

This symptom is often dismissed as "the environments are different," yet root causes can lie across multiple independent layers:

- Source code, commits, artifacts, or changelog resources differ.
- Java, Spring Boot, Liquibase core, extensions, JDBC drivers, or build plugins differ in version.
- Active profiles, environment variables, contexts, labels, parameters, schemas, or datasources have different effective values.
- DBMSs differ in engine, edition, server version, compatibility mode, or session settings.
- Databases differ in data, objects, privileges, Liquibase history, or lock states.
- Execution timing, deployment order, concurrent runners, or transaction states differ.

The critical task is pinpointing **the first difference capable of altering the outcome**, then reproducing it in a test environment. Re-running commands repeatedly on the same machine or immediately editing the changelog upon seeing an error usually obscures the root cause.

After this lesson, you will be able to build an environment fingerprint, compare effective configurations, reproduce migrations in CI and production-like databases, inspect Liquibase history, distinguish source errors from environmental errors, and embed consistency checks into pipelines.

## 2. Classifying Differences by Layer

### 2.1. Source and Artifacts

Two environments may not actually run the same content despite sharing a release name:

- Developer runs uncommitted changelog files; CI checks out a different commit.
- CI rebuilds from the latest source while production deploys an older released artifact.
- SQL files referenced by `sqlFile` were not packaged into the JAR or are absent from the working directory.
- Master changelog includes files via relative paths, yet differing working directories resolve files differently.
- A resource was excluded by build configuration, Maven/Gradle profiles, or packaging rules.
- A container image carries a static tag, yet the image content changed or the registry points to a different digest.

Cross-check commit SHAs, artifact checksums/digests, changelog resource lists, and build versions. Never rely solely on branch names or mutable tags as proof two environments run the same artifact.

### 2.2. Toolchain and Dependencies

Liquibase does not run in isolation. Outcomes can be affected by:

| Component | Potential Differences Caused |
|---|---|
| Java runtime/JDK | Encoding, TLS, timezone, class loading, runtime APIs and behavior |
| Spring Boot | Auto-configuration, property binding, dependency management |
| Liquibase core/CLI | Parser, SQL generator, checksums, commands, and default behavior |
| Extensions | Change types, preconditions, service registration, and API compatibility |
| JDBC driver | Metadata, authentication, transactions, data types, and exceptions |
| Maven/Gradle plugins | Dependency resolution, resource filtering, build lifecycle |
| OS/container image | Locale, timezone database, CA certificates, filesystem, and line endings |

A developer workstation may run a globally installed Liquibase CLI while CI uses the Liquibase library managed by Spring Boot. Those two versions may parse the same changelog or generate SQL differently. Record the actual version of the executing process, not just the version declared in build files.

### 2.3. Effective Configuration

Values directly affecting the changeset set or SQL include:

- `spring.profiles.active` and simultaneously activated profiles.
- `spring.liquibase.enabled` and `spring.liquibase.change-log`.
- `spring.liquibase.contexts` and `spring.liquibase.label-filter`.
- `spring.liquibase.default-schema`, `spring.liquibase.liquibase-schema`, catalog, and tablespace.
- Liquibase parameters passed via Spring Boot, CLI, or properties files.
- JDBC URL, database/catalog, username, driver properties, and session settings.
- Environment variables, command-line arguments, ConfigMaps, Secrets, and external configurations.

Values in `application.yml` are not necessarily final. Environment variables, command-line arguments, additional profiles, or platform-supplied property sources can override them. Therefore, inspect the **runtime-bound values** after redacting passwords and tokens.

### 2.4. DBMS and Database State

Even when connecting to the same DBMS family, databases can still differ in:

- Server version, edition, compatibility level, or installed extensions.
- Collation, character set, case sensitivity, SQL mode, and timezone.
- Default schema, search path, current catalog, owner, and privileges.
- Objects manually created or altered by a DBA outside Liquibase.
- Existing data causing preconditions or constraints to yield different outcomes.
- `DATABASECHANGELOG` containing different history—changesets ran in one environment but not another.
- `DATABASECHANGELOGLOCK` still holding a lock from a terminated runner.

"Same PostgreSQL" or "same SQL Server" is insufficient to conclude environments are equivalent. Compare server versions, session configs, schemas, privileges, and relevant data states.

## 3. Building an Environment Fingerprint

Before investigating, create a concise record for each run. The fingerprint contains no secrets, yet suffices to identify the executing process and target database.

| Group | Details to Record |
|---|---|
| Release | Commit SHA, build number, artifact version, and checksum |
| Runtime | Java vendor/version, OS/container image digest |
| Framework | Spring Boot version and active profiles |
| Migration engine | Liquibase core/CLI version, extension versions |
| Driver | JDBC driver name/version |
| Database | DBMS product/version, target database/catalog, and schema |
| Filters | Contexts, label filter, DBMS filter, and non-sensitive parameters |
| Changelog | Master changelog, logical file paths, and resource list |
| Security | Principal/role used and relevant schema grants |
| Execution | Timestamp, pipeline/job ID, runner identity, duration, and exit code |

Sanitized record example:

~~~text
release.commit=8f3a1c2...
release.artifact=orders-service:2026.11.19
runtime.java=21
spring.boot=3.x.y
liquibase.core=4.x.y
liquibase.extension.custom=1.x.y
jdbc.driver=PostgreSQL JDBC 42.x
database.product=PostgreSQL
database.serverVersion=16.x
database.name=orders_test
database.schema=app_test
liquibase.schema=liquibase_meta
spring.profiles.active=test
liquibase.contexts=common,test
liquibase.labelFilter=baseline,release-2026-11
liquibase.changeLog=classpath:/db/changelog/db.changelog-master.yaml
~~~

Versions in this example only illustrate the recording format, not a recommended compatibility matrix. Record exact versions from the real runtime and database.

### 3.1. Do Not Log Credentials

Never log passwords, access tokens, private keys, or JDBC URLs containing user/password pairs. You may record redacted hosts, database names, non-sensitive driver properties, and principal names. If hostnames or database names are sensitive, use stable internal identifiers for comparison.

Never dump the entire Spring Environment, all system properties, or Secret contents just to inspect configuration. Use an allowlist of properties to inspect and mask sensitive fields.

### 3.2. Store Alongside Migration Results

The fingerprint should be paired with:

- Reviewed SQL preview or `update-sql`.
- `validate` and `status --verbose` output.
- Migration logs and the list of executed changesets.
- Blank-database and history-database test reports.
- Post-migration smoke test results.

That way, when production diverges from CI, the team can compare the two runs field by field instead of relying on memory.

## 4. Verifying Source, Changelogs, and Artifacts

### 4.1. Ensure Same Commit and Same Artifact

Check:

1. Commit SHA used by developer, CI, and production.
2. Whether the artifact built from that commit keeps the exact same checksum/digest across deployment stages.
3. Whether the JAR/container contains the master changelog and all included files.
4. Whether all `sqlFile`, `include`, and `includeAll` declarations resolve to the right resources.
5. That no changelog files are generated or modified outside the build workflow.

If CI builds one artifact for testing and production rebuilds from a branch, the two environments may no longer hold identical contents. Promote the exact tested artifact to staging/production instead of rebuilding uncontrolled.

### 4.2. Checking Include Paths

With a changelog structured like:

~~~yaml
databaseChangeLog:
  - include:
      file: changes/001-create-customer.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/002-add-order-index.yaml
      relativeToChangelogFile: true
~~~

`relativeToChangelogFile: true` ensures paths resolve relative to the changelog containing the include declaration. Using paths dependent on working directory can yield different outcomes across IDE, CLI, JAR, and containers. Inspect the actual resources inside the packaged artifact.

### 4.3. Keeping Changeset Identities Stable

Liquibase identifies changesets using components such as `id`, `author`, and file path/`logicalFilePath`. When moving or renaming files, review `logicalFilePath` and identification behavior in your Liquibase version. If the same changeset is recognized under a new file path, Liquibase may treat it as an unexecuted changeset.

Never arbitrarily alter `id`, `author`, or logical path to "clean up" deployed changelogs. If files must be reorganized, test on a database copy with history and confirm Liquibase still recognizes old changesets properly.

## 5. Comparing Toolchains and Dependencies

### 5.1. Verify Actual Versions

Record Java and Liquibase versions directly from the CI process or migration job itself. For the CLI, run:

~~~bash
liquibase --version
java -version
~~~

For Maven:

~~~bash
mvn dependency:tree
~~~

For Gradle:

~~~bash
./gradlew dependencies
~~~

Run the build tool commands appropriate for your project; compare output between local and CI environments. Never inspect only `pom.xml` or `build.gradle` versions: BOMs, plugins, dependency constraints, and transitive dependencies can determine the resolved runtime version.

### 5.2. CLI and Spring Boot May Use Two Different Liquibase Versions

A pipeline may run the Liquibase CLI to generate SQL previews, while the Spring Boot application runs Liquibase core from the classpath at startup. If the two versions or extensions differ:

- The parser may interpret changelogs differently.
- The SQL generator may emit different syntax.
- Preconditions or custom change types may not register identically.
- Checksums/history may be processed differently per version.

Align core, extension, and JDBC driver versions where architecture permits. If differing versions are unavoidable, document why and test both execution paths.

### 5.3. Inspect Extension Classpaths

If CI recognizes a custom change type yet production does not:

- Compare dependency trees and extension scopes.
- Check whether the extension is on the runtime classpath or only the build/test classpath.
- Inspect service descriptors/SPI files after packaging.
- Inspect classloaders and transitive dependencies.
- Run tests against the final packaged artifact, not just from the IDE.

`ClassNotFoundException`, `NoSuchMethodError`, or "unknown change type" errors usually point to dependency/API/classpath issues before SQL even enters the picture.

## 6. Comparing Effective Spring Boot and Liquibase Configuration

### 6.1. Active Profiles

Record every active profile, not just the intended one. For example, `dev,metrics` can combine multiple profile files; a property in a secondary profile or environment variable can override Liquibase settings.

Verify these values:

| Property | What to Confirm |
|---|---|
| `spring.profiles.active` | Actual active profile list |
| `spring.liquibase.enabled` | Whether Liquibase actually runs in this process |
| `spring.liquibase.change-log` | Resolved master changelog |
| `spring.liquibase.contexts` | Passed contexts |
| `spring.liquibase.label-filter` | Effective label expression |
| `spring.liquibase.default-schema` | Default schema for objects |
| `spring.liquibase.liquibase-schema` | Metadata schema |
| `spring.liquibase.parameters.*` | Parameter values after binding |

Property names and binding behavior can vary across Spring Boot versions. Verify against documentation/metadata for your running version, especially when upgrading Spring Boot or Liquibase.

### 6.2. Contexts and Labels Alter the Changeset Set

Example:

~~~yaml
spring:
  liquibase:
    contexts: common,prod
    label-filter: baseline,release-2026-11
~~~

If local uses `common,dev` while production uses `common,prod`, changesets tagged with specific contexts will be selected differently. Label filters can also exclude changesets even when contexts match. Changesets declaring no context/label follow specific selection rules; never treat blank fields as a production safeguard.

To diagnose:

1. Read `context`/`label` on the changeset in question.
2. Record the effective filters in each environment.
3. Run `status --verbose` with the exact filters.
4. Run `update-sql` with the exact changelog, DBMS, parameters, and schema.
5. Compare pending changeset lists and SQL previews.

Do not alter contexts/labels merely to make CI and production match before verifying which environment follows the intended release policy.

### 6.3. Parameters and Schemas

A parameter like `${appSchema}` can be passed via profile or CLI. If local substitutes `app_dev`, CI substitutes `app_ci`, and production substitutes `app`, the same changeset targets different schemas. That is intentional when controlled, yet hazardous if a value is missing or overridden.

Cross-check:

- `default-schema` versus explicitly declared `schemaName`.
- `liquibase-schema` versus the schema holding `DATABASECHANGELOG`/`DATABASECHANGELOGLOCK`.
- Parameters in Spring Boot versus parameters in the CLI.
- Catalog/database in the JDBC URL versus schemas passed into the changelog.

Do not assume `default-schema` auto-creates schemas or parameters substituted properly just because the application started. Inspect the SQL preview and actual objects.

## 7. Comparing DBMS, Drivers, and Sessions

### 7.1. Confirm the Target Database

A critical failure occurs when Liquibase executes against a different database than the one the team is inspecting. Before running `update`, verify:

- DBMS product name and server version.
- Host/endpoint and port (redacting sensitive details).
- Database/catalog/service name.
- Current user, current schema, and default schema.
- JDBC driver name/version.
- TLS/authentication mode.

Never treat a variable name like `PROD_DB_URL` or profile name `prod` as proof of the right target. Inspect actual connection values and the identity returned by the database itself.

### 7.2. Inspect Session Configuration

Session state affects how the DBMS resolves names and executes SQL:

- PostgreSQL: `search_path`, role, timezone, collation, and session settings.
- MySQL: `sql_mode`, default database, character set, collation, and timezone.
- SQL Server: database context, default schema, compatibility level, collation, and `SET` options.
- Oracle: current schema, NLS settings, session timezone, edition, and privileges.

If SQL does not qualify schemas explicitly, the same statement can create objects in different places depending on session state. Prefer explicit schema qualification in changelogs where appropriate and verify session settings in every environment.

### 7.3. JDBC Metadata and SQL Generation

Liquibase relies on JDBC metadata to snapshot databases and perform checks. Different driver versions or server metadata can cause:

- Objects to disappear from snapshots.
- Schemas/catalogs to be classified differently.
- Data types/default expressions to be recognized differently.
- Diffs to report unexpected discrepancies.
- Preconditions or change types to take different branches.

Compare driver versions and metadata outputs before concluding a changelog is wrong. When supporting multiple DBMSs, generate `update-sql` separately for each supported engine/version.

## 8. Comparing Data and Liquibase History

### 8.1. Initial Data Affects Preconditions

A changeset may only run when tables, columns, data, or constraints satisfy preconditions. A sparse local database may pass, while production contains duplicate rows or `NULL`s that cause the migration to fail.

Example precondition checking for duplicate data:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: add-unique-email
      author: database-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - sqlCheck:
            expectedResult: "0"
            sql: |
              SELECT COUNT(*)
              FROM (
                SELECT email
                FROM app.customer
                GROUP BY email
                HAVING COUNT(*) > 1
              ) duplicates
      changes:
        - addUniqueConstraint:
            schemaName: app
            tableName: customer
            columnNames: email
            constraintName: uq_customer_email
~~~

Adapt examples to actual SQL syntax and DBMS behavior. The goal is validating data conditions prior to creating a unique constraint; production holds historical data and can reveal duplicates absent locally.

Never change `onFail: HALT` to `MARK_RAN` just to turn the pipeline green. `MARK_RAN` records the changeset without executing the change, leaving the actual schema missing the expected constraint. Use it only when semantics were deliberately designed, postconditions are verified, and it is reviewed.

### 8.2. Reconciling DATABASECHANGELOG

Each database has its own deployment history. Compare:

- `ID`, `AUTHOR`, `FILENAME`, or logical path.
- `MD5SUM`/checksum.
- `DATEEXECUTED`, `ORDEREXECUTED`, and `DEPLOYMENT_ID` if present.
- `EXECTYPE` such as `EXECUTED`, `RERAN`, `MARK_RAN`, or version-specific statuses.
- Which changesets are pending, executed, or marked ran.

Never merely count rows. Two databases with identical changeset counts can still hold different histories. Compare the full set of changeset identities and states, then inspect physical objects and data.

### 8.3. Checksum Mismatch

If one environment reports a checksum mismatch while another does not:

1. Identify the changeset, file path, and stored checksum.
2. Compare released changelog source against current source.
3. Check the Liquibase version and checksum version.
4. Determine whether the changeset was edited after running in that environment.
5. Test on a database copy sharing the same history before making changes.

Never use `clearCheckSums` as a default fix. That command forces checksum recalculation; it neither proves changeset content is valid nor restores schemas. Never delete `DATABASECHANGELOG` rows or edit checksums manually to hide discrepancies.

### 8.4. Distinguishing Schema Drift from Migration History

A DBA might modify an object directly in production without updating changelogs. In that case:

- `DATABASECHANGELOG` shows the changeset already ran.
- Actual schema differs from what the changeset intended to create.
- Subsequent migrations fail because objects already exist or definitions diverge.

Compare the actual schema using snapshots/diffs or appropriate metadata queries. When drift is detected, trace its origin and align on a controlled remedial changeset. Never edit history to pretend an object was never deployed.

## 9. Differences Due to Privileges, Locks, and Execution Order

### 9.1. Different Database Privileges

Local developers often connect as broad-privilege users, whereas CI or production uses restricted migration accounts. A changeset can succeed locally yet fail due to:

- Missing `CREATE`, `ALTER`, `DROP`, `INDEX`, or `REFERENCES` privileges.
- Missing privileges to create sequences, views, routines, or triggers.
- Missing write privileges on `DATABASECHANGELOG`/`DATABASECHANGELOGLOCK`.
- Missing read privileges on catalogs or tables queried by preconditions.
- Objects owned by another user or schemas disallowing object creation.

Compare effective principals and grants. Never solve this by granting DBA/superuser rights across environments. Grant exact privileges on the right objects/schemas and retest using the pipeline's actual migration principal.

### 9.2. Locks and Multiple Concurrent Runners

A CI job and a Spring Boot application might both run Liquibase; or two release pipelines might update the same database concurrently. `DATABASECHANGELOGLOCK` coordinates Liquibase runners sharing metadata, yet does not protect against manual edits or DDL outside Liquibase.

When facing a lock wait:

1. Identify which job/instance is currently running migrations.
2. Check runner logs and start timestamps.
3. Verify whether the process is still alive or dead.
4. Check the last changeset, created objects, and history.
5. Release the lock per runbook only after confirming no runner still owns it.

Never delete the lock row immediately upon seeing a timeout. DDL may have partially executed, especially on DBMSs with auto-committing DDL or without transactional DDL for that operation.

### 9.3. Deployment Order and Application Versions

Production may run migrations before rolling out the application, whereas local startup migrations run after the application initializes its datasource. If a schema change breaks backward compatibility, old or new application instances can fail depending on ordering.

Prefer an expand-contract strategy:

1. Add new structures compatible with the old application.
2. Deploy application versions capable of working with both old and new structures.
3. Backfill, verify data, and shift traffic.
4. Drop old structures only in a later release once no consumers remain.

Document migration, deployment, and rollout ordering per environment.

## 10. Ordered Diagnostic Workflow

When local, CI, and production yield different results, follow this sequence:

### Step 1: Freeze Evidence

Save commit, artifact digest, toolchain versions, logs, SQL previews, filters, and timestamps. Avoid modifying changelogs or configuration before capturing an initial baseline.

### Step 2: Verify Target

Confirm DBMS, server version, database/catalog, schema, principal, and JDBC driver. Rule out running against the wrong database or schema.

### Step 3: Compare Source and Classpath

Compare commit, artifact, changelog resources, include paths, Liquibase core, extensions, and drivers. Inspect the actual JAR/container.

### Step 4: Compare Effective Configuration

Compare profiles, contexts, labels, parameters, default schema, Liquibase schema, JDBC properties, and session settings. Check overriding property sources.

### Step 5: Compare Changeset Sets

Run `validate`, `status --verbose`, and `update-sql` with the exact version/configuration. Compare pending changesets, SQL, and ordering.

### Step 6: Compare History and Schema

Compare `DATABASECHANGELOG`, checksums, execution types, locks, and actual objects. Check data relevant to preconditions/constraints.

### Step 7: Check Privileges and Concurrency

Run using the exact migration principal; check for other runners, lock waits, transaction boundaries, and catalog/object privileges.

### Step 8: Reproduce in a Production-Like Environment

Restore a sanitized snapshot or generate a representative synthetic dataset. Use the exact artifact, DBMS version, driver, parameters, and principal. Change only one variable per test run to isolate the differing factor.

### Step 9: Fix Root Cause and Add a Regression Check

Fix configuration, dependencies, privileges, changelogs, or deployment workflow at the exact failing layer. Add pipeline checks so the discrepancy cannot recur.

## 11. Useful Diagnostic Commands

Run commands using the exact changelog, version, JDBC driver, contexts, labels, parameters, and schema used by the real environment. Flag passing syntax may vary by Liquibase version and configuration management.

~~~bash
liquibase --version
liquibase validate
liquibase status --verbose
liquibase update-sql
~~~

Meaning:

- `--version`: confirms the actual Liquibase CLI version.
- `validate`: checks changelog and verifiable references without executing migrations.
- `status --verbose`: lists undeployed changesets under active filters.
- `update-sql`: generates expected SQL for review; does not replace running `update` on a test database.

When using `diff`/`diff-changelog`, configure reference and target databases properly and understand snapshot/metadata behavior per DBMS. `diff` detects structural discrepancies, yet does not identify their origin or safe remediation.

In Spring Boot, CLI commands only provide a fair comparison if they use the exact same effective configuration as the application. A `liquibase.properties` file with different contexts or parameters is not an equivalent reproduction.

## 12. Reproducing and Testing in CI

### 12.1. Use a Representative DBMS

If production runs PostgreSQL, test migrations on PostgreSQL at the same major version or an approved equivalent. H2 can be useful for application logic unit tests, yet never validates PostgreSQL/MySQL/SQL Server/Oracle SQL generators, DDL, metadata, collations, locks, or transactions.

### 12.2. Test Both Blank Databases and History Databases

Different scenarios catch different failures:

| State | Failures Typically Caught |
|---|---|
| Blank database | Missing includes, wrong object creation order, missing bootstrap/schema, broken fresh installs |
| History database | Checksum mismatches, wrong pending changesets, data-dependent preconditions, schema drift |
| Representative-data database | Duplicates, `NULL`s, FK violations, slow backfills, uncreatable constraints |

Never test `update` only on a fresh empty database and conclude production is safe.

### 12.3. A Reference Migration Pipeline

~~~text
Checkout exact commit
        |
        v
Build one immutable artifact
        |
        v
Record Java / Liquibase / JDBC / extension versions
        |
        v
Resolve effective profile, contexts, labels and schemas
        |
        v
Validate changelog
        |
        v
Run status and generate update-sql
        |
        v
Test fresh DB and upgraded DB on target DBMS
        |
        v
Review SQL, data checks, permissions and rollback plan
        |
        v
Approve target and promote the same artifact
        |
        v
Run production migration once
        |
        v
Verify history, schema, data and application health
~~~

The pipeline should halt if the target fails allowlist checks, artifact digests mismatch, unexpected changesets appear pending, SQL previews show unreviewed edits, extensions are missing, or test migrations fail.

### 12.4. Keep CI and Production Configurations Comparable

Environments do not need identical contexts, schemas, or credentials; intentional differences are normal. What matters is that differences are declared and reviewed. Use the exact same artifact and tool versions, while storing per-environment configs separately for reproducibility.

## 13. Symptoms and Resolution Table

| Symptom | Common Cause | First Thing to Check |
|---|---|---|
| Works locally, CI reports unknown change type | Missing extension or different version/classpath | Dependency tree, runtime classpath, SPI |
| CI runs, production sees no changesets | Different context/label/profile | Effective filters and `status --verbose` |
| Production creates objects in unexpected schema | Parameter, default schema, or session search path | SQL preview, `schemaName`, and current schema |
| Local passes, production unique constraint fails | Production data has duplicates/`NULL`s | Precondition queries on representative dataset |
| One environment reports checksum mismatch | Changeset edited or version/history differs | Released source, checksum, and Liquibase version |
| SQL previews differ | DBMS, driver, version, parameter, or extension | DBMS and toolchain fingerprint |
| CI passes yet application startup fails | CLI and Spring Boot use different configs/versions | Auto-configuration, datasource, classpath |
| Migration times out in production | Large dataset, locks, index builds, transactions | Execution plan, lock waits, duration, and DB size |
| Liquibase lock not released | Old runner, killed job, or failure mid-DDL | Active processes and object state |
| A changeset is skipped | Precondition, context/label, or `MARK_RAN` | Precondition logs, history, and filters |
| Local runs as admin, CI gets permission denied | Overly broad local privileges | Grants on the migration principal |
| Rerunning yields different results | Mutating data, nondeterministic SQL, or multiple runners | Idempotency, input data, and execution order |
| CI has resource yet production JAR lacks it | Different build resource filtering/packaging | JAR/image contents and include paths |
| Dates/times differ across environments | Different timezone/session/clock | UTC, DB session timezone, and expressions |

## 14. Remedies That Easily Worsen the Problem

- **Never edit already-run changesets to make environments match.** Create a new changeset or restore released content after verifying checksums.
- **Never run `clearCheckSums` wholesale.** Use it only after identifying the cause and understanding its historical impact.
- **Never delete `DATABASECHANGELOG` or lock rows arbitrarily.** That can make Liquibase rerun DDL or conceal incomplete state.
- **Never switch preconditions to `MARK_RAN` just to make CI green.** Prove expected objects/data already exist and add post-checks.
- **Never grant DBA rights to CI or applications just to bypass permission errors.** Identify the exact privileges required by the changeset.
- **Never run `update` directly on production "just to see what happens."** Generate SQL, review, test on a representative DBMS, and approve first.
- **Never rebuild a separate artifact for production skipping tests.** Promote the exact verified artifact.
- **Never retry blindly after a timeout.** DDL may have executed even if the client never received a response.

## 15. Investigation Example: CI Shows Pending Changeset, Production Does Not

Suppose changeset `add-customer-status` has `context: common`, `label: release-2026-11`. CI lists the changeset as pending and SQL preview shows `ALTER TABLE`; production reports no pending changesets.

Steps:

1. Confirm both use the exact same commit, artifact, Liquibase core, and extensions.
2. Compare master changelog, include paths, and logical file paths.
3. Record effective context and label filters. If production uses a label filter excluding `release-2026-11`, the changeset is filtered out of selection.
4. Check `DATABASECHANGELOG` in production by `ID`, `AUTHOR`, and `FILENAME`.
5. If the row exists, inspect `EXECTYPE`, checksum, and actual objects.
6. If the row does not exist yet `status` omits it, check filters, preconditions, and DBMS applicability.
7. Run `update-sql` with sanitized production config on a cloned database.
8. Determine whether production already has the object from manual work before deciding on a remedial changeset.

Never conclude production is safe just because `status` shows zero pending changesets. Confirm the right changesets are selected, history is accurate, and actual objects match.

## 16. Investigation Example: Local Passes Yet Production Fails Adding a Unique Constraint

A developer tests on a fresh database with a few sample rows where emails are unique. Production holds historical data with multiple rows sharing the same email after case normalization.

Remediation workflow:

1. Obtain a sanitized copy of production data or generate a synthetic dataset preserving duplicate distributions.
2. Run duplicate-detection queries using the exact collation/case sensitivity of the production DBMS.
3. Clarify business rules: are emails case-insensitive, are `NULL`s allowed, and which record should be kept?
4. Write a controlled data migration/backfill or duplicate-resolution workflow.
5. Add preconditions so the migration halts if violating rows remain.
6. Create the unique constraint once data meets requirements.
7. Test the full upgrade path on a DB with representative history and data.
8. Measure duration, locks, and traffic impact prior to production.

Different outcomes do not necessarily stem from Liquibase or CI. They can reflect real data and DBMS semantics. Clean up data per business rules before creating constraints.

## 17. Checklist for Preventing Environment Divergence

- [ ] Developer, CI, and production deploy the exact same identified commit/artifact.
- [ ] Artifacts carry checksums/digests and are not rebuilt outside the promotion pipeline.
- [ ] Java, Spring Boot, Liquibase core/CLI, extensions, and JDBC drivers are pinned and recorded.
- [ ] Dependency graph has no version conflicts or extensions missing from runtime classpath.
- [ ] Master changelog, includes, and SQL resources exist inside the final artifact.
- [ ] Active profiles and effective Liquibase config are recorded with secrets masked.
- [ ] Contexts, label filters, DBMS filters, and parameters are reviewed per environment.
- [ ] JDBC URL points to the right database/catalog; default schema and metadata schema are right.
- [ ] DBMS engine/version, collation, timezone, SQL mode, and session settings are documented.
- [ ] Migration principal holds required privileges; runtime principal is not reused for migrations.
- [ ] Both blank databases and history databases are tested.
- [ ] Test datasets include duplicates/`NULL`s/edge cases matching preconditions and constraints.
- [ ] `validate`, `status --verbose`, and `update-sql` run with exact target configurations.
- [ ] `DATABASECHANGELOG`, checksums, execution types, locks, and actual schemas are reconciled.
- [ ] Only one migration process is allowed to run against a target per deployment wave.
- [ ] Rollback/forward-fix plans and partial-DDL handling procedures exist.
- [ ] Post-migration smoke tests and secret-free logs suffice for full release traceability.

**Conclusion:** differences across developer machines, CI, and production typically originate in source/artifacts, toolchains, effective configurations, DBMS/drivers, data, Liquibase history, privileges, or execution order. Build a fingerprint for each migration run, compare layer by layer, reproduce with the exact artifact and representative DBMS, and inspect changeset sets, SQL previews, history, and physical objects. When CI tests both blank and history-bearing databases, production receives the exact reviewed artifact, and a single runner executes migrations by procedure, DATABASE_SCHEMA_MIGRATION_LIQUIBASE yields consistent and easily debuggable results across environments.

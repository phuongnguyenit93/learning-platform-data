# Navigating Liquibase Documentation by Version, DBMS, and License

In the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, the goal is to master managing schema and data changes with Liquibase through changelogs, changesets, preconditions, checksums, and deployment history; while practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. To apply that knowledge accurately, you must read documentation according to the three conditions of the system in operation: **Liquibase version**, **database management system (DBMS)**, and **license tier/entitled features**.

A guide page may describe valid syntax for a newer version that no longer matches what you are running; a change type may be supported on PostgreSQL yet generate different SQL on Oracle; a feature may appear in product documentation yet require a commercial tier. Therefore, before copying configuration or migrations from documentation, clearly establish all three conditions.

## 1. Three Axes to Establish Before Reading Documentation

| Axis | What to identify | Impact on migrations |
|---|---|---|
| Liquibase version | CLI version, `liquibase-core` library, and actually loaded extensions | Determines syntax, command flags, checksum behavior, change types, and compatibility |
| DBMS | Database product and server version, e.g. PostgreSQL, Oracle, MySQL, or SQL Server | Determines data types, SQL syntax, transactional DDL support, locking behavior, and limits of each change type |
| License | Distribution, subscription tier, and feature entitlement in the runtime environment | Determines which commercial features, policies, reports, or governance mechanisms may be used validly |

These three axes are independent of one another. Having a DBMS recognized by Liquibase does not mean every feature targeting that DBMS is included in the current license tier. Likewise, having entitlement to a feature does not guarantee its syntax exists in an older deployed Liquibase version.

## 2. Identifying the Actual Liquibase Version

Do not infer the version from an open documentation page, from the Spring Boot version, or from a project module name. Inspect the exact component running in each place.

For the CLI, run:

```bash
liquibase --version
```

For a Maven project, inspect the dependency tree to see the final resolved `liquibase-core` version:

```bash
mvn dependency:tree -Dincludes=org.liquibase
```

For Gradle, check the dependency selected on the runtime classpath:

```bash
./gradlew dependencyInsight --dependency liquibase-core --configuration runtimeClasspath
```

If a Spring Boot application runs Liquibase at startup, the library version on the runtime classpath is what counts. If CI/CD runs the Liquibase CLI inside a container or a separate deployment step, verify that CLI's version as well. Two execution paths can accidentally use two different versions, causing `validate`, checksums, or generated SQL to differ.

Beyond the core version, record active extensions, Java version, JDBC driver, and DBMS version. Extensions have their own release lifecycles; never assume the latest extension is compatible with every `liquibase-core` version. Check extension compatibility guides and pin dependency versions in build configuration so development, testing, and deployment environments use the exact same verified stack.

## 3. Selecting the Right Documentation Set by Version

Liquibase documentation usually contains several content types, each answering a different question:

- **Concepts** explain models such as changelogs, changesets, checksums, preconditions, contexts, labels, and history tables.
- **Reference** documents change type syntax, changelog attributes, CLI parameters, configuration settings, and exact behavior.
- **How-to/tutorial** provides procedures for completing a task; examples should be re-verified against your project's version and DBMS.
- **Release notes and upgrade/migration guides** list changes between versions, new features, removed behaviors, changed defaults, and upgrade notes.
- **Compatibility/support information** specifies which combinations of Liquibase, Java, drivers, and DBMSs are supported.

Prefer documentation tied to the exact version in use. If the default landing page shows the latest version's docs, switch to the matching version or release docs before applying syntax. When older-version docs are unavailable, use newer docs to grasp concepts, then verify every parameter, change type, and behavior via release notes, your running version's reference docs, and testing on an equivalent environment.

When upgrading Liquibase, read release notes across every intermediate version span from the current version to the target version. Pay attention to changes affecting:

1. Changelog syntax and parsing for YAML, XML, JSON, or formatted SQL.
2. CLI flags, command names, defaults, and configuration loading.
3. Change types, data type mapping, and SQL generated per DBMS.
4. Checksums and how Liquibase identifies already-executed changesets.
5. Extensions, JDBC drivers, Java runtime, and Spring Boot integration.
6. Rollback rules, preconditions, and error handling during schema updates.

A changeset that has already run in a shared environment should be treated as immutable deployment history. If structure needs to change, create a new changeset instead of editing the old changeset's content. Changing content can cause the checksum to no longer match the value stored in `DATABASECHANGELOG`. Handle checksums only per the instructions for your exact version and after understanding the root cause; never use checksum clearing or refreshing to mask edits to migration history.

## 4. Reading Documentation by Target DBMS

Liquibase provides a unified changelog model, yet final outcomes still depend on the target DBMS's capabilities and syntax. For every change, distinguish:

- **DBMS-independent change types**: describe intent such as creating a table, adding a column, or creating an index. Liquibase translates that intent into SQL appropriate for the connected DBMS, within what the change type supports.
- **DBMS-specific SQL**: used when proprietary syntax or features are needed, such as a specialized index type, data type, stored procedure, or server-specific administrative operation.
- **Behavioral differences**: the same operation can differ in transactions, locking, naming rules, case sensitivity, identity/sequence values, or rollback capability.

Before picking a change type, look up support for your exact DBMS and server version. Do not check only the generic DBMS name: a feature may require a minimum server version or have driver-specific limitations. For complex operations, inspect generated SQL and cross-check it with the DBMS's own documentation.

### 4.1. Using `dbms` to Scope a Changeset

The `dbms` attribute restricts a changeset to apply only to the specified DBMS. The following example illustrates an audit table created only on PostgreSQL:

```yaml
databaseChangeLog:
  - changeSet:
      id: 2026-01-create-audit-event
      author: platform-team
      dbms: postgresql
      preConditions:
        - onFail: HALT
        - not:
            - tableExists:
                tableName: audit_event
      changes:
        - createTable:
            tableName: audit_event
            columns:
              - column:
                  name: id
                  type: BIGINT
                  autoIncrement: true
                  constraints:
                    primaryKey: true
              - column:
                  name: event_type
                  type: VARCHAR(100)
                  constraints:
                    nullable: false
```

`dbms` defines the database management systems on which the changeset is permitted to run. The `tableExists` precondition in the example acts as an additional guard: if the table already exists outside Liquibase history, the changeset halts so an operator can investigate rather than proceeding in an ambiguous state. In a real project, verify the DBMS identifier recognized by Liquibase and the YAML syntax for your exact version.

If multiple DBMSs need the same business outcome with different SQL, create separate changesets, each with its corresponding `dbms`. Every changeset needs a unique `id` within the changelog. Whenever an operation works uniformly, prefer standard change types to reduce the number of branches to maintain. Switch to DBMS-specific SQL only when DBMS differences genuinely require it.

### 4.2. Distinguishing `dbms`, Preconditions, Contexts, and Labels

These mechanisms answer different questions:

| Mechanism | Question answered | Usage example |
|---|---|---|
| `dbms` | Which DBMS is this changeset intended for? | Running custom SQL only on PostgreSQL |
| Precondition | Does the database state allow this change to run? | Checking tables, columns, DBMS, or query results before execution |
| Context | Which contextual group of changesets does this deployment select? | Sample data used only in test environments |
| Label | Which set of changes is selected by release label or purpose? | Selecting a group of migrations by product version |

Contexts and labels are deployment filters; they neither replace DBMS identification nor grant licensed feature entitlements. Preconditions are runtime state checks and should not substitute for clean changelog design or be used to skip past a failing migration.

### 4.3. Inspecting Generated SQL and Rollback Capability

Before deploying, use `validate` to check changelog structure and `update-sql` to inspect the SQL Liquibase plans to execute. For example:

```bash
liquibase validate \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  --url="${JDBC_URL}"

liquibase update-sql \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  --url="${JDBC_URL}"
```

`update-sql` helps review generated statements before applying them, yet does not replace testing on the exact target DBMS and server version. Check data types, constraints, indexes, dependency order, locks, and impact on existing data. For custom SQL, verify statements directly using the DBMS's native tools or test environment.

Read rollback documentation for each change type and each DBMS. Not every change can be safely reversed automatically; deleting data, altering storage spaces, or custom SQL may require an explicit rollback. Nor does a syntactically valid rollback guarantee restoring lost data. Test both the forward deployment and recovery path on simulated data close to production.

## 5. Checking Feature Entitlements by License

Product documentation may describe both community/open-source features and commercial-tier features. Tier names, feature scopes, and licensing models can change across release dates; therefore, compare current license/pricing pages or entitlement documentation against your organization's contract and setup.

When a guide mentions a licensed feature, verify the following:

1. Which distribution or tier includes the feature; does it require a license key, account, or extra service?
2. Does the organization's current tier entitle using that feature across development, test, and production environments?
3. Does the running Liquibase version support that feature, and which extensions or extra components must be installed?
4. Does the licensing mechanism apply to the CLI, embedded library, container, or pipeline being deployed?
5. Are there operational limits, support conditions, or security requirements to follow?

Do not infer usage rights merely because a command appears in documentation, a package is downloadable, or a feature shows up in a UI. Conversely, do not assume every advanced feature is locked down: check official licensing terms for the exact product version and tier.

A license governs feature usage entitlement; the DBMS governs technical compatibility. For example, a change type may technically support PostgreSQL while an accompanying governance feature still requires commercial entitlement. Verify these two questions independently. Never place license keys or deployment secrets inside changelogs, repositories, CI/CD logs, or shared docs; use a secret store and organization-approved configuration mechanisms.

## 6. Lookup and Verification Workflow Before Writing a Migration

Follow this workflow for every schema or data change:

1. **Capture the baseline**: record versions of Liquibase CLI/core, extensions, Java, drivers, DBMS, and database server in each environment.
2. **Select matching-version docs**: open concepts/reference for the corresponding release; read release notes if an example or flag comes from another version.
3. **Verify DBMS support**: confirm the change type, data types, preconditions, and SQL syntax are supported on the target DBMS.
4. **Verify entitlements**: cross-check documented features against the distribution and license your organization uses.
5. **Design the changelog**: use small changesets with stable `id`, clear `author`, appropriate preconditions, and intentional `dbms`/context/label scoping.
6. **Pre-run review**: run `validate`, inspect `update-sql`, and check `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK` when investigating history or lock state.
7. **Test deployment and recovery**: run on a test database matching the target type and version; verify data, checksums, rollback, and re-runnability.
8. **Synchronize environments**: pin tool versions in builds or containers; keep connection settings and secrets outside changelogs; document intentional differences across dev, test, staging, and production.

A short compatibility matrix in the repository helps the whole team check consistently:

| Component | Value to record | Where to verify |
|---|---|---|
| Liquibase CLI and core | Exact version | `liquibase --version`, dependency tree, or runtime classpath |
| Extension | Artifact name and version | Build configuration and extension compatibility docs |
| DBMS | Product and server version | Environment configuration and database server metadata |
| Driver | JDBC artifact and version | Resolved dependencies in application/pipeline |
| License | Tier and feature entitlements | Entitlement records and official license documentation |
| Integration | How Liquibase is invoked | Spring Boot runtime, CLI, container, or pipeline |

## 7. Applying in Spring Boot and CI/CD

With Spring Boot, verify the `liquibase-core` version the application actually loads and the changelog configured at startup. Never assume the Liquibase version based solely on the Spring Boot version; project dependency management may override the default version. When both the application and pipeline manage the database, standardize the version, changelog, and execution order so two deployment mechanisms do not compete.

In CI/CD, pin the CLI version or container image instead of using a mutable tag that shifts over time. The pipeline should include validating the changelog, generating planned SQL for review, and deploying to a test environment using the same DBMS type as production. Promote changes to the next environment only after verifying results, changeset history, and the rollback plan. If using licensed features, verify entitlements for the exact runner or execution environment and inject secrets via a secret manager.

Across environments, connection URLs, credentials, default schemas, and database privileges can differ. Place these values in environment configuration or a secret store; keep reviewable changelog content in version control. The `DATABASECHANGELOG` table helps reconcile executed changesets, while `DATABASECHANGELOGLOCK` helps detect lock state when a process is updating. When investigating discrepancies, compare execution history, Liquibase version, and DBMS before deciding to re-run or patch a migration.

## 8. Common Mistakes

- **Using the "latest" page for an older runtime**: flags or change types may not exist yet or may have changed behavior. Switch to the exact release documentation and read release notes.
- **Checking only the DBMS while ignoring server version**: a syntax or capability may exist only in certain server versions. Check compatibility/support matrices and test on an equivalent server.
- **Assuming generated SQL is identical across DBMSs**: the same change type can produce different data types or statements. Review `update-sql` and test on the target DBMS.
- **Confusing context/label with license permissions**: changeset filters do not grant entitlements. Verify licensing independently.
- **Editing an already-deployed changeset for a "quick fix"**: checksums can diverge across environments and history becomes non-reproducible. Add a new changeset, and handle checksums per official guidance only with valid justification.
- **Believing every change type rolls back automatically**: reversibility depends on change type and DBMS. Read rollback references and rehearse recovery.
- **Letting CLI and application use different versions**: validation and deployment results can diverge. Pin versions and inspect actual dependencies in both execution paths.

## 9. Quick Reference Checklist

Before submitting a Liquibase change for review, self-check:

- [ ] Active CLI, `liquibase-core`, and extension versions are identified.
- [ ] Matching-version docs/reference and relevant release notes have been consulted.
- [ ] Target environment DBMS and server version are identified.
- [ ] Change types, SQL syntax, preconditions, and rollback are verified on that DBMS.
- [ ] Whether the feature requires a commercial tier or entitlement has been checked.
- [ ] Already-deployed changesets remain immutable; new adjustments are added via new changesets.
- [ ] `validate`, SQL preview, and testing on an equivalent environment have passed.
- [ ] Versions and deployment configurations across Spring Boot, CLI, and CI/CD are aligned.
- [ ] Credentials and license keys are managed via a secret store, not inside changelogs or the repository.

Whenever unsure whether an example applies, write down your Liquibase version, DBMS/server version, license tier, and execution path, then verify each condition in official documentation. This approach helps teams deliver reviewable, reproducible migrations, reduce drift between environments, and maintain clear schema and data history throughout the deployment lifecycle.

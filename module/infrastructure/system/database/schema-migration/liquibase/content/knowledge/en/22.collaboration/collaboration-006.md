# Packaging Changelogs with Release Artifacts

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, we learn how to manage schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practice verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. In the **Collaboration** chapter, packaging changelogs alongside release versions ensures development, QA, and operations deploy **the exact migration definition set that was reviewed and verified**, rather than accidentally running a different file from what was built or approved.

A release consists of more than application code. It also depends on the root changelog, included changelogs, referenced SQL/CSV files, required extensions, and runtime configuration so Liquibase interprets what needs to run accurately. If a file is missing, the wrong changelog version is used, or a file is edited after previewing, deployment behavior can diverge from test results.

The guiding principle throughout is: **package all migration dependencies into a versioned artifact, keep the artifact immutable after release, and use that exact artifact from testing through deployment across every environment**.

## 1. Why Changelogs Must Ship with Release Versions

Suppose application version 2.4.0 requires adding column `orders.delivery_status`. The pull request is reviewed, the pipeline tests the changelog, and an SQL preview is generated. Yet during production deployment, an operator pulls the latest changelog file from the `main` branch instead of the file inside artifact 2.4.0.

Several failure modes can happen:

- Production runs a newer changeset that was never tested in this release.
- The changelog references an `sqlFile` missing from the deployment directory.
- The SQL preview came from commit A, while `update` ran from commit B.
- A CSV file was modified after testing, causing seeded data to differ from expectations.
- The Liquibase version or extensions differ from what the pipeline used.
- The changelog path shifted, causing Liquibase to recognize changesets differently from recorded history.
- One environment runs migrations from resources inside a JAR while another reads loose files from a workspace.

Tying changelogs to releases establishes **which application code requires which schema**, **which artifact was tested**, and **which exact migration set updated the database**.

### 1.1. Three Things to Link in Every Release

| Component | Question to answer | Evidence |
|---|---|---|
| Application artifact | Which binary will run? | Version, commit, digest of JAR/container image |
| Migration artifact | Which root changelog and full resource set will be used? | Version, commit, digest, content manifest |
| Deployment configuration | On which DBMS/environment and with which filters does the artifact run? | DBMS/version, root path, context/label, redacted properties |

Some projects package changelogs inside the Spring Boot JAR; others build a separate migration bundle or container. Both can work well. What matters is that **version linkage and provenance are explicit**, never letting deployments pull the "latest changelog" from a shared directory.

### 1.2. Artifacts Are Immutable After Release

Once an artifact is tested and approved, never edit its internal contents directly to patch a deployment issue. If a changelog or SQL file must change:

1. Create a new commit or patch.
2. Build a new artifact.
3. Re-run validation and tests.
4. Assign a new version/digest.
5. Release through the approval process.

Do not reuse a mutable `latest` tag or a changing download URL to represent tested migrations. A version number alone is insufficient if your repository permits overwriting an existing version; record the artifact's digest or checksum to verify immutability.

## 2. A Changelog Is a Resource Bundle, Not Just One YAML File

A root changelog can reference many resource types. Example project structure:

~~~text
db/
  changelog/
    db.changelog-master.yaml
    schema/
      001-create-customers.yaml
      002-create-orders.yaml
      003-add-order-constraints.yaml
    data/
      010-seed-reference-data.yaml
      reference/
        order-status.csv
    sql/
      create-order-report-view.sql
      create-orders-trigger.sql
      rollback-orders-trigger.sql
    functions/
      normalize-order-code.sql
~~~

Root changelog:

~~~yaml
databaseChangeLog:
  - include:
      file: db/changelog/schema/001-create-customers.yaml
  - include:
      file: db/changelog/schema/002-create-orders.yaml
  - include:
      file: db/changelog/schema/003-add-order-constraints.yaml
  - include:
      file: db/changelog/data/010-seed-reference-data.yaml
  - include:
      file: db/changelog/objects/020-create-report-view.yaml
~~~

This example only illustrates partitioning. Actual paths must match your real layout and how Liquibase resolves resources. Child changelogs can include additional files; therefore, package **the entire dependency tree**, not just the root file.

Resources that typically belong in the artifact:

- The root changelog and all selected `include`/`includeAll` files.
- SQL files referenced via `sqlFile`.
- CSV or data files used by `loadData`/`loadUpdateData`.
- Necessary properties or configuration files, provided they are non-sensitive and release-managed.
- Liquibase extensions, JDBC drivers, or libraries needed to execute specialized change types.
- Rollback scripts, snapshots, or recovery docs if release procedures require packaging them.
- Release metadata linking the artifact to commit, version, and digest.

**A parseable YAML file does not prove the artifact is complete.** Only when every referenced resource exists at the expected location inside the artifact and can be loaded by Liquibase is the migration package ready for testing.

## 3. Choosing a Packaging Model

Two common models exist.

### 3.1. Packaging Changelogs Inside the Application Artifact

With Spring Boot, changelogs usually sit on the classpath, for example:

~~~text
src/main/resources/
  db/
    changelog/
      db.changelog-master.yaml
      schema/
        001-create-customers.yaml
      sql/
        create-order-report-view.sql
      data/
        order-status.csv
~~~

Configuration:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
~~~

During build, resources in `src/main/resources` are packaged into the JAR per build settings. Spring Boot/Liquibase reads the changelog from the classpath inside the artifact.

Advantages:

- Application code and changelogs ship under the same version.
- Reduces the risk of picking up the wrong changelog from a workspace or external folder.
- A single artifact can be tested and promoted across environments.
- Easy to trace a changelog back to the commit that built the JAR.

Drawbacks:

- The application artifact may have to be rebuilt just to ship a standalone database change.
- If the migration job needs higher privileges than runtime, do not automatically grant DDL permissions to every application instance.
- Schema deployment and application rollout may still require separate sequencing.

### 3.2. Packaging as a Separate Migration Artifact

Some systems build a dedicated bundle or container for running Liquibase:

~~~text
release/
  migration/
    db/
      changelog/
        db.changelog-master.yaml
        schema/
        data/
        sql/
    liquibase.properties.template
    release-manifest.yaml
~~~

The migration artifact carries its own version but must be explicitly linked to the application release it serves. CI/CD pulls the approved artifact, runs `validate`/`status`/`update-sql`, and then runs `update` using that exact artifact.

Advantages:

- Separates migration privileges from runtime privileges.
- Allows deploying schema changes before or after the application according to rollout strategy.
- Easy to pin Liquibase versions, JDBC drivers, and extensions in a dedicated execution environment.
- Enables running migrations via a single controlled job instead of multiple app instances racing on startup.

Drawbacks:

- Must manage compatibility between application versions and migration versions.
- Must verify resource paths are packaged properly.
- Introduces an extra artifact and release workflow to track.
- Must prevent the migration bundle from drifting from the application release or being replaced uncontrollably.

### 3.3. Choosing Based on Operations

| Criterion | Inside application JAR/image | Separate migration bundle |
|---|---|---|
| Version linkage | Directly tied to application release | Via manifest/release metadata |
| DDL privileges | Must separate config/roles if runtime includes Liquibase | Easy to use a dedicated migration role |
| Multi-instance rollout | Requires startup/lock coordination | A single migration job can run prior to rollout |
| Independent DB release | Less flexible if app rebuild is required | More flexible |
| Traceability | One artifact holds both app and changelog | Must store linkage between the two artifacts |
| Primary risk | Runtime unintentionally runs migrations | Migration artifact drifts from app version |

No single model fits every system. Choose based on privilege boundaries, schema change frequency, rollout requirements, rollback needs, and CI/CD architecture.

## 4. Packaging Included Files at Correct Paths

Liquibase must locate included files from the root changelog. Example:

~~~yaml
databaseChangeLog:
  - include:
      file: schema/001-create-customers.yaml
  - include:
      file: schema/002-create-orders.yaml
~~~

If the root changelog is at `db/changelog/db.changelog-master.yaml`, the relative paths above must resolve according to Liquibase's resource accessor and configuration. Never arbitrarily change directory layouts after deployment.

When packaging, check:

- Are child files present inside the JAR/bundle?
- Do paths and upper/lower casing match?
- Does running on Linux behave differently from Windows due to case sensitivity?
- Did resource filtering or packaging rules exclude any files?
- Do nested includes locate downstream files?
- Is the root changelog reading from the packaged artifact or loose files on the filesystem?

### 4.1. include and includeAll

`include` declares specific files, making it easy to review dependency ordering and know the exact resource set to release.

`includeAll` loads changelogs from a directory using Liquibase sorting rules. It is convenient for projects with strict file-naming conventions, yet can create surprises if:

- A temporary or fixture file gets added to the same folder.
- A newly added file sorts in a way that alters execution order.
- A built artifact contains leftover files absent from the current source branch.
- The folder is packaged incompletely or includes out-of-scope files.

For production migrations, restrict `includeAll` folders to tightly controlled areas, inspect the post-build file list, and never mix test/demo changelogs into the same folder.

### 4.2. Preserving Order and Historical Identity

Liquibase identifies changesets by `id`, `author`, and the changelog's logical path. When relocating files or changing include structure, evaluate `logicalFilePath` support in your Liquibase version to keep historical identities intact.

Do not alter artifact file paths between environments. If dev uses `db/changelog/schema/001.yaml` while production uses a copy at `migrations/001.yaml`, Liquibase may see different filenames and treat the changeset as a brand-new entry.

## 5. Packaging sqlFile, CSV, and Data Resources

A changelog can parse cleanly yet still fail at `update` because referenced SQL/CSV files were left out of the artifact.

### 5.1. sqlFile

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: release-020-create-report-view
      author: database-team
      dbms: postgresql
      changes:
        - sqlFile:
            path: sql/create-order-report-view.sql
            relativeToChangelogFile: true
            encoding: UTF-8
            splitStatements: false
~~~

With `relativeToChangelogFile: true`, the path resolves relative to the changelog declaring the change per Liquibase rules. Verify the actual resource sits at the right location after packaging.

Review checklist:

- SQL content matches the target commit and DBMS.
- Encoding and line endings are appropriate.
- `splitStatements`/`endDelimiter` suit functions/procedures or multi-statement scripts.
- SQL contains no credentials, tokens, or real production data.
- Related rollback files are also present if referenced.
- Do not modify SQL files after the artifact is approved.

### 5.2. loadData and CSV

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: release-021-load-reference-data
      author: database-team
      changes:
        - loadData:
            schemaName: app
            tableName: order_status
            file: data/order-status.csv
            relativeToChangelogFile: true
            encoding: UTF-8
            separator: ","
~~~

CSVs are part of the dependency set. Missing files, wrong encoding, mismatched headers, or post-build edits can make migration results diverge from tests.

Only include valid reference data in production artifacts. Test fixtures require separate test root changelogs and test artifacts, or should be created during test setup. Never bundle production data exports into a migration bundle without proper data sanitization and approval.

### 5.3. Indirectly Referenced Resources

An included file can reference another SQL file; an SQL file can invoke functions or objects created by another changeset. Your resource manifest should reflect full transitive dependencies, not merely files directly under root.

If the project uses extensions or custom change types, those extensions are also runtime dependencies. Running the same changelog with a different extension set can produce different behavior.

## 6. Changelog Properties and Environment Configuration

Artifacts should contain **stable migration definitions**, while environment-specific values are injected via appropriate runtime configuration.

Example changelog using properties:

~~~yaml
databaseChangeLog:
  - property:
      name: appSchema
      value: app

  - changeSet:
      id: release-030-create-audit
      author: database-team
      changes:
        - createTable:
            schemaName: \${appSchema}
            tableName: audit_event
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
~~~

If an environment needs a different schema, identify the override source and verify the final resolved value. Never package a properties file containing production passwords or URLs inside the artifact.

### 6.1. Separating Artifact Content from Deployment Configuration

| Item | Where should it be managed? |
|---|---|
| Root changelog, changesets, SQL, CSV | Source control and migration/application artifact |
| Liquibase version, extensions, drivers | Version-pinned dependency/build/runtime image |
| Environment-specific database URL | Environment configuration/secrets |
| Username/password | Secret manager or equivalent secure store |
| Context/label | Reviewed deployment configuration |
| Properties like schema name or feature parameters | Non-sensitive runtime config recorded per release |
| Logs and SQL previews | Access-controlled artifact/log store with retention |

An identical artifact can be deployed across dev/staging/production while connection configs differ. That helps guarantee **the exact same migration definition is tested and released**, though you must still verify rendered SQL after property substitution in each environment.

### 6.2. Never Embed Secrets in Changelogs

Never write passwords, access tokens, private keys, or credentials directly into committed YAML, XML, SQL, CSV, or properties files. Secrets can persist in Git history, JARs, container images, logs, SQL previews, and backups.

Use a secret manager or protected environment variables to supply connection details at runtime. Redact URLs and configs when generating release manifests or CI reports.

## 7. Keeping Changesets and Checksums Consistent Across Artifacts

Once a changeset is deployed, `DATABASECHANGELOG` stores its identifier and checksum. If a newer artifact contains edited changeset content, Liquibase may raise a checksum mismatch or treat it as a different identity if `id`/author/path changed.

Therefore:

- Keep released changesets immutable.
- Add new changesets for subsequent changes.
- Package the exact SQL/CSV files that were tested.
- Never modify external files after building the artifact.
- Never copy `MD5SUM` values or `DATABASECHANGELOG` tables between environments.
- Never use `clear-checksums` to legitimize an artifact altered outside the process.
- With `runOnChange`, explicitly define which objects may be replaced and how reruns behave.

### 7.1. Why update-sql and update Must Use the Exact Same Artifact

Suppose `update-sql` was generated from `migration-2.4.0`, yet `update` ran against the latest workspace folder. The two commands no longer describe the same content. Reviewers approved SQL for one changeset bundle while production executed another.

Rules:

1. Fetch or select the artifact by version/digest.
2. Run `validate` against that artifact.
3. Run `status` and `update-sql` using the same root, artifact, and filters.
4. Store the SQL preview alongside release metadata per security policy.
5. Run `update` using the exact approved artifact and configuration.
6. Verify `DATABASECHANGELOG` and postconditions.

Never pull fresh changelogs from Git after the preview step unless proven identical in commit and content.

### 7.2. Format or Path Conversions Require Review

Converting YAML to XML, moving files to a different folder, setting `logicalFilePath`, or changing include mechanisms can affect identifiers, parsers, and checksums. Test against a database with existing history before including such changes in a release.

## 8. Pinning Liquibase Versions and Execution Dependencies

A release must specify the Liquibase version, JDBC driver, extensions, and runtime supporting the changelog.

Illustrative dependency manifest:

~~~text
Migration runtime:
  Liquibase: <pinned-version>
  Java runtime: <pinned-version>
  JDBC driver: <pinned-version>
  Liquibase extensions: <explicit list and versions>
  Target DBMS: PostgreSQL <supported version range>
~~~

Never use an unpinned `latest` tag in production. If the CLI and Spring Boot JAR use two different Liquibase versions, they may parse changelogs or compute checksums differently.

Controls:

- Pin the Liquibase version in build/dependency management.
- Pin a DBMS-compatible JDBC driver.
- Declare extensions and explicit versions if used.
- Record actual versions in the release manifest.
- Run tests using the same runtime as deployment environments.
- Upgrade Liquibase as a separately tested change.
- Do not upgrade Liquibase simultaneously with a major changelog refactor where error causes are hard to isolate.

### 8.1. CLI and Spring Boot Must Share the Same Dependency Model

If the pipeline uses the Liquibase CLI while the app uses Spring Boot integration, verify Liquibase versions and extensions match. Passing `validate` on the CLI does not prove the Spring Boot JAR loads resources or evaluates changelogs identically.

You can standardize on a single migration runner (CLI/container or dedicated job) to eliminate runtime differences, disabling runtime auto-migration in the app if architecture dictates. If Spring Boot runs Liquibase directly, test startup straight from the built JAR/image.

## 9. Packaging Inside a Spring Boot JAR

When changelogs reside in `src/main/resources`, the built artifact includes those files in the JAR. Common configuration:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
~~~

Included files, SQL scripts, and CSVs must also be packaged onto a resource path accessible to Liquibase.

Example resource tree:

~~~text
src/main/resources/
  db/
    changelog/
      db.changelog-master.yaml
      schema/
        001-create-customers.yaml
      sql/
        create-order-report-view.sql
      data/
        order-status.csv
~~~

### 9.1. Inspecting JAR Contents Post-Build

Do not inspect only the source directory. Check that the built artifact contains:

- `db/changelog/db.changelog-master.yaml`
- All included YAML/XML/JSON/SQL files.
- CSVs referenced by `loadData`.
- Non-sensitive properties files if truly required.
- Resources with exact case and paths.

Use a JAR listing tool or automated artifact checks. Example inspection command:

~~~bash
jar tf application.jar
~~~

This command only illustrates listing JAR contents; it does not replace actual Liquibase testing. In Spring Boot executable JARs, application resources typically sit under `BOOT-INF/classes/`; check exact placement for your packaging format.

### 9.2. Testing the Classpath from the Artifact Itself

An integration test should run Liquibase using resources from the built JAR, not solely from `src/main/resources`. This catches:

- Included files dropped from the artifact.
- Paths that work on the filesystem but fail inside the classpath.
- Unpackaged SQL/CSV files.
- Case-sensitive path errors on Linux.
- Runtime Liquibase differences between the JAR and the CLI used for previewing.

Never use a temporary changelog file in a workspace as proof for a released artifact.

## 10. Packaging a Dedicated Migration Bundle

If migrations execute via a separate job, a bundle can look like:

~~~text
migration-bundle-2.4.0/
  changelog/
    db.changelog-master.yaml
    schema/
    data/
    sql/
  runtime/
    liquibase-version.txt
    extension-manifest.txt
  release-manifest.yaml
~~~

These directories are illustrative. Bundles can be packaged as ZIP archives, container images, or artifact repository packages per organizational standards.

Requirements:

- Explicitly identified root changelog.
- All resource dependencies present.
- Pinned runtime and extensions.
- No secrets or production data inside.
- Version/digest linked to the application release.
- Integrity checks and download access controls.
- Bundle cannot be overwritten after approval.
- Old artifacts remain retrievable when needed for investigation or rollback.

If the bundle uses a container image, deployments should reference an immutable image digest or immutable version tag rather than a movable tag. For ZIP/JAR artifacts, store checksums/digests and metadata in an artifact repository.

## 11. Release Manifest: Recording Which Changelogs Belong to Which Release

A manifest helps operators and auditors pinpoint the exact migration bundle. Example:

~~~yaml
release:
  applicationVersion: "2.4.0"
  applicationCommit: "abc1234"
  applicationArtifact: "orders-service:2.4.0"
  migrationVersion: "2.4.0"
  migrationArtifact: "orders-migration:2.4.0"
  migrationDigest: "sha256:<artifact-digest>"
  liquibaseVersion: "<pinned-version>"
  rootChangelog: "db/changelog/db.changelog-master.yaml"
  dbms:
    product: "PostgreSQL"
    testedVersions:
      - "<supported-version>"
  filters:
    contexts: "prod"
    labels: ""
~~~

The values above are illustrative placeholders, not real versions or digests. Production manifests must never contain passwords, tokens, private keys, or JDBC URLs with embedded credentials.

Other useful fields may include:

- Changelog source commit.
- Resource list or resource digest manifest.
- Java/JDBC driver/extension versions.
- Build ID, build timestamp, and pipeline source.
- Migration job ID and deployment ID.
- Tested environments and test outcomes.
- Approver, change ticket, and link to redacted SQL preview.
- Rollback tag or recovery artifact if required by policy.

### 11.1. Manifests Do Not Replace Signatures or Access Controls

A YAML manifest can be edited like any file. For systems requiring provenance guarantees, use a controlled artifact repository, digital signatures, or organizational provenance attestation. Digest verification only proves contents match a known digest; you must protect the source issuing that digest.

## 12. Release Pipeline from Build to Production

An implementable release workflow:

~~~text
Commit + review
      |
      v
Build application / migration artifact
      |
      v
Check root changelog and resource dependencies
      |
      v
Generate version + digest + release manifest
      |
      v
Fresh-install and upgrade-path tests
      |
      v
Validate / status / update-sql using that artifact
      |
      v
Review SQL + approval
      |
      v
Deploy to staging using the same artifact
      |
      v
Verify schema, data, application
      |
      v
Promote the same artifact to production
      |
      v
Update + post-check + store release history
~~~

**Promoting an artifact** means reusing the exact tested artifact rather than rebuilding from another source or pulling the latest changelog per environment. Connection configurations and secrets can vary by environment; migration artifact contents must remain unchanged.

### 12.1. Why Not Rebuild for Production?

Rebuilding—even from the same Git tag—can yield different output due to unpinned dependencies, resource filtering, timestamps, build environment variables, or pipeline changes. Its digest and contents may no longer match the artifact tested on staging.

Best practice is build once, verify the artifact, publish to an immutable repository, and promote the same digest across environments. If a rebuild is unavoidable, treat it as a brand-new artifact and re-run required quality gates.

### 12.2. SQL Preview and Update Must Use Identical Configuration

The same artifact with different contexts, labels, DBMS targets, or properties can produce a different set of changesets/SQL. Therefore, record non-sensitive configuration used for previews and updates. Verify root changelog, version, filters, and property values before execution.

Do not log secrets in manifests or logs to prove configuration; reference redacted secret identifiers/versions instead.

## 13. Fresh-Install and Upgrade-Path Tests Must Run on the Packaged Artifact

Two primary test paths exist:

### Fresh install

1. Provision a clean test database.
2. Point to the root changelog inside the built artifact.
3. Run `validate`/`status`/`update-sql`/`update`.
4. Verify tables, columns, constraints, indexes, sequences, views, functions, and reference data.
5. Run `update` a second time to verify no unexpected changes execute.
6. Run application smoke tests using the corresponding app artifact.

### Upgrade path

1. Create a database from the previous release artifact or representative snapshot.
2. Record initial `DATABASECHANGELOG` history.
3. Execute the new migration artifact.
4. Inspect pending changesets, SQL preview, and checksums.
5. Verify legacy data is preserved/transformed accurately.
6. Run the new application and verify compatibility.
7. Test rollback/forward-fix on a copy if required by scope.

Both paths must use **the exact artifact slated for release**. Testing from the source folder and deploying a different JAR/bundle fails to catch packaging defects.

## 14. CI/CD: Verifying Artifacts and Dependencies Before Update

Pipeline gates should cover:

| Stage | Verification |
|---|---|
| Source review | Were old changesets edited? Are new resources unincluded? |
| Build | Artifact contains root changelog and every dependency file |
| Dependency | Liquibase, JDBC driver, and extensions are pinned |
| Integrity | Digest/manifest generated and stored |
| Static validation | No secrets, test fixtures, or unauthorized data files |
| Fresh test | Clean database builds successfully from artifact |
| Upgrade test | Existing database upgrades cleanly with artifact |
| Preview | `validate`/`status`/`update-sql` run with exact runtime/config |
| Staging | Promote same artifact/digest; check postconditions |
| Production | Approved target DB, `update`, and post-deploy verification |
| Audit | Archive version, digest, commit, exit code, and deployment evidence |

### 14.1. Automated Resource Dependency Verification

A pipeline can:

- Parse the root changelog and collect includes.
- Follow nested includes and `includeAll`.
- Collect `sqlFile`, `loadData`, and related resource paths.
- Verify each path exists inside the artifact.
- Compare resource digests in the build manifest.
- Reject the artifact if any dependency is missing.
- Verify the production root does not include fixture/test paths.
- Run a Liquibase smoke test directly from the packaged artifact.

Dependency parsing must understand changelog formats and Liquibase resource resolution—not just grep for `.sql` strings. For dynamic/custom resource accessors or extensions, add dedicated integration tests.

### 14.2. Do Not Ignore Packaging Errors Because Source Tests Passed

A unit test running from source can see files in `src/main/resources`, whereas packaging rules might exclude them from the JAR. Therefore, artifact verification must genuinely load changelogs from the built JAR/container or migration bundle.

### 14.3. Migration Jobs Must Propagate Exit Codes

If a pipeline invokes Liquibase via a script or wrapper, preserve exit codes. Never enable continue-on-error for mandatory migrations and proceed to deploy the application. When `update` fails, the database may be left partially altered depending on DBMS/transactions; halt rollout and inspect state before retrying.

## 15. Spring Boot: Controlling Version and Migration Timing

When Spring Boot runs Liquibase automatically at startup, changelogs load from the configured classpath or resource path. Application and migration artifacts are thus tightly coupled.

Example:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
    contexts: prod
~~~

Review checklist:

- Is the root changelog actually inside the JAR?
- Are `include`/`sqlFile`/CSV files on matching relative classpath paths?
- Does the Liquibase dependency in the JAR match the tested version?
- Do active Spring profiles and contexts match the environment?
- Do runtime instances hold DDL privileges?
- Do multiple instances share the same artifact and metadata schema?
- If a dedicated migration job already ran, could the app accidentally re-run with different settings?

### 15.1. Dedicated Migration Job Before Rollout

In multi-instance systems, a dedicated migration job can be used:

1. Select the migration artifact matching the application release.
2. Execute the job using the migration role.
3. Check exit code, history, and postconditions.
4. Roll out application instances only once the schema is compatible.
5. Restrict the runtime role to application-only privileges.
6. Disable runtime auto-migration when responsibility is assigned to the dedicated job.

There is no single universal choice. What matters is **one clear orchestration source**, preventing multiple runners from executing differing changelogs or versions.

## 16. Managing Rollback Artifacts and Release History

Packaging changelogs per release makes historical migrations retrievable, yet it does not mean rolling back is as simple as re-running an old artifact. `DATABASECHANGELOG` already recorded the executed changesets; Liquibase will not automatically reverse changes just because you supply an older artifact.

Prepare:

- Both previous and current release artifacts.
- Reviewed rollback changelogs/SQL scripts if applicable.
- Defined rollback tags or target scopes.
- Backups/snapshots/PITR when changes risk data loss.
- An application version compatible with the post-rollback schema.
- A forward-fix plan when rollback is unsafe.
- Instructions for restoring resources and dependencies.

### 16.1. Do Not Edit Old Artifacts to Perform a Rollback

Keep released artifacts immutable. If a rollback script needs fixing or a forward-fix must be added, build a new artifact with a new version/digest, test it, and get approval.

### 16.2. Rollback SQL Is Also a Dependency

If rollback logic is declared inside changesets, it ships with the changelog. If using external SQL files or standalone operational scripts, package and version them alongside release metadata. Never rely on a rollback file sitting on a personal laptop or mutable shared folder.

### 16.3. An Old Artifact Does Not Guarantee the Database Can Revert

An older release may be incompatible with newer schemas or transformed data. Check compatibility before rolling back the application. If a migration dropped columns or irreversibly transformed data, use restore or forward-fix instead of simply redeploying old binaries.

## 17. Securing Artifacts and Data Inside Changelogs

Migration artifacts can expose literal data, internal table/schema names, SQL statements, operational details, or fixture files. Not all changelog contents are public.

Principles:

- Never package passwords, tokens, private keys, or credential-bearing JDBC URLs.
- Never include production dumps or PII CSVs inside artifacts.
- Isolate test fixtures from production roots and production bundles.
- Restrict download access to artifacts and pipeline logs.
- Redact SQL previews if sensitive values appear.
- Sign or verify digests per organizational standards when provenance assurance is needed.
- Enforce retention and retirement policies for old artifacts.
- Never share migration bundles via uncontrolled public links.
- Inspect container image contents and filesystem layers, not only source repositories.

Liquibase checksums track changeset consistency; artifact digests identify the entire package. Both mechanisms serve different scopes and do not replace access controls.

## 18. Common Packaging Errors

| Symptom | Possible cause | Investigation steps |
|---|---|---|
| Liquibase cannot find root changelog | Wrong classpath/path or missing resource in artifact | Check runtime config and JAR/bundle contents |
| Root loads, but include fails | Child file not packaged or wrong path | Inspect dependency paths and resource accessor |
| `sqlFile`/CSV missing | Build excluded file or wrong relative path | Inspect post-build artifact and `relativeToChangelogFile` |
| Works on Windows, fails on Linux | Case-sensitive path, separator, or encoding | Check exact file casing and test on matching OS |
| Staging succeeds, production checksum mismatch | Different artifact/changelog, path, property, or version | Compare digest, commit, filename, `MD5SUM`, and config |
| `update-sql` differs from actual `update` | Commands used different artifacts or filters | Pin artifact, root, context, label, and properties |
| Spring Boot fails to load resources like CLI | Different classpath or Liquibase version | Test straight from JAR and compare dependencies |
| Migration bundle missing extension | Runtime image lacks extension/driver | Compare runtime manifest and image digest |
| Changeset re-runs unexpectedly | Filename/id/author changed or different metadata | Inspect identifiers and `DATABASECHANGELOG` |
| Test fixtures appear in production | Production root accidentally included test folder | Inspect include tree, filters, and CI assertions |
| Rollback cannot find script | Rollback script external to artifact or unstable path | Package dependencies and version rollback scripts |
| Same artifact version has different contents | Repository allows overwriting versions | Enforce immutable repositories, digests, and provenance |

### 18.1. Distinguishing Packaging Errors from Connection Errors

If Liquibase cannot locate a changelog or `sqlFile`, that is usually a resource/path packaging issue. If it cannot connect to the database, the fault lies in URL, DNS, TLS, credentials, network, or driver. Do not tweak paths when the root cause is authentication, and do not rotate credentials when an artifact is missing resources.

Read the root cause in logs, confirm the command and runtime being invoked, and inspect the right layer.

## 19. Practice Exercise: Building a Reproducible Migration Release

**Goal:** prove that the root changelog and all dependencies exist inside an immutable artifact, then use that exact artifact to preview and deploy to a test database. Never run against production.

### Step 1. Prepare the Resource Tree

Assume project source contains:

~~~text
src/main/resources/db/changelog/
  db.changelog-master.yaml
  schema/
    001-create-products.yaml
  sql/
    create-product-view.sql
  data/
    product-category.csv
~~~

Root changelog:

~~~yaml
databaseChangeLog:
  - include:
      file: schema/001-create-products.yaml
  - include:
      file: data/010-load-product-category.yaml
  - include:
      file: objects/020-create-product-view.yaml
~~~

Child files may reference CSV or SQL. Confirm every path in the tree exists and no test fixtures appear in the production root.

### Step 2. Assign Version and Manifest

Choose a release version for the application/migration. Generate a manifest recording commit, artifact, digest, root changelog, Liquibase version, tested DBMS, and filters. Never write passwords or secrets.

### Step 3. Inspect the Built Artifact

List JAR or bundle contents. Verify:

- Root changelog is present.
- All included files are present.
- Referenced SQL and CSV files are present.
- Casing and paths match.
- Runtime Liquibase, JDBC driver, and extensions match target versions.
- No real data or secrets exist in the package.

### Step 4. Run Validation from the Artifact

Use the built artifact itself—do not substitute the source folder:

~~~bash
liquibase validate
liquibase status --verbose
liquibase update-sql
~~~

Check the root path, pending changesets, and SQL preview. Archive the artifact digest alongside results. If a preview came from a different bundle, never treat it as approval evidence for the current bundle.

### Step 5. Execute on a Test Database

After reviewing the SQL and target config:

~~~bash
liquibase update
liquibase history
~~~

Verify tables, columns, constraints, views, data, and `DATABASECHANGELOG`. If using Spring Boot, run smoke tests straight from the built JAR to confirm classpath resources work.

### Step 6. Re-run the Exact Same Artifact

Do not rebuild or edit files. Run `validate`/`status`/`update` a second time and verify regular changesets do not re-execute unexpectedly. Record the artifact digest before and after to prove contents remained unchanged.

### Step 7. Test Promoting to Another Environment

Use the exact same artifact/digest against a second test database with its own connection config. Compare selected changesets, SQL after property substitution, and postconditions. Change only approved environment config; never alter the changelog.

### Step 8. Record Results

| Evidence | Expected record |
|---|---|
| Artifact version/digest | Actual package values |
| Root changelog | Path and file existence |
| Dependencies | Complete includes/`sqlFile`/CSVs |
| Liquibase/runtime | Versions and extensions |
| Validation | Exit code and redacted logs |
| SQL preview | Artifact/config used to generate it |
| Update | Exit code and deployment ID |
| History | Recorded changesets |
| Postconditions | Schema/data/smoke test results |
| Repeat run | No unexpected changes |

Never fabricate results. The lab is complete when you can prove **the exact same artifact** was validated, previewed, and used to update the test databases.

## 20. Pre-Release Checklist

- [ ] Root changelog and entire include tree are packaged.
- [ ] All `sqlFile`, CSV, resource, and extension dependencies are present.
- [ ] Paths, casing, encoding, and `relativeToChangelogFile` are verified.
- [ ] No test fixtures or sensitive production data exist in the artifact.
- [ ] Changeset `id`/`author`/`filename`/`logicalFilePath` remain stable.
- [ ] Liquibase, JDBC driver, Java runtime, and extensions are version-pinned.
- [ ] Application artifact and migration artifact are linked via a release manifest.
- [ ] Artifact carries an immutable version/digest and proper provenance.
- [ ] Spring Boot classpath or migration bundle was tested from the post-build artifact.
- [ ] `validate`/`status`/`update-sql` use the exact same artifact and config as `update`.
- [ ] Both fresh-install and upgrade-path tests pass.
- [ ] SQL preview is reviewed and stored securely.
- [ ] Staging and production promote the identical artifact/digest.
- [ ] Secrets are injected only at runtime from a secure source.
- [ ] Rollback/recovery scripts and dependencies are versioned.
- [ ] CI/CD propagates exit codes and halts when mandatory migrations fail.
- [ ] Post-deploy verification of `DATABASECHANGELOG`, schema, data, and app passes.
- [ ] Old artifacts are retained per retention policy and retrievable for investigation.

## 21. Conclusion

**Packaging changelogs alongside release versions turns migrations into a traceable, reproducible part of every release.** A proper artifact must contain the root changelog, all included files, SQL/CSV resources, and runtime dependencies, while keeping changeset identities, Liquibase versions, and deployment configs consistent.

Build once, inspect artifact contents after build, run fresh-install and upgrade-path tests directly from that artifact, generate SQL previews, and run `update` using the identical version/digest. Supply environment configs and secrets at runtime; keep approved migration contents immutable. Combining manifests, CI/CD, Spring Boot, checksums, and database post-checks enables development and operations teams to deploy the same auditable changes across dev, staging, and production.

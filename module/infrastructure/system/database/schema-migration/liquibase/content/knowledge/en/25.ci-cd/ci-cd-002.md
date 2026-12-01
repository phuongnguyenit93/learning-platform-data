# Packaging Changelogs and Tooling into Versioned Artifacts

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, **CI/CD** chapter, migrations can only be deployed reproducibly and auditably when the team knows the exact **changelog**, **Liquibase version**, **JDBC driver**, and **extensions** that produced a database change. If a pipeline pulls changelogs directly from a moving branch, uses the latest CLI on every run, or resolves drivers based on runner state, the same release can produce different outcomes between staging and production.

The reliable approach is to package the changelog together with its required tooling and dependencies into an **immutable versioned artifact**. The artifact must identify its entry point, Liquibase version, drivers/extensions, DBMS scope, source commit, package checksum, and execution instructions. CI builds and verifies the artifact once; CD promotes that exact artifact sequentially across environments. Each environment supplies only connection settings, secrets, and operational parameters outside the artifact.

This lesson explains how to choose an artifact format, structure changelogs, pin tool versions, package the CLI/JDBC driver/extensions, create a manifest, verify integrity, test, and promote the same package across environments. The material aligns with the goals of **DATABASE_SCHEMA_MIGRATION_LIQUIBASE**: managing schema and data changes with changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration.

## 1. Why Are Versioned Migration Artifacts Needed?

A changelog is database deployment code. It determines which tables, columns, indexes, constraints, data, and database objects are created or modified. The Liquibase engine and JDBC driver also affect how changelogs are parsed and how SQL is generated and executed.

If you only store changelogs in Git and let the pipeline fetch source code and install tooling at deploy time, you can run into issues such as:

- Runners using different Liquibase versions across runs.
- JDBC drivers or extensions drifting due to dependency resolution.
- Changelogs on a branch changing after staging ran, leaving production with different content.
- Auxiliary SQL scripts or child changelogs omitted from the deployment package.
- Operators not knowing which artifact was applied to a given database.
- Inability to verify whether the deployed package matches the tested package.
- Rollbacks lacking the exact tool version, changelog, and resources required.

Versioned artifacts solve identification and distribution. Each artifact represents a fixed set of contents at a specific build point. When a release is promoted, the system uses the identical content and digest, while database URLs, credentials, target schemas, and environment-specific parameters are supplied separately.

### 1.1. An Artifact Is More Than a Single Changelog File

A complete migration package may include:

| Component | Purpose |
|---|---|
| Master changelog | Entry point of the changeset chain |
| Child changelogs | Domain- or release-scoped changesets |
| Auxiliary SQL | Procedures, views, backfills, or complex scripts |
| Liquibase runtime/CLI | Engine that reads changelogs and executes migrations |
| JDBC driver | Connects to the target DBMS |
| Liquibase extensions | Additional change types or functionality if used |
| Manifest | Version, commit, entry point, dependencies, and checksums |
| Operational guide | Commands for validate, preview, update, verification, and rollback |
| SBOM/provenance | Dependency inventory and build provenance if required by policy |

Never embed passwords, tokens, private keys, secret-bearing truststores, or production configuration files inside the artifact. Those values are supplied at runtime.

## 2. Choosing the Right Packaging Format

Three common patterns exist. Teams should pick one standard pattern per service type for operational consistency.

| Format | Contents | Best Suited When |
|---|---|---|
| **Changelog in application JAR** | Spring Boot app, changelog, Liquibase core, and JDBC driver on the runtime classpath | The application runs Liquibase itself at startup |
| **Migration ZIP/distribution** | Liquibase CLI, driver, extensions, changelog, SQL, manifest, and runner scripts | The pipeline runs a migration job independent of the application |
| **OCI/container image** | Runtime, Liquibase, dependencies, and changelog packaged as an image | Deployment runs on containers and needs a fixed execution environment |

### 2.1. Changelog Inside the Application JAR

When Spring Boot auto-configuration runs Liquibase at application startup, changelogs typically live under:

~~~text
src/main/resources/
└── db/
    └── changelog/
        ├── db.changelog-master.yaml
        ├── changes/
        │   ├── 001-create-customer.yaml
        │   └── 002-create-order.yaml
        └── sql/
            └── create-order-function.sql
~~~

Building the application JAR packages the resources and runtime dependencies. Entry point configuration:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
  jpa:
    hibernate:
      ddl-auto: validate
~~~

The advantage is that application code and changelogs are released under the same version. The drawback is that migrations are tied to application startup; the team must decide whether all application instances participate in migrations or whether a dedicated migration job is separated out.

Never place changelogs in a test-only resources directory if production needs to read them. Inspect the final built artifact, not just source files in an IDE.

### 2.2. Standalone Migration ZIP/Distribution

A ZIP distribution can be organized as follows:

~~~text
liquibase-migration-2.4.0/
├── bin/
│   ├── migrate.sh
│   └── migrate.ps1
├── liquibase/
│   ├── liquibase
│   └── lib/
│       ├── liquibase-core.jar
│       ├── postgresql-driver.jar
│       └── approved-extension.jar
├── changelog/
│   ├── db.changelog-master.yaml
│   ├── changes/
│   └── sql/
├── config/
│   └── liquibase.properties.example
├── manifest/
│   └── release-manifest.yaml
└── docs/
    ├── README.md
    └── rollback.md
~~~

This layout is illustrative, not a mandatory structure for every Liquibase distribution. Executable paths, lib directories, and driver loading mechanisms must match the specific CLI distribution selected by the team.

This model works well when the team wants to deploy database changes ahead of the application, use a separate migration account, or release schema updates independently of the application release schedule. The package must contain all resources needed to run inside supported runners/containers rather than relying on arbitrary files pre-installed on a build host.

### 2.3. OCI Image

You can build an image containing the Liquibase runtime, JDBC driver, extensions, and changelog. The image is tagged per release and referenced by digest in the pipeline. The advantage is bundling runtime, filesystem, and dependencies together; the trade-off is managing base images, security patches, execution permissions, and image size.

Whether using a ZIP or an image, the rule stays the same: the artifact is built once, verified, stored in a registry, and promoted intact. Never rebuild a separate image for production just to swap a URL or password.

## 3. Pinning Liquibase and Dependency Versions

The artifact must record tool and dependency versions. At a minimum, specify:

- Liquibase CLI or Liquibase core.
- Java runtime if the tool requires a JVM.
- JDBC driver for each target DBMS.
- Liquibase extensions or custom change types.
- Direct transitive dependencies of extensions.
- Build plugins producing the artifact.
- OS/architecture if the package contains native executables or a base image.

Example dependencies in Maven:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.liquibase</groupId>
        <artifactId>liquibase-core</artifactId>
        <version>4.31.1</version>
    </dependency>
    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <version>42.7.5</version>
        <scope>runtime</scope>
    </dependency>
</dependencies>
~~~

Version numbers are solely illustrative of dependency pinning. The project must select versions tested and approved by the organization's dependency policy. Never use dynamic versions, unconstrained ranges, or latest tags in release builds.

### 3.1. Do Not Mix Liquibase CLI and Liquibase Core Arbitrarily

Two execution modes are common:

- **Liquibase CLI**: uses the CLI distribution, drivers, and extensions configured for the CLI.
- **Liquibase inside a Java application**: uses liquibase-core alongside the JDBC driver on the runtime classpath and Spring Boot configuration.

Do not assume adding a JAR to application dependencies automatically changes the CLI version installed on a runner. Likewise, a developer's local CLI does not necessarily match the liquibase-core inside the application JAR.

State the execution model explicitly in the manifest. If a single release uses both a migration job and application auto-run, pin compatible Liquibase versions and test both execution paths.

### 3.2. Pinning JDBC Drivers and Extensions

Drivers affect TLS, data types, metadata, and SQL execution behavior. Extensions can introduce custom change types or behaviors. Therefore:

- Pin driver and extension versions.
- Never download the latest dependencies during deployment.
- Verify dependency licenses and download sources.
- Scan dependencies for vulnerabilities before release.
- Record JAR file checksums in the manifest or SBOM.
- Test against the exact target DBMS/version.
- Never allow two different versions of the same driver on the classpath.

A classpath containing two JDBC driver versions can cause unpredictable behavior. Inspect the dependency tree and the contents of the final artifact.

## 4. Artifact Identification and Versioning Conventions

A version must let operators answer: which commit built this package, which release does it belong to, and can it be re-fetched identically?

You can follow SemVer or an internal release convention:

~~~text
liquibase-migration: 2.4.0
source commit: 8f4a2c1
build number: 1842
artifact digest: sha256:...
~~~

Examples:

- **2.4.0**: official migration release.
- **2.4.1**: artifact or content fix released according to the team's versioning policy.
- **2.5.0-rc.1**: release candidate for pre-release testing.
- **2.5.0+build.1842**: build metadata if the registry supports this convention.

Never reuse the same version for two different payloads. If a build fails or the artifact is flawed, publish a new version per policy; never overwrite a file already referenced by another environment.

### 4.1. A Git Tag Is Not a Complete Artifact Identity

Git tags help identify source releases, but an artifact also depends on the toolchain and dependencies. Two builds from the same commit can differ if dependencies are unpinned, base images change, build plugins change, timestamps/metadata make archives non-reproducible, resource filtering changes, or drivers/extensions are fetched from different repositories.

Always store the source commit, build metadata, dependency manifest, and artifact digest together.

### 4.2. Avoid Mutable Tags

Labels such as latest, stable, or production can point to different contents over time. They can serve as human-friendly aliases if the registry supports them, but production pipelines should reference immutable versions and preferably digests.

## 5. Structuring Changelogs Inside the Artifact

The master changelog is the single entry point for a release. Example:

~~~text
changelog/
├── db.changelog-master.yaml
├── baseline/
│   └── baseline.yaml
├── releases/
│   ├── 2.3/
│   │   └── db.changelog-2.3.yaml
│   └── 2.4/
│       └── db.changelog-2.4.yaml
├── changes/
│   ├── customer/
│   └── orders/
└── sql/
    ├── views/
    └── procedures/
~~~

The master file includes files in order:

~~~yaml
databaseChangeLog:
  - include:
      file: baseline/baseline.yaml
      relativeToChangelogFile: true
  - include:
      file: releases/2.3/db.changelog-2.3.yaml
      relativeToChangelogFile: true
  - include:
      file: releases/2.4/db.changelog-2.4.yaml
      relativeToChangelogFile: true
~~~

Folder layout is solely for organization. Liquibase executes according to the changelog and include order; it will not automatically treat folder 2.4 as the latest version unless the master changelog includes that file.

### 5.1. Packaging All Dependent Resources

Every referenced file must exist inside the artifact or be supplied at a defined filesystem path:

- Child changelogs referenced via include.
- Directories referenced via includeAll.
- SQL files referenced via sqlFile.
- CSV/JSON/XML seed data referenced by loadData or change types.
- Required properties files or auxiliary resources.
- Custom extensions if changesets use custom change types.

A frequent mistake is including the master changelog in the JAR while omitting SQL files. CI should inspect the artifact's file inventory and run validate using the actual built artifact.

### 5.2. Stable Paths and logicalFilePath

Changelog paths contribute to changeset identity in Liquibase history. When moving files or altering packaging layout, evaluate logicalFilePath according to your Liquibase version to preserve identity. Do not add a logical path just to work around a resource-not-found error.

Release artifacts must keep the same logical paths already used in prior environments. If restructuring folders, test against a database with an existing DATABASECHANGELOG before releasing so changesets are not misidentified as new and re-executed.

### 5.3. Never Modify Deployed Changesets

Once artifact 2.3.0 has run on staging or production, released changeset contents must be treated as immutable history. If a bug occurs, create a new changeset or corrective release following your workflow. Never rebuild the same version with altered changeset contents, because checksums and history across environments will fall out of sync.

## 6. Artifact Manifest

Every artifact should ship with a machine-readable manifest. The manifest tells pipelines and operators its contents, dependencies, and compatible targets.

Example:

~~~yaml
artifact:
  name: liquibase-migration
  version: 2.4.0
  sourceCommit: 8f4a2c1
  buildNumber: 1842
  createdAt: 2026-11-19T10:30:00Z
  changelog:
    entryPoint: changelog/db.changelog-master.yaml
    format: yaml
    logicalPathPolicy: preserve-existing
  runtime:
    liquibaseVersion: 4.31.1
    javaVersion: 21
  drivers:
    - name: postgresql
      version: 42.7.5
  extensions: []
  targets:
    - dbms: postgresql
      supportedVersions: "16.x"
  integrity:
    archiveSha256: "<computed-by-build>"
~~~

A manifest is descriptive metadata, not a secret store. Never place passwords, tokens, private keys, credential-bearing connection strings, or secret values here.

Fields should reflect project reality. If an artifact supports multiple DBMSs, list the corresponding drivers, extensions, DBMS versions, and test results. If it only supports PostgreSQL 16, do not write a generic "all databases" claim in the manifest.

### 6.1. Manifest Checksums Differ from Liquibase Checksums

Distinguish between two types of checksums:

- **Artifact digest** such as SHA-256: verifies whether the bytes of the ZIP/JAR/image match the published artifact.
- **Liquibase changeset checksum** in DATABASECHANGELOG: detects whether a changeset's contents changed compared to when it was recorded.

An artifact digest does not replace changeset checksums. Conversely, changeset checksums do not prove that the entire CLI, driver, extension, and script bundle is authentic. Manage both at their respective layers.

## 7. Integrity Verification, Signing, and Build Provenance

After building, compute a digest for the artifact and store it in the registry/release metadata. At deployment time, the pipeline verifies the digest before execution.

Example SHA-256 verification command:

~~~bash
sha256sum liquibase-migration-2.4.0.zip
~~~

On Windows, use the appropriate OS utility provided the hashing algorithm and output encoding are consistent. Digests should be stored in a trusted store tied to the version; do not merely place them beside the file in a directory where anyone modifying the artifact could also alter the digest.

For systems requiring supply-chain security, sign the artifact or image and verify the signature prior to deployment. Attach provenance showing:

- Source repository and commit.
- Workflow/job that built the artifact.
- Builder identity and build timestamp.
- Dependencies/SBOM.
- Artifact digest.
- Test and policy gate outcomes.

A signature verifies origin and integrity. It does not prove a migration is business-correct; review, testing, and approval remain mandatory.

## 8. Packaging the CLI, JDBC Driver, and Extensions

When using a standalone migration ZIP, define the runtime required by the ZIP. Example package layout:

~~~text
liquibase-migration-2.4.0/
├── liquibase/
│   ├── liquibase
│   └── lib/
│       ├── liquibase-core.jar
│       ├── postgresql.jar
│       └── liquibase-extension.jar
├── changelog/
├── manifest/
└── bin/
~~~

Ensure the following:

- Liquibase CLI version is pinned.
- Drivers are compatible with the DBMS and Java runtime.
- Extensions are compatible with the Liquibase version.
- No duplicate JARs or dependency conflicts exist.
- Launcher scripts reference the correct lib directory.
- Executables have appropriate permissions on Linux.
- Windows/Linux distributions include matching launchers and path conventions if both are supported.
- All changelog/SQL resources resolve cleanly in a clean environment.

Never assume simply dropping a JDBC driver into an arbitrary folder makes the Liquibase CLI load it automatically. Driver loading depends on the CLI distribution and classpath; verify the exact chosen runtime configuration.

### 8.1. Launcher Scripts

A launcher can standardize the working directory and entry point:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

PACKAGE_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$PACKAGE_DIR"

exec "$PACKAGE_DIR/liquibase/liquibase" \
  --changelog-file=changelog/db.changelog-master.yaml \
  "$@"
~~~

This example fits the layout shown above. The launcher contains no credentials. URLs, usernames, and passwords are supplied from a secret store/environment or protected runtime configuration.

Never embed secrets on the command line inside scripts. If a defaults file is needed, generate or mount it at runtime with restricted read permissions and ensure it is never packaged into the artifact.

## 9. Packaging for Spring Boot

If Liquibase runs inside Spring Boot, the application JAR can serve as the migration artifact provided it bundles the master changelog, all child changelogs and auxiliary SQL/seed data, the pinned liquibase-core version, the pinned JDBC driver, required extensions, and secret-free default configuration.

Example configuration:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
  datasource:
    url: $DB_URL
    username: $DB_USER
  jpa:
    hibernate:
      ddl-auto: validate
~~~

Environment variables in the example are supplied at runtime. Passwords can be provided via dedicated properties or platform secret integration. Never embed real values in application.yml.

When the application JAR both holds changelogs and runs migrations at startup, clearly establish which instance is allowed to execute them. With multiple replicas, Liquibase locks coordinate processes against the same database, but they do not replace a schema rollout strategy compatible with old and new application versions. A dedicated migration job typically provides better control over timing and DDL privileges.

### 9.1. Separate Application and Migration Artifacts

You can publish two artifacts:

- **Application artifact**: application code, entities, repositories, and runtime dependencies.
- **Migration artifact**: changelogs, Liquibase CLI/runtime, JDBC driver, and extensions.

When split, the manifest must explicitly record which migration artifact is compatible with which application release. Never run application version 2.4 against schema release 2.2 if entity mappings require new columns. Nor should you run a new migration artifact before rollout and compatibility conditions are verified.

## 10. Packaging an OCI Image

For container platforms, an image can hold the Liquibase CLI and changelog. Key rules:

- Pin the base image by version and digest.
- Pin Liquibase, drivers, and extensions.
- Copy only necessary resources.
- Never copy .env files, passwords, or private keys into the image.
- Run as a non-root user whenever feasible.
- Never pass credentials via Docker build ARG/ENV.
- Scan images and dependencies before release.
- Tag with the version and record the digest.
- Reference the digest in deployment manifests.

Image tags help human readability, but pipelines should verify and deploy the exact tested digest. Never rebuild an image in production to alter connection settings; environment configuration is injected at runtime.

## 11. CI: Validate, Test, and Build the Artifact

The CI pipeline should verify the changelog before packaging. Sample flow:

~~~text
Commit / Pull Request
        |
        v
Static checks
        |
        v
Liquibase validate
        |
        v
Generate SQL preview
        |
        v
Provision disposable database
        |
        v
Run update and verify schema/data
        |
        v
Test rollback where applicable
        |
        v
Package changelog + runtime + dependencies
        |
        v
Generate manifest, digest, SBOM/provenance
        |
        v
Publish immutable artifact
~~~

Key steps:

1. Check formatting, YAML/XML syntax, and include paths.
2. Run Liquibase validate with the exact runtime/driver.
3. Generate SQL previews for the target DBMS.
4. Execute migrations on a disposable database matching the target DBMS/version.
5. Verify schema, data, constraints, and application behavior.
6. Test rollbacks on a disposable database.
7. Package all resources and dependencies.
8. Generate the manifest, digest, SBOM, and provenance.
9. Inspect artifact contents before publishing.
10. Publish the immutable artifact to the registry.

CI should not validate changelogs using IDE dependencies and then package a different set of files. Final checks should run against the actual built artifact, or at minimum verify the artifact contains the exact tested resources and dependencies.

### 11.1. Testing Empty and Upgrade Databases

Two states must be verified:

- **Empty database**: the complete master changelog can build a fresh schema.
- **Upgrade database**: new changesets apply cleanly on top of an older baseline/version containing data.

A package may succeed on an empty database yet fail on upgrade due to preconditions, NULL values, legacy constraints, or pre-existing objects. Record test results per DBMS/version in release metadata.

### 11.2. Testing Rollbacks

If changesets define rollbacks, test them on a disposable database and inspect the post-rollback state. For data migrations or DDL that cannot be safely reversed, document limitations and the roll-forward/restore plan.

Never claim an artifact is fully rollback-safe solely because rollback SQL is generated. Verify whether data is preserved and which application version remains compatible with the post-rollback schema.

## 12. CD: Promoting the Same Artifact Across Environments

A core principle is **build once, promote many**: the artifact verified in CI must move through dev, staging, and production without rebuilding its contents.

~~~text
Artifact 2.4.0 (digest SHA-256 X)
          |
          v
Development deployment
          |
          v
Verify migration and application
          |
          v
Staging deployment (same digest X)
          |
          v
Approval / release gate
          |
          v
Production deployment (same digest X)
          |
          v
Record artifact digest + changeset history
~~~

Only environment-specific configuration changes:

- JDBC URL and target database/schema.
- Assigned secrets and identity.
- TLS trust configuration.
- Approved release contexts/labels or parameters.
- Timeouts, lock waits, and deployment windows.
- Approvals and maintenance windows.

Never alter changelogs or drivers inside a package after staging has validated it. If fixes are needed, build a new artifact version, re-run CI, and promote the new version through the workflow.

### 12.1. Registry and Retention

Store artifacts in an organization-managed package registry, artifact repository, or OCI registry. Enforce immutable versions/tags; separate publish permissions from production deploy permissions; audit downloads and promotions; retain artifacts long enough for investigations; replicate/back up the registry if needed; store digests in deployment records; and never delete versions still referenced by databases or release records.

Never rely on a ZIP file left in a finished runner's workspace.

## 13. Environment Configuration and Secrets Outside the Artifact

Artifacts must be portable. Never bundle production credentials or URLs. Pass runtime parameters via environment variables, a secret manager, workload identity, or controlled runtime configuration files.

Example password-free config template:

~~~properties
changeLogFile=changelog/db.changelog-master.yaml
url=jdbc:postgresql://DB_HOST:5432/DB_NAME
username=liquibase_migrator
# Password supplied outside the artifact at runtime
~~~

This is strictly a template. Never run production with literal DB_HOST or unresolved placeholders. Pipelines must verify required configuration variables have values and point to authorized endpoints before invoking Liquibase.

### 13.1. Separating Configuration and Secrets

| Data | Where It Belongs |
|---|---|
| Changelogs and SQL migrations | Versioned artifact |
| Liquibase version, driver, extensions | Artifact/manifest |
| JDBC URL without credentials | Environment or deployment configuration |
| Username | Secret/config store per policy |
| Password/token | Secret manager or workload identity |
| Public CA certificate | Managed trust bundle |
| Private key and keystore password | Secret store/secure mount |
| Approved contexts/labels | Audited release parameters |

Never write secret values into manifests, artifact metadata, shell history, or CI logs. Secret rotation should not require rebuilding the artifact when only runtime credentials change.

## 14. Running Migrations Using the Exact Artifact

At deployment time, pipelines should fetch a specific version or digest, verify integrity, and execute. Illustrative commands:

~~~bash
liquibase --version
liquibase --changelog-file=changelog/db.changelog-master.yaml validate
liquibase --changelog-file=changelog/db.changelog-master.yaml update-sql
liquibase --changelog-file=changelog/db.changelog-master.yaml update
~~~

Connection flags and paths must match the CLI version and artifact layout. Do not copy sample commands while omitting JDBC driver setup, classpath configuration, or secret injection.

Before update:

- Confirm artifact version and digest.
- Confirm manifest/target DBMS compatibility.
- Confirm changelog entry point exists inside the artifact.
- Verify TLS connectivity and identity.
- Confirm the migration account holds proper privileges.
- Run validate and SQL preview.
- Check locks and deployment windows.
- Confirm backup/restore readiness proportional to risk.
- Require approval if mandated by release policy.

After update:

- Inspect DATABASECHANGELOG and lock status.
- Verify schema and data invariants.
- Run smoke tests and application compatibility checks.
- Record artifact digest, commit, environment, timestamp, and applied changesets.
- Never mark a release successful solely because the process exited 0 if post-deployment checks are incomplete.

## 15. Managing Artifacts Across Multiple DBMSs

If a module supports multiple DBMSs, decide between a shared artifact or per-DBMS artifacts.

| Model | Advantages | Conditions |
|---|---|---|
| **Single multi-DBMS artifact** | One changelog and runtime version, easy to promote | Must bundle/resolve the right drivers and run dedicated tests per DBMS |
| **Per-DBMS artifacts** | Specific dependencies and configs, fewer unused components | Must link versions, commits, and release records across packages |
| **Shared artifact, external runtime driver** | Smaller package | Driver version must be pinned and controlled externally; less self-contained |

If changesets use dbms attributes, preconditions, or engine-specific SQL, the pipeline must test each target. Never test only PostgreSQL and claim support for MySQL/SQL Server.

The manifest should list supported DBMSs, supported versions, driver versions, extensions, and corresponding test results. A single release can be promoted across environments sharing the same DBMS; differing DBMSs require separate compatibility evidence.

## 16. Changelog Versioning vs. Application Versioning

Migration artifact versions and application versions can differ. Application release 5.7 might require minimum schema 5.4; an older application instance might continue running on schema 5.5 during a rolling deployment.

Record compatibility relationships explicitly:

~~~text
Application release: 5.7.0
Migration artifact: 2.4.0
Schema baseline: 2.3
Schema target: 2.4
Supported DBMS: PostgreSQL 16
~~~

These values are illustrative. Real systems require clear versioning rules and compatibility matrices.

Do not force a single version number across all components if they have independent lifecycles. However, deployment records must link the application artifact, migration artifact, database environment, Liquibase runtime/driver, applied changesets, source commit, and digest.

### 16.1. Expand-Contract and Rolling Deployments

A migration artifact can be released ahead of the application artifact:

1. Add new columns/tables in a backward-compatible manner.
2. Deploy application versions capable of reading/writing the new structure.
3. Backfill and verify data.
4. Switch all readers and writers.
5. Release a subsequent migration artifact to remove the old structure.

Never combine expand and contract steps in a single migration if older application instances still depend on the old schema. Artifact versions identify exactly which schema stage was promoted and when.

## 17. Artifact Rollback and Recovery

Keeping older artifacts in the registry aids investigation and migration reproduction, but it does not mean re-running an old artifact automatically reverts a database.

Rollback depends on:

- Whether changesets define rollback logic.
- Whether new data was written after the migration.
- Whether new objects are in use by another application version.
- Whether appropriate database backups/PITR exist.
- Whether the rollback artifact is compatible with the current schema.
- Whether Liquibase history and logical file paths remain consistent.

Rollback procedures must use the exact verified artifact, tool version, and release parameters. For changesets that cannot be safely reversed, choose roll-forward or restore according to an approved plan.

### 17.1. Retaining Artifacts and Manifests from Prior Releases

Do not delete old artifacts immediately after production deployment. Retain them long enough to reproduce executed contents, verify digests and dependencies, investigate migration failures, execute approved rollbacks/roll-forwards, and reconcile with DATABASECHANGELOG.

Old artifacts do not replace data backups. Maintain separate retention policies for artifacts, logs, and backups.

## 18. Artifact Security and Supply Chain

Migration artifacts hold direct authority to alter databases. Anyone able to modify changelogs, the CLI, or drivers can alter executed SQL. Therefore:

- Allow only protected pipelines to publish release artifacts.
- Separate registry write access from production deployment permissions.
- Protect branches, tags, and release workflows.
- Review changesets and SQL previews.
- Scan dependencies and images.
- Generate SBOMs and provenance.
- Sign artifacts or images if required by organizational policy.
- Verify signatures/digests before deployment.
- Execute migrations using a dedicated least-privilege identity.
- Exclude secrets from ZIPs/JARs/images.
- Audit who published, approved, and deployed each artifact.

Never run artifacts built from untrusted pull requests using production credentials. CI can test against disposable databases with test credentials; production secrets belong strictly in protected release workflows.

## 19. Diagnosing Packaging and Release Failures

| Symptom | Possible Cause | Resolution |
|---|---|---|
| CI validates, deployment cannot find changelog | Artifact missing resources or different entry point | Inspect ZIP/JAR/image contents and manifest |
| Master present but SQL file missing | Auxiliary file excluded from package | Check include/sqlFile paths and artifact file list |
| Works locally, runner fails on driver | JDBC driver absent from artifact classpath | Pin and bundle driver matching runtime |
| Extension not recognized | Missing or incompatible Liquibase extension | Check version compatibility and classpath |
| Staging and production yield different results | Environments ran different artifacts/tooling | Compare digests, manifests, and deployment records |
| Same artifact version has different content | Registry permits overwriting versions | Enforce immutable versions and publish a new version |
| JAR works, CLI fails | CLI uses different runtime/classpath than app | Pin and test the CLI independently |
| Container runs on one host but fails on another | Different base image/architecture or dependencies | Pin image digest and platform |
| Changelog re-runs after folder move | Logical path/changeset identity changed | Check logicalFilePath and DATABASECHANGELOG |
| Digest mismatch | Artifact tampered with or wrong download | Halt deploy and re-fetch artifact from trusted registry |
| Production missing connection variables | Runtime config/secrets not injected | Check secret bindings and preflight checks |
| Incompatible rollback | Old artifact cannot revert current data/schema | Execute approved roll-forward/restore plan |

### 19.1. Investigation Workflow

1. Retrieve the artifact version and digest from the deployment record.
2. Download that exact artifact from the registry and verify its digest.
3. Read the manifest to confirm entry point, Liquibase version, driver, and extensions.
4. Verify changelog/SQL resources exist inside the package.
5. Confirm Java/OS/architecture runtime details.
6. Verify connection configuration was injected without printing secrets.
7. Run validate using the exact artifact.
8. Compare Liquibase logs and the environment's DATABASECHANGELOG.
9. If the artifact is flawed, halt deployment and release a new version via CI.
10. If the artifact is sound but the DB fails, investigate schema, privileges, data, and SQL.

Never patch files directly inside a published artifact just to push a run through. Every modification must produce a newly versioned, digested, and re-tested artifact.

## 20. Hands-On Exercise: Packaging and Promoting a Migration Artifact

**Scenario:** A team runs a Spring Boot application on PostgreSQL. They want to release a standalone migration creating a customer table, adding an index, and creating a view. CI must build artifact version 2.4.0; CD promotes the exact package across development, staging, and production.

### Step 1 — Prepare the Changelog

Create the master changelog, child changelogs, and SQL files if needed. Ensure stable include paths, unique ID/author pairs, and reviewed rollbacks.

### Step 2 — Lock Down the Runtime

Select Liquibase CLI/core, Java runtime, PostgreSQL JDBC driver, and extensions. Pin exact versions in the build configuration. Never use latest or unconstrained version ranges.

### Step 3 — Build the Package

Package the CLI, dependencies, changelogs, SQL files, manifest, and launcher into a ZIP or OCI image. Verify the package contains no passwords, tokens, private keys, or production configs.

### Step 4 — Test the Artifact

Use the exact built artifact to check the Liquibase version, run validate, generate the SQL preview, run update against a temporary PostgreSQL instance, verify tables/indexes/views and DATABASECHANGELOG, test rollback on the test database, and confirm all resources exist inside the package.

### Step 5 — Generate Metadata

Record version, source commit, build ID, entry point, driver version, Liquibase version, target DBMS, SHA-256, and SBOM/provenance per policy.

### Step 6 — Publish Immutably

Publish liquibase-migration:2.4.0 to the registry. Store the digest and prevent overwriting the same version.

### Step 7 — Promote

- Development: download artifact 2.4.0, verify digest, run migration, and verify the application.
- Staging: use the exact digest verified in development; run preflight, approvals, and smoke tests.
- Production: download the same digest, retrieve production secrets via secret manager, run the migration job, and run post-deployment verification.

### Step 8 — Record Deployment Metadata

Store artifact version/digest, commit, DBMS, Liquibase version, environment, approver/job, timestamp, applied changesets, and post-check outcomes.

### Step 9 — Practice Failure Handling

Build a test artifact missing an SQL file and confirm preflight catches it before update. Introduce a digest mismatch and confirm the pipeline halts. Never use production to test packaging failures.

## 21. Pre-Release Artifact Review Checklist

- Does the artifact have an immutable version that cannot be overwritten?
- Does the manifest include source commit, build ID, entry point, and runtime versions?
- Is Liquibase CLI/core pinned?
- Are the Java runtime and JDBC driver compatible with the target DBMS?
- Are extensions and dependencies pinned and checked for conflicts?
- Are the master changelog, child changelogs, SQL, CSV, and auxiliary resources included in the package?
- Are resource paths and logicalFilePath kept stable?
- Is the artifact free of secrets and private keys?
- Is environment-specific configuration injected at runtime?
- Is the SHA-256 digest stored in a trusted place and verified prior to deployment?
- Are SBOM/provenance/signatures generated and verified per policy?
- Do validate and SQL preview run using the exact artifact?
- Have both empty database and upgrade database tests been executed?
- Have rollback/roll-forward paths been tested and limitations documented?
- Is the artifact published to a registry with retention and auditing?
- Do dev, staging, and production use the exact same digest?
- Does the deployment record link application version, migration artifact, and DATABASECHANGELOG?
- Are publish permissions separated from production deploy permissions?
- Does CI prevent passing production secrets to untrusted code?
- Is the runtime image/CLI independent of arbitrary files on the runner?
- Is there a process to release a new artifact when fixes are needed rather than mutating a published version?

**Conclusion:** Packaging changelogs and tooling into versioned artifacts makes Liquibase migrations reproducible, auditable, and consistently promotable. An artifact should contain the entry point, all child changelogs and auxiliary SQL, Liquibase runtime, JDBC driver, extensions, and manifest; the version and digest uniquely identify the tested payload. CI must validate and test migrations using that exact package; CD promotes the same digest across environments, injecting environment configuration and secrets only at runtime. Combining immutable versioning, dependency pinning, signature/digest verification, least privilege, and deployment records ensures safe schema and data management across Spring Boot and CI/CD workflows.

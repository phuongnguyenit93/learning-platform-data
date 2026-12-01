# Identifying the Root Changelog, Classpath, and Search Path

In the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, Liquibase manages schema and data changes using changelogs and changesets. The module scope includes preconditions, checksums, deployment history, verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. For these workflows to run consistently, Liquibase must first locate the right root changelog and accurately resolve every resource referenced by that changelog.

Three concepts are frequently confused: **root changelog**, **classpath**, and **search path**. The root changelog is the entry point of the migration tree. The classpath is the set of resource locations accessible to the JVM and the application's resource-loading mechanism. The search path is the list of locations Liquibase searches to find files when running under mechanisms that support it. Misconfiguring any one of these three can cause migration commands to fail to find files, pick up the wrong file with a duplicate name, or work in the IDE yet fail after packaging the application.

## 1. The Root Changelog Is the Entry Point for All Migrations

The root changelog (or master changelog) is the file Liquibase takes as input for an update run. This file typically contains `include` or `includeAll` declarations to assemble smaller changelogs in an organized structure.

For example, a module may organize its resources as follows:

```text
src/
└── main/
    └── resources/
        └── db/
            └── changelog/
                ├── db.changelog-master.yaml
                ├── changes/
                │   ├── 001-create-customer.yaml
                │   ├── 002-create-orders.yaml
                │   └── 003-add-orders-customer-fk.yaml
                └── sql/
                    └── backfill-customer-code.sql
```

The `db.changelog-master.yaml` file is the entry point. The files beneath it hold each group of changes. This structure keeps the root changelog concise, easy to review, and explicit about dependency ordering between changes.

Example root changelog content:

```yaml
databaseChangeLog:
  - include:
      file: changes/001-create-customer.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/002-create-orders.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/003-add-orders-customer-fk.yaml
      relativeToChangelogFile: true
```

In this example, Liquibase starts at the root file and loads the child changelogs in declared order. The `relativeToChangelogFile: true` attribute tells Liquibase to resolve the included file path relative to the changelog file declaring it. As a result, when moving the entire changelog directory to another location while keeping the relative structure intact, child references remain easy to maintain.

`includeAll` can be used when you want to load every file in a directory:

```yaml
databaseChangeLog:
  - includeAll:
      path: changes
      relativeToChangelogFile: true
```

With `includeAll`, establish a consistent file naming convention so scan order is predictable, such as prefixes `001-`, `002-`, `003-`. Do not leave interdependent files without a naming convention or rely on file creation order. For critical migrations, explicit `include` declarations generally make the execution order and change scope clearer for reviewers.

Child changelogs can further include other changelogs. In that case, each file is a node in the changelog tree; relative paths should be calculated from the exact file declaring the include. Avoid relative paths that depend on a developer's local working directory.

## 2. Distinguishing Classpath and Search Path

### 2.1. Classpath Is Where the Application/JVM Finds Resources

The classpath is the set of directories and JARs used by the JVM to load Java classes and resources. In Maven or Gradle projects, the contents of `src/main/resources` are typically copied to the root of the classpath during build.

For example, the source file:

```text
src/main/resources/db/changelog/db.changelog-master.yaml
```

is packaged as a resource with the path:

```text
db/changelog/db.changelog-master.yaml
```

Therefore, in Spring Boot, the classpath location is commonly configured as:

```yaml
spring:
  liquibase:
    change-log: classpath:/db/changelog/db.changelog-master.yaml
```

Do not include `src/main/resources` in the classpath path. That is a project source directory, not part of the packaged resource name after build. Whether the application runs from an IDE, from a classes directory, or from an executable JAR, the resource remains accessible via the same classpath location if packaged properly.

The classpath also matters for Java classes and libraries that Liquibase needs to load, such as JDBC drivers or extensions. Placing a file in the search path does not automatically load Java classes inside a JAR into the classloader.

### 2.2. Search Path Is Where Liquibase Searches for Files

The search path is the list of directories Liquibase uses to locate changelogs and files referenced by changelogs in environments supporting this mechanism, such as external SQL files or child changelogs. With the Liquibase CLI, you can specify the search path via the `--search-path` flag or the `searchPath` configuration property.

Example running from the repository root:

```bash
liquibase \
  --search-path=src/main/resources,./database-migrations \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  --url="jdbc:postgresql://localhost:5432/appdb" \
  --username=app \
  --password=secret \
  update
```

In this example, `--changelog-file` selects the root changelog; `--search-path` specifies the locations where Liquibase searches for resources by relative name. Use the list separator matching your installed Liquibase version; current Liquibase CLIs use a comma-separated list. On Windows, enclose values containing spaces in double quotes and verify how the shell passes commas, slashes, and drive letters.

Shared configuration can be stored in `liquibase.properties`:

```properties
changeLogFile: db/changelog/db.changelog-master.yaml
searchPath: src/main/resources,./database-migrations
url: jdbc:postgresql://localhost:5432/appdb
username: app
password: secret
```

During deployment, connection details and sensitive credentials should be supplied via environment variables or a CI/CD secret store instead of writing real passwords into committed files. Path configuration can be shared if pipelines always run from a well-defined working directory; if the working directory changes, adjust paths or use environment-appropriate absolute paths.

Search path is not another name for classpath. Search path helps Liquibase locate files through its resource lookup mechanism; classpath helps the JVM locate packaged classes and resources. Both can participate in a single run, yet they serve different purposes.

## 3. Selecting the Root Changelog by Execution Method

### 3.1. Running the Liquibase CLI

With the CLI, `--changelog-file` identifies the root file to execute. Pass a path compatible with the search path or a file path accessible to Liquibase. Avoid depending on which directory the command is invoked from if pipelines or developers may run from different locations.

An easily controlled approach is to always run commands from the repository root:

```bash
liquibase \
  --search-path=src/main/resources \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  validate

liquibase \
  --search-path=src/main/resources \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  status --verbose

liquibase \
  --search-path=src/main/resources \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  update-sql
```

These commands use the same root changelog and the same search path. `validate` checks changelog validity; `status --verbose` reports unapplied changesets; `update-sql` generates preview SQL for review. Only after reviewing the output and confirming the target database does the pipeline execute `update`.

Default parameters can be configured in `liquibase.properties`, then overridden per environment via CLI arguments or pipeline configuration. Verify the Liquibase version and configuration hierarchy in use, because option names, configuration file locations, and some resource-lookup behaviors can vary across versions.

### 3.2. Running from Spring Boot

With Spring Boot, `spring.liquibase.change-log` identifies the root changelog. When resources live under `src/main/resources`, use a classpath location:

```yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
```

Spring Boot uses Spring's resource-loading mechanism to access files on the classpath. Child changelogs and SQL files must be packaged with the application or placed where the application's resource loader can reach them. Consequently, a configuration that works in an IDE does not prove the executable JAR contains all resources; inspect the built artifact.

If you intentionally store changelogs outside the artifact, Spring supports appropriate resource location prefixes such as `file:` in corresponding configurations. For example:

```yaml
spring:
  liquibase:
    change-log: file:/opt/app/liquibase/db.changelog-master.yaml
```

This is useful when operations teams manage migration files outside the JAR, provided all referenced child changelogs and SQL files also exist in their corresponding locations. You must control file read permissions, changelog versions, and resource synchronization across application hosts.

Do not mix CLI paths with Spring Boot classpath locations without testing. The CLI may run from the repository root and locate files via search path; Spring Boot may read resources packaged inside a JAR. The same root changelog can work in both places if the resource layout and include paths are designed compatibly, though the resource accessor initialization differs somewhat between the two environments.

## 4. Resolving Paths for `include`, `includeAll`, and `sqlFile`

### 4.1. Paths Relative to the Changelog

A changelog can reference an SQL file:

```yaml
databaseChangeLog:
  - changeSet:
      id: 010-backfill-customer-code
      author: platform
      changes:
        - sqlFile:
            path: ../sql/backfill-customer-code.sql
            relativeToChangelogFile: true
            splitStatements: true
            stripComments: true
```

With `relativeToChangelogFile: true`, the SQL path resolves relative to the changelog containing the changeset. If the changelog file is at `db/changelog/changes/customer.yaml`, the path `../sql/backfill-customer-code.sql` points to the `db/changelog/sql` directory in the tree example above. Place the SQL file at the right location and preserve the directory structure in the deployment artifact.

The same rule applies to `include` and `includeAll`. When changelogs are nested across multiple levels, compute paths from the file containing the declaration, not always from the root changelog. Explicitly specifying `relativeToChangelogFile` makes intent clear and reduces reliance on working directory or search path.

### 4.2. Paths Resolved via Search Path

In some setups, paths are not relative to the changelog but resolved by Liquibase via the search path or resource accessor. For example, if the search path includes `database-migrations`, a file can be resolved from that directory using its relative path. This is convenient when resources live outside the application source tree, but it also introduces name collision risks.

If two directories in the search path both contain `db.changelog-master.yaml` or `seed-data.sql`, Liquibase may pick a resource according to the configured search order. This can cause the same command to yield different results on two machines if their search paths differ. Avoid duplicate names for key resources, limit the search path to necessary directories, and keep the configuration order fixed in CI/CD.

### 4.3. SQL, CSV, and Accompanying Resources

Change types like `sqlFile`, `loadData`, or `loadUpdateData` may depend on external files. Not only the root changelog, but every referenced resource must be present in the execution environment. Finding the changelog while missing an SQL or CSV file still causes the migration to fail.

When building the application, verify which files are packaged into the artifact. For a JAR, inspect its contents with an archive listing tool:

```bash
jar tf build/libs/application.jar
```

The actual file paths inside the JAR must match what the classpath resource loader looks up. For CLI runs from the filesystem, verify the files exist in the expected search path and that the process has read permissions.

## 5. Keeping Paths Stable Across Environments

The changelog path can affect the changeset identity stored by Liquibase in `DATABASECHANGELOG`, alongside `id` and `author`. If you change the file location or how it is identified after deployment, Liquibase may treat an existing changeset as a new one because its logical path changed. This can cause already-applied changes to re-execute.

Therefore:

1. Choose one stable root changelog and configure it consistently across CLI, Spring Boot, and CI/CD.
2. Keep the changelog directory structure and accompanying SQL files stable after deployment.
3. Use clear relative paths for child files, preferring `relativeToChangelogFile: true` when resources reside in the same changelog tree.
4. Avoid generic filenames likely to collide across multiple search path entries.
5. If moving a changelog is unavoidable, assess the impact on logical paths and use `logicalFilePath` according to your Liquibase version's guidance to preserve changeset identity where appropriate.
6. Never directly edit `DATABASECHANGELOG` history merely to mask path issues.

`logicalFilePath` lets you declare a logical path used to identify changesets independently of physical location in certain cases. Plan and test such changes on a test database before broad rollout; never arbitrarily alter logical paths on already-deployed changelogs without evaluating existing history.

## 6. Configuring per Environment Without Duplicating Changelogs

Typically, development, test, staging, and production environments should share the exact same changelog set. Connection details, default schemas, contexts, labels, and operational options are configured per environment. For example, Spring Boot can load profile-based configurations:

```yaml
# application.yml
spring:
  liquibase:
    change-log: classpath:/db/changelog/db.changelog-master.yaml

---
# application-test.yml
spring:
  liquibase:
    enabled: true
    contexts: test

---
# application-prod.yml
spring:
  liquibase:
    enabled: true
    contexts: production
```

Profile configurations are illustrative only. Ensure foundational schema-creation changesets are not accidentally excluded from an environment by a context or label while dependent changesets still run. Connection details and secrets should be injected from the deployment environment.

In CI/CD, maintain a dedicated migration step or a clearly controlled job. That step uses the exact changelog artifact, the right connection settings, and the same path resolution rules as the verification step. The pipeline can execute:

1. Verify the root changelog file exists in the workspace or artifact.
2. Verify all referenced child files and SQL/CSV files are present.
3. Run `liquibase validate`.
4. Run `liquibase status --verbose` to inspect pending changesets.
5. Run `liquibase update-sql` to generate preview SQL.
6. Review the SQL, then run `liquibase update` against the target database.
7. Verify history in `DATABASECHANGELOG` and inspect the schema post-migration.

Crucially, every step must use the same root changelog and the same path resolution rules. If `validate` runs from the repository root while `update` runs from a subdirectory with a different search path, earlier validation results no longer represent the deployment command.

## 7. Common Errors and How to Resolve Them

| Symptom | Common Cause | Investigation and Resolution |
|---|---|---|
| Root changelog not found | Wrong `--changelog-file`, wrong `change-log`, working directory, or search path | Print the effective command configuration, verify the file exists, and check the execution directory |
| Works in IDE but fails in JAR | Resources not packaged or path still contains `src/main/resources` | List JAR contents and fix the path to be relative to classpath root |
| Root found but child changelog missing | `include` points to the wrong location or `relativeToChangelogFile` is missing/incorrect | Check directory layout, path relative to the declaring file, and search path |
| SQL/CSV file not found | Referenced file missing from artifact or incorrect path | Check `sqlFile`, `loadData`, `relativeToChangelogFile`, and read permissions |
| CLI and Spring Boot find different files | Search path and classpath differ or duplicate filenames exist | Narrow the search path, standardize resource paths, and inspect the artifact |
| Works locally but fails in CI | Differences in working directory, case sensitivity, or absolute paths | Run pipeline from a defined working directory and use environment-compatible paths |
| Old changesets detected as new after moving files | Logical path changed | Inspect `DATABASECHANGELOG` and plan appropriate use of `logicalFilePath` |
| Child changelog exists but `includeAll` does not load as expected | Wrong scan directory or file filter/format mismatch | Check path, file structure, scan rules, and Liquibase logs |

When diagnosing, identify the exact environment Liquibase is running in, the actual root changelog, how search path or classpath is configured, and which specific file is missing. Do not fix errors by blindly adding many directories to the search path or copying the same changelog into multiple places; doing so masks the root cause and creates divergent behavior across environments.

## 8. Pre-Migration Checklist

- [ ] Selected one exact root changelog and configured it clearly in CLI or Spring Boot.
- [ ] Classpath paths start from the root of packaged resources, without `src/main/resources`.
- [ ] Search path contains only required directories in a stable order.
- [ ] All `include`, `includeAll`, `sqlFile`, and `loadData` references point to existing resources.
- [ ] Confirmed whether paths are relative to the changelog or resolved via search path.
- [ ] Directory structure and resource files are fully packaged in the artifact.
- [ ] CLI, Spring Boot, and CI/CD use the same changelog set and path resolution rules.
- [ ] Evaluated logical path impact before moving or renaming changelogs.
- [ ] Ran `validate`, `status`, and `update-sql` before applying to the target database.
- [ ] Verified target database, context, label, and environment connection details.

When the root changelog, classpath, and search path are clearly defined, Liquibase can reliably locate all migration resources from developer workstations to CI/CD and Spring Boot. Stable path structure also preserves changeset identity in deployment history, reduces environment-specific errors, and makes verification and rollback far more trustworthy.

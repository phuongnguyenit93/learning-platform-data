# Relative Paths, Classpath Resources, and Changelog Packaging in Liquibase

In the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, we learn to manage schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; and we practice verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. A critical foundation for all of these activities is that **Liquibase must locate the exact changelog and every resource referenced by the changelog**, whether run from a developer machine, a CI job, or a packaged JAR file.

Wrong paths can prevent an application from starting, cause a changeset not to be found, or worse, cause Liquibase to treat an old changeset as a new changeset because its *identifier path* changed. This lesson clearly distinguishes filesystem paths, relative paths, Java classpath resources, and logical changeset identity; then it builds a changelog structure portable from local development to deployment artifacts.

## 1. Understanding Four Common Path Types

| Concept | Example | Role |
|---|---|---|
| Filesystem path | `src/main/resources/db/changelog/master.yaml` | Locates the file in source code on a developer machine or CI workspace |
| Changelog-relative path | `changes/001-create-customer.yaml` | Allows a changelog to locate child files based on its own position |
| Classpath resource path | `db/changelog/master.yaml` | Locates resources visible to the Java classloader or Liquibase ResourceAccessor, including inside JARs |
| Path used for changeset identification | `db/changelog/changes/001-create-customer.yaml` | Contributes to historical identity alongside `id` and `author`; can be stabilized with `logicalFilePath` |

Do not conflate these four representations. For instance, `src/main/resources` is a **project source directory**, yet after compilation its contents are normally copied to the **classpath root**. Consequently, the source file `src/main/resources/db/changelog/master.yaml` will be looked up as `db/changelog/master.yaml` inside the packaged Java application.

A rule you can apply immediately: **the parent changelog needs a stable path, child files should be referenced relative to the parent changelog, and logical changeset names must remain stable across packaging targets**.

## 2. Placing Changelogs in a Packageable Structure

Example Java/Spring Boot project:

```text
my-app/
├── pom.xml
└── src/
    └── main/
        ├── java/
        │   └── ...
        └── resources/
            ├── application.yml
            └── db/
                └── changelog/
                    ├── master.yaml
                    ├── changes/
                    │   ├── 001-create-customer.yaml
                    │   ├── 002-add-customer-email.yaml
                    │   └── 003-create-customer-index.yaml
                    └── sql/
                        └── customer-email-index.sql
```

In this example, master's resource name on the classpath is `db/changelog/master.yaml`. The file `changes/001-create-customer.yaml` sits inside the `changes` sibling folder relative to the directory containing `master.yaml`. When packaging the application under standard configuration, both YAML and SQL files in `src/main/resources` must be included in runtime resources.

Why arrange things this way?

1. Changelogs sit in the runtime resource area, independent of Java source code directories.
2. Changesets are split into small files, easy to review and less prone to conflicts when multiple team members collaborate.
3. Supporting SQL files have a clear home and travel with the artifact.
4. The exact same changelog set can be tested via the CLI and run in Spring Boot when path configurations align.

If the project uses Gradle, the default resource directory is still typically `src/main/resources`. With a custom layout, inspect your build configuration to make sure resources are genuinely copied into outputs and packages. Never assume a file present in source code is automatically included in the artifact.

## 3. Referencing Child Files with `include`

The following master file explicitly declares the execution order of each child changelog:

```yaml
databaseChangeLog:
  - include:
      file: changes/001-create-customer.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/002-add-customer-email.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/003-create-customer-index.yaml
      relativeToChangelogFile: true
```

The `relativeToChangelogFile: true` attribute is key. If master is at `db/changelog/master.yaml`, Liquibase looks up `changes/001-create-customer.yaml` relative to master's location—namely the resource `db/changelog/changes/001-create-customer.yaml`. This allows files to move together with their parent folder without editing every include whenever the CLI working directory changes.

Without `relativeToChangelogFile` enabled, filenames may be resolved against locations in the *search path* or ResourceAccessor configured for Liquibase. Results depend on how the tool is invoked and which roots are supplied. An include that appears to work in an IDE can fail in CI due to a different working directory or classpath. Check resource-lookup rules for your exact Liquibase version when relying on default values.

Note: `relativeToChangelogFile` controls how **child files are located**. It does not alter table locations in the database, select a schema, or act as a mechanism to bypass checksums.

### 3.1. Standalone Changeset File Examples

Contents of `db/changelog/changes/001-create-customer.yaml`:

```yaml
databaseChangeLog:
  - changeSet:
      id: 001-create-customer
      author: database-team
      logicalFilePath: db/changelog/changes/001-create-customer.yaml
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
      rollback:
        - dropTable:
            tableName: customer
```

Contents of `db/changelog/changes/002-add-customer-email.yaml`:

```yaml
databaseChangeLog:
  - changeSet:
      id: 002-add-customer-email
      author: database-team
      logicalFilePath: db/changelog/changes/002-add-customer-email.yaml
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: email
                  type: VARCHAR(255)
      rollback:
        - dropColumn:
            tableName: customer
            columnName: email
```

In this example, `logicalFilePath` is set consistently from the start to establish a stable logical path. This is useful when the same changelog may run from `src/main/resources`, from the classpath, or from a packaged artifact. However, if your system has already deployed changesets previously, **do not arbitrarily change `logicalFilePath`**: first inspect the filenames currently stored in `DATABASECHANGELOG` and plan compatibility with existing history.

`include` fits best when changeset order needs explicit review or when critical dependencies exist across changesets, such as creating a table before adding columns, foreign keys, or indexes.

### 3.2. Avoiding Absolute Paths and Overusing `../`

The following reference styles quickly become fragile to maintain:

```yaml
# Tied to a single machine's local filesystem path
file: /home/developer/project/src/main/resources/db/changelog/changes/001.yaml

# Fragile if directories move or module structure changes
file: ../../../../../db/changelog/changes/001.yaml
```

Absolute paths on Windows also introduce drive letters and different separators than Linux. Always use `/` in resource paths and keep changelogs and their child files together as one cohesive tree. If you must reference a file outside that tree, define explicit roots supplied to ResourceAccessor or the search path and document the technical reason rather than chaining long `../` segments.

## 4. Using `includeAll` When Managing Many Files

When each team member creates a new migration file, you can instruct Liquibase to read changelogs from a directory:

```yaml
databaseChangeLog:
  - includeAll:
      path: changes/
      relativeToChangelogFile: true
```

With the layout above, Liquibase locates matching resources under `db/changelog/changes/`. This reduces edits to master whenever a new file is added. However, read order is usually determined by resource name; therefore, standardize on sequential prefixes such as `001-`, `002-`, `003-`, and avoid names that sort unexpectedly like `1-`, `10-`, `2-`.

Comparing `include` and `includeAll`:

| Criterion | `include` | `includeAll` |
|---|---|---|
| Ordering | Follows declaration order in master | Follows Liquibase resource sorting, typically by name |
| Adding files | Must add matching include entry | Eligible resources in directory may load automatically |
| Dependency control | Easy to spot in code review | Requires strict naming rules and checks |
| Packaging | Referenced file must exist in artifact or search root | Entire directory and all eligible files must exist in artifact |
| Risk | Typo in filename or missing include | Unintentionally loading unwanted files, unintended order, directory scanning differences across packaging formats |

If using `includeAll`, store only actual runnable changelogs in that directory; never mix in sample docs, temp files, experimental changelogs, or uncontrolled generated files. For nested directory structures, verify directory traversal behavior for your Liquibase version to avoid discovering a file multiple times.

An easily overlooked detail: Liquibase does not re-run already-recorded changesets simply to match filename order after a team inserts a new file into the middle of the list. If a new migration depends on a specific order, name it sequentially along the release stream rather than inserting files backward and expecting deployed environments to rewrite history. For critical dependency chains, explicit `include` declarations are usually easier to govern.

## 5. SQL Files Referenced via `sqlFile` Also Need Valid Paths

A changeset can invoke SQL stored in a separate file, such as for a DBMS-specific index. With a changeset stored at `db/changelog/changes/003-create-customer-index.yaml`, if you write:

```yaml
databaseChangeLog:
  - changeSet:
      id: 003-create-customer-index
      author: database-team
      dbms: postgresql
      logicalFilePath: db/changelog/changes/003-create-customer-index.yaml
      changes:
        - sqlFile:
            path: ../sql/customer-email-index.sql
            relativeToChangelogFile: true
            splitStatements: true
      rollback:
        - sql:
            sql: DROP INDEX IF EXISTS idx_customer_email
```

Then `../sql/customer-email-index.sql` resolves from the directory containing **changeset file 003**—i.e., `db/changelog/changes/`—over to `db/changelog/sql/`. Example SQL inside the referenced file:

```sql
CREATE INDEX idx_customer_email ON customer (email);
```

Unlike `include`, `sqlFile` loads SQL statements to execute as a change. That SQL file must exist in the runtime artifact. If YAML is packaged while the SQL file is left out, validate/update will fail due to the missing resource. DBMS-specific SQL must be verified on the exact database engine and server version; manual rollbacks must be tested on an isolated database before reaching shared environments.

This example uses a short `../` because SQL and changesets sit in sibling folders within the same changelog tree. To avoid traversing up a parent directory altogether, you can place SQL alongside the changeset file and reference `customer-email-index.sql`, as long as project packaging conventions remain clear.

## 6. What Is the Java Classpath and How Does Liquibase Locate Resources?

The classpath is the set of locations Java uses to find classes and resources at runtime. Those locations can be compiled output directories, a JAR file, or a set of multiple JARs. Spring Boot normally packages the contents of `src/main/resources` onto the runtime classpath, so:

```text
In source:      src/main/resources/db/changelog/master.yaml
On classpath:   db/changelog/master.yaml
In Boot JAR:    BOOT-INF/classes/db/changelog/master.yaml
```

In a Spring Boot application, the standard root changelog configuration is:

```yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/master.yaml
```

The `classpath:` prefix here is Spring's resource location syntax, telling Spring to locate the **root changelog** among classpath resources. Inside the changelog, continue using `changes/...` paths and `relativeToChangelogFile: true` per Liquibase rules. Do not assume you should prepend `classpath:` to every `include.file` value: Spring's root property resolution syntax differs from Liquibase's ResourceAccessor mechanism for child files.

Once Spring Boot initializes Liquibase, it uses a resource accessor suitable for the runtime environment. For Spring Boot executable JARs, the classloader and resource loader must be able to read master as well as all nested includes, SQL files, and changelogs. If you embed Liquibase programmatically or build a custom launcher outside Spring Boot defaults, you must supply an appropriate ResourceAccessor; merely having a resource on the classpath does not guarantee custom Liquibase invocations will locate it automatically.

Never use `src/main/resources` in `spring.liquibase.change-log` for a packaged application. The source directory does not necessarily exist inside a container or on a production host.

## 7. Running the CLI While Resources Still Live on the Filesystem

When running the Liquibase CLI directly from a repository, a simple option is specifying the root file via its source-tree path:

```bash
liquibase --changelog-file=src/main/resources/db/changelog/master.yaml validate
liquibase --changelog-file=src/main/resources/db/changelog/master.yaml update-sql
```

This example assumes you are in the project root directory and have a JDBC driver plus connection settings via CLI flags, a defaults file, or environment variables. With `relativeToChangelogFile: true`, includes resolve based on master's location regardless of where child files sit relative to the CLI's working directory.

The CLI and Spring Boot can see the same content under different resource names: the CLI starts from `src/main/resources/...`, while Spring Boot typically starts from `db/changelog/...`. Because changeset identity ties into filename, **never alternate between both runners against a real database without verifying history first**. Set a stable `logicalFilePath` early on or normalize the root/search path so changelog names stay identical across environments. If the project already has history, check `FILENAME` in `DATABASECHANGELOG` before switching execution mechanisms.

Some Liquibase versions support configuring search paths so the CLI treats `src/main/resources` or an unpacked artifact directory as the lookup root. Illustrative example:

```bash
liquibase --search-path=src/main/resources \
  --changelog-file=db/changelog/master.yaml validate
```

Check `liquibase --help` and CLI docs for your exact version to confirm supported flag names and placement. The goal is aligning the CLI to the same `db/changelog/master.yaml` resource name that Spring Boot uses while keeping child relative references intact.

## 8. Packaging Changelogs into JARs, Docker, and CI/CD Artifacts

A deployed application normally no longer carries repository source directories. That is why classpath-based layouts are more reliable than absolute developer-machine paths.

### 8.1. Inspecting Resources Inside a JAR

For a Spring Boot JAR application, an illustrative list of required entries is:

```text
BOOT-INF/classes/application.yml
BOOT-INF/classes/db/changelog/master.yaml
BOOT-INF/classes/db/changelog/changes/001-create-customer.yaml
BOOT-INF/classes/db/changelog/changes/002-add-customer-email.yaml
BOOT-INF/classes/db/changelog/changes/003-create-customer-index.yaml
BOOT-INF/classes/db/changelog/sql/customer-email-index.sql
```

You can inspect entries after building with the JDK `jar` tool, for example:

```bash
jar tf target/my-app.jar
```

Output directory and artifact names vary depending on Maven, Gradle, or packaging plugins. Use the command strictly to verify the built JAR's actual contents rather than assuming sample artifact names match yours. In a Spring Boot executable JAR, resources typically sit under `BOOT-INF/classes`; in a plain library JAR, resources may live at the JAR root.

If a YAML file exists in source yet is missing from the JAR, check resource filtering rules, include/exclude patterns, source sets, and resource-copy steps. For SQL files, also verify resource copying does not unintentionally alter file contents or line endings.

### 8.2. Docker and Working Directory

When running `java -jar` inside a container, classpath resources are loaded from the artifact, so changing `WORKDIR` normally does not affect `classpath:db/changelog/master.yaml`. Conversely, if a startup script invokes the CLI with `src/main/resources/...`, the container might not contain that path. When running a standalone CLI inside a container, copy the changelog or mount the changelog artifact and configure the search path explicitly.

In CI/CD, source layout, post-build paths, and artifact distribution must align:

```text
Git repository
   |
   v
Build: copy src/main/resources -> classes
   |
   v
Package: JAR / container image / migration artifact
   |
   v
Deploy: resource loader + JDBC -> database
```

When separating migrations into an independent deployment job, you can package changelogs into a dedicated artifact and point the CLI at that artifact. If changelogs reside in a dependency JAR or across multiple modules, ensure the proper JAR is placed on the Liquibase process classpath and use resource names that do not collide with other modules.

### 8.3. Edge Cases to Watch Out For

- **Executable JAR with nested libraries**: accessing resources inside nested JARs depends on launcher and ResourceAccessor behavior; verify in the final packaged artifact, not only from an IDE.
- **Changelogs inside dependency JARs**: two dependencies might accidentally share the same resource path, allowing one resource to shadow another. Use module-scoped namespaces, such as `db/changelog/customer/...`.
- **Native images or non-JAR packaging**: some runtimes require explicit resource-inclusion configuration. Verify directly on the actual packaged format.
- **Loading files via absolute OS paths**: this creates a dependency on host/container filesystem layout; if required, manage the path as part of deployment configuration.

## 9. Paths Are Also Part of Migration History

Liquibase normally identifies a changeset via the triplet **`id` + `author` + changelog file path**. The `DATABASECHANGELOG` table records these fields along with execution status and checksum. Two changesets sharing the same `id` and `author` yet discovered via two different paths can be treated as two distinct changesets.

Suppose the initial deployment recorded:

```text
ID:       001-create-customer
AUTHOR:   database-team
FILENAME: src/main/resources/db/changelog/changes/001-create-customer.yaml
```

Later, after switching to a Spring Boot JAR, if Liquibase sees the file as `db/changelog/changes/001-create-customer.yaml`, it may fail to match the existing row in `DATABASECHANGELOG`. As a result, it may attempt to recreate an existing table or raise migration-state errors.

The `logicalFilePath` attribute lets you declare a stable logical filename for changeset identification independent of physical file location. For new projects, set this value consistently on changesets shared between CLI and application runners. For already-deployed projects, follow these steps before moving files or switching execution tools:

1. Query `ID`, `AUTHOR`, `FILENAME`, and `MD5SUM` in `DATABASECHANGELOG` across every environment.
2. Determine the exact identifier set recorded when the changesets originally ran.
3. Preserve the logical name matching recorded history when configuring `logicalFilePath`; never arbitrarily switch to a new name just because a directory changed.
4. Run `validate`, `status`, and SQL preview against a database copy containing real history.
5. Only switch packaging or paths once you confirm Liquibase does not treat old changesets as new ones.

Checksums verify whether stored changeset content still matches history. They are **not** a mechanism that automatically merges differently named files into one changeset. Changing a path can affect identity even when SQL content is unchanged. Conversely, editing the content of an already-executed changeset can cause checksum errors even when the path stays identical.

If you need to extend schema or fix data in a deployed system, create a new changeset. Never drop `DATABASECHANGELOG`, clear checksums wholesale, or manually edit metadata to bypass path errors without first investigating the root cause and preparing a compatibility plan.

## 10. Path Rules Across Multiple Environments

| Aspect | Local | CI/CD | Spring Boot JAR |
|---|---|---|---|
| Master | File under `src/main/resources` or explicit search root | Checked-out or distributed file/artifact | `classpath:db/changelog/master.yaml` |
| Child files | Relative paths from master | Same reviewed relative layout | Classpath resources resolved from master |
| JDBC URL and credentials | Local config, private secrets | Job secrets | Application environment/secret manager |
| Changeset identity | Stable `id`, `author`, `logicalFilePath` | Preserve exact identifiers | Preserve exact identifiers |
| Verification | `validate`, SQL preview, test rollback | Verify artifact and run migration tests | Verify runtime reads packaged resources |

Changelog paths are part of application logic and should remain stable across environments. What varies by environment is mainly connection details, target schema, permissions, deployment contexts/labels, and secrets. You should not maintain different master changelogs per machine just because runner filesystems differ.

In multi-schema or multi-service systems, partition changelogs under clear namespaces. If multiple applications update a shared database, define who owns the schema, the history table, and deployment ordering; avoid letting two different artifacts reuse the same changelog path for incompatible contents.

## 11. Practicing Verification on a Real Execution Path

Before promoting a change into a release, follow this workflow. Sample commands assume the CLI already has valid JDBC connectivity and drivers.

**Step 1 – Verify resources:** confirm master, included files, and SQL files all exist in source as well as the built artifact. For Spring Boot, inspect the JAR layout; for standalone CLI, verify `--changelog-file` and search root.

**Step 2 – Validate the changelog:**

```bash
liquibase --changelog-file=src/main/resources/db/changelog/master.yaml validate
```

**Step 3 – Preview changes:**

```bash
liquibase --changelog-file=src/main/resources/db/changelog/master.yaml update-sql
```

Review the SQL to be executed, changeset order, and affected objects. In shared environments, cross-check against executed changeset history and the rollback plan.

**Step 4 – Run in a test database:**

```bash
liquibase --changelog-file=src/main/resources/db/changelog/master.yaml update
```

**Step 5 – Inspect history records:**

```sql
SELECT ID, AUTHOR, FILENAME, EXECTYPE, MD5SUM
FROM DATABASECHANGELOG
ORDER BY ORDEREXECUTED;
```

In PostgreSQL, unquoted column and table names are normally case-insensitive in SQL expressions. On other DBMSs, pay attention to naming rules and which schema holds the metadata tables. Compare `FILENAME` against expected values; this check is critical if initial runs used the CLI and later runs switch to Spring Boot.

**Step 6 – Run the same changelog from the artifact:** against the same migrated test database, start the packaged JAR in a production-like environment or run the packaged migration job. No previously executed changeset should be detected as new. If discrepancies appear, stop deployment and inspect physical paths plus `logicalFilePath` before touching metadata.

## 12. Diagnosing Path and Packaging Errors

| Symptom | Cause to Check | Appropriate Fix |
|---|---|---|
| Master not found | `changeLogFile`/`spring.liquibase.change-log` uses wrong root | Check working directory, classpath, or artifact contents |
| File in `include` not found | Missing `relativeToChangelogFile`, wrong relative path, file not copied | Compare master and child positions; set `relativeToChangelogFile: true` intentionally |
| CLI works but JAR fails | Changelog outside resources, SQL file excluded, or loader cannot read nested resource | Inspect actual JAR entries and how ResourceAccessor is initialized |
| `includeAll` misses or duplicates files | Directory lookup discrepancy, unpackaged files, overlapping layout | Inspect resource tree and search config; consider explicit `include` |
| New run tries to recreate old table | Renamed file/path or running from a different search root changed identity | Compare `FILENAME` in `DATABASECHANGELOG`, determine compatible `logicalFilePath` |
| Checksum error after moving file | Changeset content changed, or logical name/history mismatch | Compare original changeset, logical path, and current release; do not arbitrarily alter metadata |
| A different changelog gets loaded | Multiple dependency JARs share identical resource path | Use distinct resource namespaces; inspect actual classpath and artifacts |
| Works locally but fails in container | Different `WORKDIR`, mount, or hostname; source files absent in image | Use classpath resources or copy migration artifact with explicit root |

When troubleshooting, distinguish three questions: *is the file inside the artifact?*, *did ResourceAccessor find the right file?*, and *under what logical name is the file recognized?*. The first belongs to build/packaging, the second to resource-lookup configuration, and the third to migration history consistency.

## 13. Practical Conventions for Development Teams

A short set of rules prevents most incidents:

- Keep runtime changelogs inside a packaged resource directory, typically `src/main/resources/db/changelog/`.
- Use `include` with `relativeToChangelogFile: true` when explicit deployment order is desired; if using `includeAll`, agree on naming rules and maintain stable ordering.
- Use relative paths, `/` separators, and consistent resource names across Windows, Linux, containers, and JARs.
- Track `id`, `author`, logical filename, and checksum; never alter identifiers of already-executed changesets.
- Intentionally set `logicalFilePath` early if the same changelog set will run via multiple resource root types.
- Package every `.yaml`, `.xml`, `.json`, formatted SQL, or referenced SQL file into the deployable artifact; verify by listing entries in the JAR or container.
- Keep secrets, JDBC URLs, and environment configuration outside changelogs; never hardcode personal machine paths or credentials inside migration files.
- Before every deployment, run `validate`, review planned SQL, and test from a production-like artifact including existing database history.

**Conclusion:** Paths in Liquibase serve both to locate resources and to anchor the historical identity of changesets. Designing changelogs in a packageable classpath layout, referencing child files relative to parent files, and preserving logical names across environments are prerequisites for migrations, checksums, rollbacks, and deployment history in `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` to operate reliably.

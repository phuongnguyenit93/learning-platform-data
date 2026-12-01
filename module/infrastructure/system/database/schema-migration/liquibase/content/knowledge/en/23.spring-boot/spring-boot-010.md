# Packaging and Verifying Changelog Paths Inside a JAR

A Liquibase changelog can run fine on a developer's workstation yet fail once the Spring Boot application is packaged into a JAR. The root cause is often not SQL, but **missing resources in the artifact, paths resolving differently than in the IDE, filename casing mismatches, or child files placed in the wrong classpath location**.

In a Spring Boot application, changelogs, included files, SQL scripts, CSVs, and related migration resources must be packaged as one unified bundle. When running from an executable JAR, resources reside inside the archive rather than as loose files in the working directory. Therefore, never design changelogs relying on absolute workstation paths or assume a classpath resource is always a filesystem file openable via `File`.

This lesson belongs to the **Spring Boot** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The overall module goal is to master managing schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson focuses on organizing resources, declaring classpath changelogs, resolving relative paths for `include`/`sqlFile`/`loadData`, inspecting JAR contents, and verifying the application runs migrations from the released artifact.

## 1. Why Does a Changelog Work in the IDE Yet Fail in a JAR?

When running an application from an IDE, the classpath typically includes compiled resource output directories, for example:

~~~text
target/classes/
  application.properties
  db/
    changelog/
      db.changelog-master.yaml
      changes/
        001-create-customer.yaml
      sql/
        create-customer-view.sql
      data/
        countries.csv
~~~

Or with a Gradle build, processed resources may reside under:

~~~text
build/resources/main/
  db/changelog/...
~~~

When packaged as a Spring Boot executable JAR, application resources are placed inside the archive under:

~~~text
application.jar
  BOOT-INF/
    classes/
      application.properties
      db/
        changelog/
          db.changelog-master.yaml
          changes/
            001-create-customer.yaml
          sql/
            create-customer-view.sql
          data/
            countries.csv
    lib/
      liquibase-core-<version>.jar
      ...
~~~

This introduces several differences:

- Paths relative to the terminal's working directory may no longer hold.
- A classpath resource inside a JAR does not necessarily have a standard filesystem path.
- Indirectly referenced SQL or CSV files may be omitted from the artifact even though the root changelog is present.
- Windows is often case-insensitive for paths, whereas Linux/container environments are case-sensitive.
- The IDE might read the latest resources in the build directory while the running JAR is an older artifact.
- A file included via relative path can resolve differently if a child changelog moves.

Therefore, verifying "it runs in the IDE" is not enough. You must test **the exact JAR that will be deployed**.

## 2. Recommended Resource Directory Structure

A simple, easy-to-verify structure:

~~~text
src/
  main/
    resources/
      application.yml
      db/
        changelog/
          db.changelog-master.yaml
          changes/
            001-create-customer.yaml
            002-add-customer-email.yaml
            003-create-customer-view.yaml
          sql/
            create-customer-view.sql
            drop-customer-view.sql
          data/
            countries.csv
~~~

Roles:

- **db.changelog-master.yaml**: the root changelog Spring Boot configures Liquibase to load.
- **changes/**: child changelogs containing changesets grouped by feature or version.
- **sql/**: SQL scripts invoked by `sqlFile` or corresponding rollbacks.
- **data/**: CSV files for `loadData`/`loadUpdateData` if the project uses seed data.
- **application.yml**: datasource and Liquibase configuration per environment.

Folder names do not have to match the example verbatim. What matters is:

1. All required resources reside under a source resource root packaged by the build tool.
2. Paths inside changelogs match the actual layout.
3. Included files, SQL, CSVs, and rollback files are checked alongside the root changelog.
4. Names and paths remain stable after changesets have been deployed.

Do not place changelogs in the Java source directory assuming the build tool will automatically copy them to the classpath. Under standard defaults, the application resource directory is `src/main/resources`.

## 3. Configuring the Root Changelog via Classpath

In Spring Boot, Liquibase configuration can explicitly declare the changelog path:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
~~~

Or in `application.properties`:

~~~properties
spring.liquibase.enabled=true
spring.liquibase.change-log=classpath:/db/changelog/db.changelog-master.yaml
~~~

The `change-log` property defines the root resource Spring Boot passes to Liquibase integration. The **classpath:** prefix indicates a resource on the application classpath rather than a relative path tied to the current working directory.

Notes:

- Use an absolute classpath path starting from the resource root, such as `/db/changelog/...`.
- Filenames must match exact spelling and casing.
- Do not include the `src/main/resources` prefix in classpath paths; that folder is the source root, not part of the resource name.
- Never use developer workstation paths such as `C:\work\project\src\main\resources\...` in runtime configs.
- If varying the root changelog across profiles, verify every profile's target resource is packaged.

Spring Boot typically defaults the changelog path to `classpath:/db/changelog/db.changelog-master.yaml`, though projects should declare it explicitly when controlling structure. Check documentation for your Spring Boot version if configuration has been customized.

## 4. Distinguishing classpath:, file:, and Relative Paths

Three resource reference styles carry different semantics.

| Reference Type | Example | Where Resource Is Loaded | Best Fit |
|---|---|---|---|
| Classpath | `classpath:/db/changelog/master.yaml` | Application/JAR classpath | Changelogs packaged with the application |
| File URL | `file:/opt/app/changelog/master.yaml` | Runtime host filesystem | Resources mounted outside the JAR |
| Relative path | `db/changelog/master.yaml` | Depends on resource accessor and resolution config | Only when resolution rules are explicitly defined |

For changelogs inside an executable JAR, prefer classpath resources. A `file:` URL can fit when infrastructure intentionally mounts changelogs outside the artifact, but those external files must be deployed and version-controlled as a separate artifact/dependency.

**Never mix both models without good reason.** For example, placing the root changelog on the classpath while pointing an SQL file at a path relative to the container's working directory. That might pass in an IDE where the working directory happens to match, then fail under `systemd`, Kubernetes, or another working directory.

Additionally, never assume every classpath resource can be converted to `java.io.File` or `java.nio.file.Path`. Inside a JAR, resources are read via a resource accessor or stream. Custom application code reading resources should use Spring `Resource`/`ResourceLoader` or equivalent APIs rather than forcing `jar:` URLs into filesystem paths.

## 5. Including Child Changelogs with relativeToChangelogFile

The root changelog can include multiple child files:

~~~yaml
databaseChangeLog:
  - include:
      file: changes/001-create-customer.yaml
      relativeToChangelogFile: true

  - include:
      file: changes/002-add-customer-email.yaml
      relativeToChangelogFile: true
~~~

Given the layout in Section 2, files are resolved relative to the changelog containing the include. When `db.changelog-master.yaml` is in `db/changelog`, `changes/001-create-customer.yaml` resolves to `db/changelog/changes/001-create-customer.yaml`.

Advantages of `relativeToChangelogFile`:

- Paths are anchored to the changelog's location, independent of where the terminal launches.
- Entire changelog directory trees can move together while keeping relative paths intact.
- Easy to review when child files are grouped by function.
- Reduces risk of differences between IDE, CLI, and JAR.

If `relativeToChangelogFile` is omitted or set to `false`, resolution depends on search path/resource accessor and runtime config. Never rely on accidental IDE behavior; declare it explicitly so readers know where files are resolved from.

### 5.1. Multi-Level Includes

A child changelog can include further changelogs:

~~~yaml
databaseChangeLog:
  - include:
      file: customer/001-create-customer.yaml
      relativeToChangelogFile: true
  - include:
      file: order/001-create-order.yaml
      relativeToChangelogFile: true
~~~

If the parent file lives inside `changes`, relative paths must be computed from that parent file. With deep nesting, map out the resource tree and verify every include edge. Never apply the master's relative base blindly to child files.

## 6. sqlFile Paths Inside a JAR

A changeset can invoke an SQL script:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 010-create-customer-view
      author: database-team
      changes:
        - sqlFile:
            path: ../sql/create-customer-view.sql
            relativeToChangelogFile: true
            encoding: UTF-8
            splitStatements: true
            endDelimiter: ";"
      rollback:
        - sqlFile:
            path: ../sql/drop-customer-view.sql
            relativeToChangelogFile: true
            encoding: UTF-8
            splitStatements: true
            endDelimiter: ";"
~~~

Suppose this changelog sits at `db/changelog/changes/010-create-customer-view.yaml` and both SQL files live in `db/changelog/sql`. The `../sql/...` path steps up from `changes` and down into `sql`.

Key attributes to understand:

- **path**: SQL resource path to read.
- **relativeToChangelogFile**: determines whether the path is relative to the changelog declaring `sqlFile`.
- **encoding**: character encoding used to decode SQL content.
- **splitStatements**: whether to split content into multiple SQL statements.
- **endDelimiter**: delimiter used when splitting statements where applicable.

Rollback files are independent resources too. Having the forward SQL file in the JAR does not prove the rollback SQL file is packaged. Verify both.

If SQL contains PL/SQL, PostgreSQL `DO` blocks, function bodies, or custom delimiters, do not assume `splitStatements=true` with semicolons is safe. Test how the parser handles the actual script on the target DBMS.

## 7. CSV Paths in loadData and loadUpdateData

CSV resources must be packaged alongside the changelog:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 020-load-country-reference
      author: database-team
      changes:
        - loadData:
            file: ../data/countries.csv
            relativeToChangelogFile: true
            tableName: country
            encoding: UTF-8
            separator: ","
            quotchar: '"'
            columns:
              - column:
                  header: code
                  name: code
                  type: STRING
              - column:
                  header: name
                  name: name
                  type: STRING
~~~

If the child changelog is under `db/changelog/changes`, `../data/countries.csv` points to `db/changelog/data/countries.csv`.

Common issues:

- CSV exists in source yet is missing from the JAR.
- Header row has a BOM or different encoding.
- File path works on Windows yet fails case checks on Linux.
- CSV sits next to the master while the path is resolved relative to a child changelog.
- The `loadData` changelog is included while the data file is omitted from packaging.
- Another profile uses a different changelog without a matching CSV.

If a CSV holds reference data, keep released files immutable. Update data in subsequent releases via new changesets and new files; never edit an old CSV expecting already-deployed databases to reload it.

## 8. IncludeAll and Packaging Entire Directories

Some projects use `includeAll` to load all changelogs in a directory:

~~~yaml
databaseChangeLog:
  - includeAll:
      path: changes
      relativeToChangelogFile: true
~~~

When using `includeAll`, not just the master file but every child changelog in the directory must be packaged and discoverable by the resource accessor. Points to check:

- Directory is empty or excluded from the artifact.
- A newly added changelog file was not built/packaged.
- Inconsistent filename casing.
- Processing order affects dependencies.
- Non-changelog files (SQL, READMEs, drafts) accidentally sit inside the `includeAll` directory.
- Duplicate resource names exist on the classpath from another dependency JAR.

Use clear ordered filenames and verify `includeAll` behavior on your exact Liquibase version. Never rely on directory display order in an IDE or file explorer. For critical changes, explicit `include` makes ordering and dependencies much clearer to reviewers.

## 9. Packaging Resources with Maven

Maven treats `src/main/resources` as a default resource root, copies contents into output classes, and packages them into the JAR. If a project customizes resource configuration, verify `db/changelog` is not excluded.

Example resource configuration with filtering disabled:

~~~xml
<build>
    <resources>
        <resource>
            <directory>src/main/resources</directory>
            <filtering>false</filtering>
        </resource>
    </resources>
</build>
~~~

This is a minimal example. Projects may need filtering for other config files, but changelogs, SQL, and CSVs should generally be packaged verbatim unless an explicit substitution process is designed.

### 9.1. Why Can Resource Filtering Cause Risks?

Maven resource filtering substitutes placeholders according to build syntax. Liquibase changelogs can also contain placeholders or special character sequences. If filtering modifies files unexpectedly:

- Changelog content inside the JAR differs from source.
- SQL scripts may undergo unwanted string replacement.
- CSV files may be altered or corrupted.
- Changeset checksums or file contents differ across artifacts.
- A migration works in the IDE yet fails when running the JAR.

If filtering is required, cleanly separate filtered and unfiltered resource sets. Never enable filtering across all resources simply because `application.properties` needs variable substitution. Inspect packaged bytes/contents after build and manage placeholders consistently.

## 10. Packaging Resources with Gradle

With the Gradle Java plugin or Spring Boot plugin, `src/main/resources` is normally part of the `main` source set, copied into resources output, and packaged into the JAR.

If the project uses custom `sourceSets`, `processResources`, or exclude patterns, verify they do not strip `db/changelog` or child files. Broad exclude rules like `**/*.sql` or `**/*.csv` can accidentally drop rollback SQL or seed data from the artifact.

Do not put changelogs outside source resources and manually hack classpaths without a solid reason. If using a custom resource directory, declare it in `sourceSets` and verify actual build output.

For Spring Boot executable JARs, the packaging plugin places application classes and resources under `BOOT-INF/classes`. Liquibase/JDBC driver libraries typically sit under `BOOT-INF/lib`. Exact layout can vary by archive format and plugin version; inspect the generated JAR rather than assuming.

## 11. Inspecting Executable JAR Contents

After building the artifact, use a JAR listing tool to verify contents:

~~~bash
jar tf target/application.jar
~~~

On Windows PowerShell, filter changelog resources:

~~~powershell
jar tf target/application.jar | Select-String "BOOT-INF/classes/db/changelog"
~~~

Expected output looks like:

~~~text
BOOT-INF/classes/db/changelog/db.changelog-master.yaml
BOOT-INF/classes/db/changelog/changes/001-create-customer.yaml
BOOT-INF/classes/db/changelog/changes/002-add-customer-email.yaml
BOOT-INF/classes/db/changelog/sql/create-customer-view.sql
BOOT-INF/classes/db/changelog/sql/drop-customer-view.sql
BOOT-INF/classes/db/changelog/data/countries.csv
~~~

If files appear elsewhere, reconcile with classpath settings and changelog paths. Do not check only the master file. Verify every indirectly referenced resource, including rollbacks, CSVs, and files loaded via `includeAll`.

If the artifact is a standard library JAR rather than a Spring Boot executable JAR, internal layout differs; resources may sit at the archive root instead of `BOOT-INF/classes`. Know which JAR format you are inspecting.

### 11.1. Inspecting a Specific Resource

You can extract and read a file inside the archive without unpacking everything:

~~~bash
jar xf target/application.jar BOOT-INF/classes/db/changelog/db.changelog-master.yaml
~~~

This extracts the entry into the working directory. Run this only in an appropriate scratch workspace; never overwrite active source files. In a Spring Boot executable JAR, this targets the entry inside the archive.

Tools like `unzip` can also list or read entries. What matters is verifying the packaged contents themselves, not merely confirming filenames exist.

## 12. Why Avoid Using File or Path for Classpath Resources?

A common mistake in custom Java code:

~~~java
File changelog = new File(
    getClass().getClassLoader()
        .getResource("db/changelog/db.changelog-master.yaml")
        .getFile()
);
~~~

This may work when resources sit in an unpacked `classes` directory, yet fail when packaged inside a JAR because the URL is an archive resource rather than a normal filesystem path. Space encoding, special characters, and nested JARs also break it.

If you need to read a resource in application code:

~~~java
Resource resource = resourceLoader.getResource(
    "classpath:/db/changelog/db.changelog-master.yaml"
);

try (InputStream input = resource.getInputStream()) {
    // Read content from the stream only when truly needed.
}
~~~

This example is for application code using Spring `ResourceLoader`. In standard Spring Boot integration, you rarely need to read changelogs manually in Java; `SpringLiquibase` and Liquibase's resource accessor handle resource lookup. Never write a custom wrapper converting classpath URLs into `File` to hand to Liquibase.

## 13. Filenames, Case Sensitivity, and Path Characters

A path written as:

~~~text
db/changelog/changes/001-create-customer.yaml
~~~

when the actual file is named:

~~~text
db/changelog/changes/001-Create-Customer.yaml
~~~

may go unnoticed on Windows environments, yet fail to locate the file inside a Linux container. Directory names follow the same rule.

Recommended conventions:

- Use consistent lowercase filenames with hyphens.
- Avoid spaces in resource names.
- Never rename deployed changelog files without evaluating changeset identity and `logicalFilePath`.
- Never use Windows backslashes in resource paths; always use `/`.
- Never put drive letters or personal workstation paths in classpath references.
- Verify exact packaged names, especially when building on Windows and running on Linux.

Liquibase identifies changesets by ID, author, and changelog path (unless `logicalFilePath` is configured). Thus, moving or renaming changelogs post-deployment can affect how Liquibase matches history. Keep paths stable or design `logicalFilePath` intentionally from the start.

## 14. Verifying Versions and Dependencies Inside the JAR

An executable JAR needs compatible components:

- Spring Boot runtime.
- Liquibase core.
- JDBC driver for the DBMS.
- Liquibase extensions if changelogs use specialized change types.
- Dependencies needed for resource loading or datasource configuration.

If running a standalone CLI to validate changelogs, the CLI might use a different Liquibase version than the application. A changelog could validate via CLI yet fail inside the running JAR due to parser/extension version differences.

Inspect the dependency tree and manifest/build metadata to confirm actual runtime versions. Use identical Liquibase core/extension versions across testing and production. Do not rely solely on versions declared in the build file; dependency mediation can resolve a different version.

For drivers, verify the JAR contains the right JDBC driver matching the URL scheme. A "no suitable driver" error is a classpath/dependency issue, not a changelog path error.

## 15. Spring Boot Profile Config and Changelog Paths

A project can share one root changelog while varying datasources per profile:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml

---
spring:
  config:
    activate:
      on-profile: test
  datasource:
    url: jdbc:postgresql://localhost:5432/app_test

---
spring:
  config:
    activate:
      on-profile: production
  datasource:
    url: jdbc:postgresql://db-prod:5432/app
~~~

This example only illustrates profile structure; credentials must come from a secret store or secure environment. The changelog path can remain identical across profiles while target databases and privileges differ.

If a profile swaps the root changelog, verify the corresponding file exists inside the JAR. Never use one root changelog in staging while assuming production uses another file that wasn't packaged.

### 15.1. Separating Liquibase Enablement

`spring.liquibase.enabled` can toggle integration per profile. For example, if a pipeline runs migrations via a separate job, the runtime application can skip running migrations at startup. In that case, ensure the separate job completes before the application receives traffic.

Never let a profile accidentally disable Liquibase in production just because a test profile sets it to `false`. Inspect the effective configuration of both the artifact and deployment environment.

## 16. Testing Changelog Resources in the Packaged Application

A test relying solely on the IDE classpath can miss packaging bugs. Include a verification step on the actual packaged artifact:

1. Build the JAR using the project's CI process.
2. List JAR contents and verify the master changelog exists.
3. Verify every referenced include, SQL file, CSV, and rollback file is present.
4. Run the application from the actual JAR against a disposable test database or integration environment.
5. Verify Liquibase locates the changelog, connects to the right DB, and executes expected changesets.
6. Verify `DATABASECHANGELOG`, schema, and data post-migration.
7. Tear down and recreate the test database, then run a fresh install from scratch.
8. Using a database with prior history, run an upgrade test from the previous version.

Example launching the artifact:

~~~bash
java -jar target/application.jar --spring.profiles.active=test
~~~

Run this only against a verified test database. Never run this command with production config during a smoke test.

### 16.1. Integration Tests with Temporary Databases

Use Testcontainers or a dedicated test database to boot the Spring context and verify migrations. Tests should verify not just that the context starts, but also that expected objects and seed data exist accurately.

Conceptual test example:

~~~java
@SpringBootTest
class LiquibasePackagingIT {

    @Autowired
    JdbcTemplate jdbcTemplate;

    @Test
    void migrationCreatesExpectedTable() {
        Integer count = jdbcTemplate.queryForObject(
            "SELECT COUNT(*) FROM information_schema.tables " +
            "WHERE table_name = 'customer'",
            Integer.class
        );

        assertThat(count).isEqualTo(1);
    }
}
~~~

This is an illustrative example; metadata queries should be tailored to your DBMS and schema. If the test uses the same datasource Liquibase runs on before the Spring context finishes, assertions confirm the migration completed. Add assertions for meaningful columns, constraints, indexes, or seed data rather than checking only that one table exists.

## 17. Distinguishing Path Errors from Connection and SQL Errors

When the application reports Liquibase startup failed, do not jump to blaming the changelog syntax. Classify the failure:

| Symptom | Common Cause | How to Check |
|---|---|---|
| Cannot find changelog | Wrong classpath root or file missing from JAR | `jar tf`, check `change-log` property |
| Cannot find included changelog | Wrong relative path or child file excluded from artifact | Check include and matching JAR entry |
| Cannot find SQL file | Wrong `sqlFile` path or missing SQL resource | Check path relative to declaring changelog |
| Cannot find CSV | Wrong `loadData` path or missing CSV | Check resource and encoding |
| Works in IDE, fails on Linux | Case mismatch or working directory assumption | Compare exact paths and artifact contents |
| File exists yet wrong contents | Resource filtering or stale artifact | Read entry inside JAR, compare with source |
| No suitable driver | Missing JDBC driver or dependency issue | Check `BOOT-INF/lib` and dependencies |
| Authentication failed | Wrong secret/profile/datasource | Check target identity and credentials |
| SQL syntax error | DBMS/version or SQL script incompatibility | Inspect SQL statement, driver, and DBMS |
| Checksum mismatch | Deployed changeset was modified | Check artifact/history; never delete history manually |
| Update succeeds yet data missing | `loadData`/changeset skipped or wrong seed path/filter | Check changeset history and query data |

Investigation order:

1. Confirm the JAR belongs to the right release.
2. Verify the root changelog exists inside the JAR.
3. Verify every referenced resource.
4. Check Spring profile and classpath settings.
5. Check Liquibase/driver versions.
6. Check connectivity, privileges, and database identity.
7. Read the failing SQL and `DATABASECHANGELOG` state.
8. Inspect actual schema/data after process failure.

Never edit `DATABASECHANGELOG` or run `clear-checksums` simply because the application cannot find a file.

## 18. Checksums and Resource Immutability After Packaging

Released changelogs and SQL files must be treated as part of an immutable artifact. If source contains one version while the JAR holds another due to resource filtering or a stale build, checksums and migration behavior will diverge from reviewer expectations.

Key principles:

- Promote one built and reviewed artifact across test, staging, and production.
- Never rebuild separately from different sources per environment when identical migration content must be guaranteed.
- Keep deployed changelogs and SQL files immutable.
- Never rename/move executed changesets without an identity management plan.
- To add migrations, create new changesets and package them in a new release.
- Store artifact hashes or resource manifests for traceability.
- If referencing CSV files, version data alongside changesets.

A changeset checksum is not a whole-JAR hash and does not prove every resource in the archive is identical. Checksum checks, history audits, and artifact content verification complement each other.

## 19. Spring Boot Executable JARs, Container Images, and Externalized Resources

In container deployments, the JAR is typically copied into the image and launched with `java -jar`. Verify:

- The image contains the exact JAR built and reviewed by CI.
- No volume mount accidentally shadows the resource directory or changelog settings.
- Profiles and environment variables point to the right datasource.
- If changelogs live inside the JAR, no extra repository source tree needs mounting.
- If SQL/CSV files are mounted outside the JAR, their paths and versions are managed as a separate artifact.
- A read-only filesystem does not block Liquibase from writing logs or needed temp files; read-only changelog resources remain accessible via the resource accessor.

In some systems, teams intentionally mount changelogs outside the image to decouple migration releases from application releases. This is valid if explicitly designed, but versions, checksums, paths, and access permissions must be governed. Never use a `classpath:` path to reference externally mounted filesystem files.

## 20. Hands-On Exercise: Verifying Paths from Source to JAR

Run this on a dedicated Spring Boot project and test database. Never use production.

### Step 1 — Create the Resource Structure

Create a master YAML in `src/main/resources/db/changelog`, a child changelog in `changes`, an SQL script in `sql`, and a CSV in `data`. Use lowercase filenames.

### Step 2 — Configure the Classpath Root

Set `spring.liquibase.change-log` to `classpath:/db/changelog/db.changelog-master.yaml`. Run the application in dev mode to confirm the changelog structure is valid.

### Step 3 — Declare Relative Paths

In the master, include the child changelog with `relativeToChangelogFile=true`. In the child changelog, reference `sqlFile` or `loadData` using corresponding relative paths with `UTF-8` encoding.

### Step 4 — Verify Build Resource Output

After building, confirm all files appear in the resource output directory. Cross-check against source, especially rollback SQL files and CSVs.

### Step 5 — Inspect the Executable JAR

Use `jar tf` to list `BOOT-INF/classes/db/changelog`. Ensure master, includes, SQL, and CSV files are all present. Read key entries to rule out filtering changes or stale artifacts.

### Step 6 — Run the Packaged JAR Directly

Run `java -jar` with the `test` profile and a disposable database datasource. Confirm logs show Liquibase reading the right changelog and applying expected changesets.

### Step 7 — Verify Database State

Query `DATABASECHANGELOG`, inspect tables/columns/indexes, and verify seed data. Confirm rollback files also exist in the JAR even though they weren't invoked during update.

### Step 8 — Simulate a Path Error

Intentionally mismatch casing or temporarily omit a file in a test artifact. Observe the failure, restore the layout, and explain why the IDE might not have caught it.

### Step 9 — Test Upgrade Path

Using a test database already holding the prior version, launch the new JAR and confirm incremental changesets run without re-executing prior history.

Completion criteria: learner can explain classpath resources inside executable JARs, define relative paths for `include`/`sqlFile`/`loadData`, prove all resources exist in the artifact, and execute migrations directly from the JAR on a test database.

## 21. Pre-Release Checklist for JARs Containing Liquibase

| Question | Required Evidence |
|---|---|
| Does `spring.liquibase.change-log` point to the right classpath root? | Effective profile configuration |
| Is the master changelog inside the JAR? | `jar tf` or archive inspection |
| Are all `include`/`includeAll` targets packaged? | Verified entry list and paths |
| Are both forward and rollback SQL files packaged? | Checked every `sqlFile` path |
| Are CSV/`loadData` files inside the artifact? | Checked entry, encoding, and headers |
| Is `relativeToChangelogFile` declared accurately? | Verified parent/child changelog locations |
| Are filenames strictly case-accurate? | Verified on Linux/container |
| Did resource filtering alter contents? | Inspected entry bytes inside JAR vs. source |
| Are Liquibase core, extensions, and JDBC driver versions exact? | Dependency report and `BOOT-INF/lib` |
| Did smoke tests run from the actual executable JAR? | `java -jar` run results on test database |
| Were fresh install and upgrade paths tested? | Results on fresh and legacy databases |
| Are `DATABASECHANGELOG` and schema accurate post-migration? | SQL assertions and logs |
| Is the JAR promoted immutably across environments? | Artifact digest/release identity |
| Are external mounts, if any, managed separately? | Paths, versions, permissions, and rollback plan |
| Are secrets absent from archives and logs? | Inspected configuration and artifact |

**Final principle:** treat changelogs, included files, SQL scripts, rollbacks, and CSVs as one unified release bundle. Place them under the resource root, use `classpath:` for the root changelog, declare relative paths explicitly, and verify every referenced resource inside the executable JAR. Only when the packaged artifact itself runs cleanly against a test database—with verified schema, data, and Liquibase history—does the team have reliable evidence that changelog paths will work in deployment environments.

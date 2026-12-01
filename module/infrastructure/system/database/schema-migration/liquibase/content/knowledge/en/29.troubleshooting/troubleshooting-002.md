# Changelog, Include, or SQL Resource Not Found

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, **Troubleshooting** chapter, errors where a changelog or SQL resource cannot be found typically appear when Liquibase is executed from an environment different from development: it succeeds in the IDE but fails when packaged as a JAR; running via Liquibase CLI finds the master changelog but cannot find an included file; or the changelog loads but the SQL file referenced by sqlFile fails to resolve.

These errors usually relate to **paths and resource resolution mechanisms**. Liquibase can read resources from the filesystem, classpath, or a ResourceAccessor provided by the application. A relative path may be resolved from the current working directory, the directory of the containing changelog, or the classpath root depending on the resource type and configuration. Therefore, a path that works on a developer machine is not guaranteed to work in a container, CI runner, or Spring Boot executable JAR.

This lesson explains how to distinguish the root changelog, include/includeAll files, and SQL files referenced by sqlFile; how to properly understand relativeToChangelogFile; how to organize resources for Spring Boot and the Liquibase CLI; how to inspect packaged resources; and a layered investigation workflow. The goal is to restore valid paths and resource sources so Liquibase can read the full changelog to perform verified migrations, preserve changeset history, and support rollbacks across environments.

## 1. Distinguishing the Three Resource Types

Before fixing the error, identify exactly which type of file Liquibase cannot find.

| Resource Type | Common Declaration | Role |
|---|---|---|
| **Root changelog** | spring.liquibase.change-log, --changelog-file, or Liquibase API configuration | Entry point of the migration chain |
| **Included changelog** | include or includeAll in the master changelog | Loads additional changesets from other files |
| **SQL resource** | sqlFile.path inside a changeset | Reads SQL stored in a separate file for execution |

Example structure:

~~~text
src/main/resources/
└── db/
    └── changelog/
        ├── db.changelog-master.yaml
        ├── changes/
        │   ├── 001-create-customer.yaml
        │   └── 002-create-order.yaml
        └── sql/
            ├── refresh-customer-view.sql
            └── create-order-function.sql
~~~

The master changelog may include two child changelogs; a changeset in 002-create-order.yaml may invoke sqlFile pointing to create-order-function.sql. When an error occurs, determine which file is missing:

- Cannot open db.changelog-master.yaml: check the entry-point configuration and classpath/filesystem.
- Master opens but reports 001-create-customer.yaml not found: check the include declaration.
- Child changelog opens but reports create-order-function.sql not found: check sqlFile.path.
- All files load but SQL fails with a syntax error: that is an SQL execution error, no longer a resource resolution error.

Proper classification prevents mistakenly changing spring.liquibase.change-log when the real fault lies in a deeply nested SQL file.

## 2. Where Does Liquibase Resolve Resources From?

Liquibase uses a resource access mechanism to locate changelogs and supporting files. Sources can include:

- **Filesystem**: paths to files on the host or inside a container.
- **Classpath**: resources packaged inside the application or located in a classpath directory.
- **Integration platform ResourceAccessor**: Spring Boot or another runtime provides how resources are read.
- **Search path**: a list of additional locations supported by certain Liquibase execution modes/versions.

A path like db/changelog/db.changelog-master.yaml can resolve differently depending on whether it runs from the classpath or filesystem. You cannot determine the search source just by looking at the path string.

### 2.1. Filesystem Path

A filesystem path points to a physical file. For example:

~~~text
/opt/app/config/db.changelog-master.yaml
C:\deploy\liquibase\db.changelog-master.yaml
~~~

Absolute paths depend less on the working directory, but depend on whether the file is deployed to the exact location on the machine/container. If relative paths are used, the result typically depends on the working directory or the tool's resolution rules.

A command run from the repository root may find db/changelog/master.yaml; the same command run from the scripts/ folder may fail to find it. Therefore, record the **actual working directory of the process**, rather than inferring it from the terminal location the developer sees.

### 2.2. Classpath Resource

In a Java application, resources under src/main/resources are usually placed onto the classpath during build. For example:

~~~text
src/main/resources/db/changelog/db.changelog-master.yaml
~~~

is referenced in Spring Boot via:

~~~yaml
spring:
  liquibase:
    change-log: classpath:db/changelog/db.changelog-master.yaml
~~~

classpath: indicates the resource is located via the application's classloader/ResourceAccessor. In an executable JAR, resources reside inside the archive; they do not necessarily exist as physical files that can be opened with a standard File object.

Consequently, custom code or scripts handling changelogs via filesystem paths may work when run from an IDE but fail inside a JAR. With Spring Boot integration, use classpath resources and APIs compatible with ResourceAccessor instead of assuming a resource always has an absolute file path.

### 2.3. Containers and Packaged Runtimes

Inside a container, the filesystem differs from a developer's machine. Paths like the following only have meaning if files are actually copied or mounted into the image/container:

~~~text
/app/config/db/changelog/master.yaml
/run/config/db/changelog/
~~~

If the changelog is inside the JAR, it does not need to be mounted again as an external file. If the changelog is external to the JAR, the Dockerfile or volume mount must place the files at the exact path referenced by the runtime configuration.

Inspect from **inside the exact container** running the application or migration job. A file existing on the host does not prove the container can see it.

## 3. Understanding relativeToChangelogFile

A common source of errors is confusing an include file's relative path with a path relative to the directory where the command is executed.

The relativeToChangelogFile attribute specifies that the resource path is resolved relative to the changelog file declaring it. When set to true, the path is typically resolved from the location of the changelog containing the declaration; when disabled, resource resolution uses Liquibase's/ResourceAccessor's lookup mechanism per runtime configuration.

Example:

~~~text
db/changelog/
├── db.changelog-master.yaml
├── changes/
│   ├── 001-create-customer.yaml
│   └── 002-create-order.yaml
└── sql/
    └── create-order-function.sql
~~~

Master changelog:

~~~yaml
databaseChangeLog:
  - include:
      file: changes/001-create-customer.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/002-create-order.yaml
      relativeToChangelogFile: true
~~~

Child changelog changes/002-create-order.yaml:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "ORD-020-create-function"
      author: "platform"
      changes:
        - sqlFile:
            path: ../sql/create-order-function.sql
            relativeToChangelogFile: true
            splitStatements: false
~~~

In this example, ../sql/create-order-function.sql is resolved from the directory containing the child changelog changes/. If you move the child changelog to another folder without updating the path, the resource will no longer be at that relative location.

### 3.1. Calculating Paths at Each Level

Resolve the path starting from the file containing the declaration:

1. Identify the loaded root changelog file.
2. Open the include declaration inside that file.
3. Check the relativeToChangelogFile value.
4. Resolve the path from the directory of the changelog containing the include if relative is enabled.
5. For child changelogs, repeat the process for any include or sqlFile inside them.
6. Verify the filename and letter case on the actual filesystem/runtime.

Do not calculate every path from the master changelog if the declaration resides in a child file. Each include level can have its own relative location.

### 3.2. When to Use relativeToChangelogFile: true?

Consider enabling it when:

- Files are organized in a clearly structured directory tree.
- Child changelogs and supporting SQL are placed side by side or in relative subdirectories.
- You want to move an entire changelog directory without depending on the working directory.
- The same changelog is run from an IDE, CLI, or Spring Boot and paths should follow file locations.

However, the resource must still exist in the classpath/filesystem provided by the runtime. relativeToChangelogFile does not automatically package files into a JAR, mount files into a container, or fix misspelled paths.

## 4. Configuring the Root Changelog in Spring Boot

For resources located under src/main/resources, the typical configuration is:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
~~~

Points to verify:

- The property name is spring.liquibase.change-log.
- The resource path starts from the classpath root, without adding src/main/resources to the string.
- The file actually resides under src/main/resources/db/changelog/.
- The filename and extension match the actual file.
- Build resource configuration does not exclude the db/ folder from the artifact.
- The runtime is executing the newly built JAR/version.
- If multiple application profiles exist, another profile does not override change-log to an old path.

Common incorrect example:

~~~yaml
spring:
  liquibase:
    change-log: classpath:src/main/resources/db/changelog/db.changelog-master.yaml
~~~

src/main/resources is a path in the source tree, not a classpath resource prefix. During the build, the contents of this folder are placed at the root of the classpath/archive; thus, the configuration is typically classpath:db/changelog/db.changelog-master.yaml.

### 4.1. Default Paths and Explicit Configuration

Spring Boot has default values for the changelog in some configurations/versions, but projects should explicitly set spring.liquibase.change-log when using a custom structure. Explicit configuration helps reviewers and operators know the exact entry point.

Do not assume a file exists just because the application starts in one environment. A profile might disable Liquibase or select a different datasource. Check the startup logs and confirm the changelog was actually loaded.

### 4.2. Multiple Datasources

If the application has multiple datasources, Liquibase may need a dedicated datasource specified. Check:

- Which URL and datasource Liquibase is using.
- Which datasource JPA/repositories are using.
- Whether the changelog is loaded from the right classpath.
- Whether the two datasources target the intended database/schema by design.
- Whether the ResourceAccessor is created by Spring Boot auto-configuration or custom configuration.

Errors connecting to a different database are often mistaken for changelog errors; conversely, a missing changelog file cannot be fixed by changing the JDBC URL.

## 5. Running the Liquibase CLI from the Filesystem

When running the Liquibase CLI, the entry point is typically passed via the --changelog-file option or the corresponding configuration for your CLI version:

~~~bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  --url=jdbc:postgresql://localhost:5432/appdb \
  --username=liquibase_migrator \
  validate
~~~

This is an illustrative example. The path db/changelog/... is resolved according to the CLI/resource accessor and search path configuration of the version in use. Running from the repository root may find it; running from another directory requires checking the working directory or passing the appropriate path.

Do not pass real passwords on the command line, as they can be exposed in shell history, process arguments, or logs. Provide credentials via a secret manager, environment variables, or the Liquibase CLI's secure mechanisms.

### 5.1. Distinguishing --changelog-file and spring.liquibase.change-log

| Execution Method | Configuration Point |
|---|---|
| Spring Boot auto-configuration | spring.liquibase.change-log |
| Liquibase CLI | --changelog-file or corresponding CLI config |
| Custom Liquibase API | ResourceAccessor and changelog path passed to the API |

Do not copy Spring Boot's classpath: configuration verbatim to the CLI if the CLI does not use the same ResourceAccessor. Conversely, do not use filesystem paths that only exist on the build machine in a Spring Boot executable JAR configuration.

### 5.2. Working Directory and Search Path

When the CLI cannot find a changelog, record:

- The full invoked command with secrets removed/redacted.
- The actual working directory.
- The changelog file value.
- The search path and loaded defaults file.
- The Liquibase CLI version.
- The user running the command and file read permissions.

Some Liquibase versions support a search path to add resource lookup locations. Syntax, precedence, and parameter passing can vary by version; check liquibase --help and documentation for your exact runtime. Search path only helps Liquibase search existing locations; it does not fix a file missing from an artifact.

## 6. Handling Include Not Finding a Child Changelog

An include declaration:

~~~yaml
databaseChangeLog:
  - include:
      file: changes/001-create-customer.yaml
      relativeToChangelogFile: true
~~~

Common causes:

1. Filename is off by one character or has the wrong extension.
2. File is located in a different folder than the declared path.
3. relativeToChangelogFile does not match how the paths are structured.
4. Child changelog was not packaged into the classpath/JAR.
5. Filename has different casing than declared.
6. Working directory or search path differs across environments.
7. Changelog was moved without updating the include.
8. File was excluded from build resources or missing in the container image.

### 6.1. Example of Valid Structure and Path

Structure:

~~~text
src/main/resources/db/changelog/
├── db.changelog-master.yaml
└── changes/
    └── customer.yaml
~~~

Master:

~~~yaml
databaseChangeLog:
  - include:
      file: changes/customer.yaml
      relativeToChangelogFile: true
~~~

Do not write src/main/resources/db/changelog/changes/customer.yaml when the master is loaded from the classpath and the path is resolved relative to the changelog. That is a source-tree path, not a relative location inside the resource tree.

### 6.2. Nested Includes

For example, master includes features/customer/customer.yaml; the customer file then includes changes/create-table.yaml. The second path is resolved relative to customer.yaml if relativeToChangelogFile: true is enabled on that include.

When investigating, draw the resource tree:

~~~text
db.changelog-master.yaml
  └── features/customer/customer.yaml
        └── changes/create-table.yaml
~~~

Verify every include edge. A valid path in the master does not guarantee paths inside child changelogs are also valid.

### 6.3. Changelog Format and File Extensions

Liquibase supports multiple changelog formats such as XML, YAML, JSON, and formatted SQL depending on version/features. The filename and format must match the actual content. For example, a YAML file mistakenly named .xml can trigger a parser error after the file is found; that is a format recognition error, not a missing file.

If logs state the parser cannot read the content, check format, encoding, and syntax. If logs state the resource does not exist, focus on path and packaging first.

## 7. Handling includeAll and Changelog Directories

includeAll loads changelogs inside a directory according to Liquibase rules. For example:

~~~yaml
databaseChangeLog:
  - includeAll:
      path: changes/
      relativeToChangelogFile: true
~~~

Check:

- Whether the changes/ directory exists in the resource tree.
- Whether the files inside use formats recognized by Liquibase.
- Whether temporary, backup, or non-changelog files were accidentally placed in the folder.
- Whether the include order is stable across versions and configurations.
- Whether filters/comparators exclude or sort files unexpectedly.
- Whether child files contain their own include or sqlFile paths that need verification.

includeAll does not mean every file in the repository will be loaded. It scans the specified directory scope according to resource accessor rules. Do not place helper SQL files or notes inside a scanned changelog folder unless you want Liquibase to evaluate them as changelogs.

### 7.1. File Ordering and Dependencies

If a table-creation changeset must run before a foreign-key changeset, ensure the include ordering is deterministic. You can use numerically prefixed filenames or a configured comparator, but verify the actual behavior of your Liquibase version.

If ordering is critical for a release, explicit includes are usually easier to review than includeAll. Do not rely on filenames as a substitute for preconditions and dependency testing.

## 8. Handling sqlFile Not Finding an SQL File

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "DB-040-create-report-view"
      author: "platform"
      changes:
        - sqlFile:
            path: sql/create-report-view.sql
            relativeToChangelogFile: true
            encoding: UTF-8
            splitStatements: true
            stripComments: false
~~~

If the changeset resides in db/changelog/reports/reporting.yaml, the relative path is calculated from that changelog file's location. Confirm sql/create-report-view.sql exists at that corresponding relative location.

### 8.1. Common Causes

- The SQL file is not in the expected directory.
- The path was calculated from the master changelog instead of the child changelog containing sqlFile.
- relativeToChangelogFile is not enabled even though the path is written relative to the child file.
- The SQL file was not copied into src/main/resources or the artifact.
- The filename differs in letter case.
- The container did not mount the external SQL directory outside the JAR.
- The SQL file was renamed without updating the path.
- encoding does not match the file content; after finding the file, character errors may occur.
- A script contains complex delimiters/procedures, but splitStatements or endDelimiter is misconfigured.

### 8.2. Separating File Lookup Errors from SQL Execution Errors

| Message/Symptom | Layer to Check |
|---|---|
| Resource/file not found | path, classpath, filesystem, packaging |
| Access denied / permission denied | File read or mount permissions |
| Unsupported encoding / garbled characters | Encoding and file content |
| SQL syntax error | SQL content, dialect, and DBMS version |
| Statements split incorrectly | splitStatements, endDelimiter, executor |
| SQL runs but object does not appear | Target schema, privileges, transaction, or SQL logic |

Do not change splitStatements to fix a missing file error. Liquibase must be able to read the file before it can parse or execute the SQL statements inside it.

### 8.3. Procedures and Delimiters

Files containing procedures/functions can have multiple semicolons inside the body. Choose splitStatements, endDelimiter, and executor based on the DBMS, driver, and script type. This is an SQL content processing issue after the resource has been found.

When logs clearly state sqlFile was not found, resolve the path first. When logs already display the SQL statement or report an error at a specific SQL line, the resource has been loaded and you should switch to diagnosing the content.

## 9. File Exists in Source but Not in the JAR

A classic issue: the developer sees the file under src/main/resources/db/changelog/ and runs it successfully in the IDE, but when deploying the executable JAR, Liquibase reports it cannot be found.

Possible causes:

- Build resource filters/excludes dropped .sql files or the db/changelog folder.
- File lies outside src/main/resources and is not declared as a resource.
- File exists only in test resources, which the runtime application does not package.
- Filename has casing differences; Windows filesystems are case-insensitive unlike Linux.
- An older build artifact was deployed instead of the new one.
- A multi-module build copies resources from a module not included as a runtime dependency.
- The Docker image contains a different JAR than the one inspected on the build machine.

### 9.1. Inspecting Artifact Contents

For an executable JAR, you can inspect the entry list using an appropriate archive/JDK tool, for example:

~~~bash
jar tf application.jar
~~~

Look for entries:

~~~text
BOOT-INF/classes/db/changelog/db.changelog-master.yaml
BOOT-INF/classes/db/changelog/changes/001-create-customer.yaml
BOOT-INF/classes/db/changelog/sql/create-order-function.sql
~~~

The exact entry names depend on the packaging format. What needs confirmation is that the master, child changelogs, and supporting SQL files are all present in the runtime artifact.

If an entry is missing, fix the build resource configuration or source file location and rebuild the artifact. If the entry is present yet Liquibase cannot find it, check the classpath path, ResourceAccessor, letter case, and changelog configuration.

Do not change the runtime path to point back to the source tree on the build machine. Production must run from packaged resources or explicitly mounted files.

### 9.2. Multi-Module Projects

In multi-module projects, changelogs may reside in a dedicated migration module or the application module. Ensure that resource module is included in runtime classpath dependencies. A file present in module A's JAR is not automatically present in runtime module B's JAR unless dependencies or packaging include it.

Inspect the dependency graph and the final deployed artifact, not just the module holding the changelog.

## 10. Case Sensitivity and Path Differences Between Windows and Linux

Windows typically uses a case-insensitive filesystem by default, whereas Linux is usually case-sensitive. Therefore:

~~~text
changes/CreateCustomer.yaml
changes/createcustomer.yaml
changes/create-customer.yaml
~~~

may be treated as the same name in some Windows environments, yet are three distinct names on Linux.

Similar errors happen with .YAML versus .yaml, SQL/ versus sql/, Customer.sql versus customer.sql, hyphens, underscores and spaces, and backslashes versus forward slashes.

In changelogs, always use **forward slashes /** for resource paths for portability. Do not use absolute Windows paths in changelogs shared with Linux/containers/CI.

For example:

~~~yaml
- include:
    file: changes/customer.yaml
    relativeToChangelogFile: true
~~~

is generally more portable than:

~~~yaml
- include:
    file: changes\customer.yaml
    relativeToChangelogFile: true
~~~

Do not rename files solely by case on a case-insensitive filesystem without checking Git. Git may not track case-only renames as the developer expects. Use canonical names, commit explicit renames clearly, and verify in a Linux environment.

## 11. File Read Permissions and Container Mounts

If the file exists at the exact path yet Liquibase reports it cannot be read, check permissions:

- The user running the JVM/CLI has read permissions on the file.
- Parent directories have traverse (execute) permissions.
- The mounted file is not mounted in a way that causes read errors or is absent inside the container.
- A volume mount does not shadow the resource directory inside the image with an empty directory.
- SELinux/AppArmor or runtime policies do not block access if enforced by the platform.
- Secret/config volumes have proper permissions and ownership.

An easily overlooked scenario:

~~~text
Image:
  /app/config/db/changelog/master.yaml
  /app/config/db/changelog/changes/customer.yaml

Runtime volume mount:
  empty mount at /app/config/db/changelog/
~~~

A volume mount can obscure content already baked into the image. On the host or image layer the files exist, yet the process only sees the mounted contents. Inspect the filesystem from inside the container.

Do not grant read permissions across the entire filesystem to fix a permission error. Grant only minimal permissions to the directories and files Liquibase needs.

## 12. Encoding and Characters in Resources

Once a file is found, Liquibase must still read its content using the right encoding. For Markdown/YAML/SQL saved as UTF-8, keep encoding consistent across editor, build, and runtime.

For sqlFile, you can explicitly specify:

~~~yaml
- sqlFile:
    path: sql/backfill-customer-name.sql
    relativeToChangelogFile: true
    encoding: UTF-8
~~~

Signs of encoding errors differ from missing file errors:

- Vietnamese or special characters become garbled.
- Parser reports invalid characters.
- SQL literals are altered.
- File has a BOM or an unexpected encoding.

Verify the byte/file encoding and the encoding attribute if supported. Do not change encodings blindly, as that can corrupt literal data or alter checksums of already-released changesets.

## 13. Changing Changelog Paths and logicalFilePath

Moving a changelog after it has been deployed can affect changeset identity. Liquibase records changesets by an identifier tuple consisting of ID, author, and the changelog's logical file path. If the path changes without preserving the logical path, Liquibase may treat the changeset as a brand new change.

Distinguish:

- **Resource path**: the physical location where Liquibase needs to read the file.
- **Logical file path**: the logical identifier used to recognize the changeset in deployment history.

These two concepts are related but not identical. Do not add logicalFilePath to fix a resource-not-found error; it neither creates files nor fixes physical locations. Only adjust the logical path when you have a history-preservation plan, have tested against a database with an existing DATABASECHANGELOG, and understand your Liquibase version's behavior.

When moving a changelog directory:

1. Record both old and new resource paths.
2. Update all affected include and sqlFile paths.
3. Determine which environments have already deployed the changesets.
4. Preserve logical identity appropriately for your version.
5. Run tests against a database containing history.
6. Compare DATABASECHANGELOG before and after.

Do not rename files/paths and then delete DATABASECHANGELOG to force migrations to re-run.

## 14. Reading Logs and Identifying the Failing Resource

Error messages usually indicate the resource type or path Liquibase was trying to locate. Collect log segments containing:

- Configured root changelog.
- Resource path currently being resolved.
- Involved include file or SQL file.
- Root exception class and deepest cause.
- Working directory, classpath, or search path if available.
- Liquibase version and launch method.

Example message groups:

| Message Group | Interpretation | Investigation Direction |
|---|---|---|
| Cannot find/read changelog | Failed to load entry point | change-log/changelog-file config and resource root |
| Include file not found | Master readable, child did not resolve | Include path and location of the containing changelog |
| SQL file not found | Changeset parsed, SQL file did not resolve | sqlFile.path, relative flag, and packaging |
| Unsupported file format/parser error | Resource found, invalid format/syntax | Extension, YAML/XML/JSON/formatted SQL, and encoding |
| Access denied | Path resolved, no read permission | User, ACL, mount, and policy |
| SQL exception | File loaded, SQL failed during execution | Dialect, schema, DB privileges, and SQL content |

Enabling debug logs can reveal the resource lookup process, but detailed logs may also contain environment information. Redact credentials, tokens, and sensitive details before sharing logs.

### 14.1. Recording a Reproducible Execution Profile

When comparing IDE, CLI, and JAR, record the same set of details:

| Attribute | IDE | CLI | Spring Boot JAR |
|---|---|---|---|
| Entry point | Classpath or filesystem | --changelog-file | spring.liquibase.change-log |
| Working directory | IDE run config | CLI execution directory | Process/container directory |
| Resource source | IDE classpath | Filesystem/search path | JAR classpath or mount |
| Runtime | IDE classpath | Liquibase CLI version | JAR, Spring Boot, Liquibase |
| Supporting SQL | IDE resources | Filesystem/resource accessor | JAR resource or mount |

Change only one factor per test. For instance, keep the artifact and DB constant while changing how resources resolve; or keep the execution method constant and check if the artifact contains the file.

## 15. Step-by-Step Diagnostic Workflow

When encountering a missing changelog, include, or SQL error, proceed in order:

### Step 1 — Identify the Missing File

Read the root exception to find the resource name. Classify whether it is the master changelog, an include, an includeAll directory, or an sqlFile. Do not edit every path at once.

### Step 2 — Confirm the Entry Point

Check spring.liquibase.change-log, --changelog-file, or API configuration. Determine whether the source is classpath or filesystem. Confirm the active profile actually loaded the expected configuration.

### Step 3 — Confirm the File Exists in the Runtime Source

- Filesystem: verify the path from the exact working directory/container.
- Classpath: verify the file under the resource root or inside the JAR.
- Container: inspect the file and mounts from inside the container.
- Multi-module: check that the resource module is on the runtime classpath.

### Step 4 — Recalculate Relative Paths

Open the changelog containing the include/sqlFile declaration. Check relativeToChangelogFile. Calculate the path from the exact directory of the file containing the declaration, not by default from the master.

### Step 5 — Check Filenames and Permissions

Compare character by character, including extension, letter case, and `/` separators. Verify the runtime user has read permissions on the file and parent directories.

### Step 6 — Check Packaging

If running a JAR, confirm all child changelogs and SQL files are inside the artifact. If running the CLI, verify the search path/working directory. If running a container, verify the image/volumes are right.

### Step 7 — Run Validation and SQL Preview

Once resource resolution succeeds, run validate to check changelog structure. Use update-sql or the equivalent command for your version to inspect expected SQL on the target DBMS. This is the next check after locating the resources.

### Step 8 — Test Against an Appropriate Database

Test update on a temporary database or approved integration environment. Inspect DATABASECHANGELOG, logs, and schema. Never use production to test path fixes.

### Step 9 — Verify History After Fixing Paths

If you only fixed a resource path while preserving logical identity, confirm old changesets do not re-run. If you moved already-released files, inspect logicalFilePath and DATABASECHANGELOG carefully.

## 16. Portable Resource Organization Example for Spring Boot

A clean structure:

~~~text
src/main/resources/
└── db/
    └── changelog/
        ├── db.changelog-master.yaml
        ├── changes/
        │   ├── 001-create-customer.yaml
        │   └── 002-create-order.yaml
        └── sql/
            ├── create-customer-view.sql
            └── create-order-function.sql
~~~

Master changelog:

~~~yaml
databaseChangeLog:
  - include:
      file: changes/001-create-customer.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/002-create-order.yaml
      relativeToChangelogFile: true
~~~

Child changelog referencing SQL:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "ORD-030-create-order-function"
      author: "platform"
      changes:
        - sqlFile:
            path: ../sql/create-order-function.sql
            relativeToChangelogFile: true
            encoding: UTF-8
            splitStatements: false
            stripComments: false
~~~

Spring Boot configuration:

~~~yaml
spring:
  liquibase:
    change-log: classpath:db/changelog/db.changelog-master.yaml
~~~

In this structure, the master path starts from the classpath root; include paths are resolved from the master because relativeToChangelogFile is enabled; sqlFile paths are resolved from the child changelog under changes/. All resources must be packaged into the runtime classpath.

### 16.1. When SQL Must Reside Outside the JAR

You can place changelogs or SQL in a configuration directory outside the application, such as mounted at /opt/app/liquibase/. In that case, configure an explicit filesystem path and ensure the directory is deployed alongside the release artifact.

Make a consistent architectural decision:

- **Packaged with the application**: easily guarantees code and changelog versions stay in sync.
- **Resources external to the JAR**: flexible for separate deployments, but requires controlled versioning, checksums/artifacts, and mount paths.

Do not mix both models without documenting clearly which files reside inside the JAR and which come from the filesystem.

## 17. Common Errors and Remedies

| Symptom | Possible Cause | Remedy |
|---|---|---|
| Works in IDE, JAR cannot find master | Resource not packaged or using filesystem path | Inspect JAR and use classpath resource |
| Master found, include missing | Relative path miscalculated or child file excluded from artifact | Check include.file and packaging |
| Child changelog found, sqlFile missing | Path calculated from wrong changelog or SQL not packaged | Check sqlFile.path and relativeToChangelogFile |
| Works on Windows, fails on Linux | Letter case or path separator mismatch | Standardize filenames and use `/` |
| CLI works from root, fails from scripts | Working directory changed | Pass explicit path or standardize working directory/search path |
| Container reports missing file despite existing on host | File not copied/mounted or mount shadows image contents | Inspect filesystem inside the container |
| IncludeAll loads unexpected files | Extra files in folder or unstable ordering | Narrow folder scope, filter, or use explicit includes |
| Parser error after file is found | Wrong format or invalid YAML/XML | Check extension, syntax, and encoding |
| SQL file readable but delimiter error | Procedure split into multiple statements | Configure appropriate splitStatements/endDelimiter |
| Permission denied | Runtime user lacks read rights on file/directory | Grant minimal permissions and check mount |
| Changesets re-run after moving files | Logical file path changed | Investigate and preserve logical identity |
| Liquibase loads wrong master | Profile or config override picks another entry point | Check effective configuration and startup logs |

## 18. Hands-On Lab: Fixing an sqlFile Error in a Spring Boot JAR

**Context:** The application runs on a developer machine, but when deploying the JAR, Liquibase reports it cannot find create-order-function.sql.

### Step 1 — Identify the Missing Resource

Logs indicate changeset ORD-030-create-order-function cannot resolve the SQL file. Both the master changelog and child changelog loaded, so the entry point is not the cause.

### Step 2 — Check Source Structure

Confirm the structure:

~~~text
src/main/resources/db/changelog/
├── db.changelog-master.yaml
├── changes/
│   └── order.yaml
└── sql/
    └── create-order-function.sql
~~~

### Step 3 — Check the Path in the Child Changelog

If order.yaml is inside changes/, the relative path must go up one level and then into sql/:

~~~yaml
- sqlFile:
    path: ../sql/create-order-function.sql
    relativeToChangelogFile: true
    splitStatements: false
~~~

If the path is currently sql/create-order-function.sql with the relative flag enabled, Liquibase will search under changes/sql/, not db/changelog/sql/.

### Step 4 — Inspect the JAR

Use an archive tool to confirm the JAR contains the entry BOOT-INF/classes/db/changelog/sql/create-order-function.sql. If missing, fix resource packaging or file placement in source and build a new artifact.

### Step 5 — Check Runtime

Confirm the deployment is running the exact new artifact. If using containers, verify the image digest/tag and ensure no volume mount shadows the resource directory.

### Step 6 — Validate and Test Migration

Run validate on the new artifact; inspect SQL preview and test update against a temporary database of the right DBMS. Verify the changeset is recorded in DATABASECHANGELOG and the function is created in the right schema.

### Step 7 — Preserve History

If only fixing the path of a never-executed changeset, verify its checksum and identifier before release. If the changeset already ran in another environment, do not arbitrarily alter its content/path in a way that makes Liquibase treat it as a new changeset; evaluate logicalFilePath and add remedial changesets when needed.

## 19. Pre-Release Checklist

- Identified whether the missing resource is the master changelog, include/includeAll, or sqlFile?
- Spring Boot/CLI/API entry point explicitly configured?
- Does classpath: point from the classpath root without containing src/main/resources?
- Does the file actually exist in source resources or the runtime filesystem?
- Is each include/sqlFile path calculated from the exact changelog file containing it?
- Does relativeToChangelogFile match the folder organization?
- Are all child changelogs and supporting SQL files packaged in the JAR or properly mounted?
- Does the multi-module runtime classpath include the migration resource module?
- Do casing, extensions, and `/` separators match on Linux?
- Are the Liquibase CLI working directory/search path documented?
- Can the container see the files from inside the runtime?
- Are file and parent directory read permissions correct?
- Is encoding consistent across YAML/SQL files?
- Does includeAll avoid scanning backup files, helper SQL, or unintended files?
- Distinguished resource resolution errors from parser errors and SQL execution errors?
- If moving changelogs, have logicalFilePath and DATABASECHANGELOG been evaluated?
- Is the deployed artifact the one that was tested?
- Have validate and SQL preview been run after fixing resources?
- Has the migration been tested on a temporary database of the right DBMS?
- Are logs redacted before sharing, containing no secrets?

**Conclusion:** When Liquibase reports a changelog, include, or SQL file cannot be found, pinpoint exactly which resource is missing and where the runtime looks for it. Distinguish classpath from filesystem, resolve relativeToChangelogFile from the exact changelog containing the declaration, verify include/includeAll and sqlFile.path, and confirm the resource is in the JAR/container with proper read permissions. When it works in an IDE but fails in CLI or production, compare the working directory, classpath, search path, and actual artifact. Fixing resource paths properly while preserving changeset identity enables Liquibase to continue managing schemas, checksums, and deployment history consistently across environments.

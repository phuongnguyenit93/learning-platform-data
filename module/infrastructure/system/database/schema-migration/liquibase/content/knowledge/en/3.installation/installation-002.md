# Installing the CLI and Checking the Active Version

## 1. Purpose and Role of the Liquibase CLI

The Liquibase CLI (Command Line Interface) is a command-line tool for working directly with changelogs and databases. Through the CLI, developers or pipelines can inspect configuration, check migration status, validate changelogs, generate preview SQL, apply changesets, and perform deployment history management tasks.

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, learners need to understand how to manage schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history, as well as practice verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. Installing the CLI and verifying the exact version is the preparatory step so those operations can be repeated and controlled.

A properly working toolchain requires multiple components working together:

- **Liquibase CLI**: the program that accepts commands and orchestrates migrations.
- **Java Runtime**: the environment that executes the Liquibase CLI in distributions requiring Java. The compatible Java version depends on the Liquibase version.
- **JDBC driver**: the library that enables Liquibase to connect to a DBMS such as PostgreSQL, MySQL, Oracle, or SQL Server.
- **Connection and changelog configuration**: specifies the target database, migration account, and changelog file to process.
- **Access permissions**: the account must have sufficient privileges for the planned changes and be managed securely.

Running the CLI version check command only confirms that the Liquibase executable can be invoked. It does not prove that Java, the JDBC driver, connection details, database permissions, or the changelog are all working properly. Each layer must be verified in order.

## 2. Choosing the Right Installation Method

There are several common ways to use Liquibase:

| Usage Method | When It Fits | What to Control |
|---|---|---|
| Install Liquibase CLI from the official distribution package | Development on a personal machine, build machine, or admin host | Choose the right version, extract into a stable directory, and configure PATH |
| Install via the operating system's package manager | Teams with centralized software management processes | Verify the package source, actual version, and version pinning/locking mechanism |
| Run Liquibase with Docker | When a consistent runtime environment across developer machines and CI is desired | Pin the image tag, mount the changelog and driver, and pass secrets securely |
| Use Liquibase via Maven, Gradle, or Spring Boot | Java projects that tie migrations to the build process or application startup | Distinguish plugin versions, the Liquibase library, and the standalone CLI |

For those new to the CLI, the easiest approach to observe is downloading the appropriate Liquibase package from the official distribution page, extracting it, and running it directly. Package managers and Docker are also suitable, provided you know which version they supply and which binary is actually invoked.

Do not download software from untrusted sources. Verify the version, checksum, or digital signature if the vendor publishes verification details for the download package. In enterprise environments, use software sources approved by your organization.

## 3. Pre-Installation Checks

### 3.1. Identifying the Operating System and Architecture

Choose the correct installation package for Windows, macOS, or Linux and your machine's architecture. Do not extract a package built for one operating system into another environment and expect its launch scripts to be compatible.

On Windows, you can check the OS version with:

~~~powershell
Get-ComputerInfo | Select-Object WindowsProductName, WindowsVersion, OsArchitecture
~~~

On macOS or Linux:

~~~bash
uname -s
uname -m
~~~

This information is useful when picking the right distribution package and troubleshooting architecture-related errors.

### 3.2. Checking Java

Java-based Liquibase CLI releases require a compatible Java Runtime. Check the Java installation currently recognized by the shell:

~~~bash
java -version
~~~

This also works on Windows PowerShell:

~~~powershell
java -version
~~~

If you see a "command not found" error for `java`, Java may not be installed or the directory containing `java` is not on PATH. If Java is installed, inspect `JAVA_HOME` and `PATH` to ensure the terminal is using the right Java version.

Java version requirements vary by Liquibase version and distribution type. Cross-check the compatibility matrix in the documentation for the exact Liquibase version you plan to install; do not assume every Liquibase release runs on the same Java version. When a machine has multiple JDKs, explicitly select the one used for the CLI and re-verify in a new terminal.

### 3.3. Preparing the JDBC Driver and DBMS Details

Liquibase requires a matching JDBC driver to communicate with the database. Some packages or integrations may already bundle the required driver; if not, download the driver matching your DBMS and compatible version, then declare it on the classpath according to your distribution's instructions.

Examples of common driver names:

| DBMS | Commonly Used JDBC Driver |
|---|---|
| PostgreSQL | PostgreSQL JDBC Driver |
| MySQL | MySQL Connector/J |
| Oracle Database | Oracle JDBC Driver |
| Microsoft SQL Server | Microsoft JDBC Driver for SQL Server |

Do not confuse a JDBC driver with a Liquibase extension. A driver provides JDBC connectivity to a DBMS; an extension adds to or extends Liquibase's behavior. Both must be compatible with the version and environment in use.

Prepare the connection URL, schema name if needed, migration account, and granted privileges in advance. The account running migrations typically requires DDL privileges and may need data read/write privileges. Do not default to using the runtime application account or a full superuser account when a more appropriately scoped account can be provisioned.

## 4. Installing Liquibase CLI from a Distribution Package

### 4.1. Downloading and Extracting

1. Open the official Liquibase download page and select the version, operating system, architecture, and edition that match your project.
2. Read the release notes to learn about notable changes, Java requirements, configuration changes, and compatibility issues.
3. Download the distribution package and verify its checksum or signature if available.
4. Extract it to a stable directory that is easy to manage for access permissions and upgrades.
5. Locate the directory containing the Liquibase executable script. Windows packages typically include a `.bat` script; Unix-like packages typically include an executable script named `liquibase`.

Example directory layout on Windows:

~~~text
C:\tools\
  liquibase\
    liquibase.bat
    lib\
    ...
~~~

Example layout on Linux:

~~~text
/opt/liquibase/
  liquibase
  lib/
  ...
~~~

These are only example installation locations. The actual structure depends on the downloaded package. Do not move the script away from its accompanying library directories if the packaging expects them to reside side by side.

### 4.2. Configuring PATH

PATH lets you invoke Liquibase from any working directory. Add the directory containing the executable script to PATH, not the path to the script file itself.

On Windows, you can open Environment Variables in System Properties and add the installation directory to the user or system PATH per machine policy. After updating it, close the old terminal and open a new terminal to reload environment variables.

Check the program location:

~~~powershell
Get-Command liquibase -All
where.exe liquibase
~~~

On macOS or Linux:

~~~bash
command -v liquibase
type -a liquibase
~~~

If you do not want to modify the system-wide PATH, you can invoke the script using its full path. On Windows, for example:

~~~powershell
& 'C:\tools\liquibase\liquibase.bat' --version
~~~

On Linux:

~~~bash
/opt/liquibase/liquibase --version
~~~

If the operating system reports missing execute permissions on a Unix-like script, check file permissions and grant only the required execute permission per machine policy. For example:

~~~bash
chmod u+x /opt/liquibase/liquibase
~~~

There is no need to run the permission command if the script is already executable.

### 4.3. Installing via a Package Manager

If your organization manages software through a package manager, follow the approved package source and procedure. After installation, still run `liquibase --version` and inspect the resolved binary path.

Package managers may update packages according to system policy or install newer versions when running upgrade commands. Therefore, for build and production environments, pin a specific version or use the package manager's version-locking mechanism. Do not assume that a default install command will always install the same version at all times.

### 4.4. Running Liquibase with Docker

Docker is a useful option when a team wants a pre-packaged runtime without installing the CLI directly on the host machine. Choose the appropriate official image and pin the version tag rather than relying on mutable tags.

Example checking the image's version:

~~~bash
docker run --rm liquibase/liquibase:<version> --version
~~~

When running actual migrations, mount the directory containing the changelog into the container, supply additional JDBC drivers if the image lacks the needed driver, and pass connection configuration from a secret store or secure environment variables. The changelog path inside the container must match the path passed to Liquibase.

Never hardcode passwords directly into a Dockerfile, image, committed compose file, or commands that might be saved in shell history. Also pin the image tag and verify that the pulled image matches the intended version.

## 5. Checking the Active Liquibase Version

### 5.1. Basic Verification Command

After installing and configuring PATH, open a new terminal and run:

~~~bash
liquibase --version
~~~

This command prints the version of the Liquibase CLI that the shell is invoking. If multiple installations exist on the machine, the output reflects only the first binary found in PATH order.

Next, view the help output:

~~~bash
liquibase --help
~~~

The help output shows the commands and parameters supported by the installed version. When checking the syntax of a specific command, use the help output of the installed version and cross-check the documentation for that exact version. Do not copy syntax from another version's guide without checking.

### 5.2. Identifying Which Binary Is Actually Invoked

A machine can have multiple Liquibase installations: a manual install, a package manager install, a copy inside a project directory, or one invoked from a CI environment. If the printed version is not what you expect, inspect all paths that can be resolved.

On Windows PowerShell:

~~~powershell
Get-Command liquibase -All
where.exe liquibase
~~~

On macOS or Linux:

~~~bash
type -a liquibase
command -v liquibase
~~~

Compare the returned paths against the expected installation directory. If multiple installations coexist, adjust PATH or invoke the binary by its full path. After modifying PATH, open a new terminal and re-run the verification commands.

### 5.3. Checking the Java Version Used by the CLI

Run:

~~~bash
java -version
~~~

Compare the Java version recognized by the shell against the requirements of the chosen Liquibase version. If `java -version` in the terminal differs from the Java used by an IDE, service, or pipeline, inspect that process's environment separately. PATH and JAVA_HOME in an interactive terminal are not necessarily the same as a service's runtime environment.

### 5.4. Distinguishing the CLI Version from the Application Library Version

In a Spring Boot project, Liquibase may be pulled in as the `liquibase-core` library in the dependency graph. A Maven or Gradle project may also use a Liquibase plugin with its own version. These components do not necessarily share the same version as the CLI installed on the machine.

For example:

| Component | How to Identify |
|---|---|
| Standalone Liquibase CLI | Run `liquibase --version` in a terminal |
| Application Liquibase library | Check the resolved dependency in Maven or Gradle |
| Liquibase Maven/Gradle plugin | Check the plugin version in the build configuration |
| Liquibase in Docker | Check the image tag and run `--version` inside the image |
| Liquibase in CI/CD | Check the image, tool cache, or binary actually invoked by the job |

Therefore, the `liquibase --version` output on a developer's machine does not automatically prove that a Spring Boot application or pipeline is using the same version. You must verify the exact component executing migrations in each environment.

## 6. Checking Configuration and Connectivity

After confirming the CLI starts, check the prerequisites needed to run migrations.

### 6.1. Changelog and Connection Configuration

Liquibase can receive parameters from the command line, configuration files, or environment variables. A `liquibase.properties` file can store non-sensitive settings such as the changelog path and driver:

~~~properties
changeLogFile=db/changelog/db.changelog-master.yaml
driver=org.postgresql.Driver
~~~

The URL and credentials can be provided per environment. When using a configuration file, explicitly specify the default file or target file using the method supported by your CLI version, such as `--defaults-file`. Check how relative paths resolve: the same value may point to a different file if the working directory changes.

Never commit passwords or secrets to the repository. In CI/CD, use a secret store and the environment variable injection mechanism supported by the platform. Avoid printing sensitive variables to logs and keep passwords out of command history.

### 6.2. Checking the JDBC Driver

If Liquibase cannot find the driver, check:

1. Was the right JDBC driver selected for the DBMS?
2. Does the JAR file exist and is it readable?
3. Is the driver on the classpath used by Liquibase?
4. Is the driver version compatible with Java and the DBMS?
5. Are the driver class name and JDBC URL accurate?

Do not mistake `liquibase --version` succeeding for proof that the driver has been loaded. Checking the version usually does not require a database connection.

### 6.3. Controlled Connection Check

Once configuration is ready, you can use the `status` command to see which changesets still need to run. Example command form:

~~~bash
liquibase \
  --url="jdbc:postgresql://localhost:5432/appdb" \
  --username="migration_user" \
  --changelog-file="db/changelog/db.changelog-master.yaml" \
  status
~~~

The example above illustrates parameter structure. Replace the URL, username, and path with values from your test environment. Passwords should come from a secret store or secure environment variable—never type them directly into example commands or commit them to configuration files.

The `status` command may need to connect to the database and read migration history. It helps verify the URL, driver, access permissions, and changelog. However, `status` output does not prove a migration will succeed; DDL/DML statements still need to be tested against the target DBMS and representative data.

## 7. Maintaining Consistent Versions Across Environments

The Liquibase version affects how changelogs are parsed, how SQL is generated, the behavior of certain commands, and compatibility with Java, DBMSs, drivers, or extensions. If developer machines, CI, and production run different versions, the same changelog may be processed differently or fail only in one environment.

A version management process should follow these principles:

- Select a Liquibase version supported by the project and document it explicitly in setup docs or build configuration.
- Pin the CLI, plugin, or Docker image version; avoid relying on the `latest` tag in pipelines.
- Use the exact same tested version when reviewing generated SQL and when deploying to target environments.
- Verify compatibility across Liquibase, Java, the JDBC driver, the DBMS, and extensions.
- Read release notes before upgrading, especially across major versions or behavioral changes.
- Test upgrades in a staging/test environment against existing changelogs and new migrations before applying them in production.
- Record the actual Liquibase version in release logs or metadata to aid investigation.

Never upgrade the CLI in the middle of an active deployment. When a version change is needed, treat it as a release-tooling change: test, approve, re-pin configuration, and roll out via a repeatable process.

## 8. Common Errors During Installation and Version Verification

| Symptom | Common Cause | Resolution |
|---|---|---|
| `liquibase` is not recognized | Not installed, incorrect PATH, or terminal has not reloaded the new PATH | Check installation directory, PATH, and open a new terminal |
| Command invokes an older version | Multiple installations exist and the older one appears earlier in PATH | Use `Get-Command -All`, `where.exe`, or `type -a` to locate binaries |
| `java` not found | Java is not installed or PATH/JAVA_HOME is misconfigured | Install a compatible Java version and verify `java -version` |
| Incompatible Java version error | Liquibase requires a different runtime than the active Java version | Cross-check the compatibility matrix and select an appropriate Java version |
| JDBC driver not found | Driver JAR is missing from the classpath or driver config is wrong | Add the right driver and verify the classpath |
| Connection refused | Incorrect URL, port, host, network rules, or DBMS state | Check DBMS service, DNS, firewall, URL, and access permissions |
| Login failed | Incorrect username, password, auth method, or privileges | Verify secrets and migration permissions via a secure channel |
| Local and CI report different versions | Tool or image in the pipeline is not pinned | Pin the version and inspect the binary/image the job actually uses |
| Changelog not found | Wrong working directory or changelog path | Use a clear path and verify the file in the execution environment |

When troubleshooting, read the full message and identify which layer failed: shell, Java, Liquibase, JDBC driver, network, authentication, or changelog. Changing multiple settings at once makes root-cause analysis harder.

## 9. Recommended Installation and Verification Workflow

You can follow this sequence for a new development machine:

1. Identify the operating system, architecture, and available Java version.
2. Choose a Liquibase release aligned with project requirements and the compatibility matrix.
3. Download the package from the official source and verify integrity if verification metadata is provided.
4. Extract to a stable directory or install via an approved package manager.
5. Configure PATH and open a new terminal.
6. Run `liquibase --version` to confirm the CLI starts and record the version.
7. Run `liquibase --help` to verify help output displays properly.
8. Identify the exact binary invoked using the OS lookup command.
9. Verify Java, the JDBC driver, and changelog configuration.
10. Use a test database to check connectivity and migration status.
11. Document the tool version and installation procedure so other team members and pipelines can reproduce it.

Quick checklist:

- [ ] Correct Liquibase package and official download source.
- [ ] Java version compatible with the selected Liquibase release.
- [ ] PATH points to the correct executable directory.
- [ ] `liquibase --version` returns the expected version.
- [ ] Actual binary identified if the machine has multiple Liquibase installations.
- [ ] Appropriate JDBC driver is on the classpath when needed.
- [ ] Changelog and configuration resolve from the right working directory.
- [ ] Connectivity tested against a test database.
- [ ] Tool version pinned and consistent in CI/CD.
- [ ] No passwords or secrets hardcoded in the repository or logs.

## 10. Conclusion

Installing the Liquibase CLI prepares your environment to manage migrations from the terminal or a pipeline. A reliable setup requires identifying the right package, Java runtime, PATH, JDBC driver, connection settings, and execution version. `liquibase --version` is the first check, while verifying the binary path, inspecting help output, and testing connectivity against a test database provide deeper validation.

For the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** project, pinning versions and maintaining consistency across developer machines, build tools, Docker, and CI/CD lays the foundation for changelogs, changesets, preconditions, checksums, and deployment history to behave predictably. When upgrading the tool, verify compatibility and test against existing changelogs before using it in critical environments.

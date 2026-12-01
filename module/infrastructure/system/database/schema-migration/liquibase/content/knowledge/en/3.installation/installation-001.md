# Preparing Java, Liquibase CLI, and the JDBC Driver

## 1. Objectives and Context

For Liquibase to manage database changes, the machine executing migrations must have a compatible Java environment, the Liquibase tool, and the ability to connect to the database management system. A failure in any link in this chain — Java failing to start, the CLI not found, a missing JDBC driver, an incorrect URL, or insufficient permissions — will prevent the schema deployment workflow from starting.

This lesson belongs to the **Installation** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The goal of this module is to understand how to manage schema and data changes using Liquibase with changelogs, changesets, preconditions, checksums, and deployment history; practice verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. In this lesson, we prepare the runtime foundation before running actual migrations.

After completing this lesson, you should be able to:

- Verify the Java environment and select a Java version compatible with the intended Liquibase version.
- Install the Liquibase Command Line Interface (CLI), verify that the command works, and identify where CLI configuration is read from.
- Understand the role of the JDBC driver, choose the right driver for the database, and place the library on the classpath.
- Configure a sample connection, keep credentials secret, and test the connection before making schema changes.
- Distinguish between issues caused by Java, Liquibase, JDBC, networking, and database account permissions.

This lesson uses **PostgreSQL** as a consistent example, but the preparation approach applies similarly to MySQL, MariaDB, SQL Server, Oracle, and other database management systems supported by Liquibase. Syntax, version compatibility, and bundled components may vary across Liquibase releases; in real-world deployments, always cross-check the release documentation for the exact version in use.

## 2. How Do the Three Components Interact?

When using the CLI directly, the execution path of a Liquibase command can be visualized as follows:

~~~text
Operator / CI pipeline
          |
          v
    Liquibase CLI
          |
          v
   Java runtime environment
          |
          +--> Reads changelog and Liquibase configuration
          |
          +--> Loads JDBC driver (*.jar)
                     |
                     v
                 JDBC URL
                     |
                     v
             Database server
                     |
                     v
       Schema + DATABASECHANGELOG history
~~~

**Java** provides the runtime environment for Liquibase components to execute. **Liquibase CLI** accepts arguments, reads the changelog, and orchestrates migration validation or execution. **JDBC driver** is the library that enables a Java application to communicate with a specific database type. The **Database** must be running, accept connections from the execution machine, and grant the appropriate permissions to the migration account.

Verification steps should proceed from the outside in: first get Java running, next verify that Liquibase can be invoked, then verify the driver, and finally test the database connection. This approach narrows down errors much faster.

| Component | What to Prepare | Basic Verification Method |
|---|---|---|
| Java | Compatible JDK or runtime for the chosen Liquibase version | `java -version` command; if using JDK, also `javac -version` |
| Liquibase CLI | Official distribution, executable path, and environment configuration | `liquibase --version` command |
| JDBC driver | JAR file matching the database type, Java version, and DBMS | Driver is on the classpath, and Liquibase can load the driver class |
| Database | Server running, database/schema exists, network access and valid account | Check host/port, authentication, and test a Liquibase connection command |
| Changelog | Properly formatted input file at an accessible path | `liquibase validate` command once prerequisites are configured |

## 3. Preparing Java

### 3.1. Distinguishing JDK, JRE, and JAVA_HOME

The Java Development Kit (**JDK**) includes tools for Java development such as the `javac` compiler and an environment to run Java applications. The Java Runtime Environment (**JRE**) focuses on running applications. In a Java or Spring Boot project, you should use a JDK because beyond Liquibase, development and builds also require a compiler. Some Liquibase installers or packaged environments may provide their own bundled runtime; you should not assume all distribution types behave identically.

**JAVA_HOME** is an environment variable commonly used by Java tools to locate the Java installation directory. **PATH** is the list of directories the operating system searches when a user invokes a command. If JAVA_HOME points to an unsuitable Java version or PATH contains multiple Java installations in an unpredictable order, the CLI may run with a different runtime than expected.

There is no single Java version that fits every Liquibase release and JDBC driver. Before downloading, verify three details in the official documentation: the Java requirement of the Liquibase version, the Java requirement of the JDBC driver, and the JDK version used by your project. Choose a supported combination rather than picking the newest release out of habit.

### 3.2. Checking Java on Windows PowerShell

~~~powershell
java -version
javac -version
$env:JAVA_HOME
Get-Command java
~~~

Meaning:

- **java -version**: confirms Java can execute and displays the runtime version.
- **javac -version**: checks the compiler when a JDK is installed.
- **$env:JAVA_HOME**: inspects the JDK path configured for the current PowerShell session.
- **Get-Command java**: shows which file the operating system resolves the `java` command to.

For example, if `java` works but `javac` is not found, the machine may be using a runtime without a compiler, or PATH may not point to the JDK `bin` directory. That situation does not always prevent the CLI from running, but it will affect Java application development.

To configure Java on Windows, install a JDK from a trusted vendor, set JAVA_HOME to point to the **JDK root directory**, and add the JDK **bin** directory to PATH. Close and open a new terminal before verifying again. Do not point JAVA_HOME directly to `java.exe` or to the `bin` directory.

Example path layout (replace with your actual directory):

~~~text
JAVA_HOME = C:\Program Files\Java\<jdk-directory>
PATH      = ...;%JAVA_HOME%\bin
~~~

The angle-bracketed placeholder in the example above is a part to be replaced, not a literal path you can use verbatim.

### 3.3. Checking Java on macOS or Linux

~~~bash
java -version
javac -version
echo "$JAVA_HOME"
command -v java
~~~

On these operating systems, JAVA_HOME and PATH configuration depends on how the JDK was installed, the shell, and the service execution environment. A command that works in a personal terminal is not guaranteed to work inside a CI job or container because they have different sets of environment variables.

### 3.4. Completion Criteria for the Java Step

The Java step is considered properly prepared when the `java` command runs reliably, its version meets Liquibase requirements, the operator knows where the runtime is being resolved from, and the CI/CD environment can use the same Java version line. Record the tested version to prevent unintended runtime drift across environments.

## 4. Installing Liquibase CLI

### 4.1. What Is the CLI and How Does It Differ from the `liquibase-core` Library?

**Liquibase CLI** is a tool executed directly from the terminal to validate changelogs, inspect pending migrations, and run schema management commands. It is an ideal choice for learning Liquibase independently of an application or for having a CI/CD pipeline execute migrations as a dedicated step.

**liquibase-core** is a Java library that can be embedded into an application such as Spring Boot to launch Liquibase during the application lifecycle. If you are testing the CLI, you must ensure the CLI has its own driver and connection configuration; adding a JDBC driver to a Spring Boot application's dependencies does not automatically make that driver available on the CLI's classpath.

Both the CLI and the library can be used within the same project, but you should clearly designate which tool is responsible for running migrations against a database at each release stage.

### 4.2. Manual CLI Installation Steps

1. Visit Liquibase's official distribution channel and select a CLI release compatible with your operating system, Java version, and project requirements.
2. Download the appropriate distribution package, and verify the download source and checksum or signature if provided by the publisher.
3. Extract or install according to the instructions for the exact package downloaded.
4. Locate the Liquibase executable and add its containing directory to PATH if you want to invoke the command from any directory.
5. Open a new terminal and run the version check command.
6. Record the CLI version in your environment documentation or pipeline configuration so runs across machines remain reproducible.

For example, on Windows, after installing into a dedicated directory, the layout may look like this (exact filenames depend on the installer):

~~~text
C:\Tools\Liquibase\
    liquibase.bat
    ...
~~~

You can invoke the batch file directly if you have not added it to PATH yet:

~~~powershell
& "C:\Tools\Liquibase\liquibase.bat" --version
~~~

Once PATH is configured:

~~~powershell
liquibase --version
Get-Command liquibase
~~~

On Linux/macOS, invocation depends on the package, and can typically be checked with:

~~~bash
liquibase --version
command -v liquibase
~~~

If the CLI prints a version even though system Java has not been found, check the type of package installed: some distributions have a mechanism that bundles their own runtime. The goal is to understand the **actual runtime** being used, not merely to see a command return success.

### 4.3. Pinning the CLI Version in Team Workflows

Do not let each developer use an arbitrary CLI version if the project requires reproducible migration results. Releases may change command syntax, changelog handling, supported features, or Java requirements. For CI/CD, pin the CLI version in the container image or installation script; when upgrading, re-test `validate`, generated SQL, and migrations on a test database.

Official guidance can be found in the Liquibase documentation: https://docs.liquibase.com/. Referencing documentation for the exact version helps avoid confusion between old and new command syntax.

## 5. Preparing the JDBC Driver

### 5.1. What Is a JDBC Driver?

Java Database Connectivity (**JDBC**) provides a standard API for Java programs to interact with databases. Each database management system typically has its own driver implementing its connection protocol. Drivers are usually distributed as JAR files.

Liquibase uses the JDBC driver to open a connection to the database, read metadata, and execute SQL statements. Without a driver, Liquibase may be able to read the changelog file, but it will not be able to connect to the target database.

Three items to distinguish:

- **JDBC URL**: the connection address and parameters, including database type, host, port, and database or service name.
- **Driver class**: the Java class implementing the driver, such as `org.postgresql.Driver`.
- **Driver JAR**: the library file containing the driver class, which must be present on the Liquibase process classpath.

### 5.2. Common Drivers and JDBC URLs

| DBMS | Commonly Used Driver Class | Example JDBC URL |
|---|---|---|
| PostgreSQL | org.postgresql.Driver | jdbc:postgresql://localhost:5432/liquibase_demo |
| MySQL | com.mysql.cj.jdbc.Driver | jdbc:mysql://localhost:3306/liquibase_demo |
| MariaDB | org.mariadb.jdbc.Driver | jdbc:mariadb://localhost:3306/liquibase_demo |
| SQL Server | com.microsoft.sqlserver.jdbc.SQLServerDriver | jdbc:sqlserver://localhost:1433;databaseName=liquibase_demo |
| Oracle | oracle.jdbc.OracleDriver | jdbc:oracle:thin:@//localhost:1521/ORCLPDB1 |

These URLs are **syntax examples** and do not imply that the corresponding server or database already exists. Parameters for SSL/TLS, authentication, connection encoding, timezone, default schema, and other options depend on the driver and each system's policies. For instance, SQL Server may require encryption/certificate parameters; production environments must use proper certificate verification settings.

### 5.3. Selecting and Downloading the JAR

To choose a driver:

1. Identify the exact database management system and database version.
2. Cross-check the Java version in use.
3. Select a JDBC driver release that supports both that Java version and database.
4. Download it from the driver vendor or a trusted artifact repository, verifying metadata and checksums if available.
5. Record the tested driver version and use it consistently across environments.

Example official documentation source for PostgreSQL JDBC: https://jdbc.postgresql.org/.

Some CLI distributions include pre-bundled drivers for common databases, though packaged components can differ. Therefore, check what is actually included before downloading extra JARs: placing multiple versions of the same JDBC driver on the classpath can cause hard-to-diagnose conflicts.

### 5.4. What Role Does the Classpath Play?

The **Classpath** tells Java where to find classes and libraries at runtime. For the CLI, the classpath must allow Liquibase to load the JDBC driver. Simply downloading the JAR to disk is not enough; the driver must be discoverable by the CLI at startup and connection time.

Depending on the Liquibase installation package, you can place the driver in the library directory loaded by the CLI or specify it explicitly with the **--classpath** option. Explicit declaration is usually easier to control in examples and pipelines.

Example structure of a learning workspace:

~~~text
liquibase-lab/
├── liquibase.properties
├── drivers/
│   └── postgresql.jar
└── db/
    └── changelog/
        └── db.changelog.yaml
~~~

The name **postgresql.jar** is a convention used in this example: you need a real PostgreSQL JDBC JAR file, and you may keep the original versioned filename or rename it, but do not create an empty file. When changing versions, update the corresponding path accurately.

From the `liquibase-lab` directory, the CLI command can reference the driver:

~~~powershell
liquibase --classpath=drivers/postgresql.jar --version
~~~

The command above illustrates how to pass `--classpath`, but **checking the CLI version alone does not prove the driver can connect**. A database connection step is required to actually verify the driver.

If you run the command from a different directory, relative paths to the JAR and changelog may resolve differently. Therefore, document the working directory explicitly, use absolute paths when necessary, or configure the entire working directory consistently in your pipeline.

### 5.5. Distinguishing the CLI's JDBC Driver from the Application's Driver

In a Spring Boot application, the JDBC driver may be managed by Maven or Gradle as a dependency. When executed standalone, Liquibase CLI is a separate process and does not automatically inherit those dependencies.

This is a common cause of the scenario "the application connects to PostgreSQL fine, but running Liquibase CLI reports `org.postgresql.Driver` not found." The fix is to configure the JDBC JAR for the specific process executing Liquibase.

## 6. Setting Up a Sample Connection with PostgreSQL

### 6.1. Prerequisites

The following example assumes:

- PostgreSQL is running and reachable from the machine executing the CLI.
- The learning database **liquibase_demo** already exists.
- The **liquibase_migrator** account has been created with the permissions needed to manage the schema in the learning environment.
- A compatible PostgreSQL JDBC driver has been placed at `drivers/postgresql.jar`.
- Liquibase CLI and Java have passed version checks.

Database name, username, host, and port must all be adjusted to your actual environment. Liquibase does not automatically create a PostgreSQL server or database merely because you fill in a JDBC URL.

### 6.2. The `liquibase.properties` File

Create a Liquibase configuration file in the desired working directory:

~~~properties
changeLogFile=db/changelog/db.changelog.yaml
url=jdbc:postgresql://localhost:5432/liquibase_demo
username=liquibase_migrator
driver=org.postgresql.Driver
~~~

Meaning of each property:

| Property | Meaning |
|---|---|
| changeLogFile | Path to the root changelog file for Liquibase to read |
| url | JDBC URL to the target database |
| username | Database login account |
| driver | JDBC driver class name, which can be declared explicitly when needed |

In real environments, avoid putting passwords directly into committed files. Liquibase supports configuration from multiple sources, including CLI flags and environment variables. You can supply secrets via **LIQUIBASE_COMMAND_PASSWORD** or a secret management mechanism suitable for your CLI version and platform.

For example, PowerShell can check whether the variable is populated:

~~~powershell
# Variable provided by the environment's secret injection mechanism.
# Only check whether a value is set; do not print the actual password.
[bool]($env:LIQUIBASE_COMMAND_PASSWORD)
~~~

This command only returns `True` or `False` to indicate whether the variable has a value; it does not print the secret contents. During practice, you only need to ensure the secret is supplied to the Liquibase process; there is no need to print it to prove it has a value.

Never store password details in source code, Markdown files, or command history. For pipelines, use your CI/CD secret store and restrict who can read secret variables.

### 6.3. Minimal Changelog for the Verification Step

To give the `validate` command an input, you can create a minimal YAML changelog:

~~~yaml
databaseChangeLog: []
~~~

The changelog above has no changesets, so it does not yet require adding any tables or columns. Its sole purpose is to verify that the CLI can read and parse a basic changelog file. Subsequent migration lessons will add changesets with identifiers and actual change contents.

If a project already has a primary changelog, use that exact changelog and verify project compatibility requirements—do not replace or delete existing content just to run an example.

### 6.4. Running the Verification

Open a terminal in the `liquibase-lab` directory; ensure credentials are supplied securely. You can run:

~~~powershell
liquibase --defaults-file=liquibase.properties --classpath=drivers/postgresql.jar validate
~~~

**validate** checks the validity of the configuration/changelog within the scope supported by Liquibase. Depending on the version and configuration, the command may require a database connection; a successful `validate` alone does not guarantee that a migration will run safely on production data.

Once configuration is complete, run the following command to view the list of pending changesets:

~~~powershell
liquibase --defaults-file=liquibase.properties --classpath=drivers/postgresql.jar status --verbose
~~~

**status** is a sensible step for testing the connection path because Liquibase must interact with deployment tracking history in the database. On a new database, initializing or checking the tracking tables may occur depending on the command and version; therefore, test on a learning database using an account with appropriate permissions.

With an empty changelog, the expected result is no changesets pending execution. If an error occurs, read the message to classify it: Java startup error, CLI error, missing JDBC class, unable to reach server, authentication rejected, or insufficient permissions.

You do not need to call **update** to verify tool installation if your goal is solely to check environment readiness. When starting real migrations, review changesets and generated SQL before updating the schema.

## 7. Database Access Permissions and Connection Security

Having a loadable JDBC driver and a correct URL is not enough. The account running Liquibase needs permissions to read metadata and perform the changes requested by the changelog. Depending on the DBMS and schema organization, required privileges typically involve creating/altering/dropping tables, indexes, constraints, modifying data, and managing Liquibase's history tables.

Separate two account types if the architecture allows:

- **Migration account**: granted the necessary DDL/DML privileges within a specific schema, used during controlled release steps.
- **Application account**: holds more restricted runtime privileges, typically limited to reading/writing business data without permission to arbitrarily alter the schema.

Specific privilege grants depend on PostgreSQL, MySQL, SQL Server, or another DBMS. Do not grant server-wide superuser privileges just to bypass permission errors during setup.

For non-local databases, beyond a valid URL you must also check DNS, networking, firewalls, ports, allowlists, and TLS. Real environments should prioritize encrypted connections and certificate verification rather than disabling certificate validation to get past initial errors.

## 8. Separating Configuration by Environment

Development, staging, and production can share the same changelog while differing in JDBC URL, account, secret injection mechanism, and permissions. Never hardcode production accounts in learning files. Each environment should receive its configuration variables at runtime, ensuring a pipeline cannot accidentally point to the wrong database.

Example separation-of-concerns table:

| Component | Typically Fixed per Project | Varies by Environment |
|---|---|---|
| Changelog | Yes | Should not be branched arbitrarily |
| Liquibase CLI version | Yes, per tested version baseline | Only differs intentionally |
| JDBC driver | Yes, per database type and compatible version | May differ only if the database truly differs |
| JDBC URL | No | Yes |
| Username/password | No | Yes |
| Connection permissions and network | No | Yes |
| Default schema or search path | Per project convention | May differ and must be verified |

When running inside Spring Boot or CI/CD, file paths and the classpath may differ from a personal terminal. An environment can only be considered prepared when **the exact process that will execute migrations** can read the corresponding driver, changelog, and secrets.

## 9. Common Preparation Errors

| Symptom | Common Cause | Where to Check |
|---|---|---|
| `java` is not recognized | Java is not installed or PATH is incorrect | Install a suitable JDK, check JAVA_HOME, PATH, and open a new terminal |
| UnsupportedClassVersionError | Java runtime is too old for the library | Check Java requirements of CLI/JAR and verify actual runtime |
| `liquibase` is not recognized | CLI is not installed or executable directory is not on PATH | Invoke the executable directly, check PATH and `--version` |
| ClassNotFoundException: org.postgresql.Driver | Driver class is not on the classpath | Verify JAR file, `--classpath` path, and class name |
| No suitable driver | Driver does not match the JDBC URL or was not loaded | Check JDBC URL prefix, driver type, and version |
| Connection refused | Server is not listening on host/port or connection was rejected | Check if DB is running, port, listen configuration, and firewall |
| Connection timeout | Cannot reach server over the network or connection is blocked | Check DNS, routing, VPN, security groups, and firewall |
| Authentication failed | Incorrect username/password or authentication policy mismatch | Check injected secret, target database, and login privileges |
| Permission denied | Account lacks privileges on schema/objects | Review migration account privileges; distinguish login rights from DDL rights |
| Database/schema not found | Wrong database name, schema, or JDBC configuration | Check URL, default schema, and existing objects |
| Changelog not found | Incorrect path or working directory | Check `changeLogFile` and current working directory of the CLI |
| Checksum validation failed | An already-applied changeset was modified compared to history | Compare changelog and history; do not delete checksums to bypass the error |
| SSL/TLS handshake error | Incompatible encryption or certificate configuration | Verify driver TLS settings and trusted certificates |

When an error occurs, read the **first meaningful error** in the log. A generic "Liquibase failed" message is rarely enough to conclude the problem lies in the tool itself. For example, "driver class not found" occurs before the authentication phase, whereas "password authentication failed" shows the process got far enough to attempt logging into the database.

### 9.1. Checking Host and Port Separately on Windows

With PostgreSQL running locally on port 5432:

~~~powershell
Test-NetConnection -ComputerName localhost -Port 5432
~~~

This step only checks TCP connectivity to the port; a successful result does **not** prove the database, user, or password are correct. Further verification with JDBC/Liquibase is required.

### 9.2. Risks of Having Multiple Java or JDBC Driver Versions

Developer machines sometimes have multiple JDKs installed. The `java -version` output in one shell may differ from the runtime used by an IDE or CI. Similarly, multiple JARs of the same driver can cause an unintended class version to load first. Reduce this risk by pinning versions, keeping the classpath clean, and documenting tested configurations.

## 10. Installation Verification Checklist

Before moving on to migration exercises, verify for yourself:

1. I know the Liquibase CLI version in use and its Java requirement.
2. `java -version` returns the intended runtime; for Java projects, the JDK is configured appropriately.
3. `liquibase --version` runs from the environment that will execute migrations.
4. I know the database type, version, host, port, database name, and target schema.
5. A JDBC driver of the right type and compatible with Java and the database is available on the CLI classpath.
6. I have a migration account granted the necessary privileges.
7. The JDBC URL points to the right environment; the password is supplied via a secure secret mechanism.
8. The root changelog exists at the path Liquibase will read.
9. The `validate` command completes as expected; `status` or an appropriate connection check reports no driver, network, or authentication errors.
10. I can reproduce this setup on another machine or in CI without sharing passwords in the repository.

Completing this checklist means the basic technical prerequisites to run Liquibase are ready. It does **not** guarantee that every changeset is correct or that rollbacks are safe; those aspects must be designed and verified in subsequent migration lessons.

## 11. Self-Check Practice Scenario

Suppose a team wants to use Liquibase CLI to deploy changes to PostgreSQL in a dev environment. You have installed the JDK and CLI, but the `status` command reports that the class `org.postgresql.Driver` is missing.

Analyze in order:

1. Does Java run? If the CLI already starts and reports a missing driver, the issue is likely not with the Java installation.
2. Does the JDBC URL have the correct `jdbc:postgresql:` prefix?
3. Is the JAR file a real PostgreSQL JDBC driver and compatible with the Java version in use?
4. Is the `--classpath` path correct relative to the CLI process's working directory?
5. Are multiple versions of the JDBC driver coexisting and causing a conflict?
6. Once the driver loads, has the connection passed authentication and schema permission checks?

**Expected outcome:** the learner identifies that the error occurs at the JDBC driver loading step and fixes the classpath/driver properly. If the next error turns into "connection refused" or "authentication failed", that is evidence the process has progressed to the connection phase and you should continue diagnosing the server or credentials. Do not modify the changelog, delete DATABASECHANGELOG, or grant database-wide admin privileges just to resolve a driver lookup error.

## 12. Key Takeaways

Preparing a Liquibase environment means ensuring a dependency chain works properly: **Java runs → Liquibase CLI starts → JDBC driver loads → connects to the right database using an account with appropriate privileges → changelog is read and validated**.

A good configuration must also be reproducible across personal machines, Spring Boot, and CI/CD. Pin tested versions of Java, Liquibase, and drivers; manage secrets outside source code; document paths and the execution environment explicitly; and only begin updating schemas once all prior checks have succeeded.

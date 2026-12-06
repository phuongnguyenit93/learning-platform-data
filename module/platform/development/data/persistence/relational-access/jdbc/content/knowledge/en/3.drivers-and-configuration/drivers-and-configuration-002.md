# Declaring Driver Dependencies and Managing Version Conflicts in JDBC

In the **Drivers and Configuration** chapter, a foundational requirement of JDBC is declaring the right database driver library (*JDBC driver*) and controlling its version across development, build, and deployment. **JDBC (Java Database Connectivity)** is Java's standard API for accessing relational databases. The standard API defines `Connection`, `DriverManager`, `PreparedStatement`, and `ResultSet`, while communicating with PostgreSQL, MySQL, SQL Server, or a specific DBMS must be performed by the corresponding driver.

A project may **compile successfully yet fail as soon as it opens a connection** because the JDBC driver is missing from the runtime classpath, the URL is not recognized by any driver, the driver is incompatible with the JDK/server, or another dependency causes the actual library version to differ from expectations. This lesson shows how to identify and resolve those cases through systematic dependency management.

## 1. JDBC API and JDBC Driver Are Two Different Components

Consider a Java program that uses only standard types:

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;

public class DatabaseDemo {
    public static void main(String[] args) throws SQLException {
        String url = System.getenv("JDBC_URL");
        String user = System.getenv("DB_USER");
        String password = System.getenv("DB_PASSWORD");

        try (Connection connection =
                     DriverManager.getConnection(url, user, password)) {
            System.out.println(
                    connection.getMetaData().getDatabaseProductName());
        }
    }
}
```

The `java.sql` classes are already included in Java SE. However, when `JDBC_URL` has the value `jdbc:postgresql://localhost:5432/appdb`, the program also needs the **PostgreSQL JDBC driver** in the runtime environment. The JDK does not bundle drivers for external database systems.

| Component | Provided By | Role |
| --- | --- | --- |
| `java.sql` and `javax.sql` | Java SE | Common JDBC interfaces and contracts. |
| JDBC driver | Vendor/publisher library | Understands the URL and communicates with the DBMS. |
| JDBC URL | Application configuration | Identifies the driver type and target database. |
| Build tool | Maven/Gradle | Downloads dependencies, resolves versions, and builds the runtime classpath. |
| Database | Specific DBMS | Handles authentication, SQL processing, and data management. |

```mermaid
flowchart TD
    A[Java source code using java.sql] --> B[Compiles successfully]
    C[pom.xml / build.gradle] --> D[Resolves dependencies]
    D --> E[Driver JAR at runtime]
    B --> F[Java application runs]
    E --> F
    F --> G[DriverManager / DataSource]
    G --> H{Driver accepts JDBC URL?}
    H -->|Yes| I[Connects to database]
    H -->|No| J[SQLException: No suitable driver]
```

**Distinguish two phases:** *compile time* requires the types referenced directly by source code; *runtime* requires every class that must actually be loaded to establish a connection. A driver used solely through SPI/JDBC APIs typically does not need to be on the compile classpath, but must be on the runtime classpath.

## 2. Choosing the Right Vendor Dependency and JDBC URL

Some common Maven coordinates:

| Database System | Dependency `groupId:artifactId` | Example JDBC URL |
| --- | --- | --- |
| PostgreSQL | `org.postgresql:postgresql` | `jdbc:postgresql://localhost:5432/appdb` |
| MySQL | `com.mysql:mysql-connector-j` | `jdbc:mysql://localhost:3306/appdb` |
| MariaDB | `org.mariadb.jdbc:mariadb-java-client` | `jdbc:mariadb://localhost:3306/appdb` |
| SQL Server | `com.microsoft.sqlserver:mssql-jdbc` | `jdbc:sqlserver://localhost:1433;databaseName=appdb` |
| H2 | `com.h2database:h2` | `jdbc:h2:mem:testdb` |
| SQLite | `org.xerial:sqlite-jdbc` | `jdbc:sqlite:./data/app.db` |

These are example **library coordinates** and **URLs**, not a list of recommended versions. Each driver has its own release schedule, minimum Java requirement, supported DBMS versions, SSL/TLS rules, and URL parameters. Some systems require additional libraries or native configuration; consult the documentation for the exact driver you use.

You can declare multiple drivers if the application genuinely works with multiple database systems. However, unused libraries increase dependencies and can complicate diagnosing which driver is registered or claiming a URL.

## 3. Declaring a JDBC Driver with Maven

Maven manages libraries via `pom.xml`, identified by `groupId`, `artifactId`, and `version`. Example of a Java 17 application using the standard JDBC API and connecting to PostgreSQL:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>example</groupId>
    <artifactId>jdbc-driver-demo</artifactId>
    <version>1.0.0</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.postgresql</groupId>
            <artifactId>postgresql</artifactId>
            <version>VERSION_DA_CHON</version>
            <scope>runtime</scope>
        </dependency>
    </dependencies>
</project>
```

You must replace `VERSION_DA_CHON` with a **real version** compatible with your JDK and database before running. We intentionally do not hardcode a fixed “latest” version number in the lesson because support requirements and security recommendations change over time.

### Understanding `scope` in Maven

| Scope | Compile | Runtime | When to Use |
| --- | --- | --- | --- |
| `compile` (default) | Yes | Yes | Source code directly calls driver-provided types, or the dependency is needed in both phases. |
| `runtime` | No | Yes | Source code only calls `java.sql`, and the driver is discovered and loaded at runtime. |
| `test` | For tests | Tests only | Driver is only used for unit/integration tests, such as H2 in a test module. |
| `provided` | Yes | Usually not packaged as a runtime dependency | The runtime/container is expected to supply the library; must verify the real environment. |

If your code uses `DriverManager` with `java.sql.*` types, `runtime` is usually appropriate. If your code imports a vendor type such as `org.postgresql.PGConnection`, the dependency must be available at **compile time**; `runtime` alone is not enough.

Do not misuse `provided` just to shrink artifact size: if the container does not actually provide the JDBC driver and the classloader cannot access it, the application will still fail at runtime.

### Centralized Version Management with `dependencyManagement`

In the parent POM:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.postgresql</groupId>
            <artifactId>postgresql</artifactId>
            <version>VERSION_DA_CHON</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

In the module using the driver:

```xml
<dependencies>
    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

`dependencyManagement` **manages versions** but does not by itself add the driver to the application. The module still needs to declare the `dependency` or have an appropriate dependency pull it in.

### Inspecting Maven Dependencies

```bash
mvn dependency:tree
mvn dependency:tree -Dincludes=org.postgresql:postgresql
mvn dependency:build-classpath
```

`dependency:tree` helps locate direct and transitive driver dependencies. `build-classpath` shows the classpath Maven can construct, though you still need to inspect the **actual deployed** artifact or image.

## 4. Declaring a JDBC Driver with Gradle

With Gradle Kotlin DSL (`build.gradle.kts`):

```kotlin
plugins {
    java
    application
}

repositories {
    mavenCentral()
}

dependencies {
    runtimeOnly("org.postgresql:postgresql:VERSION_DA_CHON")
}

application {
    mainClass.set("example.DatabaseDemo")
}
```

With Gradle Groovy DSL (`build.gradle`):

```groovy
plugins {
    id 'java'
    id 'application'
}

repositories {
    mavenCentral()
}

dependencies {
    runtimeOnly 'org.postgresql:postgresql:VERSION_DA_CHON'
}

application {
    mainClass = 'example.DatabaseDemo'
}
```

In both syntaxes, replace `VERSION_DA_CHON` with a specific, valid driver version verified to support your system.

Common configurations:

- `runtimeOnly`: present at runtime, not on the main source compile classpath.
- `implementation`: used when main source code needs driver classes or APIs at compile time.
- `testRuntimeOnly`: provides the driver only when running tests; does not include the driver in the main application runtime.

Example when PostgreSQL-specific APIs are needed:

```kotlin
dependencies {
    implementation("org.postgresql:postgresql:VERSION_DA_CHON")
}
```

To see which driver is selected at runtime:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --configuration runtimeClasspath --dependency postgresql
```

On Windows PowerShell:

```powershell
.\gradlew.bat dependencies --configuration runtimeClasspath
.\gradlew.bat dependencyInsight --configuration runtimeClasspath --dependency postgresql
```

`dependencyInsight` is especially useful when another library also pulls in the driver. It helps show the final selected version and why Gradle chose it under current resolution rules.

## 5. The Driver Must Be Present in the Real Runtime

Simply seeing a dependency name in a build configuration file does not prove the driver reached the actual execution environment.

| Execution Context | What to Verify |
| --- | --- |
| IDE | The run configuration's runtime classpath contains the right driver version. |
| `mvn exec:java` / `gradlew run` | The plugin and run configuration include runtime dependencies. |
| Manual `java -cp` | The driver JAR and required dependencies are on the classpath. |
| Distributed JAR | The build packages/assembles dependencies in a way the loader can find. |
| Docker/Kubernetes | The deployed image contains the correct artifact and runtime classpath. |
| Servlet container/application server | The classloader can see the driver, without duplicate JARs across container and application layers. |
| JPMS module path | The application module and driver are resolved/loaded under the appropriate module mechanism. |

A standard JAR build command **does not automatically embed all dependencies inside the JAR**. A program running fine in an IDE but failing when copying a bare JAR to a server is a common pitfall.

Manual classpath example on Linux/macOS (assuming `lib/` contains runtime JARs):

```bash
java -cp "app.jar:lib/*" example.DatabaseDemo
```

On Windows:

```powershell
java -cp "app.jar;lib/*" example.DatabaseDemo
```

Classpath separators differ across platforms. For Spring Boot applications or distributions with their own launcher, use the packaging and startup mechanism provided by the framework/build rather than blindly applying the manual example above.

## 6. How Are JDBC Drivers Discovered Automatically?

Since JDBC 4.0, modern drivers typically declare a **Service Provider** inside their JAR. Java can locate `java.sql.Driver` implementations via metadata and register them with `DriverManager` if the driver is loaded in the proper runtime.

With a modern PostgreSQL driver, code usually only needs:

```java
try (Connection connection =
             DriverManager.getConnection(
                     "jdbc:postgresql://localhost:5432/appdb",
                     System.getenv("DB_USER"),
                     System.getenv("DB_PASSWORD"))) {
    System.out.println("Connected successfully");
}
```

Manually calling:

```java
Class.forName("org.postgresql.Driver");
```

is usually **not required** in modern JDBC projects. It may help in certain older environments or legacy drivers, but it cannot load a JAR that is missing from runtime. When `Class.forName` fails, it can also throw `ClassNotFoundException`.

### Listing Registered JDBC Drivers

```java
import java.sql.Driver;
import java.sql.DriverManager;
import java.util.Enumeration;

public class ListDrivers {
    public static void main(String[] args) {
        Enumeration<Driver> drivers = DriverManager.getDrivers();

        while (drivers.hasMoreElements()) {
            Driver driver = drivers.nextElement();
            System.out.println(driver.getClass().getName());
        }
    }
}
```

The output depends on the drivers **registered and visible** within the caller's classloader context. The list does not represent every JAR file on disk. If an application uses multiple classloaders or containers, a driver might exist without being visible to `DriverManager` from a given call site.

### Fat JARs, Shading, and `META-INF/services`

Many drivers publish metadata at:

```text
META-INF/services/java.sql.Driver
```

When creating a fat/uber JAR by merging JARs, service metadata files at the same path can be lost or overwritten. The driver class remains in the archive, yet automatic discovery breaks. If you use Maven Shade or Gradle Shadow, configure proper **service provider merging** and inspect the resulting artifact afterward.

If your application uses JPMS, JDBC-accessing code typically needs `requires java.sql;`. Placing the driver on the module path requires ensuring the driver is properly resolved and registered. Switching from classpath to module path can alter class-loading behavior; test in the actual runtime configuration.

## 7. Why Do Version Conflicts Happen?

Consider an application with two transitive dependencies:

```mermaid
flowchart TD
    A[Application] --> B[Library A]
    A --> C[Library B]
    B --> D[Driver version X]
    C --> E[Driver version Y]
    A --> F[Driver version Z if directly declared]
```

The same driver coordinates may be requested at multiple versions by different dependencies. Maven and Gradle must **resolve** those requests for a given classpath/configuration.

### How Does Maven Resolve Conflicts?

Maven generally uses *nearest definition*: a dependency closer to the root project in the graph takes precedence. When distances are equal, declaration order can affect the outcome. `dependencyManagement` enables centralized version control, reducing surprises from transitive dependencies.

### How Does Gradle Resolve Conflicts?

In standard conflict cases, Gradle tends to select the newest requested version. However, version constraints, platforms/BOMs, strict versions, dependency locking, or resolution strategies can alter the outcome. Therefore, read `dependencyInsight` to determine the exact version selected.

**Do not confuse two requested versions in a dependency tree with two versions definitely loaded together.** For the same module in a single configuration, build tools normally pick one version. Still, manually copied JARs, renamed/relocated coordinates, shading, or isolated classloaders can cause multiple versions of similar classes to exist at runtime.

### Table of Conflict Patterns

| Situation | Symptom | How to Handle |
| --- | --- | --- |
| Driver pulled to another version by transitive dependency | Tree/insight shows multiple version requests. | Choose a verified version and manage it centrally. |
| Driver built for a higher JDK than runtime | `UnsupportedClassVersionError`. | Use an appropriate JDK or a driver version supporting the runtime. |
| Driver and server incompatible | Protocol, auth, or feature errors on connection. | Check driver–database compatibility documentation. |
| Class replaced with incompatible API | `NoSuchMethodError`, `AbstractMethodError`. | Inspect stack trace, runtime classes, and dependency resolution. |
| Missing companion library required by driver | `ClassNotFoundException`, `NoClassDefFoundError`. | Check runtime transitive dependencies and packaging. |
| Old driver present in container | Works in IDE, fails or behaves differently on server. | Check classloader order and scope; remove duplicates according to ownership. |
| Lost SPI metadata during shading | Driver class exists, but is not auto-discovered. | Merge `META-INF/services` properly. |

Errors like **bad credentials**, **wrong hostname**, **blocked port**, or **SSL/TLS configuration** can also appear after changing drivers, but do not automatically prove a version conflict.

## 8. Diagnosing Common Runtime Errors

### `No suitable driver found`

Example:

```text
java.sql.SQLException:
No suitable driver found for jdbc:postgresql://localhost:5432/appdb
```

Check first: Is the driver declared? Is the driver JAR present at **runtime**? Does the URL have the right prefix? Was the driver registered via SPI? Did a fat JAR preserve service files? Can the classloader see the driver? Changing the password will not help if `DriverManager` has not identified a driver yet.

### `ClassNotFoundException` and `NoClassDefFoundError`

`ClassNotFoundException` can occur when attempting `Class.forName` for a driver absent from the classpath. `NoClassDefFoundError` typically indicates a previously referenced class could not be found, loaded, or initialized at runtime. Inspect the class name and cause chain, because the missing library could be a secondary dependency of the driver.

### `UnsupportedClassVersionError`

This is usually a **class bytecode incompatibility with the Java runtime**. The project or driver was compiled for a newer JDK than the deployed JRE/JDK, or the driver requires a newer Java version. Check `java -version` at the exact execution site and consult the driver's version documentation.

### `NoSuchMethodError` or `AbstractMethodError`

These errors can occur when source/library code was compiled against one API version, but at runtime loads a different version or an implementation lacking the method. Do not immediately blame the driver: locate the class and method in the stack trace, then cross-check dependencies and class loading sources.

### `Connection refused`, login failed, TLS failure

These errors usually indicate the driver already started processing the URL/connection, but the database or network rejected establishing the session. Check DNS, host, port, firewall, username/password, certificates, and TLS requirements. Only change drivers if there is evidence of a compatibility issue.

## 9. Process for Finding Conflicts and Verifying Fixes

A repeatable workflow:

1. **Record the real environment:** JDK runtime, OS/container, database and server version, build tool, framework. Mask sensitive information in JDBC URLs and logs.
2. **Classify the error:** driver not found, class load failure, missing API, or network/authentication failure.
3. **Read dependency tree/insight:** identify what pulls in the driver and which final version was selected.
4. **Inspect the actual runtime artifact:** are the driver JAR and companion libraries inside the image/JAR/classpath?
5. **Check registration:** list drivers in the same process/classloader where relevant; inspect `META-INF/services` after shading.
6. **Test opening a minimal connection:** confirm driver name/version via JDBC metadata upon connection success.
7. **Verify compatibility:** JDK, database version, security features, and framework.
8. **Apply one controlled change:** fix the version, packaging, or URL for the actual root cause; run tests in a production-equivalent environment.

### Java Diagnostic Code to Inspect the Connecting Driver

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;

public final class DriverDiagnostic {
    public static void main(String[] args) {
        String url = System.getenv("JDBC_URL");
        String user = System.getenv("DB_USER");
        String password = System.getenv("DB_PASSWORD");

        if (url == null || url.isBlank() || user == null || password == null) {
            System.err.println("Missing JDBC_URL, DB_USER, or DB_PASSWORD");
            return;
        }

        try (Connection connection = DriverManager.getConnection(url, user, password)) {
            System.out.println("Database: "
                    + connection.getMetaData().getDatabaseProductName());
            System.out.println("Driver: "
                    + connection.getMetaData().getDriverName());
            System.out.println("Driver version: "
                    + connection.getMetaData().getDriverVersion());
        } catch (SQLException error) {
            System.err.println("JDBC error SQLState=" + error.getSQLState()
                    + ", vendorCode=" + error.getErrorCode());
        }
    }
}
```

This snippet requires **Java 11+** due to `String.isBlank()`; it assumes the driver, database, and environment variables are properly configured. `getDriverVersion()` is self-reported by the driver; still inspect dependency resolution or the JAR source to confirm the real artifact. On error, never write passwords, tokens, or credentials to logs.

## 10. Pinning and Upgrading Versions in a Controlled Manner

Centralizing version management ensures modules use the same driver and reduces the risk of an indirect dependency silently altering runtime behavior.

| Ecosystem | Management Mechanism |
| --- | --- |
| Maven | Parent POM, `dependencyManagement`, and BOMs. |
| Gradle | Version catalogs, platforms/BOMs, constraints, and dependency locking. |
| CI/CD | Build with a defined runtime image/JDK, verify dependencies and final artifacts. |
| Security | Monitor advisories, audit dependencies, and upgrade with testing. |

A **BOM (Bill of Materials)** manages a consistent set of versions, especially useful when a framework prescribes supported driver versions. However, a BOM does not automatically guarantee all choices are compatible with your database server and specific application settings.

Example Gradle version catalog declaration (`gradle/libs.versions.toml`):

```toml
[versions]
postgresql = "VERSION_DA_CHON"

[libraries]
postgresql = { module = "org.postgresql:postgresql", version.ref = "postgresql" }
```

Using it in `build.gradle.kts`:

```kotlin
dependencies {
    runtimeOnly(libs.postgresql)
}
```

Pinning a version is insufficient if you rely on manually downloaded JARs from untracked sources. You must track the **artifact source**, restrict who can change versions, and maintain reproducible builds.

### Pre-Upgrade Checklist for Drivers

- Does the new driver support the JDK in use, including the **actual runtime** in containers?
- Are the driver and database server within the published compatibility range?
- Are there default behavior changes in authentication, TLS encryption, time zone, encoding, or URL properties?
- Do the driver, framework, connection pool, or ORM require specific version combinations?
- Does the current version have published security vulnerabilities? Does the new version introduce breaking API or feature changes?
- Do integration tests cover connections, core reads/writes, transactions, timeouts, and relevant network failures?
- Is there a rollback or safe configuration plan if deployment fails to meet expectations?

There is no single “latest version” to apply blindly across every JDBC environment. Choose versions using compatibility data and testing.

## 11. Real-World Scenarios

### Scenario A — Runs in the IDE, but Server Reports `No suitable driver`

The code only imports `java.sql`, and the driver is declared in Maven/Gradle. When running from the IDE, the runtime classpath includes the driver; however, the deployed artifact contains only the application JAR without dependencies. Fix the **packaging/runtime distribution** so the driver is included, and check the running image and classloader configuration. `Class.forName(...)` cannot compensate for a missing JAR.

### Scenario B — Upgrading the Driver Triggers `UnsupportedClassVersionError`

The new driver requires a higher JDK than the one running in production. Check the exact `java -version` in production, choose a compatible driver version, or upgrade the JDK per project policy. Changing `sourceCompatibility`/`maven.compiler.release` without changing the runtime does not fix a driver compiled for newer bytecode.

### Scenario C — Two Libraries Request Different PostgreSQL Driver Versions

Use `mvn dependency:tree` or `gradlew dependencyInsight` to inspect the version actually selected. Put a compatible version under centralized management and run integration tests against a real database. Do not assume “both drivers will run side by side” just because two graph branches appear.

### Scenario D — Fat JAR Has the Driver Class, but SPI Fails

Check `META-INF/services/java.sql.Driver` inside the shaded artifact and review the packaging plugin's service file merging configuration. Also check the classloader and JDBC URL before deciding to swap drivers.

### Scenario E — One Application Uses Both PostgreSQL and MySQL

Declare both appropriate JDBC drivers, configure distinct `DataSource`/URL/credentials for each database, and verify each connection source uses the right driver. Do not use a shared JDBC URL or rely on JAR ordering to guess the driver.

## 12. Hands-On Exercises

1. **Maven:** Create a Java project using only `java.sql.*`, and declare the PostgreSQL driver with `scope=runtime`. Explain why the code compiles without directly referencing `org.postgresql.*` classes.
2. **Gradle:** Add the driver with `runtimeOnly`, run `dependencies --configuration runtimeClasspath` and `dependencyInsight`; record the selected version.
3. **Classpath:** Compare running from the IDE with running a bare JAR. When the JAR lacks the driver, construct the proper runtime classpath and rerun.
4. **SPI:** Run `ListDrivers` with and without the driver present; explain the difference between a JAR on disk and a driver registered/visible inside the process.
5. **Conflicts:** In a test project, create two dependency branches requesting different versions of the same driver. Use resolution tools to find the selected version and the rule that caused it.
6. **JDK compatibility:** Determine the minimum JDK required by a candidate driver version and compare it with the actual JDK on the server.
7. **Upgrade:** Write a test result table for a planned driver: version, JDK, database server, TLS/auth, basic query, transaction, and deployment result.

## Self-Check

**Does adding `import java.sql.Connection` automatically bring in the PostgreSQL driver?** No. The Java API and the JDBC driver are separate components.

**Is `runtimeOnly` enough when code imports `org.postgresql.PGConnection`?** Not for source code that needs that type to compile; an appropriate compile dependency is required.

**Do Maven and Gradle always load two versions when two dependencies request the same module?** No. Usually the build tool resolves a single version for a given classpath; verify in practice.

**Does calling `Class.forName("org.postgresql.Driver")` fix a missing driver JAR?** No. It cannot download missing dependencies from a repository into the JVM.

**Does a new driver running on a developer machine guarantee production works?** No. You must verify the JDK, database, framework, packaging, security configuration, and test in an equivalent environment.

## Key Takeaways

- **JDBC API differs from JDBC driver**: `java.sql` comes with Java, while the corresponding driver must be present at runtime.
- **Maven/Gradle** manage drivers by coordinates, scope/configuration, transitive dependencies, and version; `runtime`/`runtimeOnly` fits when source code uses only the standard JDBC API.
- Modern drivers are usually discovered via **Service Provider**; wrong classpath, classloader issues, or losing `META-INF/services` during packaging can cause `No suitable driver`.
- **Version conflicts** must be analyzed using dependency tree/insight and the running artifact, not inferred from two version requests.
- Before upgrading a driver, evaluate **JDK, database server, TLS/auth, framework, security advisories, and rollback plan**, then run integration tests.
- Centralize version management, avoid untracked manual JARs, and always verify in the real runtime environment.

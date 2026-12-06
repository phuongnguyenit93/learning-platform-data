# Checking Dependencies and Resources When Upgrading MyBatis or Drivers

Bumping a version line does not guarantee the application will run with the intended libraries. Versions can be overridden by a BOM or dependency management, a transitive dependency can pull in another library, and the final artifact might lack Mapper XML files or metadata required by classloading.

With MyBatis, an upgrade spans multiple layers: MyBatis core, MyBatis Spring, Spring Boot Starter if present, the JDBC driver, connection pool, JDK, and database server. A combination that compiles cleanly can still fail at startup, parameter binding, result reading, batch execution, or transaction completion.

This article guides how to inspect the dependency and resource chain from build declarations to runtime, then verify key JDBC/MyBatis contracts before deploying.

## 1. Define Change Scope and Compatibility Paths

List all involved components:

| Component | What to Record |
| --- | --- |
| MyBatis core | Declared version, resolved version, and runtime version |
| MyBatis Spring | Compatibility with MyBatis and the Spring generation in use |
| Spring Boot Starter | Accompanying dependencies and auto-configuration mechanisms |
| JDBC driver | Actual version, supported database server/JDK, connection properties |
| Connection pool | Version, integration, and how properties pass down to the driver |
| JDK | Build and runtime versions, bytecode level, reflection/modules |
| Database | Product, server version, and relevant session settings |
| Plugins/extensions | Libraries relying on MyBatis APIs or internal behavior |

Compatibility tables and release notes must be checked for the exact target versions. Do not assume two libraries sharing a major version are compatible, or that a patch version will not affect behavior you rely on.

If the application uses a Starter and BOM, understand the version set they manage before forcing MyBatis core to a different version on its own. Overrides can be valid, but require compatibility evidence and testing for the final combination.

Keep upgrade scope clear. Changing JDK, driver, framework, and packaging simultaneously requires verification steps granular enough to isolate fault sources; changing everything at once makes root-cause analysis and rollback harder.

## 2. Check Resolved Versions, Not Only Build Files

### 2.1. Maven

PowerShell example using the project wrapper:

```powershell
.\mvnw.cmd dependency:tree "-Dincludes=org.mybatis:*,org.mybatis.spring.boot:*,org.postgresql:postgresql,com.mysql:mysql-connector-j"
```

The filter illustrates only a few common coordinates. Adjust for your actual driver, pool, and extensions; projects using other drivers or legacy coordinates need appropriate filters.

Read for:

- Which dependency brings MyBatis/driver into the project.
- Final selected version.
- Versions omitted due to conflicts or dependency management.
- Which scope actually places the library onto runtime.
- Whether test dependencies are masking a missing production dependency.

When versions are managed by a parent/BOM, inspect the effective configuration of the artifact-producing module. A version property declared without being referenced by a dependency will not produce the intended change.

### 2.2. Gradle

Example:

```powershell
.\gradlew.bat dependencies --configuration runtimeClasspath
.\gradlew.bat dependencyInsight --dependency mybatis --configuration runtimeClasspath
.\gradlew.bat dependencyInsight --dependency postgresql --configuration runtimeClasspath
```

In multi-module builds, run against the application module, such as `:app` tasks. `runtimeClasspath` is an example for a standard Java source set; use the actual configuration if the project structure differs.

`dependencyInsight` explains why a version was chosen, including constraints, platforms, or resolution rules. Do not assume Maven and Gradle always resolve conflicts identically.

### 2.3. Keep Builds Reproducible

Use deterministic versions and whatever locking/constraint mechanism the project enforces. Dynamic versions or snapshot dependencies allow build outputs to shift even when application code stays unchanged.

Archive before-and-after dependency evidence in the project's upgrade record. Especially watch for unexpected changes: bumping a Starter can update more dependencies than MyBatis core alone.

## 3. Inspect the Actual Deployable Artifact

The dependency tree is build-time evidence, not the complete runtime payload. Artifacts can be transformed by repackaging, shading, assembly, or container builds.

For a JAR, list relevant entries:

```powershell
jar tf '.\target\app.jar' |
    Select-String 'mybatis|postgresql|mysql-connector|mappers/|mybatis-config.xml'
```

Substitute the actual artifact, including JARs in `build/libs` for Gradle. In a Spring Boot executable JAR, libraries typically reside under `BOOT-INF/lib`, and application resources under `BOOT-INF/classes`.

Confirm:

1. Expected dependencies are present, with no unintended older version remaining.
2. Required Mapper XML and configuration files exist in the artifact/runtime classpath.
3. The artifact placed into the deployment image/package is the exact one inspected.
4. The startup command uses the right launcher mechanism for the artifact type.

If Mapper XML or metadata lives inside a dependency, listing entries of the outer JAR does not recursively list contents of nested JARs. Inspect the relevant dependency JAR when needed.

JAR filenames provide orientation but do not replace version verification. A renamed, shaded, or metadata-incomplete artifact can make filename-based inference wrong.

## 4. Verify Running Libraries via Runtime Metadata

### 4.1. Class Loading Source

You can retrieve the source location of a MyBatis class as diagnostic data:

```java
import java.security.CodeSource;
import java.security.ProtectionDomain;

import org.apache.ibatis.session.SqlSession;

static String sourceOf(Class<?> type) {
    ProtectionDomain domain = type.getProtectionDomain();
    CodeSource source = domain == null ? null : domain.getCodeSource();
    return source == null
        ? "<unavailable>"
        : source.getLocation().toExternalForm();
}

String myBatisSource = sourceOf(SqlSession.class);
String myBatisVersion =
    SqlSession.class.getPackage().getImplementationVersion();
```

`Implementation-Version` can be `null` if the manifest or packaging omits it. The source path also depends on the classloader and artifact type; keep it as diagnostic evidence rather than writing business logic that parses that URL string.

When multiple classloaders exist or old dependencies are injected by the runtime environment, class source locations distinguish the intended artifact from the library actually loaded.

### 4.2. Driver and Database of the Active Connection

Read metadata from an actual connection obtained from the datasource under check:

```java
DatabaseMetaData metadata = connection.getMetaData();

String driverName = metadata.getDriverName();
String driverVersion = metadata.getDriverVersion();
String databaseName = metadata.getDatabaseProductName();
String databaseVersion = metadata.getDatabaseProductVersion();
```

These types come from `java.sql`; acquire and release the connection according to the application's resource management model.

This is metadata of the active connection. Listing drivers loaded in `DriverManager` alone does not prove which driver serves a specific datasource. `connection.getClass()` also usually reveals the pool's proxy class rather than the underlying driver class.

With multiple datasources, inspect each datasource. Record necessary names/versions while avoiding putting credentials or URLs with secrets into logs.

## 5. Inventory MyBatis Resources and Driver Resources

### 5.1. Mapper XML

Expected paths should stay stable across builds, for example:

```text
mappers/orders/OrderMapper.xml
```

In the source tree, the file might sit at:

```text
src/main/resources/mappers/orders/OrderMapper.xml
```

Inside a Spring Boot executable JAR, the entry might be:

```text
BOOT-INF/classes/mappers/orders/OrderMapper.xml
```

Classpath lookup configurations still use the resource path without prepending the physical `BOOT-INF/classes` prefix.

Upgrading build plugins or restructuring modules can expose a resource setup that previously relied on the IDE. Watch especially for XML sitting next to `.java` files without being declared as resources, or XML placed only in `src/test/resources`.

### 5.2. Configuration Files and Profiles

Inspect the configuration sources actually used:

- `mybatis-config.xml` if present.
- `application.yml` and active profiles.
- External configuration or overriding environment variables.
- Java configuration manually constructing `SqlSessionFactory`.

Verify property names and binding behavior for the target Starter version. A property no longer read may cause no compilation error while silently dropping expected handlers, mapper locations, or timeouts.

Avoid maintaining two sources configuring the same setting without knowing which takes precedence. For manually constructed factories, confirm they receive required resources and settings rather than assuming auto-configuration properties apply automatically.

### 5.3. TypeHandlers, Aliases, and Plugins

Package scans and class names in XML must remain valid after refactors or dependency changes. Verify custom classes exist in the runtime artifact and can be instantiated by the active mechanism.

A handler present in source does not prove it is registered in the right `Configuration`. A compiling plugin does not prove intercepted method signatures, plugin ordering, and SQL rewrites still hold on the new version.

### 5.4. Service Descriptors and Special Packaging

JDBC drivers may be discovered via service provider metadata such as:

```text
META-INF/services/java.sql.Driver
```

If the application relies on this mechanism, shading/assembly must preserve or merge descriptors appropriately. Explicit driver-class configuration follows a different loading path; do not blame every driver error on a missing descriptor.

For native images or packaging with custom reflection/resource processing, verify metadata and build steps specific to that artifact type. A JAR running on the JVM does not prove a native image contains all Mapper XML and constructor metadata.

## 6. Detecting Duplicate Resources and Mixed Library Versions

One logical resource path can appear across multiple dependencies. You can inspect a specific path:

```java
ClassLoader loader = OrderMapper.class.getClassLoader();
Enumeration<URL> resources =
    loader.getResources("mappers/orders/OrderMapper.xml");

while (resources.hasMoreElements()) {
    System.out.println(resources.nextElement());
}
```

`Enumeration` and `URL` belong to `java.util` and `java.net`. The snippet illustrates diagnostics only; use a scoped logger in real applications.

Multiple matches signal that resource ownership needs inspection. If two XML files with identical namespaces and statement IDs are both loaded, duplicate declaration errors may occur. If only one is picked by classpath order, an older copy may cause behavior to diverge from the code you are reading.

Similarly, a library may exist outside the artifact via startup classpaths or container mechanisms. Verify classloading sources and actual dependency lists instead of adding exclusions by guesswork.

| Runtime Error | Inspection Direction |
| --- | --- |
| `NoSuchMethodError` | Binary-incompatible library mix or stale class loaded |
| `ClassNotFoundException` | Missing runtime dependency, wrong class name, or package change |
| `UnsupportedClassVersionError` | Runtime JDK does not support the library's bytecode level |
| Reflection/module access errors | JDK, class structure, and supported version capabilities |
| Mapped statement not found | Unloaded XML/annotations, wrong namespace/ID, or wrong factory |
| Duplicate statement | Duplicate resources/registrations or two sources declaring the same statement |

## 7. Testing JDBC Contracts Whose Behavior Often Shifts

### 7.1. Parameter Binding and Dynamic SQL

Test null parameters, empty lists, large lists, `<foreach>`, `<bind>`, and critical dynamic branches. Capture final SQL along with bind order and types when differences arise.

Drivers can react differently to null handling or specific type representations. If a mapping requires an explicit JDBC type, declare the accurate data type. Do not flip a global null setting just to silence one statement without checking remaining impact.

### 7.2. Results, Constructors, and TypeHandlers

Verify column aliases/labels, JavaBean or constructor mapping, enums, and custom domain types. For JSON, UUID, ARRAY, or database-specific types, test with the target driver and server.

Test values should include nulls, Unicode strings, numeric boundary values, and domain-invalid inputs. "Throws no exception" is insufficient if values convert incorrectly.

### 7.3. Decimals and Temporal Types

Verify precision/scale, rounding, and numeric ranges. For temporal types, distinguish `LocalDateTime`, `Instant`, `OffsetDateTime`, and SQL types with or without timezones.

Record the timezone/session settings used during testing. Identical display strings may not represent the same instant, and changing drivers can expose previously hidden assumptions.

### 7.4. Generated Keys and Batches

Verify generated IDs populate the right object and row, including multi-row/batch inserts if used.

JDBC batch results do not always provide exact row counts per statement. You may see markers indicating success with unknown row count, or driver-specific failure behavior. Test both full success and partial failure under the designed transaction model.

Do not automatically retry a batch merely because results differ from before without knowing what executed and committed. Idempotency and transaction boundaries dictate recovery paths.

### 7.5. Transactions and Errors

Verify commit, rollback, timeout/cancel, and connection reuse after errors. With Spring, the transaction manager must manage the right datasource and the factory must continue using the proper transaction mechanism.

Inspect how exceptions are classified/translated in critical flows. Matching verbatim driver error strings is fragile; use exception types and codes aligned with application strategy.

When connections drop at commit time, the outcome may remain unconfirmed by the application. Handling procedures need reconciliation or idempotency, rather than assuming every connection error means the database wrote nothing.

## 8. Testing Operational Behaviors Unexposed by Unit Tests

| Behavior | What to Verify |
| --- | --- |
| Fetch and Cursor | Does the driver actually fetch in chunks; do session/cursor lifecycles stay valid? |
| Memory | Peaks during reading/mapping/serialization and object retention in caches |
| Prepared statements | Bind types, preparation strategy, and performance with skewed data |
| Connection pool | Acquire, usage, validation, and connection creation errors |
| Timeouts | Units, scope, and connection/transaction state after timeout |
| TLS/authentication | Combinations supported by driver/server and environment security requirements |
| Cache/plugins | Keys, invalidation, SQL rewrites, and plugin ordering |
| Multiple datasources | Each driver/factory/manager configured properly and isolated |

URL parameters or connection properties can have driver-specific names, units, and semantics. Cross-check configuration against target versions, including defaults the application previously relied upon.

If connections fail after upgrading due to authentication/TLS, investigate supported settings and corresponding trust material. Making a connection "work" by disabling verification does not prove an operationally sound configuration.

Performance should be measured on both normal paths and edge cases: high row counts, large batches, lock waits, cache misses, and representative concurrency. Unit tests using mock JDBC cannot verify these behaviors.

## 9. Targeted Startup Checks

You can verify critical statements in the factory:

```java
String statementId =
    "com.example.order.OrderMapper.findById";

boolean registered = sqlSessionFactory.getConfiguration()
    .hasStatement(statementId);

if (!registered) {
    throw new IllegalStateException(
        "Missing statement: " + statementId
    );
}
```

This check neither executes SQL nor validates the full database contract. It helps detect missing resources/registrations before a live request hits that method.

For TypeHandlers relying on global registration, check the exact Java/JDBC type in the active factory's registry. If a mapping specifies a handler directly, inspect that mapping rather than relying solely on a registry lookup.

Startup checks should focus on key boundaries. Do not run bulk write queries in live environments merely to prove dependencies upgraded successfully.

## 10. Running Tests Against the Packaged Build

Running from an IDE or test classpath can expose resources and dependencies absent from the production artifact. After source-level tests:

1. Build following the project's release pipeline.
2. Inspect dependencies and resources inside the final artifact.
3. Launch the artifact with JDK, profiles, and configuration matching the target environment.
4. Query runtime metadata to confirm expected MyBatis/driver versions.
5. Exercise read/write flows against a test database.
6. Observe startup logs, pool, transactions, exceptions, and business outcomes.

For Spring Boot executable JARs, use the appropriate launcher, typically `java -jar`. For containers, verify the image holds the right JAR and the running image matches the candidate build.

If a native image or another packaging format is the actual release artifact, test that exact artifact. Do not substitute a regular JAR and consider verification complete.

## 11. Deployment with Baseline Comparison and Rollback Path

An upgrade plan can follow:

```text
Current build
   -> record dependency/runtime/resource baseline
   -> build candidate
   -> compatibility and packaged artifact tests
   -> representative load test
   -> controlled-scope rollout
   -> compare metrics and behavior
   -> expand per release process
```

Compare before/after over equivalent scope: error rates, exception types, query counts, latency, pool wait/usage, transaction durations, and memory. Clean startup logs alone do not prove the driver did not alter batch paths or cancellation timings under load.

Retain the previous artifact and needed configuration to roll back per project procedures. If schema or data representation changed, verify whether the older version still reads/writes properly after the candidate has run.

Decouple breaking schema changes from a pure library upgrade whenever possible. Recoverability depends on data and configuration, not merely reverting one version line.

## 12. Minimum Evidence Record

| Category | Evidence |
| --- | --- |
| Scope | Components/versions before and after, reason for upgrade |
| Resolution | Dependency tree/insight and transitive changes |
| Artifact | Build identifier and packaged resources/drivers |
| Runtime | Classloading source when needed, driver/server/JDK metadata |
| Correctness | Results of key bind, mapping, batch, and transaction flows |
| Operations | Load, latency, error, pool, memory, and timeout comparisons |
| Recovery | Prior artifact/config and data compatibility conditions |

An upgrade is complete when three pieces of evidence connect: the build resolved the right dependencies, the artifact/runtime loaded the right libraries and resources, and data/transaction/operational contracts remain verified on the target combination.
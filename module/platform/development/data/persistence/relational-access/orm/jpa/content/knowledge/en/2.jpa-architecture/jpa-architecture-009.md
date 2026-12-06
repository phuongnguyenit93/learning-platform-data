# Checking Specification Version and Effective Support in JPA

In ORM architecture, asking "which JPA version is this project using?" is often not enough to determine whether a feature will work. An application may declare **Jakarta Persistence API 3.1**, compile the corresponding annotations and methods, yet run with an older **persistence provider**, overridden library versions, an application server supplying a different implementation, or a database lacking support for the required data type.

Therefore, you must examine **two distinct yet related questions**:

1. **Specification version:** what does the standard contract targeted by the application define?
2. **Effective support:** does the entire running stack actually implement that feature with the configuration and database in use?

This lesson explains how to read and cross-check versions across the Java Persistence ecosystem, inspect build-time and runtime dependencies, consult authoritative evidence sources, and confirm with real integration tests.

## 1. Map of version layers in a JPA application

JPA (Java Persistence API) is the familiar name from Java EE generations; in the Jakarta EE ecosystem, the specification is named **Jakarta Persistence**. The name "JPA" is still widely used to refer to this persistence architecture/API model.

```text
                  APPLICATION SOURCE CODE
        Entity, JPQL, Criteria, EntityManager
                             |
                             v
                 PERSISTENCE SPECIFICATION
              Standard API and behavior rules
                             |
                             v
                       API ARTIFACT
       javax.persistence-api / jakarta.persistence-api
                             |
                             v
                    JPA IMPLEMENTATION
             Hibernate ORM / EclipseLink / ...
                             |
                             v
                   FRAMEWORK / CONTAINER
      Spring, Jakarta EE server, Quarkus, boot config
                             |
                             v
                      JDBC + DIALECT
                Driver, SQL mapping, DDL
                             |
                             v
                         DATABASE
                   PostgreSQL, Oracle, ...
```

These are **roles**, not necessarily completely independent libraries. A framework may manage the provider version, and the provider may pull in the API artifact transitively. In a Jakarta EE server, the container may supply both the API and implementation.

| Component | What does it determine? | Evidence to inspect |
|---|---|---|
| **Jakarta Persistence specification** | List of standard features, API usage, and required behavior | Specification docs, API docs, release notes |
| **API artifact** | Classes/annotations/methods available at compile time; `javax.persistence` or `jakarta.persistence` package | Dependencies and classpath/module path |
| **Persistence provider** | How `EntityManager`, JPQL, mapping, dirty checking, lazy loading, etc. are implemented | Hibernate ORM/EclipseLink version, spec support docs |
| **Framework/container** | How `EntityManagerFactory` is initialized, transactions managed, provider and dependencies selected | BOM, dependency management, configuration, startup logs |
| **JDBC driver and SQL dialect** | Connectivity, data type transfer, compatible SQL generation | Driver/dialect version, SQL logs, datasource config |
| **Database management system** | SQL execution capability, column types, locks, transactions, constraints, etc. | Actual database version, vendor docs, integration tests |

**Core principle:** having the API classes on the classpath only confirms that the application *sees the API contract*. It **does not prove** that the running provider fully implements that contract.

## 2. Which version does "JPA version" mean?

### 2.1. Distinguishing Java EE JPA from Jakarta Persistence

Some milestones help identify API branches:

| Specification line | Persistence package | Architectural note |
|---|---|---|
| **JPA 2.2** (Java EE) | `javax.persistence.*` | API branch prior to the namespace transition to Jakarta |
| **Jakarta Persistence 3.0** | `jakarta.persistence.*` | Namespace moved from `javax.persistence` to `jakarta.persistence` |
| **Jakarta Persistence 3.1** | `jakarta.persistence.*` | Further API additions; e.g. standardized `GenerationType.UUID` |
| **Jakarta Persistence 3.2** | `jakarta.persistence.*` | A specification version after 3.1; release notes must be checked for added/changed features |

These are **illustrative milestones**, not a claim about the latest version at all times. Before upgrading or choosing new features, check the official specification index: [Jakarta Persistence Specifications](https://jakarta.ee/specifications/persistence/).

Changing `javax.persistence` to `jakarta.persistence` changes package names across source code, annotations, bytecode, descriptors, and integration libraries. You cannot assume a provider built for the older API will understand entities written in the new namespace simply because a new API JAR was added.

Example of two declarations from **two different API lines**:

```java
// Java EE / JPA 2.2 line
import javax.persistence.Entity;
import javax.persistence.Id;
```

```java
// Jakarta Persistence 3.x line
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
```

The annotation simple names are identical, yet the two annotation classes have different fully qualified names. Changing imports alone does not resolve incompatibility in providers, frameworks, and extension libraries.

### 2.2. API version differs from implementation version

Two Maven coordinates carry different meanings:

```text
jakarta.persistence:jakarta.persistence-api
    -> API artifact of the Jakarta Persistence specification

org.hibernate.orm:hibernate-core
    -> An implementation (Hibernate ORM), with its own versioning scheme
```

"Hibernate ORM 6.x" **does not mean** "Jakarta Persistence 6.x". Provider version numbers do not need to match specification version numbers. Likewise, Spring Boot, Jakarta EE Platform, EclipseLink, or JDBC driver version numbers are not Persistence API version numbers.

A provider may support a given specification while also providing **proprietary extensions** such as custom annotations, custom types, or extra query syntax. A feature working on that provider may still be **non-portable** to another provider.

### 2.3. Requested configuration differs from verified support

The following pieces of evidence carry different weight:

```text
pom.xml/Gradle declares API 3.1
  -> Intent to use API 3.1, not guaranteed to be the final resolved version.

persistence.xml version="3.1"
  -> Declared descriptor version, does not prove the provider fully supports 3.1.

Source compiles with GenerationType.UUID
  -> Compiler sees this enum constant, does not prove the DB works.

Startup log prints provider version
  -> Shows actual provider, must cross-check compatibility and config.

Integration test persist -> flush -> clear -> find passes
  -> Evidence the feature ran in that specific test environment.
```

Confidence increases when combining multiple forms of evidence, yet **passing on H2 does not automatically prove full compatibility with Oracle or PostgreSQL**.

## 3. Define feature requirements before looking up versions

Do not merely ask "does the provider support Jakarta Persistence 3.1?"; specify the concrete operation needed.

For example, a functional requirement might be:

> Entity with a `UUID` primary key; uses `@GeneratedValue(strategy = GenerationType.UUID)`; can be persisted, reloaded, and queried on the deployment environment's PostgreSQL.

From that requirement, several questions must be answered:

1. **Specification:** in which Jakarta Persistence version was this feature defined?
2. **API:** does the resolved dependency contain the required enum constant/annotation?
3. **Provider:** does the provider version support the feature as standard or as an extension?
4. **Runtime:** is the actual loaded version the same as at build time?
5. **Database:** how is UUID mapped to SQL columns and values?
6. **Verification:** do persist, flush, clear, find, and queries succeed against the target database?

Another application using only `@Entity`, `@Id`, and simple JPQL may not need to upgrade just to adopt a newer API. Versioning decisions should stem from **needed features, compatibility, and support policies**, not merely chasing the highest version number.

## 4. Checking resolved versions in the build system

### 4.1. Why looking only at `pom.xml` or `build.gradle` is not enough

Build files can involve:

- Explicit dependency versions.
- Versions managed by a **BOM/platform**.
- Versions managed by a parent POM.
- Transitive dependencies pulling in another API/provider.
- Different configurations for `compileClasspath`, `runtimeClasspath`, and `testRuntimeClasspath`.
- Overrides from dependency constraints, resolution rules, or an application server.

To know "what is actually there", inspect the **resolved dependency graph** for the exact module and classpath. The commands below are developer checks within the project; they do not replace inspecting the deployed runtime.

### 4.2. Maven: reading the effective dependency tree

If using Maven Wrapper on Windows:

```powershell
.\mvnw.cmd dependency:tree
```

Filter specifically for the API:

```powershell
.\mvnw.cmd dependency:tree "-Dincludes=jakarta.persistence:jakarta.persistence-api"
```

Check the implementation as well, such as Hibernate:

```powershell
.\mvnw.cmd dependency:tree "-Dincludes=org.hibernate.orm:hibernate-core"
```

For legacy projects, check the artifact in the old namespace:

```powershell
.\mvnw.cmd dependency:tree "-Dincludes=javax.persistence:javax.persistence-api"
```

Dependencies managed by a BOM or parent can be inspected via:

```powershell
.\mvnw.cmd help:effective-pom
```

On Linux/macOS, use `./mvnw` accordingly. If the project has no wrapper, use `mvn`. In multi-module Maven builds, run in the packaging module or select the target module with `-pl` so the output reflects the relevant classpath.

Suppose the illustrative output is:

```text
+- jakarta.persistence:jakarta.persistence-api:jar:3.1.0:compile
\- org.hibernate.orm:hibernate-core:jar:<provider-version>:runtime
```

Meaning: API dependency 3.1.0 appears in the graph, while the provider version must be read from the **concrete value** returned by Maven. `<provider-version>` is an illustrative placeholder, not an actual version number.

Do not claim compatibility from these two lines alone: check the support matrix of that exact provider release.

### 4.3. Gradle: inspecting `runtimeClasspath` and version selection reasons

If using Gradle Wrapper on Windows:

```powershell
.\gradlew.bat dependencies --configuration runtimeClasspath
```

Locate a specific dependency and why its version was selected:

```powershell
.\gradlew.bat dependencyInsight --dependency jakarta.persistence-api --configuration runtimeClasspath
```

```powershell
.\gradlew.bat dependencyInsight --dependency hibernate-core --configuration runtimeClasspath
```

Also check the legacy API if migrating from JPA 2.2:

```powershell
.\gradlew.bat dependencyInsight --dependency javax.persistence-api --configuration runtimeClasspath
```

On Linux/macOS, use `./gradlew`. If the application module is named `app` in a multi-project Gradle build, the command can look like:

```powershell
.\gradlew.bat :app:dependencyInsight --dependency hibernate-core --configuration runtimeClasspath
```

Distinguish:

| Classpath | Question to check |
|---|---|
| `compileClasspath` | Which APIs does source code see during compilation? |
| `runtimeClasspath` | Which artifacts does the application run with in normal configuration? |
| `testRuntimeClasspath` | Which provider, driver, and libraries do tests use? |

If tests use a different provider than production runtime, passing tests may not validate the real deployment combination.

### 4.4. With Spring Boot or version-managing frameworks

When a framework supplies a BOM/dependency management, versions of Hibernate, Jakarta Persistence API, drivers, and integration libraries are typically selected as a **tested version set**. Bumping one artifact individually can break compatibility between framework libraries and the provider.

For example:

```text
Spring Boot application
    -> dependency management selects hibernate-core
    -> hibernate-core depends on runtime libraries
    -> persistence API resolves according to the final graph
```

A safe workflow is: identify the framework version in use; read that release's compatibility documentation; inspect the final dependency graph; then run the application's integration tests. Do not assume "Hibernate is compatible" simply because an arbitrary version number was declared in the build file.

In a full Jakarta EE container, many dependencies may be marked `provided` (Maven) or `compileOnly` (Gradle). In that case, **the actual implementation comes from the server**, so reading only the application's dependency graph misses critical components.

## 5. Inspecting the provider and database actually running

### 5.1. From configuration to runtime evidence

Places typically worth inspecting:

- Startup logs showing the name/version of Hibernate ORM or EclipseLink.
- Configured provider selected in `persistence.xml`, framework, or container.
- App server documentation and configuration if the provider is server-supplied.
- Artifacts present inside the deployment package: executable JAR, WAR, container image, server module directories.
- Driver and database versions retrieved from a real connection.

Example declaring the provider in `persistence.xml`:

```xml
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             version="3.1">
    <persistence-unit name="shopPU">
        <provider>org.hibernate.jpa.HibernatePersistenceProvider</provider>
    </persistence-unit>
</persistence>
```

This is only a minimal illustrative descriptor. Datasource, transaction, and entity scanning configuration depend on the deployment environment. The value `version="3.1"` describes the persistence XML schema version; **it does not upgrade Hibernate** and does not prove the runtime runs 3.1.

If the app server or framework selects the provider automatically, the configuration might not declare `<provider>` directly. When multiple providers exist, verify which provider is actually bootstrapped rather than relying on a JAR merely being present.

### 5.2. Reading Hibernate's version when the project uses Hibernate

Hibernate-specific API can be used in diagnostic code:

```java
String providerVersion = org.hibernate.Version.getVersionString();
System.out.println("Hibernate ORM runtime: " + providerVersion);
```

This approach **depends on Hibernate**, not a portable Jakarta Persistence API. When using EclipseLink or another provider, inspect logs or diagnostics provided by that specific provider.

Notes:

- The actual runtime class name of `EntityManagerFactory` may be a framework-generated proxy; it is not reliable standalone proof of version.
- `EntityManagerFactory.getProperties()` exposes configuration properties, yet Jakarta Persistence does not guarantee a standard key holding "the specification version supported by the implementation".
- `Package.getImplementationVersion()` can return `null` when the manifest lacks metadata; do not treat it as the sole source of truth.
- A "started successfully" log proves it booted in that environment, not that all mapping/query features work.

### 5.3. Retrieving driver and database info via JDBC

When the application has a `DataSource`, read metadata from an **actual** connection:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class DatabaseVersionProbe {
    public static void printVersions(DataSource dataSource)
            throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            DatabaseMetaData meta = connection.getMetaData();

            System.out.println("Database: "
                + meta.getDatabaseProductName());
            System.out.println("Database version: "
                + meta.getDatabaseProductVersion());
            System.out.println("JDBC driver: "
                + meta.getDriverName());
            System.out.println("JDBC driver version: "
                + meta.getDriverVersion());
        }
    }
}
```

`javax.sql.DataSource` and `java.sql.*` are Java SE/JDBC APIs. **Do not change `javax.sql.DataSource` to `jakarta.sql.DataSource`** when migrating JPA to Jakarta: this JDBC package was not part of the migrated namespace set.

Metadata details should be recorded as environment evidence (development, CI, staging, production). The exact same application binary can behave differently on another database version, another driver, or a differently configured server.

### 5.4. For packaged applications and application servers

Inspect dependencies not only in source, but also **inside the deployment artifact**:

```text
Source / build dependencies
       |
       v
Package: executable JAR / WAR / OCI image
       |
       v
Container class loader + server modules
       |
       v
Actual bootstrapped provider
```

For instance, a WAR contains `jakarta.persistence` APIs yet gets deployed to a container supplying only `javax.persistence`-style libraries; compiling cleanly will not enable the runtime to recognize entities.

In multi-classloader systems, conflicts can arise when a module packages a different provider version than the server supplies. Review class-loading rules and how the server provides Jakarta EE APIs instead of dropping arbitrary JARs into deployment directories without understanding compatibility.

## 6. Determining to what extent a feature is "supported"

"Support" has multiple levels. Record the level of evidence:

| Level | Evidence | What is known | What is not yet guaranteed |
|---|---|---|---|
| **A — In the specification** | Specification documents the feature | Feature belongs to the standard contract at a specific version | That the project uses that version |
| **B — In the API** | Source compiles against resolved artifact | Type/annotation/method exists at compile time | That the implementation understands and runs it properly |
| **C — Provider claims support** | Compatibility matrix, release notes, official issues, or certification | Vendor declares support scope | That the specific database environment is verified |
| **D — Runtime stack confirmed** | Dependency graph, build artifact, startup log, and JDBC metadata | Exact versions of loaded components are known | That the feature works in the target use case |
| **E — Verified by real integration** | Test on target provider, driver, database, and config | Feature is confirmed under test conditions | All future configurations/use cases |

**TCK (Technology Compatibility Kit)** is the compliance test suite for a specification. If a product or release has official compatibility results/certification, that is valuable compliance evidence. However, it does not mean every SQL extension, every database version, vendor feature, or application configuration has been tested.

Authoritative documentation sources to cross-check, prioritizing **version-exact** information:

1. Official Jakarta Persistence page for specifications and release notes: <https://jakarta.ee/specifications/persistence/>.
2. API/specification docs for the exact selected version.
3. Compatibility, migration, and user guides for the implementation in use, such as <https://hibernate.org/orm/documentation/> or <https://eclipse.dev/eclipselink/>.
4. Dependency management documentation of the framework/container for the exact release.
5. JDBC driver and DBMS documentation for the exact version.
6. Integration tests and logs from the project's real environments.

Do not rely solely on a forum post or an example targeting another version. A feature might **work via an extension** in one provider without being defined correspondingly in the targeted specification.

## 7. Complete verification example: standard UUID key generation

### 7.1. Requirement and verification points

Suppose you want to use `GenerationType.UUID`, a key generation strategy introduced in Jakarta Persistence 3.1.

Conditions to confirm:

- Resolved API includes `jakarta.persistence.GenerationType.UUID`.
- Provider version documents support for this key generation strategy.
- Actual running provider matches the expected version.
- Mapping of `java.util.UUID` is handled properly by the target database.
- `persist`, `flush`, reload by key, and rollback/commit behave as expected.

### 7.2. Illustrative entity

```java
package com.example.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.util.UUID;

@Entity
@Table(name = "version_probe")
public class VersionProbe {

    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private UUID id;

    @Column(nullable = false)
    private String label;

    protected VersionProbe() {
        // JPA instantiates objects via a no-argument constructor.
    }

    public VersionProbe(String label) {
        if (label == null || label.isBlank()) {
            throw new IllegalArgumentException("label must not be blank");
        }
        this.label = label;
    }

    public UUID getId() {
        return id;
    }

    public String getLabel() {
        return label;
    }
}
```

Being able to declare `GenerationType.UUID` confirms only that **the API is new enough to compile**. Do not conclude from this step that the provider supports it.

### 7.3. Testing the persistence path

The example below accepts an `EntityManagerFactory` already configured to point to a test database. It uses `RESOURCE_LOCAL` transactions; if the application uses container-managed JTA transactions, run the same verification idea inside a container/framework-managed transaction instead of calling `getTransaction()` directly.

```java
package com.example.persistence;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import java.util.UUID;

public final class VersionProbeCheck {

    public static void verify(EntityManagerFactory emf) {
        EntityManager em = emf.createEntityManager();
        try {
            em.getTransaction().begin();

            VersionProbe created = new VersionProbe("JPA check");
            em.persist(created);
            em.flush();

            UUID generatedId = created.getId();
            if (generatedId == null) {
                throw new AssertionError("UUID was not generated");
            }

            em.clear(); // Force find to read back from an empty persistence context.
            VersionProbe loaded = em.find(
                VersionProbe.class, generatedId
            );

            if (loaded == null
                    || !"JPA check".equals(loaded.getLabel())) {
                throw new AssertionError(
                    "Persist / reload did not work"
                );
            }

            em.getTransaction().rollback(); // Leave no test data behind.
        } catch (RuntimeException | Error failure) {
            if (em.getTransaction().isActive()) {
                em.getTransaction().rollback();
            }
            throw failure;
        } finally {
            em.close();
        }
    }
}
```

The test exercises the `persist -> flush -> clear -> find` path; because `clear` was called, `find` must re-fetch state from persistence rather than merely reading the instance already sitting in the first-level cache. This test also relies on the `version_probe` schema/table already existing or being created by the test setup. On a concrete DB, inspect the generated UUID column type and actual SQL queries.

For more thorough CI verification, add a case that commits the transaction, opens a new transaction, and looks up the entity again. That confirms the **committed data** path, not just flushing and reloading within the same transaction.

### 7.4. Why test against the target database?

Databases represent UUIDs differently: some DBMSs have a dedicated `UUID` type, while others map them via `BINARY`, `RAW`, or strings. Mapping strategies depend on the provider, dialect, and driver. If tested on H2 while deploying to Oracle/PostgreSQL, certain column-type and SQL errors appear only when running on the target environment.

Testing can be structured as:

```text
Compile & unit tests
       |
       v
Integration tests with provider + test DB
       |
       v
Integration tests with production-like DB engine/version
       |
       v
Staging: real packaging / runtime / configuration
       |
       v
Deployment
```

**"Effectively supported" is a scoped conclusion:** feature *X is supported on provider Y, with database Z, under configuration C, proven by test T*. That is far more useful than saying "the application uses new JPA".

## 8. Specific features that require cross-checking with the provider

Not all features carry the same runtime dependency.

| Feature group | What to cross-check? | Verification to include |
|---|---|---|
| **Key generation**: `IDENTITY`, `SEQUENCE`, `UUID` | API/provider version, column type, DB strategy | Insert, ID after persist/flush, reload |
| **Relationships and fetching** | Mapping, lazy proxies/bytecode enhancement, transactions | Query count, behavior outside/after transaction |
| **JPQL and Criteria** | Standard syntax per spec, provider functions, dialect | Run queries with real data and compare results |
| **AttributeConverter** | Type conversion and corresponding JDBC type support | Persist/reload values, NULL data, queries |
| **Embedded/ElementCollection** | Mapping to columns or secondary tables | Collection insert/update/delete, constraints |
| **Locking/transactions** | DB isolation, provider, transaction manager | Concurrent update and rollback tests |
| **Schema generation** | Standard vs provider properties; DB-specific DDL | Generate schema in test DB, inspect constraints |
| **Caching and batching** | Provider extensions, versions, configuration | SQL count and consistency tests; never rely on config alone |
| **JSON, arrays, or special DB types** | Often extensions, not portable JPA | Mapping with target DB's driver/dialect |

A classic example: `FetchType.LAZY` can be a **hint** for how to load relationships depending on mapping and provider. An annotation compiling does not guarantee the actual SQL fetch schedule matches assumptions. To confirm N+1 or `fetch join` effectiveness, enable SQL logging/metrics and execute the corresponding use case.

Another example: JPQL calling a database function via `FUNCTION` may work on one dialect yet not be portable to another database. Distinguish **standard API features** from **provider-specific or SQL-vendor behavior**.

## 9. Migrating from `javax.persistence` to `jakarta.persistence`

This is one of the most common version challenges when evolving JPA architecture.

### 9.1. Why changing the API dependency alone is not enough

Suppose an older project has:

```java
import javax.persistence.Entity;
import javax.persistence.Id;
import javax.persistence.ManyToOne;
```

After changing to:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.ManyToOne;
```

The compiler needs `jakarta.persistence-api`, yet the provider and framework must also recognize Jakarta metadata properly. The annotations `javax.persistence.Entity` and `jakarta.persistence.Entity` are two distinct types at runtime. Any part of the project or a library still using the old namespace can cause "not a managed type" errors, unscanned classes, or API conflicts.

### 9.2. What needs to be synchronized?

| Area | What to review when moving to Jakarta |
|---|---|
| **Entities/source** | Import `jakarta.persistence.*`; watch `AttributeConverter`, listeners, repositories, and base classes |
| **Provider** | Select a Hibernate/EclipseLink release that truly supports the targeted Jakarta line |
| **Framework** | Use a Jakarta-supporting release and follow that release's dependency management |
| **Descriptor** | Update `persistence.xml` and matching namespace/schema |
| **Related Jakarta EE APIs** | Check Validation, Transactions, Servlet, etc. separately if used |
| **Third-party libraries** | Ensure JPA-integrating libraries recognize the new namespace |
| **Packaging/server** | Avoid mixing legacy API/provider into a new WAR/JAR/container |
| **Testing** | Persistence context bootstrap, persist/query, transactions, and schema migrations |

**Do not mechanically replace all `javax.*` occurrences with `jakarta.*`**. Many Java SE packages such as `javax.sql.DataSource`, `javax.crypto`, and `javax.naming` retain the `javax` name.

### 9.3. Safe upgrade strategy

1. Snapshot the current stack: Java runtime, framework, API, provider, driver, DB.
2. Choose a framework/container release announcing support for the target Jakarta line.
3. Review release notes/migration guides and the dependency graph, especially third-party libraries.
4. Update source/descriptors and deployment configurations to the right namespace.
5. Run core integration tests against the target provider and database.
6. Observe boot logs, SQL, class-loading errors, and transaction flows.
7. Declare completion only after the packaged deployment artifact passes verification too.

If a dependent library supports only `javax.persistence`, do not "patch" it by adding both APIs side-by-side as a default workaround. If temporary compatibility is needed, establish a clear migration plan and verify which classes the provider manages.

## 10. Diagnosing errors by version layer

| Symptom | Suspect first | Where to inspect |
|---|---|---|
| `ClassNotFoundException` or `NoClassDefFoundError` for `javax.persistence.*`/`jakarta.persistence.*` | Missing runtime API or wrong namespace | Resolved dependencies, deployment package, class loader |
| `NoSuchMethodError` in persistence API | Compiled with one version, runtime loaded another | Compare compile/runtime, BOM, server modules |
| "No Persistence provider for EntityManager..." | Provider not discovered/configured or boot error | Provider JAR, `persistence.xml`, provider property, logs |
| "Not a managed type" / "Unknown entity" | Entity not scanned, wrong namespace annotation, or mapping error | Package scan, `@Entity`, provider, descriptor |
| New enum constant/annotation fails to compile | Resolved API lacks the feature | Specification version, dependencyInsight/tree |
| Compiles but provider reports unsupported | Implementation lacks support or feature needs config | Provider release notes for exact version, minimal reproducer test |
| DB reports invalid column type or SQL syntax error | Different dialect/driver/DB or unsuitable mapping | Actual SQL, JDBC metadata, DDL, and DB version |
| H2 tests pass but production fails | Differences in SQL dialect, schema, driver, or DB engine | Test with production DB engine/version |
| Changes invisible from another session after `flush` | Transaction not committed or isolation | Transaction boundaries, rollback, isolation |
| Lazy loading fails outside transaction | Context closed, unsuitable fetch strategy | Query design, DTO projection, transaction scope |

**Isolation workflow:**

```text
Compile error?
   -> API / source / namespace / JDK

Fails immediately at boot?
   -> Provider / framework / packaging / class loader

Fails on persist or query?
   -> Mapping / provider feature / dialect / schema

Fails on only one environment?
   -> DB, driver, transaction, config, runtime artifact

Fails after version bump?
   -> Cross-check release notes + dependency graph changes
```

An error in a lower layer may surface as a generic JPA-layer exception. Therefore, when investigating, preserve both the **root cause** and relevant SQL/log lines, not just the top-level message in a controller.

## 11. Building an evidence-backed compatibility table instead of guessing

On team projects, record a *compatibility record* for each upgrade or new feature:

| Field to record | Example entry |
|---|---|
| Feature | `@GeneratedValue(strategy = GenerationType.UUID)` |
| Required specification | Jakarta Persistence 3.1 for this example |
| Resolved API | Coordinates + version from Maven/Gradle |
| Resolved provider | Name, version, compatibility docs |
| Runtime provider | Version from startup log or vendor diagnostics |
| Framework/container | Name + version + dependency management source |
| Java runtime | Actual JDK vendor and version running |
| Driver/DB | JDBC driver and DB product/version from metadata |
| Test result | Test name, CI run/commit, pass/fail |
| Conclusion scope | Dev/CI/staging/production, tested features |
| Known exceptions | Dialect differences, provider behavior, DB limitations |

You can track status per **individual feature**:

- `PLANNED`: intended for use, docs not yet reviewed.
- `SPEC_CONFIRMED`: known which specification version defines the feature.
- `PROVIDER_DOCUMENTED`: documentation confirms provider/version support.
- `INTEGRATION_VERIFIED`: tested on target configuration.
- `BLOCKED`: conflict or lack of support exists; record reason.

These statuses are merely team engineering management conventions, **not standard JPA states**.

Illustrative record example:

```yaml
feature: uuid-generated-id
specification: "Jakarta Persistence 3.1"
apiArtifact: "jakarta.persistence:jakarta.persistence-api"
apiVersion: "<resolved-version>"
provider: "Hibernate ORM"
providerVersion: "<observed-runtime-version>"
frameworkVersion: "<observed-runtime-version>"
database: "<product-and-version>"
jdbcDriver: "<driver-and-version>"
integrationTest: "VersionProbeCheck"
testResult: "<pass-or-fail>"
verifiedEnvironment: "<CI-or-staging-target>"
evidence:
  - "<link-to-provider-release-notes>"
  - "<link-to-CI-test-run>"
```

**Do not fill guessed numbers** into the record as if verified. Placeholders should be replaced only after observing real results. This record helps future engineers understand why a version was chosen and when re-verification is needed.

## 12. Practice scenarios

### Scenario A: compiles cleanly, fails at runtime with `NoSuchMethodError`

A developer adds a newer API artifact to use a new method; CI compiles cleanly, yet the deployed application fails with `NoSuchMethodError`.

How to handle: identify the failing method/class, inspect compile and runtime dependency versions, inspect the deployment package to see actual artifacts, and check whether the server supplies a different library. Then align the BOM/provider/container and re-run integration tests. **Do not assume** this is an entity logic bug.

### Scenario B: Hibernate supports a feature, but the JPQL is not portable

A project uses an HQL extension supported by Hibernate. When switching providers, the query stops running.

Determine whether the feature belongs to standard JPQL for the spec version or is an HQL/provider extension. If portability is needed, replace it with standard JPQL/Criteria or isolate logic behind a separate layer tested per provider. If intentionally depending on Hibernate, document the technology and version dependency in the compatibility record.

### Scenario C: Jakarta application running on an older server

The application uses `jakarta.persistence.Entity`, yet the server is configured primarily for the Java EE/`javax.persistence` stack. Although source compiles, the server fails to scan entities properly or fails during bootstrap.

Identify the server's Jakarta EE version, server-provided provider version, Jakarta app deployment support, and class-loader rules. Upgrade the entire compatible stack or pick a suitable runtime environment rather than merely dropping in an API JAR.

### Scenario D: green tests on H2, UUID type failure on the real DB

UUID persist/reload tests work with H2, but against the target DB the provider generates an invalid column type or SQL statement.

Check DB/driver metadata, provider dialect, DDL migrations, and UUID mapping. Add integration tests against the target database (e.g., via containers running the exact engine/version). Conclusions must state the test scope rather than lumping all databases together.

## 13. Self-practice questions

**1.** A project declares `jakarta.persistence-api:3.1.0`. Can we be certain all Jakarta Persistence 3.1 features run in production?

**Answer:** No. A supporting provider, compatible framework/container, correct runtime artifacts, and suitable database are required. Specific features must be tested.

**2.** Why is inspecting `pom.xml` alone insufficient to determine the actual version?

**Answer:** Dependencies may be managed by a BOM/parent, altered by conflict resolution, or differ across scopes and packaging environments. You must check the resolved graph and runtime.

**3.** If an application uses Hibernate 6.x, is the JPA specification also 6.x?

**Answer:** No. Hibernate's version number is the implementation version; Jakarta Persistence uses its own numbering scheme.

**4.** What does `persistence.xml version="3.1"` prove?

**Answer:** The descriptor declares metadata according to that schema version; on its own, it does not prove the provider or database supports 3.1 features.

**5.** Why is `javax.sql.DataSource` still valid in a Jakarta Persistence 3.x application?

**Answer:** It is a Java SE JDBC API, not part of `javax.persistence` whose namespace migrated.

**6.** Is a passing H2 test enough to prove a feature runs on the Oracle version used in production?

**Answer:** No. Dialect, driver, column types, SQL, and transactions must be verified on the exact target DB engine/version.

**7.** How do you distinguish a "standard Jakarta Persistence feature" from a "Hibernate extension"?

**Answer:** Check the target version's specification/API docs and cross-check provider documentation. If it exists only in Hibernate, explicitly record the implementation dependency and check portability.

**8.** Two environments run the same application JAR yet produce different outcomes. Where should you look?

**Answer:** Check the container, actual classpath, provider, driver, DB version, schema, dialect, transaction manager, and environment configuration; compare logs, metadata, and integration test results.

## 14. Process to follow when adopting a JPA feature

An engineering team can use the following workflow for each feature or upgrade:

1. **Describe the desired behavior** with a concrete use case rather than writing "upgrade JPA".
2. **Confirm the specification version** defining the feature and read change notes for that version.
3. **Inspect resolved APIs** at compile/runtime with build tools, including transitive dependencies and BOMs.
4. **Identify the actual provider** via compatibility docs and startup logs/runtime artifacts.
5. **Cross-check framework/container**, JDK, JDBC driver, dialect, and database version.
6. **Build a minimal integration test** exercising the real path: persist, flush, clear, query, transaction, and relevant error cases.
7. **Run against the target DB/config**, without extrapolating from an in-memory/mock DB.
8. **Record evidence**: observed versions, logs, docs, and CI results.
9. **Conclude only within verified scope**; clearly mark items verified only in docs or still untested.

With this approach, the team can state results accurately: "Feature X belongs to Jakarta Persistence spec version Y, is documented as supported by provider Z version W, and passed test T on database D version V". Only that provides sound footing when deciding to adopt an API, upgrade an ORM, or deploy a JPA application.

### Official References

- [Jakarta Persistence — specification version index](https://jakarta.ee/specifications/persistence/)
- [Jakarta Persistence 3.1](https://jakarta.ee/specifications/persistence/3.1/)
- [Jakarta Persistence 3.2](https://jakarta.ee/specifications/persistence/3.2/)
- [Hibernate ORM — documentation by version](https://hibernate.org/orm/documentation/)
- [EclipseLink — project page and documentation](https://eclipse.dev/eclipselink/)
- [Apache Maven Dependency Plugin](https://maven.apache.org/plugins/maven-dependency-plugin/)
- [Gradle — viewing and debugging dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html)

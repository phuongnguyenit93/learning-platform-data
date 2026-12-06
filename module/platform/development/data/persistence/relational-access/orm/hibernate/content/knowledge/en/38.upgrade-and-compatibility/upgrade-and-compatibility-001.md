# Building a Compatibility Matrix for Java, Hibernate, Jakarta Persistence, Spring, and Databases

A Java project can build successfully yet fail at runtime because its persistence components belong to different generations. For example: an application uses Spring Boot 3, Hibernate 6, and Jakarta Persistence, but an internal library still imports `javax.persistence.Entity`; or the application has upgraded the JDK, but an old JDBC driver does not support the new runtime; or Hibernate generates different SQL such that the current database version does not understand a feature.

To control that risk, a team needs a **version compatibility matrix**. The matrix records which combinations of Java runtime/compiler, Spring Boot/Spring Framework, Hibernate ORM, Jakarta Persistence API, JDBC driver, and database server are supported or tested. It helps answer:

- What is the minimum Java version, and which Java version is tested by CI?
- Which versions of Spring Framework, Hibernate, and Jakarta Persistence does the Spring Boot BOM manage?
- Is the Hibernate provider implementing the `javax.persistence` generation or the `jakarta.persistence` generation?
- Does the JDBC driver support both the Java runtime and the database server in use?
- Are the database dialect, SQL features, migration tool, and Testcontainers compatible?
- Which combinations are production-supported, and which are only compiled or smoke-tested?
- When upgrading, which component must change first, and which boundaries need verification?

This lesson belongs to the **Upgrade and Compatibility** chapter in the Data Persistence Relational Access ORM Hibernate module. The focus is on **creating, maintaining, and using the matrix**, not picking a "latest" version number and assuming every other component will be compatible.

---

## 1. Why Must You Build a Matrix?

A persistence application does not have just a single Hibernate dependency. A typical stack:

~~~text
JDK / Java runtime
  └─ Spring Boot
       └─ Spring Framework
            └─ Spring Data JPA (if used)
                 └─ Hibernate ORM
                      └─ Jakarta Persistence API
                           └─ JDBC driver
                                └─ Database server
~~~

There are also Hibernate Envers, Hibernate Validator, connection pool, migration tool, build plugins, bytecode enhancement, observability, Testcontainers, and the runtime container.

The components have different dependency and compatibility relationships:

- Spring Boot manages dependency versions through its BOM.
- Hibernate ORM implements a specific Jakarta Persistence version.
- Hibernate Envers needs to be on the same version line as Hibernate ORM.
- The JDBC driver has its own Java runtime requirements.
- The database server must support the SQL and features used by Hibernate/dialect.
- The Java compiler target, runtime JDK, and dependency bytecode must be compatible.

### 1.1. A Dependency Tree Is Not a Compatibility Matrix

A dependency tree answers: **Which artifacts and versions did the actual build resolve?**

A matrix answers: **Is that combination vendor-supported and project-tested on the target environment?**

An application can successfully resolve Hibernate 6.x and Jakarta Persistence API 3.x yet still fail at runtime because another library provides `javax.persistence`, or Spring integration was written for an older Hibernate API.

### 1.2. Compiling Successfully Does Not Mean Running Correctly

Some errors only appear at runtime:

- `NoSuchMethodError`, `NoClassDefFoundError`.
- `ClassNotFoundException` due to package namespace changes.
- `AbstractMethodError` due to differing SPI/interface versions.
- Hibernate bootstrap failing to recognize an old dialect/property.
- The JDBC driver not supporting the server authentication/TLS protocol.
- The database not understanding the generated SQL syntax or function.
- Schema validation detecting different type/sequence behavior.
- Spring transaction manager and Hibernate integration being out of sync.
- The bytecode enhancement plugin not matching the ORM version.

### 1.3. The Matrix Is an Operational Document

The matrix must be updated when upgrading Java LTS, Spring Boot, Hibernate ORM/Envers, migrating the `javax` namespace to `jakarta`, changing JDBC driver/database major versions, adding a dialect/tenant routing, or changing Testcontainers/database images.

You should not write the matrix once in an architecture document and leave it to become outdated.

## 2. Distinguishing Types of Compatibility

A cell in the matrix does not just have a "compatible" or "incompatible" status. You need to know which type of compatibility is being discussed.

| Type | Question | Example evidence |
| --- | --- | --- |
| Source compatibility | Does the code compile against this API? | Maven/Gradle compile |
| Binary compatibility | Does already-compiled bytecode run with the new library? | Runtime tests, linkage checks |
| Platform compatibility | Do the JDK, servlet container, and module system support it? | Runtime startup |
| Specification compatibility | Does the provider implement the corresponding Persistence API version? | Hibernate release docs/TCK statements |
| Framework integration | Does Spring integration support this provider/version? | Boot BOM, Spring docs |
| JDBC compatibility | Does the driver support the Java runtime/database server? | Driver support matrix |
| SQL/dialect compatibility | Does the database understand the SQL/types/features used? | Integration tests/EXPLAIN/schema tests |
| Operational compatibility | Do the pool, TLS, authentication, replication, and backup work? | Environment tests |
| Support lifecycle | Is the component still maintained/receiving security fixes? | Vendor lifecycle policy |
| Project-tested compatibility | Has the combination passed the project's CI and staging? | CI matrix/release evidence |

### 2.1. Supported Differs from Tested

- **Vendor-supported:** the vendor states that the combination is supported.
- **Project-tested:** the project has run tests on the combination.
- **Production-certified:** internal processes have confirmed the combination qualifies for production.
- **Compile-only:** only source/build is confirmed, not runtime.
- **Experimental:** under evaluation, not for production use.
- **Blocked:** known to be incompatible or no longer acceptable.

A vendor-supported combination can still fail due to application mapping, queries, database extensions, or custom configuration. A combination that passes a single test does not mean it is vendor-supported either.

### 2.2. Do Not Infer Transitive Compatibility

If Spring Boot supports Java 17 and Hibernate supports Java 17, do not automatically conclude that every Hibernate version is supported by that Spring Boot line. Compatibility must examine the **specific combination** and the integration layer, not just each component in isolation.

## 3. Required Axes in the Matrix

A practical matrix should include at least the following axes:

| Axis | What to record |
| --- | --- |
| Java | Build JDK, minimum runtime, production runtime, compiler release |
| Spring Boot | Release line, managed patch |
| Spring Framework | Version managed by Boot BOM |
| Spring Data JPA | Version if used by the application |
| Hibernate ORM | Core provider version |
| Jakarta Persistence | API artifact/version and namespace |
| Hibernate Envers | Version matching Hibernate core |
| JDBC driver | Artifact, version, Java/server compatibility |
| Database | Product, major/minor, extensions, configuration |
| Dialect | Dialect class/auto-detection behavior |
| Connection pool | HikariCP or other provider |
| Migration | Flyway/Liquibase and schema version |
| Build | Maven/Gradle, compiler plugin, test plugin |
| Runtime | OS/container/application server |
| Test | Testcontainers image, integration test profile |
| Status | Supported/tested/experimental/blocked |
| Evidence | Release notes, support docs, CI run, incident record |

### 3.1. Specify Exact Version Ranges

Do not write:

~~~text
Java: 17+
Hibernate: 6
Database: PostgreSQL
~~~

Write clearly:

~~~text
Java runtime: 17 (Temurin distribution)
Java compiler release: 17
Spring Boot: 3.3.x, exact patch pinned by build
Spring Framework: version resolved by Boot BOM
Hibernate ORM: version resolved by Boot BOM
Jakarta Persistence: API/provider version resolved by BOM
JDBC driver: PostgreSQL JDBC exact patch
Database: PostgreSQL 16.x
Test database: same major line, pinned image digest
~~~

The `x` in the example only denotes a release line; the production lockfile/build must contain the exact patch version.

## 4. Two Persistence Namespaces: javax and jakarta

This is a major boundary when upgrading from legacy Java EE to Jakarta EE.

### 4.1. Before Jakarta EE 9

JPA code typically imports:

~~~java
import javax.persistence.Entity;
import javax.persistence.Id;
import javax.persistence.ManyToOne;
import javax.persistence.Version;
~~~

The APIs belong to the `javax.persistence` package, for example JPA 2.2.

### 4.2. From Jakarta EE 9 Onward

The namespace changed to:

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Version;
~~~

Jakarta Persistence 3.x uses `jakarta.persistence`.

### 4.3. This Is a Binary/Source Break, Not Just a Dependency Rename

`javax.persistence.Entity` and `jakarta.persistence.Entity` are two different classes. Java does not treat them as the same annotation even though their simple names match.

If an entity imports `javax.persistence.Entity` while a Hibernate 6/Jakarta stack looks for `jakarta.persistence.Entity`, the entity may not be recognized as expected.

~~~java
// Legacy namespace
import javax.persistence.Entity;

// Jakarta namespace
import jakarta.persistence.Entity;
~~~

You cannot fix the issue simply by putting both API JARs on the classpath. The two namespaces are not interchangeable.

### 4.4. Common Generation Rules

| Stack generation | Persistence namespace | Notes |
| --- | --- | --- |
| Spring Boot 2.x / Spring 5.x | `javax.persistence` | Legacy Java EE/JPA line |
| Spring Boot 3.x / Spring 6.x | `jakarta.persistence` | Jakarta EE 9+ namespace |
| Hibernate ORM 5.6 | JPA 2.2 / `javax.persistence` | Legacy Hibernate 5 line |
| Hibernate ORM 6.x | Jakarta Persistence 3.x | Check exact API level per minor |
| Hibernate ORM 7.x | Jakarta Persistence 3.2 line | Check Java minimum and integration per minor |

This is a **generation map**, not an exhaustive list of every minor/patch or a guarantee that every Boot/Hibernate combination is supported.

### 4.5. Do Not Let Both Namespaces Coexist in the Domain Model

An internal library using `javax.persistence` can make migration difficult. You need to find entity classes, `@Embeddable`, `@MappedSuperclass`, attribute converters, persistence listeners, repository signatures, custom Hibernate types, validation annotations, servlet APIs, XML mappings, and reflection code that looks up annotations by class name.

Do not just replace imports in entity classes and conclude the migration is complete. Some Java SE packages still use the `javax` namespace, such as `javax.sql`, `javax.crypto`, and `javax.net`; only migrate the Jakarta EE APIs whose namespaces changed.

## 5. Java Version: Runtime, Compiler, and Dependency Bytecode

The Java version in the matrix needs to distinguish:

1. JDK used to build.
2. Compiler source/target or `--release`.
3. Production Java runtime.
4. Minimum Java runtime of each library.
5. Java runtime in CI/test/production containers.

Maven example:

~~~xml
<properties>
    <java.version>17</java.version>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
~~~

Gradle example:

~~~kotlin
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release = 17
}
~~~

### 5.1. source, target, and release

- **source**: the Java syntax accepted by the compiler.
- **target**: the bytecode target.
- **release**: simultaneously constrains the language/API surface to the corresponding Java release.

With modern builds, `--release` helps avoid compiling on a newer JDK while accidentally using an API that does not exist in an older runtime.

### 5.2. A Newer Build JDK Does Not Automatically Make the App Compatible with Older Runtimes

An application compiled with JDK 21 that uses Java 21 APIs will not run on Java 17 merely because class files can be configured with a lower target in some parts. `--release 17` restricts the compile API surface, but dependencies must also have matching bytecode/runtime requirements.

### 5.3. Bytecode Version

A Java class file has a major version. An older runtime cannot read newer class files and may report:

~~~text
UnsupportedClassVersionError
~~~

Therefore, checking dependency bytecode is important, especially for new libraries and build plugins.

### 5.4. LTS and Patch Updates

Java 8, 11, 17, and 21 are familiar LTS milestones; runtime selection must follow the support policy of the organization, vendor, and deployment platform. Patch updates within the same LTS still require testing TLS, GC, JIT, security providers, and container behavior.

Do not write "Java 17" and omit the distribution/patch if production requires reproducibility.

## 6. Spring Boot, Spring Framework, and Dependency Management

Spring Boot is not just a library; it manages a set of dependency versions that have been integrated together.

Maven example:

~~~xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.3.0</version>
    <relativePath/>
</parent>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-jpa</artifactId>
    </dependency>
</dependencies>
~~~

This is an example illustrating Boot 3.3.0, not a recommendation to use that patch in production. When using the Boot parent/BOM, you normally do not declare manual versions for Hibernate/Spring dependencies managed by the BOM.

### 6.1. The Spring Boot BOM Is the Starting Point of the Matrix

The BOM manages a set of versions coordinated by the release train. Before overriding Hibernate, Spring Framework, Jakarta APIs, or HikariCP, you must know the default version selected by the BOM, the reason for the override, the compatibility statement of the Boot line, what integration tests will prove, and the plan to remove the override when Boot updates its BOM.

### 6.2. Representative Release-Line Map

The following table helps identify common generations. It **does not replace the dependency tree of a specific patch version** and does not claim all patches in a release line are equivalent.

| Spring Boot line | Spring Framework line | Typically managed Hibernate ORM line | Java baseline of Boot line | Persistence namespace |
| --- | --- | --- | --- | --- |
| 2.7.x | 5.3.x | 5.6.x | Java 8+ | `javax.persistence` / JPA 2.2 |
| 3.0.x | 6.0.x | 6.1.x | Java 17+ | `jakarta.persistence` |
| 3.1.x | 6.0.x | 6.2.x | Java 17+ | `jakarta.persistence` |
| 3.2.x | 6.1.x | 6.3.x | Java 17+ | `jakarta.persistence` |
| 3.3.x | 6.1.x | 6.5.x | Java 17+ | `jakarta.persistence` |
| 3.4.x | 6.2.x | 6.6.x | Java 17+ | `jakarta.persistence` |
| 3.5.x | 6.2.x | 6.6.x line | Java 17+ | `jakarta.persistence` |

These versions are **representative milestones for understanding the release train**, not a guarantee that every Boot 3.x patch resolves the exact same Hibernate patch. Read the dependency management of the actual Boot patch you use and record the actual result in the project matrix.

### 6.3. Do Not Arbitrarily Override Spring Framework Independently

A Boot release line integrates Spring Framework modules as a coordinated version set. Overriding `spring-core`, `spring-context`, `spring-orm`, or `spring-tx` individually can create a mismatched set of Spring modules.

If a newer Spring Framework is needed, first check the corresponding Boot release line or make a well-tested dependency management decision.

### 6.4. Spring Data JPA Is Also a Separate Axis

Spring Data JPA has a version line tied to the Spring Data release train and Boot BOM. It integrates with Jakarta Persistence/Hibernate, but it is not Hibernate.

Record the actual versions of `spring-data-jpa`, `spring-data-commons`, `spring-orm`, and `spring-tx`. Do not upgrade Spring Data JPA independently across multiple release trains because repository/query implementation APIs may change.

## 7. Hibernate ORM and Jakarta Persistence API

Hibernate ORM is the provider that implements Jakarta Persistence. The API version and provider version must match.

### 7.1. Representative Hibernate Generations

| Hibernate ORM generation | General Java baseline | Persistence API generation | Namespace | Notes |
| --- | --- | --- | --- | --- |
| 5.6.x | Java 8+ | JPA 2.2 | `javax.persistence` | Legacy line; check support lifecycle |
| 6.0–6.1 | Java 11+ per early Hibernate 6 line | Jakarta Persistence 3.0 generation | `jakarta.persistence` | Major API/behavior migration from Hibernate 5 |
| 6.2–6.6 | Java 11+ per Hibernate 6 line; Boot 3 typically requires Java 17 | Jakarta Persistence 3.1 generation | `jakarta.persistence` | Minor releases add behaviors/features |
| 7.x | Java 17+ per Hibernate 7 line | Jakarta Persistence 3.2 generation | `jakarta.persistence` | Verify exact minor/provider integration |

Hibernate's minimum Java version is not necessarily the application's minimum Java version: if the Boot line requires Java 17, the entire stack must run on at least Java 17 even if the standalone Hibernate artifact could run on an older Java version.

### 7.2. Do Not Pin jakarta.persistence-api Differently from the Provider

~~~xml
<dependency>
    <groupId>jakarta.persistence</groupId>
    <artifactId>jakarta.persistence-api</artifactId>
    <version>...</version>
</dependency>
~~~

An explicit dependency can override the version managed by the provider/framework release train. Only do this with a clear reason and after verifying that the provider supports that API.

With Spring Boot, prefer the BOM; with container-managed applications, check the API provided by the container to avoid duplicate/conflicting classes.

### 7.3. Hibernate ORM and Envers Must Be Aligned

~~~xml
<dependency>
    <groupId>org.hibernate.orm</groupId>
    <artifactId>hibernate-core</artifactId>
</dependency>

<dependency>
    <groupId>org.hibernate.orm</groupId>
    <artifactId>hibernate-envers</artifactId>
</dependency>
~~~

In Boot projects, the BOM normally manages the versions. If declared manually, keep Hibernate Envers on the same version line as Hibernate core unless the official release documentation explicitly specifies otherwise.

Additional Hibernate modules such as spatial, community dialects, and processor also need compatibility checked for the exact release line.

### 7.4. Hibernate 5 to 6 Is Not a Patch Upgrade

Changes that can have an impact:

- `javax.persistence` to `jakarta.persistence`.
- Hibernate internal APIs and SPI.
- Type system and custom `UserType`/`BasicType`.
- SQL dialects and function registration.
- Identifier generation.
- Query/HQL parsing and behavior.
- Criteria/metadata APIs.
- Schema tooling.
- Logging categories and configuration properties.
- Bytecode enhancement.
- Cache integration.
- Envers mappings/query behavior.

If the application uses custom Hibernate types, listeners, interceptors, dialect subclasses, or code calling `org.hibernate` internals, a dedicated inventory is required.

## 8. How to Read Example Matrices for Spring Boot

You can construct representative profiles:

### 8.1. Legacy Profile: Boot 2.7

| Component | Representative value |
| --- | --- |
| Java | 8/11/17 depending on patch deployment/support policy |
| Spring Boot | 2.7.x |
| Spring Framework | 5.3.x |
| Hibernate ORM | 5.6.x |
| JPA API | 2.2 |
| Namespace | `javax.persistence` |
| Envers | Same Hibernate 5.6 line |
| JDBC | Driver confirmed for JDK + DB server |
| DB | Major version supported/tested by the project |
| Status | Legacy/maintenance per organization lifecycle |

This is a baseline for identifying legacy systems; do not assume Boot 2.7 still has free vendor support or is production-safe at deployment time.

### 8.2. Jakarta Migration Profile: Boot 3.0/3.1

| Component | Representative value |
| --- | --- |
| Java | 17+ |
| Spring Boot | 3.0.x or 3.1.x |
| Spring Framework | 6.0.x |
| Hibernate ORM | 6.1.x or 6.2.x per Boot line |
| Persistence API | Jakarta Persistence 3.x per provider |
| Namespace | `jakarta.persistence` |
| Envers | Same Hibernate ORM line |
| JDBC | Driver supporting Java 17 and target DB |
| DB | Keep the initial major version in the first migration if possible |

The biggest part is migrating the namespace and integration stack. Separating this migration from a database major version change narrows the failure scope.

### 8.3. Boot 3.2–3.5 Profile

These release lines continue upgrading Spring Framework/Hibernate within the Jakarta ecosystem. Use the actual Boot patch's BOM to determine exact versions; do not rely on representative tables to override dependencies.

### 8.4. Hibernate 7 Profile

If Hibernate ORM 7/Jakarta Persistence 3.2 is needed, first check whether the Spring Boot/Spring Framework line officially manages that provider. If not, this is a separate integration decision requiring a proof-of-concept, compatibility tests, and support ownership. Do not just change the `hibernate-core` version in a Boot 3 project and declare it upgraded to Hibernate 7.

## 9. Database and JDBC Driver Are Two Different Axes

A matrix often lists only "PostgreSQL 16" or "Oracle 19c" and omits the driver. That is not enough.

### 9.1. The JDBC Driver Must Be Compatible with Both Sides

The driver must satisfy the Java runtime version, database server major/minor, required JDBC specification level, TLS/certificate/authentication, connection pooling behavior, SQL type mapping, prepared statement behavior, generated keys, sequences, batching, LOBs, and failover/replication features if used.

A new driver may support a new Java runtime but behave differently against an old DB server; an old driver may connect yet lack support for new server features.

### 9.2. Database Server Version

Record the product/vendor, major/minor/patch, deployment flavor, extensions/plugins, collation/encoding/timezone, compatibility/SQL mode, authentication/TLS policy, replication/HA topology, and server parameters affecting the ORM.

Do not use a single "MySQL" row for every MySQL/MariaDB/Aurora-compatible engine. Protocol compatibility does not mean identical SQL semantics.

### 9.3. Representative Database Matrix

The following table is a **formatting example**, not an official support claim for every Hibernate/driver combination:

| Database | Example server line | Example JDBC driver artifact | Points to verify |
| --- | --- | --- | --- |
| PostgreSQL | 15/16/17 | `org.postgresql:postgresql` | Driver Java/server support, sequences, JSON/JSONB, arrays, timezone, cursor fetch, SSL |
| MySQL | 8.0/8.4 | `com.mysql:mysql-connector-j` | SQL mode, collations, generated keys, timezone, JSON, authentication, TLS |
| MariaDB | 10.11/11.x | `org.mariadb.jdbc:mariadb-java-client` | Distinguish MariaDB driver from MySQL Connector/J, dialect, sequence/identity, JSON behavior |
| Microsoft SQL Server | 2019/2022 | `com.microsoft.sqlserver:mssql-jdbc` | Java runtime classifier/support, datetime types, identity, snapshot isolation, TLS |
| Oracle Database | 19c/21c/23ai per organization | `com.oracle.database.jdbc:ojdbc11` or suitable artifact | JDK requirement, driver/database interoperability, NUMBER/DATE/TIMESTAMP, LOB, sequences |

The exact driver version must be pinned according to the official driver compatibility matrix and the project's security patch policy. Do not pick a version solely because it is the latest on Maven Central.

### 9.4. Do Not Assume Every Dialect Is Compatible

Hibernate 6 introduced significant changes to dialect architecture and auto-detection based on database metadata. Some legacy dialect classes were reorganized or moved to separate modules.

Verify whether the database version is supported by the dialect, whether Hibernate auto-detects the appropriate dialect, whether a custom dialect uses changed internal APIs, whether SQL functions/types used by the app are registered, and whether the community dialect module needs to be added.

Do not copy `org.hibernate.dialect.PostgreSQL95Dialect` from an old tutorial into Hibernate 6 without checking whether that class still exists/is valid in the target version.

## 10. Complete Project Matrix Template

A central table can look like this:

| Dimension | Current production | Target upgrade | Required evidence |
| --- | --- | --- | --- |
| JDK distribution | Temurin 17, patch pinned | Temurin 21, patch pinned | Runtime smoke, TLS, GC, JFR |
| Compiler release | 17 | 17 or 21 per policy | Reproducible build |
| Spring Boot | 3.2.x exact patch | 3.4.x exact patch | Boot release notes, CI |
| Spring Framework | BOM-managed 6.1.x | BOM-managed 6.2.x | Boot dependency management |
| Spring Data JPA | BOM-managed | BOM-managed | Repository integration tests |
| Hibernate ORM | BOM-managed 6.3.x | BOM-managed 6.6.x | Hibernate migration guide |
| Jakarta Persistence | Provider-aligned 3.1 | Provider-aligned 3.1 | API/provider compatibility |
| Hibernate Envers | Same ORM line | Same ORM line | Audit integration tests |
| JDBC driver | PostgreSQL JDBC exact patch | Supported patched release | Driver support matrix |
| Database server | PostgreSQL 15.x | PostgreSQL 16.x | SQL/schema/lock tests |
| Connection pool | HikariCP BOM-managed | BOM-managed | Pool/transaction stress |
| Migration tool | Flyway exact patch | Compatible patch | Migration/rollback tests |
| Test database | Testcontainers image pinned | Target DB image pinned | Integration suite |
| Status | Production certified | Candidate | Sign-off/evidence |

The versions here are only **examples of recording current/target**. A project must replace them with actual resolved versions; do not copy them as a dependency policy.

### 10.1. Add Explicit Statuses

| Status | Meaning |
| --- | --- |
| SUPPORTED | Vendor/platform declares support |
| TESTED | The project's CI/integration tests ran |
| CERTIFIED | Passed acceptance/staging and approved for production |
| EXPERIMENTAL | Under trial, not for production |
| BLOCKED | Incompatible or has unresolved risks |
| EOL | End of life per policy |
| UNKNOWN | No evidence yet |

Multiple statuses can be recorded per dimension: `vendor=SUPPORTED`, `project=TESTED`, `production=NOT_CERTIFIED`.

### 10.2. Attach Evidence Links

Every key decision should include an official support matrix URL/version, release notes/migration guide, build scan/dependency tree artifact, CI workflow/run ID, integration test report, database image digest, and exception approval ADR/ticket.

Do not just write "team tested" without a commit/run or test scope.

## 11. Obtaining Actual Versions from Maven

### 11.1. Check parent/BOM

~~~xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.3.0</version>
</parent>
~~~

If using separate dependency management, check the BOM import:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>3.3.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

### 11.2. Dependency Tree

~~~bash
mvn dependency:tree -Dincludes=org.hibernate.orm:hibernate-core
mvn dependency:tree -Dincludes=jakarta.persistence:jakarta.persistence-api
mvn dependency:tree -Dincludes=org.springframework:spring-orm
mvn dependency:tree -Dincludes=org.postgresql:postgresql
~~~

Inspect both transitive dependencies and version conflicts/omitted nodes. Do not read only the versions in `pom.xml`, because the BOM/transitive dependencies can determine the actual version.

### 11.3. Effective POM

~~~bash
mvn help:effective-pom
~~~

The effective POM shows dependency management after parent/profiles/properties are applied.

### 11.4. Dependency Convergence

Maven Enforcer can check dependency convergence/upper bounds per project policy. Example:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-enforcer-plugin</artifactId>
    <executions>
        <execution>
            <id>enforce-dependency-convergence</id>
            <goals>
                <goal>enforce</goal>
            </goals>
            <configuration>
                <rules>
                    <dependencyConvergence/>
                </rules>
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

The rule may require documented exclusions/exceptions. Do not add Enforcer and then ignore failures by disabling the rule indefinitely.

## 12. Obtaining Actual Versions from Gradle

### 12.1. Dependency Constraints/BOM

~~~kotlin
dependencies {
    implementation(
        platform("org.springframework.boot:spring-boot-dependencies:3.3.0")
    )
    implementation("org.springframework.boot:spring-boot-starter-data-jpa")
}
~~~

In projects using the Spring Boot Gradle plugin, dependency management may be configured differently. Avoid importing the same BOM multiple times with conflicting versions.

### 12.2. Dependency Insight

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight \
  --dependency hibernate-core \
  --configuration runtimeClasspath
~~~

Use `dependencyInsight` to see which dependency pulls in a version, which version was selected, and why.

### 12.3. Locking

Gradle dependency locking can pin resolved versions for reproducible builds. When updating the lockfile, review intentional changes and run compatibility tests; a lockfile by itself does not prove versions are compatible.

## 13. Java × Spring Boot × Hibernate Matrix

Do not build the full Cartesian product of every Java, Boot, and Hibernate version. List only meaningful, supported combinations.

Example:

| Java runtime | Boot 2.7 / Spring 5.3 | Boot 3.1 / Spring 6.0 | Boot 3.3 / Spring 6.1 | Boot 3.4 / Spring 6.2 |
| --- | --- | --- | --- | --- |
| Java 8 | Legacy candidate; check exact patch | No | No | No |
| Java 11 | Legacy candidate; check support | No for Boot 3 | No | No |
| Java 17 | Can run depending on Boot 2.7 patch support | Candidate | Candidate | Candidate |
| Java 21 | Check Boot 2.7 support/tested patch | Candidate per Boot line | Candidate | Candidate |
| Java 25 | Do not infer support | Check vendor line | Check vendor line | Check vendor line |

This table only illustrates how to mark candidate/blocked; Java compatibility must be based on the exact Spring Boot patch and JDK vendor policy.

### 13.1. An X Must Have a Reason

A `No` cell may be because the framework requires a newer Java version, the Persistence namespace is incompatible, the vendor does not support it, the app already uses APIs absent in that runtime, CI no longer tests it, or the database driver does not support it.

Record the reason and evidence, do not just put an X.

### 13.2. Separate Minimum Supported and Tested JDK

~~~text
Minimum runtime by framework: 17
CI-tested runtime: 17, 21
Production runtime: 21
Developer local runtime: 21
~~~

If the vendor supports Java 17 but the project only CI-tests Java 21, do not record "Java 17 tested".

## 14. Database × Driver × Hibernate Dialect Matrix

A database matrix should include each environment/server version and driver version.

| Database server | JDBC driver | Hibernate line | Dialect | Test focus |
| --- | --- | --- | --- | --- |
| PostgreSQL 15 | PostgreSQL JDBC pinned | Hibernate 6.6.x | Auto-detect or suitable dialect | JSONB, arrays, sequences, timestamps, locking |
| PostgreSQL 16 | PostgreSQL JDBC pinned | Hibernate 6.6.x | Auto-detect or suitable dialect | DDL, generated keys, query plans, isolation |
| MySQL 8.0 | MySQL Connector/J pinned | Hibernate 6.6.x | MySQL dialect line | SQL mode, collation, timezone, identity |
| SQL Server 2022 | Microsoft JDBC pinned | Hibernate 6.6.x | SQL Server dialect line | datetime precision, pagination, locking |
| Oracle 19c | Oracle JDBC pinned | Hibernate 6.6.x | Oracle dialect line | NUMBER mapping, sequences, LOB, pagination |

This is a **project-test example** matrix, not a vendor guarantee. Replace the sample versions with actual server/driver/provider combinations.

### 14.1. Test Important Data Types

- UUID.
- `BigDecimal` precision/scale.
- `Instant`, `OffsetDateTime`, `LocalDateTime`.
- Boolean representation.
- JSON/JSONB.
- Arrays.
- Enum mapping.
- LOB/BLOB/CLOB.
- Binary/UUID storage.
- Generated identity/sequence.
- Timestamp precision.
- Collation/case sensitivity.
- Null ordering.
- Numeric overflow/rounding.

### 14.2. Test SQL Semantics, Not Just Schema Creation

A schema may be created successfully by Hibernate while query behavior differs: pagination syntax, `LIMIT`/`OFFSET` or `FETCH FIRST`, window functions, `RETURNING`/generated keys, locking clauses, batch insert, upsert/merge, JSON operators/functions, case-insensitive search, and timezone conversions.

### 14.3. A Dialect Does Not Upgrade the Database Server Version

The Hibernate dialect knows how to generate SQL matching the database family/version, but it does not upgrade the database. If the app uses an SQL feature available only in a newer DB major version, setting a newer/different dialect class does not make the feature appear on an older server.

## 15. Special Dependencies That Need Alignment

### 15.1. Hibernate Envers

- Use the same release line as Hibernate ORM.
- Check revision entity annotations/imports for the namespace.
- Test audit table schema and query behavior.
- Test `@Audited` mappings, relation auditing, and custom revision listeners.
- Check migration from old schemas.

### 15.2. Hibernate Validator

Validator and the Jakarta Validation API are a different axis from the Persistence API. From the Jakarta generation onward, the annotation namespace can also shift from `javax.validation` to `jakarta.validation`. Do not assume changing only persistence imports is enough.

### 15.3. HikariCP

Boot typically manages the HikariCP version. If overriding, check the Java baseline, JDBC driver behavior, pool metrics, and transaction manager. A Hikari upgrade can affect connection lifecycle/validation but does not change database driver compatibility.

### 15.4. Flyway/Liquibase

The migration tool must support the Java runtime, database server, and migration syntax. Check any database support module/artifact required by the tool, the driver version used by the migration tool, locking/history table behavior, baseline/repair/rollback policy, and generated DDL compared against Hibernate schema validation.

### 15.5. Testcontainers

Testcontainers needs a compatible Docker/runtime environment, module image, and JDBC driver. Pin the image by major/minor or digest so CI does not silently change the database version when upstream tags move.

### 15.6. Bytecode Enhancement

If the build uses the Hibernate enhancement plugin, the plugin version must be aligned with the Hibernate line and Maven/Gradle build. Enhancement running on the wrong version can produce incompatible bytecode or omit enhancement settings.

## 16. Feature-Based Matrix, Not Just Artifact-Based

A version combination may start up while an important feature remains unverified. Add a feature compatibility table:

| Feature | Java | Spring | Hibernate | Persistence API | Database/driver | Status |
| --- | --- | --- | --- | --- | --- | --- |
| Basic CRUD | JDK 21 | Boot 3.4 | ORM 6.6 | Jakarta 3.1 | PostgreSQL 16 | Tested |
| Envers auditing | JDK 21 | Boot 3.4 | Envers 6.6 | Jakarta 3.1 | PostgreSQL 16 | Tested |
| Batch insert | JDK 21 | Boot 3.4 | ORM 6.6 | Jakarta 3.1 | PostgreSQL 16 | Tested |
| JSON mapping | JDK 21 | Boot 3.4 | ORM 6.6 | Jakarta 3.1 | PostgreSQL 16 | Experimental |
| Multi-tenancy | JDK 21 | Boot 3.4 | ORM 6.6 | Jakarta 3.1 | PostgreSQL 16 | Tested |
| StatelessSession | JDK 21 | Boot 3.4 | ORM 6.6 | Jakarta 3.1 | PostgreSQL 16 | Not used |

Statuses must reflect the actual test suite. Do not mark Tested just because the framework provides the feature.

### 16.1. Why Is a Feature Matrix Useful?

An upgrade may leave basic CRUD intact while changing Envers revision behavior, query result ordering, sequence allocation, batch insert, custom type mapping, multi-tenant routing, LOB handling, lock timeouts, or second-level cache serialization.

A feature matrix helps QA focus on the contracts the application actually uses.

## 17. Dependency Alignment: Avoiding Self-Inflicted Version Conflicts

### 17.1. Prefer One BOM as the Primary Management Source

With Spring Boot, use the Spring Boot parent or Boot BOM; do not manually pin Spring/Hibernate modules unnecessarily; record exceptions/overrides in the dependency policy; inspect the effective POM/`runtimeClasspath` after resolution.

### 17.2. Do Not Override a Single Hibernate Module in Isolation

Risky example:

~~~xml
<dependency>
    <groupId>org.hibernate.orm</groupId>
    <artifactId>hibernate-core</artifactId>
    <version>6.6.0.Final</version>
</dependency>
~~~

while Envers or dialect modules stay on an older version due to the BOM or another explicit dependency. Hibernate modules can depend on internal APIs; keep versions aligned.

### 17.3. Avoid Two Unintended Persistence API JARs

Check the dependency tree to detect both simultaneously:

~~~text
javax.persistence:javax.persistence-api
jakarta.persistence:jakarta.persistence-api
~~~

A legacy dependency may pull in `javax.persistence`. Do not remove it blindly because that library might actually require the old API; upgrade/replace the library or isolate the module.

### 17.4. Do Not Force All Transitive Versions with Unconditional Exclusions

An exclusion can make the build compile while missing classes at runtime. When excluding a transitive dependency, document the reason and verify runtime linkage.

### 17.5. Use Dependency Analysis as a Signal

Useful tools: Maven `dependency:tree`, Maven `help:effective-pom`, Maven Enforcer, Gradle `dependencies`/`dependencyInsight`, Gradle dependency locking, SBOM generation, and dependency scanners.

Tools reporting unused/conflicting dependencies do not replace framework compatibility review.

## 18. Building a CI Matrix

A useful CI matrix tests only purposeful combinations, not every possible combination.

Illustrative GitHub Actions matrix example:

~~~yaml
strategy:
  fail-fast: false
  matrix:
    java: [17, 21]
    database:
      - postgres:15
      - postgres:16
    include:
      - java: 21
        database: postgres:16
        profile: production-candidate

steps:
  - uses: actions/setup-java@v4
    with:
      distribution: temurin
      java-version: "21"
  - run: ./mvnw -B verify
~~~

This is a skeleton; in practice you need service containers/Testcontainers, secure credentials, and valid matrix expressions per a complete workflow.

### 18.1. Choose the Matrix by Goal

- **Minimum JDK:** verify the lowest supported runtime.
- **Production JDK:** verify the exact deployed JDK.
- **Database min/max:** verify still-supported database versions.
- **Target upgrade:** verify the candidate stack.
- **Cross-version smoke:** run a migration/compatibility suite on major changes.

You do not need to run the entire test suite on every JDK/database combination if cost is too high; you can tier smoke/integration/full tests.

### 18.2. Build Matrices Should Not Use Floating Tags

For example, `postgres:latest` can cause CI to unexpectedly change the database major version. Pin a specific image tag, or better yet a digest when reproducibility is required.

Similarly, do not use `1.+`, `6.+`, or `latest.release` for production dependencies if reproducible builds are required.

### 18.3. The Matrix Must Have Real Runtime Tests

A compile-only job is not enough. At minimum you need application context startup, Hibernate metadata/bootstrap, connection acquisition, schema validation/migration, CRUD transactions, query pagination/sorting, optimistic locking, rollback, batch writes, Envers if used, native SQL/custom types, and connection pool shutdown/restart.

## 19. Upgrade Strategy: Change Across One Boundary at a Time

Do not upgrade Java, Spring Boot, Hibernate, the JDBC driver, and the database major version in a single step unless there is a compelling reason. When everything changes at once, failure attribution becomes very difficult.

### 19.1. Inventory Before Upgrading

List JDK and vendor/patch, Spring Boot/Spring Framework/Spring Data, Hibernate modules and custom integrations, `javax.*` imports, JPA XML mappings, custom Hibernate types/dialects/listeners, JDBC driver, DB server/extensions, migration tool, Testcontainers, connection pool settings, runtime container/server, and native SQL/stored procedures.

### 19.2. Choose a Supported Target Stack

Read the compatibility requirements and dependency management of the target Boot line. Lock in the target JDK, database, and driver before editing code.

### 19.3. Upgrade the JDK Within the Current Stack When Possible

Separate the JDK change from the major framework migration to detect Java runtime/TLS/GC/build plugin errors independently. If the current JDK is already EOL or the target framework requires a higher JDK, plan the transition beforehand or in a controlled simultaneous phase.

### 19.4. Migrate javax to jakarta Namespace

This is a code and library ecosystem migration: source imports, servlet/filter APIs, validation APIs, persistence annotations, XML descriptors, custom integrations, and generated code.

Use controlled IDE/refactoring/search tools, then compile and run runtime tests. Do not replace every occurrence of `javax.` because some Java SE packages remain valid; only migrate the Jakarta EE APIs that changed namespace.

### 19.5. Upgrade Spring Boot/Hibernate Together on the Release Train

Prefer the Boot BOM to manage Spring/Hibernate. After upgrading, read the migration guides and fix custom Hibernate APIs/types/dialects.

### 19.6. Keep the Database Major Version Fixed Initially If Possible

Upgrade the ORM/framework first on the current DB already supported by the target Hibernate. Then upgrade the DB/driver separately. If both must be upgraded due to support lifecycle, split into phases and test each pair.

### 19.7. Driver Upgrades Can Be Independent but Need Testing

The JDBC driver is the bridge between runtime and DB. Changing the driver can affect TLS/authentication, type mapping, generated keys, fetch/cursor behavior, prepared statement caching, and exception codes. Pin the exact driver patch and test transactions/LOBs/batching.

## 20. Sample Upgrade Sequence: Boot 2.7 to Boot 3.x

~~~mermaid
flowchart TD
    A["Inventory + dependency matrix"] --> B["Choose supported JDK/DB target"]
    B --> C["Upgrade JDK and build plugins"]
    C --> D["Migrate javax APIs to jakarta"]
    D --> E["Upgrade Spring Boot/Spring Framework"]
    E --> F["Upgrade Hibernate ORM + Envers via BOM"]
    F --> G["Upgrade JDBC driver and verify DB dialect"]
    G --> H["Schema/query/transaction integration tests"]
    H --> I["Staging load + rollback rehearsal"]
    I --> J["Production rollout"]
~~~

Some projects may need to migrate the namespace and Boot in the same branch due to dependency constraints; still split commits/phases so they can be reviewed and bisected.

### 20.1. Find Legacy Imports

~~~bash
grep -R "javax.persistence" src
grep -R "javax.validation" src
grep -R "javax.servlet" src
~~~

In PowerShell you can use:

~~~powershell
Get-ChildItem -Recurse -File -Include *.java,*.xml |
    Select-String -Pattern 'javax\.persistence|javax\.validation|javax\.servlet'
~~~

Review the results; do not replace every `javax` package.

### 20.2. Inspect Hibernate Internal API Usage

Find code calling packages such as `org.hibernate.type.*`, `org.hibernate.dialect.*`, `org.hibernate.boot.*`, `org.hibernate.engine.*`, `org.hibernate.event.*`, and `org.hibernate.query.*`.

Not every usage is internal or breaking, but custom types/dialects/SPIs typically have a higher migration cost than JPA-standard code.

### 20.3. Test Schema Generation/Validation

Do not let `ddl-auto=update` silently alter the production schema during a major upgrade. Use reviewed migration scripts, then run Hibernate schema validation/metadata checks per policy.

## 21. Testing Database Compatibility

### 21.1. Test on the Same Database Engine

H2 does not replace PostgreSQL/MySQL/SQL Server/Oracle to prove SQL compatibility. Databases differ in types, identity/sequence, JSON, collation, locking/isolation, null ordering, pagination, timestamp precision, DDL syntax, constraints/indexes, generated keys, and transaction behavior.

Use Testcontainers or a real DB environment matching the production engine/major version.

### 21.2. Schema Migration Tests

A migration test should:

1. Create an empty database at the exact version.
2. Run all migrations from the baseline.
3. Inspect schema metadata.
4. Bootstrap Hibernate with schema validation.
5. Run CRUD and query tests.
6. Verify constraints/indexes/triggers.
7. Test upgrading from older schema versions.
8. Verify rollback/forward-fix policy.

### 21.3. Do Not Test Only a Fresh Database

A production system has schema history and existing data. Test fresh installs, upgrades from the most recent schema version, upgrades from still-supported schema versions, large table/index migrations, existing Envers audit data, nulls/defaults/backfills, and mixed application versions during rolling deployments if supported.

### 21.4. Test Boundary Data

- Unicode/collation.
- Max decimal precision.
- Daylight saving/timezone timestamps.
- Large LOBs.
- Empty/null strings.
- Large batches.
- Duplicate keys.
- Concurrent updates.
- Deadlocks/lock timeouts.
- Transaction rollbacks.
- Connection loss/retry.

## 22. JDBC Driver and Connection Pool Compatibility

A driver upgrade needs testing for authentication mechanisms, TLS certificates/ciphers, DNS/failover behavior, connection validation, prepared statement caching, fetch size/cursors, generated keys, batch update counts, LOB streaming, timezone properties, exception SQLState/vendor codes, socket/read/login timeouts, and network interruption during commit.

### 22.1. HikariCP Cannot Mask Driver Incompatibility

A pool may establish connections successfully while queries/LOBs/authentication/failover still fail. Test the full transaction lifecycle, not just a `SELECT 1` health check.

### 22.2. Connection Lifetime and Server Policy

Check DB/proxy/load balancer idle timeouts, TCP keepalive, pool `maxLifetime`, and validation policy. A new driver may change default connection behavior.

### 22.3. Failover and Commit Uncertainty

When DB failover happens between `COMMIT` and the response, the client may not know whether the transaction committed. The matrix should include failure/retry tests and a business idempotency policy.

## 23. Support Lifecycle and Security

A combination may be technically compatible yet no longer maintained.

The matrix should track vendor support end dates, community support/EOL, security maintenance status, runtime patch cadence, database extended support status, JDBC driver support status, and internal exception/waiver expiry.

### 23.1. Do Not Look Only at the Major Version

An older patch in a release line may still contain CVEs or bugs fixed in newer patches. Pinning versions helps reproducibility, but there must be a process for applying security patches.

### 23.2. SBOM

Generate a Software Bill of Materials to know which artifacts the application actually ships, including transitive dependencies. An SBOM supports security reviews, license reviews, and incident response; it does not prove compatibility on its own.

### 23.3. Exceptions Must Have an Owner and Expiration Date

~~~text
Component: legacy JDBC driver
Reason: vendor database certification pending
Status: exception approved
Owner: persistence platform team
Mitigation: restricted network + integration monitoring
Review date: 2026-12-15
Exit plan: upgrade to supported driver line
~~~

Do not let a "temporary override" exist indefinitely.

## 24. Production, Staging, Local, and CI Matrices

Differing environments can invalidate test results.

| Environment | Java | DB | Driver | Role |
| --- | --- | --- | --- | --- |
| Developer local | JDK 21 | PostgreSQL container 16 | Pinned driver | Fast feedback |
| CI minimum | JDK 17 | PostgreSQL 15 | Pinned driver | Verify minimum supported |
| CI production candidate | JDK 21 | PostgreSQL 16 | Pinned driver | Verify production target |
| Staging | Production JDK 21 patch | Same DB major/config class | Same driver | Load/operational validation |
| Production | Exact approved runtime | Managed PostgreSQL 16 | Exact approved driver | Certified combination |

Not every environment needs the exact same database patch if there is a reason, but you must know the exact differences and ensure staging reflects critical production behaviors.

### 24.1. Local H2 Still Has a Place

H2 is suitable for some fast unit/repository smoke tests, but it must not be treated as proof of database compatibility. Keep an integration suite running against the real engine.

### 24.2. Pin Testcontainers Images

~~~java
@Testcontainers
class OrderRepositoryIT {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16.4");
}
~~~

The specific tag in the example should be replaced by a version/digest approved by the organization. Do not use `postgres:latest`.

## 25. Managing the Version Matrix as Code

A YAML/JSON file can store the state:

~~~yaml
matrixVersion: 1
profiles:
  production:
    java:
      distribution: temurin
      runtime: "21"
      compilerRelease: "21"
    springBoot: "3.4.x"
    springFramework: "bom-managed"
    hibernateOrm: "bom-managed"
    jakartaPersistence: "provider-aligned"
    hibernateEnvers: "same-as-hibernate-core"
    jdbc:
      artifact: "org.postgresql:postgresql"
      version: "pinned-in-build"
    database:
      product: "PostgreSQL"
      major: "16"
    status:
      vendor: "SUPPORTED"
      project: "TESTED"
      production: "CERTIFIED"
~~~

Values like `bom-managed` are conceptual expressions; in a machine-readable matrix you should export the exact resolved version from the build.

### 25.1. Separate Desired State and Observed State

- **Desired:** the version the project intends to use.
- **Resolved:** what the dependency resolver selected.
- **Runtime observed:** the actual classes/packages/database at runtime.
- **Certified:** the combination that passed the gate.

If you only store desired versions, transitive overrides can cause production to run a different combination.

### 25.2. Automated Report Generation

CI can resolve the Maven/Gradle dependency graph, extract the JDK version and compiler release, record the database image/version, generate an SBOM, compare against the approved matrix, fail the build on unapproved overrides, and upload reports/evidence.

You do not need to infer every compatibility rule automatically; tools can detect drift, while support decisions require evidence.

### 25.3. Review the Matrix in Dependency PRs

Every PR upgrading Spring Boot/Hibernate/JDBC should include before/after versions, BOM diff, dependency tree diff, release notes, namespace/API changes, test results, database/driver compatibility evidence, and a rollback plan.

## 26. Anti-Patterns When Building a Matrix

| Anti-pattern | Risk | Fix |
| --- | --- | --- |
| Recording only Java and Hibernate | Misses Spring/JPA/driver/DB | Record the full stack |
| Recording `latest` | Not reproducible | Pin exact versions |
| Checking compile only | Runtime/integration failures | Startup + DB integration tests |
| Treating `javax` and `jakarta` as interchangeable | Entities not recognized | Choose one namespace per stack |
| Overriding Hibernate outside the Boot BOM | Spring/Hibernate integration mismatch | Use BOM or tested exception |
| Upgrading ORM and DB simultaneously | Hard to isolate root cause | Split into phases |
| Using H2 as proof of DB support | SQL semantics differ from production | Test the real engine |
| Testing only fresh schemas | Upgrades on legacy data can fail | Test migration from production-like schema |
| Not pinning Testcontainers images | CI silently changes DB version | Pin tag/digest |
| Recording only vendor-supported | App-specific features untested | Add project-tested/certified |
| Ignoring the driver | TLS/types/failover failures | Make driver a dimension |
| Using dialect classes from old blogs | Class/API changed | Cross-check Hibernate version |
| Not recording EOL | Old stack lacks security fixes | Lifecycle column + owner |
| Keeping only desired versions | Runtime drift | Resolve/report actual versions |
| Ignoring custom Hibernate APIs | Migration compile/runtime failures | Inventory custom SPI/types/dialects |
| No rollback rehearsal | Upgrade has no way back | Test rollback/forward recovery |

## 27. Process for Building a Matrix from an Existing Project

### Step 1 — Collect Actual Versions

Build and production JDK vendor/version, Maven/Gradle wrapper, Spring Boot parent/plugin/BOM, effective dependency versions, Hibernate core and module artifacts, Persistence API JAR/namespace, JDBC driver, database server, connection pool, and migration/test dependencies.

### Step 2 — Map Dependency Relationships

Mark which components are managed by the Boot BOM, which are pinned by the application, and which are provided by the container/database.

### Step 3 — Cross-Check Support Matrices

Consult official release documentation for the JDK, Spring Boot, Spring Framework, Hibernate, Jakarta Persistence, JDBC driver, and database. Record the release/document version and verification date.

### Step 4 — Classify Hard Boundaries

Java minimum/runtime bytecode, `javax` versus `jakarta`, Hibernate provider API level, Spring Boot managed versions, JDBC driver/server pair, and database SQL/dialect features.

### Step 5 — Create the Project-Tested Matrix

Run build, startup, migration, CRUD, transaction, query, Envers/custom mappings, and failure tests on the target combination.

### Step 6 — Record Status and Owner

Each combination has a status, evidence, owner, review date, and exception/exit plan.

### Step 7 — Integrate into CI/Dependency Update Workflows

Automatically detect drift and require review when dependencies/DB/JDK change.

## 28. Example of an Upgrade Decision

Suppose the current project is:

~~~text
Java 11
Spring Boot 2.7
Spring Framework 5.3
Hibernate ORM 5.6
JPA 2.2 / javax.persistence
PostgreSQL 14
PostgreSQL JDBC driver pinned
~~~

Target:

~~~text
Java 21
Spring Boot 3.4
Spring Framework 6.2
Hibernate ORM 6.6 line (Boot-managed)
Jakarta Persistence 3.1
PostgreSQL 16
Supported JDBC driver line
~~~

### 28.1. Key Changes

1. Java runtime increases to 21.
2. Spring Boot/Spring Framework major generation changes.
3. `javax.persistence` migrates to `jakarta.persistence`.
4. Hibernate 5.6 moves to Hibernate 6.6.
5. Custom Hibernate types/dialects/listeners require migration.
6. JDBC driver is updated per the support matrix.
7. Database moves from 14 to 16.
8. Migration scripts and Testcontainers images change.
9. Envers schema/query behavior must be verified.

### 28.2. Phase Breakdown

| Phase | Change | Gate |
| --- | --- | --- |
| 0 | Inventory + current baseline | Dependency/SBOM/report |
| 1 | JDK upgrade within old stack if supported | Build/runtime/GC/TLS |
| 2 | Namespace migration | Compile + entity bootstrap |
| 3 | Boot 3/Hibernate 6 upgrade | ORM integration suite |
| 4 | JDBC driver update | Connection/CRUD/LOB/batch/failover |
| 5 | Database 16 upgrade | Migration/query/locking/load |
| 6 | Staging/canary | SLO + operational checks |
| 7 | Production rollout | Rollback/forward-fix ready |

The exact order depends on dependency constraints and support windows. Phases 2 and 3 may need to be combined while still keeping separate evidence.

### 28.3. Mandatory Persistence Tests

- Entity scanning and metadata bootstrap.
- ID generation: identity/sequence/table.
- Embeddables, converters, inheritance.
- JPQL/HQL/Criteria queries.
- Native SQL.
- Pagination/sorting.
- Fetch joins/lazy loading.
- Batch insert/update.
- Optimistic/pessimistic locking.
- Transaction propagation/rollback.
- LOB/JSON/UUID/time types.
- Envers revisions/relations.
- Multi-tenancy if used.
- Schema validation and migration.
- Connection pool under load.
- Database failover/retry.

### 28.4. Rollback Is Not Simply Redeploying Old Code

If the new app has run schema migrations incompatible with the old app, redeploying old code can fail. Use expand-contract migrations when rolling deployments are required:

1. Add schema structures compatible with both old and new apps.
2. Deploy read/write code in stages.
3. Backfill data.
4. Switch traffic/feature flags.
5. Drop old schema structures only after the rollback window closes.

For a database major upgrade, rollback may require restore/replica/snapshot or a forward fix; do not assume downgrading the server is always safe.

## 29. Checklist for Reviewing a Version Upgrade PR

- [ ] JDK build/runtime/version is clearly recorded.
- [ ] Java compiler release matches target policy.
- [ ] Spring Boot release line is supported on that JDK.
- [ ] Spring Framework/Spring Data are consistently managed by the BOM.
- [ ] Hibernate ORM matches Boot/provider integration.
- [ ] Jakarta Persistence API matches namespace/provider.
- [ ] No unintended `javax.persistence` dependencies remain.
- [ ] Hibernate Envers/module versions are aligned.
- [ ] Custom types/dialects/listeners have been checked.
- [ ] JDBC driver supports the Java runtime and DB server.
- [ ] Database major/minor is within support policy.
- [ ] Dialect/SQL features are verified.
- [ ] Flyway/Liquibase migrations are tested.
- [ ] Testcontainers image is pinned.
- [ ] CRUD/query/transaction/locking/batch tests pass.
- [ ] Envers/custom mappings pass if applicable.
- [ ] Load/connection pool/failover tests are appropriate.
- [ ] Dependency tree/SBOM diff is reviewed.
- [ ] EOL/security lifecycle is updated.
- [ ] Staging/canary and rollback/forward-fix plan are ready.
- [ ] Matrix/evidence/owner/review date are updated.

## 30. Practice Exercises

### Exercise 1 — Distinguishing Matrix and Dependency Tree

The dependency tree shows Hibernate 6.6 and Jakarta Persistence API 3.1. Why is that not enough to conclude the application is production-compatible?

### Exercise 2 — javax and jakarta

An entity importing `javax.persistence.Entity` runs with Spring Boot 3/Hibernate 6. Explain why two annotations with the same name are still incompatible. List the files/artifacts to inspect during migration.

### Exercise 3 — Java Baseline

The Hibernate provider requires Java 11, while the Spring Boot line requires Java 17. What is the application's minimum runtime? Why?

### Exercise 4 — BOM Override

A Boot 3.3 project overrides `hibernate-core` to a different version while Envers remains on the BOM. What errors could occur? How should alignment be managed?

### Exercise 5 — Spring Data JPA

Why must Spring Data JPA be a separate dimension in the matrix even though it uses Hibernate as its provider?

### Exercise 6 — JDBC Driver

The driver connects to PostgreSQL but has not been tested with the new Java runtime. Which features must be tested beyond `SELECT 1`?

### Exercise 7 — Database Version

The Hibernate dialect supports the PostgreSQL family, but the application needs a function available only in a newer server major version. Can the dialect make the older server support that function?

### Exercise 8 — Representative Matrix

Build a matrix for Boot 2.7/Java 11/Hibernate 5.6 and Boot 3.4/Java 21/Hibernate 6.6, recording namespaces and migration points.

### Exercise 9 — H2

A test suite passes on H2. Why does that not prove query/locking/type behavior is correct on production PostgreSQL?

### Exercise 10 — Testcontainers

Why does using `postgres:latest` as a CI image create risk? How do you pin a database image?

### Exercise 11 — Hibernate 5 → 6

List five categories of custom integrations that can be affected by a Hibernate major upgrade.

### Exercise 12 — Envers

Why should Envers align its version with Hibernate ORM? Name test cases to run when upgrading.

### Exercise 13 — Java Compiler

Explain the difference between `source`, `target`, and `--release`. Why does `--release` help control the API surface?

### Exercise 14 — Vendor-Supported vs Project-Tested

A vendor declares support for Java 21, but project CI only runs Java 17. How should the matrix record the status?

### Exercise 15 — Database Driver Pair

Design the columns needed to record compatibility across database server, JDBC driver, and Java runtime.

### Exercise 16 — Dependency Convergence

A project has two versions of `jakarta.persistence-api` pulled transitively. Which tools help find the cause, and why should you not just add arbitrary exclusions?

### Exercise 17 — Schema Migration

An ORM upgrade changes DDL. Why should you not rely on `ddl-auto=update` in production? Design a migration test.

### Exercise 18 — Upgrade Sequencing

A project wants to upgrade JDK, Boot, Hibernate, driver, and DB simultaneously. Why does splitting into phases reduce incident investigation time?

### Exercise 19 — Feature Matrix

A stack passed CRUD tests but has not tested Envers and multi-tenancy. What should the status of those two features be? Why not label the entire stack CERTIFIED?

### Exercise 20 — Support Lifecycle

A combination still runs, but the Hibernate line is EOL. What risks should be recorded in the matrix and exception record?

### Exercise 21 — Rolling Deployment

A migration drops an old column immediately when the new app is deployed. Why might the still-running old app fail? Describe expand-contract.

### Exercise 22 — Version Drift

The desired matrix lists Hibernate 6.6, but production runtime resolves 6.5 due to a dependency override. Where should you inspect and which artifact should you update?

### Answer Hints

- **Exercise 1:** You also need Boot/Spring integration, namespace, Java, driver/server pair, runtime tests, and project evidence.
- **Exercise 2:** They are two distinct binary types; check imports, XML, generated code, listeners, custom integrations, and transitive APIs.
- **Exercise 3:** Java 17 because the highest constraint in the stack determines the minimum runtime.
- **Exercise 4:** `NoSuchMethodError`, SPI incompatibility, linkage/runtime errors; use the BOM or align all Hibernate modules.
- **Exercise 5:** Repository/query implementations and Spring integration have their own release train/API compatibility.
- **Exercise 6:** TLS/auth, batching, generated keys, LOBs, timezone, fetch/cursor, failover, exception codes.
- **Exercise 7:** No; the dialect generates SQL, but the server must execute the feature.
- **Exercise 8:** Boot 2.7 typically uses `javax`/JPA 2.2/Hibernate 5.6; Boot 3.4 uses `jakarta`/JPA 3.1/Hibernate 6.6 line, with exact versions per BOM.
- **Exercise 9:** SQL dialect, type mapping, locks, isolation, sequences, JSON, and pagination differ across engines.
- **Exercise 10:** Floating tags cause uncontrolled DB version changes; pin the tag/digest.
- **Exercise 11:** Custom types, dialects, event listeners, interceptors, boot metadata/query APIs, enhancement.
- **Exercise 12:** The module uses provider APIs; test revision creation, relation auditing, deletes, schema, and queries.
- **Exercise 13:** `source` controls syntax, `target` controls bytecode, and `release` also restricts platform APIs.
- **Exercise 14:** `vendor=SUPPORTED`, `project=NOT_TESTED`; do not mark `CERTIFIED`.
- **Exercise 15:** Product/server version, driver artifact/version, Java runtime, JDBC level, TLS/auth, features, status/evidence.
- **Exercise 16:** Maven dependency tree/effective POM or Gradle `dependencyInsight`; exclusions can cause missing runtime classes.
- **Exercise 17:** DDL changes require reviewed migrations, schema validation, and upgrade tests on legacy data.
- **Exercise 18:** Keeping the change scope small helps attribute failures to a single boundary and roll back independently.
- **Exercise 19:** `NOT_TESTED`/`UNKNOWN`; there is insufficient evidence to certify the features.
- **Exercise 20:** Security fixes/support, operational risk, exception owner/expiry/exit plan.
- **Exercise 21:** The old app still queries the dropped column; keep the schema backward-compatible via expand-contract.
- **Exercise 22:** Dependency resolution, BOM override, lockfile/container artifact; update the matrix from the actual resolved runtime.

---

## Summary

**A version matrix is an evidence-backed compatibility contract between Java, Spring, Hibernate, Jakarta Persistence, the JDBC driver, and the database.**

1. Specify **Java build/runtime/compiler**, not just a single JDK number.
2. Use the **Spring Boot BOM** as the primary dependency management source when using Boot; verify exact resolved versions.
3. Distinguish `javax.persistence` (legacy JPA 2.x) from `jakarta.persistence` (Jakarta Persistence 3.x). This is a real namespace/binary boundary.
4. Align Hibernate ORM, Envers, and Hibernate modules; check Spring Data/Spring Framework integration.
5. Treat the **JDBC driver and database server as a pair**, and test Java runtime, TLS/authentication, SQL types, and operational behavior.
6. Build both a component matrix and a feature matrix; distinguish vendor-supported, project-tested, and production-certified.
7. Automatically detect dependency drift in CI, pin database images, store evidence, and track lifecycle status.
8. Upgrade in phases, test legacy schemas/data, and prepare rollback or forward-fix before production rollout.

**A combination should only be considered production-ready when exact versions are identified, all components are within support policy, and the persistence features the application actually uses have passed testing on a production-representative database, driver, and runtime.**

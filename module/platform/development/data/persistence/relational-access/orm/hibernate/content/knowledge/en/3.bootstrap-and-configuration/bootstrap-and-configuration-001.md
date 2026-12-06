# Choosing a Compatible Version Stack Across Java, Hibernate, Jakarta Persistence, and the JDBC Driver

In a Java application using Hibernate to persist data into a relational database, choosing versions does not stop at asking "what is the latest Hibernate version?". You need to choose **a version stack that works together**: the Java runtime, Hibernate ORM, Jakarta Persistence API, JDBC driver, and database server version. If the project uses Spring Boot, Quarkus, or an application server, that platform also imposes additional dependency and support-lifecycle constraints.

This lesson explains how to identify constraints, read compatibility matrices, choose an appropriate version stack for a new or maintained project, declare dependencies with Gradle/Maven, and recognize errors that arise when mixing incompatible versions.

> **Time scope:** the illustrative versions and release statuses in this lesson were checked against vendor documentation on **2026-11-15**. Patches and support policies continue to change; before upgrading or deploying, re-verify on the official release pages. **Dependency examples are illustrative configurations with pinned versions, not a claim that they are always the latest releases.**

## 1. Understanding the Role of Each Component

| Component | Role | Constraints to Check |
| --- | --- | --- |
| **Java/JDK/JRE** | Runs application and library bytecode, provides `java.sql`/`javax.sql` | Minimum Java level of libraries, tested/supported Java versions, versions used to compile and run |
| **Hibernate ORM** | ORM provider managing entities, mappings, SQL, persistence context | Which Java versions are supported, which Jakarta Persistence version is implemented, compatible databases/dialects and frameworks |
| **Jakarta Persistence API** | Standard `jakarta.persistence.*` API for entities, `EntityManager`, JPQL, etc. | Specification version implemented by the Hibernate provider, API namespace, framework/application server requirements |
| **JDBC API** | Standard connection/query API included in the JDK, e.g., `Connection`, `PreparedStatement` | JDBC level provided by the JDK; JDBC capabilities the driver actually supports |
| **JDBC driver** | Connection implementation for a specific database type | Minimum Java, supported database servers, protocol, TLS/authentication, JDBC level implemented |
| **Database server** | The database that actually stores and queries data | Server version, data types, SQL/dialect syntax, features supported by the driver and ORM |
| **Framework/container (if any)** | Manages dependencies, datasource, transactions, and JPA integration | Hibernate/Jakarta Persistence versions provided by the BOM or runtime |

A typical flow:

```text
Application (compiled and run with the chosen Java version)
  └─ Jakarta Persistence API
      └─ Hibernate ORM (provider implementing the API)
          └─ Java JDBC API + vendor JDBC driver
              └─ PostgreSQL / MySQL / Oracle / SQL Server / ...

If using Spring Boot:
Application → Spring Data JPA / EntityManager → Hibernate → JDBC driver → database
                    ↑
              Spring Boot BOM manages many dependency versions
```

**Do not equate version numbers**: Hibernate `7.x` does not mean you need Jakarta Persistence `7.x`; Jakarta Persistence `3.2` is not JDBC `3.2`; PostgreSQL JDBC driver `42.7.x` is also unrelated to Hibernate `7.x` in its numbering scheme.

## 2. Compatibility Is the Intersection of Multiple Conditions

A technology stack can only be chosen when all conditions are satisfied simultaneously:

```text
Java runtime supports Hibernate
            ∩
Hibernate implements the target Jakarta Persistence API
            ∩
JDBC driver runs on the Java runtime
            ∩
JDBC driver supports the database server
            ∩
Hibernate supports the database dialect/version
            ∩
Framework/container (if used) allows this combination
            =
         Usable version stack
```

After satisfying the technical conditions, you must also consider **maintenance status**, security patches, upgrade schedules, and the ability to run integration tests. "The program starts up" does not prove that all features, data types, transactions, and migrations are compatible.

### 2.1. Three Easily Confused Concepts

1. **Minimum Java to run:** libraries are compiled for a specific class-file level. An older Java runtime cannot load classes that require a newer class-file version.
2. **Supported/tested Java:** the list of JDKs published by the vendor. A JDK outside the list may run some cases, but is not guaranteed in the public matrix.
3. **Java used to build Hibernate itself:** may differ from the Java runtime needed to run the published artifact. Read the requirements section for **artifacts/applications**, and do not confuse it with requirements for contributors building Hibernate from source.

Similarly, **JDBC API level** and **driver version** are two different parameters. For example, Java 21 includes the JDBC APIs of a modern JDK, but a driver declaring JDBC 4.2 compliance might not provide all additional calls from JDBC 4.3. It can still run on Java 21 if the vendor confirms support for that JDK and the application only uses capabilities implemented by the driver.

## 3. Java – Hibernate – Jakarta Persistence Matrix

Hibernate publishes compatible Java and Jakarta Persistence versions by **release series**. The table below is based on [Hibernate ORM releases](https://hibernate.org/orm/releases/) and individual release series pages as of 2026-11-15:

| Hibernate ORM Series | Java Listed in the Official Matrix | Jakarta Persistence | Release Status at Reference Date |
| --- | --- | --- | --- |
| **7.4** | 17, 21, 25, 26 | **3.2** | Latest stable |
| **7.2** | 17, 21, 25 | **3.2** | Limited support |
| **6.6** | 11, 17, 21; Java 25 from 6.6.40+, Java 26 from 6.6.49+ | **3.1** | Limited support |
| **8.0** | Development branch, not chosen as production default | **4.0** | Development, not considered a stable series |

Direct sources: [Hibernate 7.4](https://hibernate.org/orm/releases/7.4/), [Hibernate 7.2](https://hibernate.org/orm/releases/7.2/), [Hibernate 6.6](https://hibernate.org/orm/releases/6.6/).

**How to read it correctly:**

- If your organization must run **Java 11**, Hibernate ORM **6.6** is a branch listed as supporting Java 11; you should not arbitrarily pair Hibernate 7.4 with Java 11.
- With **Java 17 or Java 21** in a new project, Hibernate **7.4 + Jakarta Persistence 3.2** is an option within the matrix above, provided the framework/container and database also align.
- With code and runtime currently on **Hibernate 6.6 + Jakarta Persistence 3.1**, upgrading to Hibernate 7.x is not just changing one version: you need to check APIs, mappings, queries, and migration guides.
- If using Java 25/26, note the **minimum patch requirement within the Hibernate 6.6 series**. Only looking at `6.6` while ignoring `.40+` or `.49+` easily leads to wrong conclusions.
- A release series may be downgraded in support level later. Prioritize official maintenance policies and tested upgrade paths instead of blindly choosing the highest version.

> Matrix data lists **Java versions explicitly stated by the vendor**, which does not mean every Java number in between automatically receives the same level of support. When you need a different JDK, review the current compatibility policy, release notes, and test results.

## 4. Choose Jakarta Persistence Based on Hibernate, Not Independently

Jakarta Persistence is commonly provided as an API artifact:

```text
jakarta.persistence:jakarta.persistence-api:<version>
```

Hibernate ORM typically uses the dependency:

```text
org.hibernate.orm:hibernate-core:<version>
```

Each Hibernate provider implements a specific Jakarta Persistence level. For the illustrated series:

```text
Hibernate ORM 6.6   → Jakarta Persistence 3.1
Hibernate ORM 7.2   → Jakarta Persistence 3.2
Hibernate ORM 7.4   → Jakarta Persistence 3.2
```

Do not declare `jakarta.persistence-api:3.2` independently while keeping Hibernate 6.6 just to get "the newest API": code may compile when it sees new methods, but the 6.6 provider does not guarantee Jakarta Persistence 3.2 behavior. Conversely, forcing API 3.1 when the provider is built for 3.2 can omit interfaces/methods expected by the provider and cause errors at startup or when invoking features.

A special note for legacy systems: **`javax.persistence.*` and `jakarta.persistence.*` are two different namespaces**, which cannot be fixed by bumping versions arbitrarily. Jakarta Persistence 3.x uses `jakarta.persistence.*`; many JPA 2.x-based applications use `javax.persistence.*`. Upgrading Hibernate and Jakarta Persistence may require updating imports, configurations, and related dependencies across the entire application.

```java
// Entity using Jakarta Persistence 3.x
import jakarta.persistence.Entity;
import jakarta.persistence.Id;

@Entity
public class Product {
    @Id
    private Long id;

    protected Product() {}
}
```

`java.sql.Connection` and `javax.sql.DataSource` **remain in the Java/JDBC packages** and do not change to `jakarta.sql.*`.

## 5. Choosing a JDBC Driver: Check Both Java and the Database Server

Hibernate and Jakarta Persistence do not replace the JDBC driver. Each DBMS has a driver matching its protocol. When choosing one, always consult **the vendor's driver documentation** along at least four dimensions:

1. **Minimum / tested JDK runtime.** A driver compiled for a newer Java version than the actual runtime can cause `UnsupportedClassVersionError`.
2. **Compatible database servers.** Newer drivers may drop support for older protocols or servers; older drivers may not understand authentication or features of newer servers.
3. **JDBC and vendor-specific features.** Check support for `java.time`, generated keys, batching, transactions, JSON/ARRAY types, streaming, and timeouts if the application requires them.
4. **TLS, authentication, patching policy.** Choose a release that is still maintained and meets security infrastructure requirements, avoiding keeping an old driver simply because a test connection succeeded.

### 5.1. PostgreSQL Example

The common PostgreSQL driver has coordinates:

```text
org.postgresql:postgresql:<version>
```

According to the [pgJDBC download page](https://jdbc.postgresql.org/download/) at the reference date, version **42.7.14** requires **Java 8 or higher** and provides the JDBC 4.2 variant for Java 8+. The documentation also notes that newer drivers no longer guarantee compatibility with very old PostgreSQL servers; therefore, you must check the server version as well, not just the JDK.

A Java 21 project using Hibernate 7.4, Jakarta Persistence 3.2, and PostgreSQL can choose `org.postgresql:postgresql:42.7.14`, then verify that the existing PostgreSQL server version is supported by both pgJDBC and Hibernate. **The number `42.7.14` is the driver's release number, not JDBC API 42.7.14.**

### 5.2. MySQL Example

The official driver uses coordinates:

```text
com.mysql:mysql-connector-j:<version>
```

According to the [MySQL Connector/J compatibility guide](https://dev.mysql.com/doc/connector-j/en/connector-j-versions.html), at the reference date the Connector/J **26.10** series states it runs on **JRE 8+**, implements **JDBC 4.2**, and supports **MySQL Server 8.4+**. This is a clear example that **the server version drives driver selection**; you cannot infer from the JDK alone that the driver will be compatible with any older MySQL server.

### 5.3. For Oracle Database or SQL Server

- **Oracle JDBC:** besides version, the vendor often publishes artifact variants per JDK level, such as `ojdbc...` names; choose according to the Java–Oracle Database support matrix and official driver guide, checking authentication/TLS.
- **Microsoft SQL Server JDBC:** some artifacts have classifiers or release formats specifying the target JRE; check the compatibility table between driver release, JDK, and SQL Server/Azure SQL, while verifying TLS/encryption.

Do not apply the PostgreSQL or MySQL versions in the examples above to other DBMSs. Drivers from different vendors are not drop-in equivalents for each other.

## 6. Considering Database Dialect and Schema

A "Java + Hibernate + Jakarta Persistence + driver" combination can still fail to operate properly when the **database version** falls outside what the ORM supports. Hibernate uses dialect information to generate SQL and select pagination syntax, data types, identity/sequence handling, locking, and DBMS-specific expressions.

For example, two PostgreSQL server generations may differ in supported data types or SQL features; a driver completing a connection handshake does not guarantee that every `DDL`, `INSERT`, `SELECT`, pagination, and transaction generated by Hibernate will be compatible.

When specifying a version stack, record:

```yaml
runtimeJava: 21
hibernateOrm: 7.4.x
jakartaPersistence: 3.2
jdbcDriver: org.postgresql:postgresql:42.7.14
database: PostgreSQL
databaseServer: "actual deployed version"
platform: "Java SE / Spring Boot / Quarkus / Jakarta EE"
```

This dataset captures all conditions that need verification. Do not fill in an unverified database version. For multi-environment systems, check staging, production, cloud-managed database versions, and upgrade limits in each environment.

## 7. Step-by-Step Process for Choosing Versions in a New Project

### Step 1 — Lock the Target Java Runtime

Choose a JDK supported by your organization and suitable for the deployment environment, e.g., **Java 21**. Clearly distinguish `java -version` on the build machine, the JDK used by Gradle/Maven to compile, and `java -version` in Docker/server. If the runtime runs Java 17 while code is compiled to Java 21 class files, the application will not start even if Hibernate dependencies are completely Java 17 compatible.

Configure a Java toolchain or `--release` to control compilation output; do not rely solely on whichever Java version happens to be installed on a laptop.

### Step 2 — Check the Framework/Container Before Choosing Hibernate

If using **Spring Boot**, **Quarkus**, **WildFly**, or another application server, open the compatibility matrix and dependency management of **that exact framework version**. These platforms typically test a specific Hibernate/Jakarta Persistence set.

For example, at the reference date, the Hibernate table shows **Hibernate ORM 7.4** listed with **Spring Boot 4.1**; Hibernate **6.6** is listed with **Spring Boot 3.4–3.5**. This does not mean you should swap Hibernate in a Boot 3.x project to 7.4 via a one-line dependency override. In a Spring Boot application, you normally let **Boot's BOM/dependency management select the ORM version** first, and only change it deliberately when integration documentation proves compatibility.

### Step 3 — Choose a Maintained Hibernate Series Matching Java

Use the [Hibernate ORM matrix](https://hibernate.org/orm/releases/) to identify compatible series, check maintenance policies, and note a specific **patch version**. Do not choose `7.+`, `latest.release`, `SNAPSHOT`, or dynamic version ranges for builds that need to be reproducible.

### Step 4 — Derive the Jakarta Persistence Level from the Hibernate Matrix

For example, if you chose Hibernate 7.4, use the Jakarta Persistence **3.2** API rather than upgrading the API independently. If using a framework's dependency management, let it align the API and provider; declare directly only when necessary and avoid duplicate versions.

### Step 5 — Choose the Right JDBC Driver for Your Database

Check driver documentation for **Java runtime + database server version**. Check TLS/authentication requirements and specific data types as well, then pick a maintained patch. Do not treat "Java 21 can load the driver" as proof that "the driver supports our database".

### Step 6 — Pin Dependencies and Record the Version Stack

Declare fixed versions or use an appropriate BOM/version catalog/lockfile to keep dependency resolution consistent between CI and developer machines. Record the Java runtime, actual Hibernate/API/driver versions, database, and framework so future debugging has full context.

### Step 7 — Verify Real Integration

After finalizing the version stack for an active project, verify that the application can open connections, create an `EntityManagerFactory`, map entities correctly, execute CRUD, and run business queries involving special data types/transactions. When upgrading from an older version, follow the migration guide for **each major/minor jump** rather than checking compilation alone.

## 8. Example Version Stack and Gradle Configuration

Suppose you are building a Java SE application accessing PostgreSQL without Spring Boot. An illustrative version stack at the reference date:

| Component | Illustrative Choice | Rationale |
| --- | --- | --- |
| Java | **21** | Listed in Hibernate 7.4's Java support matrix |
| Hibernate ORM | **7.4.15.Final** | Stable patch in the 7.4 series, pinned for reproducible builds |
| Jakarta Persistence | **3.2.0** | Matches the specification level implemented by Hibernate 7.4 |
| pgJDBC | **42.7.14** | Driver for PostgreSQL, supports Java 8+ |
| PostgreSQL server | Existing version, verified supported | Must separately check pgJDBC and Hibernate compatibility |

Example `build.gradle` using Gradle Groovy DSL:

```groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

dependencies {
    implementation 'jakarta.persistence:jakarta.persistence-api:3.2.0'
    implementation 'org.hibernate.orm:hibernate-core:7.4.15.Final'

    runtimeOnly 'org.postgresql:postgresql:42.7.14'
}
```

In this example, **the API is declared explicitly to state the programming contract**. Hibernate may already pull in the Jakarta Persistence API transitively, so when integrating into a real project you should inspect the dependency tree to avoid duplicate versions. The JDBC driver is placed in `runtimeOnly` if application code does not directly import `org.postgresql.*` classes; all JDBC access through standard APIs does not need the driver on the compile classpath.

Active Hibernate releases may receive new patches after the reference date. To upgrade patch `7.4.15.Final` to a newer `7.4.x` patch, review the release notes and run regression tests without automatically jumping major versions to `8.x`.

### 8.1. Equivalent Maven Configuration

If using Maven, the same version stack can be expressed in the `properties` and `dependencies` sections of `pom.xml`:

```xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
    <hibernate.version>7.4.15.Final</hibernate.version>
    <jakarta.persistence.version>3.2.0</jakarta.persistence.version>
    <postgresql.jdbc.version>42.7.14</postgresql.jdbc.version>
</properties>

<dependencies>
    <dependency>
        <groupId>jakarta.persistence</groupId>
        <artifactId>jakarta.persistence-api</artifactId>
        <version>${jakarta.persistence.version}</version>
    </dependency>
    <dependency>
        <groupId>org.hibernate.orm</groupId>
        <artifactId>hibernate-core</artifactId>
        <version>${hibernate.version}</version>
    </dependency>
    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <version>${postgresql.jdbc.version}</version>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

This is a **configuration snippet**, not a complete `pom.xml`. A Maven build also needs an appropriate compiler plugin/toolchain to use the target JDK; the `maven.compiler.release` property controls the output Java level when supported by the Maven Compiler Plugin.

### 8.2. Declaring an Entity with the Selected Jakarta Persistence API

```java
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "books")
public class Book {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String title;

    protected Book() {}  // JPA requires a no-arg constructor

    public Book(String title) {
        this.title = title;
    }

    public Long getId() { return id; }
    public String getTitle() { return title; }
}
```

To run, the application also needs `persistence.xml` or equivalent bootstrap configuration, JDBC URL/credentials, a matching `books` table, and transaction boundaries. Never put real database passwords into source code or release artifacts.

## 9. Example Configuration When Using Spring Boot

In Spring Boot, the starting point is usually a **tested BOM/starter**. Conceptual example using Gradle:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '<appropriate-boot-version>'
    id 'io.spring.dependency-management' version '<appropriate-dependency-management-version>'
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-jpa'
    runtimeOnly 'org.postgresql:postgresql'
}
```

The placeholders in the example remind the learner to choose Boot/plugin versions from the documentation of the specific Boot line in use; the snippet above is not a runnable build file as-is. **Do not manually add `hibernate-core` and `jakarta.persistence-api` with arbitrary versions** when the starter/BOM already manages them. If there is a reason to override, read the compatibility matrices of Spring Boot, Hibernate, and the corresponding release notes.

You must also distinguish **Hibernate ORM** from **Spring Data JPA**: Spring Data JPA is the repository layer; Hibernate ORM is typically the provider handling mapping/SQL underneath. Upgrading Spring Data JPA does not automatically mean Hibernate supports every new Jakarta Persistence API.

## 10. Some Version Combinations: Recommended, Needs Verification, Avoid

| Scenario | Assessment | Reason |
| --- | --- | --- |
| Java 21 + Hibernate 7.4 + Jakarta Persistence 3.2 + pgJDBC 42.7.14 | **Well-founded compatibility** | Matches the cited Java/JPA and driver matrices; still need to verify PostgreSQL server and framework |
| Java 11 + Hibernate 6.6 + Jakarta Persistence 3.1 + Java 11-compatible driver | **Well-founded compatibility, note maintenance** | Hibernate 6.6 supports Java 11 but is in limited support at the reference date |
| Java 11 + Hibernate 7.4 | **Does not fit matrix** | Hibernate 7.4 publishes Java 17/21/25/26 and does not list Java 11 |
| Java 21 + Hibernate 6.6 + independently forced Jakarta Persistence 3.2 API | **Do not mix arbitrarily** | Hibernate 6.6 implements Jakarta Persistence 3.1, not 3.2 |
| Java 21 + Hibernate 7.4 + `javax.persistence` API 2.x | **Wrong namespace/API generation** | Hibernate 7.x belongs to the `jakarta.persistence.*` family |
| Java 21 + Hibernate 7.4 + very old JDBC driver | **Must verify carefully** | May lack DB server/TLS support, fail authentication/data types, or be end-of-life |
| Spring Boot 3.x + forced Hibernate 7.4 without checking BOM | **Integration risk** | Hibernate/Spring Boot combinations must rely on the integration matrix, not just Java and Jakarta Persistence |

This table is only a **compatibility assessment under known conditions**; it does not replace application testing and does not guarantee a specific system will work if the DBMS version, schema, or infrastructure differs from assumptions.

## 11. When Do Version Conflicts Surface and How to Recognize Them?

### 11.1. `UnsupportedClassVersionError`

The message typically reads "class file version X, runtime only recognizes up to Y". The cause may be Hibernate/driver or the application itself compiled for a newer Java version than the actual runtime. Check the runtime JDK, Java toolchain, Docker base image, and minimum Java requirement of every related dependency.

### 11.2. `NoClassDefFoundError: jakarta/persistence/...`

The Jakarta Persistence API may be missing, excluded from dependencies, or the classpath may be using legacy `javax.persistence.*` JPA classes. Inspect the runtime classpath and namespace rather than editing imports in a single file.

### 11.3. `NoSuchMethodError`, `AbstractMethodError`, `NoSuchFieldError`

Usually indicates a **binary API mismatch** between JARs at runtime—for example, Hibernate expects a method from a newer dependency while the runtime loads an older version. Inspect the dependency tree, version resolution, and the actual packaged JARs; the exact cause must be confirmed from the stack trace.

### 11.4. `ClassNotFoundException: org.postgresql.Driver` or "No suitable driver"

The JDBC driver may be missing on the runtime classpath, the JDBC URL may be malformed, or the driver failed to load. For PostgreSQL, URLs typically begin with `jdbc:postgresql://...`; for MySQL, `jdbc:mysql://...`. Check the driver dependency, datasource configuration, and actual runtime environment.

### 11.5. Authentication, TLS, Handshake, or SQL Dialect Errors

When the application loads classes but cannot connect, check the server version, authentication/TLS policies, connection configuration, driver version, and network. If it connects but queries fail, inspect the SQL generated by Hibernate, the database dialect, the schema, and the SQL features supported by the server.

### 11.6. "Works on My Machine, Fails on Deploy"

Check `java -version` in the target runtime environment, base image, BOM/lockfile, dependency cache, whether an application server provides its own JPA provider, and whether multiple versions of Hibernate/Jakarta Persistence are on the classpath. On an application server, classloader conflicts can occur if the application bundles a different provider alongside the server-provided one.

## 12. Inspecting Resolved Dependencies with Build Tools

To **inspect** which JARs the project actually resolved, you typically run:

```bash
# Gradle: inspect the full runtime classpath
./gradlew dependencies --configuration runtimeClasspath

# Gradle: find out why a specific Hibernate version was selected
./gradlew dependencyInsight --dependency hibernate-core --configuration runtimeClasspath

# Maven: list effective dependencies
mvn dependency:tree

# Maven: focus only on Hibernate and Jakarta Persistence
mvn dependency:tree -Dincludes=org.hibernate.orm:hibernate-core,jakarta.persistence:jakarta.persistence-api
```

These commands are **illustrations of how to inspect a project**, not commands executed for this lesson. Their output should be read to identify which dependency declares each version and whether any transitive dependency was overridden. Runtime errors can also stem from a server/container or JARs outside the dependency tree of the module being inspected.

Factors that should also be verified when testing a new combination:

| Check | Purpose |
| --- | --- |
| `java -version` across build, test, production | Confirm the JDK actually in use |
| Resolve `hibernate-core` and `jakarta.persistence-api` | Confirm matching specification series |
| Resolve JDBC driver | Confirm the right artifact for the database type and selected version |
| Boot provider/`EntityManagerFactory` | Confirm Hibernate initializes mappings and connectivity |
| Transactional CRUD | Confirm reads, writes, rollbacks, and key generation work |
| Domain-specific queries and data types | Confirm dialect/driver match the existing database |
| Schema migration | Confirm DDL/data type compatibility; use managed migration tools for production |
| Integration tests on real DBMS | Catch differences between mocked test DBs and operational databases |

## 13. Upgrading a Legacy System More Safely

Suppose a system currently runs **Java 11 + Hibernate 6.6 + Jakarta Persistence 3.1**. To upgrade to the Hibernate 7.4 series, you need to plan multiple coordinated changes:

1. **Survey the baseline:** record the Java runtime, Spring Boot/framework (if any), Hibernate patch, Jakarta Persistence API, driver, database server version, and other Hibernate integration libraries such as Search/Validator.
2. **Choose the target stack:** e.g., Java 21 + Hibernate 7.4 + Jakarta Persistence 3.2, along with a matching Spring Boot/runtime. Check support policies before committing.
3. **Review migration guides:** check changes in APIs, entity mappings, HQL/JPQL, dialects, naming strategies, ID generation, schema validation, and caching. Do not treat a major upgrade as simply changing artifact coordinates.
4. **Synchronize dependencies:** remove obsolete overrides and old APIs; avoid having both `javax.persistence-api` and `jakarta.persistence-api` appear because components look similar but use different namespaces.
5. **Update the JDBC driver deliberately:** select based on the new JDK **and** actual database server, including TLS and authentication standards.
6. **Run end-to-end tests and measure SQL:** execute migrations with a rollback plan, run CRUD/transaction/query tests, and compare SQL logs, query counts, response times, lazy loading behavior, and optimistic locking.

If an organization must remain on Java 11, it may have to continue on a Java 11-supported Hibernate line during the transition, while clearly recognizing the support/maintenance level at deployment time and maintaining a Java upgrade plan. Do not upgrade a single component independently just to "get a newer version" while ignoring other dependencies.

## 14. Documenting Version Decisions for the Development Team

A short note kept alongside the project helps others understand why the current version stack was chosen:

```markdown
## Persistence stack decision

- Runtime/compile target: Java 21
- Hibernate ORM: 7.4.15.Final
- Jakarta Persistence: 3.2.0
- Database: PostgreSQL <verified-server-version>
- JDBC driver: org.postgresql:postgresql:42.7.14
- Framework/platform: Java SE (no framework BOM)
- Source: Hibernate ORM 7.4 compatibility matrix,
  pgJDBC download/compatibility documentation
- Decision date: 2026-11-15
- Upgrade rule: apply patches after reading release notes and running integration tests
```

In a real project, replace the placeholder with the verified database version, store the decision in a README/ADR or version catalog, and update the verification date whenever the stack changes. For projects whose dependencies are managed by a framework, also record the **framework and BOM versions** to explain the origin of resolved dependencies.

## 15. Scenario Exercises

**Scenario A.** Production machines only have Java 11; the team wants to use Hibernate 7.4 and Jakarta Persistence 3.2 immediately without changing the runtime. Is this suitable?

**Answer:** No, according to the referenced matrix. Hibernate 7.4 lists Java 17/21/25/26. The team needs to upgrade the Java runtime to a supported JDK, or consider a Hibernate series that supports Java 11 with its corresponding Jakarta Persistence level while reviewing maintenance policy.

**Scenario B.** A project uses Java 21, Hibernate 6.6, and Jakarta Persistence 3.1. A developer bumps Jakarta Persistence alone to 3.2 to use a new API. Is that sufficient?

**Answer:** No. Hibernate 6.6 is listed as implementing Jakarta Persistence 3.1. Raising only the API risks missing runtime implementations or classpath mismatches; if 3.2 features are needed, evaluate upgrading the provider and its dependent components.

**Scenario C.** Hibernate and Jakarta Persistence match the matrix, but the application cannot connect to an older MySQL server after upgrading the driver. Which layer fails first?

**Answer:** Check compatibility between the JDBC driver, database server, and connection/authentication mechanisms first, along with JDBC URL/TLS settings. Hibernate's compatibility with Java does not prove a JDBC driver supports every server version.

**Scenario D.** A Spring Boot project declares the JPA starter and manually forces `hibernate-core` to a new major version because the IDE suggested an update. What should you do?

**Answer:** First consult the BOM and integration matrix for the exact Spring Boot version. Unless compatibility is verified, prefer upgrading the framework along a supported path or keeping the Hibernate version managed by the framework; run integration tests if an override is truly mandatory.

## 16. Official References to Consult When Choosing Versions

The following links are official verification sources; prioritize the latest information at the time of project execution:

- [Hibernate ORM — Releases & compatibility matrix](https://hibernate.org/orm/releases/): Java, Jakarta Persistence, Spring Boot/Quarkus, and release status per series.
- [Hibernate ORM 7.4](https://hibernate.org/orm/releases/7.4/) and [Hibernate ORM 6.6](https://hibernate.org/orm/releases/6.6/): detailed compatibility tables and documentation/migration links.
- [Hibernate ORM — Documentation](https://hibernate.org/orm/documentation/): user guide, migration guide, related versions and APIs.
- [Jakarta Persistence specification](https://jakarta.ee/specifications/persistence/): specification/API scope and versions.
- [PostgreSQL JDBC Driver — Download & compatibility](https://jdbc.postgresql.org/download/): driver releases and Java/database requirements.
- [MySQL Connector/J — Compatibility](https://dev.mysql.com/doc/connector-j/en/connector-j-versions.html): Connector/J constraints across Java/JDBC/MySQL server.
- [Spring Boot — Dependency Versions](https://docs.spring.io/spring-boot/appendix/dependency-versions/coordinates.html): BOM-managed dependencies; make sure to select the documentation for the Boot version in use.

## Conclusion

Choose versions **from the outside in**: lock the Java runtime and framework, pick a supported Hibernate series, take the exact Jakarta Persistence level Hibernate implements, and then select a JDBC driver based on **both Java and the actual database server**. Finally, pin dependencies, read migration guides when upgrading, and verify through integration tests against a real database. No "always use the largest version" rule of thumb can replace checking this full set of constraints.

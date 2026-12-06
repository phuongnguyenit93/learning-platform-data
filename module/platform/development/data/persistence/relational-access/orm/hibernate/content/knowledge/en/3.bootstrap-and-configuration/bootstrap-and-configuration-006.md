# Choosing a Dialect and Verifying DBMS Support in Hibernate

When initializing a Java application using Hibernate to access a relational database, two questions must be answered: **which DBMS SQL variant will Hibernate generate?** and **is the actual database version supported by the current Hibernate version?**

A **Hibernate Dialect** describes the SQL syntax and certain capabilities of a database management system (DBMS). For instance, `PostgreSQLDialect` describes PostgreSQL, while `MySQLDialect` describes MySQL. A Dialect helps Hibernate render SQL, handle pagination, select SQL data types, manage key generation, and generate specific DDL, locking, or function syntax. A Dialect **does not replace a JDBC driver**, cannot fix broken connectivity, and does not make two different databases fully compatible.

**Modern principle:** with Hibernate 6 and later, when using a supported DBMS and readable JDBC metadata, let Hibernate **auto-detect the Dialect**. Only configure one explicitly when there is a specific requirement, such as using a custom/third-party Dialect. Afterward, still verify the database version, driver, and the features your application actually uses.

## 1. Why Does Hibernate Need a Dialect?

SQL has common standards, yet each engine implements different subsets and uses different syntax for the same need. Consider retrieving the third page of results, 10 records per page:

```java
List<PurchaseOrder> orders = entityManager
    .createQuery(
        "select o from PurchaseOrder o order by o.id",
        PurchaseOrder.class)
    .setFirstResult(20)
    .setMaxResults(10)
    .getResultList();
```

The application uses the uniform JPA/Hibernate API, but the SQL sent to the DBMS must match that engine. For example, two common syntax forms:

```sql
-- PostgreSQL: a SQL form using LIMIT/OFFSET
SELECT id, status
FROM purchase_orders
ORDER BY id
LIMIT 10 OFFSET 20;

-- SQL Server: a SQL form using OFFSET/FETCH
SELECT id, status
FROM purchase_orders
ORDER BY id
OFFSET 20 ROWS FETCH NEXT 10 ROWS ONLY;
```

These are illustrative examples showing syntax differences; **there is no guarantee Hibernate always emits these exact two SQL queries**. Actual SQL depends on the Dialect, database version, query structure, mappings, and Hibernate version.

```mermaid
flowchart TD
    A["Java application<br/>JPA / Hibernate"] --> B["Hibernate queries and mappings"]
    B --> C["DBMS Dialect<br/>and actual version"]
    C --> D["Appropriate SQL"]
    D --> E["JDBC driver"]
    E --> F[("Database")]
    G["JDBC DatabaseMetaData"] -. "Identifies DBMS<br/>and version" .-> C
```

Capabilities typically influenced by the Dialect:

| Area | What Information Does the Dialect Provide? | Consequence of Mismatch |
|---|---|---|
| Pagination | How to express limit/offset, top/fetch, and related SQL | Invalid SQL or unexpected result bounds |
| Data types | How supported SQL types are represented, e.g., numeric, string, date/time, DB-specific UUID/JSON | Incorrect DDL, incompatible mappings |
| Identifier generation | Ability to use sequences, identity columns, and retrieve generated keys | Inserts fail or ID strategy does not run |
| SQL functions | How string, math, date/time functions, and expressions are rendered | HQL/Criteria compiles to SQL the DB rejects |
| Locking | How certain locking clauses and related features are generated | Syntax errors or unexpected lock behavior |
| DDL | Syntax for creating tables, sequences, constraints, and quoting identifiers | Schema generation fails |
| Version capabilities | Which features are supported starting from a given DB version | ORM uses syntax missing from older engines |

These capabilities improve portability across DBMSs, but **portability is never absolute**. Native SQL, full-text search, JSON, specialized indexes, locking, and transaction semantics can still depend heavily on the vendor.

### 1.1. How Do Dialect, JDBC Driver, and DBMS Differ?

| Component | Primary Role | Examples |
|---|---|---|
| Database engine | Storage, SQL execution, transactions, constraints, indexes | PostgreSQL, MySQL, MariaDB, Oracle, SQL Server |
| JDBC driver | Connects Java to the DB; provides `Connection`, `PreparedStatement`, `DatabaseMetaData` | PostgreSQL JDBC driver |
| Hibernate Dialect | Describes SQL variant so Hibernate generates matching statements | `org.hibernate.dialect.PostgreSQLDialect` |
| Hibernate ORM | Manages entities, persistence context, HQL/Criteria, mappings, and SQL generation | `hibernate-core` |
| Application | Chooses queries, business logic, transaction boundaries, schema, and performance goals | Repositories, services, migrations |

Changing the Dialect **does not fix** a wrong username/password, wrong JDBC URL, missing driver, network timeout, or stopped DB. Conversely, a driver connecting successfully does not prove the generated SQL will suit the database.

## 2. How Does Hibernate Determine the Dialect?

### 2.1. Auto-Detection from JDBC Metadata

In Hibernate 6 and subsequent versions, an application targeting a supported DBMS usually **does not need** to declare `hibernate.dialect`. Hibernate can query JDBC `DatabaseMetaData` to identify vendor and version:

- `getDatabaseProductName()`: DBMS name reported by the driver, such as `PostgreSQL`, `MySQL`, `MariaDB`, or `Oracle`.
- `getDatabaseMajorVersion()` and `getDatabaseMinorVersion()`: database version.
- Additional metadata to detect required capabilities.

High-level flow:

```mermaid
flowchart TD
    A["Bootstrap Hibernate"] --> B{"Can JDBC metadata<br/>be read?"}
    B -- "Yes" --> C["Determine DB product/version"]
    C --> D{"Matching Dialect<br/>available?"}
    D -- "Yes" --> E["Use detected Dialect"]
    D -- "No" --> F["Check support matrix<br/>and external Dialects"]
    B -- "No" --> G["Investigate connection error<br/>or offline bootstrap config"]
    G --> H["Supply product/version<br/>if offline init is needed"]
    H --> D
```

Letting Hibernate auto-detect is preferred for standard configurations because it reduces duplicate settings and avoids pinning legacy Dialect class names after upgrading Hibernate. **Even if a Dialect is detected, the DB version may still fall below the minimum supported version published by the Hibernate release.** Version support verification is a separate step.

### 2.2. Spring Boot Example Using PostgreSQL

In an application using Spring Data JPA/Hibernate, `application.properties` can be minimal:

```properties
spring.datasource.url=jdbc:postgresql://localhost:5432/order_db
spring.datasource.username=app_user
spring.datasource.password=change-via-secret-manager

# Only validate schema; do not ask Hibernate to alter tables.
spring.jpa.hibernate.ddl-auto=validate

# No need for spring.jpa.database-platform
# No need for spring.jpa.properties.hibernate.dialect
```

Example dependencies using Gradle Kotlin DSL in a Spring Boot project:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-jpa")
    runtimeOnly("org.postgresql:postgresql")
}
```

`change-via-secret-manager` is an illustrative placeholder. In real systems, retrieve credentials from an appropriate secret management mechanism; never commit passwords. Dependency versions should be managed consistently by the Spring Boot BOM/Gradle dependency management of your project. With `ddl-auto=validate`, the schema must already exist via migrations or a controlled deployment process.

When PostgreSQL and the driver are working, Hibernate reads metadata and picks the matching Dialect. To confirm the exact Dialect selected, check logs or inspect the Dialect object at runtime as shown later.

### 2.3. Property Names When Using Hibernate/JPA Directly

If bootstrapping Hibernate via Jakarta Persistence or custom configuration code, connection properties typically look like:

```properties
jakarta.persistence.jdbc.url=jdbc:postgresql://localhost:5432/order_db
jakarta.persistence.jdbc.user=app_user
jakarta.persistence.jdbc.password=read-from-secret-store
```

These properties can reside in `persistence.xml` or be passed when creating `EntityManagerFactory`. When metadata is accessible and the DB is supported, **`hibernate.dialect` is normally unnecessary**.

Documentation for Hibernate 3–5 may suggest filling in a specific Dialect class. When working with Hibernate 6/7, do not blindly copy instructions meant for older versions: several class names and minimum database version requirements have changed.

## 3. When Should a Dialect Be Configured Explicitly?

### 3.1. Custom and Third-Party Dialects

If a database is not recognized by Hibernate Core or the application uses a Dialect provided by an organization/third party, select that class via `hibernate.dialect`.

```properties
# Hypothetical class, solely illustrating how to set the property:
hibernate.dialect=com.example.persistence.AcmeDialect
```

In Spring Boot, it can be passed via:

```properties
spring.jpa.properties.hibernate.dialect=com.example.persistence.AcmeDialect
```

`com.example.persistence.AcmeDialect` **is not a class distributed by Hibernate**. In real usage, the class must exist on the classpath, extend/implement the proper API for the Hibernate version, and be tested against the target database.

Spring Boot also offers:

```properties
# Use only when explicit specification is required:
spring.jpa.database-platform=org.hibernate.dialect.PostgreSQLDialect
```

With PostgreSQL and modern supported Hibernate, specifying `spring.jpa.database-platform` is usually redundant. Avoid setting multiple conflicting Dialect properties at once; precedence may depend on framework versions and create confusing configurations.

**Caution:** never pick `PostgreSQLDialect` for a non-PostgreSQL engine just because a few basic SQL queries happen to work. Data types, transaction semantics, generated IDs, locking, or DDL can still diverge.

### 3.2. Offline Bootstrap When JDBC Metadata Cannot Be Read

In certain special situations, an application or build tool must bootstrap Hibernate or generate DDL without connecting to a database. Modern Hibernate can be supplied explicit **database product and version** values without reading metadata at startup:

```properties
hibernate.boot.allow_jdbc_metadata_access=false
jakarta.persistence.database-product-name=PostgreSQL
jakarta.persistence.database-major-version=15
jakarta.persistence.database-minor-version=0
```

When using Spring Boot, these Hibernate/Jakarta Persistence properties can be forwarded via:

```properties
spring.jpa.properties.hibernate.boot.allow_jdbc_metadata_access=false
spring.jpa.properties.jakarta.persistence.database-product-name=PostgreSQL
spring.jpa.properties.jakarta.persistence.database-major-version=15
spring.jpa.properties.jakarta.persistence.database-minor-version=0
```

The `15.0` in the example is illustrative; supply the exact supported target version. This configuration fits scenarios where **metadata access is intentionally disabled**; it will not repair a broken DB connection when the application actually needs to read or write data. Supplying a fake version to bypass compatibility checks will not make an older engine support newer syntax.

### 3.3. Legacy Hibernate and Versioned Dialect Names

Some Dialect classes in older Hibernate documentation contained SQL/DB version numbers in their names. Those classes may have been renamed, consolidated, moved to another module, or removed in newer releases. When upgrading Hibernate:

1. Identify the actual `hibernate-core` version running at runtime.
2. Consult the Javadoc/compatibility matrix of that exact version.
3. Remove obsolete `hibernate.dialect` entries if Hibernate auto-detects properly.
4. If using a custom/community Dialect, verify the matching module and version.
5. Verify the outcome by running SQL against the real database.

## 4. Verifying DBMS Support Across Multiple Layers

You cannot conclude "it is supported" merely because the service started up. Distinguish the following verification layers:

| Scope | Question | How to Verify |
|---|---|---|
| Hibernate | Which `hibernate-core` release is actually running? | Runtime classpath, dependency tree, startup logs |
| Database product | Is the target PostgreSQL, MySQL, MariaDB, Oracle, SQL Server, or a compatible engine? | JDBC metadata and DB server details |
| Database version | Do major/minor versions meet the Hibernate release requirement? | Supported databases table for that exact Hibernate release |
| JDBC driver | Is the driver compatible with the DB engine/version and JDK? | Driver docs, connectivity tests |
| Dialect | Is the class in `hibernate-core`, community, or third-party? | Javadoc, dependencies, runtime Dialect inspection |
| SQL and data types | Are the features used by the app supported by the engine? | Integration tests and SQL inspection |
| Schema and performance | Are DDL/migrations, constraints, and query plans right? | Tests on target DB, execution plans |

### 4.1. Reading Database Product and Version via JDBC

You can use an existing `DataSource` to confirm the exact identity reported by the driver:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.SQLException;

public final class DatabaseIdentity {
    private final DataSource dataSource;

    public DatabaseIdentity(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void printIdentity() throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            DatabaseMetaData md = connection.getMetaData();

            System.out.println("DB product: "
                    + md.getDatabaseProductName());
            System.out.println("DB version: "
                    + md.getDatabaseProductVersion());
            System.out.println("Major/minor: "
                    + md.getDatabaseMajorVersion() + "/"
                    + md.getDatabaseMinorVersion());
            System.out.println("JDBC driver: "
                    + md.getDriverName());
            System.out.println("Driver version: "
                    + md.getDriverVersion());
        }
    }
}
```

This is diagnostic code, not a production monitoring mechanism. Do not log passwords, credentials, or URLs that may contain sensitive data. Certain database proxies or "compatible with ..." services may return unexpected metadata; cross-check vendor docs and actual behavior.

### 4.2. Checking Minimum Supported Version Against the Exact Release

Hibernate publishes the list of databases and minimum versions supported by each release. This list **changes across Hibernate versions**. A DB that worked with an older Hibernate release is not guaranteed to remain officially supported on a newer Hibernate line.

To verify compatibility, always check all three together:

```text
Specific Hibernate ORM release
               +
Actual DB product from server/JDBC
               +
Actual DB major/minor version
               ↓
Database compatibility table of that exact Hibernate release
```

For example, do not ask broadly "Does Hibernate support PostgreSQL 10?"; ask "What is the minimum PostgreSQL version supported by the Hibernate release we are running?". If the DB falls below the minimum, the right fix is normally upgrading the DB or choosing a stack that supports it, with risk assessment and a maintenance plan. Forcing a Dialect or faking metadata versions does not make an old DB supported.

### 4.3. Core Dialects vs. Community Dialects

Hibernate Core includes many Dialects in `org.hibernate.dialect`. Hibernate also provides `org.hibernate.orm:hibernate-community-dialects` for Dialects supported at the community level.

Optional dependency example:

```kotlin
dependencies {
    // Add only if the target database requires this module.
    implementation("org.hibernate.orm:hibernate-community-dialects")
}
```

Do not add the community module just for standard PostgreSQL/MySQL when their Dialects are already in Core. If you must use it, check the exact class/package name, auto-detection behavior, supported versions, and keep the community module version aligned with Hibernate Core. "Having a community Dialect" does not mean Hibernate officially tests every feature or every database version.

### 4.4. JDBC Driver and Engine Version Are Independent Conditions

An outdated driver may connect yet fail to expose newer DB features. A newer DB engine also does not guarantee compatibility with an old Hibernate release. Evaluate the combination as a matrix:

```text
      Hibernate ORM version
           ↕
       JDBC driver
           ↕
    Database engine/version
           ↕
   JDK / Spring / Runtime
```

Versions resolved via a Spring Boot BOM or Gradle/Maven can differ from direct dependency declarations. Verify the **runtime** resolution rather than reading a single line in a build script.

Example inspection commands in a Gradle project:

```bash
./gradlew dependencyInsight --dependency hibernate-core --configuration runtimeClasspath
./gradlew dependencies --configuration runtimeClasspath
```

A Maven project can use:

```bash
mvn dependency:tree
```

These commands only illustrate how to inspect dependencies; in multi-module projects, run them against the corresponding module and configuration.

## 5. Confirming the Runtime Dialect

Once an `EntityManagerFactory` exists, an application can inspect the Dialect via Hibernate's internal API for diagnostics:

```java
import jakarta.persistence.EntityManagerFactory;
import org.hibernate.dialect.Dialect;
import org.hibernate.engine.spi.SessionFactoryImplementor;

public final class DialectInspector {
    public static void printDialect(EntityManagerFactory emf) {
        SessionFactoryImplementor sessionFactory =
                emf.unwrap(SessionFactoryImplementor.class);

        Dialect dialect =
                sessionFactory.getJdbcServices().getDialect();

        System.out.println(
                "Selected dialect: " + dialect.getClass().getName());
    }
}
```

`SessionFactoryImplementor` is an internal API that can change across Hibernate major versions; do not make it a core business-logic dependency. You can also inspect startup bootstrap logs if the version in use emits Dialect details.

**Knowing only the Dialect class is not enough**: the same class can render different SQL depending on the detected DB version. Compare the DB name, version, detected Dialect, generated SQL, and tests on the target database.

### 5.1. Observing Actual SQL

In a controlled environment, you can enable SQL logging:

```properties
logging.level.org.hibernate.SQL=DEBUG

# Only when bind parameter diagnostics are genuinely needed:
# logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

Exact logger names vary by Hibernate line. Bind logs can contain sensitive data; enable only when necessary and avoid leaving them on in production. When inspecting, focus on SQL representative of application features: pagination, bulk updates, sequences, key-generating inserts, row locking, and domain queries.

### 5.2. Testing Features, Not Just "Connection Successful"

Hibernate can connect and run simple CRUD while failing on complex queries. Test categories to consider depending on the application:

| Test Group | Purpose |
|---|---|
| Inserts and generated IDs | Identity/sequences are supported and work properly |
| Reading/writing key data types | Java–JDBC–SQL mapping fits the DB |
| Pagination + `ORDER BY` | No syntax errors or unstable paging |
| Constraints / unique / FKs | Data invariants enforced at database level |
| Optimistic / pessimistic locking | Conflicts detected or prevented as designed |
| Native queries, JSON/arrays, vendor functions | Database-specific features actually work |
| Schema validation and migrations | Actual DB structure matches mappings |
| Query plans and indexes | Performance meets requirements under representative data |

Run integration tests against the same DB engine and version as production—for instance via Testcontainers if project infrastructure supports it. H2 in compatibility mode is useful for quick checks, but **cannot replace** real PostgreSQL, MySQL, or Oracle for SQL, transactions, constraints, indexes, and locking.

## 6. Workflow for Selecting a Dialect and Checking DB Support

### Step 1. Identify Target Environments

Document the database product/version in local, CI, staging, and production. Do not assume all environments use the same engine just because they share the JDBC API. If production uses PostgreSQL and local uses H2, those are two DBMSs with different Dialects.

### Step 2. Identify Hibernate, Driver, and Runtime JDK

Check the resolved runtime dependencies, BOM version management, and framework compatibility. Upgrading Spring Boot in a project can change the underlying Hibernate version.

### Step 3. Check the Support Matrix for the Exact Version

Read the "Database/Dialect" section in Hibernate documentation for **the release in use**. Check the minimum supported DB version. If the engine is not supported in Core, check community/third-party/custom Dialects and maintenance policies. Never assume an engine advertised as "SQL compatible" is officially supported.

### Step 4. Configure DataSource and Prefer Auto-Detection

Configure the JDBC URL, driver, credentials, and connection pool. For common supported databases, **do not add `hibernate.dialect` unnecessarily**.

### Step 5. Verify Metadata and Effective Dialect

Inspect `DatabaseMetaData`, check the DB name/version and the Dialect Hibernate selected. If metadata cannot be read, fix connectivity errors first; use offline configuration only when there is a clear reason.

### Step 6. Verify Schema and Migrations

Use a controlled migration tool such as Flyway or Liquibase per project process. Hibernate can validate schemas, but does not safely design production database evolutions. Do not rely on `ddl-auto=update` to smooth over DBMS differences.

### Step 7. Run Integration Tests on the Target DB

Verify mappings, constraints, generated IDs, critical queries, transactions, and locking. Inspect actual SQL and execution plans with representative data. Even a matching Dialect does not automatically create optimal indexes.

### Step 8. Document Decisions and Re-Verify on Upgrades

Document Hibernate/driver/DB versions, any custom Dialect, rationale, vendor-specific features used, and tests executed. Repeat support checks after every upgrade of Hibernate, database, or JDBC driver.

## 7. Common Errors

### 7.1. "Unable to determine Dialect without JDBC metadata"

A Dialect-related error message may merely be a **symptom of a connection failure**: wrong JDBC URL, unreachable DB server, wrong password, TLS error, missing driver, or Hibernate configured to skip metadata access.

How to investigate:

1. Find the **root cause** in the exception chain, especially `SQLException` or `No suitable driver`.
2. Verify the JDBC URL and test connectivity with appropriate tools.
3. Read `DatabaseMetaData` once a valid connection exists.
4. Check Hibernate version and the supported DB list.
5. Use offline metadata properties only if bootstrapping without DB access is genuinely intended.

Adding `hibernate.dialect` may silence a startup error yet **will not restore** a broken data read/write path.

### 7.2. "ClassNotFoundException" or Dialect Strategy Resolution Errors

Often caused by configuring a Dialect class removed in a newer Hibernate version, wrong package name, or missing community/custom artifact. Identify the actual `hibernate-core` version, check its Javadoc, and fix the dependency/config. Do not force an extra older Hibernate version onto the classpath just to recover a legacy class, as that causes classpath conflicts.

### 7.3. SQL Syntax Errors After Successful Bootstrap

Inspect the actual SQL Hibernate sends to the DB and see which feature was rejected. Possible causes include wrong Dialect, misidentified DB/version metadata, HQL rendered into an unsupported feature, or invalid vendor-specific native SQL. Compare the SQL against the real DB engine/version and write a minimal test to reproduce.

### 7.4. "Unsupported database version" or Similar Warnings

The current DB version may be older than what the Hibernate release supports. Do not work around this by faking versions in metadata config; choose an appropriate DB/Hibernate stack and run compatibility tests.

### 7.5. Passes on H2, Fails in Production

H2 can emulate portions of other engines' syntax via compatibility mode, yet does not faithfully reproduce data types, locking, transactions, indexes, DDL, or migrations. Run integration tests on the production engine before deploying.

### 7.6. Right Dialect, Slow Queries

A Dialect controls syntax details; it does not automatically pick optimal fetch plans, indexes, or query plans. N+1 queries, missing indexes, poor tenant filtering, or paginated join fetches can cause severe slowdowns even when the Dialect is completely correct. Measure query counts, execution plans, and transferred data rather than randomly swapping Dialects.

## 8. Common Configuration Scenarios

| Scenario | Reasonable Choice | Mandatory Verification |
|---|---|---|
| PostgreSQL version supported by current Hibernate | JDBC DataSource + auto-detected Dialect | Product/version, SQL, integration tests |
| MySQL or MariaDB | Use the exact matching driver/engine, prefer auto-detection | Do not treat MySQL and MariaDB as identical |
| Database behind proxy or cloud-compatible service | Check metadata, Dialect, and vendor docs | Specific features, locks, generated IDs, DDL |
| Bootstrap/DDL generation without DB access | Supply database product + major/minor version | Generated SQL matches target DB |
| Custom/third-party Dialect | Specify exact class name in `hibernate.dialect` | Classpath, version, real feature tests |
| Dialect in community module | Add matching artifact with same version as Hibernate Core | Community support level and adequate tests |
| Upgrading from Hibernate 5 to 6/7 | Review class names; remove old settings if unnecessary | Compatibility matrix and read/write path tests |

### Decision Example for a PostgreSQL 15 Project

Suppose a Spring Boot system uses modern Hibernate with PostgreSQL 15 in production while CI uses H2:

1. Check the actual Hibernate release on the runtime classpath; verify that release supports PostgreSQL 15.
2. Production configures the PostgreSQL JDBC driver and DataSource; let Hibernate read metadata and pick the PostgreSQL Dialect.
3. CI running H2 uses the matching H2 Dialect, but H2 tests are never treated as sufficient proof of PostgreSQL compatibility.
4. Add PostgreSQL 15 integration tests for critical paths—especially data types/DDL, sequences, transactions, and complex queries.
5. If offline DB bootstrap is required, pass exact database product/version via Hibernate-supported properties; never pick an arbitrary Dialect just to "get past an error".

This separates three concerns cleanly: **SQL variant selection**, **verified engine/version support**, and **verification of real application behavior**.

## 9. Summary

Choosing a Hibernate Dialect means knowing **your DBMS's SQL and capabilities**, not choosing a database on the application's behalf. With Hibernate 6/7 and common supported databases, prefer **automatic Dialect detection via JDBC metadata**. When metadata cannot be read due to an intentional offline bootstrap workflow, supply the database product/version; when using a custom or third-party Dialect, specify the class explicitly and verify compatible dependencies.

To conclude that a DBMS is "supported", you must know the exact **Hibernate release, database product/version, and JDBC driver**, and verify the features your application uses against a real database. Having the right Dialect is necessary for valid SQL, while schemas, constraints, transactions, and performance still require dedicated design and testing.

### Official References

- [Hibernate ORM User Guide](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html) — Database and Database Dialect sections, especially the release's minimum supported DB version table.
- [A Short Guide to Hibernate 7.1](https://docs.jboss.org/hibernate/orm/7.1/introduction/pdf/Hibernate_Introduction.pdf) — Dialect auto-detection and offline configuration properties when JDBC metadata is unavailable.
- [Hibernate ORM Javadocs](https://docs.jboss.org/hibernate/orm/current/javadocs/) — Dialect class names, packages, and contracts.

When consulting documentation, switch to **the exact branch matching the Hibernate version you run**. The `current` link may point to a different release than your project uses.

# Choosing a Compatible Set of Java, Spring Boot, Spring Data, Driver, and Cassandra Versions

## 1. Why Must You Choose an **Entire Set** of Versions?

When building a **Spring Data Cassandra** application, we typically write entities, repositories, use `CassandraTemplate`, and execute CQL queries. However, between Java code and data in Apache Cassandra, there are several interdependent layers:

```mermaid
flowchart TD
    A["JDK running the application"] --> B["Spring Boot + Spring Framework"]
    B --> C["Spring Data Cassandra"]
    C --> D["Apache Cassandra Java Driver"]
    D --> E["Native protocol / CQL over network"]
    E --> F["Apache Cassandra cluster"]
    G["JDK running Cassandra Server"] --> F
    H["Maven or Gradle + BOM"] --> B
    H --> C
    H --> D
```

These layers have **two different types of compatibility**:

1. **Application build/runtime compatibility:** the Java version running Spring Boot, the Spring Framework and Spring Data generations, the Java Driver API, and the Maven/Gradle versions. If mismatched, the application may fail to compile or encounter `NoSuchMethodError`, `ClassNotFoundException`, or Spring context initialization errors.
2. **Server connection compatibility:** the Java Driver connects to Cassandra via the native protocol, encryption, authentication, topology, and CQL. The application may start up but fail when opening `CqlSession`, or only break when using a new CQL data type or feature.

**The application's JDK and the JDK running Cassandra are two separate concerns.** For example, an API running on Java 21 does not require the Cassandra server to also run Java 21: Cassandra has its own Java support policy for each server version. If Cassandra runs in Docker, the JDK inside the image also differs from the JDK used to build the API.

Do not pick each component based on "the latest version" and combine them arbitrarily. A safe starting point is to **choose a stable Spring Boot version first**, letting Boot's dependency management determine Spring Data and the Driver; then select the JDK and Cassandra version suited to the target deployment environment.

## 2. Principles for Determining Compatibility

| Component | What must be checked? | Authoritative source |
| --- | --- | --- |
| Application Java/JDK | Minimum and maximum versions supported by Boot; JDK approved by the organization | **Spring Boot System Requirements** for the exact release branch |
| Spring Boot | Stable version and supported branch; changes when upgrading major versions | Release notes, Boot reference documentation |
| Spring Framework | Framework generation bundled with Boot | Boot BOM / dependency management |
| Spring Data Cassandra | Version aligned with Spring Framework and Spring Data Commons | Spring Boot BOM and Spring Data release train |
| Java Driver | Version, Maven coordinates, API, and usable native protocol | Spring Boot BOM; Apache Cassandra Java Driver documentation |
| Cassandra Server | Release branch and patch; CQL features, topology, security; server's own JDK | Official Apache Cassandra documentation and upgrade guides |
| Maven/Gradle | Can the toolchain run the chosen Boot plugin? | Spring Boot System Requirements |

### 2.1. What is a BOM and Why Should You Use It?

A **BOM (Bill of Materials)** is a curated list of aligned dependency versions. When using `spring-boot-starter-parent` with Maven or the appropriate Spring Boot and dependency management plugins with Gradle, you usually only need to declare the starter, **without manually specifying versions for Spring Data Cassandra and the driver**.

Example:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-cassandra</artifactId>
</dependency>
```

The starter brings in Spring Data Cassandra, the Cassandra Java Driver, and related components according to Spring Boot's dependency management. Learners should inspect the project's actual dependency tree, because the BOM specifies **managed versions**, while the dependency tree shows the **actually resolved versions** after project declarations, exclusions, or overrides.

When a project directly adds `spring-data-cassandra` or `java-driver-core` with a different version, it can accidentally break the alignment established by the starter. Only override when truly necessary, and check release notes, compatibility, and integration tests.

### 2.2. Native Protocol Is Not Identical to Cassandra Version

The Java Driver communicates with Cassandra via the **native protocol**. Driver 4.x negotiates the protocol version with the cluster; Cassandra 3.x and 4.x generations can use different protocol versions. This allows a single driver to serve multiple server versions, but **does not guarantee that every new Cassandra feature is fully understood by an older driver**.

For example, with Cassandra 5.0, new features or data types must be checked individually for driver and Spring Data support. You also need to verify rolling upgrades when a cluster has nodes on different versions. Do not force `advanced.protocol.version` without a specific reason and support matrix; prefer the driver's default negotiation mechanism.

## 3. Two Reference Version Sets

The table below records **two concrete version examples cross-checked against official dependency management documentation on 25/11/2026**. These are learning and configuration-verification baselines, not a guarantee that every environment pair, feature, and topology has been tested.

| Component | 3.5 branch for maintaining existing apps | 4.2 branch for new projects |
| --- | --- | --- |
| Java running API | **Java 21** | **Java 21** |
| Spring Boot | **3.5.16** | **4.2.0** |
| Spring Framework | **6.2.x** managed by Boot | **7.1.x** managed by Boot |
| Spring Data Cassandra | **4.5.13** managed by Boot | **5.2.0** managed by Boot |
| Apache Cassandra Java Driver | **4.19.3** managed by Boot | **4.19.4** managed by Boot |
| Cassandra server for learning & testing | **4.1.x** or **5.0.x** after feature testing | **5.0.x** after integration testing |
| Maven/Gradle | Use versions supported by Boot 3.5 | Use versions supported by Boot 4.2 |

According to the system requirements documentation at the time of comparison, both Boot 3.5 and Boot 4.2 require at least **Java 17**. Choosing **Java 21** in the table is a choice for a learning application using a common LTS JDK that fits both branches; this is **not** a claim that Boot requires Java 21.

**How to read the table:**

- A Spring Data or Driver row stating **"managed by Boot"** means you do not need to declare that version directly in Maven/Gradle when using the proper BOM.
- The Cassandra server row is a **deployment target to be verified**, because the database server version is not a library managed by Spring Boot.
- Patch numbers may change as Spring releases bug-fix versions. In real deployments, open the exact **Managed Dependency Coordinates** page corresponding to your Spring Boot version to see exact versions.
- A new Spring Boot branch may change module/starter structure and APIs used elsewhere in the application. Do not perform a major upgrade simply by editing the version number in `pom.xml`.

Sources to re-verify these baselines:

- [Spring Boot 3.5 – System Requirements](https://docs.spring.io/spring-boot/3.5/system-requirements.html)
- [Spring Boot 3.5 – Managed Dependency Coordinates](https://docs.spring.io/spring-boot/3.5/appendix/dependency-versions/coordinates.html)
- [Spring Boot – System Requirements (current branch)](https://docs.spring.io/spring-boot/system-requirements.html)
- [Spring Boot – Managed Dependency Coordinates (current branch)](https://docs.spring.io/spring-boot/appendix/dependency-versions/coordinates.html)
- [Apache Cassandra Java Driver – Native Protocol](https://apache.github.io/cassandra-java-driver/4.19.0/core/native_protocol/)

### When to Choose Which Branch?

For **projects already running Boot 3.5**, you typically stay on the 3.5 branch and apply patch upgrades according to your maintenance plan. If migrating to Boot 4.2, review the Boot 4 migration guide, Spring Data 5.x, Spring Framework changes, third-party libraries, and re-run the entire integration test suite.

For **new learning projects**, you can choose Boot 4.2 + Java 21 + Cassandra 5.0.x to explore the newer generation; if sample systems or companion libraries only support Boot 3.5, prefer a consistent set aligned with that environment.

## 4. Creating a Maven Application Around a Version Set

The following example selects **Java 21 + Spring Boot 4.2.0**; Spring Data and the driver take their versions from Boot's BOM.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
           https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>4.2.0</version>
        <relativePath/>
    </parent>

    <groupId>dev.learning</groupId>
    <artifactId>spring-cassandra-demo</artifactId>
    <version>0.0.1-SNAPSHOT</version>

    <properties>
        <java.version>21</java.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-data-cassandra</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-test</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
```

You do not need to add `com.datastax.oss:java-driver-core` manually. With driver versions 4.18 and later taken over by Apache, **the managed Maven coordinates may carry the groupId `org.apache.cassandra`**, while public Java packages such as `com.datastax.oss.driver.api.core.CqlSession` still use the familiar namespace. Distinguish between the **dependency groupId** and the **Java import package** to avoid mistakenly concluding there are two different drivers.

If using **Gradle**, the equivalent idea is:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-cassandra'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
```

You must configure the Spring Boot plugin version, Java toolchain, and dependency management/BOM mechanism in the project's build file; the snippet above only illustrates **omitting explicit versions** for the starters. The corresponding Gradle version must satisfy the System Requirements page for the exact Boot version.

### Verifying the Actually Resolved Dependencies

```bash
java -version
mvn -version
mvn dependency:tree
```

In the output, look for:

```text
org.springframework.boot:spring-boot-starter-data-cassandra
org.springframework.data:spring-data-cassandra
org.apache.cassandra:java-driver-core
```

In a Gradle project, you can run:

```bash
./gradlew dependencyInsight --dependency spring-data-cassandra --configuration runtimeClasspath
./gradlew dependencyInsight --dependency java-driver-core --configuration runtimeClasspath
```

If the result differs from the expected BOM, inspect the actual parent/BOM, overridden versions, transitive dependencies, and dependency resolution. When multiple versions conflict, fix them in the dependency management configuration instead of adding yet another version to "force" compilation.

## 5. Preparing the Right Cassandra Server Branch

To test locally, you can run **Cassandra 5.0.x with Docker**. Pick an available specific patch version and pin the image digest in CI/production to prevent silent changes. The command below uses the `5.0` branch tag for a learning environment; replace it with a verified patch tag when exact reproducibility is needed.

```bash
docker run --name cassandra-lab \
  -p 9042:9042 \
  -d cassandra:5.0
```

Once Cassandra is ready, inspect it from the container:

```bash
docker exec cassandra-lab nodetool status
docker exec cassandra-lab cqlsh -e "SELECT release_version FROM system.local;"
docker exec cassandra-lab cqlsh -e "SELECT data_center FROM system.local;"
```

`nodetool status` should show the node in the **UN (Up/Normal)** state. The `release_version` value is the **actual running Cassandra Server version**; `data_center` must match the driver configuration on the Spring Boot side. With a local single-node Docker setup, the datacenter name is typically `datacenter1`, but you must verify it rather than assuming in every environment.

Notes:

- Cassandra Server has its own supported JDK requirements. For the Cassandra 5.0 branch, Apache documentation lists Java 11 and Java 17 for installation/runtime; check the specific server version's guide if installing outside Docker. **Do not assume** Cassandra Server is supported on Java 21 just because the Spring Boot application uses Java 21.
- For real clusters, check release/patch, topology, replication, security, resources, and upgrade plans; a single Docker node is for learning only and does not represent distributed behavior when a node fails.
- The default native port is usually **9042**; do not confuse it with web UI ports or internode communication ports.

### Creating a Test Keyspace and Table

```bash
docker exec -it cassandra-lab cqlsh
```

Inside `cqlsh`, run:

```sql
-- For single-node local Cassandra only.
CREATE KEYSPACE IF NOT EXISTS spring_demo
WITH replication = {
  'class': 'SimpleStrategy',
  'replication_factor': 1
};

CREATE TABLE IF NOT EXISTS spring_demo.books_by_id (
    id uuid PRIMARY KEY,
    title text
);

INSERT INTO spring_demo.books_by_id (id, title)
VALUES (11111111-1111-1111-1111-111111111111, 'Spring Data Cassandra');

SELECT id, title FROM spring_demo.books_by_id
WHERE id = 11111111-1111-1111-1111-111111111111;
```

`SimpleStrategy` with replication factor 1 is only suitable for local single-node examples. In multi-datacenter/multi-node production environments, choose replication based on actual topology and use **`NetworkTopologyStrategy`**. Do not copy illustrative configurations directly to production.

## 6. Configuring Spring Boot and Testing the Connection

Place in the application's `src/main/resources/application.yml`:

```yaml
spring:
  cassandra:
    contact-points: 127.0.0.1:9042
    local-datacenter: datacenter1
    keyspace-name: spring_demo
    schema-action: none
```

The `spring.cassandra.*` properties are auto-configuration provided by Spring Boot. For real Cassandra deployments, adjust contact points, datacenter, credentials, and TLS per environment. `schema-action: none` indicates **not automatically altering the schema on startup**; CQL statements creating keyspaces and tables should be managed explicitly.

If the application runs in **another container on the same Docker network**, `127.0.0.1` refers to the application container itself, not the Cassandra container. In that case, use a service name or hostname resolvable on the network, such as `cassandra-lab:9042`, and ensure both containers share the same network.

### Verifying Entity and Repository Mapping

```java
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("books_by_id")
public class Book {

    @PrimaryKey
    private UUID id;

    private String title;

    protected Book() {
    }

    public Book(UUID id, String title) {
        this.id = id;
        this.title = title;
    }

    public UUID getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }
}
```

```java
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface BookRepository extends CassandraRepository<Book, UUID> {
}
```

Once the application is configured with the right keyspace, Spring Data Cassandra can map `Book` to `spring_demo.books_by_id`. A useful integration test is calling `repository.findById(...)` with the UUID inserted via `cqlsh` and asserting the title; then saving a new UUID using `save` and reading it back via CQL.

In addition to repositories, you can inject `CqlSession`, `CqlTemplate`, or `CassandraTemplate` into a Spring bean to test the lower-level access path. Example:

```java
import com.datastax.oss.driver.api.core.CqlSession;

public String cassandraVersion(CqlSession session) {
    var row = session.execute(
        "SELECT release_version FROM system.local"
    ).one();
    if (row == null) {
        throw new IllegalStateException("Unable to read system.local");
    }
    return row.getString("release_version");
}
```

The method above is only a driver-call illustration, not a production endpoint. It helps verify the **actual server version the connection reaches**, rather than just reading the intended version from a Docker config file.

### If the Repository Does Not Work, Isolate Errors by Layer

1. **`cqlsh` cannot connect:** check whether the server is ready, port/network, DNS, TLS, or authentication.
2. **`cqlsh` connects but Spring Boot fails to create `CqlSession`:** check `spring.cassandra.contact-points`, `local-datacenter`, credentials, driver, and context startup logs.
3. **Session exists but query fails:** check keyspace, table/column names, permissions, and CQL; do not immediately blame versions.
4. **Simple queries work but new features fail:** cross-check Cassandra version, driver, CQL native protocol, and data-type/feature support.
5. **`NoSuchMethodError` or `ClassNotFoundException`:** review `dependency:tree`, direct dependencies, and Spring Data/driver version conflicts.

## 7. A Minimum Test Matrix Before Locking a Version Set

You cannot rely solely on **the application starting up successfully** to conclude the entire set is compatible. Test the specific read/write paths and features you plan to use:

| Check | Action | Expected Result |
| --- | --- | --- |
| Toolchain | `java -version`, `mvn -version` or `gradle --version` | JDK and build tool within Boot's supported range |
| Dependencies | Print dependency tree | Exact Spring Data/Driver managed by BOM; no unexpected versions injected |
| Cassandra Server | `SELECT release_version FROM system.local` | Expected server branch/patch |
| Topology | `SELECT data_center FROM system.local` | Matches `local-datacenter` |
| Connection | Initialize `CqlSession` via Boot | No contact points, protocol, auth, or TLS errors |
| Basic CQL | `INSERT`, `SELECT` by partition key | Read/write with accurate data types and schema |
| Entity mapping | Repository `save` and `findById` | Round trip preserves UUIDs, data types, and column names |
| Template | Read CQL via `CassandraTemplate` | Results map properly to entity |
| Paging | Query enough rows to span multiple pages | No skipped or duplicate rows when paging properly |
| Consistency | Test consistency levels under realistic topology | Response times and replica-failure behavior match expectations |
| New features | SAI, vector, specific data types or CQL if used | Both driver and server support them; tested under realistic workload |
| Load and faults | Concurrent reads/writes, node restarts, timeouts | Appropriate retry policy; monitor p95/p99 |

**Paging and consistency belong in the versioning discussion** because driver APIs or Spring Data handling can change across generations. Upgrading versions alone does not make an ill-suited partition key good: you still need query-driven table design, bounded partitions, appropriate consistency levels, and performance monitoring.

### Rules for Non-Breaking Upgrades

1. **Document the currently running version set** from the JDK, Spring Boot, dependency tree, and `system.local`. Include environment state, CQL features in use, and current test results.
2. **Upgrade patches within the same branch first**, prioritizing bug/security fixes, reviewing release notes, and testing.
3. **Plan major upgrades carefully:** for example, Boot 3.5 → 4.2 brings changes from Spring Framework 6 → 7 and Spring Data Cassandra 4.x → 5.x; review migration guides and changed APIs.
4. **Decouple Cassandra server upgrades from application upgrades** whenever possible; review rolling upgrade guides, native protocol, and new feature support. Do not upgrade every component simultaneously without a rollback strategy.
5. **Run integration tests against a real/representative server or cluster** before rollout. Maintain the versions as a compatibility matrix in the project and update it on every upgrade.

## 8. Common Mistakes

| Mistake | Potential Consequence | How to Avoid |
| --- | --- | --- |
| Applying Java 21 to both API and Cassandra Server just because the API runs Java 21 | Cassandra Server may not support that JDK | Check Java requirements of **both processes** separately |
| Choosing the newest Spring Data Cassandra while keeping an older Boot | Spring Framework / Spring Data Commons conflicts | Use the BOM of the chosen Boot version |
| Declaring a driver with a version mismatching the BOM | Runtime errors or unexpected behavior | Inspect dependency tree; only override with testing |
| Confusing `com.datastax.oss` package with Maven groupId | Adding wrong or duplicate dependencies | Distinguish Java imports from Maven coordinates |
| Using `latest` tag across all environments | Non-reproducible build/test results | Pin patch image/library versions and update under control |
| Assuming basic CQL working means all features are supported | Failures when using vector/SAI or upgrading servers | Test each required feature and protocol |
| Only checking startup | Missing mapping, paging, consistency, or load bugs | Add integration tests and test realistic workloads |
| Setting contact-points to `127.0.0.1` in container environments | Driver connects to the wrong container | Configure DNS/network properly for the environment |

## 9. Practice Exercises

**Scenario 1 – Upgrading a Legacy App:** A service runs Java 17, Boot 3.5, Spring Data Cassandra 4.5, and Cassandra 4.1. The team wants to upgrade Spring Data Cassandra to 5.2 without changing Boot. Explain why Spring Framework, the BOM, and migration guides must be checked before deciding, then outline a sensible upgrade sequence.

**Scenario 2 – Docker:** The API runs Java 21 in one container, and Cassandra 5.0 runs in another container. The application uses `127.0.0.1:9042` and fails to connect. Distinguish network errors from version errors, suggest how to fix `contact-points`, and verify `local-datacenter`.

**Scenario 3 – Support Matrix:** A project uses paging with `Slice`, repositories with composite keys, and CQL queries for a new Cassandra 5.0 feature. Build a version table, confirm actual libraries from Maven/Gradle, write integration tests for all three features, and describe the go-ahead criteria for upgrading.

**Self-Check:**

1. Why should the Spring Boot BOM be the source for choosing Spring Data Cassandra and Java Driver versions?
2. Must the Java version running the application be identical to the Java version running Cassandra Server?
3. What is the difference between native protocol compatibility and Spring Data API compatibility?
4. Why is a successful `CqlSession` connection insufficient to prove paging or new CQL features work?
5. When upgrading Boot to a major version, what components must be re-verified besides the version number in the build file?

## Summary

Choosing a compatible Spring Data Cassandra version set is a decision **verifiable through documentation and testing**. Start with a stable Spring Boot release, use its BOM to align Spring Data and the Java Driver, select a JDK within Boot's supported range, and then verify Cassandra Server across native protocol, schema, CQL, mapping, paging, and real operational conditions. Treat the API JDK and Cassandra Server JDK as separate requirements. A version set is only considered fit for the project once **all queries and features the project relies on have been tested against the actual deployment environment**.

### Official Reference Documentation

- [Spring Boot – Cassandra auto-configuration](https://docs.spring.io/spring-boot/reference/data/nosql.html)
- [Spring Boot 3.5 – Dependency versions](https://docs.spring.io/spring-boot/3.5/appendix/dependency-versions/coordinates.html)
- [Spring Boot – Current dependency versions](https://docs.spring.io/spring-boot/appendix/dependency-versions/coordinates.html)
- [Spring Data Cassandra – Reference](https://docs.spring.io/spring-data/cassandra/reference/)
- [Apache Cassandra Java Driver – Native Protocol](https://apache.github.io/cassandra-java-driver/4.19.0/core/native_protocol/)
- [Apache Cassandra – Installing](https://cassandra.apache.org/doc/stable/cassandra/installing/installing.html)
- [Apache Cassandra – Production recommendations](https://cassandra.apache.org/doc/stable/cassandra/getting-started/production.html)

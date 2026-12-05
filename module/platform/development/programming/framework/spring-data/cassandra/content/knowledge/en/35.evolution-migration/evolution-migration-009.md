# Upgrading Spring Boot, Spring Data, Java Driver, and Cassandra Using a Compatibility Matrix

**Chapter: Evolution and Migration — Spring Data Cassandra**

An application using **Spring Data Cassandra** never upgrades just a single version. The data-access stack spans **Spring Boot**, **Spring Data Cassandra**, **Cassandra Java Driver**, **Apache Cassandra server**, the Java runtime, and the CQL schema itself. Upgrading one component can cause the software to **compile cleanly yet return wrong results**, **start up yet fail to connect**, or **read legacy data fine yet fail on new schemas/data types**.

For instance, upgrading Spring Boot can pull in newer Spring Data Cassandra and Java Driver versions via the BOM; meanwhile, upgrading Cassandra server alters the CQL execution environment, native protocol, node configuration, and storage internals. Changing a partition key additionally requires migrating data to a new table, because you cannot casually alter primary keys via `ALTER TABLE` like adding a regular column.

This lesson presents a method for **building a compatibility matrix backed by verified sources, upgrading in stages, running contract tests, and deploying with a rollback path**. The goal is keeping `CassandraRepository`, `CassandraTemplate`, `CqlTemplate`, and CQL queries working accurately with partition keys, consistency, paging, and distributed performance limits.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **dependency compatibility**, **native protocol compatibility**, and **data-behavior compatibility**.
- Read the Spring Boot BOM, Spring Data release train, and dependency graph to confirm the exact Java Driver version running at runtime.
- Build a target matrix for Spring Boot, Spring Data Cassandra, Java Driver, Cassandra server, and JDK without assuming the "latest" version of each product is automatically compatible.
- Inspect changes to APIs, properties, entity mappings, repositories, `CassandraTemplate`, CQL, consistency, and paging during upgrades.
- Plan a **Cassandra rolling upgrade** separately from application rolling deploys and schema migrations.
- Organize multi-version testing, canaries, p95/p99 observability, driver errors, retries, and data reconciliation.
- Propose rollback paths matched to the scope of change, especially when DDL, SSTables, or transformed data make reverting to an old version complex.

## 2. Four Compatibility Layers to Verify

A one-liner like "Spring Boot X supports Cassandra Y" omits critical details. In reality, there are at least four layers:

| Layer | Component Pair | What Must Be Proven | Example Incompatibility Symptoms |
|---|---|---|---|
| **Build/runtime** | Java <-> Spring Boot <-> Spring Framework <-> Spring Data | Build matches required APIs and runtime; library versions are managed cleanly | `NoSuchMethodError`, `ClassNotFoundException`, auto-config beans fail to instantiate |
| **Driver integration** | Spring Data Cassandra <-> Java Driver | Adapters, exception translation, codecs, mappers, config, and sessions work | Mixing Driver 3.x and 4.x, broken codecs, Driver config ignored |
| **Wire protocol** | Java Driver <-> Cassandra server | Driver handshakes, negotiates protocol, and supports used CQL | Cannot connect to nodes, protocol negotiation error, missing CQL feature |
| **Data contract** | CQL schema <-> entity/repository <-> old and new data | Keyed queries succeed; serialization/deserialization stays intact; consistency/paging work | `InvalidQueryException`, mismatched column names, missing data after dual-write |

~~~mermaid
flowchart LR
    A["JDK and build tool"] --> B["Spring Boot BOM"]
    B --> C["Spring Data Cassandra"]
    B --> D["Cassandra Java Driver 4.x"]
    C --> D
    D -->|"Native CQL protocol"| E["Apache Cassandra cluster"]
    F["Schema: PK, UDT, index, TTL"] --> E
    G["Entity / Repository / Template / CQL"] --> C
    H["Release notes + integration tests"] -.-> B
    H -.-> D
    H -.-> E
~~~

**Compile-time compatibility does not prove operational compatibility.** An application may call `findById` fine against a single lab node yet fail under `LOCAL_QUORUM` while a multi-replica cluster upgrades; a paginated query may return page 1 cleanly yet break when passing paging states across different configurations or schemas.

## 3. Building a Compatibility Matrix from Official Sources

### 3.1. Spring Boot <-> Spring Data <-> Driver Managed by the BOM

**Reference table as of 2026-11-25**, extracted from the *Managed Dependency Coordinates* of the respective Spring Boot release lines. This is a **dependency-version table** when keeping default dependency management, not a blanket guarantee for every Cassandra server or extension:

| Spring Boot | Boot-Managed Spring Data Cassandra | Boot-Managed Java Driver Core | Boot Minimum JDK | Interpretation |
|---|---|---|---|---|
| `3.5.16` | `4.5.13` | `org.apache.cassandra:java-driver-core:4.19.3` | Java 17 | Boot 3.5 application line |
| `4.0.10` | `5.0.9` | `org.apache.cassandra:java-driver-core:4.19.4` | Java 17 | Boot 4.0 / Spring Data 5.0 line |
| `4.2.0` | `5.2.0` | `org.apache.cassandra:java-driver-core:4.19.4` | Java 17 | Boot 4.2 / Spring Data 5.2 line |

Reference sources:

- [Spring Boot 3.5 — Managed Dependency Coordinates](https://docs.spring.io/spring-boot/3.5/appendix/dependency-versions/coordinates.html)
- [Spring Boot 4.0 — Managed Dependency Coordinates](https://docs.spring.io/spring-boot/4.0/appendix/dependency-versions/coordinates.html)
- [Spring Boot — Current Line Managed Dependency Coordinates](https://docs.spring.io/spring-boot/appendix/dependency-versions/coordinates.html)
- [Spring Boot 4.0 — System Requirements](https://docs.spring.io/spring-boot/4.0/system-requirements.html)

**Important notes on the table:**

1. Patch versions in the table **will change** as new patch releases arrive. During each upgrade, consult the exact documentation or BOM of your **actual target version** rather than copying this table as permanent policy.
2. Each row shows an **example set of dependencies managed together**. Never infer that any arbitrary Spring Data 4.5.x + Driver 4.19.x or 5.2.x + random Driver combination has been verified for your application.
3. Java Driver 4.x has different **Maven coordinates** across distribution eras. Newer Apache releases use `org.apache.cassandra:java-driver-core`; Java source still imports packages under `com.datastax.oss.driver.api.core.*`. Changing the **groupId** does not imply changing Java package imports to match the artifact group.
4. When using `spring-boot-starter-data-cassandra`, you normally **do not** declare explicit Spring Data and Driver versions; the Boot BOM aligns the dependency set.
5. The **Cassandra server's JDK** is separate from the JDK running Spring Boot. For instance, Cassandra 5.0 has its own Java runtime requirements; verify Cassandra documentation before upgrading nodes.

If a project is still on Boot 2.x, older Spring Data, or Driver 3.x, step through each generation's migration guide. Never jump straight to Boot 4.x dependencies on an application that has not migrated javax/Jakarta namespaces, Spring APIs, and required configuration.

### 3.2. The Spring <-> Cassandra Server Matrix Is Not a Cartesian Product of Rows

Next, construct a **connectivity verification matrix**, where each cell records the tests to run and their results:

| Client Application Stack | Cassandra 4.1 | Cassandra 5.0 | Mandatory Criteria |
|---|---|---|---|
| Boot 3.5.x + Data 4.5.x + BOM-managed Driver | Must run integration tests | Must run integration tests | Connect/TLS/auth, CQL, mapping, paging, consistency |
| Boot 4.0.x + Data 5.0.x + BOM-managed Driver | Must run integration tests | Must run integration tests | Same contract tests; plus tests for API/config changes |
| Boot 4.2.x + Data 5.2.x + BOM-managed Driver | Must run integration tests | Must run integration tests | Same contract tests; test rolling/mixed states as needed |

"Must run integration tests" **does not mean the combination is unsupported**. It indicates evidence must be gathered for **your specific application, schema, CQL features, and patch versions**. Before marking a cell "PASS," cross-check official documentation and real test runs for that exact combination.

Java Driver 4.x supports native protocol negotiation. Driver 4.19 docs describe support for protocol v3–v5, with Cassandra 4.x negotiating v5. **Do not force** `advanced.protocol.version` or assume every new Cassandra 5.0 feature works just because a session connects. A new CQL feature also depends on **server version, driver/codecs, and application APIs**.

Source: [Apache Cassandra Java Driver — Native Protocol](https://apache.github.io/cassandra-java-driver/4.19.0/core/native_protocol/).

### 3.3. Adding Frequently Overlooked Dimensions to the Real Matrix

An enterprise matrix should also track:

| Dimension | Example Data to Record | Risk If Omitted |
|---|---|---|
| Application JDK | 17, 21; vendor and patch | JVM bugs, TLS provider differences, bytecode/build tool issues |
| Cassandra node JDK | Version approved by Cassandra server | Node fails to start or GC behavior shifts |
| Build plugins | Maven/Gradle, annotation processors | Missing generated mappers, incompatible test plugins |
| Spring Cloud / Observability | Release train, Micrometer, Actuator | Auto-configuration or metric changes |
| Native protocol | Negotiated vs. pinned config | Connection failures in mixed-version clusters |
| Driver custom codecs | Custom UUID/Instant/UDT/vector codecs | Broken mappings or outdated codec assumptions |
| Security | Authentication, TLS, CA, hostname verification | Session startup fails or security guarantees weaken |
| Cluster topology | RF, DC, rack/AZ, CL, node count | Single-node tests mask quorum failures |
| Query contract | PK, clustering, read-model tables, paging | Queries run yet return wrong data or poor performance |

## 4. Capturing the Current Baseline Before Changing Versions

You cannot build an accurate matrix solely from `build.gradle` or `pom.xml` if the project uses overrides, dependency constraints, shaded artifacts, or extra BOMs. Record the **resolved dependency tree**.

### 4.1. Checking with Maven

~~~bash
# Run in the application project directory, not on a Cassandra node.
mvn -version
mvn help:effective-pom
mvn dependency:tree -Dincludes=org.springframework.data:*,org.apache.cassandra:*,com.datastax.oss:*
~~~

`effective-pom` inspects parent/BOM, dependency management, and overrides. `dependency:tree` reveals what actually lands on the classpath; plugin goals and filter syntax can vary by Maven Dependency Plugin version, so adjust as needed.

### 4.2. Checking with Gradle

~~~bash
./gradlew --version
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-data-cassandra --configuration runtimeClasspath
./gradlew dependencyInsight --dependency java-driver-core --configuration runtimeClasspath
~~~

These commands target Java/Gradle projects with `runtimeClasspath`. If a module uses a different configuration, inspect the exact configuration used by the runtime application.

**What to verify:** Only **one expected version** of the core Spring Data Cassandra and Driver modules is present; ensure Driver 3.x is not pulled alongside 4.x and no duplicate core artifacts coexist. For reproducibility, store lockfiles/SBOMs and commit approved plugin/BOM versions.

### 4.3. Initial Inventory Sheet

~~~text
Application: orders-api
Current Boot:            [from build]
Current Spring Data:     [from resolved classpath]
Current Java Driver:     [group:artifact:version]
JDK application:         [version/vendor]
Cassandra servers:      [exact versions per node]
Cassandra keyspace/CL:   [RF/DC/LOCAL_QUORUM etc.]
Schema version/hash:     [migration artifact]
Custom codecs/session:  [yes/no; source owner]
Spring Cloud/test libs: [versions]
Rollback artifacts:     [app image + schema/backfill/backup plan]
~~~

In this template, `[...]` fields must be **collected from real systems**, never guessed. "orders-api" is illustrative only.

## 5. Managing Dependencies via BOM Instead of Pinning Individual Libraries

### 5.1. Maven with Spring Boot Parent

~~~xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>4.0.10</version>
    <relativePath/>
</parent>

<properties>
    <java.version>17</java.version>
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
~~~

This illustrates **upgrading to Boot 4.0.10 per the reference table**, not a recommendation that every project must adopt this exact patch. Spring Data Cassandra and Java Driver versions come from Boot dependency management; do not add a standalone `<version>` to Cassandra dependencies without a clear reason and matching test matrix.

For projects not using the Boot parent, import `spring-boot-dependencies` under `dependencyManagement`. Verify Maven plugin versions and build setup separately because importing a BOM only manages dependencies, not full build configuration like the parent POM.

### 5.2. Gradle with Spring Boot Plugin

Groovy DSL example when also using `io.spring.dependency-management`:

~~~groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '4.0.10'
    id 'io.spring.dependency-management' version '1.1.7'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-cassandra'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
~~~

The dependency-management plugin here is one illustrative option; **verify a plugin version compatible with your target Gradle/Boot versions** in real projects. With Gradle native platforms/BOMs, syntax differs. After making changes, run `dependencyInsight` to confirm the resolved Driver version rather than trusting build scripts by eye.

### 5.3. When Is Overriding the Driver Acceptable?

For example, when a CVE or Driver bug impacts production before the Boot BOM updates, an override can be considered within verified bounds:

1. Document the issue requiring a fix and the minimum driver version per advisories/changelogs.
2. Confirm target Spring Data Cassandra works with that Driver version; never mix mismatched mapper/query-builder module versions arbitrarily.
3. Run integration, contract, and soak tests against both current and target clusters.
4. Record the override alongside rationale, approver, and removal condition once the Boot BOM catches up.

Swapping just the Driver for "latest" can break Boot's tested dependency set; ignoring verified security patches is wrong too. Decisions must rest on the matrix and test evidence.

## 6. Breaking Changes to Review Across Major Versions

### 6.1. Spring Boot / Spring Framework

When upgrading Boot 2.x -> 3.x or 3.x -> 4.x, read the migration guide and release notes for each hop. Common change areas include:

- Minimum JDK and supported Gradle/Maven versions.
- Java/Jakarta namespaces, Jakarta EE dependencies, and related libraries.
- Auto-configuration activation conditions, modules/starters, bean creation, and test slices.
- Names, paths, types, and defaults of configuration properties.
- Actuator, metrics, tracing, logging, security, and behavior of other starters.

Example Cassandra connection configuration path in Boot 3.x/4.x:

~~~yaml
spring:
  cassandra:
    contact-points: ${CASSANDRA_CONTACT_POINTS}
    port: ${CASSANDRA_PORT:9042}
    local-datacenter: ${CASSANDRA_LOCAL_DC}
    keyspace-name: ${CASSANDRA_KEYSPACE}
    username: ${CASSANDRA_USERNAME}
    password: ${CASSANDRA_PASSWORD}
~~~

In Boot 2.x lines, many properties lived under `spring.data.cassandra.*`. App startup does not prove every old property still applies: **ignored properties** can make the Driver use wrong DCs, timeouts, consistency, or endpoints. Inspect property mappings and runtime values safely without printing secrets.

`spring-boot-properties-migrator` can help **temporarily** when migrating renamed properties; it does not replace behavioral testing and should be removed after migration.

### 6.2. Spring Data Cassandra

Inspect changes in:

- Repository methods, query derivation, `@Query` binding, and mapping between Java property names and CQL column names.
- `@Table`, `@PrimaryKey`, `@PrimaryKeyClass`, `@PrimaryKeyColumn`, clustering order, and composite partition keys.
- `CassandraTemplate`/`CqlTemplate`, `SessionFactory`, converters, and customization hooks.
- Exception translation into Spring's `DataAccessException` hierarchy.
- Reactive behavior (`Mono`/`Flux`), thread scheduling, and exception delivery.
- Deprecated or removed constructors/methods; metadata or schema-action changes.

**Never assume** a mapping that compiles still reads identical values. When `Instant`/`LocalDate`/`UUID` or UDT converters change, test against **data written by the old version** as well as newly written data.

### 6.3. Java Driver 3.x and 4.x

Very old applications may still import:

~~~java
// Driver 3.x — legacy API, used to identify code needing migration.
import com.datastax.driver.core.Session;
import com.datastax.driver.core.Cluster;
~~~

In Java Driver 4.x, work with `CqlSession`:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.Row;

void inspect(CqlSession session) {
    Row row = session.execute(
            "SELECT release_version FROM system.local").one();
    if (row != null) {
        System.out.println("CQL session is ready");
    }
}
~~~

**Never** mix `com.datastax.driver.core.*` and `com.datastax.oss.driver.api.core.*` imports in modern Cassandra access code. Moving Driver 3 -> 4 is a major API shift: configuration, sessions, async/paging, retries, codecs, and mappers all changed. Follow the [Java Driver Upgrade Guide](https://apache.github.io/cassandra-java-driver/4.19.0/upgrade-README/) rather than bumping version numbers and hoping for binary compatibility.

Across Driver 4.x releases, certain error shapes also evolved (e.g., `AllNodesFailedException` vs. individual node failures in specific cases). When upgrading, inspect both **causes and per-node errors**, not only the outer exception class name.

### 6.4. CQL and Schemas Do Not "Auto-Migrate" with the Maven BOM

Bumping the Spring Data version **does not upgrade the Cassandra schema**. Repositories using old partition keys still emit old CQL unless you update them. Schema migration is a separate workflow with its own versioning, DDL, backfills, verification, and rollout gates.

In particular, never enable `CREATE_DROP` or destructive schema-action modes in production deploys. Existing tables, UDTs, indexes, and data must be governed by reviewed DDL plans, typically via migration tooling or DBA workflows.

## 7. Staged Application Upgrade Process

### Step 1 — Lock Down Source and Current State

Record the complete baseline: images, commits, lockfiles/SBOMs, Boot BOM, Driver, JDK, server versions, CQL schema hashes, consistency settings, timeouts, TLS, and feature flags. Read release notes for all intermediate versions when spanning multiple release lines.

### Step 2 — Choose One Target Dependency Set

Example upgrading Boot 3.5.x -> Boot 4.0.x:

~~~text
Baseline: Boot 3.5.x -> Data Cassandra 4.5.x -> Driver managed by Boot
Target:   Boot 4.0.x -> Data Cassandra 5.0.x -> Driver managed by Boot
Server:   Keep existing Cassandra version unchanged during app upgrade phase
JDK:      Pick a version supported by both Boot and the build environment
~~~

Holding the Cassandra server steady during this phase reduces root-cause variables if tests fail. Changing Boot + server + schema all at once makes root-cause analysis far harder.

### Step 3 — Fix Build and API Breakages

Upgrade the Boot plugin/parent/BOM; align libraries outside Boot, fix imports/deprecations, test annotations, properties, converters, custom Driver options, and Spring bean configurations. Inspect the resolved dependency tree afterward.

### Step 4 — Run Contract Tests Against the Current Cassandra Version

Test entity mapping, CQL, repositories/templates, paging, consistency, TLS, and timeout errors. Exercise **legacy data records** alongside records written by the new code to catch serialization shifts.

### Step 5 — Canary and Rolling Deploy

Route a small slice of traffic to the new application against the **un-upgraded** Cassandra server. Monitor p95/p99, error rates, retries, Driver sessions, read/write consistency, business outcomes, and comparison metrics against the old version.

### Step 6 — Complete Cutover and Stabilize

Ramp the canary gradually with stop/rollback triggers tied to SLOs and data reconciliation. Only after stabilizing should you proceed with upgrading Cassandra servers or executing schema migrations as separate sub-projects.

~~~mermaid
flowchart TD
    A["Baseline and version matrix"] --> B["Upgrade BOM + fix APIs/config"]
    B --> C["Build + contract tests on old Cassandra"]
    C --> D{"Tests PASS?"}
    D -->|"No"| E["Fix incompatibilities; do not deploy"]
    E --> C
    D -->|"Yes"| F["Canary new application"]
    F --> G{"SLOs and data contract PASS?"}
    G -->|"No"| H["Roll back application, investigate"]
    G -->|"Yes"| I["Rolling deploy application"]
    I --> J["Stabilize + record new baseline"]
~~~

## 8. Upgrading Cassandra Server: A Separate Plan from Application Upgrades

Cassandra server is a distributed system: a **rolling upgrade** upgrades nodes sequentially in the documented order while the cluster continues serving according to topology/replication/consistency. This operation must follow **Apache Cassandra's supported server upgrade path**, never inferred merely from Java Driver connection success.

### 8.1. Pre-Flight Checks Before Upgrading Nodes

Minimum checks:

| Item | What to Verify | Why |
|---|---|---|
| Official upgrade path | Does source -> target support direct/rolling upgrade? | May require stepping through an intermediate release |
| Health/quorum | Live nodes, RF, CL, replication, and topology | Never upgrade nodes when the cluster has already lost replicas near quorum limits |
| Repair and data | Repair status, streaming, pending compactions, disk | Minimizes data-inconsistency risk |
| Backups | **Restore-tested** snapshots/backups, version metadata | Server/node rollback may not be trivial |
| Disk and memory | Headroom for SSTables/compaction/upgrades | Format transitions can increase resource demand |
| Security | TLS, auth, RBAC, keyspace/system tables | Nodes must not hit handshake/permission errors |
| Monitoring | p99, read/write latency, dropped messages, timeouts, pending tasks | Baseline to detect regressions |
| Client matrix | Driver, CQL features, protocol negotiation | Apps must tolerate supported mixed-version states |

Record each node's version and **actual Cassandra state** via cluster admin tooling; backups are not considered safe until a test restore has been verified.

### 8.2. Mixed-Version Clusters and Protocols

During a rolling upgrade, the cluster can contain both **old and new node versions**. When Cassandra documentation supports that state, applications must tolerate temporary differences in how nodes handle requests. Java Driver 4.x supports **native protocol negotiation** across multiple nodes; still, you must verify:

- Is coexistence of old and new versions supported across the upgrade window?
- Are new schemas/types/indexes supported while old nodes remain?
- Does CQL emitted by the app use features available only on the new Cassandra version?
- Does the Driver select the right local DC, auth/TLS, and consistency level?
- How do latency, read/write timeouts, and retries behave as nodes cycle in and out of the cluster?

**Practical rule:** Never enable new CQL/schema features requiring cluster-wide upgrade completion while older nodes remain unable to understand them.

### 8.3. Rolling Upgrade Runbook Framework

The steps below form a **control framework**, not literal operator commands for every Cassandra release line:

1. Confirm official docs for the upgrade path, maintenance window, and fault tolerance.
2. Back up/verify restores; capture baseline; confirm cluster health and capacity headroom.
3. Upgrade one node or a small batch **using a supported strategy**, avoiding taking down enough replicas simultaneously to break quorum.
4. Wait for the node to serve normally and required post-start tasks to finish; verify consistency/latency after the change.
5. Watch metrics from Spring Data apps, Java Driver, and nodes; halt if error/p99 thresholds breach.
6. Advance to the next node only after the prior node passes all checks.
7. Once the full cluster has transitioned, complete any schema/SSTable/operational housekeeping **required by the release notes**, then re-run soak tests.

Some upgrades involve **SSTable formats**. Tools like `nodetool upgradesstables`/`sstableupgrade` serve specific purposes with specific operational prerequisites; never run them out of habit without checking preconditions, resources, cluster state, and target-version docs. See [Cassandra 5.0 — nodetool upgradesstables](https://cassandra.apache.org/doc/latest/cassandra/managing/tools/nodetool/upgradesstables.html).

### 8.4. Server Rollback Can Be Harder Than Application Rollback

An older application image can usually be redeployed **if the schema and data remain compatible**. A Cassandra node that has upgraded, written new data, or converted SSTables/schemas may **not allow a simple binary downgrade**. In some cases you must restore from backups or deploy a new cluster and migrate data. Therefore:

- Enforce **stop/go** gates before upgrading the next node.
- Never assume node rollback is "undo package update."
- Mark **points of no return** (if any) in the plan; past that point favor controlled roll-forward or runbook-driven restore.
- Rehearse restores and measure recovery time before touching production.

## 9. Schema Evolution via Expand -> Migrate -> Contract

An application may upgrade Spring Boot cleanly yet still need table redesigns for new queries. Cassandra discourages forcing every query onto one shared table: partition keys dictate data distribution; changing a partition key usually means **creating a new table and migrating data**.

### 9.1. Additive Change: Adding a Column

Suppose the old table is:

~~~sql
CREATE TABLE orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    status text
);
~~~

The new app needs to store `note`:

~~~sql
ALTER TABLE orders_by_id ADD note text;
~~~

Safe path:

1. **Expand:** add the new column via controlled DDL; legacy code continues operating.
2. **Deploy new code:** entity adds `@Column("note")`; read logic handles `null` on legacy rows.
3. **Backfill if required:** populate values for old records in a throttled, idempotent manner.
4. **Contract:** remove legacy branches only once every client uses the new contract.

In Java, watch nullability for new columns: mapping an unset column to a primitive like `int` behaves differently from nullable `Integer`. Testing the entity reading legacy rows is mandatory.

### 9.2. Changing the Partition Key: Creating a New Table

A table keyed by `order_id` cannot efficiently serve "find orders by customer and month." Another read model:

~~~sql
CREATE TABLE orders_by_customer_month_v2 (
    customer_id uuid,
    order_month text,
    created_at timestamp,
    order_id uuid,
    status text,
    PRIMARY KEY ((customer_id, order_month), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id DESC);
~~~

Do not attempt:

~~~sql
-- Not a valid way to change a partition key:
-- ALTER TABLE orders_by_id ALTER PRIMARY KEY (...);
~~~

Cassandra does not support changing a table's partition key that way. You need a **new table**, matching read/write code, backfill, and result verification. A Spring Data codebase can declare two entities/tables and two repositories, or target tables explicitly via `CassandraTemplate` during transition.

### 9.3. Dual-Write / Backfill Does Not Automatically Provide Global Transactions

~~~mermaid
flowchart TD
    A["Order change command"] --> B["Transitional service version"]
    B --> C["Old table: orders_by_id"]
    B --> D["New table: orders_by_customer_month_v2"]
    E["Checkpointed backfill / CDC"] --> D
    D --> F["Reconcile counts + keys + payloads"]
    C --> F
    F --> G{"Complete and accurate?"}
    G -->|"No"| H["Controlled repair/replay"]
    H --> F
    G -->|"Yes"| I["Switch read path to v2"]
~~~

**Two writes to two partitions/tables do not form a global ACID transaction or guarantee instant read consistency.** When one write succeeds and the other fails, you need idempotent retries, an outbox/event log, CDC, or reconciliation suited to your architecture. Watch out for:

- Mutations carrying different TTLs across old and new tables.
- Deletes/tombstones failing to replay into the new table.
- Concurrent writes from multiple service versions during deployment.
- Write timestamps and update ordering: stale backfill data must not unintentionally overwrite newer updates.
- Retries after timeouts: a timeout does not prove the mutation was unapplied; handle idempotency explicitly.

When reading from the new table, test **clustering order, partition buckets, paging**, data completeness, and consistency on realistic traffic. Drop the old table only with sufficient evidence and after the rollback window expires.

### 9.4. Preserving API Contracts During Schema Upgrades

For instance, an order API payload may need to preserve:

~~~json
{
  "orderId": "00000000-0000-0000-0000-000000000001",
  "status": "PAID",
  "note": null
}
~~~

When legacy records lack `note`, the contract can specify `null` or omit the field, but behavior **must stay consistent** across old and new code during rollout. Never let a schema migration accidentally turn "record does not exist" into "optional field not populated" or vice versa.

## 10. Matrix Testing via Testcontainers and Representative Clusters

### 10.1. Creating Independent Matrix Jobs

A useful CI matrix (illustrative):

| Job | Client App | Cassandra | Goal |
|---|---|---|---|
| Baseline | Old build | Old server | Record baseline behavior before changes |
| Target/current server | New build | Old server | Confirm app can roll out ahead of server |
| Target/target server | New build | Target server | Confirm operation after server upgrade |
| Old app/new schema | Old build | Server with expanded schema | Verify mixed app versions |
| New app/old data | New build | Legacy data + new schema | Verify backward data compatibility |
| Rolling state | New and old builds | Mixed-version cluster **if supported** | Test transitional cluster states |

For basic CRUD validation, a single-node Cassandra Testcontainers instance can verify entities/repositories/`CassandraTemplate`. However, testing **RF=3, `LOCAL_QUORUM`, mixed-version clusters, topology, and p99** requires a multi-node environment matching production; single-node Testcontainers **does not prove** those behaviors.

### 10.2. Spring Connection + CQL Smoke Test Example

The Java snippet below uses Spring Boot test, Java Driver 4.x, and JUnit 5. Run it with Cassandra test settings injected externally (Testcontainers, test environment, or CI). Tests never hard-code credentials or production endpoints:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.Row;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.cassandra.core.CassandraTemplate;

@SpringBootTest
class CassandraUpgradeSmokeTest {
    @Autowired CqlSession session;
    @Autowired CassandraTemplate template;

    @Test
    void cqlSessionCanReadServerMetadata() {
        Row row = session.execute(
                "SELECT release_version, data_center FROM system.local").one();
        assertThat(row).isNotNull();
        assertThat(row.getString("release_version")).isNotBlank();
        assertThat(row.getString("data_center")).isNotBlank();
        assertThat(template).isNotNull();
    }
}
~~~

Checking bean creation and reading `system.local` is only a **smoke test**. It does not verify business CQL, schema mappings, paging/consistency, or performance. Add CRUD round-trips and verify outputs against the **same fixture** across every matrix cell.

### 10.3. Minimum Contract Tests for Spring Data Cassandra

| Group | Scenarios Required | Assertions |
|---|---|---|
| Mapping | Reading legacy rows; inserting/updating new rows; nullable/UDT/date | Exact values, no missing columns, zero codec errors |
| Repository | `findById`, derived/`@Query`, custom repositories | Right records, counts, sort order |
| Template/CQL | `CassandraTemplate`, `CqlTemplate`, prepared CQL | Correct parameter binding and columns/tables |
| Partition key | Single/composite partitions, clustering order | Valid queries, zero unintended full scans |
| Consistency | `LOCAL_ONE`/`LOCAL_QUORUM` as configured | Responses and error contracts on appropriate topology |
| Paging | First and subsequent pages, page size, ordering | Zero dropped/duplicate rows; proper state handling |
| Error handling | Read/write timeouts, unavailable, auth/TLS failures | Root causes preserved, retries gated properly |
| Migration | Old/new code + old/new data + expanded schema | Compatibility during mixed states |
| Performance | p95/p99, throughput, retry counts, GC | Within regression budget |

**Paging state must not be treated as an indefinitely valid token across query, schema, and Driver upgrades.** API contracts must define cursor versioning/expiration or regeneration on incompatible changes. Tests must answer what happens to an in-flight legacy cursor right after deployment.

### 10.4. Comparing Performance Before and After

Under identical workloads and representative data, record:

~~~text
Build/version matrix ID: ...
Cluster topology/RF/CL: ...
Workload mix + hot keys: ...
Read p50 / p95 / p99: ...
Write p50 / p95 / p99: ...
Offered RPS / achieved RPS: ...
Error / timeout / retry rate: ...
Driver in-flight / node pool: ...
Cassandra pending tasks / compaction / GC: ...
Schema hash and test dataset: ...
~~~

Never conclude the new version is "faster" just because successful-request latency dropped while timed-out requests climbed. Measure **error rates, retries, and p99 together**; hold RF/CL, page sizes, partition distribution, network, and dataset constant when comparing.

## 11. Canary Rollouts and Stop Gates

An application and Cassandra upgrade should define **measurable go/no-go criteria**. Illustrative example:

| Stage | Criteria to Proceed | If Criteria Fail |
|---|---|---|
| Build + tests | Compile, unit, integration, and contract tests PASS | Fix dependencies/APIs |
| Canary 5% | No rise in auth/TLS/CQL errors; p99 within budget | Halt rollout and revert image |
| Canary 25% | Data parity, retries, and latency stay stable | Reduce traffic, investigate |
| Full app deploy | Old and new systems read data cleanly | Roll back app if schema remains compatible |
| Start server upgrade | Cluster healthy, backups verified, client matrix PASS | Postpone node upgrade |
| After each node | Replicas/CL healthy, SLOs stable | Pause, follow runbook |
| End schema migration | Backfill/reconciliation hits threshold | Keep dual-read/dual-write; do not drop old table |

Percentages and thresholds here are **workflow templates**, not universal SLOs. Each system must define its own p99 targets, error budgets, soak durations, and rollback authority.

### 11.1. Distinguishing Rollback vs. Roll-Forward

| Scope of Change | Ability to Revert to Old State | Conditions |
|---|---|---|
| Boot/Spring Data/Driver only, no schema change | Usually simpler: redeploy old image | Old Driver stays compatible with server and data |
| Added nullable column | Usually still supports old code | Old code does not break on extra column |
| New table + dual-write | Can route reads back to old table while synced | Old data stays complete and reconciled |
| Dropped/incompatible column change | Hard or impossible via image rollback alone | Requires data/schema recovery plan |
| Cassandra server + SSTable/schema format changes | Depends on upgrade path and data format | Official runbook/restore; never casually downgrade binaries |

Never call "reverting a dependency version" a complete rollback plan if data or schemas have already mutated.

## 12. Common Upgrade Failures

| Symptom | Where to Check First | Remediation |
|---|---|---|
| `NoSuchMethodError` on startup | Spring/Driver JAR conflicts in `runtimeClasspath` | Inspect BOM and `dependencyInsight`/tree |
| `ClassNotFoundException` for `com.datastax.driver.core.*` | Code still uses Driver 3.x API | Migrate to Driver 4 `CqlSession` and corresponding APIs |
| Session fails to connect to nodes | Endpoints, local DC, TLS/auth, protocol | Inspect per-node Driver causes; compare server/Driver configs |
| `InvalidQueryException` post-upgrade | CQL, schema/keyspace, newer features | Check DDL and query shapes; never retry schema errors |
| Entity missing column or type mismatch | Mappings/codecs/UDTs/nullability | Compare old/new rows, converters, annotations |
| Column added to table yet old code fails | Contract not truly backward-compatible | Adjust expand step and reader behavior |
| Paging drops or duplicates rows | Query order, cursor/page state, concurrent mutations | Verify paging contract, clustering, and consistency |
| Sharp p99 spike after Driver upgrade | Retries/default timeouts, pools, protocol, workload, hot keys | Compare Driver and server metrics under identical load |
| `UnavailableException` during node upgrade | RF/CL, downed replicas, capacity shortfall | Halt node upgrade; inspect quorum/topology |
| Reverting to old app still fails | Server/schema changed incompatibly | Follow data/server runbook, not just image rollback |

## 13. End-to-End Example: Upgrading the Application, Then Cassandra

Suppose an order service runs on a Spring Boot 3.5 line and Cassandra 4.1, targeting Boot 4.0 and Cassandra 5.0. This is an **illustrative scenario**, not a universal default path or claim that every patch version upgrades directly:

**Phase A — Upgrade Application, Hold Cassandra Server at 4.1:**

1. Pin current 3.5.x and target 4.0.x BOMs; verify Spring Data/Driver on the dependency tree.
2. Upgrade Boot, fix code/configs, and test entities/repositories/templates/CQL.
3. Run contract tests against Cassandra 4.1, including paging and TLS/auth.
4. Canary, watch p99/timeouts and verify data, then rolling-deploy the application.

**Phase B — Upgrade Cassandra Server Along Supported Path:**

1. Review release notes for 4.1 -> 5.0, node JDK, and mixed-version rules.
2. Run backup/restore drills, check repairs/replicas/CL, and schedule node-by-node upgrades.
3. As each node transitions, monitor Driver, consistency, timeouts, CQL, and node health.
4. Afterward, run contract tests, data checks, and soak benchmarks on Cassandra 5.0.

**Phase C — Roll Out New Schema Features (If Needed):**

1. Add columns or create new read-model tables while keeping old code operational.
2. Run controlled backfill and dual-write, reconciling data.
3. Switch the read path and monitor results/performance.
4. Drop old data paths only after the rollback window ends and criteria pass.

**Separating these three phases** isolates overlapping root causes. If business constraints force combining phases, expand the matrix to test every transitional state that must coexist and identify points of no return.

## 14. Self-Check Scenarios

**Scenario A — Dependency mismatch.** `pom.xml` uses Boot 4.0.x yet pins Spring Data Cassandra 4.5.x and pulls an older Driver "for stability." The project compiles. Can you deploy right away?

**Hint:** No. Inspect the dependency tree and release notes; verify binary/API compatibility across Spring Framework, Spring Data, and Driver, then run the contract matrix. Prefer Boot BOM-managed versions unless a verified override is documented.

**Scenario B — Protocol negotiation.** The new Driver initializes `CqlSession` cleanly against Cassandra 5.0. Are all Cassandra 5.0 features now compatible with Spring Data?

**Hint:** No. A handshake proves only basic transport communication. Verify CQL types/features, codecs, schemas, mappings, and realistic workloads.

**Scenario C — Rollback after DDL.** The new app stopped writing the old table, dropped it, and moved to a new partition key. The canary fails. Can you simply redeploy the old image?

**Hint:** Not safely. The old image needs the old table and consistent data. Maintain a restore/replay plan or preserve the old table through expand-migrate before contracting.

**Scenario D — Server rolling upgrade.** An RF=3 cluster uses `LOCAL_QUORUM` writes; two replicas for a partition set become unavailable simultaneously. Should you keep upgrading other nodes because the Driver still reaches some nodes?

**Hint:** No. Quorum and availability must be evaluated per partition's actual replicas. Halt and restore cluster health before continuing.

**Scenario E — Paging.** A client holds a paging state created by an old query and submits it after code/schema/queries change. Can you safely reuse it?

**Hint:** No. Paging states depend on query context and Driver/Cassandra internals; APIs need cursor contracts, versioning/expiration, and compatibility tests.

**Scenario F — "Faster" yet more errors.** After upgrading, successful-request p99 drops 20%, while timeouts climb from 0.1% to 3%. Should you accept it?

**Hint:** Never evaluate only successful-request p99. Check SLOs/error budgets, achieved throughput, retries, and Driver/node metrics; confirm whether timed-out requests were excluded from latency histograms.

## 15. Matrix-Based Upgrade Checklist

- [ ] Inventoried versions: Boot, Spring Framework/Data, Driver, JDK, Cassandra nodes, and schema.
- [ ] Pulled dependency mappings from the **exact BOM version**, never guessed from major names.
- [ ] Verified Driver 4.x artifact groupId/namespaces with zero lingering 3.x dependencies.
- [ ] Built matrix of client x Cassandra server x JDK x actual CQL features used.
- [ ] Read release notes/migration guides for every hop, including intermediate versions.
- [ ] Verified contact points, local DC, keyspace, auth/TLS, timeouts, and retries post-upgrade.
- [ ] Covered entity mappings, partition/clustering keys, converters, repositories, and templates with contract tests.
- [ ] Tested old and new data, paging states, consistency, and reactive behavior (if used).
- [ ] Ran canary/mixed-application tests, reconciled data, and set go/no-go gates.
- [ ] Prepared Cassandra upgrade with backup/restore drills, RF/CL health checks, and an official runbook.
- [ ] Applied expand -> migrate -> contract for schemas; never dropped tables/columns before the rollback window closed.
- [ ] Measured performance regressions across p95/p99, errors, retries, throughput, and node metrics under representative load.
- [ ] Defined rollback/roll-forward points of no return and clear owners.
- [ ] Recorded results per matrix cell alongside versions, datasets, commits, and timestamps.

## 16. Summary

Upgrading **Spring Boot, Spring Data Cassandra, Java Driver, and Apache Cassandra** is a **multi-layer compatibility problem**. The Boot BOM aligns Spring and Driver dependencies; the Driver native protocol governs transport with Cassandra; and entity mappings, partition keys, CQL, consistency, and paging determine whether your app keeps returning accurate data.

**Lock down a concrete version set, verify the dependency tree, test the client x server matrix, upgrade applications ahead of the cluster when appropriate, and split schema migrations into reconciled steps.** A complete plan also requires canaries, p99/timeout/retry observability, restore-tested backups, and rollback matched to data mutation scope.

## References

- [Spring Boot 3.5 — Managed Dependency Coordinates](https://docs.spring.io/spring-boot/3.5/appendix/dependency-versions/coordinates.html)
- [Spring Boot 4.0 — Managed Dependency Coordinates](https://docs.spring.io/spring-boot/4.0/appendix/dependency-versions/coordinates.html)
- [Spring Boot — Managed Dependency Coordinates](https://docs.spring.io/spring-boot/appendix/dependency-versions/coordinates.html)
- [Spring Boot — Upgrading](https://docs.spring.io/spring-boot/4.0/upgrading.html)
- [Spring Data Cassandra — Dependencies and BOM](https://docs.spring.io/spring-data/cassandra/reference/data-commons/3.5/dependencies.html)
- [Spring Data Cassandra — Migration Guides](https://docs.spring.io/spring-data/cassandra/reference/migration-guides.html)
- [Apache Cassandra Java Driver — Native Protocol](https://apache.github.io/cassandra-java-driver/4.19.0/core/native_protocol/)
- [Apache Cassandra Java Driver — Upgrade Guide](https://apache.github.io/cassandra-java-driver/4.19.0/upgrade-README/)
- [Apache Cassandra — Downloads and Release Branches](https://cassandra.apache.org/_/download.html)
- [Apache Cassandra — New Features in 5.0](https://cassandra.apache.org/doc/stable/cassandra/new/)
- [Apache Cassandra — Operating Cassandra](https://cassandra.apache.org/doc/stable/cassandra/managing/operating/index.html)
- [Apache Cassandra — upgradesstables](https://cassandra.apache.org/doc/latest/cassandra/managing/tools/nodetool/upgradesstables.html)

# Managing Library Versions and Server Compatibility

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications access multiple NoSQL storage engines: MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph). Choosing the right driver is only the first step. During deployment and upgrades, development teams must manage **library versions, JDKs, frameworks, network protocols, server versions, and used features** as a single cohesive set.

An application may **compile cleanly** yet fail the moment it opens a connection; or connect successfully yet fail to run a newer command against an older server. Worse, a client might read and write normally in simple tests yet fail during cluster failover, under TLS, on timeouts, or when a transactional feature requires specific server support.

The goal of this lesson is to build compatibility matrices, keep dependencies consistent, design verifiable upgrade workflows, and spot compatibility issues before they affect production data.

## 1. Compatibility Is More Than Version Numbers

A Java–NoSQL integration spans multiple layers:

~~~text
Java application and business code
          |
          v
JDK / JVM / TLS configuration / operating system
          |
          v
Spring Boot / Spring Data (if used)
          |
          v
Driver and accompanying dependencies
          |
          v
Network protocol, authentication, TLS, discovery/routing
          |
          v
MongoDB / Redis / Cassandra / Neo4j server
          |
          v
Actual features: queries, transactions, indexes, failover, consistency
~~~

A version combination must be evaluated across **five dimensions**:

| Compatibility dimension | Question to answer | Example failure |
| --- | --- | --- |
| **Java code and bytecode** | Does the driver run on the deployed JDK, and does the framework support the driver's API? | `UnsupportedClassVersionError` or `NoSuchMethodError` |
| **Classpath dependencies** | Is there a consistent version set across driver modules, Netty, codecs, logging, and Spring Data? | `NoClassDefFoundError` at runtime despite a successful build |
| **Protocol and connectivity** | Can client and server negotiate protocol version, TLS, auth, and topology? | Handshake failure, routing to wrong node, certificate error |
| **Features** | Does the specific server support the commands, transactions, data types, indexes, and consistency levels used? | Connects successfully, but commands are rejected or have different semantics |
| **Operations and upgrades** | When a cluster mixes old and new nodes, does the driver work throughout a rolling upgrade? | Failures appearing only during primary election or node replacement |

**Connection compatibility** differs from **full feature compatibility**. A compatibility matrix may classify combinations as “fully supported,” “connects but lacks newer features,” “untested,” or “unsupported.” You cannot infer from a passing `PING`/`RETURN 1` that multi-record transactions, vector search, or failover are also guaranteed.

### 1.1. Documenting a Concrete Environment

Never simply write “uses latest MongoDB.” Maintain a reproducible **compatibility inventory**:

~~~yaml
# Example technical profile, not direct driver configuration.
service: order-service
runtime:
  java: "21"
  framework: "Spring Boot - version locked in build"
datastores:
  mongodb:
    driver: "actual version in runtimeClasspath"
    server: "lowest and highest version in cluster"
    deployment: "replica set"
    features: ["retryable writes", "transactions"]
  redis:
    client: "Lettuce - actual version"
    server: "deployed version"
    topology: "Redis Cluster"
    protocol: "verified RESP2 or RESP3"
  cassandra:
    driver: "Java Driver - actual version"
    server: "lowest and highest version in cluster"
    topology: "multi-node, explicit local DC"
    features: ["prepared statements", "LWT"]
  neo4j:
    driver: "Java Driver - actual version"
    server: "deployed version"
    protocol: "Bolt negotiated by driver/server"
    features: ["managed transactions"]
verification:
  official_matrix_checked_on: "verification date"
  integration_test_run: "CI build ID and execution date"
  owner: "team responsible for updates"
~~~

This is a **management template**; descriptive values should be replaced by the project's actual versions, topologies, and features. For clusters undergoing rolling upgrades, record **every node version reachable by clients**, not only the target version at the end of the rollout.

## 2. Compatibility Characteristics of Each NoSQL System

Each system uses its own protocol, feature model, and deployment architecture. Therefore, no universal rule like “driver version N always works with server N or N+1” exists.

### 2.1. MongoDB: Java Driver, Wire Protocol, and Server Features

For Java applications not using Spring Data, a common choice is the **MongoDB Java Sync Driver** (artifact `org.mongodb:mongodb-driver-sync`). Reactive applications use the corresponding reactive driver line; Spring Data MongoDB wraps the driver and maintains **its own support matrix**.

When checking versions, verify:

- **Driver ↔ MongoDB Server:** official docs publish matrices marking full support, partial support, unsupported, or untested combinations. For MongoDB Server 9.0, current documentation lists Java Driver 5.12 and above as fully supported; this is a **point-in-time example**, not an eternal rule for future upgrades.
- **Driver ↔ JDK:** Java drivers have their own runtime requirements; verify minimum JDK levels and compatibility with JDK features/virtual threads if used.
- **Deployment:** standalone, replica set, and sharded clusters do not offer identical support for transactions, retries, and failover mechanisms.
- **Feature gating:** sessions, transactions, stable APIs, index types, or aggregation syntax must be confirmed against the **server version and configuration**.

For instance, a passing `collection.insertOne(...)` does not prove multi-collection transactions work; you must test the exact topology, sessions, read concern, write concern, and primary step-down scenarios. When using Spring Data MongoDB, overriding the driver JAR directly can break compatibility between Spring Data and the driver classes it calls.

Reference: [MongoDB Client Library Compatibility Tables](https://www.mongodb.com/docs/drivers/compatibility/?driver-language=java&java-driver-framework=java-sync) and [MongoDB Java Sync Driver Upgrade Guide](https://www.mongodb.com/docs/drivers/java/sync/current/reference/upgrade/).

### 2.2. Redis: Clients, RESP2/RESP3, and Topology

Two common Java libraries are **Lettuce** (`io.lettuce:lettuce-core`) and **Jedis** (`redis.clients:jedis`). Lettuce supports synchronous, asynchronous, and reactive styles; Jedis provides a synchronous API. Choose one client suited to your usage model instead of pulling both onto the classpath unnecessarily.

Points to cross-check:

- **Protocol:** Redis uses RESP; changing client versions can change RESP2/RESP3 selection or decoding behavior. Check whether the Redis server or managed service supports the requested mode. RESP3 capabilities of **Redis Open Source** and **Redis Software** product editions must be checked against their respective docs; never apply one product's matrix to another.
- **Commands and modules:** protocol support does not imply every command, search module, JSON capability, or new data type exists on the server.
- **Topology:** standalone, Sentinel, and Redis Cluster require different connection, discovery, and failover handling. Cluster clients must handle slot migrations, `MOVED`/`ASK` redirects, and multi-key command constraints.
- **Security:** TLS, ACLs, certificates, and user/password rules can govern connectivity even when client/server versions are marked compatible.

For example, when upgrading Lettuce and changing RESP modes, verify return types, pipelining, Pub/Sub, and module commands in use. If you need to stay on RESP2 during a transition, **configure the protocol explicitly via the API provided by your Lettuce version** and verify against the target server rather than relying on defaults that may change across releases.

Reference: [Redis Lettuce Guide](https://redis.io/docs/latest/develop/clients/lettuce/), [Redis Jedis Guide](https://redis.io/docs/latest/clients/jedis/), and [Redis Software RESP Compatibility](https://redis.io/docs/latest/operate/rs/references/compatibility/resp/).

### 2.3. Cassandra: Native Protocol and Major Driver API Changes

Java applications access Cassandra via the Java Driver and CQL. The 4.x driver line uses types like `CqlSession`, `PreparedStatement`, and `BoundStatement` in package `com.datastax.oss.driver.api.core`. **Driver 4 is not binary-compatible with driver 3**: changing only the dependency version can break imports, API calls, mappers, or helper code compiled against the older driver.

Items to verify:

- **Driver version ↔ Cassandra server/native protocol:** driver and server negotiate a supported protocol version; that does not mean every feature in a newer Cassandra release works through an older driver.
- **Java runtime:** specific driver lines and patch releases specify their own supported JDK levels; consult docs for the chosen release.
- **Local datacenter and topology:** the driver must know topology, discovery, and local DC; changing nodes/clusters, contact points, and routing policies can affect latency and connectivity.
- **CQL, data types, and features:** LWT, collections, UDTs, vectors, or schema changes require direct testing when servers upgrade.
- **Dependent modules:** core driver, query builder, and mapper runtime/processor (if used) must stay aligned on matching versions.

Current Java Driver documentation is maintained by Apache, while historical DataStax docs remain useful when upgrading from older lines. Distinguish **the actual artifact selected** from maintainer names or doc URLs; never assume package names changed solely because governance moved.

Reference: [Apache Cassandra Java Driver](https://apache.github.io/cassandra-java-driver/) and [Java Driver Upgrade Guide](https://apache.github.io/cassandra-java-driver/4.18.0/upgrade-README/).

### 2.4. Neo4j: Java Driver, Bolt, Cypher, and JDK Requirements

Neo4j Java Driver (`org.neo4j.driver:neo4j-java-driver`) connects over the **Bolt** protocol. When upgrading, check **both the negotiated Bolt version and server Cypher syntax/features**. Using a newer driver does not automatically rewrite legacy Cypher queries.

According to current installation documentation, **the 6.x driver line requires Java 17 or newer** and is compatible with Neo4j Server 4.4.x, 5.x, 2025.x, and 2026.x. This illustrates how a newer driver can connect to both older and newer servers while the application still must meet the minimum JDK requirement.

In clustered architectures, pick `neo4j://` or `neo4j+s://` URIs to enable routing; `bolt://` typically denotes a direct connection. The `+s` and `+ssc` variants differ in certificate verification requirements; **never use untrusted-certificate modes to mask TLS issues in production**.

Neo4j's upgrade guide recommends upgrading the driver before the server when the compatibility matrix permits, since rolling back an application version is usually easier than rolling back server data/schemas. Even then, test the exact Cypher queries, transactions, bookmarks, and routing used by the application.

Reference: [Neo4j Java Driver Installation](https://neo4j.com/docs/java-manual/current/install/), [Neo4j Driver Upgrade](https://neo4j.com/docs/java-manual/current/upgrade/), and [Bolt Compatibility](https://neo4j.com/docs/bolt/current/bolt-compatibility/).

## 3. Managing Java Dependencies to Prevent Version Skew

Java drivers do not exist in isolation: they pull in networking, serialization, logging, metrics, and HTTP libraries. Applications using multiple NoSQL technologies are even more prone to **dependency convergence** issues or **classpath conflicts**.

### 3.1. Pick One Primary Version Authority

When using Spring Boot, the standard practice is letting **Spring Boot dependency management / BOM** manage versions tested together with Spring Data. Example inside a Spring Boot project whose parent or BOM is configured elsewhere:

~~~xml
<!-- pom.xml excerpt; Spring Boot parent/BOM configured elsewhere. -->
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-mongodb</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-redis</artifactId>
    </dependency>
</dependencies>
~~~

Declare starters only for **stores actually used**. The snippet above shows relying on the BOM; it is not a rule that every microservice must connect to both MongoDB and Redis. Depending on the Spring Boot version, starter/module names or managed scopes can differ; always check docs for the **locked Boot release**.

If using drivers directly, declare corresponding Maven coordinates:

| System | Common artifact | What to watch |
| --- | --- | --- |
| MongoDB Java Sync | `org.mongodb:mongodb-driver-sync` | Companion BSON and driver-core modules must align on the same compatible line. |
| Redis Lettuce | `io.lettuce:lettuce-core` | Check Netty, protocol support, and Spring Data Redis if present. |
| Redis Jedis | `redis.clients:jedis` | Check major-version APIs, pooling approach, and Cluster/Sentinel support. |
| Cassandra Java Driver | `com.datastax.oss:java-driver-core` (4.x commonly used) | Align query builder/mapper to the same line; check coordinates published by chosen release. |
| Neo4j Java Driver | `org.neo4j.driver:neo4j-java-driver` | Check minimum JDK and Bolt/server matrix. |

**Do not arbitrarily drop in the latest driver alongside Spring Data** if the current Spring Data version was built and tested against a different driver API. An override may still compile while throwing `NoSuchMethodError`, `AbstractMethodError`, or serialization failures at runtime.

### 3.2. Inspect the Dependency Tree Instead of Just Reading `pom.xml`

With Maven:

~~~sh
# List effective resolved dependencies as a graph.
mvn dependency:tree

# Focus only on relevant libraries.
mvn dependency:tree -Dincludes=org.mongodb:*,io.lettuce:*,redis.clients:*,com.datastax.oss:*,org.neo4j.driver:*

# Inspect effective POM to view actual version management.
mvn help:effective-pom
~~~

With Gradle:

~~~sh
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --configuration runtimeClasspath --dependency mongodb-driver-sync
./gradlew dependencyInsight --configuration runtimeClasspath --dependency lettuce-core
./gradlew dependencyInsight --configuration runtimeClasspath --dependency neo4j-java-driver
~~~

On Windows, use `gradlew.bat` accordingly. When running Maven in PowerShell, if arguments contain characters interpreted by the shell, wrap the entire `-Dincludes=...` argument in appropriate quotes.

Pay special attention to distinguishing **compileClasspath** from **runtimeClasspath**: versions used at compile time may differ from those packaged into the JAR/container due to resolution rules, profiles, or build plugins. For Spring Boot executable JARs, inspect the final packaged dependency set.

### 3.3. Version Locking Principles

- Lock versions via parent/BOM, dependency constraints, or version catalogs committed alongside source; avoid `LATEST`, `RELEASE`, or dynamic version ranges in production builds.
- If forced to override a dependency for a CVE, document the rationale, evaluate compatibility across consuming modules, and rerun integration tests. Never assume a “newer patch” is always ABI-compatible.
- Track SBOMs, vulnerability scans, EOL dates, and release notes for both drivers and servers. A setup that connects cleanly today still poses maintenance risk if EOL.
- Align JDK versions across local dev, CI, and container runtimes. Use toolchains to control compile targets and run tests on the **exact production JVM version**.
- Do not blindly upgrade all drivers whenever a server updates if the application has no need; every upgrade needs a clear goal and compatibility evidence.

## 4. Building a Test Matrix Instead of Trusting Support Tables Alone

Official matrices are an important starting check, yet **real systems** also involve proxies, network policies, TLS, auth setups, schemas, indexes, and business code. Every driver/server change must be verified against the exact features the application invokes.

Suppose you want to move from `D0 + S0` (current driver, current server) to `D1 + S1`:

| Combination | Test objective | Pre-test check |
| --- | --- | --- |
| **D0 + S0** | Baseline for comparing performance and functionality | Already in production, still needs baseline metrics |
| **D1 + S0** | Verify whether the driver can be upgraded first | Valid only if vendor docs and JDK/framework allow |
| **D0 + S1** | If server rolls out first, does the old client keep working? | Check matrix; may lose features or fail to connect |
| **D1 + S1** | Target end state | Must pass feature, failure, and performance tests |
| **D1 + mixed S0/S1** | Rolling upgrade state where old and new nodes coexist | Applies only if the server supports that mixed upgrade topology |

Never assume any two server versions can **join the same cluster** during an upgrade. Rolling upgrade plans must follow **specific server upgrade documentation**, since downgrades, on-disk format changes, and compatibility modes carry strict limits.

### 4.1. A Minimal Valuable Test Suite

| Test group | Condition to prove |
| --- | --- |
| **Startup and connectivity** | Runs on target JDK, dependencies resolve cleanly, handshake/TLS/auth succeed |
| **Basic read/write** | Write a record via standard API and read back exact data types |
| **Critical features** | MongoDB: indexes/sessions/transactions; Redis: commands, RESP, Cluster; Cassandra: prepared statements/LWT; Neo4j: Cypher/transactions |
| **Topology and failover** | Primary step-down, Sentinel/Cluster failover, Cassandra node down, Neo4j routing under supported topology |
| **Timeouts and retries** | Account for operations that may have committed on client timeout; retries cause no duplicate writes or wrong balances |
| **Load** | Compare p95/p99 latency, connection pools, CPU/RAM, retry rates, and throughput |
| **Migrate/rollback** | Can you revert to the prior app version; is new data compatible with old clients/schemas? |

Testcontainers or containerized environments are convenient for running integration tests against **a pinned server version**. Yet a single container does not replace testing replica sets, Redis Cluster, multi-node Cassandra, or Neo4j clusters when functionality relies on topology.

### 4.2. An Illustrative Smoke Test with Neo4j Java Driver

~~~java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Values;

// Use URI, username, and password loaded from external secrets/config.
try (var driver = GraphDatabase.driver(uri, AuthTokens.basic(username, password))) {
    driver.verifyConnectivity();  // Current connectivity and authentication path.

    try (var session = driver.session()) {
        long actual = session.executeRead(tx ->
            tx.run("RETURN $number AS result", Values.parameters("number", 42))
              .single()
              .get("result")
              .asLong()
        );
        if (actual != 42L) {
            throw new IllegalStateException("Unexpected query result");
        }
    }
}
~~~

This is a **smoke test**, proving the Java client in a specific runtime can connect and execute a minimal query. It does not prove schemas, multi-node transactions, causal consistency, load behavior, or failover handling. In CI, supplement it with business tests using isolated data and proper cleanup.

Corresponding checks for other engines:

~~~text
MongoDB:  ping/hello + insert/read + transaction if deployment supports it
Redis:    PING + SET/GET + real commands, verify RESP and cluster routing
Cassandra:SELECT release_version FROM system.local; +
          prepared INSERT/SELECT, LWT conditions if used by application
Neo4j:    verifyConnectivity + Cypher read/write + transactions/routing
~~~

Some managed services restrict diagnostic commands or server-info queries; in those cases, fetch versions from authorized control-plane metadata. Never log usernames, passwords, or connection strings containing secrets in test logs.

## 5. Safe Driver and Server Upgrade Workflow

An upgrade should have an **owner**, a clear change target, and the ability to halt or revert to a verified application state. Reference workflow:

1. **Snapshot current state:** record JDK, framework, driver, dependency tree, server versions across every node, topology, and active features.
2. **Select target state:** review compatibility matrices, release notes, breaking changes, minimum JDK, EOL dates, and required intermediate server hops.
3. **Plan transition path:** if the matrix allows, prefer testing and upgrading the driver while servers stay fixed; then schedule server upgrades per vendor instructions. For some products, a different sequence or bridge step may be mandatory.
4. **Verify in CI/staging:** run the defined matrix, especially TLS/auth, schemas, failover, transactions, and representative workloads.
5. **Canary application rollout:** deploy to a small slice of instances, watch errors and latency, and expand rollout only when metrics stay within thresholds.
6. **Upgrade servers per runbook:** during rolling upgrades, monitor node membership, replication, mixed-version behavior, backup/restore readiness, and cluster health.
7. **Post-change verification:** compare business outcomes, query durations, connection errors, retries, timeouts, and data metrics; update compatibility records and rollback runbooks.

### 5.1. Rolling Back the Application Differs from Rolling Back the Server

Rolling back a JAR or application container can be relatively easy if **the older client still understands the schema, data types, commands, and connection settings**. If the new release wrote data in a format the old version cannot read, reverting code alone will not restore compatibility.

Database rollbacks are usually far harder: a newer server may alter on-disk formats, metadata, indexes, or cluster state. Always keep **restore-tested backups**, a plan to pause writes or apply compatible migrations, and an explicit decision on the *point of no return*.

While old and new application versions coexist, data needs a **two-way compatibility contract** across the transition window: for example, add optional fields first so older readers safely ignore new fields if valid, and enable features relying on those fields only after all readers have upgraded. Never use a feature flag to mask an unreadable data change.

## 6. Classifying Compatibility Failures in Java Systems

Symptoms help narrow down which layer to investigate:

| Symptom | Common cause | First investigation step |
| --- | --- | --- |
| `UnsupportedClassVersionError` at startup | JAR compiled for newer Java than JVM runtime | Check container `java -version` and driver JDK requirements |
| `NoSuchMethodError` / `AbstractMethodError` | Incompatible binary versions mixed among framework, driver, or dependencies | Inspect effective dependency tree and actual JARs on runtime classpath |
| `NoClassDefFoundError` | Missing JAR, wrong profile, excluded dependency, or bad shading | Compare final packaged artifact against compile/runtime classpaths |
| Handshake / protocol negotiation fail | No common protocol between client and server, or proxy interference | Check matrix, protocol settings, server logs, and endpoint configuration |
| `SSLHandshakeException` | Incompatible certificate, CA, hostname, JDK, TLS, or cipher | Check truststore, certificate chain, SNI, and JDK settings |
| Authentication/authorization failure | Changed ACL/role/auth mechanism; wrong secret or insufficient privileges | Verify app credentials, user roles, and server auth mechanism |
| Newer command reports unsupported | Server/edition/module lacks the feature called by driver | Check feature matrix by release and service plan |
| Errors only after failover | Broken topology discovery, routing, retry, or connection pooling | Run deliberate failover tests, watch connections and client logs |
| Rising timeouts and retries after upgrade | Changed client defaults, pooling, protocol, query plan, or server load | Compare before/after configs and per-operation p95/p99 |

Some issues look like compatibility bugs when they are actually **environmental**: DNS, firewalls, credentials, or expired certificates. Never rush to downgrade a driver before isolating the cause. Conversely, ignoring linkage exceptions and raising timeouts will never fix mismatched JARs.

### 6.1. Required Diagnostic Information

Record safely in logs/metrics: application version, driver version, JDK, target server/cluster (when permitted), sanitized endpoints, operation, exception class, retry count, timeouts, pool saturation, and latency. Avoid logging connection strings with user/password, tokens, TLS private keys, or full business payloads.

When a cluster spans nodes on different versions, inspect **the exact node version that served the error**, not just any node. With MongoDB sharding/replica sets, Redis Cluster/Sentinel, Cassandra replicas, and Neo4j routing, failures can occur on a single specific connection path.

## 7. Practice Scenario: Preparing an Upgrade for a Multi-NoSQL Application

A system consists of three Java microservices:

- **Order Service** uses Spring Data MongoDB for orders, with multi-document transactions on specific operations.
- **Cart Service** uses Lettuce with Redis Cluster for carts and TTLs, plus Lua scripts to keep groups of operations atomic.
- **Recommendation Service** reads events from Cassandra and queries relationships in Neo4j using prepared statements and Cypher.

Operations wants to upgrade JDK, Spring Boot, drivers, and servers in the same quarter. Upgrading everything at once makes failures hard to isolate and rollbacks complex. Break changes into **verifiable change tracks**:

| Change | Mandatory verification | Risk if skipped |
| --- | --- | --- |
| Upgrade JDK runtime | Spring Boot/driver JDK support; TLS; tests on real JVM | Builds fine but fails class loading or handshakes at runtime |
| Upgrade Spring Boot | Spring Data, transitively managed drivers, dependency conflicts | Framework adapters call incompatible driver APIs |
| Upgrade MongoDB driver | Server matrix; sessions/transactions/retries; BSON codecs | Connects, yet transactions or mappers fail |
| Upgrade Lettuce/Jedis | RESP, Cluster/Sentinel, Lua, pooling and timeout defaults | Wrong slot routing, decoding differences, unsupported commands |
| Upgrade Cassandra Java Driver | Major API, native protocol, codecs, local DC, LWT | Compilation errors, disconnects, or wrong result handling |
| Upgrade Neo4j Java Driver | Minimum JDK, Bolt, routing, Cypher, bookmarks | Cannot connect or queries execute improperly |
| Upgrade each server | Mixed-version support, backups, schemas, features, rollback path | Cannot revert data/cluster state after upgrade |

**Example change sequence:** lock JDK and baseline dependencies → run integration tests for each new driver against current servers → canary application releases → upgrade servers per dedicated runbooks → re-verify read/write paths and failover. This is a template sequence; if a product's matrix forbids an intermediate combination, adjust the order or use a vendor-supported bridge step.

When evaluating results, do not count only “0 exceptions.” A version bump can trigger a **performance regression** from altered default connection pools, serialization, codecs, queries, or retries. Compare identical workloads, configs, and topologies before and after, focusing on high-percentile latency, throughput, active connections, and retry counts.

## 8. Self-Check Exercises

**Scenario A — application fails to start:** after upgrading Neo4j Java Driver to 6.x, the application runs on Java 11 and throws a class version error. Look up the vendor's published minimum JDK, compare it with CI and container runtime JDKs, and propose a JVM upgrade path or choose a driver line still supported for the current environment.

**Scenario B — Redis connects but returns unexpected results:** after swapping Lettuce and Redis server, simple commands succeed while a group of module commands fail. Check RESP2/RESP3, server version, module versions, and client-decoded data types. Propose a test reproducing the issue in staging.

**Scenario C — fails only on primary switch:** a MongoDB application reads/writes normally at steady state, yet retries spike sharply after failover. Verify the driver/server matrix, replica set topology, timeouts/pooling, read/write concern, and write idempotency. Propose a failover test measuring error rates, duplicate data, and recovery.

**Scenario D — builds cleanly but fails at runtime:** Spring Boot receives a minor upgrade while one service's POM forces Cassandra driver core to a different version from its mapper. Use the dependency tree to find the version picked at runtime, read release notes, and align on a single consistent supported version set. Then rerun CQL, codec, and prepared statement tests.

These exercises have no single version-number answer. Always start from **the official matrix for the exact releases, the actual dependency graph, and test evidence on realistic topologies**.

## 9. Practices to Embed in the Development Workflow

A Java team operating across multiple NoSQL stores should maintain enforceable practices:

1. **Every service keeps a version inventory** listing JDK, framework, drivers, servers, topology, and core features.
2. **Every dependency has a clear management source**, preferring BOMs/constraints and tool lockfiles; every override documents its rationale.
3. **Every upgrade has a support matrix check and integration tests**, covering mixed-version servers or failover if required by the deployment.
4. **Current versions are reviewed periodically** against security advisories, EOL schedules, release notes, and operability rather than waiting for production outages.
5. **Every rollout defines abort thresholds and rollback plans**, addressing application rollback and server/data rollback separately.

Picking a driver version is not a one-line edit in `pom.xml` or `build.gradle`. It is a decision about the **compatibility contract linking Java code, the classpath, wire protocols, and servers**. When that contract is explicit and tested under realistic scenarios, applications can upgrade MongoDB, Redis, Cassandra, and Neo4j safely while keeping data-access paths stable.

### Official References for Deployment Cross-Checking

- [MongoDB Java Driver — Compatibility](https://www.mongodb.com/docs/drivers/compatibility/?driver-language=java&java-driver-framework=java-sync)
- [MongoDB Java Driver — Upgrade](https://www.mongodb.com/docs/drivers/java/sync/current/reference/upgrade/)
- [Redis — Lettuce Client](https://redis.io/docs/latest/develop/clients/lettuce/) and [Jedis Client](https://redis.io/docs/latest/clients/jedis/)
- [Apache Cassandra Java Driver — Documentation](https://apache.github.io/cassandra-java-driver/)
- [Neo4j Java Driver — Install](https://neo4j.com/docs/java-manual/current/install/) and [Upgrade](https://neo4j.com/docs/java-manual/current/upgrade/)
- [Spring Boot — Working with NoSQL Technologies](https://docs.spring.io/spring-boot/reference/data/nosql.html) and [Managed Dependency Coordinates](https://docs.spring.io/spring-boot/appendix/dependency-versions/coordinates.html)

Compatibility pages evolve with releases. When consulting these tables for production systems, record the **verification date, exact versions, and test results** for your chosen combination.

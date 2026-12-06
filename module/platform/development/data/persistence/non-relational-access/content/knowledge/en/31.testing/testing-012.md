# Checking the Compatibility Matrix Across Client, Library, and Server Versions

## 1. Why Is Compatibility Testing Part of NoSQL Testing?

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications access NoSQL across four main models: document with MongoDB, key-value with Redis, wide-column with Cassandra, and graph with Neo4j. A single query traverses multiple layers: business code, frameworks, Java drivers, transitive libraries, network protocols, authentication mechanisms, and servers or clusters. Each layer follows its own upgrade lifecycle.

An application can compile cleanly yet fail in situations such as:

- A newer driver drops support for the running Java Runtime version, or triggers **`NoSuchMethodError`** due to mismatched transitive dependency versions.
- A client opens a TCP connection yet fails during protocol negotiation, authentication, or TLS handshake.
- Simple CRUD commands succeed, yet transactions, query features, or configured read/write consistency options are unavailable.
- Upgraded nodes in a cluster work normally while an un-upgraded node causes intermittent routing errors.
- A version bump raises no exceptions yet alters how UUIDs, timestamps, decimals, or pagination are serialized, corrupting data.
- During failover, a driver automatically retries a non-idempotent operation or mishandles an unknown commit result.

The **Testing** chapter therefore needs a **practical compatibility matrix** tying each version combination to explicit tests and evidence, rather than testing once in a development environment.

After this lesson, learners can:

1. List the version and deployment dimensions affecting Java applications accessing MongoDB, Redis, Cassandra, or Neo4j.
2. Distinguish **official vendor support**, **verified by tests**, and **unknown**, without inferring compatibility from a mere successful connection.
3. Select combinations by risk and automate tests from handshake through data correctness and fault behavior.
4. Organize CI and phased upgrade workflows with acceptance evidence and rollback plans.

## 2. What Dimensions Make Up a Compatibility Matrix?

A real runtime combination typically looks like:

~~~text
Application source + compiled bytecode
   |
   +-- JDK/JRE version, JVM flags, truststore
   +-- Framework / starter / dependency BOM
   +-- Java client or driver version
   +-- Transitive libraries (Netty, Reactor, logging, codecs...)
   |
   +-- Protocol (wire protocol / RESP / CQL native / Bolt)
   +-- TLS + authentication + connection/routing configuration
   |
   +-- Server version + edition + feature settings
   +-- Topology (standalone, replica set, cluster, multi-DC...)
   +-- Rolling-upgrade state and mixed-version nodes
~~~

You cannot evaluate compatibility with a single pair of client/server version numbers while ignoring runtime, configuration, and features. Key dimensions:

| Dimension | What to record | Failure modes that can arise |
| --- | --- | --- |
| Java runtime | JDK/JRE, distribution, architecture, TLS/security provider | Class file version too new, TLS handshake errors, thread/memory differences |
| Frameworks & libraries | Spring Boot/starters, BOM, dependency versions, driver API | Binary linkage errors, overlapping Netty/reactive stack versions |
| Client/driver | Name, major/minor/patch, sync/async/reactive, codecs | API changes, changed defaults, serialization differences |
| Database server | Product, exact version, edition, feature flags | Missing commands, ignored options, altered permission requirements |
| Protocol | Wire protocol and negotiated level | Rejected handshakes, blocked features |
| Security | TLS version, CA/truststore, hostname verification, auth mechanism | Connection/auth failures even when TCP ping succeeds |
| Topology | Single node, replica set, sharded cluster, multi-DC, read replicas | Broken routing, failover issues, altered consistency |
| Data model | Codecs, schemas, indexes/constraints, TTL, timezones, numeric types | Incompatible reads/writes or silent data distortion |
| Environment | CPU/OS/container, DNS/SRV, proxy, NAT, timeouts | Works locally yet fails on Kubernetes/CI |

Record **exact versions** down to patch level wherever possible; even more important are the **actual deployed combination** and the **set of features used by the application**. Version labels in this lesson are illustrative; real compatibility must be checked against official documentation and tested in representative environments.

### Three Distinct Questions

- **Does the vendor declare support?** Consult compatibility matrices, release notes, minimum Java requirements, version policies, feature limits, and support lifecycles.
- **Has the project tested it successfully?** Backed by reproducible CI runs, environments, test cases, data, and results.
- **Is it approved for production?** Requires security, quality, performance, rollout/rollback procedures, and operational readiness.

A combination may pass smoke tests yet lie **outside the vendor's support window**. Conversely, an officially supported combination can still fail in your project's serialization logic or custom configuration.

## 3. How to Represent Matrix Results

Separate **support status** from **test outcomes** instead of collapsing both into one generic `PASS` label.

| Field | Meaning | Example value |
| --- | --- | --- |
| Combo ID | Stable combination identifier | `MONGO-C02` |
| Client runtime | Java and framework versions | `JDK-target`, `Spring-stack-candidate` |
| Driver | Name, exact version, options | Target MongoDB sync driver |
| Server | Version, edition, configuration | Target server, replica set |
| Protocol/security | Auth mechanism, TLS, routing | TLS enabled, auth required |
| Vendor support | Per official source | `SUPPORTED`, `UNSUPPORTED`, `UNKNOWN` |
| Test status | Per project evidence | `PASS`, `FAIL`, `BLOCKED`, `NOT_RUN` |
| Required features | Features the project depends on | CRUD, indexes, transactions, failover |
| Evidence | CI run, report, config hash | Run ID / artifact path |
| Decision | Usage decision | `APPROVED`, `CONDITIONAL`, `REJECTED` |

Example planning matrix with abstract labels:

| Combo | Database | Java | Driver | Server | Topology | Goal |
|---|---|---|---|---|---|---|
| M-BASE | MongoDB | Current JDK | Current driver | Current server | Replica set | Baseline |
| M-UPG-D | MongoDB | Current JDK | Proposed driver | Current server | Replica set | Upgrade driver first |
| M-UPG-S | MongoDB | Current JDK | Proposed driver | Target server | Mixed replica set during rollout | Upgrade server |
| R-BASE | Redis | Current JDK | Current Lettuce/Jedis | Current server | Real Sentinel/Cluster | Baseline |
| R-UPG | Redis | Target JDK | Target driver | Target server | Real topology | Protocol, failover |
| C-UPG | Cassandra | Target JDK | Target CQL driver | Target server | Multi-node / right DC | Protocol, LWT, paging |
| N-UPG | Neo4j | Target JDK | Target Neo4j Java Driver | Target server | Cluster/routing | Bolt, Cypher, transactions |

Replace **current/target** placeholders with concrete versions in real test reports. This table **does not claim every combination is compatible**. A combination becomes `APPROVED` only after vendor verification, testing, and change review.

### Statuses That Must Not Be Confused

- **`UNKNOWN`**: no confirmed source found yet; do not automatically assume `UNSUPPORTED`.
- **`NOT_RUN`**: tests not executed; never equivalent to `PASS`.
- **`BLOCKED`**: environment unavailable, e.g., no TLS cluster available to test.
- **`FAIL`**: must include test case, error, and reproduction steps; do not blame every failure on version incompatibility.
- **`PASS`**: confirms only **the executed test suite** under that exact configuration.

## 4. Select Combinations by Risk Instead of Unnecessary Cartesian Products

With 3 JDK versions, 4 drivers, 5 servers, 2 TLS modes, and 3 topologies, the full cross-product is **3 × 4 × 5 × 2 × 3 = 360** combinations before adding sync/reactive modes or authentication variants. You should not spin up hundreds of heavy environments on every pull request.

A tiered selection strategy:

1. **Baseline:** current production combination. Run regression continuously to distinguish new defects from environmental problems.
2. **Target:** planned upgrade combination covering driver, JDK, server, and target settings.
3. **Rolling-upgrade intersections:** old driver against new server; new driver against old server; mixed-version cluster nodes where supported by the vendor.
4. **Support boundaries:** lowest and highest project-supported versions; releases changing wire protocols, TLS defaults, or serialization.
5. **High-risk combinations:** multi-DC, replicas/shards, auth/TLS changes, transactions, TTL, failover, data format shifts.

**Pairwise testing** can reduce independent configuration combinations. However, tightly coupled interactions like **driver × server × protocol × transaction features** must be tested directly rather than relying on pairwise alone. Skipped combinations must be recorded as `NOT_RUN`/out-of-scope rather than silently assumed compatible.

## 5. Verification Sources and Dependency Inventory

Before writing tests, establish authoritative references:

- Official vendor **compatibility/support matrices**, requirements, and release notes for the exact driver/server.
- Feature documentation detailing introduction, deprecation, and cluster/edition scope.
- Java application dependency graph: Maven dependency tree, Gradle dependencies, BOM, and lockfiles if used.
- Running container/server manifests, per-node status, compatibility flags, and actual JDK.
- Driver configuration: URI, protocol, auth mechanism, TLS, read/write concern or consistency, retries, timeouts, and serialization.

Maven projects can inspect their resolved dependency graph via:

~~~text
./mvnw dependency:tree
~~~

With Gradle:

~~~text
./gradlew dependencies --configuration runtimeClasspath
~~~

Run these commands inside **the application project under inspection**, not in this lesson. When archiving outputs, never include usernames/passwords, URIs with credentials, or config tokens in CI artifacts. Inspect transitive dependencies pulled in for **Netty, Reactor, SLF4J, Jackson, codecs, or native transports**; conflicts can surface only at runtime even after a clean compile.

If a framework manages driver versions via a BOM, overriding a single dependency must be evaluated because it can break the framework's tested range. Before pinning or overriding, verify version-alignment policies and test the entire access path.

## 6. Test Layers for Each Combination

### Layer 0 — Build and Runtime Linkage

Build on the target JDK, run the test suite on the actual runtime JDK, and verify class loading and usage of old/new APIs. Evidence required: actual Java version, dependency tree, and redacted compile/startup logs.

Example errors:

- **`UnsupportedClassVersionError`**: bytecode or library requires a newer JDK than the runtime.
- **`NoClassDefFoundError`**, **`ClassNotFoundException`**: missing class or excluded dependency.
- **`NoSuchMethodError`**: compile-time and runtime library versions disagree.

These usually point to environment/dependency issues rather than the NoSQL server.

### Layer 1 — Connectivity, Auth, TLS, and Protocol Negotiation

Do not stop at opening a socket. Test:

1. Construct the driver with real URI, DNS/SRV, routing, and TLS/truststore settings.
2. Authenticate with the real mechanism and verify the application account's permissions.
3. Execute a small valid command confirming protocol negotiation succeeded.
4. Reconnect after connection closure and verify invalid certificates/mismatched hostnames are rejected.
5. On clusters, verify node discovery, routing, and topology updates work as expected.

Note that **a successful ping proves only a very narrow slice**: connectivity and executing one simple command. A ping does not prove transactions, feature flags, durability, or failover work.

### Layer 2 — CRUD and Data Compatibility

Verify at minimum: insert, read, update, delete, filter/sort/pagination, boundary data types, serialization/deserialization through the driver and across server versions that may coexist during rollout.

Test payloads must include **null/missing fields, Unicode, long strings, large integers, decimals, dates/times and timezones, UUIDs, byte arrays, and nested lists**, plus legacy data written prior to upgrade. For Redis, specifically check key/value codecs if using Spring Data Redis, Jackson, or custom serializers. For Cassandra, check CQL types, prepared/bound statements, paging, and mapping; Neo4j needs Cypher value types and graph entities; MongoDB needs BSON codecs and proper UUID representation.

### Layer 3 — Features the Application Relies On

Run tests for **actual features in use**, such as unique indexes, aggregations, JSON commands or Lua, LWT, transactions, causal reads, reactive streams, change streams, TTL, batches, CDC, and bulk writes. If a feature requires a specific version range or topology, tests must **declare explicit prerequisites**.

Never treat a `"feature unavailable"` error as `PASS` for that test. If the system intentionally falls back, fallback tests must confirm business invariants and API behavior remain intact.

### Layer 4 — Topology and Recovery

Test reconnects, node restarts, failover, leader/primary transitions, DNS updates, pool cleanup, retry/backoff, ambiguous commit outcomes, and data read-back. These tests require an appropriate real topology: a standalone container cannot prove replica-set or multi-DC behavior.

### Layer 5 — Performance and Operations

Compare throughput, p50/p95/p99, timeouts, connection/in-flight counts, CPU/memory, GC rates, slow queries, and replication lag against a baseline using identical workloads and datasets. Functional CI on shared runners is not a reliable environment for setting absolute performance thresholds across versions.

| Layer | Minimum PASS criteria | Where to investigate on failure |
|---|---|---|
| Build/runtime | Compiles and runs real test classes | JDK, classpath, dependency BOM |
| Handshake | Connects with TLS/auth and executes valid command | Protocol, hostname, certificate, permissions |
| CRUD/data | Written data reads back as expected | Codecs, data types, API defaults |
| Feature | Business invariants remain intact | Server capabilities, feature config, topology |
| Fault | Retry/timeout/failover obey contract | Pool, routing, idempotency, consistency |
| Performance | No regression beyond approved bounds | Query plan, protocol, threads, server resources |

## 7. MongoDB: Compatibility Points to Verify

With the MongoDB Java Driver, distinguish **synchronous, asynchronous, or reactive** stacks in use, **BSON codec** versions, server version, and standalone/replica set/sharded cluster topology.

Priority checks:

| Area | Specific tests | Why |
|---|---|---|
| Connection | URI, DNS SRV, TLS, auth, server discovery | Driver upgrades can expose handshake or config issues |
| BSON | UUID, Decimal128, Date, nested documents, null/missing | Risk of altered representations and mapping |
| Indexes | Create/lookup indexes; unique indexes; explain query shape | Queries stay accurate and uniqueness guarantees hold |
| Writes | Write concern, retryable writes, duplicate keys, timeouts | Accurate outcomes and unknown-write handling |
| Transactions | Sessions and transactions on replica set/sharded topology | Standalone ping does not verify transactions |
| Reads | Read preference, read concern, cursors, pagination | Can change what data is observed |
| Cluster | Primary step-down, pool reconnect, read routing | Verify end-to-end paths across node role changes |

Several MongoDB features depend on **server version, Feature Compatibility Version (FCV), replication configuration, or topology**, not just the driver version. During a rolling server upgrade, check FCV status and mixed-version cluster support per the target release documentation. Never raise FCV or enable new features before assessing rollback impact.

### Java/JUnit Sample Test with a Real Server

The following example illustrates a **smoke test covering reads/writes and a unique constraint**, using a CI-provided URI to an integration environment. It assumes the project declares compatible MongoDB synchronous Java Driver and JUnit Jupiter dependencies.

~~~java
import com.mongodb.MongoWriteException;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import com.mongodb.client.model.IndexOptions;
import com.mongodb.client.model.Indexes;
import java.util.Objects;
import java.util.UUID;
import org.bson.Document;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class MongoCompatibilityIT {
    @Test
    void pingCrudAndUniqueIndexWork() {
        String uri = Objects.requireNonNull(
            System.getenv("TEST_MONGO_URI"),
            "TEST_MONGO_URI must point to a test database"
        );
        try (MongoClient client = MongoClients.create(uri)) {
            String dbName = "compat_" +
                UUID.randomUUID().toString().replace("-", "");
            MongoDatabase db = client.getDatabase(dbName);
            try {
                Document pong = db.runCommand(new Document("ping", 1));
                assertEquals(1.0,
                    ((Number) pong.get("ok")).doubleValue());

                MongoCollection<Document> orders =
                    db.getCollection("orders");
                orders.createIndex(
                    Indexes.ascending("externalReference"),
                    new IndexOptions().unique(true)
                );

                orders.insertOne(new Document("_id", "o1")
                    .append("externalReference", "ref-1")
                    .append("status", "NEW"));

                Document loaded = orders.find(
                    new Document("_id", "o1")).first();
                assertNotNull(loaded);
                assertEquals("NEW", loaded.getString("status"));

                assertThrows(MongoWriteException.class,
                    () -> orders.insertOne(
                        new Document("_id", "o2")
                            .append("externalReference", "ref-1")
                    )
                );
                assertEquals(1, orders.countDocuments());
            } finally {
                db.drop(); // Run only on the test database created by this test.
            }
        }
    }
}
~~~

This test provides evidence for **connectivity, BSON documents, basic CRUD, and unique indexes**. It **does not verify** transactions, failover, read/write concerns, sharding, or TLS security: add dedicated tests for those. The URI must come only from CI environment variables and never be printed to logs; use isolated credentials/test clusters with explicit permission boundaries.

If the uniqueness test fails, inspect the **actual exception type and error code**, created index state, and final data. Never confuse timeouts/network errors with duplicate-key enforcement.

## 8. Redis: Client Libraries, RESP, Cluster, and Serialization

In Java, Redis is typically accessed via **Lettuce**, **Jedis**, Spring Data Redis, or another wrapper library. **Redis server version** is part of compatibility; also verify standalone, Sentinel, Cluster, modules/add-ons, and the negotiated RESP version.

Changes prone to breaking things:

- Switching RESP2/RESP3 can alter client return type representations or affected commands/modules; test both codecs and nil/array/map edge cases.
- Application-chosen serialization (String, JSON, binary, Java serialization) can be incompatible between two service versions reading the same key.
- Cluster requires key-slot routing, redirections, and properly scoped multi-key operations; standalone tests never cover these.
- Lua scripting, pipelining, transactions, and blocking commands have distinct connection/error characteristics; enlarging pools does not solve everything.
- Cache TTL, eviction, and persistence affect reading data back after upgrades or failovers.

A Redis test matrix might cover:

| Test | Minimum scenario | Expectation |
|---|---|---|
| String/byte codec | Write with old app version, read with new, and vice versa | Values decode accurately; if schema changed, migration exists |
| Key expiry | `SET` with TTL, read before/after expiration | TTL behavior matches policy |
| Conditional set | `SET` with `NX`, two contending writers | Only one writer creates the key when absent |
| Pipelining | Send multiple commands, process order/results | No mismatched responses or unbounded queues |
| RESP | Test protocol supported by client/server | Return types match application handling |
| Cluster/failover | Role switch, `MOVED`/`ASK`/routing | Client recovers without duplicating effects |
| Lua/multi-key | Keys in same hash slot if required | Scripts/transactions execute within valid scope |

Note: **a successful `SET NX` is not equivalent to a durable uniqueness constraint across all failovers**. If Redis is used for idempotency, also test TTL, persistence, restarts, and duplicate behavior when a client times out after the server already wrote.

With Spring Data Redis, verify framework version, framework-supported Redis client, connection factory configuration, and serializers. Testing raw Lettuce commands alone does not prove Spring Data Redis mappings work properly.

## 9. Cassandra: Native Protocol, Drivers, and Schema Compatibility

For the Cassandra Java Driver, critical factors include server version, **native protocol/CQL**, Java driver version, datacenter, contact points, load-balancing policy, and replication.

Verify:

1. **`CqlSession` initialization:** node discovery, exact local datacenter, auth/TLS, and cluster-wide connectivity.
2. **Prepared statements:** prepare/bind/execute, invalidation or re-preparation after schema changes or node restarts.
3. **CQL types:** timestamp, date, timeuuid/uuid, decimal, collections, UDTs, null/unset—especially when converting legacy data.
4. **Paging and partition queries:** paging state, clustering order, TTL/tombstones, consistency levels.
5. **Conditional writes/LWT:** `INSERT IF NOT EXISTS`, `UPDATE IF` with matching serial consistency.
6. **Fault handling:** slow replica, disconnected node, timeouts, retries/speculative execution, and potentially ambiguous write outcomes.

Never assume that because two versions share the name **CQL**, every command, protocol option, index, or new feature behaves identically. Several features also depend on cluster settings and deployment distribution.

In particular, a **server rolling-upgrade** matrix across nodes in the same cluster must follow the vendor's supported rolling-upgrade procedure; test connections against valid mixed-version clusters, continue reading/writing legacy data, and verify phased rollback ability. Cassandra tests require **accurate datacenter/replication/consistency settings**, not just a single-node container.

Example case table:

| Case | Outcome to verify |
|---|---|
| CQL prepared on node A, executed on node B | Statements/codecs remain valid |
| Schema change while client is running | Driver handles metadata/re-preparation as expected |
| Two clients run `INSERT IF NOT EXISTS` on same key | Only one LWT applies; zero duplicates |
| Paging results maintain stable order | No skipped/dropped records due to client logic |
| Replica timeout at chosen consistency | Client returns contract-compliant result or exception |
| Cluster upgrading node by node | Permitted operations continue working accurately |

## 10. Neo4j: Bolt, Cypher, Driver APIs, and Cluster Routing

The Neo4j Java Driver communicates over **Bolt**; verify protocol negotiation between **driver version** and **server version**, plus changes in Cypher and transaction APIs. Applications maintain a long-lived **`Driver`** while creating **`Session`/transactions** per unit of work; test both direct URIs and routing URIs if production runs a cluster.

Priorities:

- **`verifyConnectivity`** and executing a simple Cypher query with production-matching auth/TLS.
- **Parameterized queries** and mapping Cypher/Neo4j value types in Java.
- **Session/transaction lifecycle:** proper open/close, and managed transaction callback retries not repeating non-idempotent external actions.
- **Indexes/constraints:** creating, using, and verifying unique constraints; behavior of existing Cypher queries after server upgrades.
- **Bookmarks/causal consistency:** read-after-write paths in a cluster observe committed state per contract.
- **Routing and failover:** writer node changes, reads hit readers, pools acquire fresh connections without corrupting data.

Java smoke test example, assuming CI provides URI and credentials for a **test database**:

~~~java
import org.junit.jupiter.api.Test;
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Session;
import org.neo4j.driver.Values;

import java.util.Objects;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.*;

class Neo4jCompatibilityIT {
    @Test
    void connectivityAndParameterizedCypherWork() {
        String uri = Objects.requireNonNull(
            System.getenv("TEST_NEO4J_URI"));
        String user = Objects.requireNonNull(
            System.getenv("TEST_NEO4J_USER"));
        String password = Objects.requireNonNull(
            System.getenv("TEST_NEO4J_PASSWORD"));

        try (Driver driver = GraphDatabase.driver(
                uri, AuthTokens.basic(user, password))) {
            driver.verifyConnectivity();

            String probeId = "compat-" + UUID.randomUUID();
            try (Session session = driver.session()) {
                session.executeWrite(tx -> {
                    tx.run(
                        "CREATE (n:CompatProbe {id: $id})",
                        Values.parameters("id", probeId)
                    ).consume();
                    return null;
                });
                String loaded = session.executeRead(tx ->
                    tx.run(
                        "MATCH (n:CompatProbe {id: $id}) " +
                        "RETURN n.id AS id",
                        Values.parameters("id", probeId)
                    ).single().get("id").asString()
                );
                assertEquals(probeId, loaded);
                session.executeWrite(tx -> {
                    tx.run(
                        "MATCH (n:CompatProbe {id: $id}) DELETE n",
                        Values.parameters("id", probeId)
                    ).consume();
                    return null;
                });
            }
        }
    }
}
~~~

This illustrates the API for a Neo4j Java Driver line offering **`executeRead`/`executeWrite`**. Before copying into a project, confirm API and JDK compatibility with your exact driver version. Run against a dedicated test database; if the application holds per-database permissions, target only the database provisioned for testing. This snippet checks connectivity, parameter binding, transactions, and basic read/write; it is **insufficient** to conclude cluster routing, unique constraints, or causal consistency work.

## 11. Running the Matrix in CI

### 11.1. Three Separate Test Cadences

| Cadence | When | Scope |
|---|---|---|
| **PR / commit** | Every Java/data-access change | Build, dependency checks, 1 baseline + 1 primary candidate, CRUD/feature tests |
| **Nightly / scheduled** | After hours or on schedule | Multiple version combos, codecs, auth/TLS, topology, concurrency |
| **Release gate** | Before production upgrade | Full targeted matrix, mixed-version rolling upgrades, failover, performance regressions, rollback rehearsal |

Not every PR needs to spin up multi-node clusters for all four datastores, yet **every combination within the release commitment scope must have matching evidence**.

### 11.2. Experimental Config Supplied by CI

Example input set for a test runner (pseudocode):

~~~yaml
combos:
  - id: M-BASE
    datastore: mongodb
    java: current
    driver: current
    server: current
    topology: replica-set
    test_groups: [connectivity, crud, index, transaction]

  - id: M-UPGRADE
    datastore: mongodb
    java: target
    driver: candidate
    server: target
    topology: replica-set
    test_groups: [connectivity, crud, index, transaction, failover]

  - id: R-UPGRADE
    datastore: redis
    java: target
    driver: candidate
    server: target
    topology: cluster
    test_groups: [connectivity, codec, ttl, nx, routing]

  - id: C-UPGRADE
    datastore: cassandra
    java: target
    driver: candidate
    server: target
    topology: multi-node
    test_groups: [connectivity, cql, paging, lwt, failover]

  - id: N-UPGRADE
    datastore: neo4j
    java: target
    driver: candidate
    server: target
    topology: cluster
    test_groups: [connectivity, cypher, constraint, bookmark, routing]
~~~

**`current`/`target`/`candidate` are placeholders** that must be replaced by concrete versions and image digests in actual pipelines. CI must fail if required parameters are missing; tests must never silently fall back to `localhost` or an unrecorded default server.

### 11.3. Testcontainers and Container Environment Limits

For Java, **Testcontainers** works well to launch MongoDB, Redis, Cassandra, or Neo4j at chosen container versions for most integration tests. Conceptual pattern:

~~~java
// Pseudocode: each test target launches the exact versioned container image.
String image = System.getenv("COMPAT_SERVER_IMAGE");
assert image != null && !image.isBlank();

// MongoDBContainer mongo = new MongoDBContainer(
//     DockerImageName.parse(image));
// mongo.start();
// String testUri = mongo.getReplicaSetUrl();
// runMongoFeatureTests(testUri);
// mongo.stop();
~~~

This describes the **workflow**, not a complete test class. A container starting up does not prove required features are supported; tests must exercise the operations. When testing TLS with real CAs, Redis Sentinel/Cluster, multi-DC Cassandra, or Neo4j multi-node failover, use an environment matching the real topology. Never mark cluster tests `PASS` simply because a single standalone container test succeeded.

Maintain **test groups** per feature and datastore; each combination records which groups ran and which tests were skipped. Features gated by edition, topology, or version must record explicit skip reasons; skipped tests must never count toward `PASS` rates as if executed.

### 11.4. Reproducible Evidence Reporting

Every run should record:

~~~text
combo_id: M-UPGRADE
time_utc: <test-timestamp>
git_commit: <commit-id>
java_runtime: <actual-java-version>
driver_version: <actual-version>
framework_version: <actual-version>
server_version: <version-from-server>
container_digest_or_build: <digest-if-applicable>
topology: <replica-set-or-cluster>
tls_auth_mode: <config-type-without-secrets>
test_groups: <list>
pass: <count>
fail: <count>
skipped: <count>
vendor_support: <SUPPORTED-UNSUPPORTED-UNKNOWN>
decision: <APPROVED-CONDITIONAL-REJECTED>
~~~

Never save credentials, connection strings containing passwords, tokens, or sensitive payload contents into reports. For compatibility failures, attach exception type, error code, sanitized stack trace, node/driver versions, and reproduction steps. Record the actual resolved runtime version, because dependency managers may resolve a different version than intended.

## 12. Testing Rolling Upgrades and Upgrade Paths

When upgrading both driver and server, change order matters. Suppose:

~~~text
State A: Old driver -> Old server (currently running)
State B: New driver -> Old server (if supported)
State C: New driver -> New server (target)
~~~

If operations upgrade the server first, test **Old driver -> New server** and the **mixed-version server cluster** phase where supported. Never assume State B or a server-first path is valid; check vendor docs and rollback constraints.

Safe procedure:

1. **Lock current baseline:** record exact Java, driver, server, feature flags, consistency/serialization settings, and baseline metrics.
2. **Find overlapping support windows:** pick an upgrade order keeping every intermediate state within tested compatibility ranges.
3. **Verify cross-version data:** write with old client, read with new client, and vice versa across supported mixed-rollout states; verify codecs, indexes, and formats.
4. **Test mixed clusters:** where vendor-supported, swap nodes one by one, exercise critical reads/writes/queries and failover. Observe driver reconnects, routing, and latency.
5. **Enable new features in phases:** only after all components sit on compatible versions and rollback plans are verified.
6. **Monitor post-deployment:** error rates, p95/p99, timeouts, slow queries, server logs, replication lag, connection pools, and data correctness.

**Application rollback does not mean data rollback.** If schemas changed, new data formats were written, or an irreversible feature-compatibility flag was raised, the old driver may fail to read new data even after redeploying the old binary. The matrix must evaluate **bidirectional data readability and rollback limits**.

## 13. On Test Failure: Classify Before Fixing

| Symptom | Possible cause | Next evidence to gather |
|---|---|---|
| Compiles yet runtime `NoSuchMethodError` | Dependency or BOM mismatch | Dependency tree, bytecode/linkage, runtime classpath |
| TCP opens yet handshake fails | Protocol/TLS/auth mismatch | Sanitized driver/server logs, negotiated protocol |
| CRUD runs, transactions fail | Unsupported feature or wrong topology | Server capabilities, replica set/cluster state, error code |
| Only newer nodes fail | Mixed-version routing or feature flags | Per-node versions, routing table, request traces |
| Wrong data read without exceptions | Codec/serializer/schema change | Golden fixtures, cross-version round-trips |
| LWT/conditional writes behave unexpectedly | Consistency/transaction level or test logic | Applied outcomes, final state, conflict tests |
| p99 spikes after driver upgrade | Pool defaults, retries, network, codecs, server plans | Per-layer metrics, comparative workloads |
| Fails only on failover | Driver discovery, retry/idempotency, topology | Fault timeline, transaction outcomes, replays |

Never mark **`UNSUPPORTED`** automatically simply because a test failed from CI running out of RAM or failing to pull a container. Likewise, never alter a test to ignore a business defect when a new driver throws a different exception; normalize error handling and verify real invariants.

### Asking the Right Questions When a New Driver Behaves Differently

When encountering behavioral shifts, investigate:

- Is it a **compile-time API**, **runtime/ABI**, **protocol**, **default configuration**, or **data semantics** change?
- Did old configuration rely on a deprecated feature or unguaranteed behavior?
- Can a vendor-supported compatibility setting be applied, or must application logic change?
- Is impact limited to a minor path or core invariants like uniqueness, durability, event ordering, or read-after-write?
- Can we roll back while still reading data written under the newer version?

## 14. Practice: Building a Pre-Upgrade Matrix for a NoSQL Application

Suppose a Java application uses MongoDB for orders, Redis for product caching, Cassandra for activity history, and Neo4j for recommendation relationships. The team plans to upgrade the **JDK**, **Java drivers**, and **database servers** across two deployment waves.

### Task 1 — Record Exact Inventory

Create a table for each datastore: current JDK, framework/BOM, driver+patch, key transitive dependencies, server+patch, protocol, TLS/auth, topology, and active feature set. Cross-check official support ranges. Never mark `SUPPORTED` by guessing from version numbers.

### Task 2 — Build the Risk Matrix

Include at minimum **baseline**, **new driver + old server**, **new driver + target server**, and **old driver + new server** if the planned rollout passes through that state. For MongoDB add rolling node-by-node replica set upgrades; for Redis Cluster add routing and key slots; for Cassandra add multi-node LWT; for Neo4j add bookmarks and read/write routing.

### Task 3 — Design Feature-Level Tests

For MongoDB: CRUD, unique indexes, conditional updates, transactions on a matching topology, BSON round-trips. For Redis: string/binary codecs, TTL, `SET NX`, pipelines, failover. For Cassandra: prepared statements, paging, CQL types, LWT, read/write consistency. For Neo4j: Cypher parameters, uniqueness constraints, transactions, traversals, and causal reads if used.

### Task 4 — Controlled Fault Injection

Test rejecting invalid TLS certificates, under-privileged users, server node restarts, timeouts, lost post-commit responses, and failover. Every test must assert error type, recovery duration, final data state, and idempotency—not merely that the app didn't crash.

### Task 5 — Cross-Version Data Reading

Build representative golden fixtures: BSON documents with UUID/decimal/date, JSON/binary Redis values, CQL UDT/collections, and Neo4j properties. Write with old versions and read with new versions, then test the reverse direction across supported rollout states. If formats shift, prepare verifiable migration and rollback plans.

### Task 6 — Finalize the Release Decision

Assign each combo a **vendor support**, **test result**, **release decision**, and evidence link. Never approve a release if business invariants break, required intermediate combinations are unsupported/untested, or rollback cannot handle newly written data.

### Acceptance Criteria

| Group | Pass condition |
|---|---|
| Inventory | Versions, dependency trees, topologies, and critical configs fully recorded |
| Support | Official sources verified for every combo within committed scope |
| Tests | Each combo has evidence for connectivity, CRUD, and required application features |
| Security | Auth/TLS succeed; invalid certificates and insufficient permissions are properly rejected |
| Data | Cross-version serialization holds or tested migrations exist |
| Recovery | Retries/failover neither drop nor duplicate effects outside contract |
| Rollout | Intermediate states covered in matrix; rollback evaluated |
| Reporting | `PASS`/`FAIL`/`BLOCKED`/`NOT_RUN` distinguished cleanly with traceable evidence |

## 15. Common Mistakes

**Using ping alone to claim compatibility:** ping does not cover transactions, CQL paging, Redis RESP3, Neo4j routing, or application serialization.

**Looking only at major version numbers:** misses JDK constraints, transitive dependencies, TLS, auth mechanisms, feature flags, server editions, and patch-specific behavior.

**Treating passing tests as official vendor support:** tests prove only the executed scope. Keep separate fields for support statements and empirical test results.

**Testing only the final target state:** rolling upgrades also traverse old-driver/new-server, new-driver/old-server, mixed clusters, and data written during transition.

**Running every combination on every PR:** running too many heavy tests slows feedback and breeds flakiness. Tier CI by risk while clearly documenting what has not yet run.

**Using mocks instead of real servers:** mocks cannot faithfully simulate handshakes, protocol negotiation, query planners, replication, transactions, or failover.

**Testing a single-node container and claiming HA verified:** recovery claims matter only when the environment matches the topology and fault model.

**Overlooking serialization changes:** identical Java API code can misread legacy data after changing serializers, BSON codecs, CQL types, or Cypher mappings.

**Marking skipped tests as passed:** an unavailable server feature or a `BLOCKED` test must be reported with its true status.

**Ignoring rollback conditions:** an older application binary may be redeployable yet unable to interpret new data or features.

## 16. Self-Check Questions

1. Why must **Java runtime, framework/BOM, driver, and server versions** all be recorded rather than just a client/server pair?
2. Should a combination where **ping succeeds yet `INSERT` transactions fail** be marked fully compatible? What must be investigated?
3. What is the difference between **`SUPPORTED`**, **`PASS`**, **`APPROVED`**, and **`NOT_RUN`** in a compatibility matrix?
4. During a rolling server upgrade, what intermediate states arise and why must they be tested?
5. Why can swapping a Redis serializer library corrupt cached data even when the Redis server itself did not change?
6. If the Cassandra Java Driver runs `SELECT` queries successfully yet fails on LWT, what factors might be involved?
7. Does Neo4j **`verifyConnectivity()`** prove bookmarks/causal reads and post-failover routing work?
8. When MongoDB transactions work on a replica set yet fail against a standalone server in tests, what environmental condition must be checked?
9. How do you distinguish a **`NoSuchMethodError`** caused by dependency mismatch from a server protocol negotiation error?
10. If the target combo `PASS`es yet data written by the new version cannot be read by the old binary, what operational risk remains?

## 17. Applied Conclusion

A compatibility matrix is useful when each combination specifies **JDK, frameworks, transitive libraries, driver, protocol, server, topology, features, and test evidence**. Testing must progress from connectivity through business outcomes and recovery, while keeping official vendor support and release decisions independent of raw test runs.

For Java applications using MongoDB, Redis, Cassandra, and Neo4j, start from what is running today, test the target combination and every intermediate upgrade state, and validate against representative data and workloads. An upgrade is truly trustworthy only when it **never corrupts data, continues operating under the real topology, and has a verified recovery/rollback path**.

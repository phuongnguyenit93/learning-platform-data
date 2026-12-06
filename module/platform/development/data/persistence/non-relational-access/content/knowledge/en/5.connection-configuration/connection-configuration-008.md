# Configuring Development, Testing, and Deployment Environments

A Java application may connect to MongoDB, Redis, Cassandra, or Neo4j successfully on a developer's laptop yet fail once promoted to CI or production due to different hostnames, missing TLS, unprovisioned secrets, wrong datacenters, exhausted connection pools, or unready storage. Thus, **connection configuration is part of data-access architecture**, directly affecting correctness, resilience, security, and performance.

This lesson belongs to the **Connection and Configuration** chapter of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module. Its scope is how Java applications organize environment-specific configuration across four NoSQL categories: document (MongoDB), key–value (Redis), wide-column (Cassandra), and graph (Neo4j). Decisions on drivers, reads/writes, indexing, consistency, transactions, scaling, and error handling must be validated across environments close to real deployments.

After this lesson, learners will be able to:

- Distinguish goals, data lifecycles, and required configurations across **development**, **test/CI**, **staging**, and **production**.
- Externalize endpoints, credentials, TLS, timeouts, and pools from source code; validate required config at startup.
- Initialize and manage Java client/driver lifecycles suitable for MongoDB, Redis, Cassandra, and Neo4j.
- Use local services or ephemeral containers for integration tests rather than depending on a shared database.
- Design deployment workflows covering connectivity verification, secret management, migrations, error observability, and recovery.

## 1. Each Environment Has Different Goals

| Environment | Goal | Data and Infrastructure | Typical Configuration Policy |
| --- | --- | --- | --- |
| **Development (dev)** | Iterate rapidly on features, reproducible | Synthetic data, local/container DBs; optionally run only active engines | Local endpoints; diagnostic-friendly logs; dev-only credentials; data can be wiped and recreated |
| **Integration test/CI** | Prove drivers, mappers, queries, indexes, and retries work | Isolated container or test DB per job; deterministic fixtures | Dynamic endpoints; tests create schema/indexes; bounded timeouts; clean up data after tests |
| **Staging/pre-production** | Rehearse deployments, validate config, migrations, and representative performance | Topology near production, synthetic or anonymized data | TLS, IAM/secret manager, RBAC, monitoring, and rollout procedures mirroring production |
| **Production (prod)** | Serve live traffic meeting SLOs and security requirements | Clustered with replicas/backups, monitoring, scaling plan | Proper TLS, rotated secrets, measured pools/timeouts, controlled network access |

**Never share data namespaces or credentials between test and production.** A test that drops a collection, flushes Redis, or recreates a keyspace against the wrong endpoint can cause severe data damage. Therefore, CI accounts must be restricted to test resources and deployment environments must explicitly validate their targets.

Differences across environments should live in **configuration values and infrastructure**. The same application build should execute identical business rules; never introduce code branches like "if prod skip validation" or an untested alternative write path.

## 2. Configuration Groups to Manage

A database configuration typically covers these groups:

| Group | Example Properties | Why Needed |
| --- | --- | --- |
| Routing | URI, hostname, port, DNS, seed nodes, routing | Locates the right cluster and discovers nodes |
| Data scope | MongoDB database/collection, Redis prefix, Cassandra keyspace, Neo4j database | Prevents writing to the wrong tenant, environment, or app |
| Authentication | Username/password, token, TLS client certificate, IAM | Grants least-privilege service access |
| Transport security | TLS, truststore/CA, hostname verification | Authenticates server identity and protects data in transit |
| Fault tolerance | Connection timeout, request timeout, retries, backoff | Prevents hanging indefinitely, defines behavior on uncertain write outcomes |
| Resources | Pool size, connection limits, paging/fetch size, buffers | Prevents client and server resource exhaustion |
| Data semantics | Read/write concern, consistency level, sessions, transactions | Meets consistency and atomicity requirements |
| Operations | Logs, metrics, tracing, health/readiness, shutdown | Detects failures and enables safe rollouts |

Values must be tuned **individually by workload**. There is no single timeout or pool number suitable for all of MongoDB, Redis, Cassandra, and Neo4j. Raising pool size when queries are slow can overload the server further.

### Distinguishing Configuration, Secrets, and State

- **Configuration:** endpoints, database names, pool sizes, timeouts, feature flags; can be stored in non-secret config files.
- **Secrets:** passwords, tokens, private keys; obtained from protected environment variables, secret stores, or workload identity and used only where needed.
- **State:** records, indexes, keyspaces, migration history, backups; never treated as configuration and must not be wiped by switching profiles.

Never store real passwords in `application.yml`, source code, container images, logs, error strings, or Git-committed configs. Environment variables can still leak via admin UIs, diagnostics, or host access; prefer a secret manager or restricted-permission mounted files where available. **Never print full MongoDB URIs or Redis URLs** if they contain usernames/passwords.

## 3. A Common Configuration Contract for Java Applications

Applications should have a single well-defined configuration loader, validate required settings at startup, and initialize drivers only for stores actually in use. Example for a MongoDB adapter:

```java
import java.time.Duration;
import java.util.Map;

public record MongoConnectionConfig(String uri, Duration requestTimeout) {
    public MongoConnectionConfig {
        if (uri == null || uri.isBlank()) {
            throw new IllegalArgumentException("APP_MONGO_URI is required");
        }
        if (requestTimeout == null || requestTimeout.isZero()
                || requestTimeout.isNegative()) {
            throw new IllegalArgumentException("APP_MONGO_TIMEOUT_MS must be positive");
        }
    }

    public static MongoConnectionConfig fromEnvironment(Map<String, String> env) {
        String uri = env.get("APP_MONGO_URI");
        String timeout = env.getOrDefault("APP_MONGO_TIMEOUT_MS", "5000");
        long millis;
        try {
            millis = Long.parseLong(timeout);
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException("APP_MONGO_TIMEOUT_MS is not a number", ex);
        }
        return new MongoConnectionConfig(uri, Duration.ofMillis(millis));
    }
}
```

The application loads it:

```java
MongoConnectionConfig cfg = MongoConnectionConfig.fromEnvironment(System.getenv());
```

This example checks only presence and positive duration; the adapter must also validate URI format, TLS policy, and operational bounds before opening a client. Error messages state only **variable names**. Avoid putting raw configuration values containing secrets into exceptions or logs.

In Spring Boot, `@ConfigurationProperties` can bind and validate typed settings before creating driver beans. When using Spring Data or auto-configuration, verify exact property names for your **framework version** to avoid both manually constructing a driver and accidentally letting auto-configuration spawn an extra client/pool.

### Environment-Variable Configuration

You can standardize a consistent naming scheme:

```text
# Only variables the application actually uses are required
APP_MONGO_URI
APP_MONGO_DATABASE
APP_REDIS_URI
APP_REDIS_PREFIX
APP_CASSANDRA_CONTACT_POINTS
APP_CASSANDRA_LOCAL_DC
APP_CASSANDRA_KEYSPACE
APP_NEO4J_URI
APP_NEO4J_DATABASE
APP_NEO4J_USERNAME
APP_NEO4J_PASSWORD

# Example application-tunable settings
APP_DATA_CONNECT_TIMEOUT_MS=3000
APP_DATA_REQUEST_TIMEOUT_MS=5000
APP_DATA_MAX_CONNECTIONS=30
```

An application using only MongoDB should not require Redis, Cassandra, or Neo4j variables. Nor should generic keys be passed verbatim across all four drivers: each driver interprets timeouts, pools, and routing differently; adapters must map them explicitly within appropriate bounds.

Where applications use profiles, config files can reference environment variables:

```yaml
# Example custom application configuration, not default auto-configuration
# property names of any specific framework.
app:
  data:
    mongodb:
      uri: ${APP_MONGO_URI}
      database: ${APP_MONGO_DATABASE}
    connect-timeout-ms: ${APP_DATA_CONNECT_TIMEOUT_MS:3000}
    request-timeout-ms: ${APP_DATA_REQUEST_TIMEOUT_MS:5000}
```

`APP_MONGO_URI` must be supplied in environments running the MongoDB adapter. Never embed URIs with passwords inside YAML. Values like `3000` and `5000` here are **starting test examples** that must be re-measured against latency, SLOs, retry policies, and load capacity.

## 4. Development Configuration: Reproducible and Machine-Independent

Dev environments need fast startup, pinned service versions, and a clean way to reset or reload synthetic data. Docker Compose works well for active stores. The example below illustrates a stack **strictly for developer machines**, starting MongoDB and Redis by default while enabling Cassandra and Neo4j on demand:

```yaml
# compose.dev.yml (illustrative; pin exact tested patch versions
# in real projects rather than major tags for long-term stability)
services:
  mongo:
    image: mongo:7
    ports:
      - "127.0.0.1:27017:27017"

  redis:
    image: redis:7-alpine
    ports:
      - "127.0.0.1:6379:6379"

  cassandra:
    image: cassandra:5.0
    profiles: ["wide-column"]
    ports:
      - "127.0.0.1:9042:9042"

  neo4j:
    image: neo4j:5
    profiles: ["graph"]
    environment:
      NEO4J_AUTH: "none"
    ports:
      - "127.0.0.1:7474:7474"
      - "127.0.0.1:7687:7687"
```

These example services run **without authentication**, suitable only for synthetic data on a secured local machine with ports bound to loopback. Never copy this setup to staging/production or public hosts. Cassandra and Neo4j can consume substantial memory; enable only profiles needed for current work.

Usage commands:

```bash
docker compose -f compose.dev.yml up -d
docker compose -f compose.dev.yml --profile wide-column up -d
docker compose -f compose.dev.yml --profile graph up -d
docker compose -f compose.dev.yml down
```

`down` stops and removes containers/networks created by Compose; without persistent volumes as shown here, container data is not preserved across container recreation. Never run `down -v` on volumes holding data you intend to keep. For serious development workflows, define named volumes alongside an intentional synthetic-data reset command.

### Distinguishing Hostnames from Host vs. Container

| Where Does the Java App Run? | MongoDB | Redis | Cassandra | Neo4j |
| --- | --- | --- | --- | --- |
| Directly on developer machine | `localhost:27017` | `localhost:6379` | `localhost:9042` | `bolt://localhost:7687` |
| Container on same Compose network | `mongo:27017` | `redis:6379` | `cassandra:9042` | `bolt://neo4j:7687` |
| CI/prod | Provisioned endpoint | Provisioned endpoint | Appropriate seeds/contact points and datacenter | Appropriate cluster/routing endpoint |

`localhost` inside an **application container** refers to that container itself, not the database container. That is a common reason configurations work from the IDE yet fail once the application is containerized.

Cassandra can advertise node connection addresses after discovery; across different networks/containers, inspect advertised-address settings and routing rather than only checking whether port `9042` is open. MongoDB replica sets, Redis Cluster, and Neo4j clusters also perform discovery/routing; reaching a seed endpoint alone does not guarantee every node routes properly.

### Synthetic Data and Bootstrapping

Development needs repeatable operations:

1. Create databases/keyspaces/constraints/indexes via controlled initialization or migrations.
2. Seed representative synthetic fixtures: a handful of orders, TTL keys, time-bucketed partitions, and a small graph.
3. Provide a way to reset the dev namespace without touching any other environment.
4. Maintain an operational README in the project documenting startup commands and environment variables; this lesson describes the workflow only.

Do not rely on `docker compose up` ordering as proof a database is ready. A container marked "running" may still be initializing, especially Cassandra. Use health checks/readiness probes or bounded connection retries.

## 5. Testing Configuration: Isolation and Real Driver Behavior

**Unit tests** for pure Java business rules and mappers can use in-memory objects without databases. **Integration tests** must hit real drivers and engines to catch differences in serialization, indexing, transactions, TTLs, queries, paging, and connection errors.

Common strategy:

- Each test suite or CI job owns ephemeral databases/containers; never share accounts into production stores.
- Test endpoints are injected dynamically once containers are ready; never hardcode `localhost:27017` for all runners.
- Fixtures include normal cases and edge cases: missing fields, expired keys, wide partitions, high-degree graph nodes.
- Tests establish schemas/constraints/indexes and clean namespaces deterministically rather than assuming manual pre-setup.
- Test concurrency and essential failure modes; never stop at just "ping succeeded."

### MongoDB Integration Test Example with Testcontainers

This JUnit 5 example uses the Testcontainers MongoDB module; artifact/package names can vary by Testcontainers major version, so pin compatible project dependencies:

```java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import org.bson.Document;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.MongoDBContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertEquals;

@Testcontainers
class MongoOrderRepositoryIT {
    @Container
    static final MongoDBContainer mongo = new MongoDBContainer("mongo:7");

    @Test
    void readsWrittenDocument() {
        try (MongoClient client = MongoClients.create(mongo.getReplicaSetUrl())) {
            var collection = client.getDatabase("orders_it")
                .getCollection("orders");

            collection.insertOne(new Document("_id", "O-101")
                .append("statusCode", "CREATED"));

            var doc = collection.find(new Document("_id", "O-101")).first();
            assertEquals("CREATED", doc.getString("statusCode"));
        }
    }
}
```

This test verifies basic connectivity and CRUD; real repository tests should also verify mappers, indexes, versioned updates, error cases, and load behavior. Testcontainers requires a container runtime on CI. Keep Maven/Gradle dependencies and code APIs aligned with the Testcontainers and driver versions selected by the project.

For Redis, use `GenericContainer` and configure Lettuce `RedisClient` or Jedis from the published host/port. For Cassandra, wait for node readiness and create the keyspace/schema before tests; test `localDatacenter`, paging, timeouts, and conditional writes if used. For Neo4j, use the Neo4j container module and apply test constraints/Cypher. Every engine should have integration tests running the **real queries** used by adapters.

### Layer Tests and Set Clear Expectations

| Test Type | What It Checks | Example |
| --- | --- | --- |
| Unit | Rules and mapping without I/O | `Order` domain rejects invalid status transitions |
| Mapper/codec | Format serialization, optional fields, legacy schemas | BSON datetimes and monetary amounts preserve precision |
| Repository integration | Drivers, indexes, queries, transactions/conditional updates | MongoDB versioned update; Cassandra partition query |
| Resilience integration | Timeouts, disconnects, unknown write outcomes, retries | No duplicate payment charges on timeout |
| Performance/staging | SLOs under representative load and data distributions | Read P99 while concurrent writes and backups run |

Avoid abusing `Thread.sleep` to wait for database startup or TTL expiration. Use bounded-timeout readiness checks and eventual-condition polling within fixed limits. TTL/distributed behavior may not become visible at an exact millisecond boundary.

## 6. Java Connections: Create Once, Close with Proper Lifecycle

Drivers manage network sockets, threads, and pools. In most applications, **clients/drivers/sessions should align with the application lifecycle**, while business requests borrow resources from pools. Creating a new client per HTTP request wastes sockets, handshakes, and threads.

| Engine | Primary Java Connection Object | Example Configuration Decisions |
| --- | --- | --- |
| MongoDB | `MongoClient` (MongoDB Java Driver) | Connection string, TLS, pool, server selection, read/write concern |
| Redis | Lettuce `RedisClient` and `StatefulRedisConnection` or Jedis client | Endpoint, TLS, timeout, topology; connections can be shared depending on API/client |
| Cassandra | `CqlSession` (DataStax/Apache Java Driver) | Contact points, local datacenter, keyspace, TLS, request timeout, execution profiles |
| Neo4j | `Driver` (Neo4j Java Driver), `Session`/transaction per operation | Routing URI, auth, TLS, pool, database, transaction timeout |

Many APIs and class names evolve across versions; always align with the pinned application dependencies. This table describes **lifecycle organization**, and does not imply clients across the four systems share identical thread-safety or session-sharing semantics.

### MongoDB Java Driver

```java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.ConnectionString;
import com.mongodb.MongoClientSettings;

import java.util.concurrent.TimeUnit;

public final class MongoClientFactory {
    public static MongoClient create(String uri) {
        MongoClientSettings settings = MongoClientSettings.builder()
            .applyConnectionString(new ConnectionString(uri))
            .applyToSocketSettings(s -> s.connectTimeout(3, TimeUnit.SECONDS))
            .applyToConnectionPoolSettings(p -> p.maxSize(30))
            .build();
        return MongoClients.create(settings);
    }
}
```

Use one shared `MongoClient` and close it on shutdown. Production URIs may use DNS seed lists or multiple hosts alongside `tls=true`, authentication database, and appropriate options. `connectTimeout` above governs only one connection phase; **server selection timeout, operation execution time, and application deadlines** must be configured separately. `maxSize=30` is illustrative, not a universal recommended pool size.

### Redis (Lettuce Example)

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.api.StatefulRedisConnection;

import java.time.Duration;

public final class RedisConnectionExample {
    public static void run(String redisUrl) {
        RedisURI uri = RedisURI.create(redisUrl);
        RedisClient client = RedisClient.create(uri);
        client.setDefaultTimeout(Duration.ofSeconds(3));

        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            String value = connection.sync().get("demo:key");
            System.out.println(value == null ? "Key missing" : "Key exists");
        } finally {
            client.shutdown();
        }
    }
}
```

This is a standalone lifecycle example. In server applications, create `RedisClient` and appropriate connections at startup instead of calling `create()/connect()/shutdown()` per request. `redis://` URIs normally indicate non-TLS connections; `rediss://` enables TLS when supported by client/server. Redis Cluster requires a cluster-configured client/topology rather than assuming a standalone endpoint handles `MOVED`/failover. Environment-specific TTLs and key prefixes must also be part of the design.

### Cassandra Java Driver

```java
import com.datastax.oss.driver.api.core.CqlSession;
import java.net.InetSocketAddress;

public final class CassandraSessionFactory {
    public static CqlSession create(
            String host, int port, String localDc) {
        return CqlSession.builder()
            .addContactPoint(new InetSocketAddress(host, port))
            .withLocalDatacenter(localDc)
            .build();
    }
}
```

This example connects only to a local or test node: production typically needs multiple contact points or managed-cluster endpoints, authentication, TLS, and cloud provider settings where applicable. `localDc` must match the cluster's real datacenter; a wrong name causes connection failures or misrouted nodes. Keyspace can be chosen on the `session` or qualified in CQL per design; migrations creating keyspaces/schemas should run as controlled steps.

### Neo4j Java Driver

```java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;

public final class Neo4jDriverFactory {
    public static Driver create(String uri, String user, String password) {
        return GraphDatabase.driver(uri, AuthTokens.basic(user, password));
    }
}
```

`Driver` is shared over the application lifecycle; sessions and transactions are created per operation and closed properly. In a cluster, `neo4j://` enables routing while TLS URI schemes depend on infrastructure, such as `neo4j+s://` with proper certificates. Differences between routing and direct URIs must be verified against topology; never switch schemes by guesswork. In deployment, run bounded-deadline connectivity checks and specify the target database in query services.

## 7. Securing Connections Across Environments

### TLS and Server Verification

Production connections should comply with organizational or vendor TLS policies:

- Supply appropriate CAs/truststores to the Java client; verify endpoint hostnames against certificates.
- For mTLS, inject client certificates and private keys via secret stores or restricted-permission mounts.
- Never disable certificate verification just to "make it work" in staging/prod.
- Account for certificate/secret rotation, client reconnection timing, and expired-credential handling.
- Inspect URIs and error logs before writing them to strip usernames/passwords, tokens, and sensitive info.

Each engine has specific configuration points:

| Engine | Security Items to Verify |
| --- | --- |
| MongoDB | TLS and trust chain, appropriate auth source/mechanism, database/collection permissions |
| Redis | `rediss://` or matching TLS config, ACL key/command permissions, and Redis Cluster policy |
| Cassandra | SSL/TLS on native protocol, authentication, keyspace/table permissions, datacenter/seed config |
| Neo4j | URI scheme and TLS policy, username/password or supported auth mechanism, database/role permissions |

Never give one all-powerful password to every workload. Read-only services should use read-scoped accounts; migration jobs can use separate schema-altering accounts. On shared clusters, prefixes/keyspaces/databases do not replace server-side access controls.

### Profiles Must Reject Dangerous Configurations

Startup guardrails can validate:

- If `ENVIRONMENT=prod` and an endpoint points to `localhost` or uses an unsuitable auth mode, fail fast.
- Require explicit database/keyspace and environment names; never rely on implicit defaults due to missing config.
- When TLS is enabled, require a valid certificate chain; disallow `trustAll` in deployments.
- Never log the entire configuration object on validation failure.
- Enforce network policies/firewalls/allowlists to block unauthorized connection paths.

Guardrails are an extra defense layer and do not replace network controls, IAM, secret management, and deployment reviews.

## 8. Timeouts, Connection Pools, and Retries Must Match SLOs

An API request passes through multiple steps:

```text
API deadline (e.g., 800 ms)
  ├── acquire connection from pool
  ├── node selection / DNS / handshake (if needed)
  ├── execute command on database
  └── receive and process result
```

Each phase has its own driver timeouts. Total wait, retries, and backoff must **fit within the request deadline** or follow an explicit asynchronous processing policy. For example, an 800 ms application deadline paired with a 5-second driver request timeout keeps requests waiting too long unless application-level cancellation/bounds exist.

**Pools:** monitor active connections, pool wait times, allocation errors, and server capacity. Never size a pool equal to max concurrent HTTP requests if the database cannot handle that many simultaneous queries.

**Retries:** distinguish transient connection errors, read timeouts, auth/TLS failures (never retry unboundedly), and writes with unknown outcomes. For commands like Redis `INCR` or event inserts lacking idempotency keys, retrying after a timeout can apply the side effect twice. Use operation IDs, conditional updates, idempotency keys, or state re-reads per business semantics before retrying. Drivers may have built-in default retries; understand those policies before layering application retries on top to avoid multiplying attempts.

**Circuit breakers/backpressure:** when a database is failing, cap waiting requests instead of queueing indefinitely. Return controlled errors or degrade features rather than slamming a recovering database with pent-up traffic.

## 9. Deployment Configuration: From Staging to Production

A deployment workflow can follow these steps:

1. **Provision resources:** configure databases/keyspaces, nodes/clusters, DNS, ports, network permissions, TLS, and credentials per environment without over-granting permissions.
2. **Inject configuration:** applications receive endpoints, secrets, and policies from orchestration, secret managers, or runtime environment. Application artifacts/images are built once and deployed across environments with different configurations.
3. **Verify dependencies:** validate required variables, DNS, auth/TLS, and connectivity to the target database. Never confuse "TCP port open" with "queries can execute."
4. **Controlled migrations:** create MongoDB indexes, Redis key/TTL policies, Cassandra keyspaces/tables, and Neo4j constraints/indexes via jobs or version-compatible workflows. Never let every pod run competing DDL concurrently at startup.
5. **Progressive rollout:** canary or rolling deploys; ensure old and new schemas can coexist for reads/writes during transitions. Monitor latency, errors, and pool exhaustion.
6. **Post-deploy verification:** run least-privilege smoke queries, inspect metrics, logs, replica status, and rollback readiness. For incompatible migrations, code rollback alone may be insufficient.
7. **Ongoing maintenance:** backup/restore drills, credential rotation, CA/certificate updates, driver/server version alignment, and tuning pools/timeouts from telemetry.

### Liveness and Readiness

- **Liveness** checks whether the process itself is healthy; it should not unconditionally depend on transient database reachability, avoiding mass restarts during database outages.
- **Readiness** checks whether an instance can accept traffic; it can verify genuinely mandatory dependencies with tight timeouts and inexpensive checks.
- **Startup** probes cover slow initialization or bounded warm-up; they do not replace standalone migrations.

For example, an app reading a Redis cache with fallback to MongoDB can stay ready when Redis is down; an app writing Cassandra events without a durable queue may need to report unready. Decisions depend on functionality and SLOs, not simply pinging every database and returning `DOWN`.

### Observability and Error Classification

| Symptom | Common Cause | First Check |
| --- | --- | --- |
| `Connection refused` locally | Wrong host/port, container not running, wrong network binding | Host/container network, port mapping, readiness |
| TLS handshake failure | Untrusted CA, hostname mismatch, scheme/protocol mismatch | URI, truststore, certificate, and DNS name |
| Authentication failed | Wrong secret, wrong auth source, missing role | Secret mount, account, and least-privilege grants |
| Cassandra cannot select node | Wrong contact points, local DC, advertised topology | Local datacenter, node discovery, network route |
| MongoDB server selection timeout | No eligible server found, down nodes, wrong topology | DNS, replica set/routing, TLS, redacted driver logs |
| Redis `MOVED`/cluster error | Standalone client used or misconfigured topology | Redis Cluster client and seed endpoints |
| Neo4j routing/database error | Wrong URI scheme, database name, cluster routing, permissions | URI, DB name, credentials, routing, and query |
| Rising pool wait and P99 | Load exceeding capacity or slow queries | Pool metrics, query plans, server saturation |
| Post-deploy data parsing errors | Incompatible schema/codec changes | Migrations, schema version, rollback strategy |

Key metrics include request counts by operation, P50/P95/P99 latency, active/waiting pools, timeouts, retries, auth/TLS errors, connection counts, and cluster load. Never attach full URIs or sensitive keys as metric labels to avoid high cardinality and data leaks. Log queries with sensitive parameters redacted.

## 10. A Cross-Environment Scenario

Suppose a Java service exposes an API reading orders from MongoDB and caching summaries in Redis:

```text
Development:
  - MongoDB/Redis via Compose with synthetic data
  - APP_MONGO_URI points to localhost when run from IDE
  - APP_REDIS_URI=redis://localhost:6379

Integration test:
  - Testcontainers spins up ephemeral MongoDB/Redis
  - Tests inject dynamic URIs/ports, create indexes and fixtures
  - Tests cover cache miss, cache hit, TTL, and Redis outage

Staging:
  - Dedicated URIs injected from secret store
  - TLS, auth, replica/cluster topology matching production
  - Tests failover and synthetic data sized like real distributions

Production:
  - Dedicated URIs/secrets, restricted permissions; backups and monitoring
  - MongoDB is source of truth for order state; Redis is cache only
  - Timeouts and pools tuned under live traffic
```

The `GET /orders/{id}` flow checks Redis first, falls back to MongoDB on miss, and refreshes the cache with a TTL. If Redis is unavailable, fallback must be defined; if MongoDB is unavailable, never serve overly stale cache entries for actions requiring authoritative state. Likewise, `PATCH /orders/{id}/status` must guard concurrent updates at the source store and handle cache invalidation after writing; a failed cache update does not mean the authoritative state failed to save.

Adopt Cassandra or Neo4j only where access patterns genuinely fit them. Whenever adding a new engine, update the configuration matrix, integration tests, migrations, credentials, observability, and recovery plans—never just drop in a dependency and URI.

## 11. Practice Exercise

A Java delivery-tracking system has three functions: storing current status in MongoDB, caching latest locations in Redis, and storing high-volume event history in Cassandra. A route-suggestion feature based on hub relationships is being evaluated with Neo4j.

**Tasks:**

1. Propose a configuration matrix for dev, CI, staging, and prod: endpoints, databases/keyspaces, TLS, accounts/permissions, pools, timeouts, and secret delivery.
2. In dev, the app runs from the IDE; in CI, the app runs inside a container. Specify suitable hostnames/URIs and explain why `localhost` cannot be reused everywhere.
3. Write an integration test verifying a written event can be queried by partition key; add a test handling disconnect and duplicate retries.
4. Explain the difference between a probe checking process health and a probe checking event-write readiness.
5. Identify prerequisites before enabling Neo4j in production: accounts, TLS, indexes/constraints, query plans, timeouts, and monitoring.

**Reference guidance:** dev can use local containers and synthetic data; CI injects dynamic URIs via Testcontainers and initializes dedicated schemas. Staging mirrors production auth/TLS and topology, while production enforces secret managers, scoped accounts, progressive rollouts, and monitoring. MongoDB `MongoClient`, Cassandra `CqlSession`, and Neo4j `Driver` follow application lifecycles; Redis clients/connections are managed accordingly. Event writes require an event ID to deduplicate retries, especially when timeouts leave commit status uncertain. Event-writer readiness should pass only when required write paths work or a durable buffer absorbs outages.

**Key takeaway:** proper NoSQL configuration means **right data target, right permissions, right connection lifecycle, and right failure behavior**. Dev must be easy to reproduce, tests must be isolated and exercise real queries, staging must validate deployment paths, and production must enforce secrets/TLS, resource bounds, telemetry, and rehearsed recovery procedures.

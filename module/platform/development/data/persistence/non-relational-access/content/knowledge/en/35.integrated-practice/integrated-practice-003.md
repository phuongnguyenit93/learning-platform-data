# Building Java Adapters with Shared Clients and Environment-Based Configuration

In this lab, you structure the NoSQL access layer so a Java application reuses clients with proper lifecycles, swaps configuration by environment, and keeps driver details encapsulated inside adapters. MongoDB, Redis, Cassandra, and Neo4j have different data models; the goal is to unify code organization and resource management while preserving each store's semantics.

Deliverables include a business-oriented access port, corresponding adapters, centralized client initialization, validated configuration, and a clean resource shutdown sequence. Examples use synchronous APIs and Java 17 syntax; imports are omitted. When integrating into a project, pin dependency and driver versions compatible with the target server environment.

## 1. Scenario and Lab Scope

Suppose a service needs to read course information by ID. Returned data includes course ID, title, and level. Development environments may use a small deployment, while test and production environments have distinct topologies, credentials, TLS settings, and resource limits.

A common anti-pattern creates a new client in every repository method:

```java
// Structure to replace.
public CourseView findCourse(String id) {
    try (MongoClient client = MongoClients.create(System.getenv("MONGO_URI"))) {
        // Query and map results.
        return loadCourse(client, id);
    }
}
```

This snippet closes the resource, yet recreates the client on every call. For drivers with connection pools, topology discovery, or background threads, this repeats initialization cost, inflates connection counts, and makes load behavior diverge sharply from a shared-client design. Reading config directly inside repositories also hinders testing and effective config governance.

The target design separates three responsibilities:

```text
Deployment environment
        |
        v
Read and validate configuration
        |
        v
Composition root: create client, check connectivity, build adapter
        |
        v
Business service --> CatalogReader --> Adapter --> Client/driver --> NoSQL
        |
        v
On shutdown: stop accepting work, drain in-flight work, close resources
```

The composition root is where the application is wired together, such as `main` or framework configuration beans. It decides which adapter is used and who owns closing the client.

## 2. Defining Ports Around Business Needs

Do not start with an interface exposing `execute(String query)` or `Object get(String key)`. Those leak driver details upward into services, lose type safety, and obscure usage contracts.

For this scenario, the port can be small:

```java
public record CourseView(String id, String title, String level) {
    public CourseView {
        if (id == null || id.isBlank()
                || title == null || title.isBlank()
                || level == null || level.isBlank()) {
            throw new IllegalArgumentException("Invalid course data");
        }
    }
}

public interface CatalogReader {
    Optional<CourseView> findById(String courseId);
}
```

The contract must state clearly:

- `courseId` must be non-blank; the service or adapter validates at the chosen boundary.
- `Optional.empty()` only means no course was found under current read conditions.
- Connection failures, timeouts, authorization errors, and corrupt data must never be turned into `Optional.empty()`.
- The method does not inherently promise cluster-wide latest reads. Consistency depends on the chosen configuration and read path.

This port serves one read operation with matching meaning across the exercise. It does not imply the four engines are interchangeable for arbitrary queries, transactions, or consistency guarantees. For instance, graph path queries and Cassandra partition-key queries must be modeled per their semantics when business features use them.

## 3. Identifying Which Objects Are Shared

"Sharing a client" does not mean every object obtained from the client can be shared across threads.

| Store and illustrative library | Objects typically reused | Objects or cases needing dedicated scope |
|---|---|---|
| MongoDB Java sync driver | `MongoClient`; database/collection handles | `ClientSession`, transaction state, and open cursors |
| Redis with Lettuce | `RedisClient`; connection for normal commands per library design | Connections for blocking commands, Pub/Sub, or stateful sequences like transactions require separate handling |
| Cassandra Java driver | `CqlSession`, `PreparedStatement` | Mutable builders; result sets and per-request state |
| Neo4j Java driver | `Driver` | `Session`, transactions, and unconsumed results scoped to a unit of work |

With Lettuce, sharing a connection for standard commands does not mean all usage patterns are semantically safe. For example, a blocking command can stall the pipeline on that connection; a `MULTI`/`EXEC` sequence must not interleave arbitrarily with unrelated requests. You do not need a connection pool merely because Redis is used; pick the connection model based on command types and load measurements.

"One shared client" usually means one instance per target configuration within an application process. If the application accesses two independent clusters or uses two distinct identities, two clients may be needed. Avoid global singletons that hide differing targets, permissions, or configurations.

## 4. Designing Environment-Based Configuration

### 4.1. Separating Deployment Config from Access Logic

An illustrative set of variables:

| Variable | Meaning | Examples or notes |
|---|---|---|
| `APP_ENV` | Environment name | `dev`, `test`, `staging`, `prod` |
| `DATA_BACKEND` | Selected adapter | `mongodb`, `redis`, `cassandra`, `neo4j` |
| `MONGO_URI` | MongoDB URI | May contain sensitive credentials; never log verbatim |
| `MONGO_DATABASE` | Target database | Explicitly authorized name |
| `MONGO_POOL_MAX` | MongoDB pool limit | Positive integer, sized alongside app instance count |
| `MONGO_CONNECT_TIMEOUT_MS` | Connection establish timeout | Distinct from server selection timeout |
| `MONGO_SELECTION_TIMEOUT_MS` | Server selection timeout | Must fit inside request latency budget |
| `REDIS_URI` | Redis address for chosen mode | Standalone URI does not magically configure Cluster |
| `REDIS_MODE` | Redis topology | Distinguish standalone, Sentinel, and Cluster |
| `REDIS_COMMAND_TIMEOUT_MS` | Client-configured command timeout | Does not prove a timed-out command never executed |
| `CASSANDRA_CONTACT_POINTS` | Initial contact points | Address list with well-defined format |
| `CASSANDRA_LOCAL_DC` | Client local datacenter | Must match actual topology |
| `CASSANDRA_KEYSPACE` | Target keyspace | Create schemas via separate migration process |
| `NEO4J_URI` | URI and routing mode | Matches topology and TLS |
| `NEO4J_DATABASE` | Neo4j database | Explicitly set in multi-database deployments |
| Auth variables or secret references | Access identity | Retrieved via environment secret management |

Do not force all drivers onto a single `POOL_SIZE` or `TIMEOUT_MS` variable and apply them mechanically. Each driver manages connections and timeouts differently. Shared config should hold only genuinely shared settings, keeping backend-specific settings separate.

Only read and validate variables for the selected backend. A service running MongoDB does not need a Neo4j password to boot. Conversely, when Neo4j is selected, missing required config must fail startup explicitly.

### 4.2. Example MongoDB Config Reader

```java
record MongoConfig(
        String uri,
        String database,
        int maxPoolSize,
        int connectTimeoutMs,
        int selectionTimeoutMs) {

    // Default record toString() would expose sensitive URI details.
    @Override
    public String toString() {
        return "MongoConfig[uri=<redacted>, database=" + database
                + ", maxPoolSize=" + maxPoolSize
                + ", connectTimeoutMs=" + connectTimeoutMs
                + ", selectionTimeoutMs=" + selectionTimeoutMs + "]";
    }
}

final class EnvConfig {
    static String required(Map<String, String> env, String name) {
        String value = env.get(name);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing configuration: " + name);
        }
        return value;
    }

    static int positiveInt(Map<String, String> env, String name) {
        String raw = required(env, name);
        try {
            int value = Integer.parseInt(raw.trim());
            if (value <= 0) {
                throw new NumberFormatException();
            }
            return value;
        } catch (NumberFormatException invalid) {
            // Do not include raw value in configuration error messages.
            throw new IllegalArgumentException(
                    "Configuration must be a positive integer: " + name);
        }
    }

    static MongoConfig mongo(Map<String, String> env) {
        return new MongoConfig(
                required(env, "MONGO_URI"),
                required(env, "MONGO_DATABASE"),
                positiveInt(env, "MONGO_POOL_MAX"),
                positiveInt(env, "MONGO_CONNECT_TIMEOUT_MS"),
                positiveInt(env, "MONGO_SELECTION_TIMEOUT_MS"));
    }
}
```

This is baseline validation. Real projects need checks for valid environment names, supported backends, infrastructure bounds, URI syntax, and relationships between timeouts. Do not pick arbitrary numeric bounds and assume they are optimal operational settings.

Environment names must not silently alter business semantics. For instance, do not let `prod` silently apply different unmonitored retries, or let `test` skip all auth/TLS checks and then claim operational config has been verified. Intentional differences must be declared and tested.

### 4.3. Never Log Secrets Alongside Regular Config

URIs, passwords, and tokens can leak through `toString`, exception messages, debug logs, or config endpoints. Redacting at the config layer is one step, yet driver logs and error handlers must also be checked.

Never commit live sample passwords. Config examples should use placeholders or secret names. In labs, environment variables can be injected at process startup; in production, use the platform's secret manager. Secret rotation must also be designed: not all clients reload credentials automatically when environment variables change.

## 5. MongoDB Adapter: Accept a Collection, Never Create the Client

Document structure for the exercise:

```json
{
  "_id": "java-nosql-01",
  "title": "Java và truy cập NoSQL",
  "level": "intermediate"
}
```

The adapter receives an externally created handle:

```java
final class MongoCatalogReader implements CatalogReader {
    private final MongoCollection<Document> courses;

    MongoCatalogReader(MongoCollection<Document> courses) {
        this.courses = Objects.requireNonNull(courses);
    }

    @Override
    public Optional<CourseView> findById(String courseId) {
        requireCourseId(courseId);
        Document doc = courses.find(Filters.eq("_id", courseId)).first();
        if (doc == null) {
            return Optional.empty();
        }
        return Optional.of(new CourseView(
                doc.getString("_id"),
                doc.getString("title"),
                doc.getString("level")));
    }

    private static void requireCourseId(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("courseId is required");
        }
    }
}
```

The adapter does not read `System.getenv`, create `MongoClient`, or close the client after a read. If data has wrong field types or missing required fields, errors must surface; do not turn corrupt documents into non-existent courses.

Read concern, read preference, and operation timeouts must be chosen per the service contract. Reusing a shared collection handle does not automatically select the right consistency level for you.

## 6. Initialize Once and Define Resource Ownership

A runtime wrapper can bundle the adapter with its corresponding close action:

```java
final class CatalogRuntime implements AutoCloseable {
    private final CatalogReader reader;
    private final AutoCloseable resources;

    CatalogRuntime(CatalogReader reader, AutoCloseable resources) {
        this.reader = Objects.requireNonNull(reader);
        this.resources = Objects.requireNonNull(resources);
    }

    CatalogReader reader() {
        return reader;
    }

    @Override
    public void close() throws Exception {
        resources.close();
    }
}
```

MongoDB factory example:

```java
static CatalogRuntime openMongo(MongoConfig cfg) {
    MongoClientSettings settings = MongoClientSettings.builder()
            .applyConnectionString(new ConnectionString(cfg.uri()))
            .applyToConnectionPoolSettings(pool ->
                    pool.maxSize(cfg.maxPoolSize()))
            .applyToSocketSettings(socket -> socket.connectTimeout(
                    cfg.connectTimeoutMs(), TimeUnit.MILLISECONDS))
            .applyToClusterSettings(cluster -> cluster.serverSelectionTimeout(
                    cfg.selectionTimeoutMs(), TimeUnit.MILLISECONDS))
            .build();

    MongoClient client = MongoClients.create(settings);
    try {
        MongoDatabase database = client.getDatabase(cfg.database());
        database.runCommand(new Document("ping", 1));

        CatalogReader reader = new MongoCatalogReader(
                database.getCollection("course_catalog"));
        return new CatalogRuntime(reader, client::close);
    } catch (RuntimeException | Error startupFailure) {
        try {
            client.close();
        } catch (RuntimeException closeFailure) {
            startupFailure.addSuppressed(closeFailure);
        }
        throw startupFailure;
    }
}
```

The builder order here is intentional: parse the URI first, then apply explicit values from application config. If the same option appears in both URI and code, know which wins and enforce one clear policy. Do not let each adapter apply a different precedence order.

`ping` catches some connectivity and authentication errors at startup; it does not prove the target collection exists, the account holds business permissions, indexes are right, or queries meet performance requirements. Those checks belong to their own scopes.

Failure paths during initialization must also close already opened resources. In this example, if `ping` fails, the client closes before the exception propagates. Close failures are attached as suppressed rather than masking the original startup cause.

### 6.1. Using the Runtime in the Application

For short-lived CLI programs, the scope can be:

```java
public static void main(String[] args) throws Exception {
    Map<String, String> env = System.getenv();
    MongoConfig config = EnvConfig.mongo(env);

    try (CatalogRuntime runtime = openMongo(config)) {
        Optional<CourseView> course = runtime.reader().findById("java-nosql-01");
        // Only display business data authorized for output.
        course.ifPresent(view -> System.out.println(view.title()));
    }
}
```

This is a short-lived task example. For web servers, the runtime must live as long as the server itself. Do not put it in a `try` block that exits immediately after starting an async server, or the client will close while the server still accepts requests.

When using a dependency injection framework, create the client in an appropriate singleton scope, inject it into adapters, and configure bean destruction. Pick a single owner responsible for closing; avoid registering manual shutdown hooks while also letting multiple beans close the same resource independently.

Shutdown order should be: stop accepting new work, wait for or gracefully finish in-flight work within budget, then close sessions/connections/clients. Closing clients prematurely causes in-flight request failures that are hard to distinguish from database outages.

## 7. Switching to Redis While Preserving Proper Lifecycle

For the exercise, each course is represented as a Redis hash:

```text
key: catalog:course:java-nosql-01
fields:
  title = Java và truy cập NoSQL
  level = intermediate
```

Illustrative adapter for normal commands over a Lettuce `StatefulRedisConnection<String, String>`:

```java
final class RedisCatalogReader implements CatalogReader {
    private final StatefulRedisConnection<String, String> connection;

    RedisCatalogReader(StatefulRedisConnection<String, String> connection) {
        this.connection = Objects.requireNonNull(connection);
    }

    @Override
    public Optional<CourseView> findById(String courseId) {
        if (courseId == null || courseId.isBlank()) {
            throw new IllegalArgumentException("courseId is required");
        }

        Map<String, String> fields = connection.sync()
                .hgetall("catalog:course:" + courseId);
        if (fields.isEmpty()) {
            return Optional.empty();
        }
        return Optional.of(new CourseView(
                courseId, fields.get("title"), fields.get("level")));
    }
}
```

In this schema, valid hashes always have all required fields. If data exists but lacks fields, constructing `CourseView` triggers a data error. If distinguishing missing keys from another business state is needed, design the schema and contract accordingly.

The composition root creates `RedisClient`, sets timeouts, opens the connection, and injects the connection into the adapter. On shutdown, close the connection first, then shut down the client. If externally shared `ClientResources` are supplied, define clearly who owns and shuts them down; do not assume every client has permission to shut them down.

A standalone factory must never be blindly reused for Redis Cluster. Cluster requires its own client and topology configuration; Sentinel likewise needs primary discovery configured for its model. If `REDIS_MODE` is not yet supported in the implementation, the factory must reject it rather than silently connecting directly to a single node.

Shared normal connections must be tested under load and queue limits. If adding blocking operations, Pub/Sub, or multi-command transactions, provision suitable resources and scope them separately.

## 8. Cassandra: Reuse Session and Prepare Statements Once

Illustrative schema using `course_id` as partition key:

```cql
CREATE TABLE course_catalog (
    course_id text PRIMARY KEY,
    title text,
    level text
);
```

Keyspace and replication settings belong to schema/deployment workflows. Never let every application instance create or alter schemas during normal startup.

```java
final class CassandraCatalogReader implements CatalogReader {
    private final CqlSession session;
    private final PreparedStatement selectById;

    CassandraCatalogReader(CqlSession session) {
        this.session = Objects.requireNonNull(session);
        this.selectById = session.prepare(
                "SELECT course_id, title, level "
                + "FROM course_catalog WHERE course_id = ?");
    }

    @Override
    public Optional<CourseView> findById(String courseId) {
        if (courseId == null || courseId.isBlank()) {
            throw new IllegalArgumentException("courseId is required");
        }
        BoundStatement statement = selectById.bind(courseId);
        Row row = session.execute(statement).one();
        if (row == null) {
            return Optional.empty();
        }
        return Optional.of(new CourseView(
                row.getString("course_id"),
                row.getString("title"),
                row.getString("level")));
    }
}
```

With the Cassandra driver API shown here, `CqlSession` is shared; prepared statements are also reusable. Each call creates a bound statement holding its own parameters. Never share a mutable builder and mutate parameters across concurrent requests.

The composition root configures contact points, local datacenter, keyspace, TLS, authentication, and driver settings. Sessions must close on application shutdown. If opening the session succeeds but adapter creation or statement preparation fails, the factory must close that session.

Consistency levels and query timeouts should be placed in explicit policies or execution profiles. Never lower consistency levels in test environments and then treat those results as evidence of production behavior. A partition-key query passing at replication factor 1 does not verify quorum behavior on a multi-replica cluster.

## 9. Neo4j: Share Driver, Scope Sessions per Unit of Work

The exercise graph model has `Course` nodes with properties `courseId`, `title`, and `level`. Schema constraints must enforce `courseId` uniqueness per the deployment so ID lookups maintain single-course semantics.

```java
final class Neo4jCatalogReader implements CatalogReader {
    private final Driver driver;
    private final String database;

    Neo4jCatalogReader(Driver driver, String database) {
        this.driver = Objects.requireNonNull(driver);
        this.database = Objects.requireNonNull(database);
    }

    @Override
    public Optional<CourseView> findById(String courseId) {
        if (courseId == null || courseId.isBlank()) {
            throw new IllegalArgumentException("courseId is required");
        }

        SessionConfig config = SessionConfig.builder()
                .withDatabase(database)
                .withDefaultAccessMode(AccessMode.READ)
                .build();

        try (Session session = driver.session(config)) {
            return session.executeRead(tx -> {
                Result result = tx.run(
                        "MATCH (c:Course {courseId: $id}) "
                        + "RETURN c.courseId AS id, "
                        + "c.title AS title, c.level AS level",
                        Map.of("id", courseId));

                if (!result.hasNext()) {
                    result.consume();
                    return Optional.empty();
                }

                org.neo4j.driver.Record row = result.single();
                CourseView view = new CourseView(
                        row.get("id").asString(),
                        row.get("title").asString(),
                        row.get("level").asString());
                return Optional.of(view);
            });
        }
    }
}
```

The driver is shared, while sessions are method-scoped and closed via `try-with-resources`. Results are mapped to Java objects inside the callback; never return `Result` or transactions outside after the session closes. `single()` also catches multiple-row anomalies instead of silently taking the first row when data violates the contract.

The composition root creates `Driver` with appropriate URI and credentials, optionally calls `verifyConnectivity()` for an initial check, and closes the driver on shutdown. Connectivity verification does not replace checking permissions on the target database, constraints, or business queries.

URIs must reflect topology: routed schemes and direct connections behave differently. When business logic needs causal read-after-write across sessions, add bookmark management per contract. Sharing a single driver does not automatically place all sessions into the same causal chain.

## 10. Factory Initializes Only the Selected Backend

A composition root can select an adapter from a normalized and validated setting:

```text
DATA_BACKEND=mongodb   -> read MongoConfig     -> open MongoClient
DATA_BACKEND=redis     -> read RedisConfig     -> open proper Redis client
DATA_BACKEND=cassandra -> read CassandraConfig -> open CqlSession
DATA_BACKEND=neo4j     -> read Neo4jConfig     -> open Driver
other values           -> report configuration error and refuse startup
```

Each factory returns a runtime containing `CatalogReader` and the corresponding resource owner. Backend selection does not live inside each `findById` method. The backend is selected once at startup unless the application explicitly requires dynamic switching.

Never initialize all four clients and use only one. That opens unnecessary connections, pulls in unneeded secrets, and couples application health to systems not in the active path.

If the architecture genuinely uses multiple stores concurrently, name roles explicitly—such as `catalogReader`, `sessionCache`, `activityStore`, or `recommendationGraph`. They can coexist without forcing everything behind a single generic CRUD port.

## 11. Adding Write Paths Without Hiding Semantics

This lab focuses on client lifecycles and config, so a read port keeps examples concise. When adding writes, also define:

- Is the operation create-only, full replace, or partial update?
- How are duplicate IDs handled?
- Which version or condition prevents lost updates?
- Are retries safe, and what is the idempotency key scope?
- At what level are outcomes acknowledged; can timeouts leave outcomes unknown?
- Is atomicity needed on one document, one key, one partition, or multiple entities?

A `save` method does not create identical guarantees across MongoDB, Redis, Cassandra, and Neo4j. If business logic demands multi-entity transactions, state the concrete contract and verify that the target adapter satisfies it.

In particular, never place external side effects like sending emails or calling payment gateways inside driver-retried transaction callbacks without deduplication. Proper client lifecycles manage resources; transaction correctness and retries still require explicit design.

## 12. Verifying the Lab

### 12.1. Validate Configuration Before Opening Resources

With pure config-parsing functions, test meaningful cases:

| Input | Expectation |
|---|---|
| Missing required variable for selected backend | Report exact variable name, do not open client |
| Numeric value is zero, negative, or non-numeric | Reject configuration |
| Unsupported backend | Reject, do not silently fall back to another backend |
| Missing config for unselected backends | Does not block startup |
| Config contains URI with credentials | Logs and messages do not leak sensitive values |

You do not need a running database to test numeric parsing. Passing `Map<String, String>` into config readers makes unit testing independent of host environment variables.

### 12.2. Verify Adapter Integration

For the selected backend, create schemas and sample data per test procedures, then verify:

1. Existing ID returns the exact `CourseView`.
2. Non-existent ID returns `Optional.empty()`.
3. Data missing required fields is flagged per policy.
4. Invalid permissions or unreachable database throws access errors rather than masquerading as missing data.
5. Repeated calls do not create additional clients per request.
6. Concurrent calls do not unsafely share sessions or per-request state.
7. Partial initialization failures release any already opened resources.
8. Proper shutdown sequence leaves no application-owned resources open.

Do not rely on an instantaneous connection count to assert a single client exists. Pools and topologies legitimately open multiple connections. Track factory invocations, created resource counts, and actual connection metrics under load for a complete picture.

### 12.3. Verify Deployment Configuration

An address-reachable seed URI is insufficient for topology-discovering drivers. From the application's network location, verify advertised or routed addresses, DNS, TLS certificates, datacenters, and target database/keyspace permissions.

In multi-node deployments, test node loss or role failover to verify the shared client refreshes topology properly. Single-node environments only prove single-node integration; they do not verify failover, quorum, or replication lag.

Do not assume sharing a client means pool sizing is optimal. Total connections depend on app instance count, target server count, driver type, and workload. Measure pool wait time, latency, timeouts, queued operations, and server resources before tuning.

## 13. Anti-Patterns to Catch in Code Reviews

| Code smell | Consequence | Fix |
|---|---|---|
| `new client` inside every repository method | Repeated initialization and connection pressure | Move to composition root, inject resources |
| Adapter reads env vars in scattered places | Fragmented config, hard to test | Read and validate once into typed config objects |
| Global Neo4j `Session` | Requests share state unsafely | Share `Driver`, scope sessions per unit of work |
| Shared MongoDB `ClientSession` across threads | Overlapping transactions and session states | Scope sessions per unit of work |
| Redis shares one connection for every command type | Blocking commands or protocol state affects other requests | Separate by semantics and measure behavior |
| Cassandra re-prepares statements per request | Repeated overhead and messy statement tracking | Prepare at suitable scope, bind parameters per call |
| Catching all exceptions and returning empty | Blurs missing data vs. infrastructure failures | Preserve or translate failures with clear causes |
| Printing full config on startup | Leaks secrets into logs | Log safe summaries and redacted values only |
| Initializing every backend | Opens unneeded resources and adds failure points | Initialize only backends with active roles |
| No clear owner for closing resources | Leaks or premature closing mid-flight | Establish a single lifecycle owner |

## 14. Lab Deliverables

Complete one backend first, then implement a second if comparing. For each backend, deliver:

- Business port and contract covering empty results, errors, and read consistency.
- Adapter accepting only needed handles/resources, without reading environment variables itself.
- Typed and validated configuration with no secrets in source code or logs.
- Composition root creating one client per target configuration and handling partial startup failures.
- Ordered shutdown sequence closing application-owned resources.
- Test evidence covering configuration, reads, infrastructure failures, concurrency, and lifecycle.

Acceptance criteria: services call the business port without managing drivers; resources have clear owners; switching environment configuration requires no query code changes; and topology, consistency, and transaction limitations remain accurately reflected in adapter contracts.
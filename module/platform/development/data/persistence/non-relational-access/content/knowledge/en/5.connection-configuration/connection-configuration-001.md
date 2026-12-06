# Connection Addresses, Databases, Keyspaces, and Credentials

> **Chapter:** Connection and Configuration  
> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`  
> **Context:** Java applications accessing document, key-value, wide-column, and graph NoSQL data stores via MongoDB, Redis, Cassandra, and Neo4j. This lesson shows how to correctly specify the **connection address**, **target data scope**, **access identity**, and **secure transport channel** before writing read/write operations.

A syntactically valid `find` or `GET` command can still return the wrong data if the application connects to the wrong environment, selects the wrong database, accesses the wrong keyspace, or authenticates with an account that has inappropriate permissions. Therefore, connection configuration must be a **verifiable contract**, from development through production.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between **endpoint/topology**, **database/keyspace/namespace**, **principal**, and **access permissions**; avoid using a single generic "database" term for all four products.
2. Read connection URIs, contact points, driver options, and TLS configurations for MongoDB, Redis, Cassandra, and Neo4j.
3. Initialize Java clients with the appropriate lifecycle, verify connectivity, and close resources properly.
4. Provide credentials via environment variables or a secret manager instead of source code; understand TLS requirements and least privilege.
5. Isolate common configuration errors: wrong DNS/port, wrong database or keyspace, wrong authentication database, missing local datacenter, reading the wrong Redis logical DB, missing permissions, and invalid certificates.
6. Test that the application is genuinely working against the intended cluster and data, including after failover or configuration changes.

## 2. Four Components of a Connection Configuration

A configuration needs to answer four independent questions:

| Component | Question | Example |
| --- | --- | --- |
| **Address and topology** | Which server/cluster to connect to, using what protocol and port? | MongoDB DNS SRV, Redis Cluster, Cassandra contact point list, Neo4j routing URI |
| **Data scope** | Which database, keyspace, key prefix, or graph database to read/write? | MongoDB `orders`, Cassandra `commerce`, Redis `orders:prod:*`, Neo4j `commerce` |
| **Credentials** | Which identity is proven to the server? | Username/password, SCRAM, token, or another mechanism supported by the deployment |
| **Secure transport and permissions** | How is data protected in transit, and what is the account allowed to do? | TLS, trusted CA, read/write role scoped to the required namespace |

These components are related, yet **not interchangeable**. Successful authentication does not mean the account has permission to query a collection or keyspace. Selecting the right database does not mean the server belongs to the production environment. Enabling TLS while disabling certificate validation still fails to verify the server's identity.

### Connection Setup Flow Diagram

```mermaid
flowchart TD
    A[Java application starts] --> B[Load environment configuration]
    B --> C[Validate environment name and namespace]
    C --> D[Resolve endpoint and select protocol]
    D --> E[TLS and certificate verification]
    E --> F[Authenticate identity]
    F --> G[Verify permissions on target namespace]
    G --> H[Initialize reusable client or pool]
    H --> I[Readiness check with a safe operation]
    I --> J[Execute reads and writes per contract]
```

In real deployments, a driver may instantiate the client object before establishing a physical connection; therefore, successful instantiation **does not prove** that the endpoint is ready or the credentials are valid. To verify, you must execute an appropriate check command.

## 3. Database and Namespace Differences Across the Four Systems

| Technology | Connection Unit | Logical Data Unit | Target Selection in Application | Things to Watch Out For |
| --- | --- | --- | --- | --- |
| **MongoDB** (document) | Replica set/sharded deployment via URI | Database → collection → document | `client.getDatabase("orders").getCollection("purchases")` | `authSource` (authentication database) can **differ** from the read/write database |
| **Redis** (key-value) | Redis standalone, Sentinel, or Cluster | Keys in a logical database; prefixes are a grouping convention | `SELECT n` in standalone if supported; keys like `orders:prod:42` | Redis Cluster only supports **logical database 0**; a prefix **is not** an authorization boundary |
| **Cassandra** (wide-column) | Cassandra cluster via CQL native protocol, contact points | Keyspace → table → partition/row | `session` with a default keyspace or fully qualified CQL `keyspace.table` | A keyspace defines replication; a contact point **does not** solely determine where data lives |
| **Neo4j** (graph) | Neo4j server/cluster via Bolt, optionally with routing | Graph database → nodes/relationships | `SessionConfig.forDatabase("commerce")` | Routing URI and database name are two separate choices; the database may need to be created beforehand |

**Rule:** Only allow access to configured and authorized namespaces. Do not take unvalidated database names, keyspaces, or key prefixes from user input and use them to select where data is stored. A namespace name is not a per-tenant authorization mechanism; separate access controls must be enforced.

### 3.1. Two Types of "Database" That Are Easily Confused

- MongoDB: A database contains collections; a URI may include a default database name, yet Java code can still call `getDatabase("anotherDb")` if the account is permitted. The **authentication database** is specified via `authSource` (or the mechanism/URI default), and is not necessarily where business data is stored.
- Redis: "DB 0/1/2" are logical databases inside a standalone server, not equivalent to a MongoDB database or a Cassandra keyspace. Redis Cluster does not allow using `SELECT` to switch to another DB; data must be grouped via key naming and an appropriate cluster model.
- Cassandra: A keyspace defines the namespace for tables along with the replication strategy. Switching keyspaces changes the CQL target namespace, **not** an independent server.
- Neo4j: A single DBMS can host multiple graph databases; the application selects the database per session. A network connection may be routed to different cluster members.

## 4. Environment-Specific Configuration Pattern

Define one logical configuration per environment to avoid mixing endpoints and data scopes. Illustrative example (values are not real reachable addresses):

```yaml
storage:
  environment: production
  mongodb:
    uri: "${MONGODB_URI}"
    database: "orders"
    authDatabase: "admin"
  redis:
    uri: "${REDIS_URI}"
    keyPrefix: "orders:prod:"
    logicalDatabase: 0
  cassandra:
    contactPoints: "${CASSANDRA_CONTACT_POINTS}"
    localDatacenter: "dc1"
    keyspace: "commerce"
  neo4j:
    uri: "${NEO4J_URI}"
    database: "commerce"
```

This is a **custom application-defined configuration schema**, not a standard file automatically read by all four Java drivers. The application must map those fields into each driver's API. The `${...}` syntax merely illustrates placeholders substituted by the configuration/deployment system and is not guaranteed to be resolved automatically by every Java library.

Values should be validated immediately at startup:

- `environment` belongs to the allowed set; production only uses endpoints provisioned for production.
- Database/keyspace/prefix is non-empty and follows naming conventions; do not silently fall back to the driver's default database name.
- Secrets and TLS endpoints are well-formed; URIs do not contain un-percent-encoded passwords if the provider allows embedding passwords in URIs.
- Timeouts, pool sizes, and retry limits are declared; the app fails clearly when required configuration is missing.
- Accounts have only the necessary permissions and are separated among read-only, writer, and admin/migration roles if required.

**Do not commit files containing real credentials, private keys, or tokens.** Use the platform's secret manager, runtime-injected environment variables, or an identity mechanism supported by the driver/server. With environment variables, remember that securing access to the host, process, and deployment system remains critical.

## 5. MongoDB: URI, Target Database, and Authentication Database

### 5.1. MongoDB Addresses

Two common URI formats:

```text
mongodb://db1.example.internal:27017,db2.example.internal:27017,db3.example.internal:27017/?replicaSet=rs0
mongodb+srv://cluster.example.net/?retryWrites=true&w=majority
```

- `mongodb://` typically lists one or more host/port pairs; replica set and TLS settings depend on the deployment.
- `mongodb+srv://` uses DNS SRV to discover hosts and may read TXT options; the driver version supports SRV lookups. SRV URIs enable TLS by default per driver rules, though a valid trust store/certificate is still required.
- `/orders` in the URI can specify the default/authentication database depending on configuration. Applications should still call `getDatabase("orders")` explicitly.
- The `authSource=admin` option specifies the authentication database for standard username/password mechanisms; it does not mean business collections reside in `admin`.
- Timeout, read/write concern, server selection, and pool parameters affect failover capability and read/write behavior; they do not replace namespace checks.

Example environment-based configuration:

```text
MONGODB_URI=mongodb+srv://cluster.example.net/?retryWrites=true&w=majority
MONGODB_DATABASE=orders
MONGODB_AUTH_DB=admin
MONGODB_USER=orders_app
MONGODB_PASSWORD=<secret-injected-by-runtime>
```

Do not put real passwords in examples, logs, or error messages. When credentials must be placed in a URI, special characters must be properly percent-encoded; a less error-prone approach is configuring credentials via the driver API.

### 5.2. Java Sync Driver: Selecting the Right Database

```java
import com.mongodb.ConnectionString;
import com.mongodb.MongoClientSettings;
import com.mongodb.MongoCredential;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoDatabase;
import org.bson.Document;

import java.util.concurrent.TimeUnit;

String uri = requireEnv("MONGODB_URI");
String databaseName = requireEnv("MONGODB_DATABASE");
String authDatabase = requireEnv("MONGODB_AUTH_DB");
String username = requireEnv("MONGODB_USER");
char[] password = requireEnv("MONGODB_PASSWORD").toCharArray();

MongoCredential credential =
    MongoCredential.createCredential(username, authDatabase, password);

MongoClientSettings settings = MongoClientSettings.builder()
    .applyConnectionString(new ConnectionString(uri))
    .credential(credential)
    .applyToClusterSettings(builder ->
        builder.serverSelectionTimeout(5, TimeUnit.SECONDS))
    .build();

try (MongoClient mongoClient = MongoClients.create(settings)) {
    MongoDatabase database = mongoClient.getDatabase(databaseName);

    // Run a real command to verify connectivity/authentication.
    database.runCommand(new Document("ping", 1));

    var orders = database.getCollection("orders");
    long matching = orders.countDocuments(
        new Document("status", "PAID")
    );
    // Do not log full connection details or credentials.
}
```

`requireEnv` is an application-written helper: it throws an error when an environment variable is missing/empty. In long-running services, you typically initialize **one `MongoClient` and reuse it** throughout the application lifecycle because the driver manages the connection pool; do not create a new client per HTTP request. The `try` example above illustrates the initialization/shutdown lifecycle of a test application.

**Note:** `countDocuments` can be expensive on large collections; it only illustrates an operation against the data target. For readiness checks, a `ping` command or a lightweight check defined by the service contract is more appropriate. If you need to verify collection read permissions, use a bounded, authorized query.

## 6. Redis: Endpoint, Logical DB, and Key Prefix

### 6.1. URIs and Topology Selection

```text
redis://redis.example.internal:6379/0
rediss://redis.example.internal:6380/0
```

- `redis://` is TCP without requiring TLS from the URI; `rediss://` uses TLS by convention across supporting clients.
- With ACLs, Redis can authenticate with **username/password**; some older configurations use only a password. Do not assume all Redis deployments share the same authentication mechanism.
- `/0` represents logical DB 0 on connections where the driver supports it. With **Redis Cluster**, only DB 0 is supported; use a cluster-aware client configuration to track topology and handle `MOVED`/`ASK` redirects.
- With **Sentinel**, the client must be configured with Sentinel endpoints and the master name to discover the current master. Sentinel, Cluster, and standalone are distinct connection modes; do not supply a single endpoint and expect the client to infer the topology automatically.

### 6.2. Java with Lettuce in Standalone Mode

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.api.StatefulRedisConnection;

String redisUriText = requireEnv("REDIS_URI");
// Example value from secret manager: rediss://.../0
RedisURI redisUri = RedisURI.create(redisUriText);

RedisClient redisClient = RedisClient.create(redisUri);
try {
    try (StatefulRedisConnection<String, String> connection =
             redisClient.connect()) {

        String response = connection.sync().ping();
        if (!"PONG".equals(response)) {
            throw new IllegalStateException("Redis ping failed");
        }

        // Key prefix is an application convention.
        String key = requireEnv("REDIS_KEY_PREFIX") + "session:42";
        connection.sync().setex(key, 300, "example-value");
        String value = connection.sync().get(key);
    }
} finally {
    redisClient.shutdown();
}
```

In server applications, **`RedisClient` is reused** and connections are managed according to the workload. Lettuce can share a single connection across many regular commands, whereas stateful operations (transactions, blocking commands, pub/sub) require appropriate connection design. Do not shut down the client after each request.

### 6.3. A Prefix Is Neither a Database Nor Authorization

Suppose there are two groups of keys:

```text
orders:prod:order:104
orders:test:order:104
```

If both reside in DB 0 of the same Redis server, they are separated solely by name. A bug in prefix concatenation can cause the test environment to overwrite production data. A different prefix also **does not block access** if ACLs do not restrict key patterns.

Do the following in parallel:

1. Use separate Redis instances/clusters and credentials per environment where appropriate.
2. Centralize key construction in a single helper, validate prefixes, and restrict permissions via Redis ACLs (e.g., key patterns) as needed.
3. With Redis Cluster, multi-key operations typically require keys to belong to the same **hash slot**; consider hash tags such as `order:{104}:meta` and `order:{104}:items` if correlated operations are genuinely required, while analyzing the risk of hot-spotting a single slot.
4. Choose TTL, eviction policy, and persistence according to the data contract; a successful `PING` does not prove that written data will survive a crash.

If the goal is caching, prefixes help organization. If Redis is a critical data store, corresponding durability mechanisms and failover verification are required.

## 7. Cassandra: Contact Points, Local Datacenter, Keyspace, and CQL Credentials

### 7.1. A Contact Point Is Not the Sole Location of Data

Cassandra distributes partitions across multiple replicas according to the keyspace's replication strategy. The Java driver uses contact points to discover topology, then selects a coordinator based on its load-balancing policy, datacenter, and consistency level.

Basic parameters:

```text
CASSANDRA_HOST=cassandra-1.example.internal
CASSANDRA_PORT=9042
CASSANDRA_LOCAL_DC=dc1
CASSANDRA_KEYSPACE=commerce
CASSANDRA_USER=commerce_app
CASSANDRA_PASSWORD=<secret-injected-by-runtime>
```

- **Port 9042** is the commonly used CQL native protocol port; obtain the actual port from the deployment.
- **`localDatacenter`** affects node selection and routing. A wrong DC name can cause connections to fail or behave unexpectedly.
- **Keyspace** defines the table namespace and replication. Keyspaces/tables must be created beforehand through an appropriate schema migration/DBA process; selecting a keyspace does not create it.
- An application may specify the fully qualified name `commerce.orders_by_customer` instead of relying on a default keyspace, but it must be consistent to avoid querying the wrong location.
- With managed Cassandra services or different Apache Cassandra versions, TLS/authentication syntax and driver configuration must be adjusted per the provider.

### 7.2. Java with Cassandra Java Driver 4

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.CqlIdentifier;

import java.net.InetSocketAddress;

String host = requireEnv("CASSANDRA_HOST");
int port = Integer.parseInt(requireEnv("CASSANDRA_PORT"));
String localDc = requireEnv("CASSANDRA_LOCAL_DC");
String keyspace = requireEnv("CASSANDRA_KEYSPACE");

try (CqlSession session = CqlSession.builder()
        .addContactPoint(new InetSocketAddress(host, port))
        .withLocalDatacenter(localDc)
        .withAuthCredentials(
            requireEnv("CASSANDRA_USER"),
            requireEnv("CASSANDRA_PASSWORD"))
        .withKeyspace(CqlIdentifier.fromCql(keyspace))
        .build()) {

    var prepared = session.prepare(
        "SELECT order_id FROM orders_by_customer " +
        "WHERE customer_id = ? LIMIT 1"
    );

    // UUID customerId is obtained from a valid business context.
    var rows = session.execute(prepared.bind(customerId));
    var firstRow = rows.one();
}
```

`customerId` is a `UUID` variable provided by the caller; `requireEnv` is an application-defined helper. The `orders_by_customer` table must exist and the query must match the actual table's partition key. In production, multiple contact points or a managed service's discovery/specialized mechanism are typically configured; TLS and trust chain configuration must match the actual cluster.

**Key takeaway:** `CqlSession` is a **heavyweight, reusable, thread-safe** object by driver API design. Do not create a new session per request. Connection pool, request timeout, TLS, and retry settings should be centralized in the bootstrap/driver configuration layer rather than letting business code manually assemble connection strings.

## 8. Neo4j: Routing URI, Database, and Graph Access Permissions

The Neo4j Java Driver uses the Bolt protocol. Two URI schemes should be distinguished:

```text
neo4j+s://graph.example.internal:7687
bolt+s://graph-node.example.internal:7687
```

- `neo4j://` is routing mode, suitable when the driver needs to discover topology; `bolt://` is a direct connection to the specified endpoint.
- The `+s` suffix requires TLS with a certificate verified by a trusted CA, whereas `+ssc` accepts self-signed certificates under the corresponding mode. In production, prefer TLS configurations that verify server identity.
- Select a specific database via `SessionConfig.forDatabase("commerce")`; hostname/port **do not** carry enough information to select a graph database.
- Routing selects servers by query type, but it does not replace proper session/transaction usage or guarantee snapshots across multiple requests.
- `neo4j+s://` does not create new databases; databases/roles must be provisioned beforehand according to the operational model.

### Java Driver: Long-Lived Driver, Short-Lived Session

```java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

String uri = requireEnv("NEO4J_URI");
String databaseName = requireEnv("NEO4J_DATABASE");

try (Driver driver = GraphDatabase.driver(
        uri,
        AuthTokens.basic(
            requireEnv("NEO4J_USER"),
            requireEnv("NEO4J_PASSWORD")))) {

    // Verifies connectivity and authentication.
    driver.verifyConnectivity();

    try (Session session = driver.session(
            SessionConfig.forDatabase(databaseName))) {

        long result = session.executeRead(tx ->
            tx.run("RETURN 1 AS ok")
                .single()
                .get("ok")
                .asLong()
        );
        if (result != 1L) {
            throw new IllegalStateException("Neo4j probe failed");
        }
    }
}
```

`RETURN 1` verifies that a simple query can run, **not permissions on every label, relationship, or write operation**. If readiness needs to be tied to a specific namespace/role, additionally verify a harmless read operation on permitted data or metadata. `Driver` is reused across the application lifecycle; `Session` should be created and closed per unit of work and **never shared across threads**. For multi-database graphs, explicitly specifying the database avoids relying on the account's default database.

## 9. Comparing Key Configuration Points

| Question | MongoDB | Redis | Cassandra | Neo4j |
| --- | --- | --- | --- | --- |
| Endpoint | `mongodb://`/`mongodb+srv://` | `redis://`/`rediss://`; Sentinel/Cluster | CQL contact points `host:9042` or managed endpoint | `neo4j://` routing, `bolt://` direct |
| Data target | Database and collection | Logical DB in standalone; key prefix/ACL; Cluster DB 0 | Keyspace and table | Graph database |
| Auth target different from data target? | Possible, via `authSource` | ACL user on server/cluster; prefix is not an auth DB | CQL user/role, permissions on keyspace/table | User/role, permissions on database/graph |
| TLS configuration | Driver URI/options and trust store | `rediss` and TLS/CA | Driver/managed-service TLS and trust store | `+s` for CA-verified TLS |
| Cluster discovery | SRV/seed list, replica set/sharded | Sentinel or Cluster-aware client | Contact points and topology metadata/local DC | Routing URI/table |
| Reusable client | `MongoClient` | `RedisClient`/connections by purpose | `CqlSession` | `Driver`; short-lived sessions |
| Wrong namespace error | Wrong database/collection | Wrong logical DB/prefix | Wrong keyspace/table | Wrong graph database |

Avoid using a single generic `DATABASE_URL` variable across multiple NoSQL types when their formats and semantics differ. Name configuration variables explicitly by service and purpose: `MONGODB_URI`, `REDIS_URI`, `CASSANDRA_CONTACT_POINTS`, `NEO4J_URI`, along with their corresponding namespace variables.

## 10. TLS, Secrets, and Least Privilege

### 10.1. Protecting Data in Transit

TLS prevents eavesdropping/tampering on the network and verifies the server when full certificate validation is enabled. Deployment rules:

- Use TLS for connections over untrusted networks and per organizational security policy, including internal connections when required.
- Verify hostnames and certificate chains; update the trust store/CA when certificates change. **Do not disable certificate verification as a "quick fix" for production connectivity.**
- Distinguish TLS handshake errors, DNS failures, TCP timeouts, and username/password errors; surface enough diagnostic context to operators without exposing secrets.
- When deploying mTLS or IAM/token/cloud identity, align configuration with the specific technology and driver/server version; do not assume everything uses username/password.

### 10.2. Credential Management

```mermaid
flowchart LR
    A[Secret manager / runtime identity] --> B[Java application]
    C[Endpoint + namespace config] --> B
    B --> D[Safely initialized driver]
    D --> E[Store]
```

Guidelines:

1. Issue credentials **per application and per environment**; separate schema migration/admin accounts from API runtime accounts.
2. Restrict permissions: MongoDB roles scoped to required databases; Redis ACLs by command and key pattern where applicable; Cassandra permissions on specific keyspaces/tables; Neo4j roles scoped to the appropriate database and data.
3. Ensure logs/metrics never contain passwords, credentials embedded in URIs, tokens, certificate private keys, or connection strings containing secrets.
4. Plan for **rotation**: long-lived drivers/clients may require creating a new client with the new secret or integrating a re-auth mechanism depending on the product. Test rotation prior to deployment.
5. With environment variables, never dump the entire environment on error. With a secret manager, account for cache TTLs and behavior when the secret service is temporarily unavailable.

An account may authenticate successfully yet be rejected due to **authorization**: treat this as a signal to inspect roles, not to automatically escalate privileges.

## 11. Connection Lifecycle, Timeouts, and Health Checks

### 11.1. One Client/Pool per Application

Typically:

```text
Application bootstrap
  -> Load + validate configuration
  -> Create MongoClient / RedisClient / CqlSession / Neo4j Driver
  -> Optional: verify connectivity and required permissions
  -> Start request handlers
  -> Reuse clients through service lifetime
  -> Close gracefully at shutdown
```

Creating a new client per request increases latency, exhausts connection pools, and adds load to the server. Conversely, sharing a single session/transaction across requests can cause state leaks or invalid contention. Distinguish **thread-safe reusable clients** from **per-operation sessions/transactions**.

### 11.2. Timeouts Must Be Deliberate

| Timeout | Meaning | What to Avoid |
| --- | --- | --- |
| Connect | Time to establish TCP/TLS | Hanging indefinitely when an endpoint is unreachable |
| Server selection/topology | Time the driver waits to pick a serving node | Startup or requests stalling during cluster topology transitions |
| Socket/read/request | Time waiting for I/O or a response | Assuming every timeout means a write definitely failed |
| Pool acquire | Time waiting to borrow a connection from the pool | Exhausting the pool during traffic spikes without metrics |
| Application deadline | Overall time budget for the request, including retries | Retrying multiple times beyond the API's total deadline |

Timeout values must be tested against real network latency, load, and SLOs. **A timeout after sending a write command can occur after commit**; retries are only safe when the operation is idempotent or when processed-request detection exists. Do not enable unbounded retries for authentication failures, missing namespaces, invalid data, or denied roles.

### 11.3. Liveness, Readiness, and Permissions

- **Liveness:** Is the application process still alive? It does not necessarily need to call every database on every check.
- **Readiness:** Does the application currently have its critical dependencies ready to serve requests? Use `ping`/`verifyConnectivity`, plus a lightweight check against genuinely required namespaces.
- **Startup validation:** Fail fast when environment variables are missing or the configuration schema is invalid. Where possible, validate the expected tenant/environment/namespace using deployment configuration or a non-sensitive metadata sentinel.
- **Connection monitoring:** Track DNS resolution failures, TLS/auth/authorization errors, pool exhaustion, retry rates, timeouts, server selection, node availability, and session counts.

Do not repeat an expensive query as a periodic health check; cap health check frequency and timeout so it does not become self-inflicted overload.

## 12. Common Configuration Troubleshooting Table

| Symptom | Possible Cause | Check / Resolution |
| --- | --- | --- |
| `UnknownHost`/DNS resolution failure | Wrong endpoint name, missing DNS SRV, wrong VPC DNS | Check DNS from the proper network namespace and verify seed/SRV config |
| TCP connection refused / timed out | Wrong port, firewall, security group, service down | Check network path, port, and service health |
| TLS handshake / certificate error | Hostname mismatch, missing CA, expired certificate | Check certificate, trust store, and hostname; do not disable validation |
| Authentication failed | Wrong user/secret, wrong auth mechanism or `authSource` | Verify credentials in secret manager and server configuration |
| Unauthorized / permission denied | Account lacks database/keyspace/command permissions | Inspect roles/ACLs and target namespace; do not grant blanket admin |
| MongoDB unexpectedly reads 0 records | Wrong database/collection, stale replica read, wrong filter | Log namespace name (no secrets); check read preference/concern |
| Redis has data but GET returns `nil` | Wrong logical DB, wrong prefix, key TTL expired or evicted | Check key naming, DB index, TTL, and node/cluster |
| Redis Cluster returns `SELECT is not allowed` | Attempting to use a logical DB other than 0 | Switch to DB 0 and organize keys using prefixes |
| Cassandra `InvalidQuery`/unconfigured table | Wrong keyspace/table, migrations not yet run | Check actual schema, default keyspace, and prepared statements |
| Cassandra local DC error or no host available | Wrong DC name, unreachable contact point, TLS mismatch | Check DC name, topology, network path, and TLS/driver config |
| Neo4j database not found | Wrong graph database name or not yet created | Check databases in the DBMS and access permissions |
| Neo4j routing error | Using an unsuitable URI/direct endpoint for the cluster, network error to advertised addresses | Check scheme, routing discovery, server advertised addresses, and firewall |
| Pool exhaustion / long connection wait | Creating multiple clients, unclosed sessions, pool too small, or slow queries | Reuse clients, close resources, measure pool usage and latency |

Classify errors into **invalid configuration**, **authentication/authorization**, **transient network/cluster issues**, and **business/query errors**. Response and retry behavior differ for each group. Avoid wrapping everything as "database unavailable," which prolongs incident resolution.

## 13. Practical Exercises

**Context:** A Java order-management application uses MongoDB for order documents, Redis for session caching, Cassandra for large event logs, and Neo4j for customer relationships. The `dev` and `prod` environments use separate clusters. Engineers need to configure the service so it never targets the wrong store and has appropriate permissions.

### Exercise 1 — Reading Configuration and Isolating Errors

The operations team provides this configuration:

```text
APP_ENV=prod
MONGODB_URI=mongodb+srv://mongo-test.example.net/
MONGODB_DATABASE=orders
MONGODB_AUTH_DB=admin
REDIS_URI=redis://redis-prod.example.net:6379/2
REDIS_KEY_PREFIX=orders:test:
CASSANDRA_HOST=cass-prod.example.net
CASSANDRA_LOCAL_DC=dc-does-not-exist
CASSANDRA_KEYSPACE=commerce
NEO4J_URI=bolt://graph-prod.example.net:7687
NEO4J_DATABASE=system
```

Identify at least six risks and propose validation rules to catch them before receiving traffic. Key items to note: the MongoDB URI points to a test environment, Redis selects logical DB 2 (invalid if it is a Redis Cluster), the prefix contains "test", the Cassandra DC mismatches, and Neo4j targets the system database instead of the business database. Non-TLS URIs must be evaluated against the deployment's network and TLS policies; choosing `bolt://` may be wrong if cluster routing is required.

### Exercise 2 — Initializing and Verifying Java Clients

Write a bootstrap class:

```java
record StorageConfig(
    String environment,
    String mongoUri, String mongoDatabase,
    String redisUri, String redisKeyPrefix,
    String cassandraHost, String cassandraDc, String cassandraKeyspace,
    String neo4jUri, String neo4jDatabase
) {}
```

Requirements:

- Throw a clear error when required variables are missing/invalid; never print passwords.
- Create clients/sessions once, reuse them in services, and close them on shutdown.
- Verify connectivity and read permissions on the business namespaces; distinguish authentication errors from authorization errors.
- Log the service name, environment name, namespace name, and error type; never log URIs containing credentials.
- Simulate server disconnection, invalid DNS, and secret rotation; verify corresponding readiness/retry behavior.

### Exercise 3 — Choosing Least Privilege

Create a permission matrix for four application components:

| Component | Data Needed | Minimum Required Permissions |
| --- | --- | --- |
| Order API | MongoDB `orders.purchases` | Read/write on the order collection, not cluster-wide admin rights |
| Session service | Redis keys `session:*` | GET/SET/DEL/EXPIRE scoped to the actual key pattern; no admin commands |
| Event service | Cassandra `commerce.events_by_account` | SELECT/INSERT on the relevant table; schema migrations use a separate identity |
| Graph service | Neo4j `commerce` | Graph read/write permissions as needed, avoiding unnecessary admin/system rights |

For each component, explain how to grant permissions in the actual store and how to verify that the account is properly blocked when accessing an out-of-scope namespace.

## 14. Checklist Before Going to Production

- [ ] Every endpoint matches the deployment environment; drivers are configured for the real topology (standalone, replica set, Cluster, Sentinel, routing).
- [ ] Databases, collections, logical DBs, key prefixes, keyspaces, and graph databases are declared **explicitly**.
- [ ] MongoDB `authSource`, Cassandra `localDatacenter`, and Neo4j database selection are configured appropriately.
- [ ] Secrets come from the runtime/secret manager; rotation is planned and logs redact credentials.
- [ ] TLS and certificate verification comply with policy; hostname verification is never disabled in production.
- [ ] ACLs/roles are sufficient for business operations without exceeding the required scope.
- [ ] Clients/pools are reused; sessions/transactions have proper lifecycles; shutdown closes resources cleanly.
- [ ] Timeouts, retries, health checks, and metrics are verified under DNS failures, node failures, and failovers.
- [ ] Tests cover wrong environment/namespace selection and startup rejection of dangerous configurations.
- [ ] Deployment documentation clearly states configuration flow and ownership of each secret/namespace.

**Expected outcome:** When given a NoSQL connection configuration file, you should be able to identify **which cluster it targets**, **which namespace it reads/writes**, **which identity it uses**, **how transport security and permissions are enforced**, and **how to prove those assumptions with a short verification from the Java application**. This is the foundation so that indexing, consistency, transactions, scaling, and error-handling steps in the module operate against the right data in the right environment.

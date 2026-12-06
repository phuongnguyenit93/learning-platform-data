# Initializing CqlSession and Configuring Contact Points and Datacenters

A Java service deployed in datacenter `dc1` needs to read orders from Apache Cassandra. The development team configures a single IP of a `dc2` node as the connection endpoint, omits `localDatacenter`, and creates a new `CqlSession` on every HTTP request. On a developer laptop, the example might run; in a real cluster, the application may fail to initialize the session, suffer cross-region latency, excessively spike connection counts, or fail to reach node addresses advertised by Cassandra.

To use the Cassandra Java Driver safely, you must understand three **distinct yet related** concerns: **contact points** help the driver *discover the initial topology*; **local datacenter** helps the driver *select appropriate coordinator nodes*; and **CqlSession** is a *long-lived object for connections, metadata, routing, and query execution*, not a TCP connection created per command.

This lesson belongs to the **Java and Cassandra** chapter of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module. The module surveys document, key–value, wide-column, and graph models, practices Java with MongoDB, Redis, Cassandra, and Neo4j, and evaluates indexing, consistency, transactions, scaling, and error handling. This lesson focuses on Cassandra Java Driver 4.x and the configuration principles a production application must verify. Examples use the `com.datastax.oss.driver.api` namespace of driver 4.x; library coordinates, versions, and initialization methods may depend on the distribution/version used by the project.

After this lesson, learners will be able to:

- Explain the roles of `CqlSession`, contact points, local datacenter, topology discovery, connection pools, and token-aware routing.
- Initialize a session using the Java builder or `application.conf` configuration, manage its lifecycle in Spring, and avoid creating a session per request.
- Choose contact points reachable from where the application runs and a datacenter name **matching Cassandra's topology**, including multi-DC deployments.
- Configure keyspace, authentication, and TLS, distinguishing security requirements from discovery errors and query timeouts.
- Relate local DC to replication factor, consistency level, data read, and failover; avoid inferring that merely picking a contact point is enough to guarantee consistency.
- Build an initialization, observability, and integration testing checklist for wrong DC, wrong IP/port, unreachable advertised addresses, node loss, timeouts, and topology changes.

## 1. What Does a CqlSession Actually Manage?

`CqlSession` is the central API of Cassandra Java Driver 4.x. It coordinates multiple components:

```text
Java application
  |
  |  CqlSession (typically one long-lived instance per cluster/config)
  |
  +-- Configuration: contact points, local DC, auth, TLS, timeouts
  +-- Control connection: discover nodes, topology, schema, metadata
  +-- Load balancing / request routing: select suitable coordinator
  +-- Pools and in-flight requests: reuse connections, manage load
  +-- CQL execution: prepare, bind, execute, paging, async
  +-- Metrics / events: monitor errors and operations
  |
  v
Cassandra cluster
  +-- dc1: node A, B, C
  +-- dc2: node D, E, F
```

A session is **not equivalent** to a JDBC `Connection` or a single TCP socket. It can manage multiple connections to multiple nodes, receive cluster metadata, maintain a topology control connection, and distribute query load according to driver policies.

**Lifecycle principle:** creating a `CqlSession` is expensive (discovery, handshake, authentication, schema, opening connections); it should be **reused** across the entire service or within an explicit configuration scope and closed when the application shuts down. The driver designs the session so multiple requests/threads can send queries concurrently; this does not mean sharing a statement with arbitrary mutable state across threads.

A common anti-pattern:

```java
// WRONG: bootstrapping the cluster and creating a new pool on every HTTP request.
public String findStatus(String tenantId, java.util.UUID orderId) {
    try (var session = com.datastax.oss.driver.api.core.CqlSession
            .builder()
            .addContactPoint(new java.net.InetSocketAddress("10.1.0.11", 9042))
            .withLocalDatacenter("dc1")
            .build()) {
        return session.execute("SELECT release_version FROM system.local")
            .one().getString("release_version");
    }
}
```

The code illustrates the anti-pattern and also **does not execute a real order query**. If repeated on every request, recreating the session increases latency, connections, metadata discovery, and resource usage for both client and cluster. The right approach is to create a lifecycle-managed session, prepare statements once, and reuse them.

### CqlSession Does Not Automatically Create "SQL Transactions"

Cassandra has a distributed model and its own semantics: `CqlSession.execute(...)` does not open a relational transaction spanning every statement. Batches, conditional writes/LWT, consistency levels, and idempotency must be chosen based on invariants. Do not confuse a long-lived session with a long-lived transaction.

## 2. Contact Points: Starting Points for Discovery, Not a Fixed List of All Coordinators

A **contact point** is a Cassandra node address that the driver can connect to during initialization to learn about the cluster. In self-managed deployments, this is usually **host/IP + native protocol port** (commonly defaulting to `9042`, unless the deployment changes the port).

Example:

```text
Cassandra cluster:

dc1                                    dc2
  10.1.0.11:9042  node A                10.2.0.11:9042  node D
  10.1.0.12:9042  node B                10.2.0.12:9042  node E
  10.1.0.13:9042  node C                10.2.0.13:9042  node F

App running near dc1:
  contact points = [10.1.0.11:9042, 10.1.0.12:9042]
  local datacenter = "dc1"
```

Normally you do not need to declare **every node**. Choose a few reliable and reachable contact points to bootstrap; after connecting, the driver discovers the remaining nodes through metadata and maintains topology information. The initial connection point **does not mean** all subsequent queries will be routed through that exact node.

### How to Choose Contact Points

1. Prefer a few nodes **reachable from the application's network**, typically belonging to the local DC or following the provider's guidance.
2. Avoid relying on a single failure-prone IP without reliable DNS/discovery mechanisms.
3. Do not assume `localhost` points to Cassandra when Java runs inside Docker/Kubernetes: `localhost` is the process/container's own network namespace.
4. Specify the exact native CQL port; inter-node gossip/management ports do not substitute for the CQL client port.
5. Verify the nodes **discovered after bootstrap**, not just the initial contact point.
6. Do not use dev node/cluster names for production just because the URI syntax looks similar.

### Bootstrap Succeeds, Yet Queries Still Fail?

The driver may connect to a seed through NAT/load balancer, after which Cassandra returns metadata containing **advertised client addresses** of nodes that the application cannot reach. In that case, the control connection may work while data connections to discovered nodes fail.

You must inspect the addresses the driver **sees** and configure Cassandra's native transport/broadcast client address according to the version/deployment. In Kubernetes, service addresses, pod DNS, ports, and network policies must align with how the driver discovers topology. A single TCP check to a seed is not enough to prove routing from the application to the whole cluster.

**Do not assume** hiding all nodes behind a generic TCP load balancer works without verifying that the driver still obtains proper node/token identity, metadata, and routing. A proxy/managed service may provide its own connection mechanism; follow that system's documentation.

## 3. Local Datacenter Is the Cassandra DC Name, Not a Guessed Geographic Region

Cassandra assigns nodes to logical datacenters, typically configured via the snitch and cluster metadata. For example, `dc1`, `dc2`, `eu-west` are **names published by the Cassandra system**, not inferred from hostname, timezone, cloud region name, or application IP.

In Java Driver 4.x, the `localDatacenter` property or equivalent configuration:

```text
datastax-java-driver.basic.load-balancing-policy.local-datacenter
```

is critical information for the load-balancing policy to distinguish local and remote nodes. With driver 4.x manual contact points setup, you should specify the local DC **explicitly** matching the actual cluster; some configuration paths require this value when contact points are explicitly provided.

### What Are the Consequences of a Wrong Local DC?

| Configuration | Risk |
| --- | --- |
| Setting `localDatacenter="dc1"` while Cassandra advertises `datacenter1` | The driver may find no eligible local nodes, causing bootstrap/requests to fail |
| Setting a matching local DC name while the app is actually deployed far away | Network latency, data transfer costs, and routing paths may fail SLOs |
| Picking a contact point in `dc2` while local DC is `dc1` | May use the seed for discovery, but must verify local nodes are discovered and reachable; do not use remote seeds as default |
| Assuming local DC is the only `NetworkTopologyStrategy` replication DC | May read/write with a different CL and get unexpected behavior; must check keyspace replication and queries |
| Using the cloud provider's region name instead of the actual snitch DC name | Mismatches cluster metadata; client may fail to send requests |

**Local datacenter is a driver routing concept.** It is not a parameter that changes the replication factor, creates keyspaces or replicas, or ensures data has been sufficiently replicated. You must also inspect `NetworkTopologyStrategy`, consistency level, and node placement.

### How to Verify the DC Name?

When you have an authorized administrative/inspection path, you can query the cluster via operational tools or query metadata, for example:

```sql
SELECT cluster_name, data_center, release_version
FROM system.local;
```

The result from `system.local` describes **the node executing the query**, not a conclusion about every node in the cluster. You can inspect topology from driver metadata or cluster administration tools; do not infer the entire cluster from a single local row.

**Do not change the DC name in the application just to "make it connect"** if the cluster is misconfigured or nodes are misplaced. Changing topology and DC in Cassandra is a data operations concern requiring proper migration/replication procedures.

## 4. Initializing CqlSession with the Java Builder

A Java Driver 4.x example with two contact points, local DC, and an **already existing** keyspace:

```java
import java.net.InetSocketAddress;
import com.datastax.oss.driver.api.core.CqlIdentifier;
import com.datastax.oss.driver.api.core.CqlSession;

public final class CassandraSessionFactory {

    public static CqlSession open() {
        return CqlSession.builder()
            .addContactPoint(new InetSocketAddress("10.1.0.11", 9042))
            .addContactPoint(new InetSocketAddress("10.1.0.12", 9042))
            .withLocalDatacenter("dc1")
            .withKeyspace(CqlIdentifier.fromCql("orders_app"))
            .build();
    }
}
```

Here:

- `addContactPoint(...)` provides a bootstrap address. It does not "designate a coordinator for every query".
- `withLocalDatacenter("dc1")` configures locality for the load balancing policy.
- `withKeyspace(...)` specifies the default keyspace used for CQL statements without a qualified table name; **the keyspace must exist** before the session works properly with this setting.
- `build()` can take time and throw an exception if discovery/auth/connection fails. Do not call it repeatedly inside request handlers.
- The driver manages data connections and metadata automatically after bootstrap; do not treat the contact points array as a fixed node list for manual round-robin.

Note that the IPs and the name `orders_app` are only examples. In a project, pass values through controlled deployment configuration; do not hardcode internal addresses or credentials.

### Example Running Once and Closing the Session

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.Row;

public final class CassandraSmokeCheck {
    public static void main(String[] args) {
        try (CqlSession session = CassandraSessionFactory.open()) {
            Row row = session.execute(
                "SELECT cluster_name, data_center FROM system.local"
            ).one();

            if (row == null) {
                throw new IllegalStateException(
                    "No system.local response");
            }
            System.out.println(
                "cluster=" + row.getString("cluster_name") +
                ", coordinatorDc=" + row.getString("data_center")
            );
        }
    }
}
```

A smoke check is useful for test environments, **not a substitute** for testing queries against the real keyspace with real permissions. Querying `system.local` may run on a chosen coordinator; it does not guarantee that the replicas holding business data are healthy.

### Can You Use addContactPoints?

The driver provides ways to load a list of contact points via builder/config; whether using one or multiple calls, ensure addresses resolve properly and the local DC is declared appropriately. Do not create one session per contact point under the assumption that "the driver cannot do failover"; a single session can discover and route to multiple nodes.

## 5. Configuration in application.conf and Environment Governance Priorities

With Java Driver 4.x, HOCON configuration under the `datastax-java-driver` namespace can specify contact points, local DC, request timeout, and keyspace. Example `application.conf` on the classpath:

```hocon
datastax-java-driver {
  basic {
    contact-points = [
      "10.1.0.11:9042",
      "10.1.0.12:9042"
    ]

    load-balancing-policy.local-datacenter = "dc1"
    session-keyspace = "orders_app"
    request.timeout = 3 seconds
  }
}
```

When the application uses default configuration without overriding via the builder:

```java
import com.datastax.oss.driver.api.core.CqlSession;

public final class ConfigDrivenSession {
    public static CqlSession open() {
        // The driver reads configuration sources configured for that version.
        return CqlSession.builder().build();
    }
}
```

In a real application, the configuration loader may read from `application.conf`, system properties, environment injection, or the builder according to mechanisms supported by the driver/framework. **You must verify precedence** after deployment; do not guess that a value in HOCON always beats a value set through the builder.

Specifically:

- Do not declare the same option in multiple sources without knowing which source takes effect.
- Do not commit usernames/passwords or private keys into Git; use a secret manager or environment variables with proper access control.
- Do not assign the same local DC to dev/staging/prod if different clusters use different names.
- Validate required contact points/port/DC/keyspace before starting to serve requests.
- If using Spring Boot Cassandra auto-configuration, use **one consistent configuration path**; avoid letting Boot create a session while manually creating another unmanaged session.

### Driver Config Differs from Server Config

`basic.load-balancing-policy.local-datacenter` is a **Java Driver** parameter, not a way to move a Cassandra node from `dc1` to `dc2`. Server DC, replication, and network broadcast addresses are managed on the Cassandra side. Any server topology change requires a dedicated DBA/ops procedure.

### Example Using Environment Variables with Validation

```java
import java.net.InetSocketAddress;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

import com.datastax.oss.driver.api.core.CqlSession;

public final class EnvironmentCassandraFactory {
    public static CqlSession open() {
        String hosts = requireEnv("CASSANDRA_CONTACT_HOSTS");
        String dc = requireEnv("CASSANDRA_LOCAL_DC");

        int port = Integer.parseInt(
            System.getenv().getOrDefault("CASSANDRA_PORT", "9042"));
        if (port < 1 || port > 65535) {
            throw new IllegalArgumentException(
                "CASSANDRA_PORT must be 1..65535");
        }

        List<String> hostList = Arrays.stream(hosts.split(","))
            .map(String::trim)
            .filter(s -> !s.isEmpty())
            .toList();
        if (hostList.isEmpty()) {
            throw new IllegalArgumentException(
                "At least one Cassandra contact host required");
        }

        var builder = CqlSession.builder()
            .withLocalDatacenter(dc);

        hostList.forEach(host ->
            builder.addContactPoint(new InetSocketAddress(host, port)));

        return builder.build();
    }

    private static String requireEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(key + " is required");
        }
        return value.trim();
    }
}
```

The example restricts all hosts to sharing a single port and assumes the host list has no complex comma syntax; in production, choose an endpoint parser/configuration schema supporting hostnames, IPv4, IPv6, and per-host ports if needed. `Objects` here is unnecessary for the logic; production should remove unused imports and also add DC/secret validation and TLS configurability.

**Important:** checking that configuration strings are syntactically valid **does not prove** the endpoint actually belongs to the right cluster or that the TLS certificate is trusted. An actual bootstrap/probe step in the environment is required.

## 6. Contact Points and Local DC in Spring Boot/Spring Data Cassandra

Many Java applications use Spring Boot to auto-configure a `CqlSession` and integrate `CassandraTemplate` or Cassandra repositories. Conceptual example with Spring Boot 3.x:

```yaml
spring:
  cassandra:
    contact-points:
      - 10.1.0.11
      - 10.1.0.12
    port: 9042
    local-datacenter: dc1
    keyspace-name: orders_app
    request:
      timeout: 3s
```

Property structure can change across major versions of Spring Boot/Spring Data. The example above fits the Spring Boot 3.x style, but **do not mix it verbatim with Spring Boot 2.x**: verify your project's version documentation, especially property prefixes and supported keys. With modern Spring Boot, do not hardcode passwords in `application.yml`; use secret/environment injection.

Once Boot has created the session bean, services/repositories receive that object via dependency injection:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import org.springframework.stereotype.Repository;

@Repository
public final class CassandraHealthRepository {
    private final CqlSession session;

    public CassandraHealthRepository(CqlSession session) {
        this.session = session;
    }

    public String clusterName() {
        var row = session.execute(
            "SELECT cluster_name FROM system.local"
        ).one();
        if (row == null) {
            throw new IllegalStateException("No Cassandra response");
        }
        return row.getString("cluster_name");
    }
}
```

**Do not** call `CqlSession.builder().build()` inside individual repository methods if Spring already manages a session. If you want to create the bean manually instead of using auto-configuration, ensure the bean is closed when the context shuts down and that the framework does not create a second unintended session.

Example lifecycle-managed bean:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ExplicitCassandraBeans {
    @Bean(destroyMethod = "close")
    public CqlSession cqlSession() {
        return EnvironmentCassandraFactory.open();
    }
}
```

The two examples (Boot auto-config and explicit bean) are **two alternative options**, not a requirement to enable both at once. When there are multiple Cassandra clusters, each session must have its own configuration/identifier, explicit qualifiers, and resource limit policy. Do not mix cross-cluster access into one session and expect the driver to automatically pick a cluster by keyspace.

## 7. Keyspace, Datacenter, and Replication: Three Different Configuration Layers

Cassandra stores replication strategy and replication factor **in the keyspace**. A schema example in a test environment:

```sql
CREATE KEYSPACE orders_app
WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'dc1': 3,
  'dc2': 3
};
```

Meaning: each datacenter `dc1` and `dc2` has a replication factor of 3 for this keyspace, provided the topology is compatible. Depending on reality, the number of nodes/replicas and token distribution determine availability. Do not apply DDL in production without capacity planning and DBA authorization.

Comparison:

| Concept | Where Configured | Impact |
| --- | --- | --- |
| `contact-points` | Java driver | Seeds for bootstrap/discovery |
| `local-datacenter` | Java driver | Which nodes are considered local for coordinator selection and load balancing |
| `NetworkTopologyStrategy` | Cassandra keyspace | Which DCs data is replicated to and with what replication factor |
| `LOCAL_QUORUM` | CQL operation/driver profile | Required number of replica acknowledgments in the local DC per CL rules |
| `serial consistency` | LWT/conditional mutation | Serial quorum scope for Paxos/LWT |
| `session-keyspace` | Java driver | Default keyspace to resolve unqualified table names |

**Choosing `localDatacenter="dc1"` does not create RF=3 in dc1.** Conversely, creating a keyspace with RF in dc1 does not automatically route the Java client to dc1 nodes if the driver's locality is misconfigured.

### Consistency Level Is Not Contact Point

Statement example:

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;

var bound = prepared.bind(tenantId, orderId)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);
```

`LOCAL_QUORUM` derives its meaning from replica placement and the coordinator's local DC. Having a contact point in `dc1` only helps bootstrap; **it does not automatically make all queries have LOCAL_QUORUM consistency**. Choosing CL requires considering RF, failure modes, latency, and business requirements.

With RF=3 in the local DC, LOCAL_QUORUM typically requires two local replicas to respond. However, this is not a transaction guarantee across two tables, and you must not claim every read/write is linearizable merely because `R+W>RF` while ignoring timestamps, consistency paths, concurrent writes, and topology.

### When the Application Runs in Multiple Regions

A common approach is for each service deployment in `dc1` to have a session configured with `localDatacenter="dc1"`, and deployments in `dc2` to use `dc2`. Each deployment prioritizes local read/write paths per policy; if failover to another region is desired, an explicit **traffic routing and application plan** is required, not just changing an environment variable.

Clients using LOCAL_QUORUM in two different DCs may observe different states when inter-DC replication lags. Data freshness, conflict resolution requirements, and consistency must be designed together with application semantics.

## 8. Authentication and TLS: Successful Connection Must Also Match Identity

A reachable contact point does not mean the application is authorized to execute CQL. Cassandra may require authentication, authorization, and transport encryption.

### Authenticating with Credentials from a Secure Source

Example adding login credentials:

```java
import java.net.InetSocketAddress;
import com.datastax.oss.driver.api.core.CqlSession;

public final class AuthenticatedCassandraSession {
    public static CqlSession open(
            String username, String password) {
        if (username == null || username.isBlank() || password == null) {
            throw new IllegalArgumentException(
                "Missing Cassandra credentials");
        }

        return CqlSession.builder()
            .addContactPoint(new InetSocketAddress("10.1.0.11", 9042))
            .withLocalDatacenter("dc1")
            .withAuthCredentials(username, password)
            .build();
    }
}
```

**Do not log usernames/passwords** or embed them in error messages. In production, retrieve secrets from a dedicated secrets manager, with a rotation policy and least-privilege permissions per keyspace/table. Authentication success differs from authorization: an account may log in yet lack SELECT/INSERT privileges on a table.

### TLS Protects the Client–Database Connection

If the deployment requires TLS, the client must trust a valid CA/server certificate, verify hostnames per policy, and configure the corresponding SSL context/truststore. Never fix errors by enabling "trust all certificates" outside controlled test environments; doing so creates the risk of connecting to a spoofed endpoint.

An API concept:

```java
// sslContext is built from truststore/CA according to organizational policy.
// Do not use trust-all or bypass hostname verification arbitrarily.
javax.net.ssl.SSLContext sslContext = createTrustedSslContext();

try (var session = com.datastax.oss.driver.api.core.CqlSession
        .builder()
        .addContactPoint(new java.net.InetSocketAddress("db.example.net", 9042))
        .withLocalDatacenter("dc1")
        .withSslContext(sslContext)
        .build()) {
    // Use session...
}
```

The final snippet is **conceptual**: `createTrustedSslContext()` is a placeholder method implemented by the application according to the truststore/PKI and Cassandra provider; it is not a built-in Java method. Actual TLS configuration can also be done via driver config instead of the builder.

### Distinguishing Errors

| Symptom | Common Cause | What Not to Do |
| --- | --- | --- |
| Connection refused/timeout | Wrong endpoint, firewall, native port, node not serving | Repeatedly rotate passwords |
| SSL handshake/certificate failure | Wrong CA/truststore/hostname/TLS version | Enable trust-all in production |
| Authentication failed | Wrong secret, auth mechanism, expired account | Retry infinitely without changing config |
| Unauthorized query | Account lacks CQL permissions on keyspace/table | Use an admin account by default |
| No local node available | Local DC mismatch, topology/routing, local node unreachable | Switch to a remote DC as a "quick fix" without evaluating data |
| Invalid query/keyspace | Wrong schema/migration/keyspace | Treat as connection loss and retry forever |

Rule: classify errors by **bootstrap/connect/auth/query phase and root cause**, not just by an exception message containing "timeout".

## 9. Managed Cassandra and Secure-Connect Bundles

Some managed Cassandra services provide a **secure connect bundle**, proxy, endpoint, or discovery mechanism different from a self-managed cluster. For those environments, the builder may use a provider-specific connection path instead of an internal IP list.

Conceptual example with a driver supporting bundles:

```java
import java.nio.file.Path;
import com.datastax.oss.driver.api.core.CqlSession;

public final class ManagedCassandraSession {
    public static CqlSession open(
            Path secureConnectBundle,
            String clientId,
            String clientSecret) {
        return CqlSession.builder()
            .withCloudSecureConnectBundle(secureConnectBundle)
            .withAuthCredentials(clientId, clientSecret)
            .build();
    }
}
```

This is an **example for deployments supporting secure connect bundles per driver/provider**; not every Apache Cassandra cluster or CQL-compatible service has a bundle. In this model, the bundle/provider may supply the required contact/routing/DC/TLS information. **Do not arbitrarily mix** a bundle with contact points/local DC; follow the provider's contract.

Manage the bundle as a sensitive artifact: filesystem permissions, rotation, container mount strategy, compatible driver version. Do not commit bundles containing connection materials/sensitive keys to public repositories.

## 10. PreparedStatement, Routing Key, and Session Lifetime

A properly created session is only the beginning. To route queries efficiently, **the schema and statements** must also fit query-first Cassandra design.

Illustrative schema:

```sql
CREATE TABLE orders_app.orders_by_id (
    tenant_id text,
    order_id uuid,
    status text,
    version bigint,
    total_minor bigint,
    PRIMARY KEY ((tenant_id, order_id))
);
```

Java repository:

```java
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

public final class CassandraOrderRepository {
    private final CqlSession session;
    private final PreparedStatement findById;

    public CassandraOrderRepository(CqlSession session) {
        this.session = session;
        this.findById = session.prepare(
            "SELECT status, version, total_minor " +
            "FROM orders_app.orders_by_id " +
            "WHERE tenant_id=? AND order_id=?"
        );
    }

    public OrderView find(String authorizedTenant, UUID orderId) {
        var bound = findById.bind(authorizedTenant, orderId)
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);

        Row row = session.execute(bound).one();
        if (row == null) {
            return null;
        }

        return new OrderView(
            row.getString("status"),
            row.getLong("version"),
            row.getLong("total_minor")
        );
    }

    public record OrderView(String status, long version, long totalMinor) {}
}
```

With a prepared statement fully binding the **partition key** `tenant_id + order_id`, the driver can compute the routing key/token (when metadata/schema allows) and pick a favorable coordinator for the access path. Do not infer that the driver can only send queries to the configured contact point.

**Do not recreate PreparedStatement on every HTTP request** if the CQL shape is stable. Keep it in an appropriate repository singleton/service scope, and create a new BoundStatement for each parameter set. The driver caches and handles re-preparing by version, yet the application should still avoid pointless repeated prepares.

### CqlSession Can Be Used from Multiple Threads

`CqlSession` is designed for concurrent operation. Reusing one session does not mean all requests run sequentially. Conversely, you must bound in-flight requests per SLO/backpressure, set timeouts, and avoid blocking an event loop when calling synchronous `session.execute(...)`.

Illustrative async method:

```java
import java.util.UUID;
import java.util.concurrent.CompletionStage;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;

public CompletionStage<OrderView> findAsync(
        String authorizedTenant, UUID orderId) {
    var statement = findById.bind(authorizedTenant, orderId);
    return session.executeAsync(statement)
        .thenApply((AsyncResultSet rs) -> {
            Row row = rs.one();
            return row == null ? null
                : new OrderView(
                    row.getString("status"),
                    row.getLong("version"),
                    row.getLong("total_minor"));
        });
}
```

This snippet is a **method placed inside the existing repository that has `session`, `findById`, and `OrderView`**, not a standalone class. If there are additional pages, `AsyncResultSet` and the driver provide APIs to fetch the next page; do not silently treat `rs.one()` as the entire dataset of a multi-row query. With `CompletionStage`, handle asynchronous errors and deadlines at the calling layer, not solely in a synchronous `try/catch`.

### Prepared Statement Does Not Fix a Query Missing the Partition Key

A CQL `SELECT ... WHERE status=?` on `orders_by_id` may be rejected or incur an expensive scan if using unsuitable filtering/indexing. Even if the session discovers the right DC, queries must still be designed around actual partition/clustering keys and indexes.

## 11. Inspecting Topology from the Driver to Verify Configuration

`CqlSession` metadata allows inspecting the cluster nodes the driver has discovered. Example:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.metadata.Node;

public final class CassandraTopologyInspector {
    public static void printSummary(CqlSession session) {
        session.getMetadata().getNodes().forEach((hostId, node) -> {
            System.out.println(
                "hostId=" + hostId +
                ", dc=" + node.getDatacenter() +
                ", endpoint=" + node.getEndPoint() +
                ", state=" + node.getState()
            );
        });
    }
}
```

In production, use structured logging with bounded cardinality and do not expose endpoints/host IDs in user-facing API responses. Things to verify:

- Did the driver discover the expected number of nodes and DCs?
- Do `dc1` nodes have addresses reachable from the application?
- Are state/connection errors concentrated on a single node/host?
- If one contact point goes down while other seeds are healthy, can bootstrap still proceed?
- When topology changes, is metadata refreshed within the contracted timeframe?

**A crucial point:** `getMetadata().getNodes()` contains **the topology known to the driver**, not immutable proof that every node is ready. A node can transition states right after the metadata snapshot. Actual query health requires additional metrics, query probes, and logs.

### Readiness, Liveness, and Startup

- **Startup:** required config is valid and the session bootstraps to the target cluster; if the app cannot serve without Cassandra, fail fast rather than accepting requests and returning mass errors.
- **Readiness:** accept traffic only when the instance has the required CQL path per policy. An overly complex probe or running heavy queries continuously can overload the cluster itself.
- **Liveness:** typically reflects whether the process is alive; do not endlessly restart every instance when the entire Cassandra cluster temporarily loses connectivity.
- **Degraded mode:** if Cassandra only serves non-critical history and the main API has another source, the application can degrade rather than drop all traffic; this must be defined per endpoint.

For example, `system.local` is only suitable for smoke tests; readiness for write workflows may need to evaluate permissions and the ability to execute real commands on the right keyspace, without writing junk data on every health check.

## 12. Common Bootstrap and Routing Errors

| Symptom | Likely Cause | Diagnostic Order |
| --- | --- | --- |
| `AllNodesFailedException` during build | No usable contact point, TLS/auth/DC/config or node startup error | Inspect **root cause per node**; do not immediately conclude cluster offline |
| `Connection refused` | Node not listening on port, wrong host/port, firewall | Check from inside the same container/pod |
| DNS resolution fail | Wrong FQDN/service name, missing internal DNS | Check app's resolver and network namespace |
| TLS handshake fail | Wrong CA/truststore/hostname protocol | Check cert chain, endpoint, SSL policy; no trust-all |
| Authentication exception | Wrong user/password/mechanism | Check secret rotation and auth provider; do not log secrets |
| No node in local DC | Wrong DC name, mismatched cluster metadata, local node unreachable | Compare local-datacenter against node metadata |
| Query timeout while bootstrap is OK | Pool/queue, overloaded node, CL, index/query shape, replica lag | Separate pool wait, request/response, and server timeout |
| Seed reachable yet other nodes unreachable | Cassandra advertises wrong private/NAT addresses | Check advertised addresses of each node |
| `InvalidQuery` or keyspace not found | Wrong schema/keyspace/migration or permissions | Verify exact keyspace and schema version |
| Reads succeed while writes fail | SELECT-only permissions, consistency higher than replica capacity | Authorization, RF, CL, replica health |
| Failures when another DC is down | Actual client/consistency/replication differs from policy | Check LOCAL_* vs global CL, topology, and cross-DC dependencies |
| Many connections created per request | Session rebuilt continuously | Manage singleton lifecycle, pool, and concurrency |

When `CqlSession.builder().build()` throws, **do not** just print `ex.getMessage()` and conclude "wrong IP". An aggregate exception can hold multiple distinct errors: one host DNS fails, one host rejects auth, one host mismatches TLS. Classify by operation phase and per-node cause.

### What Happens If All Contact Points Die After the Session Is Active?

After bootstrap, the driver already has topology and its own data connections. An initial contact point dying **does not necessarily** fail all queries if other nodes are still serving and the load-balancing policy allows it. Conversely, if bootstrap fails at startup because all seeds are unavailable, the driver may lack sufficient initial information to discover the cluster.

Adding dozens of contact points will not fix bad application config. A small set of seeds across diverse failure domains with verified DNS/advertised addresses is usually more useful than an oversized, unmaintained list.

### Timeouts Must Be Attributed to the Right Phase

Failures can occur during DNS, TCP connect, TLS, auth, schema/metadata init, acquiring a connection from the pool, executing the statement, waiting for replica quorum, or receiving the response. A **write command** timeout can happen after the server has already applied the command, creating an **unknown write outcome**; do not automatically retry `counter += 1` or non-idempotent payments solely due to a lost response.

## 13. Operational Optimization: Pool, Timeout, Consistency, and Backpressure

A long-lived session does not mean unlimited requests can be sent. Connection pools, protocol stream IDs, coordinator load, and executor threads all have limits. Principles to apply:

1. **Reuse the session** and prepared statements; do not create sessions in loops.
2. Bound in-flight requests, apply backpressure, and set timeouts aligned with the overall API deadline.
3. Do not raise connection pools or timeouts indefinitely when queries lack a partition key or replicas are overloaded.
4. Prefer local nodes via proper configuration to reduce network round-trips and control cross-DC costs.
5. Distinguish driver-side timeouts from server-side read/write timeouts and unavailable responses; retry policies must understand idempotency.
6. Emit logs/metrics by normalized query type and DC/node group; do not use order ID or tenant ID as unbounded-cardinality metric labels.
7. When deployments have multiple local DCs, monitor remote network latency/replication lag and read consistency rather than looking only at JVM CPU.

### Consistency Level Example

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

var stmt = SimpleStatement.builder(
        "SELECT status FROM orders_app.orders_by_id " +
        "WHERE tenant_id=? AND order_id=?"
    )
    .addPositionalValues(authorizedTenant, orderId)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .build();
```

The statement binds the entire partition key and specifies CL explicitly. However, choosing `LOCAL_QUORUM` must be based on RF/schema/desired response time, not because its name sounds "safer" in every context. With LWT, distinguish **regular CL** from **serial CL**; a session with the right local DC does not substitute for choosing LWT when conditional updates are needed.

### Caution with Automatic Retries

A request can be retried at the driver, repository, service, and HTTP gateway layers. If the client does not know whether a write committed, resending a counter increment or event append with a new ID can duplicate side effects. Use stable operation IDs, conditional mutations, idempotent upserts, and reconciliation when outcomes are unknown.

For pure reads, bounded retries are generally easier to make safe, yet still require deadlines and retry-storm limits. Every layer must know who owns the retry policy.

## 14. Integration Testing: Proving Correct Contact Points and Local DC

Unit tests can verify configuration parsing but **cannot prove** the driver discovers topology or routes queries correctly. You need a real Cassandra cluster or multi-node/multi-DC test environment when verifying locality and failover.

### Test Matrix

| Scenario | Setup / Action | Expected Outcome |
| --- | --- | --- |
| Standard bootstrap | Two reachable `dc1` seeds, local DC `dc1` | Session opens; metadata contains expected nodes/DCs |
| One seed unreachable | One seed down, other seed alive | Bootstrap succeeds or clear error if insufficient connectivity |
| All seeds unreachable | Firewall/DNS or nodes down | Bounded fail-fast; safely logs per-node causes |
| Wrong local DC | Set `dcX` while cluster only has `dc1`/`dc2` | Does not silently misroute without evidence |
| Remote DC seed | Declare only `dc2` seed while local DC is `dc1` | Verify discovery to dc1 and latency; detect wrong topology |
| Unreachable advertised address | Seed behind LB/NAT, node metadata returns private IP | Bootstrap may succeed yet queries/node connections fail |
| TLS wrong CA | Client does not trust certificate | Classified as auth/TLS error; verification not disabled |
| Wrong credentials | Change test password to invalid | AuthN error; no infinite retries |
| Account lacks permissions | Read-only user attempts INSERT | AuthZ error; not confused with cluster outage |
| Missing keyspace | Declare nonexistent default keyspace | Clear startup/query error; not auto-created on request |
| RF/CL mismatch | RF=3, take down local nodes, try LOCAL_QUORUM | Clearly records availability, timeout, and replica replies |
| Local node lost mid-query | Fault injection on test cluster | Driver handles routing/topology; appropriate outcome |
| Remote DC lost | App uses local DC and LOCAL_* | Evaluates local serving capability; does not guess remote effects |
| Write timeout after send | Proxy drops response | `UNKNOWN`; retries do not violate invariants |
| Concurrent HTTP requests | Share one session | No per-request bootstrap; measure pool/in-flight |
| Redeploy/rotation | Rotate secret/cert or node DNS | Refresh/reconnect path obeys policy without leaking secrets |

### Tests Without Production

- Testing a one-node replica set? Cassandra **does not** use MongoDB replica sets; provision an appropriate Cassandra cluster/test environment.
- With a single Cassandra container, you can test the CQL driver, prepared statements, keyspace, and basic authentication; it **cannot** prove DC routing/replica failover.
- Testing two DCs requires real topology or a multi-node emulated environment with appropriate snitch/replication strategy.
- LocalDC mismatch tests should assert the exception and diagnostics, not just check for the substring "dc" in logs.
- Run fault injection on authorized systems; never take down shared production nodes to collect measurements.

### Oracle and Evidence

Record in the report: Cassandra/driver/JVM versions, **redacted** contact points, actual local DC, discovered DCs, keyspace replication/RF, statement CL, request timeout, TLS/auth profile, number of reachable nodes, P95/P99 latency, bootstrap/per-node errors, traffic/node load, and query outcomes after failover.

Classify test outcomes as:

- **PASS:** metadata/routing/responses and invariants match the contract with evidence.
- **FAIL:** a verifiable violation occurs, such as cross-tenant leakage, failing to pick local DC when policy requires it, or write retries causing duplicate side effects.
- **INCONCLUSIVE:** fault injection failed to reproduce the scenario or a client timeout occurred without an event/operation ID to determine whether the server committed.

Do not claim a cluster is "high availability" merely because connecting once from an IDE succeeded.

## 15. CqlSession Initialization Troubleshooting Runbook

When a Java service fails to become ready because of Cassandra:

1. **Read redacted config:** deployment/profile, seed list, port, local DC, keyspace, auth/TLS mode. Never log secret values.
2. **Verify network context:** do the container/pod/VM have DNS and a TCP route to at least one seed, and is native CQL running on that port?
3. **Check certificates/credentials:** distinguish TLS handshake, authn, and authz; do not use an admin account to temporarily silence errors.
4. **Compare actual DC name:** does snitch/cluster metadata report `dc1` or `datacenter1`? Does Java's local DC match exactly?
5. **Inspect advertised addresses:** which nodes did the driver discover? Are those nodes' IPs/DNS reachable from the app?
6. **Confirm keyspace/RF:** does the keyspace exist, have replicas in the desired DC, and is the consistency level not demanding an impossible number of acks?
7. **Analyze per-node causes:** `AllNodesFailedException` may wrap multiple distinct errors; inspect causes without exposing secrets.
8. **Separate query vs session errors:** healthy bootstrap with slow `SELECT`s may stem from query shape, pool wait, disk, compaction, or overloaded nodes.
9. **Limit retries and overload:** prevent pods from continuously rebuilding sessions with identical backoff; use jitter/circuit breakers when needed.
10. **Verify remediation with a real command:** execute a query with the proper partition key and permissions at the service's consistency level; measure post-recovery latency and metadata.

### Do Not Use Contact Points as "Manual Load Balancing"

A common mistake is opening three sessions, each pointing to one node, and round-robining in application code. This usually forfeits token-aware routing and cluster metadata, increases connection overhead, and breaks session lifecycle management. A properly configured `CqlSession` can route requests across driver-selected coordinators.

If hard isolation is required between multiple clusters or security identities, open multiple sessions **intentionally** and manage resources/qualifiers explicitly; do not create one session per node just to "increase HA".

## 16. Capstone Exercise: Java Order Service Across Two Datacenters

A system has a Cassandra cluster:

```text
dc-hcm:
  cas-hcm-1:9042
  cas-hcm-2:9042
  cas-hcm-3:9042

dc-sgp:
  cas-sgp-1:9042
  cas-sgp-2:9042
  cas-sgp-3:9042

Keyspace: commerce
Replication: NetworkTopologyStrategy
  dc-hcm: 3
  dc-sgp: 3

Service A deployed near dc-hcm
Service B deployed near dc-sgp
```

The service exposes APIs to read an order by `(tenant_id,order_id)`, list history by customer/month, and write an `OrderPaid` event. The authoritative payment data may reside in MongoDB; Cassandra may be a read model receiving events via an outbox. Redis cache and Neo4j recommendations are synchronized afterward.

**Practical tasks:**

1. Choose two contact points for Service A and Service B; explain why listing all six nodes is not strictly necessary.
2. Choose the right `localDatacenter` for each service, distinguishing it from cloud region names and keyspace RF.
3. Write `CqlSession.builder()` code for Service A along with `application.conf`/Spring Boot variants. Manage the session as a singleton closed on application shutdown.
4. Use `getNodes()` metadata to verify each DC and confirm discovered addresses are reachable.
5. Create a PreparedStatement to read orders by partition key; choose `LOCAL_ONE` or `LOCAL_QUORUM` by contract, not by CL name alone.
6. Test a seed dying before bootstrap; explain the difference from a seed dying **after** the session has discovered the full cluster.
7. Intentionally configure a wrong local DC and analyze the error. Try contact points pointing to an LB whose metadata returns private IPs to uncover advertised address issues.
8. Design tests for TLS, wrong credentials, missing keyspace, local node loss, remote DC loss, and in-flight write timeout.
9. Explain why contact points are not fixed coordinators, why a session is not a transaction, and why it does not automatically guarantee Redis/Neo4j synchronization.
10. Propose safe logs/metrics and a runbook, avoiding printing passwords, tokens, or sensitive addresses in API responses.

**Reference notes:**

- Service A picks seeds from `cas-hcm-*` and `localDatacenter="dc-hcm"`; Service B picks `cas-sgp-*` and `"dc-sgp"`. The driver uses them to bootstrap and discover topology, not to send every query through the seeds by default.
- Create one long-lived `CqlSession` per cluster/identity config and reuse PreparedStatements. In Spring, choose either auto-config or an explicit bean with a clear lifecycle.
- Keyspace `commerce` has RF=3 per DC; `LOCAL_QUORUM` typically requires two local replicas, distinct from `localDatacenter` which is a routing label.
- If seeds are reachable yet discovered nodes are not, fix network/advertised addresses/provider configuration, not just by adding more seeds.
- A write timeout can leave an unknown outcome; eventId/idempotency and source reconciliation are required. A Cassandra read model does not replace MongoDB source transactions.
- Test on a multi-node/multi-DC cluster to prove bootstrap and locality; a single node suffices for basic CRUD checks but does not prove failover/replication.

**Key takeaway:** initializing `CqlSession` properly is not just passing an IP and calling `build()`. **Contact points serve initial discovery; local datacenter guides node selection; keyspace replication/consistency governs data guarantees; the session holds long-lived connections and metadata.** Only when these layers are configured and verified against real topology does a Java application have a foundation for stable, efficient Cassandra access that can be diagnosed when failures occur.

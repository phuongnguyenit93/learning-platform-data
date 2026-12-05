# Direct Connection URIs and Routing URIs

Spring Data Neo4j (SDN) uses the Neo4j Java Driver to open Bolt connections, run Cypher, and work with nodes and relationships. When an application connects to a single Neo4j machine, the server address is usually enough. When the database runs in a causal cluster, the application needs to choose how to connect so the driver can send operations to the right member and continue operating when the topology changes.

The Neo4j Java Driver provides two main URI groups: **direct URIs** using the `bolt` scheme and **routing URIs** using the `neo4j` scheme. The security suffixes `+s` or `+ssc` can be combined with either group. The difference between direct and routing lies in how the driver selects a server; the security suffix determines how TLS encryption and certificate verification are handled.

This lesson explains how to choose URIs for standalone and cluster deployments, how the routing driver discovers topology, how to distinguish read/write routing, how to configure Spring Boot, and common errors when using SDN in a multi-machine environment.

## URI Structure and Groups

A connection URI has the general form:

~~~text
<scheme>://<host>[:<port>]
~~~

- `scheme` selects either the direct driver or the routing driver, and may also specify TLS.
- `host` is the initial entry address the driver connects to.
- `port` is the Bolt port, defaulting to `7687` if not specified.

Commonly used current Java Driver schemes:

| URI scheme | Connection type | Security |
|---|---|---|
| `bolt://` | Direct to the specified host | Unencrypted by scheme |
| `bolt+s://` | Direct to the specified host | TLS, CA certificate verification |
| `bolt+ssc://` | Direct to the specified host | TLS, accepts self-signed certificates |
| `neo4j://` | Routed via routing table | Unencrypted by scheme |
| `neo4j+s://` | Routed via routing table | TLS, CA certificate verification |
| `neo4j+ssc://` | Routed via routing table | TLS, accepts self-signed certificates |

Two axes to remember:

- `bolt` vs. `neo4j` determines whether the driver connects directly to a single machine or uses a routing table.
- `+s` and `+ssc` determine the TLS mode and certificate trust behavior.

Do not choose a URI based solely on the scheme name. The server must be configured to support the corresponding protocol and certificate. When unsure, confirm the URI provided by the database administrator or service provider.

## Direct URIs with bolt

The URI `bolt://host:7687` creates a direct driver. The driver connects to the exact host and port specified, without fetching a routing table to forward transactions to other members.

Example:

~~~text
bolt://db01.internal.example:7687
~~~

This approach is suitable when:

- The application needs to connect to a standalone Neo4j instance.
- An administrative task must target a specific machine.
- External infrastructure is already responsible for selecting the target node and providing an appropriate endpoint.
- Connecting to a specific cluster member is needed for an intentional operational purpose.

A direct driver does not automatically discover cluster topology, does not automatically fail over to another primary if the target host fails, and does not distribute read transactions to secondaries. If that host stops operating, the application needs an external failover mechanism or endpoint reconfiguration.

### Java Driver Example with Direct URI

~~~java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Session;

public class DirectConnectionExample {

    public static void main(String[] args) {
        String uri = "bolt://db01.internal.example:7687";
        String username = "neo4j";
        String password = System.getenv("NEO4J_PASSWORD");

        try (Driver driver = GraphDatabase.driver(
                uri,
                AuthTokens.basic(username, password))) {

            driver.verifyConnectivity();

            try (Session session = driver.session()) {
                String result = session.executeRead(tx ->
                    tx.run("RETURN 'connected' AS status")
                        .single()
                        .get("status")
                        .asString()
                );

                System.out.println(result);
            }
        }
    }
}
~~~

`GraphDatabase.driver(...)` creates the `Driver` and connection pool; creating the `Driver` object does not necessarily open a network connection immediately. `verifyConnectivity()` actively verifies the connection and authentication credentials. `executeRead(...)` declares a read operation in a transaction, but because the driver is direct, the operation still runs on the specified host.

`Driver` is thread-safe and expensive to initialize. Applications should create a single shared instance instead of creating a new `Driver` for each request. Close the `Driver` when the application stops to release the connection pool.

## Routing URIs with neo4j

The URI `neo4j://host:7687` creates a routing driver. The driver connects to the entry address, receives a routing table from the server, and then uses the addresses in the table to send transactions to the appropriate member.

Example:

~~~text
neo4j://cluster-entry.internal.example:7687
~~~

The routing driver can be used with a causal cluster as well as some standalone configurations that support the routing interface. When connecting to a cluster, the driver discovers the members and their roles, then selects a server according to the transaction's access mode.

General flow:

~~~text
SDN Application
    |
    v
Neo4j Java Driver
    |
    | Connects to entry URI
    v
Cluster entry point
    |
    | Returns routing table
    v
Driver updates topology
    |
    +------> Primary: write transactions
    |
    +------> Secondary/read replica: read transactions
    |
    v
Driver periodically refreshes routing table
~~~

The entry URI is the starting point for cluster discovery, not necessarily the machine that will handle every query. After receiving the routing table, the driver can connect directly to the addresses advertised in the table.

The routing driver supports failover better than the direct driver because it can refresh the routing table and pick another member when topology changes. However, it does not guarantee the application will always connect successfully if the entire cluster is unavailable, the routing table is unreachable, or the advertised addresses cannot be reached from the client network.

### Java Driver Example with Routing URI

~~~java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

public class RoutingConnectionExample {

    public static void main(String[] args) {
        String uri = "neo4j://cluster-entry.internal.example:7687";
        String username = "neo4j";
        String password = System.getenv("NEO4J_PASSWORD");

        try (Driver driver = GraphDatabase.driver(
                uri,
                AuthTokens.basic(username, password))) {

            driver.verifyConnectivity();

            SessionConfig sessionConfig = SessionConfig.builder()
                .withDatabase("neo4j")
                .build();

            try (Session session = driver.session(sessionConfig)) {
                long personCount = session.executeRead(tx ->
                    tx.run("MATCH (p:Person) RETURN count(p) AS total")
                        .single()
                        .get("total")
                        .asLong()
                );

                System.out.println("People: " + personCount);
            }
        }
    }
}
~~~

In the example, `executeRead(...)` marks the transaction as read so the routing driver can choose an appropriate read server. For write operations, use `executeWrite(...)`. If the application only uses default transactions without declaring the appropriate access mode, the driver may treat it as a read/write transaction and send it to the primary.

A routing URI can also connect to any cluster address as an entry point. However, if only one entry point is declared and that machine is unavailable, the driver cannot obtain a new routing table from that entry point itself. Discovery resilience can be improved using DNS with multiple A/AAAA records, a custom address resolver, or a stable entry endpoint managed by infrastructure.

## How Do Direct and Routing Differ?

| Criterion | Direct URI (`bolt`) | Routing URI (`neo4j`) |
|---|---|---|
| Initial target machine | Host in URI | Host in URI for discovery |
| Routing table | Not used | Used |
| Routes transactions by cluster role | No | Yes |
| Auto-discovers other members | No | Yes |
| Distributes read/write by access mode | No | Yes |
| Failover on cluster topology changes | Requires mechanism outside the driver | Driver can refresh routing table and select another server |
| Best suited for | Standalone or a specific host | Causal cluster or deployment supporting routing |

A common point of confusion: `neo4j://` is not exclusively for clusters. Neo4j 4.x and later provide a routing interface even for standalone instances; a routing driver can obtain a routing table from a single instance. Therefore, with modern standalone Neo4j, both `bolt://` and `neo4j://` can work. Choose `bolt://` when you need to target a specific host directly; choose `neo4j://` when you want to use the driver's routing mechanism.

With Neo4j 3.x standalone, the routing interface does not exist as in newer versions, so `bolt://` is the appropriate choice. The historical `bolt+routing://` scheme has been replaced by `neo4j://` in the 4.x driver/Neo4j line; do not use it in new configurations.

## TLS: +s and +ssc

Both direct and routing URIs have secure variants. The TLS suffix does not change whether the driver performs routing:

- `bolt+s://`: direct connection, enables TLS and verifies certificates against a trusted CA.
- `bolt+ssc://`: direct connection, enables TLS and accepts self-signed certificates.
- `neo4j+s://`: routing connection, enables TLS and verifies certificates against a trusted CA.
- `neo4j+ssc://`: routing connection, enables TLS and accepts self-signed certificates.

Example with Aura:

~~~text
neo4j+s://<instance-id>.databases.neo4j.io
~~~

Aura typically provides a `neo4j+s://` URI because the connection uses TLS with a verified certificate. Use the exact URI from the instance's connection details rather than guessing the hostname or changing the scheme.

Example for an internal environment using a CA certificate:

~~~text
neo4j+s://graph-cluster.example.com:7687
~~~

`+ssc` is useful for test environments using self-signed certificates. Do not choose it merely to bypass certificate errors in production; install the CA certificate properly and use `+s` whenever possible.

Do not arbitrarily mix trust/encryption settings in Driver Config with a URI scheme that already specifies TLS. The URI scheme determines the connection's security behavior; if a special trust strategy is needed, follow the Java Driver documentation for the exact version in use.

## Configuring URIs in Spring Boot and Spring Data Neo4j

Spring Boot auto-configures the Neo4j Driver from `spring.neo4j.*` properties. SDN uses this Driver for repositories, `Neo4jTemplate`, and `Neo4jClient`.

### Direct Connection to a Single Machine

Example `application.properties` for a local instance:

~~~properties
spring.neo4j.uri=bolt://localhost:7687
spring.neo4j.authentication.username=neo4j
spring.neo4j.authentication.password=${NEO4J_PASSWORD}
~~~

In production environments, supply the password via an environment variable or secret manager; do not commit credentials to the repository.

### Routing Connection to a Cluster

Simply change the URI to the routing scheme and entry point host:

~~~properties
spring.neo4j.uri=neo4j://cluster-entry.internal.example:7687
spring.neo4j.authentication.username=neo4j
spring.neo4j.authentication.password=${NEO4J_PASSWORD}
~~~

For a cluster with TLS enabled using a CA certificate:

~~~properties
spring.neo4j.uri=neo4j+s://cluster-entry.internal.example:7687
spring.neo4j.authentication.username=neo4j
spring.neo4j.authentication.password=${NEO4J_PASSWORD}
~~~

There is no need to create a separate Driver bean just to use routing if Spring Boot already auto-configures the Driver. SDN repositories and `Neo4jClient` will use the Spring-managed Driver. If you define a Driver bean manually, make sure it replaces the default configuration properly and is closed with the application lifecycle.

### Verifying Connectivity on Application Startup

You can inject the Driver to verify connectivity and inspect server information:

~~~java
import org.neo4j.driver.Driver;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class Neo4jConnectionCheck {

    @Bean
    ApplicationRunner verifyNeo4jConnection(Driver driver) {
        return args -> driver.verifyConnectivity();
    }
}
~~~

`verifyConnectivity()` helps detect invalid URIs, credentials, TLS, or network issues early. It does not replace continuous cluster health checks, nor does it prove every member in the routing table is reachable from the application. Check driver logs and advertised address configuration if the initial connection succeeds but queries to other members fail.

## Read and Write Routing in a Cluster

In a causal cluster, the primary can handle both reads and writes. Secondaries/read replicas serve reads and receive data replicated from the primary; secondaries do not handle regular write transactions. The routing driver uses the access mode to select the appropriate server group.

With the Neo4j Java Driver:

~~~java
long count = session.executeRead(tx ->
    tx.run("MATCH (p:Person) RETURN count(p) AS total")
        .single()
        .get("total")
        .asLong()
);

String created = session.executeWrite(tx ->
    tx.run("""
        CREATE (p:Person {employeeCode: $code})
        RETURN p.employeeCode AS code
        """, org.neo4j.driver.Values.parameters("code", "E-9001"))
        .single()
        .get("code")
        .asString()
);
~~~

In SDN, read operations need to be marked with a read-only transaction when you want the driver to route them to secondaries. SDN and the Java Driver do not parse Cypher to infer which queries are read-only; therefore, a read query via a custom method is not automatically treated as read-only in every case.

Example repository:

~~~java
import java.util.List;
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    List<Person> findByActiveTrue();
}
~~~

SDN service example:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PersonQueryService {

    private final PersonRepository people;

    public PersonQueryService(PersonRepository people) {
        this.people = people;
    }

    @Transactional(readOnly = true)
    public Iterable<Person> findActivePeople() {
        return people.findByActiveTrue();
    }
}
~~~

Built-in repository read methods such as `findById`, `findAllById`, `findAll`, and predefined existence methods may be marked read-only by default. For custom services/queries, verify transaction metadata and declare `@Transactional(readOnly = true)` when appropriate.

Read routing may return slightly stale data compared to the primary due to replication. If a use case requires reading immediately what was just written, causal consistency must be ensured; do not arbitrarily remove read-only just to force all queries onto the primary if such consistency is not required.

## Routing URIs Do Not Replace Bookmarks

Routing and bookmarks solve two different problems:

- **Routing URIs** help the driver discover the cluster and select servers by access mode.
- **Bookmarks** carry causal consistency information so a subsequent transaction can wait until data from a previous transaction has been applied.

A routing driver can send read transactions to a secondary. If a read operation must see data just committed in a prior transaction, bookmarks allow the driver to preserve causal ordering. SDN manages bookmarks internally for consecutive transactions on the same thread or within the same reactive stream; typical SDN applications do not need to pass bookmarks manually on each repository call.

For applications using multiple Drivers/sessions or exchanging bookmarks across multiple processes, look into the Java Driver's bookmark manager and bookmark APIs. Do not assume that merely switching from `bolt://` to `neo4j://` automatically gives read-your-own-writes across all sessions.

## DNS, Advertised Addresses, and Network Reachability

The routing driver receives a routing table from the server. This table contains the addresses of the members that the driver needs to connect to. Therefore, being able to reach only the entry point host is not enough.

Common deployment issues:

- The server advertises internal hostnames that only resolve in a different subnet.
- The firewall allows connections to the entry point but blocks the Bolt addresses listed in the routing table.
- Containers or Kubernetes pods resolve DNS differently from the machines running Neo4j.
- The certificate does not include the advertised hostname in its Subject Alternative Name (SAN).
- Only one entry point is configured and that entry point goes down.
- Advertised address configuration returns private IPs unreachable from external client networks.

In a self-managed cluster, administrators must configure routing listen/advertised addresses so clients receive reachable endpoints. A driver custom resolver can help map an entry point address to an initial set of addresses, but a resolver does not automatically fix addresses advertised by the server in the routing table. Therefore, fix the server/network configuration properly instead of patching only the client.

If cluster members are published via DNS with multiple A/AAAA records, the driver can use those addresses as entry points. If using a resolver, the addresses must be valid hosts with corresponding Bolt ports. Do not put HTTP endpoints or browser addresses into the Java Driver connection URI.

## Connection Diagnostics and Common Errors

Connectivity can be verified directly using the Java Driver:

~~~java
try (Driver driver = GraphDatabase.driver(
        "neo4j://cluster-entry.internal.example:7687",
        AuthTokens.basic("neo4j", System.getenv("NEO4J_PASSWORD")))) {

    driver.verifyConnectivity();
    System.out.println(driver.getServerInfo());
}
~~~

If `verifyConnectivity()` succeeds but queries in the cluster still fail, check the routing table, advertised addresses, DNS, firewall, certificate hostnames, and database permissions. `verifyConnectivity()` confirms the driver can connect to the database via the URI; it does not prove that every advertised cluster address is reachable.

| Symptom | Common cause | Resolution |
|---|---|---|
| Direct connection works but routing fails | Client cannot reach addresses in the routing table | Check advertised addresses, DNS, and firewall |
| Write transaction fails when connecting directly to a secondary | Direct driver does not automatically route writes to primary | Use `neo4j://` or connect directly to the primary when operationally required |
| Reads are not distributed to replicas | Transaction is treated as read/write | Use `executeRead` or `@Transactional(readOnly = true)` |
| Driver does not fail over when a host stops | Using direct `bolt://` or only having an unavailable entry point | Use a routing URI and multiple entry points / appropriate DNS |
| Certificate error after enabling TLS | Hostname does not match certificate or CA is not trusted | Check SAN, trust store, and choose `+s` properly |
| Aura rejects URI | Wrong host or scheme used | Use the `neo4j+s://` URI provided by Aura |
| Neo4j 3.x standalone cannot use `neo4j://` | Server does not provide a routing interface | Use `bolt://` or upgrade the server |
| Using `bolt+routing://` in new configuration | Historical scheme has been superseded | Use `neo4j://` |
| App connects to entry point but fails on query | Routing table contains unreachable addresses | Fix server routing advertised address and network |

## URI Selection Workflow

When configuring a new SDN application:

1. Determine whether the database is standalone or a causal cluster.
2. Determine the server version and TLS protocol provided.
3. If you need to connect to a specific host, choose `bolt`, `bolt+s`, or `bolt+ssc`.
4. If you want the driver to auto-discover topology and route read/write, choose `neo4j`, `neo4j+s`, or `neo4j+ssc`.
5. Configure the URI, username, and password in `spring.neo4j.*`.
6. Verify connectivity using `Driver.verifyConnectivity()`.
7. For a cluster, confirm all advertised addresses are reachable from the application.
8. Mark read-only transactions for read queries that should be routed to secondaries.
9. Verify bookmarks/causal consistency for use cases that require reading newly written data.
10. Test behavior when an entry point or a cluster member becomes temporarily unavailable.

## Practice Exercises

With a Spring Data Neo4j application managing `Person`, `Department`, and the `WORKS_IN` relationship, perform the following:

1. Connect to a standalone Neo4j instance using `bolt://localhost:7687`.
2. Switch to `neo4j://localhost:7687` on a Neo4j version with a routing interface and observe connection behavior.
3. Use the Java Driver with `executeRead` to count `Person` nodes.
4. Use `executeWrite` to create a `Person` and verify the node is saved.
5. Connect to a cluster using `neo4j://` and inspect the routing table/driver logs.
6. Try connecting to a specific member using `bolt://` and explain why operations do not automatically move to another server.
7. Configure Spring Boot with `spring.neo4j.uri` for both a direct URI and a routing URI.
8. Enable TLS in a test environment, comparing `+s` and `+ssc` with a CA certificate and a self-signed certificate.
9. Mark a service method with `@Transactional(readOnly = true)` and verify read query routing in a cluster.
10. Run a write transaction followed by a read in SDN and observe the internal bookmark mechanism.
11. Try configuring an unreachable advertised address and read the error from driver logs.
12. Write connection configuration documentation for local, staging, and production, stating clearly the rationale for scheme choices and network/TLS requirements.

When deploying SDN with Neo4j, choose `bolt://` if you need to target a single machine directly and `neo4j://` if you want the driver to discover the cluster, route reads/writes, and update topology. Combine the TLS suffix matching the server's certificate, configure read-only transactions for read queries in a cluster, and verify advertised addresses from the actual network running the application.

Official references:

- [Neo4j Java Driver Manual - Connection](https://neo4j.com/docs/java-manual/current/connect/)
- [Neo4j Java Driver Manual - Advanced connection information](https://neo4j.com/docs/java-manual/current/connect-advanced/)
- [Neo4j Operations Manual - Routing and load balancing](https://neo4j.com/docs/operations-manual/current/clustering/setup/routing/)
- [Spring Boot - Connecting to a Neo4j database](https://docs.spring.io/spring-boot/reference/data/nosql.html)
- [Spring Data Neo4j FAQ - Using a cluster](https://docs.spring.io/spring-data/neo4j/reference/faq.html)

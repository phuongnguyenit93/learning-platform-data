# Contact points, local datacenter, keyspace, and authentication credentials

When a **Spring Data Cassandra** application starts up, a large share of failures happen **before** any repository or `CassandraTemplate` executes a query: the driver cannot reach any node, does not know the local datacenter, cannot find the keyspace, or is rejected during authentication. Understanding these four parameters correctly is the first requirement for stable Apache Cassandra access in a distributed environment.

This lesson belongs to the **Connection Configuration** chapter of the **SPRING_DATA_CASSANDRA** module. We will configure a Spring Boot application, trace the path from contact points to the Cassandra cluster, distinguish a keyspace from tables and partition keys, handle accounts/secrets securely, and verify the connection with an entity, repository, and CQL. The examples use Spring Boot 3.x with Spring Data Cassandra and Java Driver 4.x; if your project uses a different version line, verify property names and APIs against your actual version.

## 1. The four parameters and each parameter's responsibility

| Parameter | Example | Which question does it answer? | Consequence when wrong |
|---|---|---|---|
| **Contact points** | `cass-1.internal:9042`, `cass-2.internal:9042` | Which addresses should the driver **initially** use to find the cluster? | Fails to bootstrap or only hits unreachable addresses |
| **Local datacenter** | `dc1` | Which datacenter should the driver treat as **local** for routing? | Driver fails to initialize properly or routes unexpectedly |
| **Keyspace** | `app_data` | Which data namespace do CQL tables belong to by default? | Keyspace/table not found error, or querying the wrong data |
| **Authentication** | Username + password | Which account does the application use to authenticate with the cluster? | Login failure or insufficient read/write permissions |

A conceptual diagram:

~~~text
Spring Boot / Spring Data Cassandra
         |
         | application.yml or CqlSession configuration
         v
   Cassandra Java Driver (CqlSession)
         |
         +-- Contact points: initial nodes to discover topology
         +-- Local datacenter: prefer nodes in the corresponding DC
         +-- Credentials + TLS: authenticate and protect transport
         +-- Keyspace: default table context
         |
         v
     Cassandra cluster
         |
         +-- dc1: node-a, node-b, node-c
         +-- dc2: node-d, node-e, node-f
         |
         +-- keyspace app_data
               +-- device_state_by_id
               +-- events_by_device_day
~~~

**A contact point is not a partition key** and **a keyspace is not a node**. The driver discovers nodes and routes statements; Cassandra determines replicas based on the partition key and the keyspace's replication configuration. This distinction avoids a common misconception: "specifying a node's address determines that data will be stored on that node."

## 2. Contact points: a starting point, not a fixed list of every replica

**Contact points** are one or more `host:port` addresses that the driver connects to when initializing `CqlSession`. Once it reaches the cluster, the Java Driver fetches metadata to discover the remaining nodes and updates its topology. The driver does not simply send every statement to the first contact point.

Example of a three-node cluster in datacenter `dc1`:

~~~text
dc1
├── cass-1.internal   10.10.1.11:9042
├── cass-2.internal   10.10.1.12:9042
└── cass-3.internal   10.10.1.13:9042
~~~

The application can bootstrap from two points:

~~~yaml
spring:
  cassandra:
    contact-points:
      - cass-1.internal:9042
      - cass-2.internal:9042
~~~

Using multiple valid contact points helps bootstrapping if one point is temporarily unavailable. In production, contact points must be addresses **actually reachable by the application**, and the node addresses advertised by the cluster after discovery must also be reachable on the application's network.

### 2.1. Which port is used?

- **9042/TCP** is typically the **CQL native transport** port for Cassandra and the Java driver.
- Ports for node-to-node communication or JMX do not substitute for the CQL port.
- If the system changes the native transport port, declare the exact port in operation; do not assume every cluster always uses `9042`.
- Check DNS, firewalls, network policies, security groups, and connectivity between containers/pods/application hosts and the Cassandra nodes.

### 2.2. `localhost` depends on where the application runs

When an application runs directly on the same machine as a development Cassandra instance, `127.0.0.1:9042` can work. However, when the application runs in **a different Docker container**, `localhost` points to the application container itself, not the Cassandra container. In that case, use the DNS/service name on the shared network (for example `cassandra:9042`), depending on your deployment setup.

In Kubernetes, Services/DNS and the addresses Cassandra **advertises** must be designed so the driver can discover and connect to actual nodes. Being able to reach a Service does not guarantee that every node address discovered by the driver is reachable.

### 2.3. Contact points do not govern data distribution

The statement:

~~~sql
SELECT * FROM app_data.device_state_by_id
WHERE device_id = 4f91c3ec-c09f-4e99-bf22-b6138bc64510;
~~~

uses `device_id` as the partition key. Cassandra determines replicas by token, keyspace replication, and topology. Putting a node name in the contact points list **does not force** this device's data to reside on that node.

## 3. Local datacenter: the cluster's actual DC name

A **Datacenter (DC)** is Cassandra's logical topology unit. In multi-DC systems, applications usually prefer nodes in the same DC to reduce latency, cross-region transfer costs, and improve locality control. Java Driver 4 uses a **local datacenter** to identify local nodes under its load-balancing policy.

Example:

~~~yaml
spring:
  cassandra:
    local-datacenter: dc1
~~~

`dc1` must match **the DC name published by Cassandra**, not an AWS region name or an arbitrary environment label. You can check it using an admin tool such as `nodetool status` (which displays `Datacenter: ...` groups) or cluster metadata.

~~~text
Datacenter: dc1
===============
Status=Up/Down
|/ State=Normal/Leaving/Joining/Moving
--  Address       Load        Tokens  Owns  Host ID  Rack
UN  10.10.1.11    ...
UN  10.10.1.12    ...
UN  10.10.1.13    ...
~~~

The snippet above only illustrates the DC label and `UN` status; actual load, tokens, racks, and node UUIDs depend on your real cluster. If the cluster uses `datacenter1`, you must configure `datacenter1`, not change it to `dc1` just to match the example.

### 3.1. What if the application and cluster span two DCs?

Suppose `dc1` is in Hanoi and `dc2` is in Singapore. An application instance running near `dc2` should normally route to nodes in `dc2`, provided the keyspace is appropriately replicated there and business requirements allow it. Do not choose a DC merely based on an arbitrary contact point node.

Actual behavior is also shaped by load balancing, topology, availability, and consistency level settings; `local-datacenter` **does not automatically replicate data** into that DC.

### 3.2. Relationship to consistency

- `LOCAL_ONE`: reads/writes require a response from one replica in the local DC according to the operation's consistency semantics.
- `LOCAL_QUORUM`: requires a majority of replicas in the local DC for the keyspace/replication in use. If the replication factor in `dc1` is 3, local quorum is 2.
- `local-datacenter` is a routing choice in the driver; **replication factor** is a keyspace property; **consistency level** is the acknowledgment requirement of an operation. These are three related but distinct concepts.

Choose consistency based on required consistency guarantees, fault tolerance, and business SLAs—not merely because the application declared `local-datacenter`.

## 4. Keyspace: table namespace and replication policy

A **Keyspace** groups CQL tables and carries information about how data is replicated. Applications usually configure a default keyspace to avoid writing `keyspace.table` in every query.

Example of a production keyspace with three replicas in `dc1`:

~~~sql
-- Run by an administrator/pipeline with permission to create keyspaces.
-- Ensure dc1 exists and has enough nodes before choosing RF=3.
CREATE KEYSPACE IF NOT EXISTS app_data
WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'dc1': 3
}
AND durable_writes = true;
~~~

Replication factor 3 in the example is a **deployment decision**, not a mandatory value for every cluster. On a single-node learning cluster, RF 3 does not have enough replicas to satisfy high consistency requirements; configure replication to match your node count and actual goals.

The application points to the keyspace:

~~~yaml
spring:
  cassandra:
    keyspace-name: app_data
~~~

Then the CQL:

~~~sql
SELECT * FROM device_state_by_id WHERE device_id = ?;
~~~

resolves within the default `app_data` keyspace context once the session has selected that keyspace. Explicitly qualified statements like `app_data.device_state_by_id` can still be used when appropriate and permitted.

### 4.1. Distinguishing keyspace, table, partition, and tenant

| Level | Example | Contains / controls |
|---|---|---|
| Cluster | `orders-cluster` | Multiple nodes and DCs |
| Keyspace | `app_data` | Tables, replication policy |
| Table | `device_state_by_id` | Column schema, primary key |
| Partition | `device_id = ...` | A group of rows sharing a partition key |
| Row | `device_id = ...` with data columns | One record identified by the full primary key |

Do not default to creating **one keyspace per tenant** solely because an application is multi-tenant. A large number of keyspaces/tables carries schema and operational overhead; many systems include `tenant_id` in the primary key and enforce access control at the application layer. Choose a data isolation strategy based on specific security, scale, and operational requirements.

### 4.2. Keyspaces are not created automatically by connection configuration

Declaring `keyspace-name: app_data` **does not mean the keyspace already exists**. Before the application starts, the keyspace and tables must be created according to the project's migration/provisioning process. In production, avoid granting broad schema-modification privileges to the runtime API account.

Environments typically have dedicated workflows for CQL migrations and schema change control. Even though Spring Data Cassandra has schema management options for development, avoid relying on the application auto-creating or dropping schemas in production deployments.

## 5. Authentication: username, password, and CQL permissions

When a cluster enables authentication (for example Cassandra configured with `PasswordAuthenticator`), the application needs valid credentials. **Authentication** verifies identity; **authorization** determines where that role may read, write, or modify schema.

In Spring Boot:

~~~yaml
spring:
  cassandra:
    username: ${CASSANDRA_USERNAME}
    password: ${CASSANDRA_PASSWORD}
~~~

`CASSANDRA_USERNAME` and `CASSANDRA_PASSWORD` here are **environment variables** supplied by the runtime environment. Values must not be hardcoded in source code or committed in configuration files containing real passwords.

### 5.1. Least privilege

An API runtime account usually only needs read and/or write permissions on the business keyspaces/tables. This account typically does not need `CREATE KEYSPACE`, `ALTER`, or `DROP`. For example, executed by an administrator after creating the role:

~~~sql
-- The app_rw role has been created and authenticated per cluster policy.
GRANT SELECT ON KEYSPACE app_data TO app_rw;
GRANT MODIFY ON KEYSPACE app_data TO app_rw;
~~~

Permission syntax and mechanisms may differ with managed Cassandra or cloud IAM integrations. In such cases, prefer the provider-supported mechanism and verify least-privilege grants.

An account can **log in successfully** yet still receive an `Unauthorized` error when accessing a table; in that case the issue is **authorization**, not DNS or contact points.

### 5.2. Protecting transport

A username/password **does not encrypt** network traffic. In production environments, connections to Cassandra should be designed with **TLS**, server certificate/truststore validation, and an appropriate authentication policy. Detailed configuration depends on Spring Boot, the Java Driver, and your infrastructure; with cloud/managed Cassandra, you may need a secure connect bundle or provider-specific configuration.

Do not disable certificate verification to work around TLS errors in production. Check the CA, hostname, certificate expiration, hostname verification, and paths to the truststore/certificate.

### 5.3. Secrets and credential lifecycle

- Store secrets in a secret manager, Kubernetes Secret, or approved secure configuration mechanism; never write passwords to logs or URLs.
- Use least-privilege credentials scoped to each specific environment (dev/staging/prod).
- When rotating passwords, know when the application must recreate its session or restart to pick up the new credentials. Changing environment variables on a running process does not automatically update an existing session.
- Carefully verify how monitoring systems mask secret values in configurations, error reports, and diagnostic dumps.

## 6. Complete Spring Boot configuration

For a Spring Boot 3.x application using a Cassandra starter and Spring Data Cassandra, the following example captures the four core values:

~~~yaml
# application.yml — example for an environment with dc1 and an existing keyspace.
spring:
  cassandra:
    contact-points:
      - cass-1.internal:9042
      - cass-2.internal:9042
    local-datacenter: dc1
    keyspace-name: app_data
    username: ${CASSANDRA_USERNAME}
    password: ${CASSANDRA_PASSWORD}
    schema-action: none
~~~

Spring Boot configures the Java Driver/Cassandra session and Spring Data Cassandra via auto-configuration matching the dependencies on the classpath. When using this approach, you normally **do not need to manually define an extra `CqlSession`**.

**Version boundary:** in some Spring Boot 2.x projects, properties use the `spring.data.cassandra.*` prefix; Spring Boot 3.x uses `spring.cassandra.*`. Do not mix the two forms from memory: verify the Spring Boot version and configuration metadata in your project. Advanced driver properties can also be configured through the Java Driver's own configuration mechanism.

### 6.1. Separating runtime environments

An application typically needs different contact points and keyspaces across environments:

~~~yaml
# application-local.yml — example only for a development machine.
spring:
  cassandra:
    contact-points:
      - 127.0.0.1:9042
    local-datacenter: datacenter1
    keyspace-name: app_data_local
~~~

Local values are only valid when the actual cluster has DC `datacenter1` and keyspace `app_data_local`. Activate the `local` Spring profile according to your project's convention, and never copy local configuration to production.

For applications running in Docker/Kubernetes, replace `127.0.0.1` with the service name or internal node addresses valid for the runtime network. Real-world configurations also need TLS security, secret management, timeouts, resource limits, and operational observability.

### 6.2. About Spring Data Cassandra connectivity

Spring Data Cassandra provides common abstractions:

- `CassandraRepository`: CRUD operations and interface-declared queries.
- `CassandraTemplate`/`CassandraOperations`: template-based data access supporting flexible queries and mapping.
- `ReactiveCassandraTemplate` and reactive repositories: `Mono/Flux` pipelines for reactive applications.

All of these abstractions depend on **valid connection configuration**. Switching from a repository to a template or reactive API does not resolve missing keyspaces, wrong local DCs, or insufficient permissions.

## 7. Configuring CqlSession directly without auto-configuration

When you need programmatic configuration or want to use Spring Data Cassandra without relying on Spring Boot auto-configuration, you can build `CqlSession`:

~~~java
import java.net.InetSocketAddress;
import com.datastax.oss.driver.api.core.CqlSession;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class CassandraSessionConfig {

    @Bean(destroyMethod = "close")
    CqlSession cqlSession(
            @Value("${app.cassandra.host}") String host,
            @Value("${app.cassandra.port:9042}") int port,
            @Value("${app.cassandra.local-datacenter}") String dc,
            @Value("${app.cassandra.keyspace}") String keyspace,
            @Value("${app.cassandra.username}") String username,
            @Value("${app.cassandra.password}") String password) {

        return CqlSession.builder()
                .addContactPoint(new InetSocketAddress(host, port))
                .withLocalDatacenter(dc)
                .withKeyspace(keyspace)
                .withAuthCredentials(username, password)
                .build();
    }
}
~~~

For the example to work, `app.cassandra.*` values must be supplied by application configuration. This is an **alternative** to the session auto-configured by Spring Boot and should not accidentally be declared redundantly. The example only illustrates the four basic elements; add TLS and driver configuration for production environments.

### 7.1. Why use a single lifecycle-managed CqlSession?

`CqlSession` is relatively heavyweight: it maintains topology state and cluster connections. Do not create and close a session on **every HTTP request** or every repository call. Typically use a single shared bean tied to the application lifecycle; on shutdown, Spring calls `close()` to release resources.

The driver handles connection pooling and topology; you do not need to create multiple `CqlSession` instances to "parallelize" individual CQL statements.

## 8. Verifying the connection with CQL and a Spring Data query

First, an administrator creates the table required by the business domain:

~~~sql
CREATE TABLE IF NOT EXISTS app_data.device_state_by_id (
    device_id uuid PRIMARY KEY,
    status text,
    updated_at timestamp
);
~~~

In Spring Data Cassandra, the entity can be defined as:

~~~java
import java.time.Instant;
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("device_state_by_id")
public class DeviceState {
    @PrimaryKey("device_id")
    private UUID deviceId;

    @Column("status")
    private String status;

    @Column("updated_at")
    private Instant updatedAt;

    public DeviceState() {}

    public UUID getDeviceId() { return deviceId; }
    public void setDeviceId(UUID deviceId) { this.deviceId = deviceId; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
    public Instant getUpdatedAt() { return updatedAt; }
    public void setUpdatedAt(Instant updatedAt) { this.updatedAt = updatedAt; }
}
~~~

A repository:

~~~java
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface DeviceStateRepository
        extends CassandraRepository<DeviceState, UUID> {
}
~~~

Once Spring creates the `DeviceStateRepository` bean, the query:

~~~java
Optional<DeviceState> state = repository.findById(deviceId);
~~~

accesses the `device_state_by_id` table in the session's default keyspace, using `device_id` as the partition key. `deviceId` is a `UUID` provided by the API or business logic; `findById` returns `Optional.empty()` if no row exists.

Equivalent query via `CassandraTemplate`:

~~~java
// In a service with CassandraTemplate template injected:
DeviceState state = template.selectOneById(deviceId, DeviceState.class);
// No row found: may return null.
~~~

These queries only succeed when **the session can connect to the cluster, the account has permissions, the keyspace exists, and the table matches the schema**. If the table is missing, that is a schema/data setup error—not evidence that you need to switch from `CassandraRepository` to `ReactiveCassandraRepository`.

### 8.1. Checking connectivity and schema separately

When permitted, a CQL tool can inspect metadata:

~~~sql
-- Info of the node handling the statement (in the system keyspace).
SELECT cluster_name, data_center FROM system.local;

-- Check whether the keyspace exists.
SELECT keyspace_name
FROM system_schema.keyspaces
WHERE keyspace_name = 'app_data';

-- Check whether the table exists in the keyspace.
SELECT table_name
FROM system_schema.tables
WHERE keyspace_name = 'app_data'
  AND table_name = 'device_state_by_id';
~~~

Running `cqlsh` successfully from an admin workstation **does not prove** that an application running in Docker/Kubernetes has matching DNS, networking, TLS, and credentials. Run verification from **the application's network environment** or through a controlled health check.

## 9. Common errors and how to isolate them

| Symptom | Possibilities to check | Appropriate action |
|---|---|---|
| Driver cannot connect to contact points | Wrong host, DNS failure, firewall, CQL port closed | Test DNS/TCP from where the app runs and check actual addresses/ports |
| Contact point connects but other nodes are unusable | Nodes advertise addresses unreachable from the app network | Inspect topology and advertised node addresses |
| Local datacenter error or no matching nodes | Wrong DC name, load-balancing config mismatches topology | Cross-check `nodetool status`/cluster metadata and configure the right DC name |
| `AuthenticationException` or login rejected | Wrong username/password; cluster uses another auth mechanism | Verify secrets, auth mechanism, and credential lifecycle |
| `Unauthorized` on SELECT/INSERT | Role lacks data permissions | Check grants per keyspace/table without over-broadening privileges |
| Keyspace not found | Keyspace not created yet or wrong name | Check `system_schema.keyspaces` and migrations |
| `unconfigured table` / table does not exist | Wrong default keyspace, wrong table name, migration not run | Cross-check `@Table`, schema, and session keyspace |
| TLS handshake/SSL errors | CA/truststore/hostname/certificate mismatch | Fix certificate chain and trust configuration |
| Starts up but queries are slow/time out | Hot partition, consistency, cluster load, network, driver settings | Measure p95/p99, tombstones, timeouts, and query-driven table design |

A **timeout** error alone does not prove the host or credentials are wrong; timeouts can occur after a connection is established when the cluster cannot fulfill a statement in time. Conversely, an application can connect successfully yet lack permissions on a specific keyspace.

### 9.1. A repeatable diagnostic sequence

1. **Check the environment:** which host, container, pod, or cloud network is the app running in, and which DNS is used?
2. **Check transport:** are contact points and ports reachable, and do nodes discovered by the driver have valid addresses?
3. **Check topology:** does the local DC name match what the cluster reports?
4. **Check security:** are TLS handshake, certificates, username/password, and CQL permissions accurate?
5. **Check schema:** do the keyspace and tables exist at the expected migration version?
6. **Check queries:** partition key, consistency, paging, hot partitions, concurrent request volume, and driver timeouts.

Isolating errors step by step avoids changing timeouts, contact points, passwords, and consistency all at once and not knowing which change actually solved the problem.

## 10. How does connection configuration relate to distributed performance?

A successful connection is only a prerequisite. To meet SLAs, examine **topology, schema, and load** together.

### 10.1. Do not confuse connection config with partition key design

Suppose the schema is:

~~~sql
CREATE TABLE app_data.events_by_device_day (
    device_id uuid,
    day_bucket date,
    event_id timeuuid,
    event_type text,
    PRIMARY KEY ((device_id, day_bucket), event_id)
) WITH CLUSTERING ORDER BY (event_id DESC);
~~~

An efficient query for that access path:

~~~sql
SELECT event_id, event_type
FROM app_data.events_by_device_day
WHERE device_id = ?
  AND day_bucket = ?
LIMIT 50;
~~~

Even when contact points, local DC, and keyspace are completely right, a device generating millions of events per day can still create a very large or hot partition. Changing contact points **does not change the partition key**. You must evaluate time buckets, read bounds, paging, and write distribution characteristics.

### 10.2. The driver and CassandraTemplate

For large queries, Cassandra normally returns data in pages. The driver supports paging, and Spring Data Cassandra provides corresponding query/paging APIs. Do not run an unbounded `findAll()` to "test whether the connection is fast."

Settings to measure and tune under load:

- **Request timeout:** set according to SLAs, but avoid huge timeouts that hide query or cluster problems.
- **Connection pool and concurrency:** use compatible driver configuration, limit in-flight operations, and never create a new session per request.
- **Page size/fetch size:** control memory usage and network round trips.
- **Consistency level:** choose based on replication, fault tolerance, and the operation's consistency requirements.
- **Retries:** apply safely only with idempotency and driver policies in mind; avoid retry storms when nodes are slow.
- **Observability:** track session initialization, available node count, p50/p95/p99 latency, timeouts, active request count, partition distribution, and authorization errors.

There is no single ideal timeout or pool size for every cluster. Benchmark under load, network latency, and data distributions representative of production.

## 11. Environment-based configuration exercise

Suppose a device management system has:

~~~text
Application running on: Kubernetes in DC dc2
Cassandra:
  dc1: cass-a1, cass-a2, cass-a3
  dc2: cass-b1, cass-b2, cass-b3
Native transport: 9042
Keyspace: telemetry_data
Application account: telemetry_api (granted SELECT/MODIFY permissions)
Authentication: enabled
Replication of telemetry_data: dc1=3, dc2=3
~~~

Determine the core configuration if the application can connect to nodes in `dc2`, and the password is injected via a secret.

A reference solution:

~~~yaml
spring:
  cassandra:
    contact-points:
      - cass-b1.internal:9042
      - cass-b2.internal:9042
    local-datacenter: dc2
    keyspace-name: telemetry_data
    username: telemetry_api
    password: ${CASSANDRA_PASSWORD}
~~~

Hostnames are illustrative only. Real-world security configuration must add TLS/trust and any infrastructure requirements. That `telemetry_data` has RF=3 in both DCs is already managed on the cluster; the application only declares the keyspace name and does not create replication via the YAML above.

**Self-check questions:**

1. Why do two working contact points not guarantee that the driver can reach every discovered node?
2. If `nodetool status` displays `datacenter1`, is `local-datacenter: dc1` correct?
3. Why does `keyspace-name` neither create the keyspace nor determine the partition key?
4. The application can log in, yet `SELECT` reports `Unauthorized`: should you fix contact points or check permissions?
5. Why does `localhost:9042` sometimes work on a developer machine but fail when running the same application in a container?
6. A cluster has RF=3 in `dc2`; how many local-DC replicas must respond for `LOCAL_QUORUM`?

**Answer hints:** (1) metadata may advertise node addresses unreachable from the application network; (2) no, you must use the actual name `datacenter1`; (3) the keyspace provides context and replication, while schema/primary keys are defined separately; (4) check authorization; (5) `localhost` points to the container itself; (6) two replicas.

## 12. Pre-deployment checklist

- [ ] At least one valid contact point exists; redundancy is recommended and discovered nodes must also be reachable.
- [ ] The exact local DC name has been confirmed from Cassandra.
- [ ] The keyspace exists with replication suited to the topology and SLA.
- [ ] Schemas/tables are explicitly provisioned and migrated before the app depends on them.
- [ ] Credentials come from secrets, not hardcoded in repositories or logs.
- [ ] The application role has least-privilege permissions, separated from the schema-admin account.
- [ ] TLS is configured and certificates are verified per environment requirements.
- [ ] A single lifecycle-managed `CqlSession` is used, never one session per request.
- [ ] Connectivity has been tested **from the exact runtime network** of the application.
- [ ] A small partition-key query has been executed and verified against the right keyspace/table.
- [ ] Timeouts, latency, available node count, paging, and hot-partition issues are monitored.

## References

- [Spring Boot Reference — Working with NoSQL Technologies, Cassandra](https://docs.spring.io/spring-boot/reference/data/nosql.html#data.nosql.cassandra).
- [Spring Data Cassandra — Configuration](https://docs.spring.io/spring-data/cassandra/reference/cassandra/configuration.html).
- [Spring Data Cassandra — CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html).
- [Apache Cassandra — CQL Data Definition](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/ddl.html).
- [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/latest/cassandra/developing/data-modeling/index.html).

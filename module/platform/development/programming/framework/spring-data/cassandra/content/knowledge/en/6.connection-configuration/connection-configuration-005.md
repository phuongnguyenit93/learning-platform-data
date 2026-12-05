# Java configuration with AbstractCassandraConfiguration

## 1. The problem: who configures Cassandra connectivity in a Spring app?

When using **Spring Data Cassandra** to work with Apache Cassandra, an application needs at least initial node addresses to connect to, the CQL port, the **local data center**, the keyspace, and how to map entities. From that information, Spring Data and the Java Driver establish the CQL session, converters, templates, and repository infrastructure.

There are two common configuration approaches:

1. **Spring Boot auto-configuration:** declare `spring.cassandra.*` properties; Spring Boot creates most required beans. This is usually the simplest choice when an application uses standard configuration.
2. **Java configuration with `AbstractCassandraConfiguration`:** write a `@Configuration` class extending Spring Data Cassandra's base configuration class, overriding methods such as `getKeyspaceName()`, `getContactPoints()`, `getPort()`, and `getLocalDataCenter()`. This is useful when you want explicit control over how the session is built, entity scanning scope, or infrastructure customizations.

This lesson explores the second approach. The goal is to understand **when to use Java configuration, what that class creates, how to wire repositories/`CassandraTemplate`, and how to avoid overlapping configuration with Spring Boot**. The examples focus on the Spring Data Cassandra generation using **Java Driver 4.x** (typically found in Spring Boot 3.x / Spring Data Cassandra 4.x); for other versions, check the corresponding APIs.

> `AbstractCassandraConfiguration` belongs to **Spring Data Cassandra**. It is a class providing base configuration; it is **not** a Cassandra coordinator and does not operate the cluster. Coordinator is the role of a **Cassandra node** that receives and processes an individual CQL request in the distributed system.

## 2. Initialization flow and the role of each component

```mermaid
flowchart TD
    A["Spring ApplicationContext"] --> B["CassandraJavaConfig<br/>extends AbstractCassandraConfiguration"]
    B --> C["Contact points<br/>port / local DC / keyspace"]
    B --> D["CassandraMappingContext<br/>CassandraConverter"]
    C --> E["CqlSession / Java Driver"]
    D --> F["CassandraTemplate"]
    E --> F
    F --> G["CassandraRepository"]
    E --> H["Direct CQL"]
    G --> I["Service / Controller"]
    H --> I
```

Meaning of the components:

| Component | Function | When does the app touch it? |
| --- | --- | --- |
| `AbstractCassandraConfiguration` | Provides multiple Spring Data Cassandra infrastructure beans based on overridden configuration methods. | When you need to manage configuration in Java rather than relying solely on Boot. |
| `CqlSession` | Java Driver 4.x session for sending CQL and managing cluster metadata, connection pooling, and load balancing. | When executing CQL statements directly or when Spring Data executes requests. |
| `CassandraMappingContext` / `CassandraConverter` | Describes entities and converts between Java objects and Cassandra data. | Behind `@Table`, `@PrimaryKey`, templates, and repositories. |
| `CassandraTemplate` | Data access API supporting mapping, `Query`, and Java results. | When a query needs more flexible control than repository methods provide. |
| `CassandraRepository` | Repository abstraction for entity and key-based data operations. | When implementing CRUD operations and appropriately structured queries. |
| `@EnableCassandraRepositories` | Enables repository scanning in the specified packages. | When explicitly registering repositories via Java configuration. |

The `AbstractCassandraConfiguration` class is instantiated by Spring at startup. It uses the values you supply to build the connection and mapping infrastructure; repositories and templates then use this same configuration. **Do not create a new `CqlSession` per HTTP request**: a session is designed to be reused, maintaining long-lived connections and metadata; Spring manages the lifecycle of the session it creates.

## 3. Preparing Cassandra and dependencies

Assume Cassandra is running on your learning machine, the native CQL port is `9042`, and the node belongs to data center `dc1`. The example will use the `app_learning` keyspace.

First, open `cqlsh` and prepare the schema. For example, in a Docker Compose environment with a service named `cassandra`:

```bash
docker compose exec cassandra cqlsh
```

Inside `cqlsh`, run:

```sql
SELECT data_center, cluster_name FROM system.local;

CREATE KEYSPACE IF NOT EXISTS app_learning
WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'dc1': 1
};

CREATE TABLE IF NOT EXISTS app_learning.customer_by_id (
    customer_id uuid PRIMARY KEY,
    display_name text,
    tier text
);
```

Here `'dc1': 1` is suitable for a **single-node lab**. Multi-node production clusters require an RF suited to real topology and fault-tolerance goals; do not keep RF = 1 just because it appeared in a sample.

**Why must the keyspace be created first?** `getKeyspaceName()` only tells the session which keyspace to use; it does not automatically create the keyspace when missing on the server. Managing keyspaces, replication, table migrations, and data requires an explicit workflow. For this lesson, we create the schema proactively via CQL.

In a Spring Boot application using Gradle, the primary dependency is:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-cassandra'
}
```

If using Maven, the corresponding artifact is `org.springframework.boot:spring-boot-starter-data-cassandra`, and its version should be managed consistently via the Spring Boot BOM/parent. Do not mix arbitrary versions of Spring Data, the Java Driver, and Spring Framework.

The examples below assume the application already uses Spring Boot and a compatible Spring Data Cassandra branch with `org.springframework.data.cassandra.*` packages and Java Driver 4.x `com.datastax.oss.driver.api.core.*`.

## 4. Configuring `AbstractCassandraConfiguration` in Java

### 4.1. Externalizing connection properties outside source code

Example application `application.yml`:

```yaml
app:
  cassandra:
    contact-points: 127.0.0.1
    port: 9042
    local-datacenter: dc1
    keyspace: app_learning
```

Here a custom prefix `app.cassandra.*` is used to **distinguish configuration read by the Java class below** from Spring Boot's automatic `spring.cassandra.*` properties. When running inside a Docker network with a Cassandra service named `cassandra`, the containerized application must use the hostname `cassandra` rather than its own container's `127.0.0.1`.

**Never put real credentials or secrets into Git.** If the cluster uses authentication/TLS, use a secret manager, environment variables, or securely managed configuration; adjust the Java Driver to match your environment's security requirements.

### 4.2. Complete Java class

Suppose package `com.example.orders.domain` contains entities and `com.example.orders.repository` contains repositories:

```java
package com.example.orders.config;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.cassandra.config.AbstractCassandraConfiguration;
import org.springframework.data.cassandra.config.SchemaAction;
import org.springframework.data.cassandra.repository.config.EnableCassandraRepositories;

@Configuration
@EnableCassandraRepositories(
    basePackages = "com.example.orders.repository")
public class CassandraJavaConfig extends AbstractCassandraConfiguration {

    private final String contactPoints;
    private final int port;
    private final String localDatacenter;
    private final String keyspace;

    public CassandraJavaConfig(
            @Value("${app.cassandra.contact-points}") String contactPoints,
            @Value("${app.cassandra.port:9042}") int port,
            @Value("${app.cassandra.local-datacenter}") String localDatacenter,
            @Value("${app.cassandra.keyspace}") String keyspace) {

        this.contactPoints = contactPoints;
        this.port = port;
        this.localDatacenter = localDatacenter;
        this.keyspace = keyspace;
    }

    @Override
    protected String getKeyspaceName() {
        return keyspace;
    }

    @Override
    protected String getContactPoints() {
        return contactPoints;
    }

    @Override
    protected int getPort() {
        return port;
    }

    @Override
    protected String getLocalDataCenter() {
        return localDatacenter;
    }

    @Override
    public String[] getEntityBasePackages() {
        return new String[] {"com.example.orders.domain"};
    }

    @Override
    public SchemaAction getSchemaAction() {
        return SchemaAction.NONE;
    }
}
```

In this code:

- `@Configuration` registers the class in the Spring ApplicationContext. The class's package must lie within component-scan scope or be imported by another configuration.
- `@EnableCassandraRepositories` declares the package containing repositories to instantiate as beans; if omitted or misconfigured, repository beans may not be found.
- `getKeyspaceName()` points to an existing keyspace. A keyspace differs from a database in relational SQL examples and carries Cassandra's replication policy.
- `getContactPoints()` returns the initial hosts the driver uses to discover the cluster. **Contact points are not a list of every replica**: the driver can discover other nodes from metadata after connecting.
- `getPort()` is the **CQL native transport** port, commonly `9042`; not an HTTP port.
- `getLocalDataCenter()` is the data center the driver treats as local. It must exactly match the value on Cassandra's side, e.g., `dc1`. A wrong value can prevent the driver from finding suitable nodes or cause unexpected routing.
- `getEntityBasePackages()` tells the mapping context where to locate entities. It **differs** from `basePackages` on `@EnableCassandraRepositories`: one scans entities, while the other scans repository interfaces.
- `getSchemaAction()` returns `SchemaAction.NONE` so the application **does not modify schema automatically** at startup. Schema is managed via separate CQL/migrations in this example.

Using constructor injection for configuration ensures required values are validated when the bean is created. This approach keeps **a single source of configuration**: values from files/env flow into Spring Data configuration methods, rather than manually building one session while another auto-config path creates a competing session.

### 4.3. What happens when Spring starts?

```mermaid
sequenceDiagram
    participant App as Spring Boot
    participant Config as CassandraJavaConfig
    participant Driver as Java Driver / CqlSession
    participant Cassandra as Cassandra Node
    participant Repo as Repository / Template

    App->>Config: Read @Configuration bean
    Config-->>App: Contact points, port, DC, keyspace
    App->>Driver: Create CqlSession
    Driver->>Cassandra: Connect CQL, read cluster metadata
    Cassandra-->>Driver: Topology, schema, node info
    App->>Repo: Initialize mapping, template, and repository
    Repo->>Driver: Reuse session for requests
```

Specifically, startup can **fail** if Cassandra cannot be reached, the wrong local DC is selected, or the keyspace does not exist yet. This differs from a REST endpoint receiving requests after the app is ready; infrastructure startup failures should be treated as configuration/environment errors.

## 5. Using entities, repositories, and CassandraTemplate with the new configuration

Connection configuration is only the first step. Spring Data maps Java objects to Cassandra tables **according to the table's primary key** and cannot fix a data model unsuited to your queries.

### 5.1. Entity mapping for the sample table

```java
package com.example.orders.domain;

import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("customer_by_id")
public class CustomerById {

    @PrimaryKey("customer_id")
    private UUID customerId;

    @Column("display_name")
    private String displayName;

    private String tier;

    protected CustomerById() {
    }

    public CustomerById(UUID customerId, String displayName, String tier) {
        this.customerId = customerId;
        this.displayName = displayName;
        this.tier = tier;
    }

    public UUID getCustomerId() {
        return customerId;
    }

    public String getDisplayName() {
        return displayName;
    }

    public String getTier() {
        return tier;
    }
}
```

Here `customer_id` is a simple partition key and the table's primary key. If a real table has a composite partition key and clustering columns, you must map them fully with `@PrimaryKeyClass`/`@PrimaryKeyColumn` and design queries around the partition. Do not assume Java entity fields can be queried arbitrarily as in an RDBMS.

### 5.2. Repository

```java
package com.example.orders.repository;

import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;
import com.example.orders.domain.CustomerById;

public interface CustomerRepository
        extends CassandraRepository<CustomerById, UUID> {
}
```

Example of a service accessing data through the repository:

```java
package com.example.orders.service;

import java.util.Optional;
import java.util.UUID;
import org.springframework.stereotype.Service;
import com.example.orders.domain.CustomerById;
import com.example.orders.repository.CustomerRepository;

@Service
public class CustomerService {
    private final CustomerRepository repository;

    public CustomerService(CustomerRepository repository) {
        this.repository = repository;
    }

    public Optional<CustomerById> findCustomer(UUID customerId) {
        return repository.findById(customerId);
    }
}
```

Thanks to `@EnableCassandraRepositories`, Spring creates the `CustomerRepository` bean. Calling `findById` uses the configured mapping/session infrastructure. If the repository is outside the scanned package, the application typically reports a missing bean during startup.

### 5.3. CassandraTemplate and direct CQL

Within the same application, you can inject `CassandraTemplate` when you need query control through Spring Data's abstraction:

```java
import java.util.UUID;
import org.springframework.data.cassandra.core.CassandraTemplate;
import com.example.orders.domain.CustomerById;

public class CustomerLookup {
    private final CassandraTemplate template;

    public CustomerLookup(CassandraTemplate template) {
        this.template = template;
    }

    public CustomerById get(UUID customerId) {
        return template.selectOneById(customerId, CustomerById.class);
    }
}
```

`CustomerLookup` above illustrates template usage; to have Spring manage it, place it in an appropriate stereotype such as `@Service` or declare it as a bean. For specialized CQL statements, you can inject `CqlSession` directly. All three paths—repositories, templates, and direct CQL—target **the same underlying Cassandra cluster**, not three different databases.

A simple CQL check at startup:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.Row;
import org.springframework.boot.CommandLineRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class CassandraSmokeTestConfig {

    @Bean
    CommandLineRunner verifyCassandra(CqlSession session) {
        return args -> {
            Row row = session.execute(
                "SELECT data_center, release_version FROM system.local")
                .one();

            if (row == null) {
                throw new IllegalStateException(
                    "Cassandra system.local has no data");
            }

            System.out.printf("Cassandra DC=%s, version=%s%n",
                row.getString("data_center"),
                row.getString("release_version"));
        };
    }
}
```

Successfully querying `system.local` only confirms the session can run CQL; verifying the right keyspace and mapping requires a controlled read/write against `app_learning.customer_by_id`. That smoke test fits a learning environment; in production, prefer health indicators/metrics and a clear startup policy.

## 6. Common points of confusion with Spring Boot auto-configuration

**When only standard connectivity is needed**, Spring Boot can usually auto-configure everything with:

```yaml
spring:
  cassandra:
    contact-points: 127.0.0.1
    port: 9042
    local-datacenter: dc1
    keyspace-name: app_learning
    schema-action: NONE
```

When choosing this route, **you do not need to write a class extending `AbstractCassandraConfiguration`**. Spring Boot creates the appropriate beans when auto-configuration conditions are met.

Conversely, the Java configuration example in section 4 reads from `app.cassandra.*`; `spring.cassandra.*` values **do not automatically override** your overridden `getContactPoints()`/`getKeyspaceName()` methods. Mixing both approaches without understanding auto-configuration conditions can lead to:

- Multiple incompatible or duplicate-named infrastructure beans.
- A working connection pointing to a different keyspace/DC than intended.
- Credentials, SSL, timeouts, or retries under `spring.cassandra.*` not taking effect as expected because a custom bean/session overrides them.
- Repositories scanned via multiple paths or missed due to scan configuration.

| Scenario | Approach to consider | Reason |
| --- | --- | --- |
| Single Cassandra cluster, basic connection properties | Boot auto-config with `spring.cassandra.*` | Less Java code, easy to manage per profile/env. |
| Need explicit mapping/repository scan and session configuration hooks | `AbstractCassandraConfiguration` | Direct control over Spring Data lifecycle/infrastructure. |
| Custom `CqlSession`, complex auth/TLS, or advanced driver settings | Pick one clear session creation path, apply compatible API/driver configuration | Avoids two sessions or overlapping configuration. |
| Multiple keyspaces or independent clusters | Scope beans/sessions/templates/repositories explicitly | Requires routing repositories to the right session/template; cannot be solved just by changing one keyspace string. |

A helpful rule: **explicitly designate who owns `CqlSession` and the Cassandra infrastructure beans**. When editing configuration, inspect the context to ensure the application uses the expected beans. If a project works cleanly with Boot auto-config, add custom Java configuration only when there is a specific requirement for extra control.

### Version upgrades: what to verify

- Spring Data Cassandra 4.x uses Java Driver 4.x with `com.datastax.oss.driver.api.core.CqlSession`. Very old guides using `com.datastax.driver.core.Session` belong to the previous driver generation and cannot be copied verbatim into modern projects.
- Boot 3.x properties typically live under `spring.cassandra.*`, whereas Boot 2.x examples may use `spring.data.cassandra.*`. Consult documentation for **the exact Boot version you run**.
- Specific configuration hooks (driver builder, SSL/auth, load balancing, schema actions, lifecycle) may vary across Spring Data branches. When customizing deeply, verify API signatures and initialization order rather than copying unverified legacy snippets.

## 7. Local data center, partition routing, and consistency

### 7.1. Local DC is not just an arbitrary string

The Java Driver uses the configured local DC to pick topology-appropriate nodes. When the application runs in DC `dc1`, `getLocalDataCenter()` normally must match the name published by Cassandra for that DC. In a learning environment, check with:

```sql
SELECT data_center, rack FROM system.local;
```

Setting the wrong local DC can leave the driver with no eligible nodes even when the TCP port is open. In multi-DC environments, do not arbitrarily copy a random node's DC if the application is deployed in another DC; align app placement, contact points, replication, and routing policies with your operations team.

### 7.2. Keyspace replication vs. consistency level

**RF (replication factor)** is the number of copies of each partition within the configured scope; **CL (consistency level)** is the number of responses required for the coordinator to return success for an operation. Configuring connectivity in `AbstractCassandraConfiguration` **does not automatically decide the business-appropriate CL**.

Example single-DC cluster with RF = 3:

| CL | Required responses | What the app should understand |
| --- | --- | --- |
| `LOCAL_ONE` | 1 from local DC | Usually lower wait time; may read stale data before replication catches up. |
| `LOCAL_QUORUM` | 2 from local DC | Two of three replicas must respond validly. |
| `ALL` | 3 | Sensitive to any single unresponsive replica. |

With a **single-node lab, RF = 1**, local DC quorum also needs just one replica. Do not use this lab to draw conclusions about fault tolerance when one replica goes down under RF = 3.

The application must evaluate read/write CL, retries, and idempotency together. **A write timeout does not prove the write completely failed**, because one or more replicas may have applied the mutation before the client received the error. Choosing CL should follow business and topology requirements—not merely the desire to "stop timeouts."

### 7.3. Tuning CL/timeouts belongs to the driver or individual statements

`AbstractCassandraConfiguration` provides the session foundation; choices such as default CL, request timeout, load balancing, paging, and retry policy are typically configured through **Java Driver configuration/execution profiles** or per statement. They are not controlled by changing the keyspace name or port.

Example using `CqlSession` and the Java Driver to set CL for a specific **read** operation:

```java
import java.util.UUID;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

public class CustomerCqlReader {
    private final CqlSession session;

    public CustomerCqlReader(CqlSession session) {
        this.session = session;
    }

    public void readCustomer(UUID customerId) {
        var statement = SimpleStatement.newInstance(
                "SELECT customer_id, display_name, tier " +
                "FROM app_learning.customer_by_id WHERE customer_id = ?",
                customerId)
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_ONE)
            .setPageSize(50);

        session.execute(statement);
    }
}
```

The example uses `LOCAL_ONE` because the lab keyspace has RF = 1. On a real cluster, choose CL according to consistency guarantees and fault tolerance; `pageSize` here is only the fetch size and **is not** a maximum row cap across all query types. Repeated data-access statements should consider prepared statements for performance and partition-key-aware routing.

## 8. Advanced customizations and boundaries of responsibility

Avoid cramming every Cassandra Server setting into `AbstractCassandraConfiguration`. Separate concerns clearly:

| Scope | Examples | Who handles it? |
| --- | --- | --- |
| **Spring Data mapping** | Entity packages, converters, `CassandraTemplate`, repository scan, schema action | Application team |
| **Driver/session** | Contact points, local DC, authentication, TLS, request timeouts, retries, connection pooling, load balancing | Application team with platform team |
| **Data schema** | Partition keys, clustering keys, TTL, query-driven tables, migrations | Application team designs; platform team reviews capacity |
| **Cluster/server** | RF per DC, node/rack placement, repair, compaction, backups, upgrades | Cassandra operations team |

**Auth and TLS:** never hardcode passwords, private keys, or secret certificates directly in Java classes. The driver supports auth and TLS options, though exact configuration varies with versions and infrastructure. When adding them in Java configuration, use your Spring Data version's extension points or compatible driver configuration; verify the live session picks up those settings, and avoid creating a second session just to apply auth.

**SchemaAction:** `SchemaAction.NONE` prevents unexpected DDL changes at startup. If you intentionally use another schema action in a lab, understand its exact behavior, table drop/create risks, and version differences; production should use controlled migrations.

**Multiple clusters:** if an application must access two independent clusters, a single simple class extending `AbstractCassandraConfiguration` is not enough to route every repository automatically. Design separate session/template/converter boundaries and repository packages, and verify bean names and lifecycles carefully. Start with a single cluster for learning purposes.

**Performance:** a session reuses metadata and connection pools; avoid initializing a session per operation. Bound partition sizes, query by partition key, use paging state for large results, and monitor latency/timeouts and retries. Enlarging the connection pool or timeouts will not rescue a query scanning too many partitions.

## 9. Common errors with manual configuration

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Startup reports unable to reach Cassandra / `AllNodesFailedException` | Cassandra not ready, wrong host/port, Docker port unpublished, or firewall. | Use `cqlsh`, verify host/port from **the application's runtime environment**, inspect Cassandra and driver logs. |
| Driver reports invalid local DC or no available nodes | `getLocalDataCenter()` mismatches topology or contact points point to another DC. | Run `SELECT data_center FROM system.local;`, compare against the actual node/app DC. |
| Keyspace `app_learning` does not exist | Keyspace not created, wrong cluster, or wrong `getKeyspaceName()`. | Run `DESCRIBE KEYSPACE app_learning;` via `cqlsh` on the target cluster. |
| `Unconfigured table` or repository query fails | Table not created, wrong keyspace, wrong column name, entity mapping mismatches schema. | Inspect table via CQL; cross-check `@Table`, `@PrimaryKey`, `@Column`. |
| `No qualifying bean of type CustomerRepository` | Repository not under `@EnableCassandraRepositories` or config not scanned. | Check packages, `@Configuration`, and Spring bootstrap. |
| Wrong entity mapping or persistent entity not found | `getEntityBasePackages()` scans wrong package, entity lacks key or has wrong annotations. | Verify package names, mapping annotations, and table primary key. |
| `NoUniqueBeanDefinitionException` or duplicate config beans | Multiple `CqlSession`/`CassandraTemplate` beans or overlapping Boot and Java configs. | Check all `@Configuration` classes, bean definitions, and the auto-config condition report. |
| App runs in Docker but `127.0.0.1:9042` fails to reach Cassandra | `localhost` inside a container points only to that container. | Use the Docker service name on the shared network, e.g., `cassandra:9042`. |
| Changes to `spring.cassandra.*` have no effect | Manual configuration reads `app.cassandra.*` or a custom bean takes precedence. | Inspect Java config constructor and property sources; unify on one mechanism. |
| API is slow despite successful connection | Oversized partition, query missing partition key, high CL, retries, tombstones, or slow node. | Measure query, CL, keys, page size, and node health; do not just raise timeouts. |

### An ordered isolation sequence

1. **Cassandra side:** is the node running and accepting CQL? Use `cqlsh` and inspect `system.local`.
2. **Network side:** is the app running on the host or in a container? Are `contact-points` and `port` reachable from that exact environment?
3. **Topology side:** does `getLocalDataCenter()` match the actual data center?
4. **Schema side:** does the keyspace exist; do the table and primary key match the entity?
5. **Spring side:** is the config class scanned; are repositories/entities in the right packages; are there duplicate beans?
6. **Business/query side:** does the query follow the partition key, is CL appropriate, and are pagination/retries sensible?

This sequence separates **session initialization failures** from **connected-but-broken query/mapping issues**.

## 10. Self-check practice exercise

Use the `app_learning` example, insert a record, and read it via the repository:

```sql
INSERT INTO app_learning.customer_by_id
    (customer_id, display_name, tier)
VALUES
    (11111111-1111-1111-1111-111111111111, 'Lan', 'GOLD');

SELECT customer_id, display_name, tier
FROM app_learning.customer_by_id
WHERE customer_id = 11111111-1111-1111-1111-111111111111;
```

Then:

1. Start the application with `CassandraJavaConfig`, confirming the smoke test prints the right DC and Cassandra version.
2. Call `CustomerRepository.findById(...)` with the UUID from the example, matching `displayName` and `tier` against `cqlsh` output.
3. Use `CassandraTemplate.selectOneById(...)` and verify both approaches return the same record.
4. Temporarily change `app.cassandra.keyspace` to a nonexistent keyspace **in your lab** to observe the startup error; restore the valid value afterward.
5. Temporarily change `app.cassandra.local-datacenter` to an invalid value **in your lab**, observe the error, and restore the DC reported by `system.local`.
6. Move the repository outside the scan package on a practice branch to see why `@EnableCassandraRepositories` matters.
7. Compare manual Java configuration against using `spring.cassandra.*` alone; identify which beans are actually created in each approach.

### Pre-deployment checklist

- [ ] Choose one clear session ownership mechanism: Boot auto-configuration or custom Java configuration.
- [ ] `getContactPoints()`, `getPort()`, and `getLocalDataCenter()` match the real runtime environment.
- [ ] `getKeyspaceName()` points to an existing, managed keyspace on the cluster.
- [ ] Entity and repository scan packages are accurate; entities map primary keys matching the table structure.
- [ ] No secrets are committed in Java/YAML files in Git; auth/TLS plans are in place where needed.
- [ ] Schema action/migrations are controlled; tables are never altered unexpectedly at startup.
- [ ] Read/write CL, timeouts, retries, paging, and performance are designed around query patterns and RF/topology.
- [ ] Connection smoke tests and repository/template tests run against a real schema.

**Key takeaway:** `AbstractCassandraConfiguration` makes **how Spring Data Cassandra connects, maps entities, and provides data-access infrastructure** explicit. Even when using Java configuration, Cassandra's core success factors remain **query-driven table design, partition keys, consistency levels, paging, and distributed performance control**. Choosing one consistent configuration source, understanding the `CqlSession` lifecycle, and testing against a real cluster will make your application much easier to maintain.

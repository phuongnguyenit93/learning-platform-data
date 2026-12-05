# Customizing DriverConfigLoader and Java Driver configuration

## Learning objectives

After this lesson, you will be able to:

- Distinguish **Spring Boot/Spring Data Cassandra** connection configuration from **Apache Cassandra Java Driver 4.x** operational configuration.
- Explain the roles of `DriverConfigLoader`, `DriverConfig`, `DriverExecutionProfile`, and `CqlSession`; choose between loading configuration via HOCON, external files, or Java code.
- Use `DriverConfigLoaderBuilderCustomizer` properly when Spring Boot manages `CqlSession`, instead of accidentally creating an extra session and bypassing application configuration.
- Tune timeouts, consistency levels, paging, connection pools, retries/reconnection, and metrics based on actual load.
- Inspect effective runtime configuration, use execution profiles per query type, understand hot-reload limits, and troubleshoot configuration issues.
- Connect driver configuration to partitions, query-driven table design, and Cassandra's consistency guarantees.

This lesson belongs to **SPRING_DATA_CASSANDRA**: accessing Apache Cassandra via entity mapping, repositories, `CassandraTemplate`, and CQL, while learning partition keys, paging, consistency, and performance control in distributed systems. The topic here is **customizing the Java Driver** used underneath by Spring Data APIs. A well-configured driver provides stable Cassandra access, yet cannot replace designing schemas and partition keys properly for your queries.

> **Version scope:** Examples focus on Cassandra Java Driver **4.x** (APIs under `com.datastax.oss.driver.api`) and Spring Boot using `spring.cassandra.*`. The import package for some customizers changed between Spring Boot 3.x and 4.x; the lesson points out the difference. Consult the documentation for your project's exact version when applying.

## 1. Where does DriverConfigLoader sit in the architecture?

A repository read request passes through several layers:

~~~mermaid
flowchart TD
    A[Controller / Service] --> B[Spring Data Cassandra Repository]
    A --> C[CassandraTemplate]
    B --> D[Spring Data mapping and Cassandra operations]
    C --> D
    D --> E[CqlSession]
    E --> F[Apache Cassandra Java Driver]
    G[DriverConfigLoader] --> F
    F --> H[Cassandra cluster / CQL]
~~~

Specific roles:

| Component | Responsibility |
| --- | --- |
| Spring Data entity mapping | Maps Cassandra rows to Java objects via `@Table`, `@PrimaryKey`, `@Column`, etc. |
| Repository / `CassandraTemplate` | Builds and executes data operations; does not directly manage Java Driver connection pools |
| `CqlSession` | CQL execution hub managing cluster connections and metadata; normally reused for the app's lifetime |
| `DriverConfigLoader` | Loads, merges, and optionally reloads driver options |
| `DriverConfig` / `DriverExecutionProfile` | Resolved configuration, consisting of the default profile and named profiles |
| Cassandra cluster | Distributes partitions and replicas; coordinates reads/writes per consistency level |

A typical Spring Boot application already auto-configures `CqlSession` from `spring.cassandra.*`. When driver tuning is needed, prefer adjusting settings via **Boot properties**, **Boot-loaded config files**, or **customizer beans**. Only build `CqlSession` manually when intentionally taking responsibility for its full configuration and lifecycle.

### 1.1. Why isn't it configured like JDBC?

Java Driver 4.x uses asynchronous Cassandra binary protocol connections capable of multiplexing many concurrent requests over a single connection. Pools exist per node rather than following the "each request borrows one connection" model of many JDBC applications.

Consequently:

- Opening a new `CqlSession` per HTTP request is very expensive and puts pressure on connections and metadata.
- Arbitrarily increasing `pool.local.size` can consume extra resources without improving throughput.
- Driver timeouts or retries involve the network, responding replica count, query cost, and cluster health.
- A query using `ALLOW FILTERING` or a missing partition key will remain slow even when timeouts are widened.

## 2. Three common configuration layers

### 2.1. Spring Boot configuration: `application.yml`

This is the right starting point if the application uses Spring Boot and only needs common options.

~~~yaml
spring:
  cassandra:
    contact-points:
      - cassandra-1.internal
      - cassandra-2.internal
      - cassandra-3.internal
    port: 9042
    local-datacenter: dc1
    keyspace-name: order_service
    session-name: order-api
    request:
      timeout: 2s
      consistency: LOCAL_QUORUM
      page-size: 500
    connection:
      connect-timeout: 5s
      init-query-timeout: 5s
    schema-action: none
~~~

Explanation:

- `contact-points` are nodes used to **bootstrap cluster discovery**, not an exhaustive required list of every replica. Prefer contact points in the local DC.
- `local-datacenter` must match the data center name published by the cluster. It affects the driver's routing policy and `LOCAL_*` consistency levels.
- `keyspace-name` selects the keyspace for Spring Data to use; it does not create or alter the replication factor.
- `request.timeout` is a client-side wait limit, not a server-side execution time guarantee.
- `request.consistency` sets the default consistency level for requests unless overridden per statement.
- `request.page-size` controls the target row count in **one network data page**, not CQL `LIMIT` or user-facing API pagination size.
- `schema-action: none` prevents multiple service instances from altering production schemas at startup.

The timeout, page size, and CL values above are **starting points for testing**, not universal defaults for every workload. For instance, `LOCAL_QUORUM` in an RF = 1 cluster has completely different fault-tolerance semantics than in RF = 3.

### 2.2. Java Driver configuration file: HOCON

Driver 4.x uses **Typesafe Config/HOCON**, with options nested under `datastax-java-driver`. The driver JAR includes `reference.conf` with defaults; your application file only needs to declare overridden values.

Example `src/main/resources/cassandra-driver.conf`:

~~~hocon
datastax-java-driver {
  // Do not duplicate properties already controlled by Boot,
  // unless you intentionally want to define precedence.
  advanced {
    connection {
      pool {
        local.size = 1
      }
    }

    reconnection-policy {
      class = ExponentialReconnectionPolicy
      base-delay = 1 second
      max-delay = 30 seconds
    }

    metrics {
      session.enabled = [ connected-nodes, cql-requests ]
      node.enabled = [ pool.open-connections, pool.in-flight ]
    }
  }

  profiles {
    export {
      basic.request.timeout = 15 seconds
      basic.request.page-size = 1000
    }
  }
}
~~~

To have Spring Boot load this file:

~~~yaml
spring:
  cassandra:
    config: classpath:cassandra-driver.conf
~~~

**Important note:** In a Spring Boot application, do not assume Boot automatically reads `application.conf` on the classpath the way direct Java Driver usage does. Declare `spring.cassandra.config` so Boot loads your intended driver resource file. When an option appears in both `spring.cassandra.*` and the driver file, **Spring Boot properties take precedence** via Boot's auto-configuration mechanism. In a pure Java app without Boot, the driver loads `application.conf` by default via Typesafe Config.

HOCON is not YAML. For example, durations in HOCON look like `2 seconds`, whereas Spring Boot YAML typically uses `2s`. Do not place `spring.cassandra.*` keys directly in HOCON or `datastax-java-driver.*` under `spring.cassandra` expecting the driver to understand them.

### 2.3. Programmatic customization in Java: `DriverConfigLoader`

When parameters are computed from application configuration or loading sources must be controlled, the driver offers a programmatic API:

~~~java
import com.datastax.oss.driver.api.core.config.DefaultDriverOption;
import com.datastax.oss.driver.api.core.config.DriverConfigLoader;
import java.time.Duration;

DriverConfigLoader loader =
    DriverConfigLoader.programmaticBuilder()
        .withDuration(DefaultDriverOption.REQUEST_TIMEOUT,
                      Duration.ofSeconds(2))
        .withInt(DefaultDriverOption.REQUEST_PAGE_SIZE, 500)
        .withString(DefaultDriverOption.REQUEST_CONSISTENCY,
                    "LOCAL_QUORUM")
        .startProfile("export")
            .withDuration(DefaultDriverOption.REQUEST_TIMEOUT,
                          Duration.ofSeconds(15))
            .withInt(DefaultDriverOption.REQUEST_PAGE_SIZE, 1000)
        .endProfile()
        .build();
~~~

`DefaultDriverOption` defines option names and types. Methods such as `withDuration`, `withInt`, and `withString` must match the option's expected type. For example, `REQUEST_TIMEOUT` expects a `Duration`; passing `"2s"` to `withString` for this option is a type mismatch.

`programmaticBuilder()` still falls back to `reference.conf` defaults and can combine with classpath configuration; programmatic overrides take precedence over default driver application files, while JVM system properties can take higher precedence. Do not use it to manually copy hundreds of default driver values.

## 3. Using DriverConfigLoader in pure Java Driver apps

This example is for applications **not using Spring Boot auto-configuration**:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.config.DefaultDriverOption;
import com.datastax.oss.driver.api.core.config.DriverConfigLoader;
import java.net.InetSocketAddress;
import java.time.Duration;

DriverConfigLoader loader =
    DriverConfigLoader.programmaticBuilder()
        .withDuration(DefaultDriverOption.REQUEST_TIMEOUT,
                      Duration.ofSeconds(3))
        .withInt(DefaultDriverOption.REQUEST_PAGE_SIZE, 500)
        .build();

try (CqlSession session = CqlSession.builder()
        .addContactPoint(new InetSocketAddress("127.0.0.1", 9042))
        .withLocalDatacenter("datacenter1")
        .withKeyspace("order_service")
        .withConfigLoader(loader)
        .build()) {

    session.execute("SELECT * FROM orders_by_id WHERE order_id = "
        + "11111111-1111-4111-8111-111111111111");
}
~~~

`datacenter1` and `order_service` are examples only; the DC and keyspace must exist in a real cluster. `try-with-resources` ensures the session closes when the standalone program exits. For a Spring Boot server, the session is reused and its lifecycle is managed by the Spring container.

Besides `programmaticBuilder()`, other loading methods exist:

| API | When to use | Notes |
| --- | --- | --- |
| `DriverConfigLoader.fromClasspath("cassandra-driver")` | Driver config packaged inside a standalone Java app | Parameter is the base name; driver looks for `cassandra-driver.conf` / `.json` / `.properties` on classpath |
| `DriverConfigLoader.fromFile(file)` / `fromPath(path)` | Config file mounted into container or external to JAR | Requires read permissions and an update/restart plan |
| `DriverConfigLoader.fromUrl(url)` | Config resource served over an accessible URL | Requires transport security, availability, and config source trust |
| `DriverConfigLoader.fromString(hocon)` | Dynamic in-memory HOCON configuration | Does not support file-style dynamic reloading |
| `DriverConfigLoader.programmaticBuilder()` | Overriding selected strongly-typed options in Java | Still inherits defaults; clean for code review |
| `DriverConfigLoader.fromMap(optionsMap)` | Managing the full option set in memory | Must supply all required options; can start from `OptionsMap.driverDefaults()` |

Never embed passwords or private keys in example snippets committed with source code. When using mounted files, manage permissions and keep config updates consistent across instances.

## 4. Customizing properly in Spring Boot

### 4.1. Prefer DriverConfigLoaderBuilderCustomizer

Spring Boot provides the `DriverConfigLoaderBuilderCustomizer` bean interface to customize the driver builder **before Boot builds `DriverConfigLoader`**. This fits cases where you need advanced options not exposed by Boot properties while keeping the Boot-managed session intact.

Example for **Spring Boot 3.x**:

~~~java
import com.datastax.oss.driver.api.core.config.DefaultDriverOption;
import java.time.Duration;
import org.springframework.boot.autoconfigure.cassandra.DriverConfigLoaderBuilderCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class CassandraDriverConfiguration {

    @Bean
    DriverConfigLoaderBuilderCustomizer driverTuning() {
        return builder -> {
            builder.withInt(
                DefaultDriverOption.CONNECTION_POOL_LOCAL_SIZE, 1);
            builder.withDuration(
                DefaultDriverOption.RECONNECTION_BASE_DELAY,
                Duration.ofSeconds(1));
            builder.withDuration(
                DefaultDriverOption.RECONNECTION_MAX_DELAY,
                Duration.ofSeconds(30));
        };
    }
}
~~~

This example illustrates the API; `local.size = 1` is already Driver 4.x's typical default and does not automatically increase throughput. In practice, add a customizer only when measurements justify a change, or when explicitly pinning environment policies.

For **Spring Boot 4.x**, the corresponding interface import moves to:

~~~java
import org.springframework.boot.cassandra.autoconfigure.DriverConfigLoaderBuilderCustomizer;
~~~

The Java Driver API package (`com.datastax.oss.driver.api.core.config.*`) keeps the same usage shown above. When targeting a specific Spring Boot version, check dependencies and packages carefully rather than mixing Boot 3 and Boot 4 imports.

### 4.2. How does CqlSessionBuilderCustomizer differ?

`CqlSessionBuilderCustomizer` customizes **`CqlSessionBuilder`** before Boot builds the session, such as configuring builder-level session creation features. It is not the preferred hook for changing `REQUEST_TIMEOUT` or `REQUEST_PAGE_SIZE`, since those are driver config options.

Comparison:

| Need | Extension point to consider |
| --- | --- |
| Contact points, keyspace, local DC, CL, page size, common request timeouts | `spring.cassandra.*` |
| Driver options lacking Boot properties, e.g., reconnection/pool tuning | `DriverConfigLoaderBuilderCustomizer` |
| Multiple profiles, many advanced options easy to review | HOCON file + `spring.cassandra.config` |
| Customizing `CqlSession` construction steps | `CqlSessionBuilderCustomizer` |
| Standalone pure-Java application management | `DriverConfigLoader` + `CqlSession.builder()` |

**Do not declare your own `@Bean CqlSession` just to change a timeout.** Doing so can disable Boot auto-configuration's default session bean and force the application to manually handle contact points, authentication, SSL, keyspace, lifecycle, and Spring Data integration.

### 4.3. Understanding precedence rules

There are two separate cases:

**Pure Java Driver:** by default Typesafe Config prioritizes system properties, then `application.conf`/`application.json`/`application.properties` on the classpath, then `reference.conf`. With `programmaticBuilder()`, programmatic overrides sit above default application files. A loader reading a separate file also falls back to the driver's reference config.

**Spring Boot:** Boot constructs the loader and maps `spring.cassandra.*` properties into driver config; when an option appears in both Spring properties and the file referenced by `spring.cassandra.config`, Spring properties take precedence. If multiple customizers modify the same option, ordering must be managed explicitly and verified at runtime; never rely on accidental bean registration order.

An easy-to-control operational rule: designate **one owner per option** (for example, timeouts/CL in Boot YAML, connection pool and execution profiles in HOCON) and verify effective runtime values.

## 5. Execution profiles for different request types

An order service typically has two query groups:

1. **Online lookups:** returning order details by `order_id` or a short list by `customer_id`, requiring fast responses.
2. **Data exports:** reading sequential pages across known partitions, allowing longer processing while bounding resources.

Do not raise the timeout for every request to 30 seconds just because an export flow needs more time. Use **execution profiles** to separate policies:

~~~hocon
datastax-java-driver {
  basic {
    request {
      timeout = 2 seconds
      page-size = 200
      consistency = LOCAL_QUORUM
    }
  }

  profiles {
    export {
      basic.request.timeout = 15 seconds
      basic.request.page-size = 1000
    }

    fast-read {
      basic.request.timeout = 1 second
      basic.request.page-size = 100
    }
  }
}
~~~

Named profiles inherit options from the default profile except where overridden. Therefore `export` still uses `LOCAL_QUORUM` in this example.

Selecting a profile in the Java Driver API:

~~~java
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

SimpleStatement statement = SimpleStatement.builder(
        "SELECT order_id, created_at, status "
      + "FROM orders_by_customer_month "
      + "WHERE customer_id = ? AND month_bucket = ?")
    .addPositionalValue(customerId)
    .addPositionalValue(monthBucket)
    .setExecutionProfileName("export")
    .build();

session.execute(statement);
~~~

The query above assumes a table with composite partition key `(customer_id, month_bucket)` and matching CQL schema. For repeated queries, prepared/bound statements are generally preferable for performance and safe parameter binding.

**Note on Spring Data:** Setting a profile on a Java Driver `SimpleStatement` does not make every repository method automatically use that profile. When using repositories or `CassandraTemplate`, check the extension points provided by your Spring Data version to customize statements/queries. For a flow clearly needing a dedicated profile, you can route it through `CqlSession` in a dedicated adapter while still sharing the Spring-managed session.

## 6. Timeouts: picking the right one instead of raising them all

Different timeouts govern different stages:

| Setting | Meaning | Usage guidance |
| --- | --- | --- |
| `spring.cassandra.connection.connect-timeout` / `CONNECTION_CONNECT_TIMEOUT` | Limit when opening a TCP connection to a node | Check DNS, firewalls, network, and down nodes |
| `spring.cassandra.connection.init-query-timeout` / `CONNECTION_INIT_QUERY_TIMEOUT` | Limit for internal queries during connection initialization | Observe connection setup/handshake failures |
| `spring.cassandra.request.timeout` / `REQUEST_TIMEOUT` | Client-side wait time for a request to complete | Align with API SLAs and driver retry attempts |
| `spring.cassandra.controlconnection.timeout` | Timeout for control/metadata queries | Distinguish metadata failures from business queries |
| Cassandra server-side timeouts | Separate limits for server-side execution/coordination | Must be monitored and tuned independently |

A write command may be applied by the server while the response is lost and the client receives a timeout. Therefore, **a timeout does not guarantee the write did not happen**. This matters especially for retries on writes with side effects or multi-table updates.

Suppose an API requires responses within two seconds:

- Setting the driver request timeout too short (e.g., 100 ms) can trigger false timeouts whenever p99 latency spikes.
- Setting a 30-second timeout can hold threads/resources too long, violating HTTP SLAs.
- Measure p50/p95/p99 latency, in-flight requests, server timeouts, and upstream/downstream limits.
- If retries are needed, budget total request time appropriately and ensure retried operations are safe.

Timeouts are **resource guardrails**, not a fix for CQL missing a partition key, queries using `ALLOW FILTERING`, or oversized partitions.

## 7. Consistency level, paging, and the limits of driver configuration

### 7.1. Consistency is an agreement with replicas on reads/writes

`LOCAL_ONE` reduces the number of local-DC replicas required to respond, at the risk of reading stale data. `LOCAL_QUORUM` requires a majority of replicas in the local DC, trading response count against latency and availability.

With RF = 3 in one DC, `LOCAL_QUORUM` normally requires two replicas to respond. With RF = 1, quorum is still one; choosing `LOCAL_QUORUM` cannot create fault tolerance when only one replica exists.

The Java Driver provides these options:

- `REQUEST_CONSISTENCY`: normal consistency level.
- `REQUEST_SERIAL_CONSISTENCY`: serial consistency used in the coordination phase of lightweight transactions (LWT), such as `IF NOT EXISTS` or `IF value = ...`.
- Execution profiles/statements can override the default CL for a specific request.

Do not set `SERIAL` or `LOCAL_SERIAL` globally for every SELECT/INSERT. LWTs have distinct costs and semantics and should only be used when conditional updates are genuinely required.

### 7.2. Page size differs from LIMIT and paging state

Consider the query:

~~~sql
SELECT order_id, created_at, status
FROM orders_by_customer_month
WHERE customer_id = ?
  AND month_bucket = ?;
~~~

If the driver uses `page-size = 100`, Cassandra returns results in chunks of roughly 100 rows depending on data size and execution conditions. This **does not cap the total number of rows** the application can iterate through. If iterating synchronously through a result set, the driver automatically fetches subsequent pages.

Conversely, CQL `LIMIT 100` caps the total number of rows in the query result (per CQL semantics) and does not replace multi-page pagination. Paging state is a continuation token—not an arithmetic offset—and must remain tied to the exact same query and bound values; never modify it or trust client-forged tokens.

Using the `export` profile with `page-size = 1000` **does not** mean reading every customer in one query. Cassandra optimizes queries by partition key; reading across many partitions or unsupported access patterns still requires dedicated handling.

### 7.3. Does the driver enable query-driven design?

The driver governs how requests are sent, coordinated, and received. **The schema** determines whether a query can retrieve data efficiently. If you need "the 20 newest orders for a customer," the table should have a customer/bucket partition key and a time-based clustering key. Changing `page-size` from 5000 to 200 will not fix a missing partition key.

## 8. Retries, reconnection, and speculative execution

Three mechanisms that are easy to confuse:

| Mechanism | When triggered | Risk if overused |
| --- | --- | --- |
| **Retry policy** | An attempt fails or hits a condition handled by the policy | Multiplies load, masks errors, repeats dangerous mutations |
| **Reconnection policy** | Connection/node is lost; driver attempts to reconnect | Reconnect storms when cluster/network is unstable |
| **Speculative execution** | Driver sends extra attempts to curb tail latency per policy | Increases concurrent requests; may duplicate side effects if idempotency is mislabeled |

Example reconnection configuration with exponential backoff:

~~~hocon
datastax-java-driver {
  advanced.reconnection-policy {
    class = ExponentialReconnectionPolicy
    base-delay = 1 second
    max-delay = 30 seconds
  }
}
~~~

Reconnection **does not** mean automatically retrying every failing business command. When a cluster briefly drops connectivity, some operations still need application-level retries, but only after defining idempotency and handling uncertain outcomes.

Java Driver example:

~~~java
SimpleStatement statement = SimpleStatement.builder(
        "SELECT order_id, status FROM orders_by_id WHERE order_id = ?")
    .addPositionalValue(orderId)
    .setIdempotent(true)
    .build();
~~~

Single-row reads by ID are typically idempotent. **Do not blindly set `setIdempotent(true)` on every write.** Counter updates, LWTs, and mutations involving timestamps/TTLs, triggers, or business side effects require careful evaluation before allowing driver retries or speculative executions. Statement idempotency does not automatically guarantee end-to-end exactly-once business execution.

## 9. Connection pools and throttling: measure before tuning

Java Driver 4.x normally uses one connection per node in the local pool by default, thanks to binary protocol multiplexing. Related options:

~~~hocon
datastax-java-driver {
  advanced.connection {
    max-requests-per-connection = 1024
    pool.local.size = 1
  }
}
~~~

These are **common baseline values**, not fixed recommendations for every cluster. Do not carry over the JDBC habit of raising pool sizes to 20–50.

When throughput is bottlenecked:

1. Check CPU/GC/network on both app and Cassandra nodes, per-partition latency, timeouts, and queued requests.
2. Inspect `pool.in-flight`, `pool.available-streams`, `pool.open-connections`, and I/O thread saturation.
3. Check whether one partition/key is hotter than others.
4. If evidence shows one connection per node is a bottleneck, adjust `pool.local.size` in a controlled test and compare load.
5. To protect the cluster against traffic bursts, consider the driver throttler or application-level concurrency limits rather than simply enlarging the pool.

Throttling can use `advanced.throttler` and corresponding Spring Boot properties such as `spring.cassandra.request.throttler.*`. Define queue size, concurrent request bounds, and rejection behavior when full. Overly large queues can inflate timeouts even when the database itself has not slowed down.

## 10. Metrics and logging: verifying real impact

Driver configuration cannot be judged solely by the application starting up. The driver exposes session-level and node-level metrics; enable the appropriate metrics and integrate a backend/registry such as Micrometer per your driver version's dependencies.

~~~hocon
datastax-java-driver {
  advanced.metrics {
    session.enabled = [ connected-nodes, cql-requests ]
    node.enabled = [
      pool.open-connections,
      pool.in-flight,
      pool.available-streams
    ]
  }
}
~~~

If the required metrics module is missing or the backend is unconfigured, simply listing metrics will not make them appear in your observability system. Check the integration module (e.g., Micrometer) and export setup for your driver version.

| Signal | Question it answers |
| --- | --- |
| `connected-nodes` | How many connected nodes does the session currently see? |
| `cql-requests` and latency distribution | Are requests slow due to tail latency or uniformly slow? |
| `pool.in-flight` | Which nodes are receiving the most pooled requests? |
| `pool.available-streams` | Do connections still have capacity for more requests? |
| Timeouts, unavailable, retries/reconnects | Are errors coming from network, replicas, consistency, or overload? |
| Page count/rows, payload size | Is paging causing excessive round trips or oversized pages? |
| Tombstones, partition size, server-side metrics | Does the issue originate in schema/CQL or the client? |

Request logging must separate operational telemetry from sensitive data. Do not leave full CQL and bound-value logging enabled indefinitely in production: queries can contain PII or sensitive business data. Enable detailed logging only during controlled investigations with length limits and data-masking policies.

## 11. Inspecting effective configuration via API

When multiple configuration sources coexist, do not inspect files alone. Read the resolved values directly from the session:

~~~java
import com.datastax.oss.driver.api.core.config.DefaultDriverOption;
import com.datastax.oss.driver.api.core.config.DriverConfig;
import com.datastax.oss.driver.api.core.config.DriverExecutionProfile;
import java.time.Duration;

DriverConfig config = session.getContext().getConfig();

DriverExecutionProfile defaults = config.getDefaultProfile();
Duration timeout =
    defaults.getDuration(DefaultDriverOption.REQUEST_TIMEOUT);
int pageSize =
    defaults.getInt(DefaultDriverOption.REQUEST_PAGE_SIZE);

DriverExecutionProfile exportProfile = config.getProfile("export");
Duration exportTimeout =
    exportProfile.getDuration(DefaultDriverOption.REQUEST_TIMEOUT);

// Emit non-sensitive values in controlled startup/metrics checks.
System.out.printf(
    "requestTimeout=%s, pageSize=%d, exportTimeout=%s%n",
    timeout, pageSize, exportTimeout);
~~~

This verifies the driver's effective options, including cases where Boot properties override HOCON. Never log passwords, tokens, private key paths, or sensitive configuration details.

In Spring Boot, you can inject the Boot-managed `CqlSession` into a startup verification component. Never create a second session just to inspect configuration.

### 11.1. Bounded hot reloading

File-based loaders in Driver 4.x can support periodic reloading via `basic.config-reload-interval`. This option can be set in HOCON:

~~~hocon
datastax-java-driver {
  basic.config-reload-interval = 5 minutes
}
~~~

You can trigger reloading manually when the loader supports it:

~~~java
DriverConfigLoader currentLoader =
    session.getContext().getConfigLoader();

if (currentLoader.supportsReloading()) {
    currentLoader.reload().whenComplete((changed, error) -> {
        if (error != null) {
            // Record reload error in monitoring system.
        } else if (Boolean.TRUE.equals(changed)) {
            // Re-verify critical options.
        }
    });
}
~~~

**Not every option supports hot reloading.** Settings affecting session initialization, protocol negotiation, load-balancing policies, or structural components may not apply once a session is running. Use hot reload only for options documented by the driver as reloadable; for changes affecting connection architecture, perform a controlled rollout and restart.

`DriverConfigLoader.fromString()` does not provide file-style hot reloading. With custom loaders, verify `supportsReloading()` and how options take effect. A successful file reload does not guarantee every new value is picked up by the running driver.

## 12. Environment configuration and security

Separate cluster addresses, keyspaces, DCs, and security requirements by environment:

| Environment | Recommended configuration traits |
| --- | --- |
| Local | Localhost contact point, real local node DC, RF suited for single-node cluster, debug-friendly timeouts |
| Integration test | Isolated test cluster, independent test schema, reproducible configuration |
| Staging | Matches production topology/CL if testing fault tolerance and tail latency |
| Production | Multiple local contact points, right keyspace, TLS/auth, SLA-aligned timeouts and CL, metrics and runbooks |

Example Spring Boot TLS configuration via a managed SSL bundle:

~~~yaml
spring:
  cassandra:
    contact-points: cassandra-1.internal,cassandra-2.internal
    local-datacenter: dc1
    keyspace-name: order_service
    ssl:
      bundle: cassandra-client
~~~

This assumes the `cassandra-client` SSL bundle is properly defined in Spring Boot configuration and Cassandra infrastructure has TLS enabled. An SSL bundle only supplies TLS materials; still verify the certificate chain, hostname verification, and connectivity to the right endpoint.

Usernames/passwords, tokens, or authentication secrets must come from your environment's secure store, never hardcoded into Java/HOCON committed to a repository. Never disable hostname verification just to bypass certificate errors in production.

Another concern: **configuration consistency across application replicas**. If one instance runs with `LOCAL_ONE` while another runs with `LOCAL_QUORUM`, observed behavior can diverge. Control configuration versions during rollouts and use telemetry to detect drifted instances.

## 13. Practical scenario: interactive API and export flow sharing a cluster

An application serves two features:

- `GET /orders/{id}`: queries `orders_by_id` by exact `order_id`; target SLA under a couple of seconds.
- Order history export by `customer_id` and `month_bucket`: reads partitions/buckets with paging, allowing longer timeouts while bounding read volume.

The Cassandra cluster has RF = 3 in DC `dc1`. Spring Boot manages `CqlSession`, and repositories serve the regular API. Operators want to add an `export` profile without changing the CL of the whole service.

**Step 1 — Declare connection and default policy in Spring Boot:**

~~~yaml
spring:
  cassandra:
    contact-points: cassandra-1.internal,cassandra-2.internal
    local-datacenter: dc1
    keyspace-name: order_service
    request:
      timeout: 2s
      consistency: LOCAL_QUORUM
      page-size: 200
    config: classpath:cassandra-driver.conf
~~~

**Step 2 — Declare the profile in `cassandra-driver.conf`:**

~~~hocon
datastax-java-driver {
  profiles {
    export {
      basic.request.timeout = 15 seconds
      basic.request.page-size = 1000
    }
  }

  advanced.metrics {
    session.enabled = [ connected-nodes, cql-requests ]
    node.enabled = [ pool.in-flight, pool.available-streams ]
  }
}
~~~

**Step 3 — Keep the default API path unchanged; apply the `export` profile to export statements:** Only statements marked with `setExecutionProfileName("export")` (or an equivalent extension point) receive the export timeout/page size. Do not assume repositories apply the profile automatically.

**Step 4 — Measure and verify:** Inspect effective values via `session.getContext().getConfig()`. Run controlled load tests for both the API and export paths, watching p95/p99 latency, timeouts, page counts, network throughput, `pool.in-flight`, and CPU. Cap concurrent exports so they do not starve interactive requests.

**Step 5 — Query cleanly:** History for very large customers should be bucketed by time or bounded shards instead of an unbounded single partition. If an export spans multiple buckets, the application should coordinate them sequentially or with bounded concurrency; page size only optimizes data transfer within each query.

### Recommended test cases

| Scenario | Expected outcome |
| --- | --- |
| Startup missing `local-datacenter` or wrong DC | Recognize config/connection error; align DC with actual topology |
| `request.timeout = 2s` in Boot while HOCON sets 5 seconds | Verify the driver uses the Boot value for overlapping options |
| `export` profile defined, statement omits profile | Statement continues using the default profile |
| Statement selects `export` | `export` timeout/page size take effect |
| Raising page size very high | Observe memory, payload, and latency; do not assume bigger is always faster |
| Driver reports timeout after INSERT | Do not conclude data was not written; check idempotency and actual state |
| Stopping one replica in staging RF = 3 with `LOCAL_QUORUM` | Verify read/write continuity with remaining replicas and latency impact |
| Changing a non-reloadable option | Have a restart/rollout plan and verify after startup |
| Driver metrics enabled yet dashboard stays empty | Check metrics dependencies, backend, and export configuration |

## 14. Common errors and troubleshooting

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| `cassandra-driver.conf` has no effect in Boot | Missing `spring.cassandra.config`, wrong resource path, or overridden by Boot property | Verify classpath, YAML, and inspect runtime `DriverConfig` |
| `NoNodeAvailableException` / connection failure | Contact points, firewall, DNS, TLS/auth, local DC, cluster status | Check networking, driver logs, and `nodetool status` |
| Connects to unexpected DC | Wrong `local-datacenter` or load-balancing/routing mismatch | Compare real topology, contact points, and node metadata |
| Timeouts even after enlarging pool | Slow CQL, hot partition, overloaded server, retry/throttling, or unmet CL | Cross-check client and server metrics, queries, and keys |
| Exports starve API resources | Unbounded concurrent exports, oversized pages, wide queries | Add concurrency limits/throttling and measure pages/payload |
| `getProfile("export")` finds no profile | Wrong config source or profile name | Check HOCON, loader, and exact profile name |
| Hot reload reports change yet behavior stays the same | Option is not reloadable or overridden by another source | Check option docs, runtime config, and restart plan |
| Retries cause duplicate write effects | Wrong idempotency flag or business action lacks deduplication | Audit CQL, retry policy, idempotency keys, and LWT where needed |
| Same config performs differently in staging vs. production | Different topology, RF, CL, network latency, partition size, or load | Compare cluster characteristics and benchmark against SLA |

Do not rush to "fix" timeouts by raising everything to 60 seconds. Identify whether slowness lies in connectivity, DC routing, replicas, CQL, partitioning, paging, or resource contention.

## 15. Self-check questions

**Question 1.** A Spring Boot app already auto-configures `CqlSession`. You want a higher timeout for a group of export requests while keeping the default API unchanged. Which mechanism should you choose?

*Hint:* Define an execution profile and apply it intentionally to export statements, combining appropriate Boot config and HOCON.

**Question 2.** How does `DriverConfigLoader.programmaticBuilder()` differ from copying the entire `reference.conf` into source code?

*Hint:* The builder only overrides selected options and inherits defaults, reducing the risk of freezing version-specific defaults.

**Question 3.** Why does `spring.cassandra.request.page-size: 100` not guarantee that an API returns at most 100 records?

*Hint:* Page size controls each fetch batch, not the total row count or `LIMIT`.

**Question 4.** Why does a timeout after an INSERT statement not mean "the write failed"?

*Hint:* The server may have already applied the mutation even though the client never received acknowledgment.

**Question 5.** Why can an `application.conf` file take effect in a pure Java Driver app yet fail to work as expected in Spring Boot?

*Hint:* Boot has its own auto-configuration infrastructure and does not look up that HOCON file automatically; use `spring.cassandra.config` or a customizer.

**Question 6.** When should you use `DriverConfigLoaderBuilderCustomizer` instead of `CqlSessionBuilderCustomizer`?

*Hint:* Customizing driver options vs. customizing how the session builder constructs the session.

**Question 7.** An RF = 3 cluster has one replica down. What should you verify if the API uses `LOCAL_QUORUM`?

*Hint:* Remaining healthy replicas in the DC, request latency, timeout/unavailable errors, and cluster recovery status.

**Question 8.** Why should you not mark every statement as idempotent so the driver retries automatically?

*Hint:* Some mutations, counters, LWTs, and business flows can produce unintended side effects or contention.

## References

- [Apache Cassandra Java Driver 4.19 — Configuration](https://apache.github.io/cassandra-java-driver/4.19.0/core/configuration/): HOCON, loaders, execution profiles, and reloading.
- [Apache Cassandra Java Driver 4.19 — Paging](https://apache.github.io/cassandra-java-driver/4.19.0/core/paging/): page size, paging state, result iteration.
- [Apache Cassandra Java Driver 4.19 — Connection Pooling](https://apache.github.io/cassandra-java-driver/4.19.0/core/pooling/): per-node pools and monitoring.
- [Apache Cassandra Java Driver 4.19 — Metrics](https://apache.github.io/cassandra-java-driver/4.19.0/core/metrics/): session/node metrics and backends.
- [Spring Boot — Working with NoSQL Technologies](https://docs.spring.io/spring-boot/reference/data/nosql.html): Cassandra auto-configuration, `spring.cassandra.config`, and customizers.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html): `spring.cassandra.*` keys.

## Conclusion

`DriverConfigLoader` is the configuration gateway of Java Driver 4.x: it merges defaults, HOCON files, and programmatic overrides into the configuration `CqlSession` uses to execute CQL. In **Spring Data Cassandra**, start with `spring.cassandra.*`, use `spring.cassandra.config` for structured driver configuration, and use `DriverConfigLoaderBuilderCustomizer` when deeper tuning is needed. Use execution profiles to separate query policies; verify live settings via `DriverConfig` and operational metrics. Most importantly, timeouts, consistency, paging, retries, and pools only deliver their full effect when **partition keys, schemas, replication, and query paths** are properly designed for Cassandra.

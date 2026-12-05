# Configuring the `spring.cassandra` property group

## 1. Role of connection configuration in Spring Data Cassandra

An application uses **Spring Data Cassandra** to map entities, declare repositories, query with `CassandraTemplate`, or execute CQL directly via the Java Driver. Before those layers can operate, the application needs to know **which Cassandra cluster to connect to, which datacenter to use, which keyspace to access, how to authenticate, and what default policies each read/write request should follow**.

In **Spring Boot 3.x and 4.x** generations, most of this configuration resides under the `spring.cassandra.*` property group in `application.yml` or `application.properties`. Spring Boot binds these properties to the Cassandra Java Driver configuration and automatically creates the required beans when the matching Spring Data Cassandra dependency is present on the classpath.

```mermaid
flowchart LR
    A["application.yml<br/>spring.cassandra.*"] --> B["Spring Boot auto-configuration"]
    B --> C["CqlSession / Java Driver"]
    C --> D["Apache Cassandra cluster"]
    C --> E["CassandraTemplate"]
    C --> F["Spring Data repositories"]
    E --> G["CQL + entity mapping"]
    F --> G
```

The `spring.cassandra` properties are **application-side configuration**; they do not replace creating the keyspace, defining replication, creating tables, choosing partition keys, or configuring security policies on the Cassandra server. A working connection also does not prove that a CQL query performs well: query-driven table design, consistency, paging, and load distribution still need to be verified separately.

> **Version scope:** For older **Spring Boot 2.x** applications, documentation may use the `spring.data.cassandra.*` prefix. When working with Boot 3.x/4.x, use `spring.cassandra.*`; do not mix the two prefixes or copy examples from another Boot version without checking the configuration metadata of the exact version you are running.

## 2. Minimal configuration for local runs

Suppose Cassandra is running at `127.0.0.1:9042`, the datacenter is named `datacenter1`, and the `learning_app` keyspace already exists.

```yaml
# src/main/resources/application.yml
spring:
  cassandra:
    contact-points: 127.0.0.1:9042
    local-datacenter: datacenter1
    keyspace-name: learning_app
    schema-action: none
```

Equivalent in `application.properties`:

```properties
spring.cassandra.contact-points=127.0.0.1:9042
spring.cassandra.local-datacenter=datacenter1
spring.cassandra.keyspace-name=learning_app
spring.cassandra.schema-action=none
```

Meaning of each property:

| Property | Function | Practical notes |
| --- | --- | --- |
| `spring.cassandra.contact-points` | One or more initial contact addresses for the driver to discover topology | Addresses must be reachable by the **application process**; it does not have to list every node |
| `spring.cassandra.local-datacenter` | Datacenter that the driver treats as local for node selection and request routing | Must **exactly** match the DC name reported by Cassandra |
| `spring.cassandra.keyspace-name` | Default keyspace for operations and table names without a keyspace prefix | The keyspace usually must be created before the application starts |
| `spring.cassandra.schema-action` | Policy for how Spring Data Cassandra handles schema based on entities at startup | Use `none` in environments where schema is managed via dedicated migrations/CQL |

**`contact-points` are bootstrap addresses, not a fixed list of all nodes that will serve queries.** After connecting, the driver fetches metadata and topology from the cluster, then routes requests to the appropriate nodes. In a real cluster, declare a few stable contact points; avoid depending on a single address when possible.

Example with multiple contact points:

```yaml
spring:
  cassandra:
    contact-points:
      - cassandra-1.internal:9042
      - cassandra-2.internal:9042
    local-datacenter: dc1
    keyspace-name: learning_app
    schema-action: none
```

The name `dc1` is just an example: check the actual value using CQL or an administration tool. The value `127.0.0.1` is only valid if Cassandra is genuinely reachable from **the exact host where the Spring Boot process runs**. When the API and Cassandra run in two separate containers, `localhost` inside the API container is not the database container.

### `port` and `host:port` addresses

In Boot versions that support `spring.cassandra.port`, this is the default native transport port when contact points contain only hostnames; Cassandra's standard port is `9042`. Some configurations specify `host:9042` directly in each contact point. Pick **one clear convention** consistently across environments; do not confuse port `9042` with internode or HTTP ports.

```yaml
spring:
  cassandra:
    contact-points: cassandra.internal
    port: 9042
    local-datacenter: dc1
```

## 3. Identifying the right datacenter and keyspace

### Local datacenter: a common cause of startup failures

The driver uses datacenter information to pick nodes close to the application and avoid unintended cross-DC routing. If `local-datacenter` says `dc1` while the actual cluster uses `datacenter1`, the session may fail to initialize or fail to find any node matching the load-balancing policy.

In `cqlsh`, check:

```sql
SELECT data_center, release_version
FROM system.local;
```

The returned `data_center` value is the authoritative basis for setting `spring.cassandra.local-datacenter`, not an arbitrary name written in a YAML file. In multi-datacenter clusters, choosing the local DC also relates to where the application is deployed and how the keyspace is replicated.

### Keyspace and replication

Example of creating a keyspace for a **single-node** practice cluster:

```sql
CREATE KEYSPACE IF NOT EXISTS learning_app
WITH replication = {
  'class': 'SimpleStrategy',
  'replication_factor': 1
};

CREATE TABLE IF NOT EXISTS learning_app.notes_by_id (
  id uuid PRIMARY KEY,
  title text
);
```

Note that `SimpleStrategy` and replication factor 1 here are only for single-node learning. For multi-node/multi-DC clusters, consider `NetworkTopologyStrategy` with per-datacenter replication factors. The `keyspace-name` property only selects which keyspace to access; **it does not define replication or guarantee that the keyspace exists**.

If the keyspace is wrong or missing, the application may fail immediately during session initialization or when running statements, depending on configuration and access timing. Do not work around this by letting the application auto-create the entire schema in production.

## 4. Authentication and managing sensitive credentials

Cassandra can be configured with authentication/authorization; if the cluster requires login, provide a username/password to the driver:

```yaml
spring:
  cassandra:
    contact-points: ${CASSANDRA_CONTACT_POINTS}
    local-datacenter: ${CASSANDRA_LOCAL_DC}
    keyspace-name: ${CASSANDRA_KEYSPACE}
    username: ${CASSANDRA_USERNAME}
    password: ${CASSANDRA_PASSWORD}
    schema-action: none
```

`${CASSANDRA_USERNAME}` and `${CASSANDRA_PASSWORD}` tell Spring Boot to read values from the environment or integrated configuration sources. Never commit real passwords to Git, never log credentials, and avoid printing the entire Spring Environment when troubleshooting.

Several principles:

1. Use a Cassandra account with permissions scoped to actual operations; a read-only API does not need schema-altering privileges.
2. Store secrets in a secret manager, deployment-provided environment variables, or your organization's secure configuration mechanism.
3. Separate the migration/schema account from the runtime API account in production operations.
4. If credentials need to be rotated, understand session/connection lifecycles and the deployment rollout mechanism so the application picks up new credentials.

Environment variables like `CASSANDRA_PASSWORD` are only mapped when **referenced** in YAML as shown above. Another approach is using env names following relaxed binding rules, such as `SPRING_CASSANDRA_USERNAME`; when doing so, make sure the value is supplied by the application runtime environment.

## 5. Encrypted connections: TLS and SSL bundles

If Cassandra requires client-to-node TLS, the client must enable TLS and trust the server's certificate. You cannot resolve a TLS handshake failure by tweaking consistency levels or timeouts.

In Spring Boot versions that support **SSL bundles** for Cassandra, you can separate truststore configuration from connection properties:

```yaml
spring:
  ssl:
    bundle:
      jks:
        cassandra-client:
          truststore:
            location: ${CASSANDRA_TRUSTSTORE_LOCATION}
            password: ${CASSANDRA_TRUSTSTORE_PASSWORD}

  cassandra:
    contact-points: ${CASSANDRA_CONTACT_POINTS}
    local-datacenter: ${CASSANDRA_LOCAL_DC}
    keyspace-name: ${CASSANDRA_KEYSPACE}
    username: ${CASSANDRA_USERNAME}
    password: ${CASSANDRA_PASSWORD}
    ssl:
      bundle: cassandra-client
```

Some Boot releases provide a `spring.cassandra.ssl.enabled` property; exact configuration and `ssl.bundle` support must be checked in the metadata/documentation **of the Boot version you are using**. Do not disable certificate validation as a long-term fix for connection errors. DNS names on the certificate, the trust chain, certificate expiration, and server TLS policies must match the environment.

When running local Cassandra without TLS enabled, **do not add TLS configuration just to be "complete"**: a client speaking TLS against a server configured for unencrypted native protocol will also fail.

## 6. Timeouts and default request policies

`spring.cassandra.request.*` and `spring.cassandra.connection.*` control client-side behavior. They do not improve partition key effectiveness or fix queries that scan large volumes of data.

```yaml
spring:
  cassandra:
    request:
      timeout: 3s
      page-size: 500
      consistency: LOCAL_QUORUM
      serial-consistency: LOCAL_SERIAL
    connection:
      connect-timeout: 5s
```

| Property | Meaning | How to evaluate |
| --- | --- | --- |
| `spring.cassandra.request.timeout` | Default wait time for a CQL request | Balance against API SLOs, cluster latency, and retry policy; do not raise unboundedly |
| `spring.cassandra.connection.connect-timeout` | Wait time when establishing a connection to a node | Must suit the network and deployment environment |
| `spring.cassandra.request.page-size` | Target number of rows per driver page/fetch | Not the total API row count and not a replacement for `LIMIT` |
| `spring.cassandra.request.consistency` | Default consistency level for reads/writes | Choose based on replication factor, topology, and business guarantees |
| `spring.cassandra.request.serial-consistency` | Serial consistency used for lightweight transactions (LWT) | Only applies to conditional operations using LWT |

**Distinguish timeouts from data limits:** `request.timeout: 3s` does not mean CQL stops reading across all components at exactly three seconds; the application must still define overall endpoint timeouts, retry budgets, and bounds on how many partitions/resources may be touched.

### How does `page-size` differ from `LIMIT`?

Consider this CQL:

```sql
SELECT id, title
FROM learning_app.notes_by_id
LIMIT 20;
```

`LIMIT 20` caps the maximum number of rows the query will return; `page-size`/fetch size controls how many rows the driver expects to fetch per page from the server, **without guaranteeing that the query's total row count is 20**. If an API needs cursor-based pagination, the service must also manage the paging state and user authorization.

In Spring Data Cassandra, `Slice` results or appropriate paging APIs help read data incrementally; the paging state is bound to **a specific query**, not an arbitrary offset. Do not embed raw paging state into public URLs without wrapping, parameter validation, and authentication checks.

### Consistency level: understanding the scope

`LOCAL_QUORUM` suits many single-datacenter replication use cases when balancing consistency and availability, though **it is not the right choice for every workload**. `LOCAL_ONE` can lower latency and improve responsiveness in some scenarios, at the cost of potentially reading stale data after a write. When replicas span multiple DCs, `LOCAL_*` applies to the declared local DC; replication must be configured properly.

With `LOCAL_SERIAL`, distinguish serial consistency (the conditional phase of an LWT) from normal read/write consistency. Setting a default does not turn queries without `IF` into LWTs. Nor is consistency across **multiple denormalized tables** guaranteed simply by changing a default property.

## 7. Extended properties and driver configuration files

Spring Boot exposes commonly used properties, while the Java Driver offers many advanced settings: telemetry/metrics, load balancing, speculative execution, request throttling, reconnection, metadata, complex TLS, and more.

Key areas to know at a high level:

| Group | Example Spring Boot properties | When to use |
| --- | --- | --- |
| Connection | `spring.cassandra.connection.connect-timeout` | Remote nodes, variable network conditions |
| Request | `spring.cassandra.request.timeout`, `page-size` | When clear SLOs and load bounds exist |
| Throttling | `spring.cassandra.request.throttler.*` (if supported by your Boot version) | Need to bound concurrent/queued requests on the client |
| Pool | `spring.cassandra.pool.*` (if supported by your Boot version) | Need tuning after observing connection counts |
| Schema | `spring.cassandra.schema-action` | Separating local development from production |
| Driver config | `spring.cassandra.config` | Advanced driver options not exposed directly |

Example declaring a driver configuration file in Boot versions that support `spring.cassandra.config`:

```yaml
spring:
  cassandra:
    config: classpath:application-driver.conf
```

Illustrative HOCON contents of `application-driver.conf`:

```hocon
datastax-java-driver {
  basic {
    request {
      timeout = 3 seconds
    }
  }
}
```

If a setting appears in both `spring.cassandra.*` and the driver config file, check the **precedence rules of your Spring Boot/Driver version** and verify the effective value at runtime. Keep a single primary source of declaration per option to minimize overlapping configuration risks.

**Do not blindly raise pool sizes, timeouts, or enable speculative execution to mask inefficient queries.** Those settings can increase load on the cluster. Before tuning them, check whether the CQL uses a proper partition key, how many partitions are read, whether requests have sensible paging/`LIMIT`, and how tombstones and p95/p99 latency behave.

## 8. Managing configuration across environments

An application typically has local dev, staging, and production environments. Instead of copying, pasting, and manually editing endpoints in source code, use **Spring profiles** and environment variables.

Default configuration example:

```yaml
# application.yml
spring:
  cassandra:
    contact-points: ${CASSANDRA_CONTACT_POINTS:127.0.0.1:9042}
    local-datacenter: ${CASSANDRA_LOCAL_DC:datacenter1}
    keyspace-name: ${CASSANDRA_KEYSPACE:learning_app}
    schema-action: none
    request:
      timeout: 3s
      page-size: 200
```

Configuration example applied only to the `prod` profile:

```yaml
# application-prod.yml
spring:
  cassandra:
    contact-points: ${CASSANDRA_CONTACT_POINTS}
    local-datacenter: ${CASSANDRA_LOCAL_DC}
    keyspace-name: ${CASSANDRA_KEYSPACE}
    username: ${CASSANDRA_USERNAME}
    password: ${CASSANDRA_PASSWORD}
    schema-action: none
    request:
      timeout: 2s
      page-size: 200
      consistency: LOCAL_QUORUM
```

Note that the sample intentionally leaves production variables **without fallbacks**, so missing deployment parameters fail fast. TLS policy, truststores, consistency level, and timeouts must be determined for the real cluster. Do not carry local defaults like `127.0.0.1` into production when no Cassandra instance exists on loopback.

Spring Boot supports multiple property sources (config files, environment, command-line, secret/config integrations, etc.) with defined precedence rules. When a value is unexpected, inspect the bound value and its property source using protected operational tooling; **never expose passwords, tokens, or the full environment** in actuator endpoints or logs.

### Common networking pitfalls

| Where does the app run? | Where does Cassandra run? | Typical contact point |
| --- | --- | --- |
| Same machine as local Cassandra | Native port exposed on loopback | `127.0.0.1:9042` |
| Another container on the same Docker network | Cassandra service container | Service DNS name, e.g., `cassandra:9042` |
| Pod in Kubernetes | Reachable Cassandra service/address | Service DNS or driver-supported endpoint |
| Separate server/cloud | Private Cassandra cluster | Internal DNS/IP, appropriate TLS and credentials |

For multi-node clusters, verify that **the node addresses discovered by the driver are reachable from the application's location**. Being able to reach only the bootstrap contact point while failing to route to advertised nodes can still cause failures after the session initializes.

## 9. Connecting `CqlSession` to repositories, templates, and CQL

With a Boot-managed Spring Data Cassandra dependency:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-cassandra</artifactId>
</dependency>
```

Spring Boot normally auto-configures `CqlSession` when the matching dependencies are present and auto-configuration conditions are met. Spring Data Cassandra uses that connection for repositories and `CassandraTemplate`. Do not create a new `CqlSession` for **each HTTP request**; the driver session is designed to be reused and manages connection resources.

Example basic CQL smoke check:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.Row;

public final class CassandraConnectionCheck {

    public static String serverVersion(CqlSession session) {
        Row row = session.execute(
            "SELECT release_version FROM system.local"
        ).one();

        if (row == null) {
            throw new IllegalStateException("Unable to read system.local");
        }

        return row.getString("release_version");
    }
}
```

The snippet above demonstrates **testing the session injected by Spring Boot**, not creating a second session. The CQL query reading `system.local` is for environment observation; for business verification, run a query using a **real partition key** of an application table.

The following example illustrates reading by ID and mapping requirements:

```sql
SELECT id, title
FROM learning_app.notes_by_id
WHERE id = 11111111-1111-1111-1111-111111111111;
```

Once connected successfully, verify next:

- Does the `@Table` entity map to the right table name and keyspace?
- Can the repository or `CassandraTemplate` read and write real data?
- Do CQL queries specify the partition key without indiscriminately relying on `ALLOW FILTERING`?
- Do `request.page-size`, timeout, and consistency settings fit the query pattern?
- Do multi-page APIs handle paging state, partition bounds, and concurrent data changes?

**Connectivity is a prerequisite, but query-driven data modeling determines whether performance holds up** in distributed Cassandra.

## 10. Diagnosing configuration errors by symptom

| Symptom | First possibility to check | Resolution direction |
| --- | --- | --- |
| Cannot connect to any contact point | DNS, IP, port 9042, firewall, Cassandra not ready | Test network connectivity from where Spring Boot runs |
| Reports local datacenter mismatch | `local-datacenter` differs from `system.local.data_center` | Cross-check actual DC name and topology |
| Authentication failed | Wrong credentials/permissions or different server auth config | Check role and authentication mechanism without logging secrets |
| TLS handshake failed | Server lacks TLS, wrong truststore/CA, hostname mismatch | Inspect TLS policies on both sides |
| Keyspace does not exist | Wrong `keyspace-name` or not created yet | Create keyspace via appropriate migration/CQL |
| App starts, repository query reports missing table | Wrong table name, keyspace, mapping, or schema not deployed | Check schema and `@Table` |
| Request timeout or high p99 | Expensive query, hot partition, network/coordinator wait | Measure CQL, partitions, tombstones, and load; adjust timeout after understanding cause |
| Paging missing/duplicate data | Fake offsets, reusing paging state on wrong query, concurrent edits | Use query-scoped cursors, control ordering and boundaries |
| Driver works locally but fails in container | `localhost` misdirected, container DNS unresolved | Use an endpoint reachable from the application container |

Do not assume every Cassandra-related error stems from `spring.cassandra.*`. For example, a query filtering on a column outside the partition access path cannot be fixed by raising `request.timeout`.

### Pre-staging/production verification checklist

1. **Verify versions:** Java, Spring Boot, Spring Data Cassandra, Java Driver, and Cassandra Server form a compatible matrix; inspect the dependency tree rather than just reading `pom.xml`.
2. **Verify networking:** From the API runtime, contact points are reachable, and nodes discovered by the driver are also reachable.
3. **Verify topology:** DC name and keyspace are right; the keyspace has appropriate replication.
4. **Verify security:** Account, permissions, and TLS/truststore are right; secrets are provisioned securely.
5. **Verify data path:** Run `INSERT/SELECT` via CQL, entity mapping, repositories, and `CassandraTemplate`.
6. **Verify operations:** Measure timeouts, request counts, p95/p99, and read/write throughput; test paging and consistency across multiple nodes or replica failures.

## 11. Practice exercises

**Exercise 1 – Local to Docker:** The API runs on the host machine and Cassandra runs in a container publishing port `9042`. Write the required YAML. Then move the API into another container on the same Docker network: which properties must change, which can stay the same, and which CQL statement verifies the DC?

**Exercise 2 – Choosing consistency:** A keyspace uses `NetworkTopologyStrategy` with replication factor 3 in the local DC. Compare `LOCAL_ONE` and `LOCAL_QUORUM` for an API that reads orders immediately after writing; explain the impact on consistency, latency, and availability requirements. When denormalized tables exist, why is one query's consistency insufficient to prove all tables are synchronized?

**Exercise 3 – Paging:** A repository fetches event history by `tenant_id`. If `page-size: 200` is configured while the API sets `limit=50`, what do the two numbers mean? Why might increasing `page-size` to 20,000 increase memory/latency instead of making the query faster?

**Exercise 4 – Troubleshooting:** An application sets `local-datacenter: dc1`, Cassandra reports `datacenter1`, and `spring.cassandra.contact-points=127.0.0.1:9042` is used inside an API container separate from the Cassandra container. Identify the two distinct problems, how to fix them, and how to verify after fixing.

**Self-check:**

1. Which minimal properties tell Spring Boot where to connect to Cassandra and which keyspace to use?
2. Does `contact-points` require listing every node in the cluster?
3. Does `schema-action: none` create tables automatically? Who is responsible for managing schemas?
4. How does `request.page-size` differ from `LIMIT` and API result limits?
5. When should `username`, `password`, and SSL bundles be set, and how do you avoid leaking secrets?
6. Why must `local-datacenter` match the actual topology?

## Conclusion

The **`spring.cassandra`** property group defines connection endpoints, datacenter, keyspace, authentication/TLS, request policies, and connection tuning for Spring Data Cassandra. Start with minimal configuration, and only add timeouts/consistency/paging and driver options once you understand your query needs, topology, and SLOs. Use Spring profiles or a secret manager to manage environment-specific values. After connecting successfully, always verify entity mapping, repositories, `CassandraTemplate`, partition-key-based CQL, and paging/consistency behavior on a real cluster.

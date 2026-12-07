# Integrating MySQL, PostgreSQL, Redis, Kafka, and NGINX

MySQL, PostgreSQL, Redis, Kafka, and NGINX sit at different positions in a system, so they cannot all be observed with a single generic connection configuration. Databases expose status via monitoring query accounts, Redis has its own command and ACL model, Kafka brokers are commonly collected via JMX, and NGINX exposes a status endpoint.

This lesson focuses on selecting data sources, preparing permissions, and configuring basic Agent integrations for these five technologies. Afterward, you verify fresh data and understand limitations: dependency service metrics do not automatically replace logs or APM of the applications using those services.

## 1. Connection map

| Technology | Check name | Source to prepare | Typical operational question |
|---|---|---|---|
| MySQL | `mysql` | Connection and MySQL monitoring account | How are connections, load, and database status? |
| PostgreSQL | `postgres` | Connection, account, and statistics permissions | Are connections, DB activity, and waits abnormal? |
| Redis | `redisdb` | Connection with appropriate Redis permissions | Are memory, clients, or evictions changing? |
| Kafka broker | `kafka` | JMX and JMXFetch runtime prerequisites | Are there broker, throughput, or replication issues? |
| NGINX | `nginx` | Status endpoint matching the NGINX edition | How are connections and traffic through the proxy? |

The check name is used in configuration and diagnostics. Product names in the UI do not always match this string—for example, Redis uses `redisdb` and PostgreSQL uses `postgres`.

The following examples are for an Agent on a host. In containers or Kubernetes, translate configuration to a supported method such as Autodiscovery and adjust addresses to the actual network.

## 2. General checklist before editing configuration

For each source, record clearly:

1. Endpoint or address from where the Agent runs.
2. Whether the resource is primary, replica, broker, or a specific proxy.
3. Account and permissions used for observation.
4. How secrets are retrieved.
5. Supported source and integration versions.
6. Environment tags and source identifiers.
7. A metric or service check used for acceptance.

Do not assume `localhost` is always the data host. If the Agent runs in another container, `localhost` may point to the Agent container itself.

Addresses and passwords in this lesson are placeholders. Replace them with values provisioned via an appropriate secrets management mechanism; sample configs are not complete production deployments.

## 3. MySQL: connection and dedicated monitoring permissions

The MySQL integration collects signals such as throughput, connections, errors, and InnoDB status. The standard integration differs from Database Monitoring, which provides deeper query analysis and requires separate setup. [MySQL Integration](https://docs.datadoghq.com/integrations/mysql/)

Prepare a monitoring account matching the MySQL version and selected collection options. Restrict allowed source connections and grant permissions needed for observation; do not use the application's `root` account as default credentials.

Example in `mysql.d/conf.yaml`:

```yaml
init_config:

instances:
  - host: mysql-staging.example.internal
    port: 3306
    username: datadog
    password: "<MYSQL_MONITOR_PASSWORD>"
    tags:
      - env:staging
      - data_service:learning-mysql
      - team:learning-platform
```

Cross-check field names against the example of the actual integration version, especially when inheriting older configurations.

### How to read results

Confirm the exact instance, connecting account, and fresh data. You can start with `mysql.uptime` to verify the source, then select metrics answering connection or load questions.

Do not infer that all extended metrics are collected by default. Extended options may require corresponding permissions and configuration.

## 4. PostgreSQL: distinguishing instance and logical database

The Postgres integration provides health and performance metrics. Create a monitoring account with statistics-read permissions matching the version; documentation specifies separate preparation steps per PostgreSQL version. Standard integration and Database Monitoring must be distinguished. [Postgres Integration](https://docs.datadoghq.com/integrations/postgres/)

Example in `postgres.d/conf.yaml`:

```yaml
init_config:

instances:
  - host: postgres-staging.example.internal
    port: 5432
    username: datadog
    password: "<POSTGRES_MONITOR_PASSWORD>"
    dbname: postgres
    tags:
      - env:staging
      - data_service:learning-postgres
      - team:learning-platform
```

The target database used to connect must exist and the account must be allowed to connect. Collecting table- or relation-level metrics may require additional design per logical database.

### How to read results

An initial metric to use is `postgresql.connections`. When viewing it, know whether figures are grouped by database or other dimensions.

Connecting to one database does not automatically prove every other database on the same instance is covered. State the expected scope rather than treating a single healthy status line as covering everything.

## 5. Redis: command permissions and memory semantics

The Redis integration collects signals on performance, memory, blocked clients, persistence, and expired or evicted keys. With Redis using ACLs, pick an account with appropriate permissions for the commands the check runs. [Redis Integration](https://docs.datadoghq.com/integrations/redis/)

Example in `redisdb.d/conf.yaml`, for a source supporting usernames:

```yaml
init_config:

instances:
  - host: redis-staging.example.internal
    port: 6379
    username: datadog
    password: "<REDIS_MONITOR_PASSWORD>"
    tags:
      - env:staging
      - data_service:learning-redis
      - team:learning-platform
```

Authentication and TLS settings must be adjusted to the actual source. Do not copy a standalone Redis configuration to a cluster or managed service without checking support requirements.

### How to read results

You can inspect `redis.mem.used` and `redis.net.clients` to verify two initial angles.

Redis memory does not equal total host memory. When investigating memory pressure, understand whether the metric describes data, the process, or OS resources.

Rising eviction metrics are a clue to inspect eviction policy and capacity, not automatic proof that memory must be increased immediately.

## 6. Kafka: broker JMX and consumer lag are two separate paths

The Kafka broker integration uses JMXFetch to collect JMX metrics and requires suitable JVM conditions where the JMX collector runs. Check the Kafka source, management environment, and JMX exposure before choosing the integration. [Kafka Broker Integration](https://docs.datadoghq.com/integrations/kafka/)

Illustrative configuration snippet in `kafka.d/conf.yaml`:

```yaml
init_config:
  is_jmx: true
  collect_default_metrics: true

instances:
  - host: kafka-broker-staging.example.internal
    port: 9999
    tags:
      - env:staging
      - data_service:learning-kafka
      - broker:broker-1
```

`9999` is a hypothetical JMX port for the example, not the Kafka client port. You must declare the actual port, authentication, TLS, and advertised address per the real JMX design.

The fields `is_jmx` and `collect_default_metrics` come from the Kafka configuration example. [Kafka Configuration Example](https://github.com/DataDog/integrations-core/blob/master/kafka/datadog_checks/kafka/data/conf.yaml.example)

### Do not use client connectivity to prove JMX

An application connecting to the broker to produce messages does not prove the Agent can access JMX. The two paths can differ in ports, permissions, and network policies.

An initial TCP connection to a port also does not describe every step of the monitoring protocol. When errors occur, read JMX messages instead of switching to the Kafka client port.

### Consumer lag

The Kafka Consumer integration fetches offsets and calculates lag between broker offsets and consumer offsets. This is a separate path requiring consumer group scope, connectivity, and appropriate permissions. [Kafka Consumer Integration](https://docs.datadoghq.com/integrations/kafka-consumer/)

Do not conclude consumers are healthy just because the broker has throughput. Producers may keep sending while a consumer group processes slowly or stalls.

## 7. NGINX: preparing the status endpoint

The NGINX integration collects connection and request metrics. For NGINX Open Source, the `stub_status` module is required; NGINX Plus has an API source and different dataset. [NGINX Integration](https://docs.datadoghq.com/integrations/nginx/)

Example for an Agent on the same host, within a managed NGINX configuration:

```nginx
server {
    listen 127.0.0.1:8081;

    location /nginx_status {
        stub_status;
    }
}
```

This is a status configuration snippet for a local model; validate and apply it per your environment's NGINX workflow.

Example `nginx.d/conf.yaml`:

```yaml
init_config:

instances:
  - nginx_status_url: http://127.0.0.1:8081/nginx_status
    tags:
      - env:staging
      - data_service:learning-nginx
      - team:learning-platform
```

### How to read results

You can verify `nginx.net.connections` and `nginx.net.request_per_s`.

If the Agent is on another machine or container, the loopback address and reachability must be redesigned. Restrict the endpoint to authorized sources instead of exposing it to all networks just so the Agent can read it.

A page returning HTTP 200 containing the main website's HTML is not a properly formatted status endpoint.

## 8. Do not mix metrics, logs, and APM

```mermaid
flowchart TB
    DB[Dependent service] --> INT[Integration metrics]
    DB --> LOG[Source logs when configured]
    APP[Calling application] --> TRACE[Instrumentation and traces]
    INT --> DD[Datadog]
    LOG --> DD
    TRACE --> DD
```

The three paths answer different questions:

| Path | Example question |
|---|---|
| Integration metrics | Are MySQL connections rising? Does Redis have memory pressure? |
| Source logs | Which upstream error did NGINX report? What messages did the database log? |
| Application traces | Which dependency call is a user request waiting on? |

Configuring metrics does not guarantee logs are being read. APM requires instrumentation inside the applications calling those services.

For database logs, consider query contents and sensitive data. Do not enable logging full text of every query just because an example configuration permits it.

## 9. Applying and verifying at the Agent

After preparing an integration within your assigned scope:

1. Apply configuration via the actual management source.
2. Restart or reload the Agent using the appropriate mechanism.
3. Read `status`.
4. Cross-check instances via `configcheck`.
5. Run a targeted `check` when appropriate.
6. Confirm fresh data in Datadog.

Linux example, with the Agent account confirmed as `dd-agent`:

```bash
sudo datadog-agent status
sudo -u dd-agent -- datadog-agent configcheck
sudo -u dd-agent -- datadog-agent check mysql
```

Replace `mysql` with `postgres`, `redisdb`, or `nginx` when checking the corresponding check. For Kafka, pay attention to JMXFetch status and Agent diagnostic commands; do not assume every JMX integration executes the same way as standard checks.

The CLI provides tools for inspecting status, config, and running checks; choose commands according to platform. [Agent Commands](https://docs.datadoghq.com/agent/configuration/agent-commands/)

### Inspect per instance

An integration can have multiple sources. Success of the first instance does not prove the second instance is being collected.

Record the exact address, role, and tags of each source. Do not just look for the integration name and overlook failing instances.

## 10. Verify fresh data with minimal queries

The following examples use the `data_service` tag from the lesson configs:

```text
avg:mysql.uptime{env:staging,data_service:learning-mysql}

avg:postgresql.connections{env:staging,data_service:learning-postgres}

avg:redis.mem.used{env:staging,data_service:learning-redis}

avg:kafka.messages_in.rate{env:staging,data_service:learning-kafka}

avg:nginx.net.connections{env:staging,data_service:learning-nginx}
```

Use metrics present in your actual source and config. Load-dependent metrics can legitimately be `0`; you do not need to generate heavy load just to get an upward line.

For each query:

- Pick the right site and organization.
- Pick a time range after deployment.
- Check actual tags.
- Confirm fresh data points exist.
- Check units and aggregation method.
- Distinguish multiple instances when needed.

A metric name appearing in autocomplete may be historical data. It does not prove the newly deployed configuration is working.

### Remote sources and metric host

If the Agent collects a service remotely, the host associated with the data must be read per the integration's mechanism. Do not infer a host chart always reflects the source machine in the same way.

The `data_service` tag in this lesson helps identify the logical source. It does not replace resource identity, host, or primary/replica role when investigating in detail.

## 11. Troubleshooting common errors

| Technology | Symptom | What to inspect |
|---|---|---|
| MySQL | Connects but misses a group of metrics | Statistics permissions and options enabling that group |
| PostgreSQL | Instance data exists but relation metrics missing | Logical database, relation scope, and permissions |
| Redis | Authenticates but a command is denied | ACLs and exact commands used by the check |
| Kafka | Client sends messages yet JMX fails | JMX port and config, JVM, advertised address, and permissions |
| NGINX | Endpoint returns unparseable content | Correct status endpoint, module, and NGINX edition |
| All | Check has results yet dashboard is empty | Sending path, tags, time range, widget source, and permissions |
| All | Unintended duplicate data present | Multiple collectors or multiple instances collecting the same target |

Do not use a full-privilege account to mask failing to identify missing permissions. Authentication errors, permission errors, network errors, and disabled metrics are separate issues.

## 12. A cross-system investigation scenario

Suppose learners report slow course enrollment.

Evidence can be correlated as follows:

1. APM identifies the request is slow during the data-write step.
2. PostgreSQL metrics show connection status and database activity in the same window.
3. Application logs add timeout messages or pool errors.
4. Redis metrics help verify whether a cache change is involved.
5. Kafka consumer lag shows whether post-enrollment work is backing up.
6. NGINX metrics and logs place the impact in the context of incoming traffic.

Not every technology has to be a root cause. Follow only hypotheses supported by data.

If Kafka lag rises while the HTTP enrollment step completes quickly, distinguish API response latency from asynchronous job processing time. They are two different operational outcomes.

## 13. Managing permissions, scope, and data volume

### 13.1. Dedicated monitoring accounts

Observability accounts must be managed per source:

- Have an owner.
- Only connect from necessary locations.
- Have permissions matching enabled features.
- Store and rotate secrets via organizational mechanisms.
- Have a revocation plan when retiring the source.

Agent OS permissions do not replace permissions inside MySQL, PostgreSQL, or Redis.

### 13.2. Expanded metric scope

Dimensions such as database, table, topic, partition, or consumer group can generate many data combinations. Choose according to operational questions and required coverage.

Do not enable every option simply because a dashboard has a slot for them. A small set of meaningful metrics with clear ownership is easier to maintain than a broad configuration nobody understands.

### 13.3. Managed services

If the source is a cloud-managed service, you may not have access to the same interfaces or privileges as a self-hosted instance. Choose the integration and guide matching that hosting model.

For instance, self-hosted Kafka JMX config should not be assumed to apply to every managed Kafka service.

## 14. Practice exercise

You do not need to spin up all five technologies yourself if your environment provides only a subset. Practice on the assigned sources while completing the design table for the remaining ones.

### Requirement 1: Build a connection table

For each technology, record Agent location, endpoint, check, source identity, permissions, and the acceptance signal.

### Requirement 2: Configure one source

Use an example matching the real integration version and source. Do not leave placeholders in the deployed configuration.

### Requirement 3: Verify at the collector

Record recognized config, instances, and status. If errors occur, categorize them before fixing.

### Requirement 4: Verify in Datadog

Use a minimal query to find fresh data. Record time range, metric, tags, and conclusion limits.

### Requirement 5: Distinguish signal types

State whether logs and APM have been configured. Do not mark them complete merely because metrics have data.

### Requirement 6: Handover

Reports should include:

```text
Technology and version:
Integration or check:
Source and role:
Collector location:
Non-secret configuration:
Permission scope:
Agent evidence:
Fresh signal in Datadog:
Logs and APM:
Owner, limits, and remaining work:
```

## 15. Self-check questions

1. Why do the five technologies require different sources and observability permissions?
2. How does the standard MySQL or PostgreSQL integration differ in scope from Database Monitoring?
3. Does connecting to one logical database prove all databases are covered?
4. How can Redis ACLs cause a check to work only partially?
5. Why does the Kafka client port not substitute for the JMX port?
6. Are broker metrics sufficient to conclude consumers are keeping up?
7. Is an NGINX page returning HTTP 200 necessarily a valid status endpoint?
8. How do integration metrics, source logs, and APM answer different questions?
9. When the Agent collects a remote source, what should you watch out for regarding `host` and source identity?
10. What evidence is required to accept that an integration has received fresh data?

The five integrations have distinct access methods yet share one verification chain: right source, sufficient permissions, effective config, and fresh data at the destination. Understanding each signal's semantics helps you connect dependency service health with application behavior during real investigations.
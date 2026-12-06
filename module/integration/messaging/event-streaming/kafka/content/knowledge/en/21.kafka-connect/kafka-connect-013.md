# Deploying, Updating, and Securing Connect Workers

## Lesson objectives

Kafka Connect runs connectors to move data between Kafka and external systems. In production, workers must be deployed as a cluster, share state through internal topics, load the right plugins, accept connector configurations via the REST API, and connect to Kafka using proper security identities. Updating workers or plugins must also be coordinated so tasks can shift to other workers without unintended loss of progress.

After this lesson, you will be able to:

- Distinguish standalone mode from distributed mode and choose the right mode for an environment.
- Configure workers and internal topics for a distributed Connect cluster.
- Deploy multiple workers sharing `group.id` and compatible configurations.
- Manage connectors via the REST API and understand the impact of config changes.
- Install and update plugins uniformly across all workers.
- Configure secure Kafka connectivity using TLS/SASL and ACLs.
- Protect Connect's REST API using network policies, TLS, and proper authentication mechanisms.
- Manage secrets using `ConfigProvider` instead of writing credentials directly into connector configs.
- Perform rolling restarts, upgrade plugins/workers, and monitor tasks post-deployment.
- Build an operational checklist and troubleshoot common incidents.

## 1. Kafka Connect worker architecture

Kafka Connect is the runtime executing connectors. A connector defines a data source or data destination; a connector can split work into multiple tasks. A worker is the process executing the runtime, managing connectors/tasks, and communicating with the Kafka cluster.

Two common connector types:

- **Source connector:** reads data from an external system and writes records to Kafka.
- **Sink connector:** reads records from Kafka and writes data to an external system.

In distributed mode, multiple workers join a single Connect cluster. Workers coordinate through Kafka to store configurations, offsets, and connector/task statuses. If a worker stops, tasks can be redistributed to surviving workers.

```text
                  Kafka Connect REST API
                           |
                           v
                 +-------------------+
                 | Connect cluster   |
                 | group.id=connect  |
                 +-------------------+
                    /      |      \
                   /       |       \
                  v        v        v
             Worker 1  Worker 2  Worker 3
              |  |      |  |      |  |
              |  +------|--+------|--+---- Connector tasks
              |         |         |
              +---------+---------+
                        |
                        v
              Kafka internal topics
        config / offsets / status (replicated)
                        |
                        v
                  Kafka cluster

Source systems <--- Source connectors
Sink systems   ---> Sink connectors
```

A worker is not synonymous with a connector. One worker can run many tasks from many connectors; tasks of the same connector can be distributed across multiple workers depending on connector and configuration.

## 2. Standalone mode and distributed mode

### 2.1. Standalone mode

Standalone mode runs a single worker in one process. Connectors are declared via config files at startup. Offsets are typically stored in a local file via `offset.storage.file.filename`.

Example:

```bash
bin/connect-standalone.sh config/connect-standalone.properties \
  config/source-file.properties \
  config/sink-file.properties
```

Advantages:

- Easy to run locally, in labs, and for testing connectors.
- No need to create internal topics for distributed coordination.
- Simple configuration, easy to observe within a single process.

Limitations:

- No other worker takes over tasks when the process stops.
- Local offset files must be protected and backed up to preserve progress.
- Unsuitable as a production runtime needing high availability and scale-out.

### 2.2. Distributed mode

Distributed mode runs multiple workers in the same Connect cluster. Workers share the same `group.id` and internal topic configurations. Kafka stores connector configs, source offsets, and statuses so workers can coordinate and recover after restarts.

Start one worker:

```bash
bin/connect-distributed.sh config/connect-distributed.properties
```

Start additional workers with matching configuration in the same cluster. Workers must be able to reach the same Kafka cluster and carry compatible plugins.

Advantages:

- Tasks can be redistributed when workers stop or join the cluster.
- You can add workers to increase task execution resources.
- Connectors are managed via REST API instead of passing config files on every startup.
- Configs and offsets are stored in Kafka internal topics.

Distributed mode does not automatically guarantee linear scaling for every connector. Maximum task counts, source/destination limits, partitions, and connector parallelism still govern throughput.

### 2.3. Choosing a mode

| Criterion | Standalone | Distributed |
|---|---|---|
| Goal | Local, lab, simple testing | Production, HA, many connectors/tasks |
| Worker count | Single process | Multiple workers in the same cluster |
| Connector config storage | Startup config files | Kafka internal config topic |
| Source offset storage | Usually local file | Kafka internal offset topic |
| REST API | Available, manages one local worker | Available, manages cluster via REST API |
| Task failover | No replacement worker | Tasks can be redistributed |
| Scale out | No | Yes, subject to connector capabilities |

## 3. Configuring a distributed worker

Distributed workers are configured with a properties file, such as `config/connect-distributed.properties`.

### 3.1. Basic configuration

```properties
# Kafka cluster used as bootstrap
bootstrap.servers=kafka-1.internal:9092,kafka-2.internal:9092,kafka-3.internal:9092

# Connect cluster group name; all workers in the same cluster share this value
group.id=connect-prod

# Internal topics
config.storage.topic=connect-configs-prod
offset.storage.topic=connect-offsets-prod
status.storage.topic=connect-status-prod

# Replication for internal topics
config.storage.replication.factor=3
offset.storage.replication.factor=3
status.storage.replication.factor=3

# Partition counts for offset and status topics
offset.storage.partitions=25
status.storage.partitions=5

# Converters for key/value in Kafka
key.converter=org.apache.kafka.connect.storage.StringConverter
value.converter=org.apache.kafka.connect.json.JsonConverter
value.converter.schemas.enable=false

# Plugin directories
plugin.path=/opt/kafka/plugins

# REST API
rest.port=8083
rest.advertised.host.name=connect-1.internal
rest.advertised.port=8083
```

This is an illustrative example. Each worker needs a REST advertised address matching a hostname/port reachable by other workers. Do not copy the same `rest.advertised.host.name` to all nodes if they have distinct addresses.

### 3.2. Key properties

| Property | Meaning |
|---|---|
| `bootstrap.servers` | Kafka brokers for workers to fetch metadata and connect to the cluster |
| `group.id` | Connect worker group identifier; must match across workers in the same cluster |
| `config.storage.topic` | Internal topic storing connector and task configurations |
| `offset.storage.topic` | Internal topic storing source connector offsets |
| `status.storage.topic` | Internal topic storing connector/task statuses |
| `plugin.path` | Directories containing connector plugins and dependencies |
| `key.converter` | Default converter for record keys |
| `value.converter` | Default converter for record values |
| `rest.port` | Worker REST API port in configurations using this property |
| `rest.advertised.host.name` | Host advertised by the worker to other workers |
| `rest.advertised.port` | Port advertised by the worker to other workers |

REST listener property names and capabilities can vary by Kafka version. Some versions support `listeners` to declare HTTP/HTTPS URIs; check documentation for the exact Connect version being deployed.

### 3.3. `group.id` must be consistent

Workers belonging to the same Connect cluster must use the same `group.id`. If two groups of workers use different group IDs, they form two independent Connect clusters even when pointing to the same Kafka brokers.

Never share a `group.id` across independent Connect clusters. Likewise, never assign different `group.id` values to workers intended to form the same cluster.

### 3.4. Internal topics

Distributed Connect uses three primary internal topics:

| Topic | Purpose | Common configuration characteristics |
|---|---|---|
| Config topic | Stores connector/task configs | One partition, proper replication, `compact` cleanup policy |
| Offset topic | Stores source offsets | Multiple partitions to distribute keys, proper replication, `compact` |
| Status topic | Stores connector/task statuses | Can have multiple partitions, proper replication, `compact` |

Internal topics should be pre-created through cluster administration workflows in production to control partitions, replication, min ISR, and ACLs. If relying on worker auto-creation, verify broker auto-topic-creation and default topic settings satisfy requirements.

Example creating topics with Kafka CLI:

```bash
kafka-topics.sh --bootstrap-server kafka-1.internal:9092 \
  --create --topic connect-configs-prod \
  --partitions 1 --replication-factor 3 \
  --config cleanup.policy=compact

kafka-topics.sh --bootstrap-server kafka-1.internal:9092 \
  --create --topic connect-offsets-prod \
  --partitions 25 --replication-factor 3 \
  --config cleanup.policy=compact

kafka-topics.sh --bootstrap-server kafka-1.internal:9092 \
  --create --topic connect-status-prod \
  --partitions 5 --replication-factor 3 \
  --config cleanup.policy=compact
```

Adjust partition counts and replication factors for cluster size, connector/task counts, and availability goals. The config topic holds critical configuration state for the Connect cluster; never delete or replace this topic while the cluster is active.

### 3.5. Internal topics are not business data topics

Do not use `connect-configs-prod`, `connect-offsets-prod`, or `connect-status-prod` to hold business events. Do not let ordinary application consumers write to or alter these topics. Direct edits to internal data can cause Connect to lose configs, offsets, or status.

## 4. Deploying multiple workers

### 4.1. Uniform preparation

Before starting the second worker, verify that workers have:

- The same Kafka cluster and `group.id`.
- The same config/offset/status topic names.
- Compatible converters and identical data interpretation.
- Compatible Kafka Connect runtime versions.
- Identical connector plugins and compatible dependencies.
- Security settings allowing access to Kafka and internal topics.
- REST endpoints advertised with hostnames/ports reachable between workers.

Not every property has to be identical: REST hostnames, bind ports, log directories, and node-specific properties can differ. Settings affecting contracts, Kafka cluster, internal topics, and plugins must be managed uniformly.

### 4.2. Three-worker example

```text
connect-1.internal:8083  --+
connect-2.internal:8083  --+--> group.id=connect-prod
connect-3.internal:8083  --+    config topic=connect-configs-prod
                               offsets topic=connect-offsets-prod
                               status topic=connect-status-prod
```

Each worker runs as a separate process. You can use a shared config template and substitute node-specific values like advertised host, REST port, or log directory via environment variables or deployment templates.

### 4.3. Running workers with systemd

On Linux hosts, workers can be managed as services. Conceptual unit file example:

```ini
[Unit]
Description=Kafka Connect Distributed Worker
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=kafka-connect
Group=kafka-connect
ExecStart=/opt/kafka/bin/connect-distributed.sh /etc/kafka/connect-distributed.properties
Restart=on-failure
RestartSec=10
LimitNOFILE=100000

[Install]
WantedBy=multi-user.target
```

Adjust paths and user for your system. Use a dedicated user with least-privilege filesystem permissions; avoid running Connect as root unless specifically required.

### 4.4. Containers and Kubernetes

In containers/Kubernetes:

- Use images bundling the Kafka Connect runtime and plugins, or mount plugin directories through a controlled process.
- Give each pod an identity/REST advertised address compatible with cluster networking.
- Supply worker config via ConfigMaps or appropriate secret/config injection.
- Configure readiness/liveness probes suited to image and API behavior; `HTTP 200` on the root endpoint does not replace task health checks.
- Allocate enough CPU/memory for converters, connectors, and batch processing.
- Use rolling updates with an appropriate `maxUnavailable` so all workers do not stop simultaneously.
- Verify new pods can read secrets, truststores, plugins, and internal topics before taking tasks.

Do not scale pods just to raise replica count without verifying connectors can scale tasks in parallel. For some connectors, a single task remains the bottleneck regardless of worker count.

## 5. Managing connectors via REST API

In distributed mode, the REST API is the administrative interface for connectors. Requests can go to any worker in the cluster; Connect coordinates configs through internal topics and handles forwarding administrative requests per version mechanism.

### 5.1. Checking workers

```bash
curl http://connect-1.internal:8083/
```

List connectors:

```bash
curl http://connect-1.internal:8083/connectors
```

List connector plugins discovered by the worker:

```bash
curl http://connect-1.internal:8083/connector-plugins
```

The plugins endpoint confirms whether plugins are loaded on the queried worker. In a distributed cluster, check every worker because plugins can be missing or version-mismatched on a single node.

### 5.2. Creating a connector

Example creating a File Sink connector:

```bash
curl -X POST http://connect-1.internal:8083/connectors \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "orders-file-sink",
    "config": {
      "connector.class": "org.apache.kafka.connect.file.FileStreamSinkConnector",
      "tasks.max": "1",
      "topics": "orders",
      "file": "/var/lib/kafka-connect/orders.txt"
    }
  }'
```

This connector is only for demonstration/labs. The file path must exist or the worker user must have permissions to create/write the file. Production uses dedicated connectors for databases, object storage, or destination systems.

### 5.3. Checking status

```bash
curl http://connect-1.internal:8083/connectors/orders-file-sink/status
```

The response reports the status of the connector and each task, plus the worker running them. `FAILED` states require checking `trace`/exceptions and worker logs to find the root cause.

### 5.4. Fetching and updating config

Read current config:

```bash
curl http://connect-1.internal:8083/connectors/orders-file-sink/config
```

Update config with `PUT`:

```bash
curl -X PUT http://connect-1.internal:8083/connectors/orders-file-sink/config \
  -H 'Content-Type: application/json' \
  -d '{
    "connector.class": "org.apache.kafka.connect.file.FileStreamSinkConnector",
    "tasks.max": "2",
    "topics": "orders",
    "file": "/var/lib/kafka-connect/orders.txt"
  }'
```

`PUT` replaces the existing connector configuration with the submitted payload; send all required properties. Changing configs can cause connectors/tasks to reconfigure and redistribute. Inspect status after updating.

### 5.5. Pause, resume, restart, and delete

Common endpoints:

```bash
# Pause connector
curl -X PUT http://connect-1.internal:8083/connectors/orders-file-sink/pause

# Resume connector
curl -X PUT http://connect-1.internal:8083/connectors/orders-file-sink/resume

# Restart connector
curl -X POST http://connect-1.internal:8083/connectors/orders-file-sink/restart

# Delete connector
curl -X DELETE http://connect-1.internal:8083/connectors/orders-file-sink
```

The restart endpoint may accept query parameters to restart tasks or target only failed tasks depending on Kafka version. Check REST API documentation for your actual version before automating.

Pausing a connector is not deleting it. Pause retains connector config and allows resuming; delete removes the connector config from the Connect cluster. Deleting a connector does not automatically delete Kafka topics or data already written to destination systems.

## 6. Safely updating workers and connectors

### 6.1. Distinguishing worker config and connector config

| Config type | Examples | Common change method |
|---|---|---|
| Worker config | `group.id`, `bootstrap.servers`, `plugin.path`, security, REST listener | Update file/env and restart workers per plan |
| Connector config | `connector.class`, `tasks.max`, `topics`, source/destination endpoints | REST API `PUT /connectors/{name}/config` |
| Task config | Task configurations generated/distributed by connector | Managed by framework from connector config; never edit internal topic directly |
| Plugin code/dependencies | JARs, connector libraries, JDBC drivers | Update plugins on all workers and restart to load |

Do not update worker properties through the connector REST API. Conversely, do not restart the entire cluster just to change a single connector property when the REST API can update it safely.

### 6.2. Rolling worker restart

General procedure:

1. Verify the cluster has enough healthy workers so tasks can move to surviving nodes.
2. Verify internal topics have healthy replication/ISR.
3. Update config or plugins on one worker.
4. Restart that worker.
5. Wait for the worker to rejoin the group and task assignments to stabilize.
6. Check connector/task status, logs, and throughput.
7. Repeat for the next worker.
8. Finally, confirm all workers run the expected config/plugin versions.

Do not restart all workers simultaneously if maintaining connector availability is required. For major protocol/version upgrades, check Kafka and plugin upgrade guides before running mixed-version clusters.

### 6.3. Updating connector config

Before `PUT`ting config:

- Save the current config in a secure configuration management system.
- Run plugin schema/config validation.
- Determine whether the change restarts the connector or rebalances tasks.
- Verify offsets will be preserved; never delete the offset topic to force a connector rerun.
- Test on staging with representative data.
- Update the connector and read back config/status to verify.

Some properties may require a connector restart or task reconfiguration. Exact behavior depends on the connector implementation.

### 6.4. Upgrading plugins

Plugins must exist on every worker that can receive tasks. Procedure:

1. Identify compatible versions of connector, Kafka Connect runtime, Kafka client, and dependencies.
2. Check release notes, breaking changes, and Java requirements.
3. Package artifacts and dependencies into dedicated plugin directories.
4. Deploy the exact same artifact set across all workers.
5. Rolling-restart workers so Connect loads the new plugins.
6. Call `/connector-plugins` on each worker to verify classes/versions are discovered.
7. Check connector config validation, task startup, and logs.
8. Monitor lag, error rates, and output data after upgrading.

Never swap JARs actively loaded by classloaders inside a running process expecting Connect to hot-reload them. Plugin discovery happens at worker startup; restarting is the safe way to load new plugins unless your deployment docs explicitly state otherwise.

## 7. Plugin path and classloader isolation

### 7.1. `plugin.path`

`plugin.path` declares one or more directories containing plugins. Example:

```properties
plugin.path=/opt/kafka/plugins,/opt/company/connect-plugins
```

Each connector plugin should reside in its own directory with required dependencies:

```text
/opt/kafka/plugins/
  jdbc-source/
    kafka-connect-jdbc-<version>.jar
    dependency-a.jar
    dependency-b.jar
  object-storage-sink/
    connector.jar
    dependency-c.jar
```

Do not assume copying a single connector JAR is enough. Some plugins require JDBC drivers, cloud SDKs, or supporting libraries. Use pinned packages/container images so one worker does not end up with different dependencies from another.

### 7.2. Classloader isolation

Kafka Connect uses plugin classloaders to isolate connector dependencies from the runtime and other plugins. This reduces library conflicts but does not eliminate every conflict, particularly when plugins rely on incompatible system libraries or internal APIs.

Principles:

- Do not place multiple versions of the same connector in the same plugin directory without an explicit isolation strategy.
- Do not arbitrarily copy plugin dependencies into Kafka Connect's `libs` directory.
- Keep each plugin's dependencies inside its own plugin directory.
- Use version pinning and checksums to deploy identical artifacts.
- Inspect classloading logs on `ClassNotFoundException`, `NoSuchMethodError`, or `LinkageError`.

### 7.3. Verifying loaded plugins

```bash
curl http://connect-1.internal:8083/connector-plugins
curl http://connect-2.internal:8083/connector-plugins
curl http://connect-3.internal:8083/connector-plugins
```

Compare outputs across all workers. A connector can be created successfully yet fail at launch when its tasks are assigned to a worker missing the plugin.

### 7.4. Plugin discovery and versions

Newer Kafka Connect versions may introduce extra discovery settings and plugin-scanning mechanisms. Do not use properties introduced in newer versions on older workers. Check documentation for your exact Kafka Connect runtime regarding scanning, allowlisting, and classloader behavior.

## 8. Securing worker connections to Kafka

Workers must authenticate and be authorized to access the Kafka cluster. Depending on environment, use TLS, SASL/SCRAM, SASL/PLAIN over TLS, SASL/GSSAPI, or an organization-supported mechanism.

### 8.1. TLS

Example worker client TLS configuration:

```properties
security.protocol=SSL
ssl.truststore.location=/etc/kafka/secrets/connect.truststore.jks
ssl.truststore.password=<injected-truststore-password>
ssl.keystore.location=/etc/kafka/secrets/connect.keystore.jks
ssl.keystore.password=<injected-keystore-password>
ssl.key.password=<injected-key-password>
```

Placeholder values in the example must be substituted with real secrets by the deployment system at worker startup; Kafka Connect does not arbitrarily interpolate environment variables inside properties files. `ConfigProvider` described later primarily resolves connector configurations; do not assume `ConfigProvider` placeholders inside worker properties are processed identically to connector configs in every version.

TLS encrypts transport and can authenticate brokers/clients via certificates. Verify trust chains, hostname verification, certificate expiration, and keystore/truststore read permissions for the worker user.

### 8.2. SASL/SCRAM

Example SASL/SCRAM configuration:

```properties
security.protocol=SASL_SSL
sasl.mechanism=SCRAM-SHA-512
sasl.jaas.config=org.apache.kafka.common.security.scram.ScramLoginModule required username="connect-worker" password="<injected-scram-password>";
```

Secret placeholders must be substituted with real credentials when generating worker properties; never commit passwords into files. Mechanism name and JAAS module must match broker configuration. With `SASL_SSL`, TLS protects credentials in transit. Avoid SASL/PLAIN over unencrypted connections.

### 8.3. ACLs for internal topics

Workers need access to internal topics and corresponding groups. At minimum, define permissions for:

- Reading/writing the config topic.
- Reading/writing the offset topic.
- Reading/writing the status topic.
- Joining the Connect worker group.
- Creating/reading/writing data topics depending on connectors and converters.
- Transactional IDs if workers/connectors use Kafka transactions.

Never grant `superuser` to workers just to bypass ACL errors. Use a dedicated principal for the Connect cluster and grant scoped permissions per topic/group/transactional ID. Exact ACL commands depend on the Kafka cluster's authorizer and security model.

### 8.4. Separating worker and connector permissions

Workers use Kafka clients to manage internal topics. Source/sink connectors also use producers/consumers to read or write data topics. Some connectors support separate client configurations or overrides; this capability depends on `connector.client.config.override.policy` and the connector implementation.

Do not allow connectors to arbitrarily override security properties without an explicit policy. If per-connector principals are required, configure controlled override allowlists and verify the connector plugin actually honors those client properties.

## 9. Securing Connect's REST API

The REST API allows creating, editing, restarting, and deleting connectors; thus, callers can alter data flows and credentials. Never leave management APIs open publicly or rely solely on changing the port.

### 9.1. Network isolation

- Allow only administrative networks and cluster workers to reach the REST listener.
- Use firewalls, security groups, or Kubernetes NetworkPolicies.
- Place the REST API behind a private load balancer/reverse proxy for centralized management.
- Never publish the REST port to the Internet without appropriate authentication and protection layers.
- Restrict access from CI/CD runners and bastion hosts.

### 9.2. HTTPS/TLS for the REST listener

Kafka Connect versions support configuring HTTP/HTTPS REST listeners via `listeners` and listener-scoped SSL settings. URI format illustration:

```properties
listeners=http://connect-1.internal:8083,https://connect-1.internal:8443
```

Configure HTTPS keystores/truststores per the naming conventions of your running Kafka Connect version. Listener-scoped SSL property names can differ from `ssl.*` used for Kafka broker connections; do not copy broker client configs verbatim to the REST server.

If an older Connect version lacks desired HTTPS listener support, place an internal TLS-terminating reverse proxy in front of the REST API and block direct access to the HTTP port. Verify worker-to-worker REST forwarding still works after changing listeners or advertised addresses.

### 9.3. Authentication and authorization

Never assume the Kafka Connect REST API has complete authentication/authorization simply because Kafka brokers use SASL. REST security must be deployed separately, for example:

- A REST extension compatible with your Connect version integrating authentication/authorization.
- A reverse proxy/API gateway enforcing identity authentication and endpoint authorization.
- Network policies limiting access sources, combined with TLS.
- Separating read-only status observation permissions from create/update/delete connector permissions if supported by the gateway.

Verify protections on worker-to-worker request forwarding as well; securing only an external load balancer while leaving worker REST ports open still creates an exposure.

### 9.4. Never treat CORS as a security mechanism

CORS is a browser policy for cross-origin requests, not an authentication or authorization mechanism for a REST API. Configuring CORS does not replace TLS, authentication, authorization, or network isolation.

## 10. Managing secrets with `ConfigProvider`

### 10.1. Why not write passwords directly in connector configs?

Connector configs may hold database passwords, cloud tokens, API keys, or SASL credentials. Writing them in plaintext in files, REST requests, logs, or config repositories risks leaking secrets across multiple channels.

Kafka Connect supports `ConfigProvider` to substitute placeholders with values from external configuration sources. Workers must enable the provider, and connector configs reference secrets using the matching syntax.

### 10.2. `FileConfigProvider`

Declare in worker config:

```properties
config.providers=file
config.providers.file.class=org.apache.kafka.common.config.provider.FileConfigProvider
config.providers.file.param.allowed.paths=/etc/kafka/secrets
```

File `/etc/kafka/secrets/db.properties`:

```properties
db.username=connect_reader
db.password=replace-with-secret-from-secret-manager
```

Connector config reference:

```json
{
  "connector.class": "com.example.DatabaseSinkConnector",
  "connection.url": "jdbc:postgresql://db.internal:5432/orders",
  "connection.user": "${file:/etc/kafka/secrets/db.properties:db.username}",
  "connection.password": "${file:/etc/kafka/secrets/db.properties:db.password}"
}
```

Placeholders are resolved by the worker when processing connector configs. Every worker that can run that connector must have access to the corresponding file/provider. If one worker lacks the file, tasks reassigned to that worker can fail when resolving secrets.

`allowed.paths` and provider parameter names depend on Kafka version. If using this setting, verify it is supported in your running runtime.

### 10.3. `EnvVarConfigProvider` and external providers

You can configure environment or organization-provided providers:

```properties
config.providers=env,file
config.providers.env.class=org.apache.kafka.common.config.provider.EnvVarConfigProvider
config.providers.file.class=org.apache.kafka.common.config.provider.FileConfigProvider
```

Environment variables are convenient for containers, though secrets in environment variables can be exposed through process inspection, crash dumps, or debugging tools depending on the platform. For sensitive secrets, consider tightly permissioned secret volumes or providers integrated with Vault/secret managers.

### 10.4. Secret rotation

When rotating passwords or certificates:

1. Update the secret in the secret source.
2. Ensure every worker can read the new version.
3. Determine whether the connector reloads secrets automatically or requires restart/reconfiguration.
4. Update connector config or restart tasks as required by the provider and plugin.
5. Verify new connections succeed.
6. Revoke old credentials after confirming no tasks still use them.

Do not assume `ConfigProvider` always refreshes secrets held in memory by a connector. Reload behavior depends on the provider, connector, and how the connector builds connection pools.

## 11. Updating connector plugins and worker versions

### 11.1. Runtime compatibility

Before upgrading, verify:

- Kafka Connect runtime and Kafka broker versions.
- Java runtime version.
- Connector plugin version.
- Dependencies such as JDBC drivers, cloud SDKs, or serializers.
- Converter and Schema Registry client versions.
- Whether config schemas or default behaviors changed.
- Whether source offset formats remain compatible with the new plugin version.

Connector upgrades can alter record serialization, source offset storage, retry handling, or task creation. Read release notes and test in staging with representative data/offsets.

### 11.2. Rolling worker upgrade

A common strategy:

1. Back up worker configs and connector configs securely.
2. Check internal topics, ISR, and worker health.
3. Upgrade one worker per Kafka's version upgrade instructions.
4. Wait for the worker to rejoin the cluster, checking task assignments and connector status.
5. Proceed one worker at a time.
6. Once all workers are upgraded, upgrade plugins or enable new configs in a separate planned step if needed.
7. Verify end-to-end source/destination data and offsets.

Do not assume every Kafka version supports arbitrary rolling upgrades between any two versions. For major/minor upgrades, follow the exact protocol/feature version order and compatibility windows specified in Kafka documentation.

### 11.3. Plugin rollback

Keep old plugin artifacts and matching connector configs. If the new plugin causes tasks to fail:

- Halt or roll back changes per runbook.
- Restore the old plugin uniformly across all workers.
- Restart workers to load the old plugin version.
- Verify source offsets and connector configs remain compatible.
- Inspect task status and destination data for duplicates or gaps.

Never delete the source offset topic to "clean up" after a rollback; doing so can force source connectors to re-read massive datasets or lose the ability to resume from their prior position.

## 12. Monitoring and health checks

Connect provides REST status and JMX metrics. Monitor workers, connectors, tasks, and data outcomes together.

### 12.1. REST status

```bash
curl http://connect-1.internal:8083/connectors
curl http://connect-1.internal:8083/connectors/orders-file-sink/status
```

Connector state can be `RUNNING`, `PAUSED`, `FAILED`, or another lifecycle state depending on version. Each task has its own status; a `RUNNING` connector does not mean every task is healthy.

### 12.2. JMX metrics

Useful metric groups include:

- Worker metrics: worker state, rebalances, connector/task counts, and requests.
- Connector metrics: records polled/written/read, errors, and processing durations.
- Task metrics: task state, batch size, poll/write rates, and task errors.
- Sink metrics: `sink-record-read-rate`, `sink-record-send-rate`, `sink-record-lag-max`, or version equivalents.
- Source metrics: `source-record-poll-rate`, `source-record-write-rate`, offset commits, and record errors.

Exact metric names vary by Kafka Connect version and plugin. Inspect actual JMX MBeans before building dashboards.

### 12.3. Recommended alerts

- Worker leaves group or cluster stays under-provisioned for too long.
- Connector/task in `FAILED` state.
- Repeated task restarts or rebalances.
- Sink lag steadily increasing or source polls stalled.
- Sudden spike in error rate or DLT.
- Internal topics missing ISR or coordinator errors.
- REST API unreachable or high latency.
- Abnormal disk, heap, GC pauses, CPU, or network.
- Mismatched plugin discovery across workers.

Do not rely on a simple health endpoint as the sole signal. Combine REST status, JMX, logs, lag, and output data checks.

## 13. Troubleshooting workers and connectors

| Symptom | Possible cause | What to check |
|---|---|---|
| Worker fails to join cluster | Wrong `group.id`, brokers, security, or internal topics | Worker logs, bootstrap, ACLs, and topic state |
| Two workers cannot see each other | REST advertised host/port or firewall | DNS, ports, and REST forwarding |
| Connector class not found | Missing plugin or wrong `plugin.path` | Query `/connector-plugins`, check plugin scan logs |
| Task fails on one worker | Inconsistent plugins/dependencies | Compare artifacts and versions across all nodes |
| Worker restarts cause continuous task churn | Crash loops, GC, network, or overly aggressive rollouts | Check process, heap, logs, and rolling policy |
| Connector config not updating as expected | `PUT` missing properties or validation error | `GET` config, validate config, inspect REST response |
| Secret placeholder fails to resolve | Provider undeclared, wrong alias/path/key, or missing file | Worker config and secret read permissions |
| TLS handshake failure | Bad trust chain, hostname, or certificate | SANs, truststore, expiry, and protocol |
| SASL authentication failure | Mechanism/JAAS/credential mismatch | Broker listener and resolved secrets |
| Unauthorized REST API access | Overly open listener or missing auth layer | Firewall, gateway, REST extension, and worker-to-worker access |
| Sink lag growing | Slow sink, small batches, external system throttling | Task metrics, destination latency, and task count |
| Source connector creates duplicates after restart | Uncommitted offsets or connector semantics | Source offsets, connector guarantees, and sink idempotency |
| Internal topic unavailable | Insufficient replication/ISR or ACLs | Leader, ISR, and Connect principal permissions |

When investigating, capture redacted connector configs, connector/task status, worker logs over the same window, internal topic health, and metrics. Never paste credentials or sensitive payloads into logs or tickets.

## 14. Sample production deployment workflow

1. **Prepare cluster:** choose distributed mode, Kafka cluster, dedicated `group.id`, and environment-specific internal topic names.
2. **Create internal topics:** single-partition config topic, offset/status partitions sized to load, proper replication/min ISR, and `compact` cleanup.
3. **Grant ACLs:** create worker principal, grant permissions on internal topics/group and required data topics.
4. **Prepare plugins:** bundle connectors with dependencies, pin versions, and deploy identically to every node.
5. **Configure workers:** bootstrap, group, internal topics, converters, plugin path, REST endpoints, TLS/SASL, and `ConfigProvider`.
6. **Start first worker:** verify logs, REST API, and internal topics.
7. **Join remaining workers:** verify worker membership and plugin lists on each node.
8. **Create connectors:** validate configs, submit `POST`/`PUT` via REST API, and inspect connector/task statuses.
9. **Test data:** verify source/sink records, key/value converters, offsets, and error handling.
10. **Enable monitoring:** REST status, JMX, lag, worker/task health, and alerts.
11. **Drill restarts:** stop one worker, verify tasks move to surviving workers and resume from proper progress.
12. **Document runbooks:** record procedures for deployment, secret rotation, plugin updates, rollback, and incident response.

## 15. Common mistakes and anti-patterns

| Anti-pattern | Consequence | Better practice |
|---|---|---|
| Using standalone for runtimes needing HA | Worker stop halts connectors | Use distributed mode with multiple workers |
| Each worker uses a different `group.id` | Creates separate independent Connect clusters | Share the same group ID within a cluster |
| Renaming internal topics while workers run | Loses ability to read old config/offset/status | Keep topic names stable and plan migrations |
| Deleting internal topics to reset connectors | Wipes cluster configs/offsets/status | Use REST API and controlled offset reset procedures |
| Installing plugins on only one worker | Tasks fail when moved across nodes | Synchronize plugins/dependencies across all workers |
| Swapping JARs in a running process | Classloaders keep old code or inconsistent state | Deploy artifacts and rolling-restart |
| Exposing REST API to the Internet without auth | Attackers can create/modify/delete connectors | Private network, TLS, and auth/authorization |
| Assuming Kafka SASL secures the REST API | REST may remain unauthenticated | Secure the REST layer separately |
| Putting plaintext passwords in connector configs | Secrets leak via REST/configs/logs | `ConfigProvider` and secret managers |
| Using identical REST advertised host on all workers | Workers fail to route to specific nodes | Configure distinct reachable advertised addresses |
| Restarting all workers at once | All tasks suffer downtime | Rolling restarts with step-by-step verification |
| Upgrading plugins without checking offset compatibility | Connectors may replay or skip data | Test upgrades/rollbacks with representative offsets |
| Adding workers without adding tasks | No throughput gain | Evaluate `tasks.max`, partitions, and connector limits |

## 16. Security and operational checklist

Before running Connect in production, confirm:

- Distributed mode is used for clusters requiring HA.
- `group.id` and internal topic names are consistent and isolated per environment.
- Config/offset/status topics have proper partitions, replication, cleanup policies, and ACLs.
- Workers run under a dedicated OS user with least-privilege filesystem access.
- Plugins and dependencies are version-pinned, checksummed, and identical across all workers.
- `plugin.path` contains no uncontrolled artifacts.
- Kafka connections use TLS/SASL per organizational policy.
- ACLs restrict access on internal topics, groups, and data topics.
- Connector client overrides are restricted by an appropriate policy.
- REST API is accessible only over private networks with TLS and authentication/authorization.
- REST worker-to-worker forwarding functions properly with security enabled.
- Plaintext secrets never appear in connector configs or logs.
- `ConfigProvider` is declared and secrets are accessible on every worker that can run tasks.
- Procedures exist for secret rotation and plugin upgrades.
- Rolling restarts are tested so all workers are never stopped unexpectedly at once.
- Monitoring covers connector/task status, worker health, lag, errors, and internal topic ISR.
- Runbooks exist for task failures, worker failures, plugin mismatches, TLS/SASL issues, and offset recovery.

## 17. Self-check questions

1. How does standalone mode differ from distributed mode in storing configs and offsets?
2. Why must workers in the same Connect cluster share the same `group.id`?
3. What types of state do the three internal topics of distributed Connect store?
4. Why does the config topic usually have only one partition and use compact cleanup policy?
5. What is the role of `plugin.path`, and why must plugins be uniform across all workers?
6. What kind of failures does `GET /connector-plugins` help detect?
7. What is the difference between updating worker config and connector config?
8. Why must `PUT /connectors/{name}/config` send the complete desired configuration?
9. How do rolling restarts reduce disruption?
10. Does securing worker-to-Kafka connections with SASL/TLS automatically protect the REST API?
11. Which layers should protect the REST API?
12. What risks does `ConfigProvider` solve when credentials are needed in connector configs?
13. Why can secret rotation require restarting or reconfiguring connectors?
14. When upgrading a plugin, how should you check compatibility with source offsets and dependencies?
15. Which metrics detect a healthy worker whose tasks are failing or whose sink is lagging?

## Conclusion

Distributed Kafka Connect uses multiple workers sharing configs, offsets, and statuses via internal topics to distribute tasks and recover when a worker stops. A production deployment requires uniform runtimes/plugins, proper REST advertised addresses, managing connectors via the REST API, and updating workers under a rolling plan. Security must cover worker-to-Kafka connections, ACLs for internal/data topics, the REST API, and connector secrets. Combining `ConfigProvider`, plugin versioning, monitoring, and runbooks keeps a Connect cluster upgradable, access-controlled, and predictably recoverable.

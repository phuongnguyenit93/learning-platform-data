# Versioned Configuration Management and Environment Drift Detection

## Objectives

A Kafka cluster has multiple configuration layers: broker, topic, security, quota, producer/consumer clients, Kafka Connect, and Kafka Streams. When dev, staging, and production are configured via scattered files or manual edits on individual brokers, the same application can easily behave differently across environments. Small discrepancies such as `min.insync.replicas`, retention, listeners, TLS, or fetch limits can cause write failures, loss of recoverability, higher latency, or hard-to-reproduce incidents.

Versioned configuration treats desired configuration as an artifact with change history, peer review, and controlled deployment. Configuration drift detection compares desired configuration against the actual configuration used by brokers/clients, distinguishing allowed differences from unexpected ones.

After this lesson, you will be able to:

- Classify broker, topic, client, security, and application configurations.
- Distinguish static config, dynamic broker config, and dynamic topic config.
- Design shared configuration structures and per-environment overlays.
- Manage configurations in Git with versioning, review, and rollback.
- Read actual configuration along with its applied source (config source/synonyms).
- Use `kafka-configs.sh` and AdminClient to inspect and modify configurations.
- Detect drift across brokers, topics, and client deployments.
- Build an allowlist for valid differences between dev/staging/prod.
- Roll out changes in stages, verify them, and restore safely.
- Avoid putting secrets into Git or logs when snapshotting configurations.

## 1. Why Versioned Configuration Is Needed

Kafka is a shared event streaming platform for many services and workloads. A single cluster can contain hundreds of topics, multiple brokers, multiple tenants, Connect workers, Streams applications, and client libraries with independent lifecycles. If configurations exist only in `server.properties`, historical CLI commands, or environment variables on individual machines, teams struggle to answer questions such as:

- Why does broker 1 have `num.network.threads=8` while broker 2 has 4?
- Who changed `retention.ms` on topic `orders.events` and when?
- Does staging have the same `min.insync.replicas` and `acks` as production?
- After a Kafka upgrade, which default configs changed?
- Does the running configuration match the reviewed configuration?
- If a change increases errors, how can we revert to the previous state?

Versioned configuration provides an auditable source of truth. Every change has a diff, a rationale, a reviewer, a target Kafka version, and a rollback path. Broker metadata and on-disk files remain the runtime state; Git stores the desired history and the reasoning behind changes.

### 1.1. Desired state and actual state

```mermaid
flowchart LR
    A[Git repository<br/>Desired configuration] --> B[Validate and review]
    B --> C[Deployment pipeline]
    C --> D[Kafka Admin API / controlled restart]
    D --> E[(Kafka cluster)]
    E --> F[Read effective configuration]
    F --> G[Drift comparison]
    G -->|No unexpected drift| H[Compliant]
    G -->|Unexpected difference| I[Alert / remediation PR]
    I --> B
```

- **Desired state:** approved configuration stored in the repository.
- **Actual state:** the configuration currently applied by brokers/topics, including default values, static config, and dynamic overrides.
- **Drift:** a non-allowlisted difference between desired and actual state.
- **Reconciliation:** the process of bringing actual state into alignment with desired state after verification and approval.

Do not automatically overwrite every detected drift immediately. A difference could be an emergency change made by an operator to restore service. The system should detect, classify, audit, and make a controlled reconciliation decision.

## 2. Configuration Layers in Kafka

Before organizing a repository, identify which layer a configuration belongs to and where it is enforced.

| Layer | Examples | Where applied |
|---|---|---|
| Broker static | `process.roles`, `node.id`, `listeners`, `log.dirs` | Broker/controller config file; usually requires restart |
| Broker dynamic | `num.network.threads`, `log.retention.ms` if dynamic update is supported | Cluster metadata/config, applied per broker or cluster-wide |
| Topic | `retention.ms`, `cleanup.policy`, `min.insync.replicas` | Per-topic config |
| Security | Listener protocol, SASL mechanism, truststore/keystore references, ACLs | Broker, client, and authorization layer |
| Producer client | `acks`, `enable.idempotence`, `batch.size`, `linger.ms` | Producer application |
| Consumer client | `group.id`, `max.poll.records`, `fetch.max.bytes` | Consumer application |
| Kafka Connect | Worker config, connector config, converters, SMTs | Connect worker/connector |
| Kafka Streams | `application.id`, `num.stream.threads`, state directory, standby replicas | Streams application |
| Quota | `producer_byte_rate`, `consumer_byte_rate`, `request_percentage` | User/client quota entity on the cluster |

Not all configurations belong in `server.properties`. For example, `max.poll.records` is a client config; changing it in the broker file does not change consumer behavior. Similarly, a topic's `retention.ms` can override the broker default without editing broker config.

### 2.1. Separating configuration by ownership

Every configuration needs an owner:

- Platform team manages brokers, listeners, storage, replication, and cluster defaults.
- Data/platform team or topic owners manage topic retention, cleanup policies, and partition-related policies per process.
- Application teams manage producer/consumer client properties, timeouts, and retries.
- Security team manages principals, ACLs, certificates, and secret lifecycles.
- Integration team manages Connect/Streams workers and connector/application configs.

Ownership clarifies who reviews changes and who is responsible when drift occurs. One repository can hold multiple layers, but not every team should edit every file without boundaries.

## 3. Static and Dynamic Broker Configuration

Broker configs can be supplied in a startup configuration file or changed dynamically via the Kafka Admin API. Dynamic update capability depends on each config key and Kafka version.

### 3.1. Static configuration

Static config is read when the broker starts. Editing the file does not automatically update a running broker; a restart following the proper procedure is required.

Examples of configs typically tied to identity, listeners, or storage:

```properties
process.roles=broker,controller
node.id=1
listeners=CONTROLLER://broker-1:9093,INTERNAL://broker-1:9092
controller.listener.names=CONTROLLER
log.dirs=/var/lib/kafka/data
```

This is a KRaft combined-role example; production deployments may separate brokers and controllers. `node.id`, `process.roles`, listener topology, and storage paths are not values to change arbitrarily on a running cluster. Incorrect changes can prevent a node from starting, joining the quorum, or finding log data.

### 3.2. Dynamic broker configuration

Some broker configs support updates while the cluster is running. Kafka classifies updatability per config: dynamic per-broker, dynamic cluster-wide, or read-only. Dynamic configs are stored in cluster metadata/config; brokers pick up changes without restarting for keys supporting that mechanism.

Example of setting `log.retention.ms` as a dynamic default broker config:

```bash
bin/kafka-configs.sh --bootstrap-server kafka-1:9092 \
  --alter --entity-type brokers --entity-default \
  --add-config log.retention.ms=604800000
```

Example of setting an override for broker ID `1`:

```bash
bin/kafka-configs.sh --bootstrap-server kafka-1:9092 \
  --alter --entity-type brokers --entity-name 1 \
  --add-config num.network.threads=8
```

Use these examples only with config keys that have the corresponding update mode in the running Kafka version. `num.network.threads` and `log.retention.ms` illustrate the management approach; check the broker config reference to confirm whether a specific key is dynamic in your target release.

### 3.3. Dynamic cluster default and per-broker override

You can set a shared value for brokers using `--entity-default`, then override it for an individual broker using `--entity-name <broker-id>`. Per-broker dynamic overrides are more specific than cluster-wide dynamic defaults.

Example:

```text
Dynamic broker default: num.network.threads = 8
Broker 1 override:      num.network.threads = 12
Broker 2:                uses dynamic default = 8
Broker 3:                uses dynamic default = 8
```

This is how configs are organized when brokers have different hardware or workloads. If broker 1 gets upgraded hardware and no longer needs an override, delete the override so the broker returns to the cluster default rather than keeping an old value indefinitely.

### 3.4. Value sources and precedence

Effective values can come from multiple sources. For broker configs, a dynamic per-broker override takes precedence over a dynamic cluster default; dynamic config takes precedence over static config; if there is no override, the broker uses the static value or Kafka default according to that config's rules.

Topic config overrides the broker default for that topic. Client properties passed by an application to the Kafka client are a separate layer and are not overridden by broker topic configs.

When investigating drift, do not compare values alone. Inspect the **source** of the value as well. Two brokers may share the same effective value while one comes from the default and the other has a manual override; they may diverge after an upgrade or default change.

## 4. Dynamic Topic Configuration

Topic config manages properties tied to a topic's log, such as retention, cleanup policy, compression type, or minimum ISR. Topic overrides take precedence over broker defaults when the config key is supported at topic scope.

Example of configuring a topic:

```bash
bin/kafka-configs.sh --bootstrap-server kafka-1:9092 \
  --alter --entity-type topics --entity-name orders.events \
  --add-config cleanup.policy=delete,retention.ms=1209600000,min.insync.replicas=2
```

The example above sets 14-day retention and `min.insync.replicas=2` for topic `orders.events`. Values must match the replication factor, producer `acks`, and business requirements. If a topic has RF=1, setting min ISR=2 causes `acks=all` producers to fail writes.

Delete an override so the topic reverts to the broker default:

```bash
bin/kafka-configs.sh --bootstrap-server kafka-1:9092 \
  --alter --entity-type topics --entity-name orders.events \
  --delete-config retention.ms
```

Do not delete a config just to use the default without knowing what the current default is. Defaults can vary by broker version or environment. Desired configuration should explicitly document which topics intentionally rely on defaults and which have overrides.

### 4.1. Configs that alter data behavior

Configs such as `cleanup.policy`, `retention.ms`, `retention.bytes`, `min.insync.replicas`, and `max.message.bytes` affect operations and data semantics. Changing them can delete data earlier, cause producers to fail when ISR drops, or prevent clients from sending large batches.

Set policies by topic type:

| Topic type | Policy to define |
|---|---|
| Event history | Time/size retention, replication, min ISR |
| Compacted entity state | `cleanup.policy=compact`, tombstone retention, and key semantics |
| Retry/DLT | Retention long enough for investigation and redrive |
| Internal changelog/repartition | Let Kafka Streams manage according to application semantics; do not apply arbitrary policies |

Do not apply a single topic template to all data types if retention, compaction, and recovery requirements differ.

## 5. KRaft and Cluster Configuration Management

Modern Kafka uses KRaft to manage metadata; dynamic broker/topic config changes are stored through the cluster's metadata mechanism. When administering a KRaft cluster, use the Admin API/CLI connecting via `--bootstrap-server`.

Do not edit metadata logs, snapshot files, or metadata directories directly to change config. Do not apply legacy ZooKeeper-based procedures to KRaft clusters. Changes involving `process.roles`, `node.id`, controller listeners, and quorum membership must follow KRaft operational procedures for the exact version.

### 5.1. Broker config and controller config

In a role-separated cluster:

- Broker nodes serve produce/fetch requests and store partition replicas.
- Controller nodes participate in the metadata quorum and manage cluster metadata.
- Some configs apply only to brokers, some only to controllers, and some to both.

The repository should reflect node roles to avoid applying broker-only configs to controllers or vice versa. If combined roles are used, explicitly mark nodes carrying both roles.

### 5.2. Quorum membership is a separate controlled change

Changing voter/controller membership is not an ordinary config drift operation. It affects quorum and cluster control. Use KRaft membership procedures supported by the target Kafka version; verify quorum health before and after, and never auto-reconcile membership solely from a file diff.

## 6. Designing a Configuration Repository

A maintainable structure separates shared baselines, environments, node-specific values, and secret references.

```text
kafka-config/
  README.md
  versions/
    kafka-4.2.yaml
  common/
    broker-baseline.yaml
    topic-templates.yaml
    client-baseline.yaml
  environments/
    dev/
      cluster.yaml
      brokers.yaml
      topics.yaml
      clients.yaml
    staging/
      cluster.yaml
      brokers.yaml
      topics.yaml
      clients.yaml
    production/
      cluster.yaml
      brokers.yaml
      topics.yaml
      clients.yaml
  nodes/
    production/
      broker-1.yaml
      broker-2.yaml
  schemas/
    config-policy.schema.json
  scripts/
    snapshot-configs.sh
    compare-configs.sh
```

This is an illustrative layout, not a mandatory Kafka structure. You may use Terraform, Ansible, Helm, Kubernetes manifests, or internal tooling; what matters is tracing every change back to a commit and environment.

### 6.1. Baseline and overlays

- `common/`: shared policies, such as target replication factor or baseline configs.
- `environments/dev`: values suitable for development environments.
- `environments/staging`: close to production for testing upgrades and changes.
- `environments/production`: approved production values.
- `nodes/`: genuine per-broker differences, such as `node.id`, hostnames, or storage mounts.
- `versions/`: Kafka version, client compatibility, and migration notes.

Avoid copying an entire config file from production to staging and editing a few lines. That creates multiple copies prone to drift. Use baselines and overlays with explicit merge rules; the pipeline should display the final merged result.

### 6.2. Example desired manifest

```yaml
apiVersion: platform.example/v1
cluster: kafka-production
kafkaVersion: "4.2.x"
environment: production

brokerDefaults:
  log.retention.ms: "604800000"
  num.network.threads: "8"

topics:
  orders.events:
    partitions: 24
    replicationFactor: 3
    configs:
      cleanup.policy: "delete"
      retention.ms: "1209600000"
      min.insync.replicas: "2"

  customers.state:
    partitions: 12
    replicationFactor: 3
    configs:
      cleanup.policy: "compact"
      min.insync.replicas: "2"

nodes:
  broker-1:
    nodeId: 1
    advertisedHost: "kafka-1.internal.example"
    logDirs:
      - "/data/kafka-1"
```

The manifest above is an illustrative internal schema. Kafka does not read this YAML file directly; the pipeline must validate and translate the respective sections into broker/topic configs, node startup configs, or topic provisioning. `partitions` and `replicationFactor` are topic metadata, not topic config keys in `kafka-configs.sh`.

### 6.3. Specifying config keys and data types explicitly

The Kafka Admin API represents config entries as string names and values. The repository should standardize value representations, units, and comments:

```yaml
retention.ms: "1209600000"       # 14 days, milliseconds
min.insync.replicas: "2"         # minimum replicas in ISR
cleanup.policy: "delete"
```

Do not let one place use `14d`, another `1209600000`, and another `14`. If internal tooling supports duration types, normalize them before rendering Kafka config strings.

## 7. Versioning and Review Workflow

Kafka does not natively provide Git-like history for all config changes. Dynamic config stores the current runtime state; a versioned repository stores desired history, rationale, and reviews.

A configuration change should include:

- Commit/PR ID.
- Target cluster and environment.
- Kafka broker/client version.
- Old and new config keys/values.
- Application source: static, dynamic per-broker, dynamic cluster default, or topic.
- Rationale and related SLO/risk.
- Expected impact on throughput, latency, durability, retention, and storage.
- Rollout, verification, and rollback plan.
- Owner/approver.

### 7.1. Example config change record

```yaml
changeId: KAFKA-OPS-142
cluster: kafka-production
environment: production
target:
  type: topic
  name: orders.events
change:
  retention.ms:
    from: "604800000"
    to: "1209600000"
reason: "Increase event retention to support 14-day replay"
risk: "Increases required log segment storage capacity"
rollout: "Apply dynamic topic config, verify effective value and disk forecast"
rollback:
  retention.ms: "604800000"
```

A change record is repository governance metadata, not a Kafka config. It aids auditing and restoring previous values if a change causes issues.

### 7.2. Pinning versions and managing upgrades

Explicitly record Kafka broker versions and client library versions. A config key may:

- Not exist in older versions.
- Gain a new default in newer versions.
- Be renamed or deprecated.
- Change update mode from static to dynamic or vice versa.
- Have different range/validation rules.

Do not copy configs from `latest` documentation into an older cluster without checking versions. Every Kafka upgrade requires a config migration review: deprecated keys, changed defaults, removed configs, listener/security changes, and internal topic behavior.

## 8. Detecting Configuration Drift

Drift detection compares desired state against actual state read from the cluster and nodes. A good system does not just diff key/value strings; it understands entities, config sources, versions, secrets, and allowed differences.

### 8.1. Types of drift

| Drift type | Example | Severity |
|---|---|---|
| Missing config | Desired has `min.insync.replicas=2`, actual lacks override and effective default is 1 | High if durability policy requires 2 |
| Value drift | Desired retention 14 days, actual 7 days | High because it affects replay/retention |
| Source drift | Value matches, but actual comes from a manual override instead of baseline | Medium; may diverge after upgrade |
| Node drift | Broker 2 has thread count differing from baseline outside allowlist | Depends on workload/host |
| Version drift | Staging runs Kafka 4.2, production runs 4.1 unexpectedly | High |
| Client drift | A service deploys with `acks=1` instead of `acks=all` | High for durability |
| Secret reference drift | Production uses an old certificate/secret version | High depending on security policy |
| Expected environment difference | Dev retention 1 day, production 14 days per policy | Not drift if declared |

### 8.2. Comparing effective value and config source

When fetching broker configs, ask the broker to return synonyms so you can see value sources. Depending on the resource/version, the Admin API provides `ConfigEntry.source()`, `isDefault()`, `isSensitive()`, and a list of synonyms.

A drift report should record:

| Entity | Key | Desired | Actual effective | Actual source | Result |
|---|---|---:|---:|---|---|
| broker 1 | `num.network.threads` | 8 | 8 | DYNAMIC_BROKER_CONFIG | Source drift if policy requires baseline |
| broker 2 | `num.network.threads` | 8 | 4 | STATIC_BROKER_CONFIG | Value drift |
| topic `orders.events` | `retention.ms` | 1209600000 | 604800000 | DYNAMIC_TOPIC_CONFIG | Value drift |

Exact `ConfigSource` names depend on the API version; the report should preserve the returned source enum and never infer the source merely from a key appearing in a file.

### 8.3. Normalizing before diffing

Before comparing:

1. Normalize entity names and broker IDs.
2. Normalize numeric/duration values to the same unit.
3. Normalize list configs per the key's semantics—do not sort if order is significant.
4. Strip timestamps, generated IDs, or metadata not belonging to desired config.
5. Mask sensitive values; compare secret references/versions rather than plaintext secrets.
6. Apply allowlists for node-specific and environment-specific differences.
7. Retain config source and Kafka version in the snapshot.

Do not treat `null`, empty strings, default values, and explicit overrides as always equivalent. For some configs, deleting an override returns the broker to the default; if the default changes after an upgrade, the effective value changes too.

### 8.4. Allowlists for valid differences

Dev, staging, and production do not need every value to be identical. Valid examples:

- Different broker counts and node IDs.
- Different hostnames, advertised listeners, and storage paths.
- Shorter dev retention to save storage.
- Separate production TLS certificates/secret references.
- Lower quotas or throughput in staging to match capacity.

These differences must be declared in overlays or an owned allowlist. Do not use broad wildcards such as "ignore all differences in production"; allowlists should specify entity, key, environment, and reason.

## 9. Snapshotting Configurations via CLI

### 9.1. Reading broker dynamic configs

```bash
bin/kafka-configs.sh --bootstrap-server kafka-1:9092 \
  --describe --entity-type brokers --entity-name 1
```

Read cluster-wide broker defaults:

```bash
bin/kafka-configs.sh --bootstrap-server kafka-1:9092 \
  --describe --entity-type brokers --entity-default
```

To view additional configs/defaults/synonyms if supported by the Kafka CLI version:

```bash
bin/kafka-configs.sh --bootstrap-server kafka-1:9092 \
  --describe --entity-type brokers --entity-name 1 --all
```

### 9.2. Reading topic config

```bash
bin/kafka-configs.sh --bootstrap-server kafka-1:9092 \
  --describe --entity-type topics --entity-name orders.events --all
```

`--describe` does not always display every config layer identically across versions; verify `--all` and the output of your CLI distribution. You can use `kafka-topics.sh --describe --topic ...` to inspect partition/replica assignments, but topic configs must be read through the appropriate config API/CLI.

### 9.3. Snapshotting topic metadata

```bash
bin/kafka-topics.sh --bootstrap-server kafka-1:9092 \
  --describe --topic orders.events
```

This command records partition count, leader, replicas, and ISR. It is topology metadata and does not replace a topic config snapshot.

Store snapshots by run ID and UTC timestamp, for example:

```text
snapshots/
  production/
    2026-11-20T120000Z/
      brokers.json
      broker-defaults.json
      topics.json
      topic-configs.json
      manifest.json
```

Do not store passwords, private keys, or plaintext secrets in snapshots. If CLI output redacts sensitive fields, preserve `sensitive=true` and reference the secret version in your secret manager.

## 10. Inspecting Configurations with AdminClient

AdminClient lets automation read broker/topic configs and inspect config sources/synonyms. Example of reading broker config:

```java
Properties props = new Properties();
props.put(AdminClientConfig.BOOTSTRAP_SERVERS_CONFIG,
        "kafka-1:9092,kafka-2:9092");

try (Admin admin = Admin.create(props)) {
    ConfigResource broker = new ConfigResource(
            ConfigResource.Type.BROKER, "1");

    DescribeConfigsOptions options = new DescribeConfigsOptions()
            .includeSynonyms(true);

    Config config = admin.describeConfigs(List.of(broker), options)
            .all().get().get(broker);

    for (ConfigEntry entry : config.entries()) {
        String value = entry.isSensitive() ? "<redacted>" : entry.value();
        System.out.printf("%s=%s source=%s default=%s%n",
                entry.name(), value, entry.source(), entry.isDefault());
    }
}
```

The example requires imports from `org.apache.kafka.clients.admin` and `org.apache.kafka.common.config`. Use `ConfigResource.Type.BROKER` with the actual broker ID; to read topic config, use `ConfigResource.Type.TOPIC` and the topic name. Brokers may redact sensitive values; do not attempt to log plaintext for comparison.

### 10.1. Changing configs with incrementalAlterConfigs

AdminClient provides `incrementalAlterConfigs()` to modify individual config entries without replacing the entire config set like a full alter operation.

```java
ConfigResource topic = new ConfigResource(
        ConfigResource.Type.TOPIC, "orders.events");

ConfigEntry retention = new ConfigEntry("retention.ms", "1209600000");
AlterConfigOp setRetention = new AlterConfigOp(
        retention, AlterConfigOp.OpType.SET);

Map<ConfigResource, Collection<AlterConfigOp>> changes = Map.of(
        topic, List.of(setRetention));

admin.incrementalAlterConfigs(changes).all().get();
```

To delete an override and revert to the inherited value, use `AlterConfigOp.OpType.DELETE` for that config key. Use `APPEND`/`SUBTRACT` only for list configs supporting those semantics. Check the Admin API for your exact client/broker version before deploying automation.

Do not take a config snapshot and resend the entire set as a replace operation without understanding the semantics; it can accidentally delete dynamic overrides absent from the snapshot. For targeted changes, incremental operations are usually easier to control.

## 11. Managing Client, Connect, and Streams Configs

The broker Admin API cannot report all client values passed by applications when initializing producers/consumers. Drift detection therefore needs multiple sources:

- Git/application deployment manifests for client configs.
- Controlled runtime metrics/logging to verify `client.id`, group ID, and version.
- Connect REST API for connector configs/status (remembering to mask secrets and config provider references).
- Kafka Streams application deployment configs and metrics.
- Secret manager/certificate inventory for secret references and versions.

### 11.1. Producer/consumer clients

Example versioned producer config:

```yaml
producer:
  acks: "all"
  enable.idempotence: "true"
  compression.type: "lz4"
  linger.ms: "5"
  batch.size: "65536"
```

Example consumer:

```yaml
consumer:
  enable.auto.commit: "false"
  isolation.level: "read_committed"
  max.poll.records: "200"
  max.poll.interval.ms: "300000"
```

These are policy examples for specific workloads, not universal baselines for all applications. Each application needs a profile matched to ordering, retry, durability, latency, and downstream processing.

### 11.2. Kafka Connect

Connect worker config and connector config have separate lifecycles. Workers have bootstrap servers, config/storage/offset/status topics, converters, and plugin paths; connectors have connector class, tasks, topic mappings, SMTs, and credentials/references.

Manage connector configs via the Connect REST API or deployment automation; snapshot connector configs and statuses while redacting secrets. If using ConfigProvider, version the references and provider configuration, never committing secret values.

### 11.3. Kafka Streams

Configs such as `application.id`, `num.stream.threads`, `num.standby.replicas`, `state.dir`, and processing guarantees belong to the Streams application. `application.id` also determines internal topic names and consumer group IDs; changing it can create new application state and is not a harmless parameter tweak.

Include topology/store schema compatibility and migration plans in reviews when modifying stateful Streams applications.

## 12. Secrets and Sensitive Configurations

Versioned configuration does not mean storing every value in Git. Values such as SASL passwords, keystore passwords, private keys, OAuth client secrets, and database credentials must be managed in a secret manager or appropriate secret provider mechanism.

The repository should contain references only:

```yaml
security:
  protocol: SASL_SSL
  sasl.mechanism: SCRAM-SHA-512
  sasl.jaas.config: "${SECRET_REF:kafka/tenant-a/sasl-jaas}"
  ssl.truststore.location: "/etc/kafka/secrets/client.truststore.jks"
  ssl.truststore.password: "${SECRET_REF:kafka/client/truststore-password}"
```

`${SECRET_REF:...}` is only an illustrative placeholder. Replace it with the secret injection/provider mechanism supported by the actual runtime; Kafka clients do not resolve this placeholder natively without a resolution step.

Some Kafka Connect deployments support ConfigProviders to resolve secret references inside connector configs. Provider configuration and plugins must be present on all workers using them. For brokers/client apps, use secret injection mechanisms suited to the deployment environment. Do not assume Connect's ConfigProvider automatically applies to every Kafka component.

### 12.1. Secret protection rules

- Never commit plaintext secrets or private keys to Git.
- Never print full configs containing sensitive values into logs/CI artifacts.
- Restrict read access to snapshots and deployment credentials.
- Use secret references and version IDs to check for drift.
- Rotate secrets using a rollback-capable procedure while monitoring connections.
- Redact `sasl.jaas.config`, passwords, tokens, and keystore/truststore credentials in reports.
- Separate read-config permissions from alter-config permissions if the platform supports it.

## 13. CI/CD for Kafka Configuration

A configuration management pipeline should include the following stages:

```mermaid
flowchart TD
    A[Config change PR] --> B[Schema and syntax validation]
    B --> C[Kafka version compatibility check]
    C --> D[Render environment overlays]
    D --> E[Desired vs actual diff]
    E --> F[Review risk and approve]
    F --> G[Apply in staging]
    G --> H[Read back and verify]
    H --> I[Production canary / rolling rollout]
    I --> J[Monitor SLO and cluster health]
    J --> K{Healthy?}
    K -- Yes --> L[Record deployed commit]
    K -- No --> M[Rollback / stop rollout]
```

### 13.1. Pre-apply validation

The pipeline should check:

- YAML/JSON syntax and internal schema.
- Whether config keys exist in the target Kafka version.
- Broker config update mode: read-only, per-broker, or cluster-wide.
- Whether values have valid types, ranges, and units.
- Cross-field constraints, e.g., `min.insync.replicas` not exceeding planned replication factor.
- Compatibility across `message.max.bytes`, topic `max.message.bytes`, and consumer fetch limits.
- Whether listener/security configs have complete trust/credential references.
- Whether topic cleanup policies and retention align with the data lifecycle.
- That desired state contains no plaintext secrets.
- That differences outside the allowlist are reviewed.

### 13.2. Applying by risk level

| Change type | Suggested rollout approach |
|---|---|
| Dynamic topic config | Apply to a pilot topic, read back, then expand |
| Dynamic per-broker config | Apply per broker/canary if key supports it; observe metrics before continuing |
| Dynamic cluster-wide config | Verify cluster-wide impact, apply during an appropriate window, and monitor all brokers |
| Static broker config | Schedule restart/rolling restart; verify ISR, quorum, and capacity between nodes |
| KRaft role/quorum/listener topology | Dedicated change procedure, thorough review, and cluster recovery plan |
| Client config | Deploy a canary application instance and compare before/after metrics |

Do not restart all brokers at once just to sync a static config. Rolling restarts must keep enough replicas/ISR and a healthy controller quorum.

### 13.3. Post-apply verification

After the pipeline applies a change:

1. Read back the config via Admin API/CLI.
2. Verify effective value and config source.
3. Verify all relevant brokers have received the config.
4. Check topic config and partition metadata if topic-level changes were made.
5. Monitor request latency, ISR, under-replicated partitions, produce/fetch errors, and consumer lag.
6. Save an actual-state snapshot alongside the deployed commit ID.

A CLI command returning exit code 0 is not enough to conclude all brokers have converged and workloads are unaffected. You must read back and monitor metrics after changes.

## 14. Rollback and Audit

Rollback must restore both the value and the desired config source. If a dynamic override was changed, you can set the previous value or delete the override to revert to the default. If a static config was changed, restore the previous file/version and execute a rolling restart per procedure.

### 14.1. Rolling back dynamic topic config

If topic retention was changed from 7 to 14 days and needs to revert to 7 days:

```bash
bin/kafka-configs.sh --bootstrap-server kafka-1:9092 \
  --alter --entity-type topics --entity-name orders.events \
  --add-config retention.ms=604800000
```

If the topic previously had no override and inherited the broker default, use `--delete-config retention.ms` to restore inheritance rather than setting an explicit value. Choose the rollback method based on the desired state prior to the change.

### 14.2. Rollback does not always reverse data effects

Reducing retention after old data has been deleted does not restore that data. Increasing retention after log segments have been deleted does not bring data back either. Changing `cleanup.policy`, replication, or topic partition counts can have hard-to-reverse effects.

Therefore, reviews should classify changes as:

- **Reversible config:** changing the value back restores behavior, though not necessarily side effects that already occurred.
- **Data lifecycle config:** retention/compaction can delete data; rollback only prevents further effects.
- **Topology/identity config:** node ID, listener, quorum, and partition count may require migration or maintenance.

### 14.3. Audit log

Record:

- Who or which automation executed the change.
- Timestamp and cluster/environment.
- Config entity and key.
- Before/after values (redacted if sensitive).
- Commit/PR ID and rationale.
- Apply/readback results.
- Related metrics or incidents.
- Rollback ID if applicable.

## 15. Example: Detecting Drift Between Staging and Production

Suppose desired policy requires both environments to have `min.insync.replicas=2` for topic `orders.events`, while retention is allowed to differ:

| Config | Staging desired | Production desired | Allowlist |
|---|---:|---:|---|
| `min.insync.replicas` | 2 | 2 | No; must match |
| `retention.ms` | 259200000 (3 days) | 1209600000 (14 days) | Yes; per environment |
| `cleanup.policy` | delete | delete | No; must match |
| `replication.factor` | 3 | 3 | No; must match |
| Broker hostname | staging DNS | production DNS | Yes; per node inventory |

Actual state:

| Environment | Config | Desired | Actual | Result |
|---|---|---:|---:|---|
| Staging | min ISR | 2 | 2 | PASS |
| Production | min ISR | 2 | 1 | DRIFT |
| Staging | retention | 259200000 | 259200000 | PASS |
| Production | retention | 1209600000 | 1209600000 | PASS |

The pipeline should not alert on the retention difference because it is declared. However, production `min.insync.replicas=1` is drift that requires investigation because it weakens durability policy.

Remediation workflow:

1. Verify the topic's current RF and ISR.
2. Verify the actual config source (topic override or broker default).
3. Check whether an approved incident/temporary override exists.
4. If no valid exception exists, create a change to reconcile back to 2.
5. Apply and read back.
6. Monitor producer errors, ISR, and under-replicated partitions.
7. Audit and record the outcome.

## 16. Troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| Config file differs from actual broker | Dynamic config modified via CLI after the last commit | Snapshot via Admin API, open reconciliation PR or record emergency change |
| Config unchanged after editing `server.properties` | Key is a dynamic config being overridden or broker not restarted | Check config source; determine update mode; restart if static |
| Broker does not pick up dynamic config | Key does not support dynamic updates, wrong entity, or missing permissions | Check broker config reference, entity ID, and ACLs |
| One broker differs from the rest | Per-broker override or static file drift | Describe each broker and compare sources/synonyms |
| Topic config differs from broker default | Topic has its own override | Describe topic config and decide whether to keep/delete override |
| Staging/prod diff is too large | Copied entire files, missing baseline/overlay, or version mismatch | Standardize common configs and explicit allowlists |
| Pipeline reports drift despite identical values | Different config source, data type, or unit | Normalize values and decide whether to track source drift |
| Secrets appear in CI logs | Snapshot/describe did not redact sensitive fields | Redact before logs/artifacts; rotate if secret was exposed |
| Config applied successfully but latency rises | Valid value unsuitable for workload | Monitor metrics, roll back, or tune via benchmark |
| Rolling restart reduces ISR | Restarted too quickly or cluster lacks capacity | Pause rollout, wait for ISR recovery, and check replica placement |
| KRaft node fails to start after config change | Invalid node ID, role, listener, or quorum config | Use saved config backup and restore node per KRaft runbook |
| Config key missing after upgrade/downgrade | Version incompatibility or deprecated key | Check version-specific config reference and migration guide |

## 17. Hands-On: Snapshotting and Comparing Environment Configurations

The lab uses two dev/staging clusters or two simulated profiles. The goal is to store desired state, collect actual configs, introduce intentional drift, and reconcile.

### 17.1. Create desired configuration

1. Create a manifest for the broker baseline and topic `orders.events`.
2. Declare the Kafka version, environment, and node inventory.
3. Declare allowed dev/staging retention differences.
4. Commit the manifest to Git with a change ID.
5. Review configs impacting durability, retention, or listeners.

### 17.2. Snapshot actual state

Run `kafka-configs.sh --describe` for broker defaults, individual brokers, and topics. Save topic partition/replica metadata separately. Record snapshot timestamp, Kafka version, cluster ID, and redacted secret references.

### 17.3. Introduce intentional drift

In the lab, change `retention.ms` on a staging topic or `min.insync.replicas` on a test topic using the CLI. Do not use production topics. Re-run the snapshot and compare with the desired manifest.

Verify the detector classifies:

- Different retention between dev/staging with allowlist: expected difference.
- `min.insync.replicas` differing from desired: unexpected drift.
- Changed config source with identical effective value: source drift if policy requires tracking it.

### 17.4. Reconcile and verify

1. Verify the drift is not an active emergency exception.
2. Create a change record/PR to bring actual back to desired.
3. Apply dynamic topic config via Admin API/CLI.
4. Read back config and source.
5. Run a final snapshot comparison.
6. Record audit, commit ID, and results.

Do not run auto-remediation scripts cluster-wide in the first lab. Start with report-only mode before enabling approval-gated apply.

## 18. Production Checklist

- [ ] Every config layer has a clear owner and source of truth.
- [ ] Kafka broker/client versions are pinned and reviewed during upgrades.
- [ ] Static/dynamic broker configs are classified by update mode.
- [ ] Topic configs are versioned by data type and retention requirements.
- [ ] Common baselines and environment overlays have explicit merge rules.
- [ ] Node-specific values are declared separately with justification.
- [ ] Secrets are referenced only; no plaintext stored in Git/logs.
- [ ] CI validates syntax, schemas, version compatibility, and cross-field constraints.
- [ ] Actual-state snapshots include broker/topic entities and config sources.
- [ ] Drift detector normalizes values, versions, units, and sensitive fields.
- [ ] Allowlists specify environment/entity/key and owner.
- [ ] Dynamic changes include canary, readback, and monitoring.
- [ ] Static changes have a rolling restart plan and ISR/quorum guardrails.
- [ ] Rollbacks distinguish config reverts from irreversible data side effects.
- [ ] Audits record commit, actor, before/after, apply result, and rollback.
- [ ] Automation runs report-only initially before enabling auto-reconcile.
- [ ] KRaft quorum membership and node identity use dedicated change procedures.

## 19. Self-Check Questions

1. Why should Kafka configurations be managed as versioned code?
2. How do desired state and actual state differ?
3. Where do broker static configs differ from dynamic configs?
4. What is the precedence relationship between dynamic per-broker overrides and dynamic cluster defaults?
5. How do topic configs override broker defaults?
6. Why is it important to read config sources/synonyms rather than just values?
7. How does `kafka-configs.sh --alter` differ from editing `server.properties`?
8. Why must you not directly edit the KRaft metadata log to change configs?
9. How do baselines and environment overlays reduce drift?
10. Which differences across dev/staging/prod belong in an allowlist?
11. Why must AdminClient snapshots redact sensitive configs?
12. What advantage does `incrementalAlterConfigs()` have over replacing all configs?
13. Which cross-field constraints should CI validate?
14. Why is a successful apply command insufficient proof that the cluster has converged?
15. For which types of configs can a rollback not undo data side effects?

## References

- [Apache Kafka — Broker Configs](https://kafka.apache.org/documentation/#brokerconfigs): broker properties and update modes.
- [Apache Kafka — Topic Configs](https://kafka.apache.org/documentation/#topicconfigs): retention, compaction, and replication-related topic settings.
- [Apache Kafka — `kafka-configs.sh`](https://kafka.apache.org/documentation/#basic_ops_modify_topic_config): managing dynamic broker/topic configs.
- [Apache Kafka — Admin API](https://kafka.apache.org/documentation/#adminapi): `describeConfigs`, `incrementalAlterConfigs`, and config resources.
- [Apache Kafka — KRaft](https://kafka.apache.org/documentation/#kraft): metadata quorum and KRaft cluster administration.
- [Apache Kafka — Security Overview](https://kafka.apache.org/documentation/#security_overview): authentication, authorization, and credential protection.

> Versioned configuration stores desired state and review history; drift detection compares it against actual configuration along with its applied source. Effective management requires distinguishing static/dynamic, baseline/overlay, secret references, and valid environment differences, then deploying with canary rollouts, readback, monitoring, and rollback.

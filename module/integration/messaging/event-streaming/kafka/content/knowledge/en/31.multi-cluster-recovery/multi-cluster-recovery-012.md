# Recovering Applications, Schemas, Connectors, and Secrets Outside Topic Data

Recovering Kafka after a multi-cluster outage is not just moving topic data to a standby cluster. An application may connect to brokers yet still fail to process events if compatible schemas, connector configs, plugins, credentials, certificates, ACLs, or deployment configurations are missing. These assets belong to the control plane and runtime of the event streaming system; they must be backed up, versioned, and restored in the right order.

This lesson focuses on assets outside topic records: application code and runtime configuration, Schema Registry, Kafka Connect, Kafka Streams, security identities, secrets, and failover/failback procedures. Topic data still requires protection via separate replication or backups, but topic copies alone cannot substitute for the full operational configuration.

## 1. Why Is Recovering Topics Alone Insufficient?

A typical pipeline involves multiple interdependent components:

~~~mermaid
flowchart LR
    SRC["Database / Service"] --> CONN["Kafka Connect"]
    CONN --> TOPIC["Kafka topics"]
    TOPIC --> STREAM["Kafka Streams"]
    STREAM --> OUT["Output topics"]
    OUT --> APP["Spring consumer"]
    APP --> DB["Database / API"]
    SCHEMA["Schema Registry"] -.-> CONN
    SCHEMA -.-> STREAM
    SCHEMA -.-> APP
    SECRETS["Secret manager / PKI"] -.-> CONN
    SECRETS -.-> STREAM
    SECRETS -.-> APP
    ACL["ACL / Identity"] -.-> TOPIC
    DEPLOY["Artifact / deployment config"] -.-> CONN
    DEPLOY -.-> STREAM
    DEPLOY -.-> APP
~~~

Topics may already be replicated to the DR cluster, yet:

- New consumers fail to resolve schema IDs or required subjects/versions.
- Source connectors do not know the last offset read from the database.
- Sink connectors run with the wrong consumer group and replay data from the wrong point.
- Kafka Streams lacks application artifacts, configurations, or suitable state stores.
- Clients fail authentication due to missing SCRAM credentials, certificates, or secrets.
- Principals authenticate yet get denied because ACLs on the target cluster were not created.
- Connector plugins or converters are absent on new workers.
- Applications point to the wrong bootstrap servers, Schema Registry URLs, or secret paths.

Therefore, the DR plan must separately describe how to protect and recover each asset type.

## 2. Building an Inventory of Assets to Recover

Create an inventory per pipeline and assign accountable owners:

| Asset | What to Store | How to Restore |
|---|---|---|
| Application artifact | JAR/container image, version, digest, SBOM | Pull exact immutable artifact from registry |
| Application config | Bootstrap servers, group IDs, topic names, feature flags, timeouts | GitOps/config repository |
| Schema Registry | Subjects, versions, schema text, references, compatibility configs | Export/import via API or appropriate tooling |
| Connect worker | Worker properties, `group.id`, internal topic names, plugin list | Provision workers from versioned IaC/images |
| Connector | Connector config, task settings, converters, SMTs, source/sink settings | Restore configs via Connect REST API or GitOps |
| Connector offsets | Source positions or sink consumer offsets | Version- and connector-compatible APIs/tooling |
| Kafka Streams | Artifact, `application.id`, topology config, SerDes, state policy | Redeploy and restore/rebuild state |
| Security | ACLs, principals, SCRAM credentials, certificates, trust chains | Recreate from identity/PKI/secret systems |
| Secrets | Passwords, tokens, keys, database credentials | Secret manager with versions and rotation policies |
| Operations | DNS, endpoints, alerts, dashboards, runbooks | IaC and monitoring-as-code |

The inventory must also record compatible versions, dependencies, backup locations, RPO/RTO, last restore test date, and owners. A backed-up config file without knowing which connector version it targets can still leave a system unrecoverable.

### Classifying Backup Data

- **Declarative configuration**: can live in Git as YAML/JSON/Properties without plaintext secrets.
- **Immutable artifacts**: JARs, container images, plugin bundles, and SBOMs stored by version/digest.
- **Stateful metadata**: schema versions, connector offsets, consumer offsets, ACLs, and identities needing dedicated export/restore procedures.
- **Secret material**: stored in secret managers/PKI with auditing, versioning, access controls, and rotation workflows.
- **Ephemeral runtime state**: task assignments, process IDs, local caches, or local state that can be recreated; byte-for-byte backups are not always needed.

## 3. Defining RPO and RTO per Component

RPO (Recovery Point Objective) is the acceptable loss of data or state measured in time. RTO (Recovery Time Objective) is the target duration to restore service.

Do not assign one blanket RPO/RTO across the whole cluster. Example:

| Component | RPO to Consider | RTO to Consider |
|---|---|---|
| Application artifact | Published release build | Redeployment duration |
| Application config | Latest approved config commit | Rendering and rollout duration |
| Schema Registry | Published schema versions and compatibility configs | Import and client verification duration |
| Connector config | Last applied connector configuration | Connector/task recreation duration |
| Connector offsets | Latest source position/consumer position | Time to determine and resume at the exact position |
| ACLs/identities | Provisioned principals and permissions | Recreation and verification duration |
| Secrets/certificates | Valid secret versions | Issuance/rotation and deployment duration |
| Streams state | Replayable or restorable changelogs/offsets | State restoration/rebuild duration |

For example, an application may deploy in 5 minutes while a CDC connector takes 30 minutes to safely determine source offsets. Total pipeline RTO is then not 5 minutes. The slowest component or sequential dependency usually dictates actual RTO.

## 4. Managing Application Artifacts and Runtime Configuration

### Store Immutable Artifacts

For Java/Spring Kafka, store JARs or container images by release ID and digest:

- Never overwrite mutable tags like `latest` as the sole source for DR.
- Store checksums or image digests to verify the exact binary.
- Keep SBOMs, dependency locks/versions, and build metadata.
- Keep compatible JDK, Spring Boot, Spring Kafka, and Kafka client versions.
- Store plugins/serializers/converters used by the application.

Deployment manifest example:

~~~yaml
application:
  name: orders-consumer
  image: registry.example.com/orders-consumer@sha256:REPLACE_WITH_DIGEST
  replicas: 3
  config:
    bootstrapServers: kafka-dr.example.net:9093
    schemaRegistryUrl: https://schema-dr.example.net
    consumerGroup: orders-reporting
    inputTopic: orders.events
~~~

These values are illustrative. Credentials and private keys must not be placed inside manifests or repositories. During failover, swap endpoints to DR environment configs while keeping the exact tested artifact version.

### Separate Environment Configs

An application should separate:

- Shared configs: serializers, retry policies, timeouts, and business behavior.
- Environment configs: bootstrap servers, topic aliases, Schema Registry endpoints, group IDs.
- Secret references: secret names or paths in a secret manager.

Spring Boot example:

~~~yaml
spring:
  kafka:
    bootstrap-servers: ${KAFKA_BOOTSTRAP_SERVERS}
    consumer:
      group-id: ${KAFKA_CONSUMER_GROUP}
      auto-offset-reset: none
    properties:
      schema.registry.url: ${SCHEMA_REGISTRY_URL}

app:
  environment: ${APP_ENVIRONMENT}
  credentials:
    secret-reference: ${KAFKA_CLIENT_SECRET_REF}
~~~

`auto-offset-reset: none` causes the application to error if no valid committed offset exists. This can be appropriate when preventing accidental reads from earliest/latest, provided the runbook has an explicit offset-handling step. When using `earliest` or `latest`, understand the consequences when a group lacks offsets on the DR cluster.

### Consumer Group Offsets and Offset Translation

Consumer group committed offsets live in each Kafka cluster's internal `__consumer_offsets` topic. They do not automatically appear in DR simply because business topics were replicated. Never copy raw `__consumer_offsets` as a business topic or assume numeric offsets match between two clusters.

If using MirrorMaker 2, design and test checkpoint/offset-sync flows. Checkpoints hold mappings between source cluster offsets and corresponding target cluster offsets; syncing group offsets to target depends on configuration and version. During failover, use verified offset translation/checkpoints or a controlled offset reset procedure. When checkpoints are absent, deliberately choose replay from `earliest`, `latest`, or a persisted business position.

Before opening consumers in DR:

- Record group IDs, topics/partitions, and committed offsets on primary.
- Determine whether target offsets are translated from checkpoints or need replay.
- Check whether DR topics/partitions share matching mappings and how far they caught up.
- Use idempotency/deduplication in consumers or downstream if replay can create duplicates.
- Run a canary and reconcile business sequences before opening full traffic.

### Backing Up Deployment Configurations

Store alongside each release:

- Deployment manifests/Helm values/Kustomize overlays.
- ConfigMaps or non-sensitive configs.
- Resource requests/limits, autoscaling, and health probes.
- Service accounts, network policies, and DNS.
- Rollout/rollback commands.
- Schema, connector, and plugin versions compatible with the binary.

Do not rely only on backing up files sitting on hosts. Git/IaC must be the reproducible source of configurations, while runtime environments are audited to detect drift.

## 5. Backing Up and Restoring Schema Registry

Schema Registry stores schemas by subject/version and enforces compatibility. Producers/consumers use serializers to register, look up, or resolve schemas. When switching clusters, schemas must be restored before deploying dependent producers/consumers.

### What Must Be Backed Up

- List of subjects.
- All still-needed schema versions.
- Schema types: AVRO, JSON, or PROTOBUF.
- Schema references and inter-subject dependencies.
- Global and per-subject compatibility modes.
- Registry mode or read-only states if used.
- Per-application subject naming strategy rules.
- Authentication/TLS configurations and endpoints.

Do not export only the latest version. Older consumers may still need prior schema versions to read records still within retention.

### Exporting via Schema Registry API

Example listing subjects:

~~~bash
curl --fail --silent --show-error \
  --user "$SCHEMA_REGISTRY_USER:$SCHEMA_REGISTRY_PASSWORD" \
  "$SCHEMA_REGISTRY_URL/subjects"
~~~

Fetching versions of a subject:

~~~bash
curl --fail --silent --show-error \
  --user "$SCHEMA_REGISTRY_USER:$SCHEMA_REGISTRY_PASSWORD" \
  "$SCHEMA_REGISTRY_URL/subjects/orders-value/versions"
~~~

Fetching schema and metadata for a version:

~~~bash
curl --fail --silent --show-error \
  --user "$SCHEMA_REGISTRY_USER:$SCHEMA_REGISTRY_PASSWORD" \
  "$SCHEMA_REGISTRY_URL/subjects/orders-value/versions/3"
~~~

Store exported results in access-controlled artifact storage. Never leave usernames/passwords in shell history or CI logs; retrieve credentials from a secret manager in real pipelines.

Fetching compatibility configs:

~~~bash
curl --fail --silent --show-error \
  --user "$SCHEMA_REGISTRY_USER:$SCHEMA_REGISTRY_PASSWORD" \
  "$SCHEMA_REGISTRY_URL/config"

curl --fail --silent --show-error \
  --user "$SCHEMA_REGISTRY_USER:$SCHEMA_REGISTRY_PASSWORD" \
  "$SCHEMA_REGISTRY_URL/config/orders-value"
~~~

API endpoints and response fields may vary by Schema Registry product/version. Check your deployed registry's documentation and store both global configs and subject-level overrides.

### Importing Schemas into DR Registry

Register schema versions using the appropriate registry endpoint:

~~~bash
curl --fail --silent --show-error \
  --user "$SCHEMA_REGISTRY_USER:$SCHEMA_REGISTRY_PASSWORD" \
  -H "Content-Type: application/vnd.schemaregistry.v1+json" \
  -X POST \
  "$SCHEMA_REGISTRY_URL/subjects/orders-value/versions" \
  --data-binary @orders-value-v3.json
~~~

Example payload file:

~~~json
{
  "schemaType": "AVRO",
  "schema": "{\"type\":\"record\",\"name\":\"Order\",\"namespace\":\"com.example\",\"fields\":[{\"name\":\"orderId\",\"type\":\"string\"}]}",
  "references": []
}
~~~

Schemas with references must import dependencies first, followed by dependent schemas. Check compatibility configs prior to registration; if the DR registry already holds differing subjects/versions, registration may be rejected or assign diverging version sequences.

### Schema IDs Are Not Automatically Identical Across Registries

Schema Registry normally assigns IDs per registry/cluster. Exporting and re-registering schemas into a new registry does not guarantee preserved schema IDs. Avro/Protobuf/JSON Schema records can embed schema IDs in wire format; DR consumers must resolve those exact IDs.

Therefore, for DR choose one clear strategy:

1. Use the Schema Registry product's replication/backup mechanism that preserves schema IDs across clusters.
2. Use an import mode or export/import tooling supporting ID preservation per your deployed version's docs.
3. If IDs cannot be preserved, transform/republish data with new schema IDs using a tested workflow; never copy raw topic bytes expecting consumers to resolve them.

Never assume two independent registries assign identical IDs even for identical schema text. During failover drills, take a real record from a replicated topic, resolve its schema ID against the DR registry, and run end-to-end consumer decoding.

## 6. Backing Up and Restoring Kafka Connect

Kafka Connect distributed mode persists connector configurations and state inside internal topics. Worker processes can be recreated, but configs, offsets, and plugins must be ready.

### What Needs Backing Up

| Component | Content |
|---|---|
| Worker config | `bootstrap.servers`, `group.id`, internal topic names, converters, REST settings, security |
| Connector config | Connector class, topics, source/sink settings, transforms, error handling, secret references |
| Plugin inventory | Plugin names/versions, JARs, converters, SMTs, and dependencies |
| Internal topics | Config, offset, and status topics; replication/compaction configs |
| Connector offsets | Source positions or sink offsets if exact resumption is required |
| REST/network | Worker REST endpoints, authentication, TLS, and network policies |

Workers within the same Connect cluster must share the same `group.id` and internal topic names. Accidentally starting DR workers with production's group/config topics while production stays active causes both worker sets to contend over connector coordination. Fence or stop old workers per plan during failover.

### Backing Up Connector Configurations via REST API

List connectors:

~~~bash
curl --fail --silent --show-error \
  "$CONNECT_URL/connectors"
~~~

Retrieve a connector's config:

~~~bash
curl --fail --silent --show-error \
  "$CONNECT_URL/connectors/orders-source/config"
~~~

Check status to verify tasks/workers:

~~~bash
curl --fail --silent --show-error \
  "$CONNECT_URL/connectors/orders-source/status"
~~~

Store config JSON in a versioned repository or artifact storage after stripping plaintext secrets. Prefer secret references over actual passwords.

### Worker Internal Topics

Topics are typically configured via:

~~~properties
group.id=connect-prod
config.storage.topic=connect-configs
offset.storage.topic=connect-offsets
status.storage.topic=connect-status
config.storage.replication.factor=3
offset.storage.replication.factor=3
status.storage.replication.factor=3
~~~

In distributed mode, the config topic normally requires a single partition and internal topics require an appropriate cleanup policy (typically `compact`). Create/provision them per your Kafka Connect version's docs and confirm replication factors suit the cluster's broker count.

When restoring the same Connect cluster on the same Kafka cluster, keep matching internal topics and group identities so workers preserve state. When recovering onto a different Kafka cluster, do not merely change `bootstrap.servers` to empty internal topics; decide explicitly how to restore configs/offsets and check connector semantics.

### Restoring Connector Configs

Once workers are ready, create connectors via the REST API:

~~~bash
curl --fail --silent --show-error \
  -H "Content-Type: application/json" \
  -X POST \
  "$CONNECT_URL/connectors" \
  --data-binary @orders-source.json
~~~

Connector JSON file:

~~~json
{
  "name": "orders-source",
  "config": {
    "connector.class": "com.example.OrdersSourceConnector",
    "tasks.max": "4",
    "topic.prefix": "orders",
    "connection.url": "jdbc:postgresql://db-dr.example.net:5432/orders",
    "connection.user": "orders_cdc",
    "connection.password": "${file:/opt/connect-secrets/orders.properties:password}"
  }
}
~~~

Example using `FileConfigProvider`; workers must declare the provider and have file read permissions:

~~~properties
config.providers=file
config.providers.file.class=org.apache.kafka.common.config.provider.FileConfigProvider
config.providers.file.param.allowed.paths=/opt/connect-secrets
~~~

Secret files must be provisioned separately with restricted ownership/modes and kept out of Git or images. For other secret managers, use organization-approved `ConfigProvider`s/plugins. Masking and config visibility via REST depend on providers/connectors; always treat the REST API and logs as surfaces capable of leaking sensitive data.

### Connector Offsets and Duplicate/Missing Risks

Source connectors typically store source offsets such as database log sequence numbers, binlog positions, WAL LSNs, or API cursors. Sink connectors typically use Kafka consumer offsets. Restoring a connector with wrong offsets:

- Too old offsets replay events, creating downstream duplicates.
- Too new offsets skip events.
- Source databases that purged old logs may no longer allow resuming at backed-up offsets.
- Sinks may re-read topics from the start if a new group ID lacks committed offsets.

In Kafka Connect versions with the Connector Offsets REST API (Kafka 3.5+), you can inspect `GET /connectors/{name}/offsets`; altering/resetting offsets via the API requires the connector to be in an appropriate state, typically stopped beforehand. Exact endpoints and payloads depend on version; verify against the REST API documentation of your running release.

On versions supporting this API, standard operations include `GET` to read offsets, `PATCH` to alter offsets, and `DELETE` to reset connector offsets. Run `PATCH`/`DELETE` while the connector is stopped, supply payloads matching the plugin's exact format, and back up old offsets before modifying. Never extrapolate source offsets from one connector to another even when reading the same database; each plugin may define distinct partition/offset schemas.

Do not manually edit `connect-offsets` by producing raw records. Use supported REST APIs or official connector/plugin tools. Before changing offsets, record current offsets, source retention windows, and duplicate/idempotency handling plans.

### Plugins and Converters Must Match

Connector configs may be valid JSON while workers still fail to start tasks due to missing JARs or differing plugin versions. Back up:

- Plugin artifacts and checksums.
- Kafka Connect runtime version.
- Converter/Serde and schema registry client versions.
- SMTs and dependencies.
- Java runtime version.
- Connector-specific configs and licenses if any.

Restore plugins onto all workers before creating connectors. Check `GET /connector-plugins` on workers/clusters and confirm versions before starting.

## 7. Recovering Kafka Streams Applications and State

Kafka Streams is a Java application running topologies on Kafka. During DR, you must restore binaries, configurations, schemas/SerDes, security, and state strategies.

### What Needs to Be Stored

- Application artifacts and digests.
- `application.id`.
- Topology/version and source/sink topic names.
- SerDes, schema registry endpoints, and subject naming strategies.
- Processing guarantees and transactional configurations.
- State store definitions and retention/window/grace settings.
- `num.stream.threads`, instance resources, and `state.dir`.
- Security principals, secret references, and ACLs.
- Internal repartition/changelog topic configurations.

### Local State and Changelogs

Local state stores can usually be recreated from changelog topics or by replaying input topics. Local RocksDB directories are not the sole backup of state. If local state is deleted, Kafka Streams can restore from changelogs; if changelogs are absent, it must rebuild from sufficiently long input history or original data sources.

On the DR cluster:

- Determine how far input topics have been replicated.
- Determine whether changelog/repartition topics were replicated and match the topology.
- Verify whether consumer offsets/checkpoints are synced or need reset/replay.
- Ensure source topics hold enough history to rebuild state if not restoring changelogs.
- Factor state restoration time into RTO.

Do not assume replicating business topics alone suffices to immediately recover every stateful topology. If internal topics are not replicated, you must accept rebuilding state from input topics and measure actual duration.

### `application.id` and Concurrent Execution

`application.id` defines the consumer group and internal topic namespace of Kafka Streams within one cluster. During failover, ensure only one active deployment controls the same logical workload on the same cluster. Two instances sharing `application.id` in the same cluster normally form members of one application group and share tasks; that differs from running on two independent clusters.

If running active-active across two clusters, use explicitly designed application IDs and output strategies. Avoid two applications writing to the same downstream logical stream without deduplication, conflict resolution, or ownership rules.

Using the same application ID on a separate DR cluster still forms an independent namespace on that cluster; however, it does not automatically prove offset/changelog mappings are compatible. Verify topologies, internal topic names, partition counts, and offset translation semantics before restoring.

### Exactly-Once and Transactional IDs

Exactly-once processing depends on Kafka transactions, producer identities, input offsets, and output records. When switching clusters:

- Provision ACLs for topics, groups, internal topics, and transactional IDs.
- Use matching processing guarantees and client versions.
- Do not reuse a transactional ID from a producer still running on the old cluster in ways causing unintended fencing.
- Verify outputs show no duplicates/missing records in failover tests.

Exactly-once inside one Kafka cluster does not create end-to-end exactly-once across two clusters or between Kafka and databases. Downstream side effects still need idempotency, deduplication, or dedicated transaction boundaries.

## 8. Recovering Principals, ACLs, Credentials, and Certificates

Security state is easily forgotten because it does not reside inside business topics.

### ACLs

Export current ACLs for auditing:

~~~bash
bin/kafka-acls.sh --bootstrap-server kafka-prod.example.net:9093 \
  --command-config admin-client.properties \
  --list
~~~

Do not save terminal output alone. Store ACLs as Infrastructure as Code or versioned provisioning scripts with owners and resource scopes. When standing up DR clusters, review principals, topics/groups/transactional IDs, and resource patterns before applying.

Kafka ACLs are cluster metadata. Replicating topic data does not automatically create ACLs on the target cluster. Recreate ACLs using controlled admin accounts, then test both permitted actions and actions that must be denied.

### SCRAM Credentials

Having principal `User:orders-producer` and an ACL for it does not mean the SCRAM password exists on the DR cluster. SCRAM credentials live in cluster metadata and must be created/provisioned via identity management workflows.

Example CLI syntax to create SCRAM credentials on the target cluster:

~~~bash
bin/kafka-configs.sh --bootstrap-server kafka-dr.example.net:9093 \
  --command-config admin-client.properties \
  --alter \
  --entity-type users \
  --entity-name orders-producer \
  --add-config 'SCRAM-SHA-512=[iterations=8192,password=INJECT_FROM_SECRET_MANAGER]'
~~~

This illustrates syntax; never paste real passwords into shell history, process lists, or CI logs. Use secret injection and your environment's credential management workflow. Once provisioned, update client secret references and verify authentication.

### TLS and PKI

Back up or retain the ability to reissue:

- Required CA chains and truststores.
- Certificates for brokers, clients, and the Connect REST API.
- Private keys protected inside HSMs/secret stores or PKI mechanisms.
- Subjects/SANs, expirations, key usages, and principal mapping rules.
- Rotation/revocation workflows and certificate serial lists.

Do not copy production private keys to DR if PKI policies mandate separate identities. Issue certificates for DR hostnames/listeners, verify SANs and trust chains, and deploy via secret stores/PKI.

### ACLs Do Not Replace Authentication

When clients report errors, distinguish:

| Error | What to Check |
|---|---|
| Authentication failed | Password/token, SASL mechanism, certificate, truststore |
| `TOPIC_AUTHORIZATION_FAILED` | Principal and ACL on topic |
| `GROUP_AUTHORIZATION_FAILED` | ACL on consumer group |
| `TRANSACTIONAL_ID_AUTHORIZATION_FAILED` | ACL on transactional ID |
| SSL handshake failure | SAN, CA chain, hostname verification, protocol/cipher |

Never grant superuser privileges to applications just to bypass errors during DR. Create exact credentials and ACLs following least privilege.

## 9. Secret Management and Rotation

Secrets include database passwords, SASL credentials, OAuth tokens, private keys, cloud credentials, API keys, and connector passwords.

Rules:

- Never commit plaintext secrets to Git, connector JSON, Helm values, or images.
- Back up secrets via a secret manager with versioning, auditing, and access policies.
- Store secret references in config repositories.
- Establish procedures granting secret access to DR automation and on-call engineers.
- Determine which secrets are replicated versus reissued in DR.
- Rotate credentials after failover if compromise is suspected or per policy.
- Verify token issuers, audiences, expirations, and network routes in DR.
- Ensure system clocks are synchronized so token/certificate validation works.

A DR workflow can restore secrets only if access to the secret manager itself is preserved. Backing up secrets does not mean every operator should have read access; maintain audited break-glass access.

## 10. Dependency-Ordered Recovery Sequence

Suggested order for a new DR cluster:

1. Confirm DR Kafka cluster, listeners, DNS, network, and metadata quorum are healthy.
2. Provision identity/secret manager access, CAs, and certificates for DR.
3. Create principals, SCRAM/OAuth identities, and ACLs.
4. Restore Schema Registry, subjects, versions, references, and compatibility configs.
5. Provision Connect worker internal topics, worker configs, and plugins.
6. Restore connector configs and source/sink offsets per the chosen strategy.
7. Deploy Kafka Streams artifacts, application configs, and state restoration/rebuilds.
8. Deploy Spring producers/consumers with DR endpoints and secrets.
9. Run smoke tests for schema encode/decode, produce/consume, and Connect sources/sinks.
10. Open traffic workload by workload while monitoring duplicates, lag, latency, and ISR.

Order may vary if an application has no Schema Registry or Connect dependencies. However, never start schema-dependent producers/consumers before schemas are ready; never start connectors before plugins, credentials, ACLs, and offset policies are verified.

~~~mermaid
flowchart TD
    A["DR cluster and network ready"] --> B["Secrets, PKI, principals, and ACLs"]
    B --> C["Schema Registry and compatibility"]
    C --> D["Connect workers, plugins, and internal topics"]
    D --> E["Connector configs and offsets"]
    C --> F["Streams / Spring application artifacts"]
    E --> G["Pipeline smoke tests"]
    F --> G
    G --> H["Open traffic per workload"]
    H --> I["Monitor lag, duplicates, latency, and errors"]
~~~

## 11. Failover Runbook

### Before declaring failover

- Determine outage scope: Kafka cluster, AZ, Schema Registry, Connect, or secret provider.
- Select target cluster and confirm topic replication/checkpoint status.
- Confirm primary is fenced or no longer writing to shared downstream systems.
- Check actual RPO: latest offsets/schemas/configs/connector positions.
- Notify owners of source systems, consumers, and downstream databases per incident workflow.

Fencing is vital. If primary remains alive accepting writes while DR is opened, both sites can generate conflicting events for the same business key. One-way replication does not resolve active-active conflicts.

### Executing failover

1. Place primary in a state accepting no new traffic or fence workloads as planned.
2. Confirm topic replication/checkpoints reached an acceptable recovery point.
3. Restore identities, ACLs, certificates, and secrets on DR.
4. Import schemas and verify schema ID/subject resolution.
5. Start Connect workers, restore connector configs, and verify offsets.
6. Start Streams applications and wait for state restore/rebuild.
7. Deploy Spring applications pointing to DR endpoints.
8. Run smoke tests using canary records carrying correlation IDs.
9. Open traffic in small batches, watching error rates, lag, duplicates, and downstream consistency.
10. Transfer ownership/incident state to DR and record the failover timestamp.

### End-to-end verification

- Producers serialize using the right schemas.
- Consumers deserialize records from replicated topics.
- Source connectors resume at verified source positions.
- Sink connectors write accurately downstream without out-of-policy replays.
- Streams state stores restore completely and topologies process accurately.
- ACLs allow only intended operations.
- Secrets do not appear in logs/config responses.
- p95/p99 latency and lag meet SLOs.

## 12. Failback to Primary

Failback is not simply pointing bootstrap servers back to the old cluster. While DR was active, primary may have grown stale on topic data, schemas, connector offsets, secrets, and application configs.

Procedure:

1. Choose the failback window and designate DR as the current source of data/ownership.
2. Sync or reconcile topic data from DR back to primary per replication strategy.
3. Update Schema Registry on primary, including versions, references, compatibility, and schema ID strategy.
4. Recreate/verify ACLs, principals, SCRAM credentials, and certificates.
5. Update Connect workers/plugins/configs and source/sink offsets.
6. Ensure Streams changelogs/inputs/offsets can restore or rebuild on primary.
7. Deploy matching application artifacts/configs and test with canary traffic.
8. Fence DR writers at cutover to prevent split-brain.
9. Shift traffic incrementally, confirming no duplicates/missing events outside agreed RPO.
10. Keep DR ready as standby and refresh backup/restore points.

Never delete connector offsets or reset consumer groups just to "start clean" without defining replay semantics. Resetting can produce duplicates or skip data.

## 13. Periodic Recovery Testing

A backup is trustworthy only once tested with restores. Each drill should record:

| Test | PASS Criterion |
|---|---|
| Restore application artifact | Pulls exact digest, starts cleanly |
| Restore config | No missing endpoints, topics, groups, or feature flags |
| Restore schema | DR consumers resolve schemas of replicated records |
| Restore Connect | Plugins load, connector configs validate, tasks `RUNNING` |
| Restore connector offsets | Sources/sinks resume at chosen point; duplicates within policy |
| Restore Streams | State restore/rebuild finishes within RTO |
| Restore ACLs/identities | Clients log in and hold exact intended permissions |
| Restore secrets/certificates | Secrets resolve; TLS/SASL handshakes succeed |
| End-to-end pipeline | Canaries traverse source, topic, processing, and sink |
| Failback | Cutover causes no split-brain or wrong offsets |

Also rehearse scenarios where Schema Registry is lost, Connect workers fail, the secret manager is unreachable, and certificates expire. Those failures can halt pipelines even when brokers and topics are healthy.

## 14. Common Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Replicating only topic data | Missing schemas, ACLs, connectors, or secrets | Inventory the entire control plane |
| Exporting only latest schema | Old records fail to decode | Back up all versions needed within retention |
| Assuming identical schema IDs | Consumers fail to resolve wire-format IDs | Use registry replication/ID-preserving import or tested migration |
| Restoring connector config while forgetting plugins | Tasks fail to start | Pin plugin versions and check plugin inventory |
| Restoring Connect with empty offsets | Sources/sinks replay or skip data | Define offset policies and use supported APIs |
| Copying raw internal topics arbitrarily | Inconsistent Connect/Streams state | Use supported backup/restore workflows |
| Storing passwords in Git | Credential leakage | Secret managers and references |
| Restoring ACLs while forgetting SCRAM credentials | Authentication fails | Provision identities and ACLs as distinct steps |
| Allowing primary and DR to write concurrently | Split-brain, duplicates, or conflicts | Explicit fencing and ownership |
| Failing back without updating schemas/configs | Applications fail after cutback | Sync both data plane and control plane |
| Never testing restores | Corrupted backups or missing dependencies | Scheduled DR drills measuring RTO/RPO |

## 15. Operations Checklist

### Before an incident

- [ ] Inventory exists for applications, schemas, connectors, plugins, ACLs, identities, and secrets.
- [ ] Artifacts are pinned by version/digest and pullable from DR.
- [ ] Configs are versioned without plaintext secrets.
- [ ] Schema Registry is exported/replicated with a schema ID strategy.
- [ ] Connect workers/internal topics/connector configs have backups.
- [ ] Connector offset strategies are documented per plugin.
- [ ] ACLs and credentials can be recreated on another cluster.
- [ ] Certificates/CAs and secret manager have DR access.
- [ ] Failover/failback rehearsed with RTO/RPO measured.

### During failover

- [ ] Primary fenced or ownership clearly transferred.
- [ ] DR cluster, topic replication, and schema resolution meet criteria.
- [ ] Principals, ACLs, secrets, and certificates work.
- [ ] Connect plugins, configs, and offsets are accurate.
- [ ] Streams state restore/rebuild completed.
- [ ] Applications point to right DR endpoints.
- [ ] Canaries and downstream consistency PASS.

### After failover/failback

- [ ] Actual RPO/RTO and any deviations documented.
- [ ] Source of truth, owners, and incident timeline updated.
- [ ] Secrets rotated if needed.
- [ ] Primary/DR resynchronized and backups refreshed.
- [ ] Temporary break-glass permissions closed.
- [ ] Runbooks and next drill schedule updated.

## 16. Self-Check Exercises

1. Why is replicating topic data insufficient to recover a Kafka pipeline?
2. What Schema Registry information must be backed up besides schema text?
3. Why can schema IDs differ between two independent registries?
4. What role do Kafka Connect worker internal topics play?
5. Why should `connect-offsets` not be edited directly with a regular producer?
6. How do source connector offsets differ from sink connector consumer offsets?
7. How can Kafka Streams recover local state stores?
8. How do ACLs differ from SCRAM credentials?
9. How should secret managers and PKI be incorporated into a DR plan?
10. Why must primary be fenced before opening traffic on DR?
11. Which control-plane assets must failback synchronize?
12. How do you prove a backup truly meets RPO/RTO?

## Conclusion

Recovering applications, schemas, connectors, and secrets is a mandatory part of Kafka DR. Artifacts must be immutable and redeployable; configs must be versioned; Schema Registry must preserve required subjects/versions/references and compatibility; Connect needs worker configs, plugins, connector configs, and offset strategies; Streams needs artifacts, application identities, and state restore/rebuild plans; security requires principals, ACLs, credentials, certificates, and secrets.

Manage these assets as an interdependent system rather than scattered backup files. Restore in dependency order, fence primary before failover, verify schemas/offsets/identities, and run an end-to-end canary. Only a DR drill measuring RPO/RTO and testing failback proves the system can operate when the primary cluster goes down.

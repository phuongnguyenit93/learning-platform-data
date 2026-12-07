# Kafka Console and Relationships Across Topics, Brokers, Schemas, and Services

A lagging topic does not automatically mean the broker is broken. A consumer might fail to decode a new schema, one partition might carry skewed load, or a downstream service might slow down processing. Conversely, broker or replication instability can impact multiple services simultaneously even when application code has not changed.

This lesson in the **Data Flow** chapter uses Datadog Kafka Console to connect Kafka health with producers/consumers, schemas, and application telemetry. The focus is on reading relationships and choosing investigation paths. Clusters, topics, offsets, schemas, and figures below are constructed examples; no actions are performed on a real Kafka cluster.

## 1. What Perspective Does Kafka Console Provide in Datadog?

Kafka Console is part of Data Streams Monitoring, bringing together cluster, broker, topic, and partition views alongside producer/consumer linkage, configurations, and schemas when collected appropriately. It helps you start from Kafka resources and navigate to impacted services. [Datadog: Kafka Console](https://docs.datadoghq.com/data_streams/kafka/).

Distinguish three parts:

| Part | Primary question | What to verify |
| --- | --- | --- |
| Cluster/topic/broker health | How are Kafka resources operating? | Checks/integrations, permissions, and required data |
| Service flows and schemas | Who produces/reads, and what data is involved? | Instrumentation, registry, or metadata sources |
| Permission-gated actions | Can messages be read or topics managed? | Explicit setup and permissions, never inferred from view access |

This lesson builds on the observation features. A UI displaying action buttons does not mean viewers are authorized to modify clusters or must enable those features to investigate metrics.

## 2. Relationship Model to Keep in Mind

```mermaid
flowchart LR
    P[Producer service] --> T[Topic]
    T --> C[Consumer service via consumer group]
    T --> PT[Partitions]
    PT --> B[Replicas across brokers]
    P --> S[Serializer and schema]
    C --> D[Deserializer and processing contract]
    S --- R[Schema Registry if used]
    D --- R
```

A topic is a logical stream name. A partition is the log/distribution unit; partition replicas reside on brokers. Producers and consumers are programs/services interacting through clients. Schemas describe data structure per format and companion ecosystem—not a broker storing "topic business logic" internally.

One service can use many topics; one topic can have multiple producers and multiple consumer groups. One schema can relate to multiple topics depending on naming strategies and contracts. Verify these relationships rather than assuming one-to-one mapping from similar names.

Kafka stores and transports records as bytes exchanged by clients. How applications serialize/deserialize and enforce schemas must be inspected separately; never assume Kafka brokers automatically validate every message against business schemas. [Apache Kafka: Introduction](https://kafka.apache.org/41/getting-started/introduction/).

## 3. Topics Differ from Partitions and Replicas

Suppose topic `orders.created` has six partitions and replication factor three. In this model, there are six logical partition logs and eighteen replicas distributed across brokers—not eighteen independent partitions for consumer groups.

Hypothetical placement subset:

| Partition | Leader at observation time | Brokers holding replicas |
| --- | --- | --- |
| 0 | broker-1 | broker-1, broker-2, broker-3 |
| 1 | broker-2 | broker-2, broker-3, broker-1 |
| 2 | broker-3 | broker-3, broker-1, broker-2 |

Leaders can shift over time and topology changes. A topic does not "belong permanently" to a single broker. One broker can hold leaders or replicas for many partitions across many topics.

Ordering is tied to partitions and how producers send records, with no automatic global ordering across all records in a multi-partition topic. Keys/partitioners and partition count changes affect data distribution that applications rely upon.

When reading topic health, drill down to partitions to see whether an average hides a skewed shard. One hot partition can cap throughput even when aggregate broker CPU looks low.

## 4. Broker Health Differs from Consumer Health

Brokers reflect storage, read, replication, and request handling at the Kafka layer. Consumers additionally involve polling, deserialization, business logic, downstream calls, commits, and retry policies.

Sources to separate:

- Broker/topic/partition metrics for replication, requests, throughput, and corresponding resources.
- Consumer group offsets/lag to track progress per source definition.
- DSM/APM/logs to link with services and message processing.
- Registry/schema metadata to read data contracts if configured.

Datadog's Kafka Broker integration collects JMX metrics matching your deployment; the Kafka Consumer integration collects offsets and computes lag. Managed Kafka may use a different integration/provider path. Never assume one check replaces all other sources. [Datadog: Kafka Broker](https://docs.datadoghq.com/integrations/kafka/), [Kafka Consumer](https://docs.datadoghq.com/integrations/kafka-consumer/).

Healthy brokers do not prove handlers are succeeding. High consumer lag also does not prove brokers lack resources. Always identify which layer holds the evidence before proposing to scale brokers, partitions, or consumers.

## 5. Consumer Groups Are Not Identical to Services

In the standard consumer group model used in this lesson, group members divide subscribed partitions to process; the group maintains offset state per partition. A service is an application/ownership identity in observability.

One service may run many replicas in the same group. One application may use multiple groups or multiple clients. Two services using different groups can both read the full topic for two independent purposes. Kafka also has additional consumption models/features by version; do not apply traditional group rules to newer APIs without checking.

Example:

```text
orders.created
  -> group billing-v1    -> billing-worker replicas
  -> group analytics-v2  -> analytics-worker replicas
```

`billing` lag does not describe `analytics` progress. If both groups read the same topic and only one hits a schema error, topic-wide averages can obscure the actual blast radius.

Record `service`, group, cluster, topic, and partition in investigation logs. Never rename services after temporary groups just to force metrics together; maintain stable mappings grounded in actual config and collected data.

## 6. Read Offsets and Lag with Exact Units

One way to picture lag is the gap between the latest position of the log and the consumer group position observed by the metric source. However, check precisely whether the integration uses log-end/high-watermark, committed offset, or another position, along with sample timing.

Simple-model example where offsets use compatible next-position semantics:

```text
Partition 0: end position 12000, committed position 11800
Offset gap: 200
```

That does not automatically mean "200 failed business transactions." Offsets interact with commit policies, transactions, filtering, and log properties. A consumer might commit before work outside Kafka finishes, or commit only in batches after many items.

Separate offset lag from time lag. Estimating time lag requires understanding the metric's underlying mechanism rather than dividing any offset gap by an instantaneous rate and calling it exact wait time. Cross-check trends, worst partition/group, and data freshness targets.

Kafka designs log storage, offsets, and consumers independently under system constraints; rely on engine/client and integration definitions when inferring processing outcomes. [Apache Kafka: Design](https://kafka.apache.org/41/design/design/).

## 7. Replication Health: Under-Replicated Differs from Offline

An under-replicated partition indicates the in-sync replica set is below expected state per the measurement source. It signals the need to investigate durability/fault tolerance and replication causes—not that all reads/writes on that partition stopped.

Offline/unavailable partitions are a different situation requiring inspection of leadership and serving capability. Specific metrics and trigger conditions must be read per version/integration. Do not collapse both states into a single "broker down" label.

When anomalies appear, identify which partitions, which brokers hold leader/replicas, timestamps, resources, and change events. If multiple topics show slow replicas on one broker, broker/storage/network scope likely takes priority over individual services.

Settings such as replication factor, `min.insync.replicas`, producer acknowledgments, and election policies interact with durability and availability requirements. Never lower replication or drop ack guarantees just to make health charts green without evaluating the data contract. [Apache Kafka: Topic Configs](https://kafka.apache.org/41/configuration/topic-configs/).

## 8. Prerequisites for Kafka Console Data

Current Datadog documentation requires a compatible Agent and enabling `enable_cluster_monitoring: true` in the Kafka Consumer integration to use Kafka Console. Cluster/topic/config/group describe permissions and network access must match your environment. [Datadog: Kafka Console Setup](https://docs.datadoghq.com/data_streams/kafka/setup/).

Before relying on the view for decisions, verify:

```text
Cluster ID/name, environment, and bootstrap endpoint:
Agent/check version and effective configuration:
Network, TLS/SASL, and monitoring principal:
Required metadata/config/group permissions:
Sources of broker metrics, DSM services, and schema metadata:
Freshest data timestamp and known coverage gaps:
```

A bootstrap server is only the initial endpoint for fetching metadata; it does not mean all Kafka traffic goes to a single address. Collectors/clients must reach relevant broker endpoints per topology and proper advertised listeners. Authenticating to one endpoint does not prove every check works.

Never copy credentials into handoff docs. Record secret references and owners; troubleshoot specific permission or network errors before broadening principals or granting cluster-wide admin rights.

## 9. Navigate from Cluster to Topic, Partition, and Broker

An ordered reading workflow:

1. Select the right cluster and time window, avoiding same-named topics on other clusters.
2. Check whether the anomaly is broad or isolated to one topic.
3. Open the topic to inspect throughput, group lag, and partition health.
4. If skewed to one partition, check leader/replicas and load distribution.
5. Open the involved broker to check resources/requests/replication and co-located topics.
6. Pivot to services/schemas when evidence points to producers or consumers.

This is an investigative flow, not a rigid UI sequence. Tab names and visible fields can evolve; hold the same identifiers constant when switching screens.

For example, high lag on one partition is not enough reason to add consumer instances. If that partition is assigned to only one member in a traditional group, adding app replicas may not split that work. Inspect key distribution, processing speed, errors, and partition design first.

Conversely, one broker hosting many hot leaders can slow multiple topics at once. Reading only per-topic service logs can miss that shared resource bottleneck.

## 10. Schemas Describe Data, Not Physical Storage Location

A schema describes key/value structure per serialization format and ecosystem. Brokers/partitions describe how logs are distributed, stored, and replicated. A schema does not "live on broker-2" such that only that broker can read records with that schema.

Distinguish key schema and value schema. Keys can also drive partitioning and compaction per application and config, so changing a key is more than editing a payload field.

Schema Registry is a separate component when used; consumers need compatible serializers/deserializers and access to resolve schemas. Registry errors or missing schema IDs can occur even when Kafka reads records cleanly.

Confluent Schema Registry supports subject naming strategies such as topic-based or record-based, so the topic–subject–schema mapping is not always one-to-one. [Confluent: Formats, Serializers, and Deserializers](https://docs.confluent.io/platform/current/schema-registry/fundamentals/serdes-develop/index.html).

Never treat `<topic>-value` as an absolute truth across all systems. Verify the actual registry, format, key/value, and naming strategy before stating which schema a topic uses.

## 11. Schema ID, Subject Version, and App Version Differ

| Identifier | Represents | Common mistaken assumption |
| --- | --- | --- |
| App version | Code/configuration release of the application | Equating with schema version |
| Subject | Management/versioning/compatibility scope in the registry | Equating with topic name |
| Schema version | Version sequence within a given subject | Comparing version numbers across subjects as one series |
| Schema ID | Schema identifier scoped to a specific registry/context | Using raw ID across registries as globally unique |
| Offset | Position within one partition | Using as an event ID across topics |

For example, app B might still emit an older schema while upgraded app A picks a newer schema. A single topic can retain both old and new records within retention, requiring new consumers to handle history during replays.

Record registry, subject, key/value, and version alongside timestamps during handoffs. If a UI displays only the latest schema, do not assume a record at an older offset uses that schema. Cross-check serialization metadata and approved sample data.

A structurally identical schema can still change business semantics. Keeping field `amount` numeric while changing units from cents to major currency is a semantic breaking change that schema checks do not automatically catch.

## 12. Read Schemas and Config Changes in Context

Kafka Console provides key/value schema views and history/comparison where configured, and helps correlate changes with health metrics. Verify the schema registry source and real environment coverage. [Datadog: Kafka Console workflows](https://docs.datadoghq.com/data_streams/kafka/).

When lag rises after a change, record two facts: the exact change and the timing of impact. A change preceding a spike does not prove causation. Producer traffic may have surged or broker maintenance occurred at the same time.

Inspect config diffs within the exact topic/broker scope. A retention change means something very different from changing producer serialization or consumer concurrency. Record when configs took effect, not merely when a deploy pipeline started.

For schemas, review added/removed fields, types, defaults/optionality, and the actual consumer versions running. Compatibility depends on format, compatibility mode, and checked history—not simply "we only added a field so it must be safe." [Confluent: Schema Evolution and Compatibility](https://docs.confluent.io/platform/current/schema-registry/fundamentals/schema-evolution.html).

## 13. Connect Topics to Producer and Consumer Services

In topic details, check which services are identified as producers or consumers. Cross-check against application inventories and DSM instrumentation rather than treating the visible list as every client that ever touched the topic.

A producer might fail serialization before sending, so incoming topic traffic does not rise even while app requests arrive. A consumer might read records and fail deserialization before reaching the business handler. In both cases, check app/tracer/logs at the right stage.

Service identity should be stable and environment-scoped. Group ID and `client.id` help cross-checking, yet should not be assumed to be standard owner/service names across every app.

Where Catalog ownership exists, use it to locate teams, repositories, or on-call rotations per org configuration. Owner metadata can be missing or stale; never assume a topic name alone identifies who is accountable.

Escalating to the next team or tool should carry cluster, topic, group, partition, schema/change, and timestamps. A bare "high Kafka lag" notice forces multiple teams to rediscover scope from scratch.

## 14. Example Relationship Model for a Pipeline

Hypothetical profile:

```yaml
cluster: staging-orders
source_topic:
  name: orders.created
  partitions: 6
  replication_factor: 3
producer:
  service: orders-api
  app_version: 2026.11.29.1
consumers:
  - service: billing-worker
    group: billing-main
  - service: analytics-worker
    group: analytics-main
schema:
  registry: staging-registry
  subject_example: orders.created-value
  note: subject_name_only_valid_when_actual_strategy_matches
```

This YAML is a note template, not a Datadog API payload or an applyable Kafka config. It ties resources to related entities without collapsing them into one name.

From this profile, a broker fault can impact specific replicas/partitions; an incompatible schema can break only `billing-main` while `analytics` keeps reading normally. Check metrics per group to tell them apart.

If the producer changes partition keys, skewed lag can appear while value schemas remain unchanged. If the consumer calls a slow database, Kafka and the registry remain healthy while completions lag. These relationships point to the right next verification source.

## 15. Scenario: Lag Rises Due to Deserialization Errors

Suppose `billing-main` builds lag after a producer deploy while `analytics-main` keeps up. Brokers and replication show no matching anomalies in collected telemetry. Billing logs record deserialization failures on a new schema.

Investigation sequence:

1. Lock cluster/topic/group and time range; locate affected partitions.
2. Confirm the involved message/schema via approved sources rather than guessing from the latest global schema.
3. Compare when producer app version and schema/serializer changed.
4. Check consumer version, deserializer, and supported contract in billing.
5. Verify commit/retry policy and business state of affected records.

This supports the hypothesis that the consumer cannot decode new records. It does not justify adding brokers or increasing partitions. If a poison record stalls partition progress, remediation must preserve data and business contracts.

Never reset offsets, drop records, or delete topics as an alert-clearing step. Those are data-altering operational decisions requiring dedicated workflows and clear understanding of consequences.

## 16. Scenario: Multiple Topics Affected on One Broker

One broker shows replication/request anomalies, multiple leader or replica partitions hosted there are impacted, and several groups' lag rises in the same window. Schemas did not change or show no relevant evidence.

Prioritize checking broker resources, storage/network, request metrics, ISR/leadership, and maintenance windows. Services using different topics can share a common resource bottleneck; do not assume all of them hit code bugs simultaneously.

Still inspect volume: a new producer or oversized payloads can saturate a broker, while a slowing broker can trigger client retries. Timelines help separate the initial trigger from amplification loops.

Do not declare high broker CPU the root cause from a single data point. High resource usage can be a symptom of workload; confirm the mechanism and verification checks. Expected leadership moves during maintenance must also be weighed against real impact.

## 17. Scenario: Lag Concentrates on One Partition

In a six-partition topic, five partitions stay caught up while partition 2 accumulates lag. Possible causes include key skew routing most messages to partition 2, slow consumer handling for that subset, a poison payload, or issues with that partition's leader/replicas.

Inspect per-partition traffic and lag, involved leader/brokers, consumer assignments, and processing logs. Compare payloads/schemas where inspection is permitted, not just aggregate topic volume.

Adding consumer replicas may not parallelize a single partition in a traditional consumer group. Changing partition count or keys also affects distribution and ordering guarantees relied upon by applications. Propose changes only after confirming the mechanism, not merely from seeing a lag spike.

If one partition holds larger payloads or heavier business logic, identical record counts can still differ dramatically in bytes and processing time. Combine DSM payload/throughput with app metrics at matching scope where supported.

## 18. Retention Is a Recovery Constraint Determined by Policy

Consumer lag approaching data retention duration is an early warning sign requiring attention. However, retention can depend on time, size, cleanup policy, segments, and data characteristics—not merely a simple "kept for seven days" rule.

For compacted topics, offset gaps and retained records behave differently than purely time-deleted logs. Falling-behind consumers may need a contract-appropriate recovery plan; never assume every old offset remains readable indefinitely.

Inspect effective topic-level config and inherited defaults. Raising retention does not resurrect records already deleted. A monitor estimating proximity to retention helps prioritize, without guaranteeing exact remaining minutes for every partition.

Datadog provides templates for consumer lag, incoming rate, and replication/partition health. Set thresholds from data-freshness targets, response times, and pipeline data policies. [Datadog: Kafka monitors and automation](https://docs.datadoghq.com/data_streams/kafka/monitors_and_automation/).

## 19. Message Inspection Is a Separate Data-Read Privilege

Kafka Console can read messages by partition/offset when enabled and properly authorized; it is not required just for monitoring. Remote Configuration, Agent ACLs, and Datadog user permissions must all be satisfied per action. [Datadog: Enable Kafka actions](https://docs.datadoghq.com/data_streams/kafka/setup/#enable-kafka-actions).

Messages can hold sensitive business data. Prefer schema/metadata and redacted errors first, inspecting payloads only for approved purposes and scopes. Never paste real payloads into chats or tickets outside policy just to illustrate a serializer bug.

When inspecting a record, log cluster, topic, partition, offset, and timestamp. Offset alone does not uniquely identify a record across partitions or topics. Sample records also do not represent the entire topic.

Do not mistake message inspection for a business group's consume operation or assume it alters that group's commits. Read current action semantics and protect production groups/offsets in all exercises; never spin up an ad-hoc temporary consumer for a "quick peek" if it can interfere with a live group's progress.

## 20. Observation Permissions and Topic Management Permissions Must Stay Separate

Current Kafka Console documentation covers reading messages, creating topics, and deleting topics under additional ACLs/permissions. Do not describe Console as permanently read-only, nor grant every action merely to finish monitoring setup.

A monitoring principal and a metrics viewer may hold different scopes. The Agent/API key executes cluster actions, while Datadog users need matching permissions to request actions. Review both sides, not only UI roles.

This lesson focuses on reading relationships, so no topic creation, deletion, or offset resets are needed. If a separate exercise requires mutations, prepare a dedicated lab target, explicit change plan, and post-change verification criteria first.

Automated workflows triggered on high lag are also actions distinct from observation. Never automate partition increases, consumer state deletion, or message skipping from a single threshold without explicit design and authorization.

## 21. Connect Console with DSM, APM, Logs, and Infrastructure

Kafka Console selects resources, while DSM traces instrumented data paths. APM provides execution/downstream timing for sampled messages; logs confirm deserialization, retries, commits, or business outcomes; infrastructure telemetry explains resource behavior.

Keep identities and timestamps aligned when pivoting: cluster/topic/group, service/version, pod/host, and partition where available. Aggregate broker metrics may span multiple services; one consumer's traces do not represent every group reading the same topic.

A long trace inside a consumer may point to a downstream database rather than Kafka waits. Delayed broker metrics must be read by data timestamps rather than UI arrival times. Do not combine latencies across mismatched boundaries into one figure.

DSM Schema Tracking also has its own language/format support scope. Having schema registry metadata in Console and observed schemas on services are related sources that should not be assumed equally complete. [Datadog: Schema Tracking](https://docs.datadoghq.com/data_streams/schema_tracking/).

## 22. Hands-On Practice Reading Relationships in a Lab

Prepare a lab cluster/topic or illustrative dataset if cluster permissions are unavailable. Have Console/integrations configured by an administrator, with synthetic-data producers/consumers and clear limits. Never run management actions on real clusters during a read-only exercise.

### Step 1: Record the Entity Map

Fill in cluster, topic, partition count, replication factor, observed broker placement, producer service, and each consumer group. Record key/value formats, registry/subject if used, and app versions.

### Step 2: Check the Baseline

Send a small batch in the lab; inspect incoming rate, consume rate, lag, and partition health. Record metric sources and units. Do not demand every count match if contracts involve batching, fan-out, filtering, or retries.

### Step 3: Inspect Schemas and Configs

Open authorized metadata; confirm key/value, versions, and collection timestamps. Compare against app contracts and schemas in use. If schema data is absent, record the missing source rather than assuming the topic is unstructured.

### Step 4: Locate Owners and Application Telemetry

From the topic, navigate to identified producers/consumers, verify owners, and inspect representative logs/traces. Confirm service/group mappings and versions against real lab configs and data.

### Step 5: Analyze a Hypothetical Scenario

Pick one of three patterns: schema error in one group, shared broker affecting multiple topics, or lag skewed to one partition. Write down confirming evidence and disconfirming evidence without needing to break a cluster.

### Step 6: Conclude

Stop the test producer and extra debug logging; maintain data per lab procedures. Never purge topics or reset groups just to zero out charts. Hand over the identifier table, findings, and undocumented gaps.

## 23. Cross-Layer Topic–Broker–Schema–Service Investigation Template

```text
Scope:
  Cluster ID/name, environment, time window, and time zone:
  Topic, partitions, and consumer groups:

Kafka:
  Throughput/lag and unit definitions:
  Involved leader/replicas/brokers at that time:
  Replication/partition health and effective configs:

Data:
  Key/value format, registry, subject, schema ID/version:
  Authorized record reference if needed:
  Config/schema changes and effective timestamps:

Application:
  Producer/consumer services, app versions, and owners:
  Logs/traces, deserialization/processing/commit evidence:
  Business status and unverified portions:

Conclusion:
  Known facts, hypotheses, counter-evidence, and missing sources:
  Next verification step, assignee, and permission scope:
```

Using Kafka Console effectively means preserving many-to-many relationships: topics divide into partitions, partitions have replicas on brokers, schemas/serialization describe data, and services execute business logic via clients/groups. Moving from symptoms to exact entities and evidence sources separates Kafka infrastructure faults, data contract issues, and application processing bottlenecks without forcing a single lag number to explain everything.
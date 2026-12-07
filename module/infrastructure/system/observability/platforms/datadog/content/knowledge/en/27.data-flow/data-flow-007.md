# Linking Kafka, RabbitMQ, and SQS to Applications and Owning Teams

A "queue growing" alert is only actionable when the on-call responder knows which queue it is, which application produces or consumes from it, which team owns it, and what data to open for investigation. With only a queue name and no account, cluster, environment, or consumer group, responders may look at the wrong system or bounce an incident across multiple teams.

This lesson belongs to the Data Flow chapter of the Datadog module. Its goal is to build an operationally usable linkage path: from Kafka, RabbitMQ, or SQS metrics to applications, logs, APM traces, runbooks, and owning teams. The lesson uses a hypothetical pipeline; illustrative service names, resources, teams, and URLs should be replaced with your real values during practice.

## 1. Desired Outcome: From Symptom to Actionable Owner

Consider a shipping workflow:

```mermaid
flowchart LR
    A[orders-api] --> K[Kafka: orders.created]
    K --> B[order-router]
    B --> X[RabbitMQ exchange: orders.events]
    X --> Q[RabbitMQ queue: shipping.jobs]
    Q --> C[shipping-worker]
    C --> S[SQS: mail-dispatch-lab]
    S --> D[mail-worker]
```

In this diagram, `order-router` bridges Kafka and RabbitMQ; `shipping-worker` bridges RabbitMQ and SQS. There is no spontaneous forwarding between technologies: an application or connector reads, transforms, and emits data onward.

When `shipping.jobs` builds a backlog, the on-call responder should be able to answer:

1. Which cluster and virtual host hold the queue?
2. Which service publishes to the exchange routing to the queue?
3. Which service consumes the queue, and is it still running?
4. Is the queue growing due to higher ingress, slow processing, or target system errors?
5. Which team owns the consumer, the data contract, and the infrastructure?
6. Which runbooks, repositories, dashboards, and on-call rotations apply?

A complete link is more than a line on a map. It combines exact identifiers, evidence of live relationships, and maintained ownership metadata.

Datadog Data Streams Monitoring (DSM) helps visualize producer, consumer, and queue topology while pivoting to related application telemetry. Catalog supplies declared ownership and contact context for registered components. These two data sources serve different needs and should be cross-checked. [Data Streams Monitoring overview](https://docs.datadoghq.com/data_streams/), [Datadog Catalog](https://docs.datadoghq.com/internal_developer_portal/software_catalog/).

## 2. Separate Three Linkage Layers to Avoid Confusion

| Layer | Example | Appropriate evidence | What cannot be inferred automatically |
| --- | --- | --- | --- |
| Operational resource | Kafka topic in a specific cluster; RabbitMQ queue in a vhost; SQS ARN | Broker/cloud integrations, deploy configs, resource identifiers | Which application is actively using it |
| Live data flow | `orders-api` produces, `order-router` consumes | DSM, client instrumentation, logs/traces, activity checks | Official owning team or support commitment |
| Responsibility | `shipping-worker` belongs to team `fulfillment` | Catalog, Datadog Teams, runbooks, on-call schedules | Infrastructure access or alert routing rules |

All three layers are rarely complete at the same time. A queue may have metrics without an instrumented consumer. A service may list an owner in Catalog while emitting no data in the current window. A design diagram may describe intended relationships without proving the application uses them in production.

When reporting an incident, state the source of each claim clearly:

- "Observed the service publishing to the topic in the last 30 minutes."
- "This relationship is declared in Catalog, without telemetry confirmation yet."
- "Team `fulfillment` is the service owner per current metadata."
- "Business owner of the queue is undetermined; infrastructure owner is known."

Such phrasing preserves evidence confidence and highlights gaps to fill.

## 3. Build an Identifier Table Before Assigning Owners

### 3.1. A Short Name Is Rarely Enough

| Technology | Identifiers to record in the example | Additional dimensions for investigation |
| --- | --- | --- |
| Kafka | Environment, cluster, topic | Consumer group, partition, service, produce/consume role |
| RabbitMQ | Environment, cluster, vhost, queue or exchange | Binding/routing, consumer service, node/connection as needed |
| Amazon SQS | AWS account, region, queue ARN or URL | Queue name, queue type, DLQ, producer/consumer services |

SQS scopes queue names uniquely within an account and region; the queue URL identifies the queue for API operations. Using only the name `mail-dispatch` can mix queues across accounts or regions. [Amazon SQS: Queue and message identifiers](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-queue-message-identifiers.html).

In RabbitMQ, exchanges live inside a virtual host and route messages via routing/binding rules. Recording only the queue name without vhost or routing loses producer context. [RabbitMQ: Exchanges](https://www.rabbitmq.com/docs/exchanges).

Example lab inventory table:

| Resource | Lab identifier | Related applications |
| --- | --- | --- |
| Kafka topic | Cluster `commerce-lab`, topic `orders.created` | `orders-api`, `order-router` |
| Kafka consumer group | Same cluster, group `shipping-router` | `order-router` |
| RabbitMQ exchange | Cluster `delivery-lab`, vhost `/commerce`, exchange `orders.events` | `order-router` |
| RabbitMQ queue | Same cluster, same vhost, queue `shipping.jobs` | `shipping-worker` |
| SQS queue | `arn:aws:sqs:ap-southeast-1:111122223333:mail-dispatch-lab` | `shipping-worker`, `mail-worker` |

The ARN and identifiers above are hypothetical data. In real systems, pull identifiers from verified resource management sources rather than typing from memory.

### 3.2. Distinguish Application Names from Client Identifiers

One service may run multiple replicas, open multiple connections, or use multiple client IDs. Conversely, one process may consume multiple topics or publish to multiple queues.

Do not conflate the following values:

```text
service name
consumer group
client ID
pod name
connection name
queue name
team handle
```

Example:

```text
Service:        order-router
Consumer group: shipping-router
Pod:            order-router-7f9c8b6d5-x2abc
Team:           commerce
```

Pods rotate across deploys while service identity stays stable. Consumer groups persist to maintain the same consumption obligation. Owning teams are managed via metadata, never inferred by slicing substrings off a pod name.

A small, accurate mapping table is far more useful than naming everything "orders" and treating them as linked.

## 4. Standardize Application Identity Across Metrics, Logs, and Traces

Datadog's Unified Service Tagging uses `env`, `service`, and `version` to create consistent context across telemetry types. For applications using a Datadog tracer, the standard variables are `DD_ENV`, `DD_SERVICE`, and `DD_VERSION`; configuration method depends on runtime environment. [Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/).

Example for `shipping-worker`:

```text
DD_ENV=lab
DD_SERVICE=shipping-worker
DD_VERSION=lab-2026-11-29
```

Naming principles for the lab:

- Keep service names tied to the application unit, such as `shipping-worker`.
- Separate environments using `env` rather than inventing ad-hoc service names.
- Use `version` to correlate code changes across deployments.
- Keep Catalog service names aligned with the telemetry identity of the service being linked.
- Never name all workers `kafka`, `rabbitmq`, or `sqs`; those are backing technologies, insufficient to distinguish applications.

On Kubernetes, apply standard labels to workloads and pod templates per the Unified Service Tagging guide; setting variables only on the Agent container does not give applications those identities. [Kubernetes tagging configuration](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/).

### 4.1. Resource Tags and Application Tags Serve Different Roles

Custom convention tags may include:

```text
team:fulfillment
pipeline:order-delivery
messaging_cluster:delivery-lab
domain:commerce
```

These are organizational conventions, not tags emitted automatically by every integration. Verify where tags are set and which metrics actually receive them.

Never attach `service:shipping-worker` to every metric of a shared RabbitMQ cluster used by multiple apps. Doing so makes every infrastructure fault look like it belongs to one worker. Keep infrastructure identities separate, then link to consuming services via resource identifiers and observed relationships.

Similarly, a `team:fulfillment` tag on a log is merely log metadata. It does not automatically create a Datadog Team, update Catalog ownership, or configure monitor recipients.

### 4.2. Catalog Metadata Does Not Replace Telemetry Configuration

An entity with `metadata.owner: fulfillment` does not automatically add `team:fulfillment` to every metric emitted by the app. Both sides must be managed:

```text
App / Agent / cloud tag config -> telemetry identities and tags
Catalog definition             -> declared metadata and relationships
Teams                          -> people groups and contact channels
Monitor routing                -> alert recipients
```

Verify each link with live data. If a team filter shows the service in Catalog yet shows zero logs, check tags and queries before concluding the system has no logs.

## 5. Link Kafka to Producers, Consumers, and Owners

### 5.1. Collecting Metrics and Observing Relationships Are Two Steps

The Kafka Consumer integration collects offsets and lag by consumer group; this gives reading progress without replacing application instrumentation. You still need to know which service uses each group and which topics belong in scope. [Kafka Consumer integration](https://docs.datadoghq.com/integrations/kafka-consumer/).

For the lab:

```text
orders-api
  produce -> commerce-lab / orders.created

order-router
  consume -> commerce-lab / orders.created
  group   -> shipping-router
```

Once data flows, confirm the same cluster, topic, and group in lag charts. Even if a group name happens to match a service name, record that mapping from deployment configs rather than turning name coincidence into a system-wide assumption.

Multiple groups can read the same topic:

| Group | Service | Application owner | Purpose |
| --- | --- | --- | --- |
| `shipping-router` | `order-router` | `commerce` | Routes orders to shipping processing |
| `sales-reporting` | `report-worker` | `analytics` | Updates reporting |
| `fraud-screening` | `risk-worker` | `risk` | Checks fraud risk |

A lag alert on `sales-reporting` should start with the `analytics` team. The broker administration team still gets involved when evidence points to a shared platform fault. Sharing a topic does not mean sharing remediation ownership across all groups.

### 5.2. Use DSM or Kafka Console When Appropriate

DSM instruments produce/consume clients to observe data flow. For Kafka, context travels via headers and support depends on SDK/library versions. Check the actual compatibility matrix before expecting full topology and metrics. [DSM for Kafka](https://docs.datadoghq.com/data_streams/setup/technologies/kafka/).

Kafka Console includes Producers and Consumers views per topic; service details can surface owner, repository, on-call, and contact links pulled from Catalog. This offers a direct path from an unhealthy topic to the application team. [Kafka Console](https://docs.datadoghq.com/data_streams/kafka/).

A link verification sequence should proceed in order:

1. Open the right cluster/topic.
2. Select a time window with known traffic.
3. Confirm the matching producer and consumer services.
4. Cross-check the group in metrics with the consumer's config.
5. Open the corresponding service in Catalog.
6. Verify owner and runbook.
7. Open logs/traces in the same time window to investigate.

If a service is missing, check instrumentation before editing owner metadata. Having the right owner will not materialize an unobserved consume operation.

### 5.3. Separate Observation Permissions from Data Operations

Observing offsets, metrics, and metadata differs from reading payloads or creating/deleting topics. Never grant extra operational permissions just to make owner linkage work. Kafka Console exposes dedicated management actions; apply the exact requirements and permissions needed for what you enable. [Kafka Console setup](https://docs.datadoghq.com/data_streams/kafka/setup/).

In this lesson's lab, you only need to confirm topic, service, and owner. There is no need to read full message payloads or reset offsets to prove linkage succeeded.

## 6. Link RabbitMQ by Exchange, Queue, and Virtual Host

### 6.1. Producers Publish to Exchanges, Consumers Read from Queues

In AMQP 0-9-1, exchanges route messages according to exchange type and bindings. Thus, finding a queue's producer often requires tracing through the exchange and routing rules rather than looking for an app calling the queue name directly. [RabbitMQ: Exchanges](https://www.rabbitmq.com/docs/exchanges).

Lab example:

```text
Publisher service: order-router
Cluster:           delivery-lab
Virtual host:      /commerce
Exchange:          orders.events
Routing key:       order.ship

Target binding:    shipping.jobs
Consumer service:  shipping-worker
```

If a queue stops receiving messages, questions include: is the app still publishing, are exchange/vhost right, do bindings match, and are there publish errors? Looking only at queue consumer counts cannot verify the producer side.

If a fanout exchange routes to multiple queues, track each branch and owner separately. Latency on a reporting branch does not necessarily represent the shipping branch.

### 6.2. Add Detailed Queue Metrics When Needed

The Datadog RabbitMQ integration supports metric collection via the Prometheus plugin or Management plugin. Available metrics and configuration depend on the chosen method; check sources and tags before joining with application telemetry. [RabbitMQ integration](https://docs.datadoghq.com/integrations/rabbitmq/).

Example Prometheus config for an enabled lab with reachable endpoint:

```yaml
# conf.d/rabbitmq.d/conf.yaml
init_config: {}

instances:
  - prometheus_plugin:
      url: http://rabbitmq-1.lab.internal:15692
      unaggregated_endpoint: detailed?family=queue_coarse_metrics&family=queue_consumer_count&family=channel_exchange_metrics&family=channel_queue_exchange_metrics&family=node_coarse_metrics
    tags:
      - env:lab
      - messaging_cluster:delivery-lab
```

Datadog recommends these families for detailed queue/exchange visibility with DSM. This is a lab sample and does not replace TLS, authentication, or network controls in real environments. [DSM for RabbitMQ](https://docs.datadoghq.com/data_streams/setup/technologies/rabbitmq/).

When collecting, enable only the scope needed. Detailed endpoints can emit far more data than aggregated endpoints; monitor collector resources and series counts after enabling.

### 6.3. Read Ready, Unacknowledged, and Consumers in Application Context

| Observation | Initial hypothesis | Link to open |
| --- | --- | --- |
| Queue has ready messages, missing expected consumers | Worker down or connected to wrong target | Service, deployment, connection errors, and owner |
| Unacknowledged messages growing | Consumer receives messages but fails to finish/ack | Processing traces/logs, downstream, and ack policy |
| One branch stops receiving after router deploy | Routing or publish payload changed | Producer service, exchange/bindings, and version diff |
| Multiple queues impacted, node errors present | Shared platform issue | Messaging platform team and node metrics |

RabbitMQ separates message delivery from acknowledgment; consumer handling and delivery limits alter metric semantics. Never treat a connection name as sole proof of task ownership. [RabbitMQ: Consumers](https://www.rabbitmq.com/docs/consumers).

For accurate investigation, attach application service names via instrumentation or controlled metadata, then correlate with actual vhost and queue. On shared brokers, the connecting username may be a shared technical account rather than a business team name.

## 7. Link Amazon SQS by Account, Region, and Queue

### 7.1. Cloud Integrations Provide the Resource View

Datadog's Amazon SQS integration uses the AWS integration and requires enabling SQS metric collection. Resource-tag read permissions must also be configured to pull custom queue tags. [Amazon SQS integration](https://docs.datadoghq.com/integrations/amazon_sqs/).

Queues can carry organization-managed AWS tags, for example:

```text
env=lab
team=engagement
pipeline=order-delivery
```

AWS supports tags to identify an SQS queue's purpose, environment, and owner. When synced to Datadog, check that tag data arrived and values match conventions. [Amazon SQS queue tags](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-queue-tags.html).

Resource tags describe the queue. They do not prove every service in that team uses the queue, nor do they identify producers from an aggregate metric.

Example:

```text
Queue:    mail-dispatch-lab
Account:  111122223333
Region:   ap-southeast-1
Producer: shipping-worker
Consumer: mail-worker
Owner:    engagement
```

In this example, the producer belongs to `fulfillment`, while the queue and consumer belong to `engagement`. Tagging every queue with the producer's team would obscure the email team's responsibility.

### 7.2. SQS Metrics Are Not an Application Inventory

Metrics such as visible messages, not-visible messages, and age of oldest message describe queue state. Many SQS metrics are approximate; they do not list sending/receiving services or prove business work succeeded. [CloudWatch metrics for SQS](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-available-cloudwatch-metrics.html).

To link to applications:

1. Match the queue ARN/URL in deployment configs to the queue emitting metrics.
2. Instrument the SDK client or supported processing path.
3. Verify producer and consumer services in DSM/traces.
4. Record owner, runbook, and DLQ handling obligations in Catalog or metadata management.
5. Verify an on-call responder can trace from queue to the right service.

An IAM role with `SendMessage` permission proves capability, not that the application actually sent messages during the window under review. Having an endpoint in config also does not prove that code path ran.

### 7.3. SQS Context and DLQs Require Explicit Ownership

DSM uses a message attribute to carry context over SQS. Documentation currently requires leaving room within message attribute limits; check SDK compatibility and separate Lambda paths if applicable. [DSM for SQS](https://docs.datadoghq.com/data_streams/setup/technologies/sqs/).

When a bridge reads RabbitMQ and emits to SQS, creating the new message must preserve context linkage per supported instrumentation. Do not assume copying the payload transfers full stream context.

DLQs must be documented as resources with explicit handling responsibility:

| Question | Lab answer example |
| --- | --- |
| Which source queue can route to this DLQ? | `mail-dispatch-lab` |
| Which team receives DLQ alerts? | `engagement` |
| Who decides when to replay? | Application owner after triaging failures |
| What does the infra team support? | Permissions, resource configuration, and metric collection |
| What must be verified after replay? | Old errors gone and no duplicate outcomes beyond policy |

Never push all DLQ responsibility onto the cloud team merely because the resource runs on AWS. The root cause may lie in payload contents or consumer logic.

## 8. Enable DSM for Services in the Flow

### 8.1. Choose Versions by Language and Library

Before deploying, build a small matrix:

| Service | Role | Messaging libraries | What to verify |
| --- | --- | --- | --- |
| `orders-api` | Kafka producer | Actual Kafka client | Produce and context support |
| `order-router` | Kafka consumer, RabbitMQ producer | Both client libraries | Both ends and handoff between them |
| `shipping-worker` | RabbitMQ consumer, SQS producer | AMQP and AWS SDK | Consume→produce linkage |
| `mail-worker` | SQS consumer | AWS SDK or Lambda runtime | Supported processing path |

A service spanning multiple technologies must satisfy every library's requirements. "The app uses Java" or "APM already shows up" is not enough to conclude every messaging hop is auto-instrumented.

Example for a long-running Java service in the lab, with an available Agent and compatible tracer:

```bash
export DD_ENV=lab
export DD_SERVICE=order-router
export DD_VERSION=lab-01
export DD_DATA_STREAMS_ENABLED=true
export DD_TRACE_REMOVE_INTEGRATION_SERVICE_NAMES_ENABLED=true

java -javaagent:/opt/datadog/dd-java-agent.jar -jar order-router.jar
```

Repeat with distinct identities for the remaining services. The Java DSM documentation details both DSM enablement flags and the library matrix; verify actual versions before applying. [Setup DSM for Java](https://docs.datadoghq.com/data_streams/setup/language/java/).

Do not copy this JVM launch pattern into Lambda or another runtime and expect identical behavior. Follow environment-specific guides; producer/consumer support in long-running processes does not automatically cover every serverless path.

### 8.2. Context Must Cross the Bridge

For `order-router`, check:

```text
Kafka consume
    -> order-router processing context
    -> RabbitMQ produce
```

If the application passes work to a thread pool or persists to an intermediate table for another process to publish later, automatic linkage may break. Check framework support and use manual instrumentation if required; never invent a new trace ID and claim it is the same pathway.

DSM can show incomplete paths when one side lacks instrumentation; `partial_edge` scope differs from a full path. Thus, an edge appearing on topology does not mean the entire chain to final outcomes has been measured. [DSM metrics and pathway tags](https://docs.datadoghq.com/data_streams/metrics_and_tags/).

An isolated APM trace is also not an audit log of every message. When traces are absent, continue cross-checking metrics, logs, and business data; know your active collection and retention policies.

### 8.3. Verify with Controlled Activity

Generate a small batch of valid test data in the lab, then check each hop:

| Hop | Minimum evidence |
| --- | --- |
| API → Kafka | Correct producer service, topic/cluster, traffic visible |
| Kafka → router | Correct consumer service and group, processing activity visible |
| Router → RabbitMQ | Correct exchange/vhost, target branch receives messages |
| RabbitMQ → worker | Correct queue, consumer processes and creates outcomes |
| Worker → SQS | Correct account/region/queue, send activity visible |
| SQS → mail worker | Consumer receives and completes per lab criteria |

If any hop is missing, document the gap rather than drawing extra edges to make diagrams look complete. Experimental data must ground any claim that a relationship is "active."

## 9. Declare Ownership in Catalog

### 9.1. Assign Teams by Actionable Responsibility

In the example:

| Component | App/data owner | Platform support team |
| --- | --- | --- |
| `orders-api`, order event contract | `commerce` | `application-platform` |
| `order-router` | `commerce` | `application-platform` |
| Kafka cluster | `streaming-platform` | `cloud-platform` |
| RabbitMQ queue `shipping.jobs`, `shipping-worker` | `fulfillment` | `messaging-platform` |
| SQS `mail-dispatch-lab`, `mail-worker` | `engagement` | `cloud-platform` |

The owner is the team responsible for decisions and coordinating remediation for that scope. Platform teams do not replace business-logic owners; application owners are not solely responsible for every hardware fault or cloud IAM issue.

Datadog recommends linking entities to existing Teams, setting one primary owner and additional owners as needed. Team handles in metadata must match real teams. [Catalog ownership setup](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/ownership/).

### 9.2. Catalog v3 Example for Services and Queues

Catalog v3 supports entities such as service, queue, and system along with declared relationships. The sample below uses the v3 schema; do not mix v2 fields like `dd-service` and `schema-version` into the same definition. Verify schema support on your Datadog site. [Catalog Entity Model](https://docs.datadoghq.com/internal_developer_portal/catalog/entity_model/).

Illustrative definition document for learners to enter via their chosen metadata workflow:

```yaml
apiVersion: v3
kind: service
metadata:
  name: shipping-worker
  description: Handle shipping jobs and emit notification requests
  owner: fulfillment
  additionalOwners:
    - name: application-platform
      type: operator
  links:
    - name: Runbook shipping worker
      type: runbook
      url: https://runbooks.example.com/shipping-worker
    - name: Source repository
      type: repo
      url: https://git.example.com/fulfillment/shipping-worker
spec:
  lifecycle: production
  languages:
    - java
  dependsOn:
    - queue:shipping-jobs-delivery
    - queue:mail-dispatch-sqs
---
apiVersion: v3
kind: queue
metadata:
  name: shipping-jobs-delivery
  description: RabbitMQ shipping.jobs in delivery-lab and vhost /commerce
  owner: fulfillment
  additionalOwners:
    - name: messaging-platform
      type: operator
spec:
  type: rabbitmq
---
apiVersion: v3
kind: queue
metadata:
  name: mail-dispatch-sqs
  description: SQS mail-dispatch-lab in lab account and region
  owner: engagement
  additionalOwners:
    - name: cloud-platform
      type: operator
spec:
  type: sqs
```

These teams and URLs are examples, not real contacts. The metadata sample uses `owner`, `additionalOwners`, and `links` per schema; `dependsOn` references entities the service depends on. [Metadata schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/metadata.schema.json), [Service schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/service.schema.json), [Queue schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/queue.schema.json).

In this example, `shipping-worker` depends on both the input queue and the output queue. `dependsOn` expresses dependency, not message flow direction arrows. Produce/consume roles must still come from telemetry or explicit relationship docs.

Entity name `shipping-jobs-delivery` is a logical identifier in Catalog, whereas `shipping.jobs` is the RabbitMQ resource name. Declaring a logical name does not automatically link every queue metric. Maintain links to real identifiers and verify product-level association behavior.

### 9.3. Create and Manage Metadata from a Clear Source of Truth

Entities can be created via the UI or managed via repository integrations or appropriate APIs. When using v3, choose the matching Catalog flow and API; do not take a v2 API example and send a v3 payload unchanged. [Create Catalog entities](https://docs.datadoghq.com/internal_developer_portal/software_catalog/set_up/create_entities/).

A practical workflow:

1. Confirm Datadog Teams exist.
2. Author definitions matching the schema.
3. Import using the chosen source of truth.
4. Open entities and check for validation warnings.
5. Match service names against APM data.
6. Verify owners, contacts, repositories, and runbooks.
7. Cross-check declared queue relationships against runtime behavior.

If metadata is managed in a repository, make updates there so the next sync does not overwrite UI edits. Never let two systems write to the same entity without clear source precedence rules.

### 9.4. Custom Metadata Does Not Automatically Create Linking Features

When an organization stores resource ARNs or cluster/topic names in extensions, distinguish annotation data from fields the product uses for association. The base schema describes `extensions` as custom metadata that does not automatically affect Datadog features. [Catalog base entity schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/entity.schema.json).

For example, a custom field `extensions.queueArn` should be treated purely as organizational metadata until a supported mechanism reads it. Never assume a plausible-sounding field name causes Datadog to auto-join metrics, owners, and topology.

## 10. From Queue to Logs and APM Traces

### 10.1. Lock Shared Context First, Then Inspect Specific Events

A solid investigation path:

```text
Queue or topic shows anomaly
  -> select related service in the same time range
  -> inspect deployments/versions and errors
  -> open logs or traces
  -> check downstream
  -> open owner/runbook to coordinate
```

Keep time range and environment consistent when switching views. Switching to Log Explorer with an org-wide scope can cause an error on a staging queue of the same name to be mistaken for a production incident.

Example custom application log for the lab:

```json
{
  "service": "shipping-worker",
  "env": "lab",
  "version": "lab-01",
  "message": "Shipping task failed before completion",
  "messaging": {
    "system": "rabbitmq",
    "cluster": "delivery-lab",
    "vhost": "/commerce",
    "destination": "shipping.jobs",
    "operation": "process"
  },
  "error": {
    "type": "DownstreamTimeout"
  }
}
```

This is an illustrative log structure, not a guarantee that every tracer emits attributes with these exact names. Align field names with your log pipeline and follow appropriate content policies.

### 10.2. Query by Attributes and Service

With parsed logs as above:

```text
service:shipping-worker env:lab
@messaging.system:rabbitmq
@messaging.cluster:delivery-lab
@messaging.destination:shipping.jobs
```

`service` is a reserved attribute, while custom attributes are queried with the `@` prefix. Illustrative queries must match your actual parsed attribute names. [Log Search Syntax](https://docs.datadoghq.com/logs/explorer/search_syntax/).

To pivot from logs to traces, configure log collection and correlation ID injection per your supported tracer/logger. The Java tracer has dedicated instructions for log injection; having an ID in a log line still does not guarantee the trace itself was retained and searchable. [Connect Java logs and traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/java/).

Never use message IDs as `service` or metric tags for quick lookups. Event-level investigation IDs belong in appropriate log/trace fields or business stores with defined retention.

### 10.3. Conclude Strictly Within Measured Boundaries

A trace showing `shipping-worker` calling SQS successfully proves the send operation within that trace. It does not prove `mail-worker` succeeded or that the user received a notification.

Similarly, the owner listed on `shipping-worker` identifies who owns the sending app. If errors occur when the email consumer processes message contents, contact the `mail-worker` owner and review the data contract instead of dumping the whole incident on the sender.

## 11. Ownership Must Connect to Explicit Notification Routes

### 11.1. Distinguish Four Concepts

| Concept | Purpose |
| --- | --- |
| Telemetry tags | Filtering and correlating data |
| Catalog owner | Recording entity responsibility |
| Datadog Team | Organizing members, contacts, and team resources |
| Monitor recipients / rules | Defining where alerts go when conditions trigger |

A team handle only realizes full linkage when a corresponding Team exists in Datadog. A matching tag string alone does not guarantee a populated group of responders and contact setup. [Datadog Teams](https://docs.datadoghq.com/account_management/teams/).

Never treat ownership metadata as granting cloud access, payload read rights, or broker admin rights. Those permissions belong to their respective access-control systems.

### 11.2. Route by Incident Type

For the lab pipeline:

| Incident | Primary recipient team | Escalation/partner teams with evidence |
| --- | --- | --- |
| Kafka broker/partition unavailable | `streaming-platform` | `cloud-platform`, affected services |
| Prolonged lag on group `shipping-router` | `commerce` | `streaming-platform` or downstream |
| RabbitMQ `shipping.jobs` waiting long | `fulfillment` | `messaging-platform`, `commerce` |
| SQS email backlog and consumer errors | `engagement` | `cloud-platform`, `fulfillment` |
| Data errors starting after producer change | Consumer owner with contract owner | `commerce` and stakeholders |
| Metric collection disrupted | Collector/integration ops team | Resource owner |

This is an example policy, not a built-in Datadog rule. Organizations must agree on first responders and escalation conditions before applying them.

### 11.3. Alert Content Must Be Actionable

A useful notification should contain:

```text
Environment: lab
Resource: delivery-lab / vhost /commerce / queue shipping.jobs
Symptom: backlog rising and wait time exceeded defined target
Related consumer: shipping-worker
Application owner: fulfillment
Infrastructure owner: messaging-platform
First steps: check worker health, downstream errors, and incoming rate
Links: dashboard, Catalog entity, runbook
```

This is a content template; replace metrics, conditions, and URLs with live monitor data. Never write "consumer dead" if the condition only checks pending message count.

Datadog supports direct recipients and notification rules driven by monitor conditions/tags. Catalog owners must be wired to tested notification configs; never assume alerts automatically route correctly just because an owner was added. [Monitor notifications](https://docs.datadoghq.com/monitors/notify/).

Send test notifications in an allowed environment to validate routing. Test sends only validate delivery channels; monitor queries, scopes, and evaluation conditions still require separate testing.

## 12. Lab Exercise: Complete One Linkage Path per Technology

### 12.1. Lab Scope

Use prepared lab resources or pick three independent branches if the full chain is unavailable. You do not need to stand up Kafka, RabbitMQ, and SQS just to draw one big diagram; the goal is to prove linkage for each available technology.

For each branch, record:

| Field | Required content |
| --- | --- |
| Resource identifier | Cluster/vhost or account/region/ARN |
| Environment | Specific lab |
| Producer | Service name and evidence |
| Consumer | Service name; plus group for Kafka |
| Primary owner | Actual team |
| Infrastructure support | Platform managing team |
| Documentation | Required runbook and repository |
| Investigation data | Available metrics, logs/traces |
| Verification window | Time range with test activity |
| Gaps | Uninstrumented or unverified pieces |

### 12.2. Kafka Practice

1. Choose a topic and group with activity.
2. Open metrics or Kafka Console for the right cluster.
3. Match the group to the consumer service in lab configs.
4. Verify producer/consumer in DSM if supported and enabled.
5. Open the service in Catalog; check owner and runbook.
6. Record one piece of activity evidence and one link to remediation docs.

Expected result: from a group's lag, you can locate the responsible service and team without guessing from topic names.

### 12.3. RabbitMQ Practice

1. Choose a queue in a specific vhost.
2. Identify the exchange and binding delivering data to that queue.
3. Match the publisher service and consumer service.
4. Inspect a window with test traffic to confirm the relationship.
5. Open consumer owner and infrastructure owner.
6. Record receipt, acknowledgment, and outcome generation per lab criteria.

Expected result: you can separate publish/routing errors from consumer processing errors while knowing whom to contact.

### 12.4. SQS Practice

1. Confirm account, region, and queue ARN/URL.
2. Check that the queue is within AWS integration scope and tags synced.
3. Match producer/consumer via config and test activity.
4. Inspect DSM or matching traces/logs if available.
5. Identify queue, consumer, and DLQ owners.
6. Verify the runbook clarifies when to replay and who decides.

Expected result: a same-named queue in another region is not mixed into an investigation, and responders do not confuse the app owner with the cloud team.

### 12.5. Test the Operational Path

In an approved lab branch, pause or slow the consumer using standard environment controls. Observe metric changes and walk the path:

```text
Symptom -> exact resource -> consumer service
        -> logs/traces -> owner -> runbook
```

Record how long it took to find the right team. If someone had to ask an individual from memory about configuration, add metadata or docs so the next on-call responder can self-serve.

After testing, restore the consumer, stop test load, and verify backlog and actual outcomes. Never purge queues or reset offsets just to clear alerts without an established data-handling procedure.

## 13. Diagnosing Missing or Incorrect Links

| Symptom | Possibilities to check | How to verify |
| --- | --- | --- |
| Queue metrics exist, no service shown | Missing instrumentation or unsupported library | Check SDK, config variables, and client activity |
| Service appears, missing owner | Missing definition or mismatched name | Match telemetry identity against Catalog |
| Owner displays as a plain tag | Team handle does not match an existing group | Check Datadog Teams |
| Two identically named queues mixed | Missing cluster/vhost or account/region | Inspect tags and full identifiers |
| Kafka group has lag, app unclear | Unmanaged group-to-service mapping | Match deployment config and telemetry |
| RabbitMQ producer does not link to expected queue | Different exchange/binding or broken context | Check routing path and instrumentation |
| SQS has backlog, no consumer edge | No consume data or unsupported runtime | Check activity, SDK, and time window |
| Metadata edits revert later | Another sync source overwrote them | Check which source owns definition sync |
| Alerts reach wrong team despite right Catalog owner | Monitor rules/recipients differ from owner | Check notification config and run test alert |
| Topology shows edge, outcomes unfinished | Measurement ends before final step | Compare measurement boundaries and business outcomes |

A pragmatic troubleshooting routine consists of four checks:

**Identity:** does data match the right environment and resource?

**Activity:** did the service truly produce/consume during the window viewed?

**Metadata:** do entity and Team match current names, source of truth, and responsibilities?

**Operations:** can the on-call responder access dashboards/runbooks and receive the right alerts?

Do not modify tags, service names, and definitions simultaneously before knowing which layer is broken. Renaming a service splits telemetry history; fixing an owner resolves only metadata.

## 14. Maintain Ownership as Systems Evolve

### 14.1. When Adding a New Consumer

Update both relationships and responsibilities:

- Topic/queue and environment used by the consumer.
- Service name, group, and repository.
- Owning team, on-call rotation, and runbook.
- Needed metrics/logs/traces.
- Processing latency targets and failure policies.
- Appropriate alert recipients.

A topic having a clear owner does not eliminate declaring an owner for a new consumer. Each consumer may serve a different business flow with different urgency.

### 14.2. When Transferring Ownership

For example, `mail-worker` moves from `engagement` to `messaging-apps`:

1. Update the definition in the primary source of truth.
2. Confirm the new Team exists with valid contacts.
3. Update runbooks, dashboard ownership, and notification routes.
4. Check which metric/log tags still reference the old team.
5. Test the investigation path from queue to the new team.
6. Record handoff timestamp and responsibility for any existing backlog/DLQ.

Renaming a team in one document alone does not finish a handoff. Conversely, changing telemetry tags does not automatically transfer responsibility or on-call schedules.

### 14.3. When Retiring a Queue or Service

Cross-check declared relationships against live activity before concluding nothing uses it anymore. A scheduled or replay consumer can stay quiet across short windows.

Once retirement is confirmed per system procedures, update lifecycle status and links, disable obsolete alerts, and document how residual data is handled. Never delete the owner before resolving responsibility for any remaining backlog or DLQ.

Simple governance metrics can be tracked:

```text
Percentage of services with valid owners
Percentage of critical queues with identified consumers
Percentage of entities with usable runbooks
Count of misrouted alerts
Time to locate the responsible team
```

These metrics are governance suggestions from this lesson. They evaluate how actionable ownership metadata is, not pipeline health.

## 15. Keep Collection Scope and Cost Appropriate

A multi-queue topology can generate large volumes of series, traces, and logs. Start with critical flows, confirm investigative value, and expand under control.

| Data | How to control |
| --- | --- |
| Topic/queue/partition metrics | Pick scope and granularity needed for operations |
| Custom tags | Use stable, bounded values with clear owners |
| Application logs | Log errors and needed context; avoid copying full payloads |
| Traces | Review collection/retention policies and diagnostic needs |
| Catalog metadata | Keep identifiers, owners, and docs accurate |
| Advanced integrations | Confirm support by site, version, and entitlements |

Individual message IDs, ephemeral connections, or dynamically generated queue names should not be stuffed casually into custom metric tags. An ID valuable for looking up a single event can explode series cardinality when used as a metric dimension.

Also distinguish viewing metadata from reading message contents. Finding an owner usually requires only resource and application identifiers; not every on-call responder needs permission to read every payload.

Tie cost decisions to a concrete question: does this extra detail help locate the right application or shorten investigations? If it merely duplicates the same data without anyone using it, revisit collection scope.

## 16. Self-Check

1. **Does a topic tagged `team:commerce` prove every consumer belongs to `commerce`?**  
   No. Each consumer group/service needs its own mapping and owner.

2. **If you have RabbitMQ queue metrics, do you already know the producer?**  
   No. You must match publishing services, exchanges, bindings, and vhosts.

3. **Is an SQS queue name enough as an identifier?**  
   No. You need account and region, ideally storing the ARN or appropriate URL.

4. **Does adding an owner in Catalog automatically enable DSM and produce logs?**  
   No. Instrumentation, telemetry collection, and metadata are separate configurations.

5. **Does `dependsOn` in Catalog indicate message direction?**  
   It describes dependency. Produce/consume roles need separate evidence or descriptions.

6. **If the Catalog owner is right yet alerts go to the wrong team, where do you check?**  
   Check monitor recipients, notification rules, and monitor scope.

7. **Does a service missing from topology prove it does not use the queue?**  
   No. Check the time window, actual activity, and instrumentation support level.

8. **When is the linkage path complete?**  
   When an on-call responder can go from the exact resource to the related application, diagnostic data, and responsible team while understanding the boundaries of available evidence.

With Kafka, RabbitMQ, and SQS, precise resource identifiers ensure you view the right data; instrumentation reveals how applications actually interact; Catalog and Teams locate who is responsible. Maintaining all three layers and verifying paths across changes turns alerts into starting points for concrete action.
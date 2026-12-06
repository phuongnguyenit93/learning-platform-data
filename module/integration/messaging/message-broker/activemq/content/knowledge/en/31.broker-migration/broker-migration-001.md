# Inventorying Destinations, Subscriptions, Clients, Protocols, and Active Features

> **Chapter:** Broker Migration  
> **Scope:** Establishing a baseline for a system running Apache ActiveMQ Classic before evaluating a migration to Apache Artemis. The work here is **evidence-backed discovery and documentation of the current state**: destinations, subscriptions, clients, protocols, features, traffic, and operational dependencies. A queue list from the Web Console or a standalone broker configuration file is not sufficient to describe the entire system.

## 1. Inventory Objectives and Completion Criteria

Broker migrations often get stuck on items that do not appear in architecture diagrams: legacy durable subscribers still holding a backlog, batch applications using a fixed client ID, bridges that only run during DR activation, consumers relying on Virtual Topic conventions, or clients using specialized transports. If you only count queues and topics, these dependencies are easily missed.

The baseline must answer:

1. **Which destinations exist?** Queues, Topics, temporary destinations, Virtual/Composite Destinations, advisories, DLQs, expiry destinations, and dynamically created destinations.
2. **Who is using them?** Producers, consumers, service owners, client IDs, durable/shared subscriptions, selectors, consumer groups, and connections from external systems.
3. **What are the data and load characteristics?** Message counts, ingress/egress rates, sizes, persistent ratio, backlog, TTL, scheduled messages, transactions, and retention duration.
4. **What are clients speaking?** OpenWire, AMQP, STOMP, MQTT, WebSocket, VM, or custom transports; library versions, TLS, endpoints, reconnect settings, and client options.
5. **Which features does the system depend on?** Virtual Topics, advisories, message groups, prefetch, XA, network connectors, flow control, scheduler, plugins, interceptors, paging, and per-destination policies.
6. **Which items can be migrated as-is, and which require testing or redesign?** Every conclusion must have an evidence source, owner, and confidence level.

The inventory is complete when it has a clear snapshot timestamp, covers a sufficiently representative load window, each asset has an owner or an explicit unknown status, critical features are confirmed with application owners, and all gaps have an assigned person responsible. **Do not use "not seen in JMX" to conclude "unused".**

## 2. Scope and Evidence Sources

### 2.1. Collecting Across Multiple Layers

| Source | Data Collected | Limitations |
|---|---|---|
| Broker runtime / JMX / management API | Currently present destinations, connections, sessions, producers, consumers, subscriptions; runtime metrics and configuration | Snapshot only reflects the moment of capture; offline clients or GC'd destinations may not appear |
| Broker configuration | Connectors/acceptors, destination policies, address settings, security, plugins, bridges, persistence, HA | May differ from actual runtime configuration if the file is not the active running config |
| Application configuration / secret references | URL, protocol, destination name, client ID, prefetch, ACK, transaction, TLS, reconnect | May be overridden by environment variables or runtime configuration |
| Source code / dependency manifests | Destination creation APIs, selectors, message properties, custom converters, client library/version | Does not prove a code path is active or its usage frequency |
| Logs / metrics / tracing | Activity over time, producer/consumer errors, dynamic destinations, retries, DLQs, connection churn | Logs may be incomplete, sampled, or past retention |
| Application owners / operations | Business purpose, criticality, SLA, DR, replay, maintenance windows | Must be cross-checked against technical evidence |
| Network / firewall / DNS / load balancer | Endpoints, ports, NAT, routes, allowlists, TLS termination | Does not indicate JMS semantics or destinations inside the broker |

**Use a sufficiently long observation window.** A snapshot during off-peak hours will not detect consumers that only run at end-of-day, month-end batch schedules, or DR connections that only open during drills. Choose a window that at minimum covers critical business cycles; if there are weekly/monthly batches, observe or retain logs long enough to capture those cycles.

### 2.2. Distinguishing "Configured", "Active", and "Used by Business"

A destination may be:

- Declared in XML but never had a producer or consumer.
- Auto-created when a client connected, but actually a typo.
- Without a consumer at snapshot time, yet still holding a durable backlog.
- Associated with an active connection, yet producing no messages during the observation window.
- Receiving messages, but the application no longer has an owner or processing workflow.

Record status across each dimension:

| Status | Meaning |
|---|---|
| CONFIGURED | Found in configuration or deployment manifests |
| OBSERVED_ACTIVE | Has producer/consumer/traffic in the snapshot or observation window |
| OBSERVED_IDLE | Exists, but no traffic observed during the recorded window |
| PERSISTED_BACKLOG | Contains messages or durable subscription backlog |
| OWNER_CONFIRMED | Application owner confirmed purpose and responsibility |
| CANDIDATE_UNUSED | Evidence suggests unused, but deletion is not yet approved |
| UNKNOWN | Insufficient data to conclude |

Do not automatically delete `CANDIDATE_UNUSED`. A destination may be used on a schedule, during DR, or by an external client not yet included in the list.

## 3. Cataloging Brokers and Topology

Each broker instance requires a separate record, including nodes within the same HA pair or network of brokers.

| Field Group | Fields to Record |
|---|---|
| Identification | brokerId, brokerName, product, version/build, hostname, environment, region/zone, owner |
| Topology | Standalone/HA/cluster/network of brokers, primary/backup, node ID, failover endpoint, bridge/federation peer |
| Storage | Persistence adapter, data directory, KahaDB/mKahaDB/JDBC, database/schema, volume type, capacity and usage |
| Capacity | CPU/RAM limits, memory/store/temp limits, disk IOPS/latency, connection limit, message size limit |
| Runtime | Uptime, current connections, producer/consumer counts, enqueue/dequeue rate, backlog, paging/store pressure |
| Security | Authentication source, authorization plugin, user/role mapping, TLS/mTLS, certificate owner/expiry, secret reference |
| Operations | Startup config path, service/container identity, monitoring endpoint, log location, backup/restore owner, maintenance window |

For Classic, specify whether the broker uses KahaDB, mKahaDB, JDBC, or another persistence adapter. For target Artemis, storage has its own journal/paging model; **KahaDB and the Artemis journal are not formats whose data directories can be swapped directly**. Therefore, store size, message counts, backlogs, and retention requirements must be inventoried before choosing export/import or wire-level message transfer.

### 3.1. Recording Active Connectors/Acceptors

Classic typically declares transport connectors in the broker configuration. Example:

~~~xml
<transportConnectors>
    <transportConnector name="openwire"
        uri="tcp://0.0.0.0:61616"/>
    <transportConnector name="amqp"
        uri="amqp://0.0.0.0:5672"/>
    <transportConnector name="stomp"
        uri="stomp://0.0.0.0:61613"/>
    <transportConnector name="mqtt"
        uri="mqtt://0.0.0.0:1883"/>
</transportConnectors>
~~~

This is an illustrative example of connector types, **not a recommended configuration to drop into production**. Collect runtime connectors, URIs after property resolution, actual listening ports, and load balancer/firewall configurations. A transport connector may specify TLS, maximum connections, frame size, wire format, inactivity timeout, and other options that affect compatibility.

Artemis uses acceptors in the broker configuration; a single Netty acceptor can accept multiple protocols if enabled:

~~~xml
<acceptors>
    <acceptor name="legacy-openwire">
        tcp://0.0.0.0:61616?protocols=OPENWIRE
    </acceptor>
    <acceptor name="amqp">
        tcp://0.0.0.0:5672?protocols=AMQP
    </acceptor>
</acceptors>
~~~

In real XML configurations, acceptor URIs are often placed on a single line or inside CDATA as supported by the broker configuration parser. Do not assume port 61616 is always OpenWire only: Artemis can configure one acceptor to support multiple protocols. Record the allowed protocol list for each acceptor.

## 4. Inventorying Destinations

### 4.1. Destination Types to Find

| Type | Example / Characteristics | Why It Matters |
|---|---|---|
| Static Queue | orders.work | Point-to-point work, competing consumers |
| Dynamic Queue | Created on client request or via auto-create | May arise from tenants, app versions, or typos |
| Topic | orders.events | Fan-out to individual subscriptions |
| Durable Topic subscription | clientID + subscription name (JMS 1.1) | Retains backlog while subscriber is offline; needs identity mapping during migration |
| Shared durable subscription | Multiple consumers sharing a subscription | Must verify client API/provider support and scaling behavior |
| Temporary Queue/Topic | Request/reply, reply-to | Lifecycle bound to connection; cannot be treated like a static queue |
| Virtual Topic / Virtual Destination | VirtualTopic.Orders, consumer queues | Has naming conventions and routing different from plain queues/topics |
| Composite destination | One logical name routing to multiple destinations | One send may create multiple copies or fan-out |
| Advisory destination | ActiveMQ.Advisory.* | Applications may subscribe to broker/connection/consumer events |
| DLQ / expiry | ActiveMQ.DLQ, expiry destination, or per-queue DLQ | Holds data needing replay/reconciliation, may have dedicated policies |
| Scheduled destination/message | Messages with scheduled delivery properties | Delivery schedule may affect cutover timing |
| Bridge-created destination | Queue/topic serving a network connector | May hold copies or demand from another broker |

For Classic, list Queues, Topics, temporary queues/topics, and both active and inactive durable subscribers. For Artemis, record **addresses and queue bindings** separately: a single address can bind multiple queues, and queues have `ANYCAST` or `MULTICAST` routing types, filters, durability, auto-created/auto-delete flags, and their own attributes. Do not assume one queue row in Artemis always equals one Classic destination row.

### 4.2. Data Fields for Each Destination

Create one record per physical destination, not just per logical name:

| Field | Description |
|---|---|
| broker_id, environment | Owning broker and environment |
| destination_name, destination_type | Physical name and Queue/Topic/Temporary/Virtual/Advisory/DLQ |
| address_name, queue_name, routing_type | Corresponding fields when mapping to Artemis |
| configured, auto_created, temporary, durable | Creation source and lifecycle |
| owner_service, business_owner, technical_owner | Owning system and responsible contacts |
| purpose, criticality, SLA | Business meaning and importance |
| producers, consumers, consumer_groups | Applications and groups using it |
| selector, queue_filter, exclusive, max_consumers | Receipt conditions and consumer limits |
| message_count, in_flight, enqueue_rate, dequeue_rate | Snapshot and load trend |
| average_size, max_size, oldest_age, persistent_ratio | Data characteristics |
| TTL, scheduled, priority, message_group | Message delivery semantics |
| DLQ, expiry, redelivery_policy | Paths on failure/expiration |
| policy, memory_limit, store_usage, paging | Capacity behavior |
| evidence, observed_at, confidence | Evidence source and timestamp |

### 4.3. Record Traffic Over a Window, Not a Single Number

For important queues/topics, collect at minimum:

- Message count and in-flight count at multiple points in time.
- Enqueue/dequeue rates during peak hours, off-peak hours, and batch cycles.
- Average/p95/p99 message size if supported by applications or metrics.
- Persistent/non-persistent ratio.
- TTL/expiry count, scheduled count, DLQ rate.
- Consumer count, producer count, processing duration, redeliveries.
- Backlog oldest age and drain time when producers are paused.

Do not browse all message bodies just to gather size statistics. Use metrics/metadata, logs, or approved samples; payloads may contain personal information, secrets, or business data. A single `QueueSize` snapshot cannot tell you throughput or backlog age.

## 5. Inventorying Subscriptions and Consumer Identity

### 5.1. Durable Subscriptions

In JMS 1.1, a durable Topic subscription is identified by the pair `clientID` and `subscriptionName`. This pair must be recorded **exactly**, including letter casing if the broker treats them as distinct. For each subscription, capture:

- Source topic/address.
- `clientID`, subscription name, client library/version.
- Selector and `noLocal`, if present.
- Durable/shared vs. non-durable; active/inactive.
- Consumer group/service owner and replica count.
- Backlog, last active time, expiry/retention, message count.
- Who has permission to unsubscribe or change identity.

Do not just count Topics. One Topic can have multiple independent durable subscriptions, each holding a distinct backlog stream. In Artemis, a subscription queue is an internal queue bound to an address; during migration, each subscriber's identity and backlog must be mapped.

### 5.2. Virtual Topics and Consumer Queues

Classic Virtual Topics typically use the convention:

~~~text
Producer sends to: VirtualTopic.Orders

Consumer group Billing:
    Consumer.Billing.VirtualTopic.Orders

Consumer group Analytics:
    Consumer.Analytics.VirtualTopic.Orders
~~~

Each consumer group reads its own queue so replicas within the same group compete for messages, while separate groups receive independent copies. The inventory must record:

- Virtual Topic producer destination and related interceptors/configuration.
- Consumer prefix/wildcard, e.g., `Consumer.*.`
- Actual queues created for each group.
- Whether selector-aware behavior is enabled.
- Backlog and consumer count per group.
- Whether network connectors/bridges forward both the Topic and consumer queues.

Artemis can support Virtual Topic mapping via the OpenWire handler using `virtualTopicConsumerWildcards`, or applications can use shared subscriptions/FQQN. This is a **mapping decision that requires testing**, not a mechanical rename. For example, consumer queue `Consumer.A.VirtualTopic.Orders` can be mapped to FQQN `VirtualTopic.Orders::Consumer.A.VirtualTopic.Orders` when the appropriate wildcard is configured.

### 5.3. Temporary Destinations and Request/Reply

Temporary destinations often do not appear in configuration files because they are created at runtime. Locate them using:

- JMX/runtime destination MBeans across multiple timestamps.
- Source code calls to `createTemporaryQueue()` / `createTemporaryTopic()`.
- `JMSReplyTo` message properties.
- Correlation IDs, request timeouts, and client connection lifecycles.
- Logs during application reconnects/restarts.

Record whether the application keeps a `TemporaryQueue` across reconnects or recreates it per request, whether the reply consumer shares the same connection lifecycle, and whether bridges/network connectors need to forward temporary destinations. Do not blindly replace a temporary queue with a durable queue without understanding the request/reply semantics.

## 6. Inventorying Clients, Connections, Producers, and Consumers

### 6.1. Client Inventory

| Group | Fields to Record |
|---|---|
| Identity | Service/application, module, team owner, environment, deployed version |
| Client library | Artifact, version, `javax.jms` or `jakarta.jms`, framework/Spring version |
| Connection | Broker URL, protocol, endpoint, DNS alias, load balancer, TLS/mTLS |
| Credentials/Identity | `clientID`, username/role (do not record passwords), certificate subject/alias |
| Producer | Destination, delivery mode, async/sync send, transaction, batching, compression |
| Consumer | Destination/subscription, selector, ACK mode, transacted/XA, prefetch/credit |
| Recovery | Failover/reconnect URL, retry interval, max attempts, connection timeout |
| Behavior | Ordering/message group, idempotency, duplicate detection, TTL, priority, redelivery |
| Observed runtime | Connection count, sessions, producers, consumers, remote address, last seen |

A single process can open multiple JMS connections, and each connection can hold multiple sessions, producers, and consumers. Do not equate connection count with application instance count. Use `clientID`, username, remote address, session count, deployment metadata, and logs to group accurately.

### 6.2. ActiveMQ Classic: Read-Only JMX Sources

Classic typically registers a Broker MBean with the ObjectName:

~~~text
org.apache.activemq:type=Broker,brokerName=<broker-name>
~~~

`BrokerViewMBean` provides read methods for cataloging:

| Method | Data |
|---|---|
| `getQueues()` / `getTopics()` | ObjectNames of queues/topics |
| `getTemporaryQueues()` / `getTemporaryTopics()` | Temporary destinations |
| `getDurableTopicSubscribers()` | Active durable subscribers |
| `getInactiveDurableTopicSubscribers()` | Currently inactive durable subscribers |
| `getQueueSubscribers()` / `getTopicSubscribers()` | Registered consumers/subscribers |
| `getQueueProducers()` / `getTopicProducers()` | Producers attached to destinations |
| `getTransportConnectors()` | Connectors and runtime URIs |
| `getCurrentConnectionsCount()` / `getUptimeMillis()` | Overall broker state |

Destination MBeans follow the pattern:

~~~text
org.apache.activemq:type=Broker,brokerName=<broker-name>,destinationType=Queue,destinationName=<queue-name>
org.apache.activemq:type=Broker,brokerName=<broker-name>,destinationType=Topic,destinationName=<topic-name>
~~~

Read `QueueSize`, `EnqueueCount`, `DequeueCount`, `ConsumerCount`, `InFlightCount`, `ExpiredCount`, and `MemoryPercentUsage` where available. `QueueSize` is a queue metric; do not apply it as the backlog of all Topic subscriptions.

**Use only getters/attributes during inventory.** Do not invoke `purge`, `removeQueue`, `removeTopic`, `destroyDurableSubscriber`, `resetStatistics`, `stop`, or any state-mutating operations. Remote JMX is not enabled by default in many Classic configurations; if remote access is needed, use a secured endpoint and a read-only role.

### 6.3. Artemis: Management API and JMX

The Artemis management API provides useful read operations on `ActiveMQServerControl`:

| Operation | Purpose |
|---|---|
| `getQueueNames()` / `listQueues(...)` | Queue list and metadata |
| `listAddresses(...)` | Address, routing type, queue count |
| `listConnections(...)` | Connection ID, protocol, client ID, remote/local address |
| `listSessions(...)` | Session, user, protocol, consumer/producer count |
| `listConsumers(...)` | Consumer, queue/address, selector/filter, protocol, client ID |
| `listProducers(...)` | Producer, address/destination, protocol, client ID |
| `getVersion()` / broker attributes | Version and server info |

The MBean server typically uses the `org.apache.activemq.artemis` domain. The `QueueControl` ObjectName has the form:

~~~text
org.apache.activemq.artemis:broker=<brokerName>,component=addresses,address="<address>",subcomponent=queues,routing-type="anycast",queue="<queue>"
~~~

For multicast queues, `routing-type` is `multicast`. Actual ObjectNames should be constructed/read via the management API or `ObjectNameBuilder`; take care to escape address/queue names containing special characters.

Methods like `listConnections`, `listQueues`, `listConsumers`, and `listProducers` can filter by protocol, address, queue, `clientID`, user, or remote address depending on the operation. Record `page`/`pageSize` as well to avoid incomplete snapshots when lists are large.

A `view` role is appropriate for read queries; do not grant `manage`/`edit` just to collect the baseline. The management API also exposes `removeMessages`, `moveMessages`, `destroyQueue`, `pause`, `disable`, and counter reset operations; **do not use them during the inventory phase**.

## 7. Inventorying Protocols and Transports

### 7.1. Protocols to Identify

| Protocol/Transport | What to Record | What to Verify on Migration |
|---|---|---|
| OpenWire | Classic client version, wire format, transport URI, prefetch, failover, advisory | Artemis has an OpenWire protocol handler; client compatibility does not prove all features/behaviors match Classic |
| AMQP | Version (typically AMQP 1.0), client library, link/settlement, address mapping | Artemis supports AMQP 1.0; verify settlement, dynamic nodes, durable links, and routing mapping |
| STOMP | Version 1.0/1.1/1.2, subscription headers, ACK mode, destination prefix | Verify queue/topic mapping, receipts, ACK/NACK, virtual host, and WebSocket |
| MQTT | 3.1/3.1.1/5.0, QoS, retained messages, clean session/start, client ID | Version and retained/session semantics must be tested per client/broker |
| WebSocket | STOMP/MQTT/AMQP client, path, proxy, TLS termination | Artemis Netty transport can handle WebSocket for supported protocols; dedicated Classic connectors may need changes |
| VM/In-VM | Embedded broker, classloader, process boundary | Classic `vm` is tied to OpenWire; Artemis InVM uses a different transport model |
| HTTP/OpenWire tunnel | URL, servlet/proxy, client options | No default one-to-one mapping to an Artemis acceptor |
| Core | Native Artemis protocol | Used directly only by Artemis Core clients |

Artemis supports Core, OpenWire, AMQP 1.0, MQTT, and STOMP; protocol modules and the `protocols` parameter on the acceptor determine which protocols are enabled. According to OpenWire documentation, ActiveMQ 5.12.x+ OpenWire client libraries can connect directly to Artemis. Nevertheless, inventory the **exact actual versions** and test the features used by applications.

### 7.2. Connector/Acceptor Differences to Map

| Classic | Artemis | Items to Verify |
|---|---|---|
| OpenWire connector | Netty acceptor `protocols=OPENWIRE` | Frame size, inactivity timeout, reconnect, TLS |
| AMQP connector | Acceptor `protocols=AMQP` | AMQP 1.0 client and settlement |
| STOMP connector | Acceptor `protocols=STOMP` | Destination mapping and ACK semantics |
| MQTT connector | Acceptor `protocols=MQTT` | MQTT version, QoS, retained/session |
| `vm://` | InVM transport | Embedded broker lifecycle and protocol |
| Dedicated NIO transport | Netty non-blocking transport | No equivalent TCP/NIO toggle in the same way |
| WebSocket connector | Netty TCP acceptor with WebSocket detection for supported protocols | Reverse proxy, path, TLS, and protocol support |
| OpenWire-based HTTP transport | No direct equivalent mapping in the migration guide | Redesign endpoint/client alternative |

Example of an Artemis acceptor enabling OpenWire only:

~~~xml
<acceptors>
    <acceptor name="openwire">
        tcp://0.0.0.0:61616?protocols=OPENWIRE
    </acceptor>
</acceptors>
~~~

Do not enable all protocols on the same port just for convenience. Enable only the protocols confirmed as needed by the inventory; document firewall, TLS, authentication, and authorization per endpoint.

### 7.3. API Namespace and Client Libraries

JMS/Jakarta Messaging is a standard API, **not a wire protocol**. For each application, record:

- `javax.jms` (JMS 2.0 or earlier versions).
- `jakarta.jms` (Jakarta Messaging 3.0/3.1).
- ActiveMQ Classic client artifact/version.
- Artemis Core JMS/Jakarta client artifact/version.
- Spring JMS/`JmsTemplate`/listener container version and converters.
- Other frameworks, JCA resource adapters, or application server modules.

Keeping the Classic OpenWire client initially can reduce application changes, while switching to the Artemis client/Jakarta API is a separate workstream. Do not upgrade namespaces or swap client JARs simultaneously with the broker cutover without a compatibility test matrix.

## 8. Inventorying Features and Semantics Applications Depend On

Knowing "the broker supports a feature" is not enough. Record **which application uses it, on which destination, with what actual configuration, and how to verify it**.

| Group | Features to Inventory | Evidence / Watchpoints |
|---|---|---|
| Routing | Queue, Topic, ANYCAST/MULTICAST, Virtual Topic, Composite Destination, wildcards | Destination APIs, XML, address bindings, consumer queue conventions |
| Subscription | Durable, shared durable, retroactive, selector, noLocal | clientID, subscription name, selector, backlog, and lifecycle |
| Delivery | ACK mode, transacted session, XA/JTA, optimized ACK, prefetch/credit | Client URI, listener container, transaction manager, retry/rollback |
| Ordering | Message group, exclusive consumer, consumer priority, total ordering assumptions | `JMSXGroupID`, group buckets, consumer count, retry behavior |
| Scheduling | Delay, scheduled delivery, TTL, expiry, priority | Message properties, scheduler store, expiry policy |
| Failure | Redelivery policy, DLQ, poison ACK, max redeliveries, expiry destination | Per-destination policy, retry counts, DLQ owner, and replay runbook |
| Flow control | Producer flow control, memory limit, cursor/paging, large message, slow consumer | Destination policy, system usage, paging threshold, payload size |
| Persistence | Persistent/non-persistent, KahaDB/mKahaDB/JDBC, journal, sync | Durability requirements, backup/restore, volume, recovery time |
| HA/scale | Master/slave, shared store, replication, network of brokers, cluster, federation | Topology, split brain/fencing, bridge direction, client failover |
| Security | Authentication, authorization, TLS/mTLS, LDAP/JAAS, serialization trust | Users/roles, destination ACLs, certificates, plugins, trusted packages |
| Broker extensions | Plugins, interceptors, transformers, scheduler, advisories, management notifications | Class/JAR, config entry, startup order, custom code owner |
| Message contract | Text/Bytes/Object/Map/Stream message, properties, schema, compression | Payload format, Java class serialization, headers, and producer/consumer compatibility |

### 8.1. Advisories and Management Notifications

Classic provides advisory destinations (e.g., `ActiveMQ.Advisory.*`) to notify of events regarding connections, consumers, producers, destinations, and the broker. An application may subscribe to advisories to auto-provision resources or synchronize state.

Artemis has management notifications and a management API; semantics, event types, property names, and permissions to receive notifications differ. Document every advisory destination being subscribed to, its selector, client owner, and downstream action. Do not assume Classic advisories automatically translate into Artemis notifications with identical payloads.

### 8.2. Message Groups and Ordering

Record:

- Whether `JMSXGroupID` is used, and any rules governing group values.
- Whether message groups are used to preserve ordering per order/customer/key or merely for load balancing.
- Any exclusive consumers, consumer priorities, or custom dispatch policies.
- Whether the application assumes queue-wide total ordering or only per-group ordering.
- During redelivery/failover, what ordering guarantees are mandatory.

Artemis supports message grouping and corresponding attributes, but exact mapping and configuration must be verified. A test checking "two messages arrive in order" on a single consumer is insufficient to prove ordering under multiple consumers, rollbacks, and failover.

### 8.3. Prefetch, Credits, and ACK

Classic clients typically configure prefetch per destination/consumer; Artemis uses consumer credits/window sizes and has corresponding options, but raw numbers should not be copied blindly without measurement. Record:

- Current prefetch/credit per consumer type.
- ACK mode (`AUTO_ACKNOWLEDGE`, `CLIENT_ACKNOWLEDGE`, `DUPS_OK_ACKNOWLEDGE`, transacted).
- Transaction batch size, commit interval, XA branch usage.
- Listener concurrency and consumer/instance count.
- Message size and processing latency.
- Redelivery delay, max attempts, and DLQ policy.

These variables determine in-flight message counts, fairness, memory pressure, throughput, and drain time; they often matter more than destination names.

### 8.4. Plugins, Interceptors, and Custom Code

Inspect plugin/interceptor configurations in the broker XML and inventory all custom JARs:

- Destination interceptors / Virtual Destination interceptors.
- Broker plugins, authorization plugins, authentication plugins.
- Message transformers, logging/statistics plugins.
- Network bridge filters, custom discovery, scheduler extensions.
- Spring/JCA resource adapters, custom connection factory wrappers.

Record class names, JAR checksums/versions, build sources, owners, initialization configs, side effects, and external dependencies. If a plugin has no source code or no longer has an owner, flag it as high risk; do not assume Artemis has a drop-in replacement just because a concept shares a similar name.

## 9. Broker Configuration to Read for Runtime Cross-Checking

### 9.1. ActiveMQ Classic

In the configuration files used by the running service, find and record:

| Component | Related Configuration |
|---|---|
| Broker identity/runtime | `brokerName`, `useJmx`, `persistent`, `scheduler` |
| Storage | `persistenceAdapter`, KahaDB/mKahaDB/JDBC, data directory |
| Destinations | `destinations`, `destinationPolicy`, policy map, destination options |
| Transport | `transportConnectors`, SSL context, frame size, inactivity |
| Bridge/cluster | `networkConnectors`, discovery, network TTL, conduit subscriptions |
| Security | plugins, authentication, authorization, `authorizationMap`, LDAP/JAAS |
| Resource limits | `systemUsage`, memory/store/temp limits, cursor/pending policy |
| Extensions | destination interceptors, broker plugins, custom classpath |
| Advisory/temporary | advisory support, temp destination policy, GC inactive destinations |

Do not just grep a single `activemq.xml` file: configurations can import other files, use environment placeholders, Spring/XBean beans, or command-line overrides. Record the resolved runtime values from the running broker whenever possible.

### 9.2. Target Artemis: Configuration Areas to Map

When cross-referencing, identify the corresponding areas in `broker.xml`/bootstrap:

| Group | Artemis Configuration Area |
|---|---|
| Broker identity | `broker-name`, instance/data directory |
| Address/queue | `addresses`, `anycast`/`multicast`, queue filters |
| Policy | `address-settings`, auto-create/delete, max-size, dead-letter, expiry |
| Protocol | `acceptors`, protocol modules, `connectors` |
| Security | `security-settings`, role mapping, authentication manager |
| Cluster/bridge | `cluster-connections`, `bridges`, `diverts`, `federation` |
| HA | `ha-policy`, replication/shared-store, quorum/fencing |
| Storage | journal, bindings, paging, large messages, JDBC if used |
| Resource | `global-max-size`, paging, disk limits, thread/connection limits |
| Management | JMX, management address, RBAC, Web Console/Jolokia |

This is a list of areas to compare, not a complete configuration for a new broker. Do not generate an Artemis configuration solely from the inventory; evaluate each semantic and test before locking target values.

## 10. Inventory Templates for Spreadsheets/CSVs

Split the data into normalized tables with foreign keys rather than a single file with hundreds of columns and repeated broker info.

### 10.1. brokers.csv

~~~csv
broker_id,product,version,environment,host,region,ha_mode,storage_adapter,data_location,owner,snapshot_at
classic-prod-a,ActiveMQ Classic,5.x,production,mq-a,ap-southeast,shared-store,KahaDB,/data/activemq,platform-team,2026-11-17T10:00:00Z
~~~

The row above is a hypothetical example. Do not copy these hostnames, paths, or versions as real values.

### 10.2. destinations.csv

~~~csv
broker_id,name,type,address,routing_type,durable,temporary,configured,auto_created,owner_service,criticality,producer_count,consumer_count,message_count,in_flight,enqueue_rate,dequeue_rate,avg_message_bytes,ttl_policy,dlq,expiry,evidence,confidence
classic-prod-a,orders.work,Queue,,,true,false,true,false,order-service,critical,,,,,,,,,orders.dlq,,JMX+config,high
~~~

In actual files, do not leave fields blank without explanation: use `unknown`, `not_applicable`, or a `notes` column per your team's schema. Do not assign `ANYCAST` to a Classic destination; `routing_type` is an Artemis mapping field.

### 10.3. subscriptions.csv

~~~csv
broker_id,topic,subscription_type,client_id,subscription_name,selector,no_local,active,consumer_count,backlog,owner_service,last_seen,evidence
classic-prod-a,orders.events,durable,billing-prod,billing-v1,,false,false,0,12000,billing-service,2026-11-16T23:00:00Z,JMX
~~~

### 10.4. clients.csv

~~~csv
client_ref,service,owner,client_library,client_version,api_namespace,protocol,endpoint,client_id,ack_mode,transacted,prefetch_or_credit,tls,failover_uri_ref,last_seen,destinations,evidence
order-worker,order-service,orders-team,activemq-client,5.x,javax.jms,OpenWire,tcp://broker.example:61616,order-worker-prod,SESSION_TRANSACTED,true,100,true,secret-config-ref,2026-11-17T09:55:00Z,orders.work,config+JMX
~~~

Never record passwords, tokens, private keys, full secret URIs, or real payloads in the inventory. Use references to an authorized secret manager/secret key name.

### 10.5. features.csv

~~~csv
feature_id,service,destination,feature,configured,observed,criticality,artemis_mapping,verification_status,evidence,owner
F-001,billing,orders.events,durable_topic_subscription,true,true,high,subscription_queue,needs_test,JMX+source,billing-team
F-002,order-service,VirtualTopic.Orders,virtual_topic,true,true,high,virtual_topic_openwire_or_fqqn,needs_test,broker-config+source,orders-team
~~~

The `needs_test` status is intentional: the inventory captures the current state and candidate mapping, not compatibility sign-off.

## 11. Read-Only Collection Runbook

### W0 — Lock Scope and Snapshots

1. List all broker instances, HA peers, cluster/network connectors, regions, and environments.
2. Select an observation window covering peak hours, batches, monthly schedules, and DR drills.
3. Record UTC timestamps, versions, uptime, config revisions, and collection tools.
4. Request **read-only** JMX/management permissions; do not use admin credentials to run test consumers/producers.

### W1 — Collect Deployed Configuration

1. Save checksummed copies of active broker configurations and imported files.
2. Resolve connector/acceptor URIs, placeholders, TLS references, plugin classes, and security policies.
3. Collect dependency manifests/client configs from each service owner.
4. Record unreadable configs or values stored only in a secret manager as gaps; do not guess values.

### W2 — Capture Runtime Snapshots

**Classic:** Use `BrokerView` MBean to list queues/topics/temp destinations/durable subscribers; pull destination/connection MBeans and required getters. Record uptime to detect broker restarts between snapshots.

**Artemis:** Use `ActiveMQServerControl` to list addresses, queues, connections, sessions, consumers, and producers; use `QueueControl` to read queue attributes and counts. For large lists, use filters/pagination and record fetched page counts.

**Do not browse all message bodies or run data-mutating operations.** If payload/schema verification is needed, get approval and use masked/sanitized samples in an appropriate environment.

### W3 — Cross-Check with Applications

1. Group connections by `clientID`, protocol, user, remote address, session count, and service owner.
2. Compare runtime destinations against config/source code to find dynamic destinations, typos, and ownerless resources.
3. Ask owners about batch/DR/seasonal consumers missing from snapshots.
4. Verify selectors, durable subscriptions, `JMSReplyTo`, message groups, transactions, retries, and redelivery.
5. Record each feature in `features.csv` with concrete evidence.

### W4 — Review Completeness

1. Reconcile total connection/session/producer/consumer counts against dashboards and logs.
2. Check active and inactive queues/topics/durable subscriptions.
3. Inspect bridges, advisories, DLQs, expiry, scheduler, temporary destinations, and plugins.
4. Ensure every critical destination has an owner, SLA, retention, backlog, and replay procedure.
5. Document gaps and owners responsible for closing them; do not mark `compatible` without tests.

## 12. Classifying Criticality and Migration Gaps

Not all destinations carry the same risk. Assign criticality by business impact, not by message count.

| Level | Example Criteria | Inventory Requirements |
|---|---|---|
| Critical | Payments, orders, XA transactions, data requiring retention/replay | Clear owner, volume/rate/backlog, durability, DLQ, transactions, ordering, and test plan |
| High | Cross-system integration events, inventory, billing projections | Subscriptions/consumer groups, idempotency, TTL, redelivery, replay |
| Medium | Notifications, reporting, retryable async jobs | Owner, retention, retry, throughput, and dependencies |
| Low | Regenerable telemetry/cache events | Confirm loss tolerance, expiry, and policy |

### 12.1. Mapping Assessment Statuses

Each feature/destination is classified as:

- `DIRECT_CANDIDATE`: semantics have a clear mapping and no special dependencies observed; still requires testing.
- `CONFIG_REQUIRED`: Artemis requires corresponding address, queue, acceptor, policy, or plugin configuration.
- `CLIENT_CHANGE`: requires changing client library, URI, API namespace, or subscription code.
- `REDESIGN`: fundamentally different model, e.g., exclusive durable subscriber to shared subscription/queue model.
- `CUSTOM_EXTENSION`: relies on a plugin/interceptor that must be ported or replaced.
- `UNSUPPORTED_OR_NO_EQUIVALENT`: no suitable mapping found; must decide to remove or redesign.
- `UNKNOWN`: insufficient evidence.

Do not mark `DIRECT_CANDIDATE` merely because Artemis accepts a TCP connection from the client. A successful connection does not verify selector, transaction, ordering, advisory, prefetch, DLQ, or redelivery semantics.

### 12.2. Differences That Must Become Test Questions

| Classic Current State | What to Verify on Artemis |
|---|---|
| KahaDB/mKahaDB | Export/import or wire migration; cannot use data directory directly |
| First-class Queue/Topic | Address + queue + `ANYCAST`/`MULTICAST` mapping |
| Durable Topic subscriber | Subscription queue, identity, and shared subscription strategy |
| Virtual Topic | OpenWire wildcard mapping, FQQN, or JMS shared subscription |
| Advisory topics | Management notifications or alternative event mechanism |
| Network of brokers | Cluster/federation/bridge; verify topology, duplicates, and routing |
| VM/HTTP/NIO connector | InVM/Netty or endpoint redesign |
| Destination policy/cursor | Address settings, paging, max-size, flow control |
| Prefetch/optimized ACK | Client credit/ack batching and throughput/fairness impact |
| Plugin/interceptor | Corresponding Artemis feature or custom extension |
| `javax.jms` client | Jakarta API/client artifact if needed; or keep OpenWire client initially |

## 13. Consolidated Example: Inventorying an Order Events Flow

Suppose a system has:

- Producer `Order Service` sending to `VirtualTopic.Orders`.
- `Billing` consuming queue `Consumer.Billing.VirtualTopic.Orders`.
- `Analytics` consuming queue `Consumer.Analytics.VirtualTopic.Orders`.
- A batch consumer with a legacy durable Topic subscription.
- Another application using an OpenWire client, while warehouse devices publish over MQTT.

The inventory must create separate records:

1. Logical destination `VirtualTopic.Orders` (Topic/Virtual Topic).
2. `Billing` and `Analytics` consumer queues, each with its own backlog, selector, policy, and owner.
3. The batch consumer's durable subscription with its `clientID`/subscription name pair.
4. OpenWire client record including library/version, URI, prefetch, ACK/transactions, and failover.
5. MQTT client group including protocol version, QoS, client ID, clean session/start, retained messages, and endpoint.
6. Bridge/network connector if queues/topics are forwarded across brokers.

Target Artemis may need a multicast address and corresponding subscription queues, or Virtual Topic OpenWire mapping to retain legacy clients. However, if the batch consumer relies on an exclusive durable subscription, the team must decide whether to move to a shared subscription/queue or keep an exclusive consumer. If MQTT retained/session semantics are used, they must be tested separately; do not treat it as a JMS Topic just because both fan out.

| Current State | Candidate Mapping | Evidence Required Before Sign-Off |
|---|---|---|
| `VirtualTopic.Orders` | Artemis multicast address | OpenWire/JMS producer and each subscriber receive the right copies |
| `Consumer.Billing.VirtualTopic.Orders` | Subscription queue or Virtual Topic FQQN mapping | Billing replicas compete within the same group; backlog is not duplicated |
| `Consumer.Analytics.VirtualTopic.Orders` | Independent multicast queue | Analytics receives all messages, not consumed by the Billing queue |
| Durable batch subscriber | Durable subscription queue/shared subscription | Offline backlog, identity, selector, and reconnect |
| MQTT warehouse client | Artemis MQTT acceptor | QoS, retained, session expiry/clean start, and client ID |

This is a **candidate map for verification**, not an accepted target configuration.

## 14. Inventory Completion Checklist

- [ ] All broker instances, HA peers, network connectors/bridges, clusters/federations, and environments have owners.
- [ ] Destinations including queues, topics, temporary, dynamic, Virtual/Composite, advisories, DLQs, expiry, and scheduled are inventoried.
- [ ] Artemis target mappings record address, queue, routing type, filter, durability, and auto-create behavior separately.
- [ ] Durable/shared subscriptions include `clientID`, subscription name, selector, active/inactive status, backlog, and owner.
- [ ] Virtual Topic consumer queues, prefixes/wildcards, and network bridge behavior are documented.
- [ ] Client inventory includes library/version, `javax.jms`/`jakarta.jms`, protocol, endpoint, client ID, TLS, ACK, transaction, prefetch/credit, and reconnect.
- [ ] Protocol inventory covers OpenWire, AMQP, STOMP, MQTT, WebSocket, VM/InVM, HTTP-based transports, and Core if present.
- [ ] Delivery, ordering, scheduler, TTL, redelivery, DLQ, flow control, paging, persistence, HA, plugins, and advisory features are cross-checked.
- [ ] Metrics are captured over a representative window with timestamps, uptime, peak/off-peak/batch/DR; not a single snapshot.
- [ ] Runtime configuration is cross-checked against source code, app config, logs, network, and owner confirmation.
- [ ] Every critical asset has a business owner, technical owner, SLA, retention, replay procedure, and mapping status.
- [ ] Gaps are recorded as `UNKNOWN`/`needs_test` with an assigned owner; never assumed unused.
- [ ] No broker state mutations, message purges, counter resets, or test consumers/producers were run on production during the read-only inventory phase.

**Conclusion:** Pre-migration inventory is about reconstructing the **actual usage picture**, not just copying a list of destinations. Connect destinations with subscriptions, clients, protocols, features, data, and owners; cross-check runtime against config and source code across a representative load window. A solid baseline shows where OpenWire clients can be kept, where Artemis needs configuration, where clients/APIs must change, and where redesign is required. Every mapping still requires compatibility testing before being considered safe.

## Official Documentation

1. [Apache Artemis Migration Guide — Preface](https://artemis.apache.org/components/artemis/migration-documentation/preface.html): scope of broker migration from ActiveMQ 5.x and OpenWire client assumptions.
2. [Apache Artemis Migration Guide — Key Differences](https://artemis.apache.org/components/artemis/migration-documentation/key-differences.html): storage, paging, and addressing/routing differences between Classic and Artemis.
3. [Apache Artemis — Protocols and Interoperability](https://artemis.apache.org/components/artemis/documentation/latest/protocols-interoperability.html): protocol modules, OpenWire, AMQP, MQTT, STOMP, Core, and acceptor protocol lists.
4. [Apache Artemis Migration Guide — Connectors](https://artemis.apache.org/components/artemis/migration-documentation/connectors.html): Classic transport connectors vs. Artemis acceptors, VM/InVM, NIO, WebSocket, and HTTP mapping.
5. [Apache Artemis Migration Guide — Virtual Topics](https://artemis.apache.org/components/artemis/migration-documentation/VirtualTopics.html): Virtual Topics, durable subscriptions, shared subscriptions, and FQQN mapping.
6. [Apache Artemis — Management](https://artemis.apache.org/components/artemis/documentation/latest/management.html): `ActiveMQServerControl`, listing queues/addresses/connections/sessions/consumers/producers, `QueueControl`, and JMX.
7. [ActiveMQ Classic — JMX](https://activemq.apache.org/components/classic/documentation/jmx): `BrokerView`, destination/connection MBeans, and JMX access control.
8. [ActiveMQ Classic — BrokerViewMBean API](https://activemq.apache.org/components/classic/documentation/maven/apidocs/org/apache/activemq/broker/jmx/BrokerViewMBean.html): getters for queues/topics, temporary destinations, durable subscribers, producers, and consumers.
9. [Apache Artemis Migration Guide — Message Store Migration](https://artemis.apache.org/components/artemis/migration-documentation/message-store.html): exporting KahaDB/mKahaDB to Artemis exchange format and Virtual Topic mapping notes.

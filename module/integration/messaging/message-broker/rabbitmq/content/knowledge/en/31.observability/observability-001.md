# Reading Metrics at Node, Connection, Channel, and Queue Levels

RabbitMQ can show **Running** status, low server CPU, and an open AMQP port, while users still complain that order events arrive late. The root cause may lie in a **node's disk alarm**, a **blocked publisher connection**, a **channel with thousands of unconfirmed publishes**, or a **queue that has delivered many messages without consumer ACKs**. These four phenomena have different inspection methods and remediation paths; looking solely at the line "Messages: 10,000" in the UI is not enough to decide whether to add more consumers or upgrade the broker.

This lesson belongs to the **Observability** chapter of the RabbitMQ module. We will read metrics in the order **node → connection → channel → queue**, combining the **Management UI, HTTP API, `rabbitmqctl`/`rabbitmq-diagnostics`, the `rabbitmq_prometheus` plugin, PromQL, and Java/Spring AMQP telemetry**. Each layer will be explained according to the real-world relationship among publisher, exchange, binding, queue, and consumer, including publisher confirms, consumer acknowledgements, retries, dead-letter queues, quorum queues, and cluster failover.

Key principle: **a metric is a measurement of behavior, not a conclusion about root cause**. For example, `messages_unacknowledged=500` indicates that 500 deliveries have been dispatched by the broker and not yet ACKed—it **does not by itself prove the consumer is dead**: the consumer might be processing a slow batch, stuck on a database call, or configured with an overly high prefetch. We must correlate state across layers to gather evidence.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **node**, **connection**, **channel**, and **queue**, and understand what metrics at each level measure.
2. Use UI/CLI/API to find memory alarms, disk alarms, file descriptors, sockets, and schedulers, and relate them to publisher backpressure.
3. Read connection and channel counts, `running/flow/blocked/blocking` states, churn rates, and signs of connection leaks.
4. Understand how `messages_unconfirmed` on a **publisher channel** differs from `messages_unacknowledged` on a **consumer channel/queue**.
5. Interpret `messages_ready`, `messages_unacknowledged`, `messages`, consumers, redeliveries, consumer capacity, and message rates.
6. Configure the Prometheus plugin, and distinguish `/metrics`, `/metrics/per-object`, and `/metrics/detailed` along with cardinality risks.
7. Write PromQL queries for backlog, ACK/redelivery rates, connection/channel churn, and node resource pressure without double-counting cluster-wide metrics.
8. Build an evidence-based dashboard/alert setup, and practice reproducing and resolving a stalled queue in a lab.
9. Combine broker metrics with **Spring Boot/Micrometer** and business data to verify whether messages have actually been processed.

## 2. Observability Hierarchy: What Lives Where?

```mermaid
flowchart TB
    subgraph C["RabbitMQ cluster"]
        subgraph N1["Node mq-a"]
            CO1["TCP/AMQP connection A"]
            CH1["Publisher channel #1"]
            CH2["Consumer channel #2"]
            CO1 --> CH1
            CO1 --> CH2
        end
        subgraph N2["Node mq-b"]
            CO2["AMQP connection B"]
            CH3["Consumer channel #3"]
            CO2 --> CH3
        end
        EX["Exchange orders.events"]
        Q["Queue orders.created.q"]
    end
    APP["Java/Spring Boot publisher"] --> CO1
    CH1 -->|"basic.publish, confirm"| EX
    EX -->|"routing via binding"| Q
    Q -->|"basic.deliver"| CH2
    Q -->|"basic.deliver"| CH3
    CH2 -->|"basic.ack/nack"| Q
    CH3 -->|"basic.ack/nack"| Q
```

A **node** is a RabbitMQ server process (Erlang VM). A **connection** is an AMQP/TCP connection from a client to a node, containing multiple virtual **channels**. Publishers and consumers perform most AMQP operations over channels. A **queue** stores message/delivery state and may have a leader and replicas across different nodes. A **cluster** can provide a shared namespace for nodes, though whether a queue is replicated depends on the queue type.

| Level | Characteristic Metrics | What Does It Answer? | What Does It NOT Answer? |
|---|---|---|---|
| **Node** | Memory used/limit, disk free/limit, alarm, FD/socket, scheduler, inter-node links | Is the node at risk of resource exhaustion or unable to handle traffic? | Did a consumer commit an order to the DB? |
| **Connection** | Count, state, channels per connection, bytes/packets, open/close churn, blocked | Which client/service is connected and whether it is experiencing backpressure? | Was a specific message routed to the right queue? |
| **Channel** | Consumer count, prefetch, unacked, unconfirmed, publish/ack/redelivery counters | Is the publish channel waiting for confirms or is the consumer holding deliveries? | Where is the entire queue backlog located? |
| **Queue** | Ready, unacked, consumers, delivery/ACK rate, capacity, bytes, quorum status | Are messages queued, in flight, or missing consumers? | Has the business side effect definitely committed? |
| **Application** | Confirm latency, outbox/inbox, handler duration, retries, business errors | Was the event processed end-to-end? | Does the node have enough free disk to keep running? |

**Investigation flow:** start with an overview dashboard to spot **anomalies**, then drill down into node → connection/channel → queue → application logs/DB by timestamp and vhost. You do not necessarily need to inspect all four levels every time; select the layers relevant to the symptom.

## 3. Gauge, Counter, and Rate: Read the Units First

| Type | Examples | How to Read | Common Mistakes |
|---|---|---|---|
| **Gauge** | Open connections, messages ready, free disk bytes | Snapshot at scrape time | Using `rate()` on queue depth and calling it the publish rate |
| **Counter** | Total channels opened, messages acked, redelivered | Increases with activity; can reset on node restart | Comparing absolute counter values across two nodes with different uptimes |
| **Rate** | `rate(counter[5m])` messages/s | Average per-second change over a window | Comparing a one-minute peak against a one-hour average and concluding an error |
| **Histogram/Timer** | App-side confirm duration p95/p99, handler processing latency | Latency distribution | Using an average that hides tail latency |
| **State** | `running`/`blocked`/`flow`, `mem_alarm=true` | Current operational state | Treating it as a message count |

An example snapshot:

```text
Queue orders.created.q
  messages_ready          = 800
  messages_unacknowledged = 200
  messages                = 1000
  consumers               = 4

In the same snapshot:
  total ≈ ready + unacknowledged = 1000
```

This only tells you that **800 messages are waiting to be delivered** and **200 deliveries have been dispatched but not yet ACKed**. It does not say that 800 new messages were published in the last minute, nor that 200 messages "failed".

### Counter Resets and Observation Windows

Prometheus `rate(counter[5m])` handles counter resets better than manually taking the difference between two samples. The time window must be long enough relative to the scrape interval; typically the window is at least **4 times the scrape interval**. If scraping every 30 seconds, a `[5m]` window is a reasonable starting point for trends, though it will not accurately represent every short burst.

Do not subtract the total of all "messages delivered" from "messages published" to infer an absolute backlog: a single publish may route to multiple queues, and there may be redeliveries, rejects, TTLs, DLXs, or differing consumer ACKs.

## 4. Choosing Collection and Visualization Tools

| Tool | Best For | Limitations to Know |
|---|---|---|
| **RabbitMQ Management UI** | Quick investigation by node, connection, channel, queue, and message rates | Recent data only; not designed for long-term metric storage |
| **Management HTTP API** | Scripting/troubleshooting, fetching specific JSON objects | Querying large lists or polling too frequently increases management overhead |
| **`rabbitmqctl`/`rabbitmq-diagnostics`** | Point-in-time reads, troubleshooting when UI fails, checking alarms/cluster | Does not replace long-term time series; CLI requires permissions/Erlang cookie |
| **`rabbitmq_prometheus`** | Production time-series metrics, Prometheus + Grafana + Alertmanager | Requires designing scrape targets/labels/families and avoiding high cardinality |
| **OS/host exporters** | CPU, iowait, filesystem, network, OS OOM | Does not show ACK/message state on its own |
| **App Micrometer/OTel** | Confirm latency, retries, handler duration, outbox lag, business outcomes | Does not replace node RAM/disk metrics |

RabbitMQ recommends Prometheus/Grafana for production monitoring and using the Management UI as an **exploration/troubleshooting** tool rather than a long-term metrics store.

### HTTP Endpoints Map

```text
RabbitMQ Management plugin (typically port 15672):
  GET /api/overview                 -> cluster overview
  GET /api/nodes                    -> per-node metrics
  GET /api/nodes/{node}             -> specific node
  GET /api/connections              -> connections
  GET /api/channels                 -> channels
  GET /api/queues/{vhost}/{name}    -> specific queue

rabbitmq_prometheus plugin (typically port 15692):
  GET /metrics                      -> default node-aggregated metrics
  GET /metrics/per-object           -> all per-object metrics (can be very heavy)
  GET /metrics/detailed?family=...  -> only requested detailed families
  GET /metrics/memory-breakdown     -> memory breakdown, relatively expensive
```

**Important for vhost `/`:** in the Management API, the vhost must be URL-encoded as `%2F`, e.g., `/api/queues/%2F/orders.created.q`. The RabbitMQ Prometheus plugin is a **separate endpoint**, not `/api/metrics` on Management.

## 5. Node Level — Memory Usage and High Watermark

In the Management UI, open **Nodes** to inspect each node; via HTTP API:

```bash
# Monitoring account with appropriate Management API permissions.
# -u username makes curl prompt for password when ':' is omitted.
curl --user monitor_reader \
  "http://127.0.0.1:15672/api/nodes"
```

Node JSON typically includes:

| JSON Field | Meaning | Signs to Watch |
|---|---|---|
| `mem_used` | Memory used by the RabbitMQ node (bytes) | Approaching `mem_limit` |
| `mem_limit` | Memory high watermark | Not the remaining free machine RAM |
| `mem_alarm` | Whether the node is raising a memory alarm | Publisher connections may be blocked |
| `disk_free` | Available disk space per node/filesystem | Continuously dropping; check disk low watermark |
| `disk_free_limit` | Minimum free disk threshold | Disk alarm when free space is low |
| `disk_free_alarm` | Active disk alarm | Producer backpressure |
| `fd_used` / `fd_total` | File descriptors used/limit | Exhausting FDs prevents accepting connections |
| `proc_used` / `proc_total` | Erlang processes used/limit | Large numbers of channels/queues/connections affect this |
| `run_queue` | Work waiting for Erlang schedulers | Abnormal CPU/scheduler load |
| `gc_num` | Erlang GC runs | Rate increases with memory/runtime pressure |

**Do not equate `mem_limit` with physical RAM**. The high watermark is typically configured as a ratio or absolute value, while reported memory is calculated by the Erlang VM/allocator/RabbitMQ. Check OS memory/cgroup and Linux OOM signals separately. In containers/Kubernetes, cgroup limits and the broker high watermark must be compatible.

### Scenario Table

| Node A | Node B | What to Conclude |
|---|---|---|
| `mem_used=2 GiB`, `mem_limit=4 GiB` | Normal | Node A has not hit the watermark yet; cannot assume enough RAM remains for every burst |
| `mem_alarm=true` | `mem_alarm=false` | In a cluster, resource alarms can cause **cluster-wide publishing connections** to be blocked |
| `disk_free` near `disk_free_limit` | Plenty of disk | Must resolve disk on the constrained node, not just move clients to another node |
| FD usage near limit | Normal CPU | Connection slots may run out even when CPU is low |

### Node-Local CLI

```bash
rabbitmq-diagnostics status
rabbitmq-diagnostics alarms
rabbitmq-diagnostics memory_breakdown
rabbitmq-diagnostics listeners
rabbitmq-diagnostics cluster_status
```

`memory_breakdown` helps identify memory used by connections, binaries, quorum/stream processes, code, or other components. Do not assume all memory pressure comes from Ready queues; queue payloads, Erlang processes, connections, and binary allocators behave differently.

## 6. Memory/Disk Alarms and Backpressure Do Not Mean the Broker Is Dead

RabbitMQ uses a **memory high watermark** and a **free disk low watermark** to protect nodes. When any node in a cluster crosses a threshold, RabbitMQ can **block connections that publish** across the entire cluster to reduce the risk of OOM or running out of disk. Consumer-only connections can continue receiving messages.

```mermaid
sequenceDiagram
    participant P as Java Publisher
    participant N as RabbitMQ Node A
    participant C as Consumer
    P->>N: continuous basic.publish
    Note over N: Memory / disk alarm
    N-->>P: connection.blocked notification (if client supports it)
    Note over P,N: Broker stops reading more publish data
    N->>C: Can still deliver messages to drain backlog
    C-->>N: basic.ack
    Note over N: Resource pressure drops
    N-->>P: connection.unblocked
    P->>N: Resumes publishing after recovery
```

**Do not confuse `blocked` with `flow`:** `blocked` is typically related to a resource alarm, whereas `flow` reflects **transient flow control** when a producer sends faster than the broker can process. Both can slow down publishers, but they require inspecting different metrics.

**No confirm within timeout ≠ publish definitely failed.** A publisher may have sent data accepted by the broker without receiving the ACK due to backpressure/reconnect. For critical workloads, use **publisher confirms + mandatory returns + a durable outbox**, and retry with a stable business event ID; do not hastily delete outbox entries on a network timeout.

## 7. Node Level — FDs, Sockets, Erlang Processes, Network, and Cluster

| Symptom | Node Relation | Investigation Step |
|---|---|---|
| `fd_used/fd_total` rising close to 1 | Many connections/sockets/files; risk of OS exhaustion | `list_connections`, OS `ulimit`, socket states |
| `proc_used/proc_total` high | Too many channels, queues, processes | Channel churn, consumer count, leaked connections |
| High CPU/system scheduler | Erlang VM or OS overloaded | Host exporter + `rabbitmq-diagnostics observer` |
| High disk I/O latency | Slow persistent/quorum write/flush | Confirm latency, disk metrics, queue types |
| Slow inter-node network | Quorum leader/followers/metadata impacted | Cluster status, queue quorum status, network RTT |
| A node unreachable | Cluster membership changed | Check queue members/majority, client endpoint health |

Current Prometheus node metrics (example real names from `/metrics`) include:

```text
rabbitmq_process_resident_memory_bytes
rabbitmq_resident_memory_limit_bytes
rabbitmq_disk_space_available_bytes
rabbitmq_disk_space_available_limit_bytes
rabbitmq_process_open_fds
rabbitmq_process_max_fds
rabbitmq_erlang_processes_used
rabbitmq_erlang_processes_limit
rabbitmq_erlang_scheduler_run_queue
```

**Do not assume CPU or disk busy metrics solely from RabbitMQ**. Add node-exporter/cAdvisor and real filesystem metrics; a broker whose RAM has not hit its watermark does not rule out an OS cgroup OOM.

### Quorum Queues and Streams

Node metrics must be paired with **per-queue/stream leader, member placement, and quorum status**. A three-node cluster can still accept TCP connections when a three-member quorum queue loses two members, yet that queue cannot make progress on operations requiring a majority. Check:

```bash
rabbitmq-diagnostics cluster_status
rabbitmq-queues quorum_status -p / orders.created.q
```

Do not look solely at the AMQP port or connection count to declare a queue HA. For streams, offset lag/retention/segment metrics have their own semantics; do not use classic/quorum `messages_ready` as a substitute for Stream Protocol offset lag.

## 8. Connection Level — How Many Clients, and What Is Each Doing?

An AMQP 0-9-1 **connection** is a TCP connection to a RabbitMQ node that can multiplex multiple **channels**. In Java/Spring Boot, libraries typically **maintain and reuse** connections; you should not open a new connection for every publish.

Fields to read:

| Metric / Field | Meaning | Questions When Abnormal |
|---|---|---|
| `name`, `peer_host/peer_port` | Source endpoint and client TCP address | Which pod/service is opening abnormal connections? |
| `user`, `vhost` | Identity and namespace | Is a client using the wrong account/vhost? |
| `state` | Connection running, flow, blocking/blocked… | Is the publisher resource-blocked or only under transient flow? |
| `channels` | Number of channels attached to the connection | Does the app have a channel leak or constant open/close churn? |
| `connected_at` / client properties | Timestamp, client library, connection name if set | Is this a fresh connection after reconnect or an old one? |
| Bytes/packets in/out | Socket traffic | Is the connection idle, spiking, or bursting? |
| Connections opened/closed counters | Churn over time | Is there a reconnect storm or unstable pool? |

### Inspecting via CLI

```bash
# Output is from the target node; aggregate across cluster nodes if needed.
rabbitmqctl list_connections \
  name user vhost state channels peer_host peer_port

# Read the number of channels attached to each connection.
rabbitmqctl list_connections name channels

# Inspect channels with their corresponding connections.
rabbitmqctl list_channels \
  connection number user vhost consumer_count
```

The Management UI has a **Connections** tab to drill down by user/vhost/peer to channels. The HTTP API `GET /api/connections` returns a cluster-wide list; when there are very many connections, avoid polling the full list continuously for monitoring, as responses become large and consume memory/CPU.

### What Is Connection Churn?

```text
11:00:00   120 active connections
11:00:30   120 active connections

A flat gauge does NOT prove the system is stable:
  900 connections opened in 30 seconds
  900 connections closed in 30 seconds
  the gauge can still read 120!
```

To detect churn, track the **rate of opened/closed counters**, not just the current count. Correlate with app deployments, client automatic recovery, timeouts, heartbeats, DNS/LB, TLS certificates, and network issues.

**Common causes:** code calling `newConnection()` per message, connection pools destroyed on error, health checks opening/closing AMQP connections every few seconds, misconfigured network/LB idle timeouts, or crash-looping apps.

## 9. Connection States: running, flow, blocked, blocking

RabbitMQ can report several connection states such as:

| State | How to Read | Investigation Step |
|---|---|---|
| `running` | Operating normally per broker state | Does not prove every queue has consumers |
| `flow` | Broker applies transient flow control because processing cannot keep up with incoming traffic | Queue/process pressure, disk I/O, publish bursts |
| `blocked` | Publisher connection blocked by broker due to a resource alarm | `rabbitmq-diagnostics alarms`, memory/disk metrics |
| `blocking` | Connection may experience blocking on publish; broker distinguishes it from blocked | Check cluster-wide alarms and whether publishing is occurring |
| Closed / gone | Connection closed by client/broker/network drop | Open/close rates and app exceptions |

During a resource alarm, RabbitMQ can block publishing connections **cluster-wide**, even if only one node hit a watermark. Consumer-only connections can continue draining queues. Therefore, moving a publisher from node A to node B **does not necessarily fix** an alarm acting cluster-wide.

### Java/Spring Side

The RabbitMQ Java Client receives **connection.blocked** notifications when the server triggers resource-based flow control. A publisher application should observe:

- Number of connection blocked/unblocked events and total blocked duration.
- Rising publish confirm latency, rising in-flight publishes, or publish timeouts.
- Client recovery attempts, reconnects, and connected endpoints.
- Growing outbox backlog and duplicate retries; do not discard messages on timeout.

**Do not configure a standalone liveness probe based on publish success during a broker alarm**: it can trigger mass restarts of producers, adding even more load to the system. Liveness must be separated from readiness and business delivery health.

## 10. Channel Level — Multiplexing and Channel Churn Risk

A connection can host many channels; most publish, consume, ACK, QoS, and confirm operations occur **on a channel**, not across the entire TCP connection. Channels reduce overhead compared to opening new TCP connections, but they are not free: each channel consumes Erlang VM resources, and excessive channel counts increase memory and CPU usage.

In Spring AMQP, `CachingConnectionFactory` can cache channels. The cache size and concurrency settings must align with the number of publishers/listener containers; **do not raise the channel cache indefinitely** to mask an application that opens channels without closing them.

```bash
rabbitmqctl list_channels \
  connection number user vhost \
  consumer_count messages_unacknowledged messages_unconfirmed prefetch_count

# Check channel confirm mode status.
rabbitmqctl list_channels vhost connection number confirm
```

| Field | Which Level? | Interpretation |
|---|---|---|
| `number` | Channel | Channel ID within a connection, not an event ID |
| `consumer_count` | Channel | Number of consumer subscriptions attached to the channel |
| `prefetch_count` | Channel | QoS prefetch; may differ from per-consumer prefetch |
| `messages_unacknowledged` | Consumer channel | Deliveries sent to consumers awaiting ACK |
| `messages_unconfirmed` | **Publisher channel** | Published messages not yet confirmed by the broker |
| `confirm` | Channel | Whether the channel has publisher confirm mode enabled |

**Crucial distinction:** `messages_unacknowledged` and `messages_unconfirmed` are **not two names for the same problem**.

```text
Publisher channel #1
  messages_unconfirmed = 500
  messages_unacknowledged = 0
  -> Many publishes awaiting publisher confirms.

Consumer channel #2
  messages_unconfirmed = 0
  messages_unacknowledged = 500
  -> Many deliveries awaiting consumer ACK.
```

On a channel without publisher confirm mode enabled, `messages_unconfirmed` can read **0 even while the producer is sending messages**, because the channel does not track outstanding confirms. Do not interpret 0 as "all publishes have been confirmed".

### Signs of Channel Leak / Churn

| Symptom | What Might Be Happening | How to Verify |
|---|---|---|
| Channel count grows steadily while connections stay flat | Channels are not closed/returned to pool | Inspect Java client channel lifecycle/cache |
| Opened and closed rates are both very high | Channels are continuously recreated | App logs, 403/404/406 exceptions, channel pool settings |
| `messages_unconfirmed` rises continuously | Publisher not receiving confirms in time or broker under pressure | Broker alarms, confirm latency, network, channel mode |
| `messages_unacknowledged` large while `consumer_count` is stable | Slow handlers, high prefetch, or stalled consumers | DB latency, handler tracing, prefetch |
| A connection has several thousand channels | Resource exhaustion risk | Listener concurrency, publisher count, channel limits |

Do not share a single channel across multiple publisher threads if the Java Client usage does not safely support concurrency in that scenario. Avoid publish interleaving or frame corruption; use channel-per-thread/pool/template according to library guidance.

## 11. Where Are Publisher Confirms and Returns Measured?

An AMQP publisher confirm verifies that the broker accepted the publish under broker/queue semantics; it **does not mean the message reached the expected queue or was processed by a consumer**. When `mandatory=true` and a message is unroutable, the broker can send **basic.return** and still send a **confirm ACK**.

| Signal | Example Source | Primary Meaning |
|---|---|---|
| Outstanding confirms | `messages_unconfirmed` on publisher channel | Number of publishes awaiting confirm |
| Confirmed publishes | Exchange/channel publish-confirm counters | Broker confirmed a publish |
| Unroutable returned | Returned-message counters; Spring `ReturnsCallback` | Mandatory message could not be routed to any queue |
| Unroutable dropped | Dropped counters when non-mandatory | Broker may drop unroutable messages |
| Confirm latency | Measured in producer app via Micrometer timer | Speed of receiving confirms; rises under pressure/failover |
| Timeout/unknown | Outbox/app metrics | Unknown whether broker received it; must not treat as automatic NACK |

With `/metrics/detailed?family=exchange_metrics`, the RabbitMQ documentation lists:

```text
rabbitmq_detailed_exchange_messages_published_total
rabbitmq_detailed_exchange_messages_confirmed_total
rabbitmq_detailed_exchange_messages_unroutable_returned_total
rabbitmq_detailed_exchange_messages_unroutable_dropped_total
```

These metrics are **per-exchange counters**. Do not assume `published - confirmed = lost`: counters can be sampled at different points, and there may be publishes without confirms enabled, returns, NACKs, channel closures, sample timing differences, and retries. Match publication semantics accurately and enable correlated confirms/returns on the publisher.

### Spring AMQP Illustration

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

An application might publish an event to the right exchange with the wrong routing key; in that case **a publisher ACK can still arrive alongside a `NO_ROUTE` return**. Monitoring must track both: confirmed and unroutable returned.

## 12. Queue Level — Ready, Unacked, and Total Are Three Distinct Measurements

The three foundational numbers:

\[
\text{Messages (total snapshot)} = \text{Messages Ready} + \text{Messages Unacknowledged}
\]

| Queue Field | Meaning | Possible Causes When Rising |
|---|---|---|
| `messages_ready` | Messages in the queue available for delivery | Producer faster than consumer, no consumers, prefetch full, slow queue leader |
| `messages_unacknowledged` | Deliveries dispatched to consumers awaiting ACK | Slow/stuck handlers, high prefetch, consumer not committing, network/ACK delay |
| `messages` | Sum of the two states above in the same snapshot | Growing backlog, though you must inspect the Ready/Unacked ratio |
| `consumers` | Current consumer registrations | 0 may indicate an outage or intentional design |
| `messages_ready_bytes` / `messages_unacknowledged_bytes` | Size of message bodies by state | Same message count with different body sizes carries memory/disk risk |

```bash
# Queue state in vhost "/" on a node with CLI access.
rabbitmqctl list_queues -p / \
  name type messages_ready messages_unacknowledged messages consumers
```

Management UI → **Queues and Streams** → select queue; HTTP API:

```bash
curl --user monitor_reader \
  "http://127.0.0.1:15672/api/queues/%2F/orders.created.q"
```

The JSON includes `messages`, `messages_ready`, `messages_unacknowledged`, `consumers`, and `message_stats.*` if statistics collection is enabled. Some fields may be absent/not applicable when a queue is inactive or statistics have not been collected yet; **do not replace null with 0 and assume the broker reported empty**.

### Interpreting Queue Patterns

| Ready | Unacked | Consumers | First Suspect |
|---:|---:|---:|---|
| 0 | 0 | 3 | Normal if no events; does not prove business processing succeeded |
| 10,000 | 0 | 0 | No consumers, wrong queue name/vhost, or service down |
| 10,000 | 0 | 10 | Consumers exist but are not receiving: binding, pause, prefetch, queue leader, availability |
| 0 | 10,000 | 10 | Consumers received messages but have not ACKed: handler/DB/backpressure/prefetch |
| 10,000 | 10,000 | 10 | Ongoing publishes + heavy in-flight load; both backlog and slow processing |
| 0 | 0 | 0 but business events missing | Possible wrong exchange/key, TTL/DLX/drop, or downstream issue |

**Do not use `messages=0` alone as proof of zero data loss.** A queue can be empty because consumers legitimately ACKed, or because of TTL expiration, max-length overflow, purge, auto-delete, or messages never being routed to the queue. Check returns, DLQs, audits, and application state.

### Queue Length Limits and Message Retention

`x-max-length`, `max-length-bytes`, TTL, overflow policy, and DLX all affect queue depth. A producer may receive a broker confirm ACK, and the message may later expire or be dropped by a queue policy. With quorum queues, overflow/dead-letter semantics differ in some respects from classic queues. Therefore, when queue depth drops suddenly, check **policies, dead-letter rates, dropped/unroutable events, and consumer ACKs** before concluding that performance improved.

## 13. Consumer Capacity and Prefetch: Read the Semantics Properly

RabbitMQ displays **consumer capacity** (formerly named **consumer utilisation**) for a queue; this is the **fraction of time the queue could immediately deliver messages to consumers**, not consumer CPU percentage and not "percentage of messages processed".

| Capacity | Consumers | Message Flow | Explanation |
|---|---|---|---|
| 0% | 0 | Any | No consumers available to deliver to |
| 100% | 5 | No messages | Cannot conclude fast processing because there is no load |
| 40% | 5 | Ready rising | May need more consumers, lower handler latency, or tuned prefetch |
| 100% | 5 | Ready rising very fast | Need to examine publisher rate, queue throughput, consumer capacity calculation, and other bottlenecks |

Consumer capacity is a **hint**, not the sole SLO metric. For many DB I/O-bound handlers, increasing concurrency can help. If the database is already saturated, adding consumers can inflate `messages_unacknowledged` and worsen DB latency.

In AMQP 0-9-1 with manual ACK, **prefetch** limits the number of unACKed deliveries per consumer. With a Spring listener using `acknowledge-mode=auto`, the framework still ACKs **after the listener method returns successfully**, not AMQP auto-ACK upon dispatch.

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 20
        concurrency: 3
        max-concurrency: 6
```

This example sets a maximum in-flight cap **under Spring AMQP consumer/channel semantics**; do not blindly multiply every number together. The number of unacked deliveries can approach the total prefetch across consumer instances if handlers hold onto messages. Check actual consumer registrations/containers, channel counts, and how the framework applies QoS.

### Distinguishing Three Kinds of "Pending"

```text
Queue Ready                   : Not yet delivered to a consumer.
Queue/Channel Unacknowledged  : Delivered, consumer has not ACKed.
Publisher Channel Unconfirmed : Producer has not received publisher confirm.

These three numbers belong to different transfer directions and do not sum
into the system's "total unprocessed messages".
```

## 14. Delivery, ACK, Redelivery, Retry, and DLQ Metrics

To know whether a queue is making forward progress or merely spinning on retries, do not look only at depth; check **counter rates**.

| Metric Family | Example Name from `/metrics/detailed` | Question |
|---|---|---|
| Queue delivered | `rabbitmq_detailed_queue_messages_delivered_ack_total` | How many messages did the broker deliver to manual-ACK consumers? |
| Queue consumer ACK | `rabbitmq_detailed_queue_messages_acked_total` | How many deliveries did consumers ACK? |
| Queue redelivery | `rabbitmq_detailed_queue_messages_redelivered_total` | How many deliveries were redelivered? |
| Queue basic.get | `rabbitmq_detailed_queue_get_ack_total` | Is the app polling heavily via basic.get? |
| Queue consumers | `rabbitmq_detailed_queue_consumers` | Are consumers registered? |
| Queue depth | `rabbitmq_detailed_queue_messages_ready` / `unacked` | Which stage holds the backlog? |

**Redelivery is not necessarily an error:** a consumer may close its channel before ACKing, perform intentional retries, or experience failover causing redelivery. However, a **continuously rising redelivery rate alongside a rising DLQ rate and application exceptions** can indicate a retry loop or poison message.

**Consumer ACK count is not the exact number of successful business transactions.** A handler can ACK and then have a side effect fail afterward; or commit to the DB and crash before ACKing, leading to duplicate redelivery. Measuring business outcomes requires outbox/inbox/idempotency, transaction state, and application metrics.

### Do Not Use DLQ Depth as a Complete Failure Count

DLQ depth can be 0 when:

- The system has had no failed messages yet.
- The DLQ has a fast consumer draining it.
- Misconfigured DLX routing/bindings lost the messages.
- Messages were dropped by policy instead of dead-lettered.
- The DLQ has a short TTL/retention or was purged.

Track **DLQ ingress volume, successful processing count, replay count, oldest message age**, and error classes per application. Quorum queues have specific delivery-limit/dead-letter behavior; inspect `x-death`/failed attempts and ensure retries cannot create an infinite loop.

## 15. Measuring Message Rates: Publish, Deliver, and ACK Do Not Share One Unit

The HTTP API provides `message_stats.*` fields such as `publish_details.rate`, `deliver_get_details.rate`, and specific counters/rates. When reading them:

- **Publish rate**: publish operations at the measured exchange/endpoint; **one publish can route to multiple queues**.
- **Queue ingress**: messages actually enqueued to a queue; can exceed total exchange publishes when fanning out to multiple queues.
- **Deliver rate**: deliveries dispatched by the broker; **redelivery** can push deliveries above unique messages.
- **ACK rate**: consumer acknowledgements of deliveries; does not guarantee the DB commit succeeded properly.
- **Redelivery rate**: previously delivered messages delivered again; not necessarily a bug during normal reconnects/lifecycle events.
- **Return/drop rate**: unroutable messages; distinguish returned mandatory messages from silently dropped non-mandatory ones.

### Fanout Example

```text
Publisher publishes: 100 events/second -> fanout exchange
Exchange routes each event to:
  queue.analytics     : 100 enqueued/second
  queue.notifications : 100 enqueued/second
  queue.audit         : 100 enqueued/second

Total queue enqueues: can be 300/second
Publisher publish operations: 100/second

Do not call the 300 - 100 difference "200 duplicate messages".
```

With a topic exchange, each routing key can match 0, 1, or many bindings; you must understand the topology to explain discrepancies between publish and queue ingress. When a message is dead-lettered, it passes through a DLX and is republished internally along another path. Do not sum every rate in the cluster to infer unique business events.

## 16. Enabling the RabbitMQ Prometheus Plugin

The official `rabbitmq_prometheus` plugin ships with RabbitMQ and typically serves HTTP metrics on port **15692**. Enable the plugin on **every node you want to scrape**; do not treat a single node as the metric source for the entire cluster:

```bash
rabbitmq-plugins enable rabbitmq_prometheus
rabbitmq-diagnostics listeners

# In an environment where monitoring endpoint access is permitted:
curl --fail http://127.0.0.1:15692/metrics
```

In production, **restrict the monitoring port via firewall/network policy**, use TLS/authentication appropriate to your topology, and never expose the metrics endpoint to the public Internet. Many environments configure the plugin for HTTPS or protect it behind a proxy/ingress; loopback HTTP examples are for labs only.

### Three Endpoints with Different Costs

| Endpoint | Data | Cost | Usage |
|---|---|---|---|
| `/metrics` | **Aggregated** per node by default | Low, suitable for scraping every node | Cluster/node overview, capacity, churn |
| `/metrics/per-object` | All metrics per object | High when many queues/connections/channels exist | Small labs or temporary troubleshooting |
| `/metrics/detailed?family=...` | Only requested per-object families, with vhost/queue filters | Controllable | Selected production queue-level metrics |
| `/metrics/memory-breakdown` | Detailed memory by component | More expensive to compute | Infrequent scraping/memory investigation |

**Very easy mistake:** `/metrics` by default **does not return time series per queue name**. If you write PromQL filtering by `queue="orders.created.q"` while only scraping the aggregated endpoint, the detailed metric **does not exist**; it does not mean the queue has 0 messages.

### Using `/metrics/detailed` Selectively

RabbitMQ 4.4 documentation specifies that `/metrics/detailed` **returns no metrics when family filters are omitted**. For example:

```bash
# Ready, Unacked, Total, and consumers on all queues hosted by the node.
curl --fail \
  'http://127.0.0.1:15692/metrics/detailed?family=queue_coarse_metrics&family=queue_consumer_count'

# Only vhost orders-prod and queues starting with orders.
curl --fail \
  'http://127.0.0.1:15692/metrics/detailed?family=queue_coarse_metrics&family=queue_consumer_count&vhost=orders-prod&queue=^orders[.]'

# Also read delivery/ACK/redelivery rate counters:
curl --fail \
  'http://127.0.0.1:15692/metrics/detailed?family=queue_delivery_metrics&vhost=orders-prod'
```

Metrics from this endpoint use the **`rabbitmq_detailed_` prefix**, for example:

```text
rabbitmq_detailed_queue_messages_ready
rabbitmq_detailed_queue_messages_unacked
rabbitmq_detailed_queue_messages
rabbitmq_detailed_queue_consumers
rabbitmq_detailed_queue_messages_acked_total
rabbitmq_detailed_queue_messages_redelivered_total
```

If you need object-level connection/channel inspection:

```text
/metrics/detailed?family=connection_coarse_metrics
/metrics/detailed?family=connection_metrics
/metrics/detailed?family=channel_metrics
/metrics/detailed?family=channel_exchange_metrics
```

**Cardinality warning:** Detailed connection/channel families include labels distinguishing Erlang process/channel IDs. With tens of thousands of clients and channels, time series and scrape volume can become huge. Collect them only temporarily or for targeted investigation; for regular dashboards, prefer **aggregated metrics + queue coarse + consumer count**.

## 17. Configuring Prometheus Scraping Per Node

An example `prometheus.yml`, intended only for environments with internal DNS and authorized endpoint access:

```yaml
scrape_configs:
  - job_name: "rabbitmq-node"
    scrape_interval: 30s
    metrics_path: "/metrics"
    static_configs:
      - targets:
          - "mq-a:15692"
          - "mq-b:15692"
          - "mq-c:15692"
        labels:
          cluster: "orders-cluster"

  - job_name: "rabbitmq-queues"
    scrape_interval: 30s
    metrics_path: "/metrics/detailed"
    params:
      family:
        - "queue_coarse_metrics"
        - "queue_consumer_count"
        - "queue_delivery_metrics"
        - "exchange_metrics"
      vhost:
        - "orders-prod"
    static_configs:
      - targets:
          - "mq-a:15692"
          - "mq-b:15692"
          - "mq-c:15692"
        labels:
          cluster: "orders-cluster"
```

These `family` entries choose families with clear purposes. If you only need Ready/Unacked and consumer count, omit `queue_delivery_metrics`/`exchange_metrics` to reduce overhead. Do not deploy this configuration to production without adapting hostnames, transport security, certificates, and cluster/node labels.

### Critical Rules When Scraping a Cluster

1. **Scrape each node individually**; do not scrape a VIP that randomly load-balances across nodes and treat it as a cluster total: each Prometheus scrape could hit a different node.
2. Keep labels distinguishing `cluster`, `instance`, and `job`; when summing, only sum **node-local metrics** that are genuinely additive.
3. Some metrics such as `rabbitmq_cluster_vhost_status` and exchange bindings are **cluster-wide** and identical across nodes; **do not `sum` them multiple times**.
4. For queue metrics, understand how RabbitMQ exports by node/leader and `vhost,queue` labels. Check whether the same queue emits multiple series/replicas before summing; naive summation can double-count.
5. Do not mix `rabbitmq_...` and `rabbitmq_detailed_...` metric names as if they always share the same aggregation scope.
6. On Kubernetes, use a PodMonitor/ServiceMonitor or service discovery targeting **individual pods** when node-local metrics are needed; do not point at a randomly load-balanced Service.

### Scrape Interval

A reasonable operational setup typically uses **15–30 seconds** for Prometheus. RabbitMQ also has `collect_statistics_interval` affecting the freshness of some collections; do not configure a 1-second scrape interval expecting raw metrics to refresh every second. The `rate()` window should be wide enough, typically at least four scrape intervals.

Per RabbitMQ documentation, scraping too frequently and pulling all per-object metrics causes significant overhead; if a backend has 100,000 channels, a "lightweight dashboard" scraping every channel every 5 seconds can itself contribute to overload.

## 18. PromQL: Reading Node Resources and Connection/Channel Churn

The queries below are **practical templates**, based on metric names exposed by the RabbitMQ exporter; before putting them into Grafana/Alertmanager, verify real data in Prometheus **Explore** and check labels on your running version/endpoint.

### Node Memory Pressure

```promql
# Ratio of RSS memory to watermark per node.
rabbitmq_process_resident_memory_bytes
/
rabbitmq_resident_memory_limit_bytes
```

A ratio approaching or exceeding 1 signals the need to investigate a resource alarm. Do not treat this as physical machine RAM percentage; it is **reported broker process resident memory** versus the watermark. If alerts have multiple jobs exporting both series, filter explicitly by `job="rabbitmq-node"` to avoid many-to-many matches or mixing nodes.

### Disk Free Safety Margin

```promql
# Free disk < 1.2x disk low watermark: early warning.
rabbitmq_disk_space_available_bytes
<
1.2 * rabbitmq_disk_space_available_limit_bytes
```

This is a reference threshold example, not a universal SLA. If a disk alarm has fired, resolve disk/logs/retention/backlog on the affected node and assess cluster-wide impact rather than merely lowering the alarm threshold to "clear" the state.

### File Descriptor Usage

```promql
rabbitmq_process_open_fds
/
rabbitmq_process_max_fds
```

Close to 1 indicates little headroom for opening sockets/files. Check connection/channel counts, OS limits, and other processes; do not blindly raise the FD limit while an unfixed connection leak exists.

### Connection and Channel Churn

```promql
# Average new connections per second per RabbitMQ node.
sum by (instance) (
  rate(rabbitmq_connections_opened_total{job="rabbitmq-node"}[5m])
)

# Channels opened/closed per second, using the same aggregated source.
sum by (instance) (
  rate(rabbitmq_channels_opened_total{job="rabbitmq-node"}[5m])
)

sum by (instance) (
  rate(rabbitmq_channels_closed_total{job="rabbitmq-node"}[5m])
)
```

High churn while the **connection gauge** stays flat is still an issue worth investigating. Do not use `rate(rabbitmq_connections[5m])` to measure churn because `rabbitmq_connections` is a gauge of currently open connections.

## 19. PromQL: Queue Backlog, ACK, Redelivery, and Publisher Routing

With a scraper using `/metrics/detailed`, you can start with:

```promql
# Queue Ready with the labels present in the time series.
rabbitmq_detailed_queue_messages_ready{job="rabbitmq-queues"}

# Queue Unacked; place alongside Ready.
rabbitmq_detailed_queue_messages_unacked{job="rabbitmq-queues"}

# Number of consumers per queue.
rabbitmq_detailed_queue_consumers{job="rabbitmq-queues"}
```

If series already carry `queue`/`vhost` labels, use the **appropriate queue selector**; only use `sum by (vhost, queue)` after verifying the queue metric is emitted **once per logical queue**, or deduplicate according to your actual schema. Do not sum a cluster-wide metric across three nodes or you will triple-count it.

### ACK and Redelivery Rates

```promql
rate(
  rabbitmq_detailed_queue_messages_acked_total{
    job="rabbitmq-queues"
  }[5m]
)

rate(
  rabbitmq_detailed_queue_messages_redelivered_total{
    job="rabbitmq-queues"
  }[5m]
)
```

Both expressions return **deliveries/second** or **acknowledgements/second** per queue series. Do not conclude that `redelivered/acked` is the exact percentage of failed business messages: legitimate duplicates, ACK batching, and varying consumer acknowledgement modes exist.

### Publish, Confirm, and Returned at Exchange

```promql
# Exchange-level counters with family=exchange_metrics.
rate(
  rabbitmq_detailed_exchange_messages_published_total{
    job="rabbitmq-queues"
  }[5m]
)

rate(
  rabbitmq_detailed_exchange_messages_confirmed_total{
    job="rabbitmq-queues"
  }[5m]
)

rate(
  rabbitmq_detailed_exchange_messages_unroutable_returned_total{
    job="rabbitmq-queues"
  }[5m]
)
```

A `NO_ROUTE` return alongside a confirm ACK is **possible**. Dashboards should display confirmed, returned, and dropped separately; do not use `confirmed==published` as the sole check for routing health. When a metric family spans multiple node sources, check labels to avoid double-counting and preserve cluster scope.

### Suggested Dashboard Panels

| Panel | Source | Goal |
|---|---|---|
| Memory/disk headroom per node | `/metrics` | Forecast alarms before they trigger |
| Connections, channels, and churn | `/metrics` | Detect connection leaks and restart storms |
| Queue Ready/Unacked/Total | `/metrics/detailed` | Distinguish waiting backlog from in-flight work |
| Consumer count and capacity | Detailed queue metrics | Spot dropped consumers and saturated handlers |
| Delivered/acked/redelivered rate | Detailed queue delivery | Spot retry loops or draining |
| Exchange confirmed/returned/dropped | Detailed exchange metrics | Diagnose publisher routing and confirms |
| App confirm p95/p99 and handler latency | Spring Micrometer/OTel | Connect broker state to business behavior |
| DLQ age/backlog, outbox lag | App + broker metrics | Assess business impact |

## 20. Alerting: Which Conditions Warrant Waking an Operator?

There is no single fixed threshold valid for every RabbitMQ workload. For instance, a queue backlog of 20,000 can be normal in a batch pipeline yet critical for a payment flow with a 5-second SLA. Alert based on **SLO, trend, duration, and business impact**.

| Alert | Illustrative Condition | First Action |
|---|---|---|
| Memory high watermark approaching | Resident/limit ratio sustained high | Memory breakdown, queue bytes, OS OOM |
| Disk pressure | Free disk near disk low watermark | Real filesystem, log/data retention, queue backlog |
| Broker blocked | Memory/disk alarm plus stalled publishers | Resolve node alarm; avoid mass-restarting producers |
| Connection churn | Abnormal spike in opened/closed rate | Compare deployments, network, heartbeat, client recovery |
| Channel churn/leak | Channel count rising or opened/closed burst | Spring channel cache, code opening/closing channels |
| Publisher unconfirmed backlog | High outstanding confirms + rising confirm latency | Resource alarms, I/O, quorum availability, network |
| Consumer absent | Critical queue has `consumers=0` when expected active | Service down, auth errors, wrong queue/vhost |
| Queue backlog | Ready rising and oldest age exceeds SLO | Compare publish/deliver/ACK rates, handler latency |
| In-flight stalled | Sustained Unacked near total prefetch | DB/downstream/handler, thread dump |
| Retry loop | Redelivery rate and retry/DLQ continuously rising | Identify poison message, retry policy, idempotency |
| Routing regression | Unroutable returned/dropped rises after deploy | Exchange type, bindings, routing keys, mandatory |
| Quorum unavailable | Queue lost leader/majority, confirm timeouts | Check queue members, nodes, and inter-node links |

### Avoiding False Positives

- Use `for: 5m` or an appropriate duration to avoid paging on a single transient sample; critical alarms may require a shorter window.
- Do not alert on queue Ready using a static count if the workload has seasonal/batch bursts; combine **oldest message age** and drain rate.
- If a consumer count of 0 is normal overnight, schedule silences or tag critical queues appropriately.
- When a Prometheus target has `up==0`, do not treat missing queue metrics as 0; that may be a **monitoring outage**.
- Add inhibit rules for downstream alerts when a node is already down, preventing hundreds of duplicate alerts from individual queues.
- Do not automatically purge/DLQ/drop a backlog just to make graphs look clean; those are data-modifying operations requiring approval.

### Illustrative Alert Rule Skeleton

```yaml
groups:
  - name: rabbitmq-observability-examples
    rules:
      - alert: RabbitMQNodeMemoryNearWatermark
        expr: |
          rabbitmq_process_resident_memory_bytes{job="rabbitmq-node"}
          /
          rabbitmq_resident_memory_limit_bytes{job="rabbitmq-node"}
          > 0.9
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "RabbitMQ node memory near high watermark"
      - alert: RabbitMQQueueReadyBacklogExample
        expr: |
          rabbitmq_detailed_queue_messages_ready{
            job="rabbitmq-queues"
          } > 5000
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "A queue has a sustained Ready backlog"
```

**Warning:** Values `0.9`, `5000`, `5m`, and `10m` are examples only. Before applying them, verify metric/label names, duplicate time series, queue criticality, and alert ownership. A queue carrying critical data should measure **latency/age** rather than count alone.

## 21. Application Metrics in Spring Boot/Spring AMQP

RabbitMQ reveals broker state, but to answer **why business processing is slow**, you also need application metrics:

| Application Metric | Expected Insight | Correlate with Broker Metric |
|---|---|---|
| `publisher.confirm.duration` | p50/p95/p99 time waiting for confirm | Channel unconfirmed, node disk I/O |
| `publisher.outcome` | ACK, returned, NACK, unknown | Exchange confirmed/returned |
| `outbox.pending` / `outbox.oldest.age` | Work waiting to be published | Publisher blocked, confirm latency |
| `consumer.handler.duration` | Business processing latency | Queue unacked, consumer capacity |
| `consumer.failures` | Handler exceptions / retries | Redelivery, DLQ |
| `inbox.duplicates` | Redelivered/replayed duplicate messages | Broker redelivery vs business dedup |
| `business.operation.failures` | Actual payment/email/order failures | Not always 1:1 with ACK |

If using Spring Boot 3.5, you can add:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  metrics:
    tags:
      application: order-service
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

**Separate your metrics:** `/actuator/prometheus` exposes **Spring Boot application metrics**, while `:15692/metrics` exposes **RabbitMQ node metrics**. Scrape both under distinct job names; do not confuse the two sources when building dashboards.

### Instrumenting Correlated Confirm Latency

Java Spring AMQP example for an application with a provisioned `orders.events` exchange:

```java
package example.observability;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.UUID;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ConfirmMetricsPublisher {
    private final RabbitTemplate template;
    private final MeterRegistry meters;

    public ConfirmMetricsPublisher(
            RabbitTemplate template, MeterRegistry meters) {
        this.template = template;
        this.meters = meters;
    }

    public void publish(String eventId, String payload) {
        String attemptId = eventId + ":" + UUID.randomUUID();
        CorrelationData correlation = new CorrelationData(attemptId);
        Timer.Sample sample = Timer.start(meters);

        try {
            template.convertAndSend(
                    "orders.events",
                    "orders.created.v1",
                    payload,
                    message -> {
                        // Business ID remains stable across retries.
                        message.getMessageProperties().setMessageId(eventId);
                        return message;
                    },
                    correlation);
        } catch (RuntimeException sendError) {
            record(sample, "unknown");
            // Client error before confirm does not always prove
            // the broker never received it; persist in outbox and reconcile.
            throw sendError;
        }

        correlation.getFuture().whenComplete((confirm, error) -> {
            String outcome;
            if (error != null || confirm == null) {
                outcome = "unknown";
            } else if (!confirm.isAck()) {
                outcome = "nack";
            } else if (correlation.getReturned() != null) {
                outcome = "returned";
            } else {
                outcome = "ack";
            }
            record(sample, outcome);
        });
    }

    private void record(Timer.Sample sample, String outcome) {
        sample.stop(Timer.builder("app.rabbitmq.publisher.confirm")
                .tag("flow", "orders")
                .tag("outcome", outcome)
                .register(meters));
        meters.counter("app.rabbitmq.publisher.outcomes",
                "flow", "orders", "outcome", outcome).increment();
    }
}
```

**Technical notes:**

- `CorrelationData.getFuture()` completes asynchronously when the framework receives the result; requires `publisher-confirm-type=correlated`.
- `getReturned()` works as expected only when `publisher-returns=true` and `mandatory=true` are enabled and the return callback operates properly.
- **Do not confuse `unknown` with `nack`** on connection loss or timeout. This example does not implement a timeout state machine; production requires a deadline/outbox and handling late futures.
- Do not use `eventId`/`attemptId` as **metric tags**, as cardinality will grow unbounded. Use only low-cardinality labels like `flow`, `outcome`, `service`; put IDs into **structured logs/traces** with retention/PII controls.
- Callbacks must be lightweight and avoid long blocking I/O. Outbox DB updates should run on an appropriate executor/transaction; do not treat metric callbacks as a persistence layer.

### Instrumenting Consumer Processing

```java
package example.observability;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersConsumer {
    private final MeterRegistry meters;

    public OrdersConsumer(MeterRegistry meters) {
        this.meters = meters;
    }

    @RabbitListener(queues = "orders.created.q")
    public void onOrder(String payload) {
        Timer.Sample sample = Timer.start(meters);
        String outcome = "success";
        try {
            // In practice: verify eventId, process idempotently,
            // run DB transaction, and roll back on failure.
            processBusinessEvent(payload);
        } catch (RuntimeException failure) {
            outcome = "failure";
            throw failure;
        } finally {
            sample.stop(Timer.builder("app.rabbitmq.consumer.handler")
                    .tag("queue_group", "orders")
                    .tag("outcome", outcome)
                    .register(meters));
        }
    }

    private void processBusinessEvent(String payload) {
        // TODO: replace with real business logic; do not log raw PII payloads.
    }
}
```

With Spring AMQP `acknowledge-mode=auto`, returning normally from the handler causes the listener container to ACK; throwing lets the container handle the error per retry/requeue/DLQ configuration. The Timer measures **handler duration**, not the time the message waited in the queue. For end-to-end latency, you need a reliable timestamp/eventId, synchronized clocks, and application-side metric calculation.

## 22. Lab: Observing Real RabbitMQ Across Node, Connection, Channel, and Queue

Lab objective: generate messages in both **Ready** and **Unacknowledged** states, observe metrics across all four levels in the same time window, inspect Prometheus, and explain why consumer count can be 0 even with active `basic.get` deliveries.

### 22.1. Running an Isolated Test Broker

Run only on a machine with Docker, ensuring the example ports are free. Never use production accounts or queues:

```bash
docker run --rm -d \
  --name rabbitmq-observe \
  -p 127.0.0.1:5673:5672 \
  -p 127.0.0.1:15673:15672 \
  -p 127.0.0.1:15693:15692 \
  -e RABBITMQ_DEFAULT_USER=obs_lab \
  -e RABBITMQ_DEFAULT_PASS=obs_lab_local_only \
  rabbitmq:4-management

docker exec rabbitmq-observe \
  rabbitmq-plugins enable rabbitmq_prometheus

docker exec rabbitmq-observe rabbitmq-diagnostics status
docker exec rabbitmq-observe rabbitmq-diagnostics listeners
```

Host ports:

| URL/Port | Role |
|---|---|
| `127.0.0.1:5673` | AMQP 0-9-1 client to container port 5672 |
| `http://127.0.0.1:15673` | Management UI (login `obs_lab/obs_lab_local_only`) |
| `http://127.0.0.1:15693/metrics` | Prometheus node metrics from container port 15692 |

**Hardcoded lab passwords are not secure secrets**; loopback port binding is for local experimentation only. In production, hide/rotate secrets, enable TLS, and restrict Management/Prometheus endpoints via network/ACLs.

### 22.2. Java Client Generating Both States in a Queue

In a Java project with the `com.rabbitmq:amqp-client` dependency, create `ObserveQueueLab.java`:

```java
package example.observability;

import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import com.rabbitmq.client.MessageProperties;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

public final class ObserveQueueLab {
    static final String EXCHANGE = "obs.lab.events";
    static final String QUEUE = "obs.lab.orders";
    static final String ROUTING_KEY = "orders.created";

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("127.0.0.1");
        factory.setPort(5673);
        factory.setUsername("obs_lab");
        factory.setPassword("obs_lab_local_only"); // Local lab only.
        factory.setVirtualHost("/");
        factory.setRequestedHeartbeat(30);

        try (Connection connection =
                     factory.newConnection("observability-lab-producer");
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                    EXCHANGE, BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(QUEUE, true, false, false, null);
            channel.queueBind(QUEUE, EXCHANGE, ROUTING_KEY);

            channel.confirmSelect();
            for (int i = 0; i < 30; i++) {
                String eventId = UUID.randomUUID().toString();
                byte[] body = ("order-" + i + ":" + eventId)
                        .getBytes(StandardCharsets.UTF_8);
                channel.basicPublish(
                        EXCHANGE,
                        ROUTING_KEY,
                        true,
                        MessageProperties.PERSISTENT_TEXT_PLAIN,
                        body);
            }
            channel.waitForConfirmsOrDie(15_000);
            System.out.println("Published 30 messages to demo queue");

            // basic.get does NOT register a persistent consumer subscription.
            // Fetch 10 messages in manual-ack mode and temporarily hold ACKs.
            List<Long> deliveryTags = new ArrayList<>();
            for (int i = 0; i < 10; i++) {
                GetResponse response = channel.basicGet(QUEUE, false);
                if (response != null) {
                    deliveryTags.add(
                            response.getEnvelope().getDeliveryTag());
                }
            }

            System.out.println(
                    "Unacked deliveries=" + deliveryTags.size());
            System.out.println(
                    "Inspect dashboard during next 45 seconds");
            Thread.sleep(45_000); // For lab observation only.

            for (long tag : deliveryTags) {
                channel.basicAck(tag, false);
            }
            System.out.println("Acknowledged held deliveries");
            Thread.sleep(10_000);
        }
    }
}
```

Explanation: the lab publishes 30 persistent messages to a direct exchange, which routes them to the queue. Then `basic.get(..., false)` pulls up to 10 messages **and holds them unacked**. During `Thread.sleep`, inspecting the UI and CLI will show approximately:

```text
Queue obs.lab.orders
  messages_ready          ~ 20
  messages_unacknowledged ~ 10
  messages                ~ 30
  consumers               = 0

Channel of ObserveQueueLab:
  messages_unacknowledged ~ 10
  messages_unconfirmed    = 0 (after broker confirms finish)
```

**Interesting point:** `consumers=0` even with 10 Unacked messages, because `basic.get` is **one-shot polling**, not a consumer subscription registered via `basic.consume`. After ACKing, Unacked drops and roughly 20 remain Ready. If you terminate the program **before ACKing**, closing the channel returns unACKed messages to a deliverable state (redelivery).

**Conditions for the sample numbers:** the queue must start clean, with no other service consuming, no TTL/overflow policy, and without re-running the program multiple times over old backlog. To repeat, recreate the lab broker or intentionally clear **only the demo queue in the test container**. Never purge a production queue just to make graphs match an example.

### 22.3. Reading All Four Layers via CLI While Holding Unacked Messages

```bash
# NODE: memory/disk alarms, listeners, and resource usage.
docker exec rabbitmq-observe rabbitmq-diagnostics alarms
docker exec rabbitmq-observe rabbitmq-diagnostics status

# CONNECTION: find the app opening the TCP connection.
docker exec rabbitmq-observe rabbitmqctl list_connections \
  name user vhost state channels

# CHANNEL: identify deliveries awaiting ACK.
docker exec rabbitmq-observe rabbitmqctl list_channels \
  connection number user \
  messages_unacknowledged messages_unconfirmed

# QUEUE: cross-check ready, unacked, and consumers.
docker exec rabbitmq-observe rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers
```

Simultaneously open UI `Queues and Streams → obs.lab.orders` to inspect Ready/Unacked/Total; open **Connections** and **Channels** to see one connection with its channel and consumer count 0.

### 22.4. Inspecting Prometheus at the Same Time

```bash
curl --fail \
  'http://127.0.0.1:15693/metrics'

curl --fail \
  'http://127.0.0.1:15693/metrics/detailed?family=queue_coarse_metrics&family=queue_consumer_count'

curl --fail \
  'http://127.0.0.1:15693/metrics/detailed?family=channel_metrics'
```

Inspect metric labels and queue names from the actual output, as aggregated `/metrics` does not include queue names on all series. `/metrics/detailed` requires at least one `family`. Scrape both while the app holds Unacked deliveries and after ACKing to observe the transition. Record timestamps at each step to correlate with CLI/UI output.

### 22.5. Cleaning Up the Environment

```bash
# Only the demo container created by the lab itself.
docker stop rabbitmq-observe
```

Because the container uses `--rm` and has no mounted volumes in this example, stopping it **deletes the temporary lab data**. Never run delete, purge, or queue reset commands against a shared broker.

## 23. Extended Lab: Observing Typical Failure Scenarios

### Scenario A — Consumer Not Running

1. Create a queue with a backlog of 100 messages and no registered consumers.
2. Observe `messages_ready` rising, `messages_unacknowledged=0`, `consumers=0`.
3. Start a real manual-ACK consumer and watch Ready decrease while Unacked rises and then drops as ACKs occur.
4. Attach handler duration/app logs to distinguish a disconnected consumer from a slow consumer.

### Scenario B — Consumer Bottlenecked on Database

1. Create a test consumer with an intentionally slow processing time, using manual-ACK or Spring `acknowledge-mode=auto`.
2. Observe Unacked climbing to the prefetch/concurrency limit while Ready keeps growing.
3. Combine DB latency and the handler timer to pinpoint the cause.
4. Reduce load or tune prefetch/concurrency appropriately and verify the queue drains. Never ACK before the side effect commits just to drive Unacked to 0.

### Scenario C — Delayed Publisher Confirms

1. Enable correlated confirms and mandatory returns in a test publisher.
2. Measure `app.rabbitmq.publisher.confirm` and outstanding `messages_unconfirmed`.
3. Generate controlled load in a lab broker and track publish latency alongside disk/memory/queue metrics.
4. Do not interpret a timeout as the broker never having received the message; record UNKNOWN and retry via outbox.

### Scenario D — Abnormal Spike in Redeliveries

1. Have a test handler throw an exception and requeue with a safe bound, or stop a consumer before ACKing.
2. Observe redelivery counters/rates, Unacked/Ready shifts, and app error logs.
3. Verify idempotency and configured retry/backoff/DLQ; avoid infinite immediate requeue loops.
4. Test on a dedicated queue only; never intentionally induce a poison-message storm in production.

### Scenario E — Wrong Routing Key

1. Publish to an existing exchange with a routing key matching no binding.
2. With `mandatory=true`, observe return/unroutable metrics; the broker may still send a publisher confirm ACK.
3. Queue Ready does not rise; this is not a slow consumer.
4. Fix the routing key/binding, verify ACK + **no return**, and confirm messages arrive in the queue.

## 24. Integrated Investigation Scenario: "Orders Are Arriving Late"

Suppose after a deployment, a dashboard displays the following **illustrative** numbers:

```text
At 15:00

Node mq-a:
  mem_used / mem_limit = 0.60
  disk_free greater than disk_free_limit
  mem_alarm = false; disk_free_alarm = false

Connection order-publisher:
  state = running, publish rate ~ 400/s
  channels count stable

Channel order-consumer:
  messages_unacknowledged ~ 200
  prefetch = 20, 10 corresponding consumers

Queue orders.created.q:
  messages_ready = 18,000 and rising
  messages_unacknowledged = 200
  consumer count = 10
  consumer ACK rate ~ 250/s
  low redelivery rate

Application:
  database query p99 jumped from 40 ms to 500 ms
```

**Analysis:** the node has no alarms, the publisher is publishing, and channel count is normal. Queue Ready is rising because ingress exceeds processing capacity; Unacked is near total prefetch for 10 consumers. At the same time, DB p99 jumped sharply, so the primary suspect is a **consumer downstream DB bottleneck**, not a shortage of RabbitMQ nodes.

**Appropriate action:** inspect DB locks/indexes/connection pool, throttle producer bursts if backpressure is needed, carefully tune prefetch/concurrency, ensure ACK occurs after DB commit, and monitor backlog drain. Scaling consumers from 10 to 100 when the DB is already bottlenecked can make things worse.

### Another Scenario — Same Ready=18,000, Different Root Cause

```text
Node mq-b:
  mem_alarm = true

Cluster-wide publisher connections:
  blocked, confirm latency rising, outbox pending rising

Queue orders.created.q:
  Ready = 18,000; Unacked decreasing

Consumer:
  still receiving and ACKing, DB latency normal
```

This time the bottleneck is a **broker resource alarm**, not the DB. Inspect memory usage on the alarming node, queue bytes/connection memory/binary allocators, and host/cgroup capacity; **do not** mass-restart publishers or delete the queue to clear the alarm.

**Lesson:** the same queue depth leads to different investigation paths when combining node → connection → channel → queue → app. A dashboard with 100 charts cannot replace reasoning about **causality and metric scope**.

## 25. Runbook: Metric Reading Workflow When Paged

A concise runbook keeps on-call engineers from trying random data-altering actions before knowing the root cause:

1. **Lock scope and timeframe:** cluster, node, vhost, queue, service, UTC timestamp, app/broker versions, recent deployments.
2. **Verify observability:** is the Prometheus target `up==1`? Are metrics stale/missing? Are the right nodes and families being scraped?
3. **Inspect nodes:** memory/disk alarms, processes/FDs/sockets, CPU iowait, cluster membership, quorum queue availability.
4. **Inspect connections:** who is publishing/consuming, `flow/blocked/running` state, churn, user/vhost/client endpoints.
5. **Inspect channels:** unconfirmed publishes, unacked deliveries, prefetch, consumer counts, channel open/close rates.
6. **Inspect queues:** Ready/Unacked, consumers, publish/deliver/ACK/redelivery, age/capacity, TTL/overflow/DLX, quorum leader.
7. **Correlate application metrics:** outbox, confirms, handler latency, DB/API downstream, business failures, idempotency.
8. **Form a testable hypothesis:** "Slow DB is driving Unacked up", "Node disk alarm is blocking publishers", "Wrong binding is driving returns up".
9. **Apply minimal root-cause fix:** fix queue binding, restore consumer, resolve resource constraint, fix SQL/DB, adjust concurrency in a controlled way.
10. **Verify after change:** metric trends recover, backlog drains, business SLO is met, DLQ/duplicates do not spike, and no data is lost.

### Quick Decision Table

| Metric Combination | Check Next | Do NOT Rush To |
|---|---|---|
| Ready rising, consumer=0 | Consumer deployment, auth, queue name/vhost | Purge backlog |
| Ready rising, Unacked at prefetch, high DB p99 | DB/handler concurrency and locks | Scale consumers indefinitely |
| Unconfirmed rising, connection blocked, node alarm | Node memory/disk, outbox lag | Treat timeout as definite NACK |
| Churn rising while connections gauge stays flat | Client reconnects, LB idle timeout, TLS | Immediately add broker RAM |
| High ACK rate but business SLO failing | App audit/DB transaction, idempotency | Declare completion just from ACKs |
| Ready dropping fast alongside DLQ/TTL spike | Queue policy/overflow/dead-letter | Conclude backlog drained successfully |
| Queue missing metrics in Prometheus | Scrape target/family/vhost, does queue exist? | Interpret missing metric as 0 |
| Queue leader lacks majority, listener alive | Quorum members/cluster health | Randomly switch client hosts |

## 26. Anti-Patterns and Dangerous Misconceptions

| Anti-Pattern | Why It Is Wrong | Good Practice |
|---|---|---|
| Looking only at queue `messages` without splitting Ready/Unacked | Hides whether backlog is waiting or in-flight | Display Ready and Unacked side by side |
| Concluding consumer is dead just because Unacked is high | Could be slow DB, large prefetch, or long handlers | Correlate channel/consumer/app latency |
| Treating Unconfirmed = Unacked | Two opposite ACK directions | Distinguish publisher vs consumer channels |
| Assuming `messages_unconfirmed=0` means all publishes were ACKed | Channels without confirm mode also report 0 | Check `confirm` flag and app confirm telemetry |
| Assuming flat connection count means no reconnects | Open/close churn can still be very high | Use rate counters |
| Assuming connection state `flow` is always a disk alarm | Transient flow control differs from blocked | Check broker alarms |
| Switching publishers to another node during a single node's alarm | Alarms can apply cluster-wide | Resolve the alarming node |
| Assuming low queue count means healthy system | TTL/drop/purge/no routing also empty queues | Check returns, DLQ, business metrics |
| Equating publisher confirmed == consumer processed | Confirms do not measure business execution | Track consumer commit/ACK and app audit |
| Thinking `consumers=0` with Unacked is a metric bug | One-shot `basic.get` does not increment consumer count | Distinguish polling from subscriptions |
| Thinking 100% consumer capacity means app has no bottleneck | With zero flow, capacity can be 100% | Read throughput, p95/p99, Ready |
| Raising prefetch from 20 to 10,000 for slow processing | Inflates unacked/RAM and worsens fairness | Tune to handler/downstream capacity |
| Calling `sum` on every metric across three nodes | Cluster-wide metrics get tripled | Check scope and labels |
| Calling `rate()` on `messages_ready` | Gauges are not cumulative counters | Use gauges and derivatives only when appropriate |
| Scraping only one node via load balancer | Always risks missing node-local metrics | Scrape every node individually |
| Enabling `/metrics/per-object` with 100,000 channels | Heavy overhead and cardinality explosion | Use `/metrics/detailed` filtered by family/vhost |
| Making every `eventId` a Prometheus label | Cardinality explodes, memory spikes | Put Event IDs in logs/traces |
| Using Management UI as a long-term TSDB | Short retention and overhead | Use Prometheus/Grafana |
| Running health checks that open AMQP connections every second | Creates churn and extra load | Use appropriate TCP/lightweight node checks |
| Purging the DLQ just to clear an alert | Loses unprocessed data | Require approval, replay/reconcile |

## 27. Hands-On Exercises

### Exercise A — Tracing from Node to Queue

In a three-node cluster, the dashboard shows `mem_alarm=true` on `mq-b` and 120 `blocked` publisher connections. List the inspection steps, explain why publishers connected to `mq-a` may also be affected, and name the metric that verifies the alarm has cleared.

### Exercise B — Comparing Two Channels

One channel has `messages_unconfirmed=300` and `messages_unacknowledged=0`; another has `messages_unconfirmed=0` and `messages_unacknowledged=300`. Identify what the publisher/consumer channels may be doing, and name two follow-up checks for each channel.

### Exercise C — Ready and Unacked Backlog

Queue `billing.payments.q` has `Ready=5,000`, `Unacked=100`, `consumers=5`, and per-consumer prefetch 20. Explain why consumer in-flight capacity may be saturated and outline a plan to inspect DB/APIs before deciding to increase concurrency.

### Exercise D — Missing Metric in Prometheus

The `/metrics` exporter still shows `rabbitmq_connections`, yet querying `rabbitmq_detailed_queue_messages_ready{queue="orders.created.q"}` returns no series. Explain how to distinguish a nonexistent queue from failing to scrape `/metrics/detailed` with the right family.

### Exercise E — Duplicates During Redelivery

During a network interruption, redelivery rate rises yet the app business DB still creates only one order. Explain how idempotency helped and why a rising broker redelivery counter **does not** by itself prove double-charging.

### Exercise F — Wrong Query Causing Double-Counting

A dashboard scrapes three nodes and uses `sum(rabbitmq_cluster_vhost_status)`, returning 3 for one vhost. Identify the aggregation bug and fix it by selecting the **cluster-wide metric once** or using a state-appropriate aggregation.

### Exercise G — Bad Routing with Confirm ACKs

A publisher sends with `mandatory=true` and a key matching no binding, receiving a confirm ACK and `NO_ROUTE`. Choose the exchange-level metric to verify the return rate, then check queue metrics to prove no enqueue occurred.

## 28. Self-Check Questions

1. How do a RabbitMQ connection and a channel differ?
2. Why is knowing all nodes are healthy not enough to conclude a quorum queue is available?
3. How do `mem_used`, `mem_limit`, and `mem_alarm` relate to each other?
4. Can a resource alarm on one node affect publishers connected to another node in the cluster?
5. How does `flow` differ from `blocked`?
6. When the connection count stays flat while opened/closed counters spike, what might be happening?
7. Does `messages_unconfirmed` belong to a publisher channel or consumer delivery?
8. Why can a channel without confirm mode enabled still report 0 unconfirmed?
9. What is the difference between `messages_ready` and `messages_unacknowledged`?
10. Why can `consumers=0` still have Unacked messages in the `basic.get` lab?
11. Does `messages=0` on a queue prove the publisher routed successfully and consumers processed everything?
12. Why can a single publish to a fanout exchange create multiple queue enqueues?
13. Can a publisher confirm ACK occur alongside `basic.return(NO_ROUTE)`?
14. Does 100% consumer capacity on an empty queue mean consumers are processing fast?
15. Why can an overly high prefetch drive up Unacked and memory usage?
16. How does `/metrics` differ from `/metrics/detailed`?
17. Why does `/metrics/detailed` return nothing when no family is specified?
18. Why shouldn't you enable per-object metrics for every channel at large scale?
19. Which metrics should a queue Ready alert combine to reduce false positives?
20. When scraping three nodes, why can't you sum every metric for a cluster total?
21. How does `rate(counter[5m])` differ from reading the `messages_ready` gauge?
22. Why doesn't a broker ACK mean the business DB has committed?
23. Should `eventId` go into a Prometheus label or structured logs?
24. When a queue has been ACKed yet DB state has not changed, which layer should you inspect?
25. After a cluster failover, which signals distinguish a queue lacking majority from a client not yet reconnected?

**Suggested answers:** (1) A TCP connection carries multiple AMQP channels; (2) queues have their own members/quorum; (3) usage/watermark/alarm; (4) yes, cluster-wide alarms can block publishing connections; (5) transient flow vs resource-alarm blocking; (6) connection churn/reconnect storm; (7) publisher outstanding confirmations; (8) confirms are not tracked; (9) undelivered vs delivered awaiting ACK; (10) one-shot polling creates no subscription; (11) no; (12) one event routes to multiple queues; (13) yes; (14) no, there is no load; (15) many in-flight deliveries; (16) node-aggregated vs selective per-object; (17) requires a family filter; (18) overhead/cardinality; (19) oldest message age, ACK rate, consumers, SLO; (20) cluster-wide metrics/replica duplicates exist; (21) per-second counter rate vs queue snapshot; (22) broker does not know business outcome; (23) structured logs/traces, not per-ID labels; (24) application audit/transaction/idempotency; (25) `quorum_status` and cluster membership vs client reconnect/connection state.

## 29. Key Takeaways

- Observe RabbitMQ along **node → connection → channel → queue → application**; do not rely on a single queue depth number to diagnose every issue.
- **Node**: memory/disk high/low watermarks, alarms, FDs/sockets, Erlang processes, inter-node availability.
- **Connection**: user/vhost, blocked/flow/running, bytes, and churn. A flat gauge can hide hundreds of reconnects per minute.
- **Channel**: publisher `messages_unconfirmed` is completely different from consumer `messages_unacknowledged`; prefetch and channel caching affect in-flight state.
- **Queue**: `messages = ready + unacknowledged` in a snapshot; inspect consumers, capacity, ingress/ACK/redelivery rates, and policies/DLQ.
- **Prometheus**: `/metrics` is aggregated by default; `/metrics/detailed` filters by family/vhost/queue for per-object metrics without excessive load.
- **Metrics are scoped**: scrape each node, distinguish node-local from cluster-wide, and never sum duplicate time series.
- **Publisher confirms and consumer ACKs do not verify business side effects**; pair with application metrics, outbox/inbox, tracing, idempotency, and DB outcomes.
- Alert on SLO/timestamps/data impact; fix root causes before scaling concurrency, altering watermarks, or purging backlogs.

## References

- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): metric groups, node/queue/connection, HTTP API, CLI, application metrics, monitoring overhead.
- [RabbitMQ — Monitoring with Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus): plugin, port 15692, `/metrics` and `/metrics/detailed` endpoints, metric families, and labels.
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): blocked publishing connections, cluster-wide alarms, and transient flow control.
- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels): channel lifecycle, churn, caching, metrics, concurrency, and resource limits.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): Ready/Unacked, queue metrics, consumer acknowledgements, and prefetch.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer capacity/utilisation, prefetch, and consumer lifecycle.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): two independent ACK mechanisms, publisher confirms, returns.
- [RabbitMQ — Reliability](https://www.rabbitmq.com/docs/reliability): redelivery, retry, data safety, node/client failures.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): members, leader, majority, queue availability, and failover.
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams): retention, offsets/lag, stream replication, metric semantics.
- [RabbitMQ — rabbitmqctl Command Reference](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): `list_connections`, `list_channels`, `list_queues`, and fields.
- [RabbitMQ — rabbitmq-diagnostics Reference](https://www.rabbitmq.com/docs/man/rabbitmq-diagnostics.8): `status`, `alarms`, `memory_breakdown`, `observer`, and cluster checks.
- [RabbitMQ — HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference): `/api/overview`, `/api/nodes`, `/api/channels`, and `/api/queues/{vhost}/{name}`.
- [Spring Boot 3.5 — AMQP](https://docs.spring.io/spring-boot/3.5/reference/messaging/amqp.html): RabbitTemplate, RabbitListener, and Spring AMQP integration.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer, Actuator endpoints, and Prometheus integration.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): `Timer.Sample`, histograms/percentiles, and label cardinality limits.

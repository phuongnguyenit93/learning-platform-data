# Monitoring Cluster Health vs. Checking Whether a TCP Port Is Open

> **Chapter:** Clustering and Availability  
> **Scope:** RabbitMQ clusters, quorum queues, Java/Spring AMQP, and production operations. Distinguishes TCP checks, single-node health, cluster availability, per-queue serviceability, and end-to-end business completion. Covers RabbitMQ CLI/HTTP API/Prometheus, Kubernetes liveness/readiness, synthetic messaging probes, alerting, and incident runbooks.

## 1. Scenario: Port 5672 Is Open Yet Orders Stop Processing

An ordering platform runs a three-node RabbitMQ cluster and Spring Boot. The load balancer probes TCP port `5672` and marks all three backends **UP**. When the node hosting a quorum queue's leader is isolated from most replicas, applications can still open TCP sockets or even establish some AMQP connections, yet messages targeting that critical queue fail to confirm on time.

A naive dashboard might display:

```text
Node A TCP 5672: OPEN
Node B TCP 5672: OPEN
Node C TCP 5672: OPEN
Load balancer: 3/3 healthy

orders.created.q:
  queue type: quorum
  online members reachable to leader: insufficient majority
  publisher confirms: timed out
  consumer ACK rate: near zero
  oldest pending order: increasing
```

This contrast shows: **"port open" is a network observation, not proof that the messaging service is working properly.**

TCP checks remain useful and **should be kept simple** for certain readiness probes. Yet concluding a RabbitMQ system meets its SLO requires multi-layered visibility: is the broker app running, do nodes reach each other, do quorum queues hold leaders/majorities, do producers get confirms, do consumers ACK after processing, and is business latency within limits?

### Learning Objectives

After this lesson, learners will be able to:

1. Accurately explain the meaning and limits of TCP connect, TLS handshake, AMQP login, broker process health, and cluster/queue health.
2. Distinguish **liveness**, **readiness**, **availability**, **data safety**, and **business-level success**.
3. Use RabbitMQ CLI, Management HTTP API, and Prometheus checks for their intended purposes.
4. Verify quorum membership/leaders per individual queue or stream instead of counting cluster nodes alone.
5. Build cost-effective dashboards, alerts, and synthetic end-to-end probes.
6. Configure Kubernetes liveness/readiness avoiding restart storms and startup deadlocks.
7. Diagnose incidents using a signal matrix: resource alarms, network partitions, consumer stalls, queue backlogs, unroutable messages, and publisher confirm timeouts.
8. Tie broker monitoring to Java/Spring AMQP, publisher confirms, consumer acknowledgements, DLQs, and idempotency.

## 2. Each Check Answers a Different Question

| Check | What it answers | What it does **NOT** prove |
| --- | --- | --- |
| TCP connect to `5672` or `5671` | A listener accepts TCP from the probe location | RabbitMQ finished booting, auth works, queues operate |
| TLS handshake to AMQPS | Endpoint presents a cert and negotiates TLS | AMQP login, permissions, queue quorum, publish confirm |
| AMQP handshake/login | Credentials/vhost/protocol work for that client | Every queue has leader/majority, consumers process work |
| `rabbitmq-diagnostics ping` | Erlang VM/CLI distribution responds | Queues aren't stuck, vhosts healthy, no resource alarms |
| `check_running` | RabbitMQ application is running rather than stopped/paused | A specific quorum queue is writable |
| `check_local_alarms` | No local resource alarms per check | Consumer ACKs succeed or entire app is healthy |
| `cluster_status` | Membership view and reachable nodes from queried node | Every quorum queue has enough online replicas |
| Queue `quorum_status` | Leader/followers and state of that specific quorum queue | Business side effects committed |
| HTTP `ready-to-serve-clients` | Node ready for clients per check conditions | Routing, confirms, consumer ACK, E2E success |
| Publisher confirm + mandatory return | Publish attempt confirmed and routed/returned per observation | Consumer finished processing |
| Consumer ACK + business database | Broker/app stages completed at each milestone | Zero chance of duplicate deliveries |

**An "UP" indicator means nothing unless you know what question it asks.** Labeling `TCP:5672` as "RabbitMQ Healthy" on dashboards causes on-call teams to misjudge incident severity.

```mermaid
flowchart TD
    TCP[TCP port reachable] --> TLS[TLS + AMQP handshake]
    TLS --> NODE[Node runtime + RabbitMQ app]
    NODE --> CLUSTER[Cluster membership and partitions]
    CLUSTER --> QUEUE[Queue leader / quorum / consumers]
    QUEUE --> PUB[Publisher routing + confirm]
    PUB --> PROC[Consumer ACK + business commit]
    PROC --> SLA[Business latency and SLO]
    NOTE[Each layer needs its own evidence] -.-> NODE
    NOTE -.-> SLA
```

Do not read this diagram as a rigid one-way dependency chain. For instance, the Management API can fail while the messaging data plane works fine; one queue can be healthy while another lacks quorum; a consumer can be up while its downstream database stalls.

## 3. Two Different Goals: Kubernetes Probes vs. System-Wide Monitoring

Two distinct needs are often conflated:

- **Orchestration probes:** decide when a pod receives traffic or needs a process restart. Prioritize simplicity, speed, stability, and minimal false positives.
- **Production monitoring/alerting:** pinpoint **why** and **where** service degrades across nodes, clusters, vhosts, queues, tenants, producers, consumers, or business logic.

A deeper check **is not always better for liveness/readiness**. RabbitMQ recommends lightweight Kubernetes probes; the RabbitMQ Cluster Operator can use a **TCP readiness probe on the AMQP port and omit liveness probes**. That sensibly avoids Kubernetes repeatedly restarting a node temporarily lacking quorum and worsening recovery.

At the same time, operators must still rely on Prometheus, cluster/quorum checks, and application metrics to verify whether the system meets SLOs.

### Liveness, Readiness, and SLAs

| Purpose | Typical action on failure | Should it depend on queues on other nodes? |
| --- | --- | --- |
| **Liveness** | May restart an unrecoverable stuck process | **Usually no**; avoid restarts over transient network/quorum faults |
| **Node readiness** | May temporarily stop routing new connections to node | Lightweight node-lifecycle checks only; avoid requiring every queue healthy |
| **Cluster/service monitoring** | Alert, investigate, operational intervention | **Yes**, inspect membership, alarms, quorums, and flows |
| **Application readiness** | Is the app ready to serve a specific feature? | May depend on RabbitMQ, while avoiding cascades and understanding trade-offs |
| **Business SLO** | Measures impact on users/orders | **Yes**; verify processing latency and final outcomes |

Never trigger broker restarts on "consumer queue empty" alerts. An empty queue can be completely normal.

## 4. Node Level: A Running Process Does Not Mean RabbitMQ Is Ready

Diagnostic tiers documented by RabbitMQ:

```bash
# Basic tier: Erlang VM and CLI reachability.
rabbitmq-diagnostics -q ping

# Detailed node/runtime metadata.
rabbitmq-diagnostics -q status

# Is the RabbitMQ application running?
rabbitmq-diagnostics -q check_running

# Any resource alarms on the local node?
rabbitmq-diagnostics -q check_local_alarms

# Cluster-related alarms visible from this node.
rabbitmq-diagnostics -q alarms

# Verify no virtual hosts are in an error state.
rabbitmq-diagnostics -q check_virtual_hosts

# Inspect active listeners.
rabbitmq-diagnostics -q listeners
```

Run these with proper admin privileges. RabbitMQ CLIs typically use Erlang distribution and cookies, so **CLI auth or node-name resolution errors** do not automatically prove the AMQP data plane stopped.

### Check Semantics

| Check | Watch out for |
| --- | --- |
| `ping` | Very lightweight; proves only CLI-to-runtime reachability |
| `status` | Gives node details, still does not verify end-to-end flow |
| `check_running` | Detects stopped or paused RabbitMQ application |
| `check_local_alarms` | Fails when node triggers local alarms like memory/disk |
| `alarms` | Investigates resource alarms; may need cluster-wide checks |
| `check_virtual_hosts` | Detects malfunctioning virtual-host dependencies |
| `listeners` | Shows registered ports/protocols; does not test message routing |

A node passing `ping` can still suffer a **memory alarm**, flow control, or zero active consumers. Deep checks can also fail under CPU contention and cause false positives—so observe **multiple signals** rather than turning one command into the sole definition of health.

### Why Avoid Running CLI Health Checks Every Second?

Every CLI invocation spawns an Erlang distribution client incurring connection, authentication, and data-collection cost. On large clusters or busy nodes, hammering deep CLI checks on every pod every second adds overhead and slows boot/recovery.

Prefer **metric scraping** for continuous monitoring; reserve CLI checks for event-driven diagnostics or low-frequency operational checks.

## 5. TCP Port 5672 Is Open—Where Can Things Still Be Wrong?

A TCP listener can accept connections even when:

1. RabbitMQ is mid-startup and not yet serving key business flows.
2. The node has a memory/disk alarm, blocking or throttling publishers.
3. Clients fail auth or lack vhost permissions.
4. Cluster is partitioned: an isolated node keeps its AMQP port open while quorum queues lack majority.
5. Queues were deleted or bindings altered, making messages unroutable/returned.
6. A queue has zero consumers; backlog climbs while the broker completes TCP SYN/ACK.
7. Consumers stay connected yet hang on the database, driving `unacked` up.
8. RPC replies never arrive even though requests entered the broker.
9. TLS certificates are expired or mismatch real client hostnames.
10. Load balancer sees one healthy node while the queue leader sits across a severed link.

### Counter-Intuitive Example

```text
HTTP load balancer health check: TCP 5672 -> PASS
AMQP client login: PASS
Exchange declaration: PASS
Publish to orders.events: call returned
Publisher confirm: TIMEOUT
Queue orders.created.q: no available quorum
Business orders completed: 0
```

Here **succeeding TCP and AMQP connections do not contradict failing publishes**. The measurements probe different layers.

## 6. Cluster Health Differs from Single-Node Health

A RabbitMQ cluster consists of multiple Erlang nodes sharing metadata and exchanging data. A three-node cluster can enter a state where:

- A sees A and B, yet cannot reach C.
- C keeps TCP open and accepts new client connections.
- Quorum queues have differing memberships/leaders, leaving some with majority and others without.
- One node hits a memory alarm, impacting publishes beyond just that node.

```mermaid
flowchart TB
    subgraph Side1["Network segment 1"]
      A[Node A reachable]
      B[Node B reachable]
      A <-->|Erlang distribution| B
    end
    subgraph Side2["Network segment 2"]
      C[Node C TCP open]
    end
    A -.->|Partition| C
    B -.->|Partition| C
    APP[Spring Boot Publisher] -->|TCP / AMQP can connect| C
    S[Quorum queue with 3 replicas] -->|Majority A + B| Side1
```

To verify the cluster, inspect:

```bash
rabbitmqctl cluster_status

# Diagnostic cluster status command.
rabbitmq-diagnostics cluster_status

# When suspecting a partition, check logs/metrics across ALL nodes.
# Never conclude from a single cluster_status snapshot.
```

**Important:** cluster status queried from one node reflects **only that node's perspective**. During network partitions, gather logs/metrics from multiple nodes, compare reachable peer lists, and correlate client telemetry across network segments.

### Cluster Has Enough Nodes Yet a Queue Is Still Unavailable

Three nodes in cluster membership do not guarantee every quorum queue has three online replicas. A queue might have one or three members, and each queue has its own leader.

Distinguish:

- **Cluster members:** total Erlang nodes in the cluster.
- **Queue replicas/members:** replicas belonging to **a specific queue**.
- **Online replicas:** queue members currently able to participate in consensus.
- **Leader availability:** leader exists and can coordinate operations.
- **Majority:** online members needed to make progress under protocol rules.

## 7. Checking Quorum Queues Per Individual Queue

For a quorum queue with `N` replicas:

```text
majority = floor(N / 2) + 1

N = 3 -> majority = 2
N = 5 -> majority = 3
```

Illustrative table:

| Queue | Replica members | Online | Has majority? | Conclusion |
| --- | ---: | ---: | --- | --- |
| `orders.created.q` | 3 | 3 | Yes | Quorum met; still monitor processing |
| `orders.created.q` | 3 | 2 | Yes | Can continue, with reduced redundancy |
| `orders.created.q` | 3 | 1 | **No** | Cannot commit normally |
| `reports.jobs.q` | 1 | 1 | Yes | Zero member fault tolerance |
| `payments.events.q` | 5 | 3 | Yes | Majority intact, redundancy reduced |

These are theoretical majority examples, **not live cluster numbers**. Never assume a queue has three replicas simply because the cluster has three nodes.

Diagnostic commands:

```bash
# Inspect the exact queue and vhost of interest.
rabbitmq-queues quorum_status -p /orders orders.created.q

# Is a node quorum-critical if stopped?
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

Both commands ask **different questions**:

- `quorum_status`: leader/followers and state of **the queried queue**.
- `check_if_node_is_quorum_critical`: whether **stopping the checked node** risks stripping quorum from any queue/stream.

If **node-is-quorum-critical** flags a node as unsafe to shut down, never treat it as "restart node to heal." It guides **safe maintenance/drain decisions**, not general liveness.

### Quorum-Critical Does Not Mean the Node Is "Broken"

A healthy node can be a **vital** member of a queue sitting right at minimum majority. This check blocks shutdown because the **node is too important**, not because it failed. Wiring it into Kubernetes liveness creates paradoxical behavior: **restarting the very node you must not stop**.

## 8. HTTP Health Checks via the Management API

With `rabbitmq_management` enabled, RabbitMQ exposes HTTP API health checks on the Management listener (commonly `15672` or HTTPS `15671` when configured).

| Endpoint | Primary question | Limitation |
| --- | --- | --- |
| `GET /api/health/checks/local-alarms` | Does the queried node have local resource alarms? | Does not prove end-to-end routing |
| `GET /api/health/checks/alarms` | Are any cluster-scoped resource alarms active? | Misses many forms of consumer stalls |
| `GET /api/health/checks/virtual-hosts` | Are vhost components running per check? | Does not prove queues have consumers |
| `GET /api/health/checks/protocol-listener/amqp` | Is an AMQP listener active? | Does not verify login and publishing |
| `GET /api/health/checks/ready-to-serve-clients` | Is node in-service with AMQP/AMQPS listener under connection limits? | **Does not** prove a specific quorum queue is writable |
| `GET /api/health/checks/node-is-quorum-critical` | Is shutting down this node safe per quorum-critical check? | Not a general liveness or readiness probe |

Verify endpoints and exact semantics against your **running RabbitMQ version**. Health endpoints normally return **HTTP 200** when passing and **503** when failing; never blindly interpret `401/403` auth errors or unreachable Management listeners as data-plane failures.

Query example **in an environment with HTTPS and authorized monitoring credentials**:

```bash
# Restricted-permission curl config file containing authentication.
# Never pass passwords/tokens directly on the command line.
curl --fail --silent --show-error \
  --config /run/secrets/rabbitmq-monitoring.curlrc \
  https://rmq1.internal:15671/api/health/checks/ready-to-serve-clients

curl --fail --silent --show-error \
  --config /run/secrets/rabbitmq-monitoring.curlrc \
  https://rmq1.internal:15671/api/health/checks/alarms
```

The curl config file is an **infra-provisioned dependency**, not created by this lesson. Protect credentials, verify TLS CA/hostname, and never use `-k` to bypass certificate checks in production.

### Warning on the "quorum-critical" Endpoint

`node-is-quorum-critical` returns 200 when the node is **not** deemed quorum-critical, and 503 when stopping it **risks** breaking queue/stream quorum. Thus:

- 503 does not necessarily mean the node cannot serve AMQP.
- Never use this 503 to trigger node restarts.
- Use it to gate **maintenance safety checks**, paired with queue membership and cluster status.

## 9. Health Checks vs. Deep End-to-End Synthetic Tests

A **publish → confirm → consume → DB commit → ACK** test yields strong proof for a specific business path, yet **should not run every few seconds as a pod liveness probe**.

```mermaid
sequenceDiagram
    participant SYN as Synthetic Tester
    participant P as Spring Publisher
    participant R as RabbitMQ
    participant C as Test Consumer
    participant DB as Probe Store
    SYN->>P: Request probe with unique eventId
    P->>R: Publish to dedicated test exchange
    R-->>P: Publisher confirm and no return
    R->>C: Test message delivery
    C->>DB: Record completion by eventId
    DB-->>C: COMMIT
    C-->>R: Consumer ACK
    SYN->>DB: Check completion within deadline
    DB-->>SYN: Success / timeout
```

Notes:

- Probes must use **dedicated test exchanges/queues**, never injecting synthetic messages into real order queues.
- Probes need **unique message/correlation IDs**, controlled TTL/retention, and cleanup.
- Publisher confirms do not replace business completion; collect consumer and store evidence.
- If the probe uses a **test database separate from production**, it proves only that probe path—not every real order flow.
- Keep synthetic traffic frequency modest to avoid queue bloat or metric cardinality spikes.
- Do not ping only from the local node; probe from the **real client perspective** through proper DNS/LB/TLS/vhost/auth.
- A passing probe **does not prove exactly-once**; if retried on timeout, the probe consumer must be idempotent.

### Clear Status Milestones

| Milestone | Meaning |
| --- | --- |
| TCP connection succeeded | Network path to AMQP listener works |
| AMQP authentication succeeded | Client accepted by broker |
| Publish method returned | No guarantee yet of broker commit/routing |
| Publisher confirm ACK | Broker accepted responsibility per queue mechanics |
| Mandatory return | Message failed to route to an appropriate queue |
| Consumer delivery | Worker received message |
| Business COMMIT | Business result durably persisted |
| Consumer ACK | Broker notified delivery processing finished |
| SLA result | All required milestones completed within deadline |

Never infer "data lost" from a publisher confirm timeout: the broker may have committed before the confirm response dropped. Retry with the same business event ID and apply idempotency.

## 10. Prometheus Monitoring: Scrape **Every Node**

RabbitMQ recommends Prometheus/Grafana for long-term monitoring. The `rabbitmq_prometheus` plugin exposes metrics, defaulting to TCP `15692`.

```bash
# On an authorized test node.
rabbitmq-plugins enable rabbitmq_prometheus

# Default metrics endpoint.
curl --fail --silent --show-error \
  http://rmq1.internal:15692/metrics
```

Use plaintext HTTP internally only on genuinely protected networks; otherwise enable auth/TLS or an infrastructure proxy. Never expose metrics/Management UIs publicly.

### Why Scrape Every Individual Node?

Each node exposes its own node-specific metrics. If Prometheus scrapes only `rmq1`:

- You may miss memory/disk alarms or real load on `rmq2`.
- A partitioned node loses telemetry differently across views.
- Cluster-wide data is incomplete while nodes remain unscraped.

Illustrative Prometheus config:

```yaml
scrape_configs:
  - job_name: rabbitmq
    scrape_interval: 30s
    static_configs:
      - targets:
          - rmq1.internal:15692
          - rmq2.internal:15692
          - rmq3.internal:15692
```

In Kubernetes with the RabbitMQ Cluster Operator, prefer ServiceMonitor/PodMonitor integration per Operator docs. Pick scrape intervals based on load and alert resolution rather than blindly scraping every 1 second.

### Aggregated vs. Per-Object Metrics

| Endpoint | Strengths | Caveats |
| --- | --- | --- |
| `/metrics` | Default aggregated metrics; smaller, predictable payload | Lacks per-queue labels in many areas |
| `/metrics/per-object` | Granular per-queue/connection/object stats | High overhead when object counts are large |
| `/metrics/detailed` | Select specific metric families and vhosts | Must specify families/filters; returns nothing extra by default |

Example querying only needed families:

```text
GET /metrics/detailed?vhost=orders&family=queue_coarse_metrics&family=queue_consumer_count
```

On large clusters with tens of thousands of queues/connections, scraping full per-object endpoints too frequently causes heavy overhead. Enable only metrics needed to answer real questions, and never put high-cardinality event IDs or raw routing keys into labels.

## 11. Node, Cluster, Queue, and Application Metrics

### 11.1. Node Metrics

- CPU/scheduler utilization, memory usage, free disk.
- Disk/memory resource alarms and connection blocking.
- File descriptors and socket usage.
- Active connections/channels, connection churn, channel exceptions.
- Erlang process counts, network throughput, TLS/connection failures.
- Restart counts and uptime; never "normalize" restart loops.

### 11.2. Cluster Metrics

- Expected vs. reachable/online node counts.
- Network partition indicators and membership changes.
- Queue/stream leader transitions.
- Quorum-critical nodes and online replica counts on critical queues.
- Metadata store availability and management status where applicable.
- Cross-node version/config/secret consistency, especially after rolling upgrades.

### 11.3. Queue-Level Metrics

- `messages_ready`: messages awaiting delivery.
- `messages_unacknowledged`: messages delivered, awaiting ACK.
- Consumer count, deliver rate, ACK rate, redelivery rate.
- Oldest message/job age or business wait time.
- Quorum members, leader, and queue state.
- Retry queue/DLQ depth and dead-letter rate where tracked.

### 11.4. Application Metrics

- Published logical events, confirmed publishes, returned/nacked/in-doubt attempts.
- Listener completion rate and processing latency p50/p95/p99.
- Business COMMIT rate, end-to-end latency, oldest pending business job.
- Idempotency hits/duplicate events, retry attempts, DLQ outcomes.
- Connection recoveries, channel close reasons, authentication failures.
- Downstream HTTP `429/5xx`, database pool wait, and timeouts.

**Broker queue metrics cannot see all business states.** For example, RabbitMQ may show `ready=0` while the API shows 200 unprocessed orders: messages might be `unacked`, dead-lettered, or ACKed prematurely by workers before DB commit.

## 12. What Makes a Practical Dashboard?

```mermaid
flowchart LR
    N1[Node 1 /metrics] --> P[(Prometheus)]
    N2[Node 2 /metrics] --> P
    N3[Node 3 /metrics] --> P
    APP[Java / Spring Micrometer] --> P
    PROBE[Synthetic business probe] --> P
    P --> G[Grafana dashboards]
    P --> A[Alertmanager / On-call]
```

Suggested dashboard rows:

| Row | Chart group | Primary question |
| --- | --- | --- |
| **1. Cluster overview** | Node count/up, partitions, alarms, leader changes | Is anything abnormal across the cluster? |
| **2. Node resources** | Memory, disk, file descriptors, CPU, connections | Any risk of flow control or saturation? |
| **3. Critical queues** | Ready/unacked, ACK rate, consumers, online quorum members | Are critical business queues working? |
| **4. Publish outcomes** | Confirm ACK/NACK, mandatory returns, confirm latency | Are messages entering brokers/queues cleanly? |
| **5. Processing outcomes** | Business completion latency, retry/DLQ, idempotency | Are end users actually being served? |
| **6. Recovery** | Reconnects, restart counts, quorum changes, time-to-recover | How is the system recovering? |

A dashboard showing green for `TCP reachable`, `CPU<80%`, and `disk free>20%` still misses major failure modes: a specific queue losing quorum, wrong routing keys, or stalled worker ACKs.

## 13. Key Signal Trio: Ready, Unacked, and ACK Rate

Read these metrics together rather than in isolation:

| Ready | Unacked | ACK rate | Likely meaning |
| --- | --- | --- | --- |
| High, rising | Low | Low | Missing consumers, routing/consumer startup failure, or prefetch bottleneck |
| High, rising | High | Low | Slow workers or downstream bottleneck |
| Low | High | Low | Messages held by workers failing to finish processing |
| Low | Low | High | Load processing smoothly if business latency is healthy |
| Low | Low | Low | Possibly **zero load**; not enough alone to claim a failure |
| DLQ growing | Any | Any | Poison messages, validation bugs, retry exhaustion |

`messages_ready=0` does not mean zero remaining work. If workers pull messages with high prefetch and stall on the database, `messages_unacknowledged` climbs and application SLOs breach.

### Backlog Estimation Formula

When arrival rate `λ` (messages/sec) exceeds completion rate `μ`, the queue grows roughly at:

```text
backlog_growth_rate ≈ max(0, incoming_rate - successful_ack_rate)
```

This is a rough estimate; separate requeues/redeliveries, consumer ACKs, and business completions. A misbehaving listener could ACK rapidly while business logic fails.

A more actionable SLO than raw message count is **age of the oldest pending event** or **p99 end-to-end latency**, since 10,000 queued jobs mean very different things at 100,000 jobs/sec vs. 10 jobs/sec.

## 14. Quorum Queue Health and Rolling Maintenance Planning

In clusters running quorum queues, never restart a node solely because "a load balancer returned 503."

Example: three-node cluster, three-replica queue:

| State | Majority | Operational action |
| --- | --- | --- |
| 3/3 online | 2 | Safe to plan rolling restart after checking critical-node status |
| 2/3 online | 2 | Redundancy already degraded; **avoid** restarting another member |
| 1/3 online | 2 | Queue lacks quorum; prioritize recovering missing members/data |
| 2/3 online with network partition | 2 | Inspect majority side; avoid actions taking down another node |

No node should ever be blindly "killed on failed health check" if it is holding cluster/queue majority together.

With the RabbitMQ Kubernetes Operator supporting quorum status, `RabbitmqCluster`'s `status.quorumStatus` highlights **quorum-critical** nodes for maintenance. This guides shutdown safety, not queue SLAs—still cross-check metrics, queue state, and client behavior.

### Kubernetes Startup Deadlock Issue

An overly strict readiness probe (requiring **every node up and every quorum queue healthy**) can block StatefulSet rolling starts. Some metadata stores, such as Khepri, require a majority of nodes to finish startup. If the orchestrator waits for the first pod to pass readiness **before** creating the second pod, startup deadlocks waiting for peers that readiness demands.

RabbitMQ advises against configuring probes that demand full cluster health in a way that blocks boot ordering. Keep probes lightweight, align pod management/upgrade policies with operator guidance, and move **cluster-level health checks** into dedicated monitoring/alerting.

## 15. Kubernetes: Lightweight Readiness Example Avoiding Peer-Induced Restarts

Illustrative Pod/StatefulSet fragment:

```yaml
spec:
  containers:
    - name: rabbitmq
      image: rabbitmq:4-management
      ports:
        - name: amqp
          containerPort: 5672
      readinessProbe:
        tcpSocket:
          port: amqp
        periodSeconds: 10
        timeoutSeconds: 2
        failureThreshold: 3
      # Do not add a livenessProbe running deep cluster checks.
      # With RabbitMQ Cluster Operator, prefer operator defaults.
```

This is a **minimal instructional snippet**, incomplete for production deployment: you still need StatefulSet/Operator, persistent storage, peer discovery, secrets, pod topology, resource requests/limits, network policies, and quorum-safe rollouts.

Why choose TCP readiness here?

- Low overhead, minimal false positives during startup/upgrades.
- Independent of peers, avoiding keeping one pod unready just because another hasn't booted yet.
- Tells the orchestrator the listener accepts TCP—an appropriate **bounded** orchestration signal.
- **TCP pass is never treated as proof that queues/SLOs are healthy**, as separate monitoring handles those.

### Never Restart on a Memory Alarm

Traffic spikes can trigger memory alarms. If a liveness probe runs `check_local_alarms` and fails, Kubernetes restarts the broker; restarts prolong downtime, trigger leader failovers, cause consumer redeliveries, and risk destroying quorum if multiple pods restart together. That is **counterproductive**.

Alert operators on memory/disk alarms, apply producer throttling/admission control, inspect connection churn/prefetch/backlogs, and tune capacity—never treat resource pressure as a reason to kill nodes.

## 16. When to Use HTTP Health Endpoint `ready-to-serve-clients`?

`GET /api/health/checks/ready-to-serve-clients` operates at **the node level**. Per RabbitMQ's API, it checks conditions such as:

- Node is **in service**.
- At least one AMQP or AMQPS listener is active.
- Connection count is below the node's configured limit.

This helps check whether a node is eligible to accept client connections, particularly in admin workflows. Yet this check **does not test publishing, does not test exchange routing, and does not guarantee every queue's quorum**.

**Never conclude:** HTTP 200 from this endpoint = all business messages are processing within SLA.

If the Management plugin is down or blocked by firewall/credentials, the endpoint may fail even while the AMQP data plane works cleanly. When monitoring via HTTP, separate **collector/management-plane errors** from **messaging-plane failures**.

## 17. Actionable Alerts Without Alert Storms

A useful alert carries **ownership, sustain duration, and a runbook**. Avoid waking on-call over single-sample blips.

| Alert | Suggested condition | Initial action |
| --- | --- | --- |
| **RabbitMQ metrics target down** | One node `up=0` sustained past threshold | Verify node, network, exporter, maintenance |
| **Cluster member missing** | Reachable nodes below expected | Check cluster status, partitions, node logs |
| **Quorum queue unavailable** | Critical queue lacks majority/leader | Do not restart more members; restore quorum |
| **Node quorum-critical during maintenance** | Shutdown would break quorum | Pause rollout/eviction, recover replicas |
| **Resource alarm** | Sustained memory/disk alarm | Shed load and investigate capacity/flow control |
| **Confirm timeouts/NACKs/returns** | Rate exceeds baseline/SLO | Inspect routing, quorum, disk/network |
| **No consumer on critical queue** | Consumer count 0 outside maintenance | Check listener app, credentials, deployments |
| **Backlog age SLO breach** | Oldest pending job past threshold | Inspect throughput and downstream bottlenecks |
| **Unacked high / ACK rate low** | Many in-flight deliveries stuck | Check workers, DB pools, prefetch, poison messages |
| **DLQ growth** | Failed messages rising unhandled | Triage error types, halt retry storms |
| **Synthetic E2E fail** | Repeated probe failures within deadline | Check producer, broker, consumer, and data store |

### Example Prometheus Rule for Telemetry Availability

```yaml
groups:
  - name: rabbitmq-observability
    rules:
      - alert: RabbitMQMetricsEndpointDown
        expr: up{job="rabbitmq"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus cannot scrape a RabbitMQ target"
          description: "Inspect node reachability, exporter and cluster state."
```

This alert **only confirms Prometheus failed to scrape a target**—**never mislabel it "QuorumQueueUnavailable."** Exact queue/alarm metric names depend on RabbitMQ version, Prometheus endpoint families, and label configs; check actual `/metrics` or `/metrics/detailed` output before authoring alert expressions.

### When Should an Alert Page Urgently?

Base severity on user impact:

- Queue `payments.events.q` loses quorum during payment hours → critical incident.
- One node's Prometheus target drops during an approved maintenance window while queues keep serving → lower severity.
- Queue `email.notifications.q` backlog grows within a generous 24-hour SLA → investigate, not necessarily an immediate page.

Derive thresholds from **SLOs and capacity**, never blindly copy numbers from another environment.

## 18. Java/Spring AMQP: Observing the Send Path Instead of Just "Called Send"

A Java app can call `RabbitTemplate.convertAndSend` and return normally while the broker hasn't confirmed receipt. To measure publish reliability, use correlated publisher confirms and mandatory returns.

Spring Boot example:

```yaml
spring:
  rabbitmq:
    addresses: rmq1.internal:5672,rmq2.internal:5672,rmq3.internal:5672
    virtual-host: orders
    username: orders_service
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
        concurrency: 3
```

This illustrates a test config using plaintext AMQP on a protected network; production requires AMQPS/TLS and secure secret injection. The confirms/returns flags **do not automatically record metrics** unless the app inspects callbacks/futures.

### Publisher Classifying Outcomes

```java
package com.example.orders.messaging;

import java.util.UUID;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ConfirmedOrderPublisher {

    private final RabbitTemplate rabbitTemplate;

    public ConfirmedOrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public enum Outcome {
        CONFIRMED_ROUTED, NACKED, RETURNED, IN_DOUBT
    }

    public Outcome publish(String eventId, String payload)
            throws InterruptedException {

        CorrelationData attempt =
                new CorrelationData(eventId + ":" + UUID.randomUUID());

        try {
            rabbitTemplate.convertAndSend(
                    "orders.events", "orders.created", payload,
                    message -> {
                        message.getMessageProperties().setMessageId(eventId);
                        return message;
                    },
                    attempt);

            CorrelationData.Confirm confirm =
                    attempt.getFuture().get(5, TimeUnit.SECONDS);

            if (!confirm.isAck()) {
                return Outcome.NACKED;
            }
            if (attempt.getReturned() != null) {
                return Outcome.RETURNED;
            }
            return Outcome.CONFIRMED_ROUTED;
        } catch (TimeoutException | java.util.concurrent.ExecutionException
                 | org.springframework.amqp.AmqpException ex) {
            // Never conclude the message was lost.
            return Outcome.IN_DOUBT;
        }
    }
}
```

Explanation:

- `eventId` is the business ID **preserved across retries**; `CorrelationData` gets a unique ID per publish attempt.
- `getFuture()` yields the publisher confirm when correlated confirms are enabled on the connection factory.
- `getReturned()` catches unroutable mandatory publishes when returns are enabled, requiring matching template/connection-factory/topology setup.
- `IN_DOUBT` means **unknown whether the broker committed**, not guaranteed loss.
- In production, a ledger/outbox must persist events before publishing for retries and reconciliation; this example focuses on classification.
- For high-throughput publishing, use async futures/callbacks with bounded in-flight counts instead of blocking per message.

Even when confirms and returns look clean, consumers can still stall. Measure **consume success** and **business commits** separately.

## 19. Consumer Health: ACK Is a Signal, Not the Entire Result

Spring listener example:

```java
package com.example.orders.messaging;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedListener {

    private final OrderService orderService;

    public OrderCreatedListener(OrderService orderService) {
        this.orderService = orderService;
    }

    @RabbitListener(queues = "orders.created.q")
    public void onOrderCreated(String eventId) {
        // Service must commit state/idempotency inside the database.
        orderService.processOnce(eventId);

        // With Spring AUTO ACK: container ACKs once method succeeds.
    }
}
```

What to monitor:

1. Listener invocation rate.
2. Processing duration p95/p99.
3. Success/failure counts and exception causes.
4. Database transaction commit counts.
5. Redeliveries and duplicate business IDs.
6. Consumer ACK rate, unacked messages, and retry/DLQ depths.
7. Downstream dependency latency, pool exhaustion, and `429/5xx` responses.

**Never swallow exceptions and return normally** when business processing actually failed: under `AcknowledgeMode.AUTO`, the container will ACK the delivery. A consumer could make the queue look "healthy" with a high ACK rate while silently dropping every event.

Spring's `AcknowledgeMode.AUTO` **differs** from broker `autoAck=true`. It ACKs after the synchronous listener finishes; offloading work to an async executor and returning immediately causes premature ACKs. For async work, design explicit completion/ACK handling.

## 20. Spring Boot Actuator Health Is Not Cluster Health

Spring Boot Actuator provides a Rabbit health contributor when AMQP and Actuator are configured. It checks basic connectivity/interaction with RabbitMQ from the app's view; **it does not prove** every quorum queue holds majority or all workflow messages are completing.

Illustrative app health groups config:

```yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      group:
        readiness:
          include: readinessState,rabbit
```

**Caution:** adding `rabbit` to readiness across **every application** can flip all service pods NotReady together during brief broker blips, cascading HTTP unavailability. For apps serving read-only endpoints independent of RabbitMQ, that is overly strict. Decide based on **actual functional dependencies** and graceful-degradation plans.

- Never put remote RabbitMQ dependencies into **liveness** just to restart apps when the broker hiccups.
- If using Rabbit readiness, define which HTTP endpoints still serve during broker outages.
- Monitor connection recovery and publisher confirms separately.
- For cluster/quorum health, use RabbitMQ monitoring; Actuator's Rabbit check is strictly **a client-side signal**.

### Should You Write a Custom HealthIndicator Querying Queues on Every Poll?

Possible, yet rarely a good default. A health endpoint polled frequently by Kubernetes or LBs would open extra AMQP channels/operations on an already busy broker. Even passive-declaring a queue only proves the queue existed/was reachable on that connection at that instant—**not end-to-end success**.

If dependency-specific readiness is needed, cache results briefly, enforce timeouts, rate-limit polls, and track slow broker calls separately. Put deep checks into periodic synthetic monitoring rather than liveness.

## 21. Incident Matrix: Same "TCP OPEN," Different Root Causes

| Symptom | TCP | Broker node | Queue / business | First diagnostic step |
| --- | --- | --- | --- | --- |
| AMQP process just started | May be open | Startup incomplete | Nothing processed yet | Startup logs, readiness lifecycle |
| Resource alarm | OPEN | Node up in flow control | Slow confirms, growing backlog | `alarms`, memory/disk, connection blocking |
| Single queue lost quorum | OPEN | Nodes may be running | That queue cannot make progress | `quorum_status` and majority |
| Network partition | OPEN on multiple nodes | Divergent cluster views | Some queues unavailable | Cluster status from all sides, logs |
| Queue has no consumers | OPEN | Healthy | Ready rising, low ACK rate | Consumer count, listener rollout |
| Consumer stuck on DB | OPEN | Healthy | Unacked rising, high latency | DB pool, thread dumps, unacked |
| Binding deleted | OPEN | Healthy | Publishes unroutable | Mandatory returns, topology diff |
| App lacks permissions | OPEN | Healthy | AMQP `ACCESS_REFUSED` | AuthN/authZ, vhost permissions |
| Bad TLS certificate | OPEN | Listener may be up | Client TLS handshake fails | CA/SAN/expiry and endpoint |
| DLQ cannot route | OPEN | Healthy | Retry failures vanish/miss DLQ | DLX/bindings/recoverer/policy |
| Leader just moved | OPEN | Recovery underway | Brief confirm timeouts | Leader state, reconnect timeline |
| Monitoring plugin down | AMQP may be OPEN | Data plane may be healthy | Business may still work | Separate exporter/management vs. broker |
| Client pinned to 1 node | Surviving nodes OPEN | Cluster may be healthy | App fails to reconnect | Connection factory endpoints, DNS/LB |

This matrix proves **you cannot decide remediation from a TCP check**, especially when a wrong restart could take down the very node holding quorum.

## 22. Runbook for Handling a "RabbitMQ Not Healthy" Alert

### Step 1 — Identify Scope and Impact

- One node, the whole cluster, one vhost, one queue, or one application?
- Are producers failing publishes or are consumers slowing down?
- Are confirmed messages missing reconciliation, or only `IN_DOUBT` publish attempts?
- Are users seeing elevated latency/errors? Which SLO is breaching?
- Were there recent deploys, credential rotations, TLS changes, or network policy edits?

### Step 2 — Check Monitoring Isn't Misleading You

- Is Prometheus scraping all nodes? Does `up=0` mean exporter down or node down?
- Are timestamps current or displaying stale metrics?
- Does the Management HTTP API have its own auth/TLS issue?
- Are LB health checks measuring TCP, HTTP, AMQP, or business paths?

### Step 3 — Diagnose Nodes and Cluster

```bash
rabbitmq-diagnostics -q ping
rabbitmq-diagnostics -q check_running
rabbitmq-diagnostics -q alarms
rabbitmqctl cluster_status
rabbitmq-diagnostics -q check_virtual_hosts

# Inspect only the quorum queue involved in the incident.
rabbitmq-queues quorum_status -p /orders orders.created.q
```

Read logs across nodes and apps. If the cluster shows partitions or lost quorum, **do not mass-restart**; prioritize restoring missing network links/replicas and protecting surviving majorities.

### Step 4 — Diagnose Message Flow

- Are producer confirms and returns showing elevated errors?
- How are queue `ready`/`unacked` changing?
- Consumer counts, ACK rates, redeliveries, retries, and DLQs?
- Is the database pool or downstream HTTP saturated?
- Were messages dropped by TTL/overflow/delivery-limit policies?

### Step 5 — Recover and Reconcile

1. Pick the least disruptive action addressing the root cause.
2. Log the timeline plus leader/quorum states before and after changes.
3. Restore networking/credentials/storage or workers/downstream services.
4. For `IN_DOUBT` publishes, retry with the same business event ID via outbox and idempotent consumers.
5. Reconcile confirmed IDs against queues/DLQs or business state.
6. Close the incident only once actual SLO metrics recover—never just because a port reopened.

**Never run `reset`, `forget_cluster_node`, or delete queues or PVCs** simply to turn a health check green. Those actions destroy metadata/replicas/message data and are not routine fixes for monitoring alerts.

## 23. Test Scenarios: Proving the Limits of TCP Checks

Run all fault injection on an **authorized test cluster**, never disrupting production or shared environments.

### Test A — Healthy Node With Stopped Consumer

1. Provision a test broker and a dedicated test queue.
2. Stop the consumer app while keeping the broker up.
3. Verify TCP 5672 stays OPEN and publisher AMQP connections still succeed.
4. Publish 100 valid events with IDs and collect publisher confirms.
5. Verify `messages_ready` rises, consumer count drops to 0, and business commit rate drops to 0.
6. Start the consumer; verify backlog drains, ACK rate climbs, and idempotency holds.

**Conclusion:** TCP UP does not prove events are being processed.

### Test B — Broken Binding

1. On isolated test topology, delete/alter a binding.
2. Keep exchange and listeners running; verify TCP and AMQP logins pass.
3. Publish with mandatory returns enabled.
4. Observe returned messages even while publisher confirm ACKs fire.
5. Restore the binding and retest publish/consume.

**Conclusion:** broker publish acceptance differs from routing confirmation to a queue.

### Test C — Losing Quorum Queue Leader

1. Start a three-node cluster with a quorum queue having **three online members**.
2. Identify the actual leader via `quorum_status`.
3. Publish messages with correlated confirms and log a ledger.
4. Kill the leader in the lab; verify TCP on other nodes stays open.
5. Measure leader election, confirm timeouts, consumer reconnects, and recovery time.
6. Restore the node, reconcile all confirmed event IDs, and handle duplicates safely.

**Conclusion:** combine queue quorum, confirm, and consumer metrics; TCP checks miss transient handoffs.

### Test D — Losing Queue Replica Majority

1. Start with three healthy replicas.
2. Intentionally stop two members (preserving data volumes).
3. Verify the surviving node still runs/exposes its AMQP listener while the queue lacks majority.
4. Attempt a publish with timeout; record `IN_DOUBT` instead of "lost."
5. Restore members with original storage, wait for quorum, and reconcile.

**Conclusion:** live broker process does not mean the queue can commit.

### Test E — Memory/Disk Alarm

1. Use a lab with controlled resource limits—**never intentionally exhaust a production broker's disk**.
2. Trigger an appropriate alarm condition or use controlled lab simulation.
3. Compare TCP readiness, `check_local_alarms`, publisher confirm latency, and flow control.
4. Clear the alarm condition and verify processing resumes.
5. Ensure liveness never auto-restarts nodes during the test.

**Conclusion:** alarms are operational signals requiring root-cause action, not port counters.

### Test F — Synthetic End-to-End

1. Create a dedicated test exchange/queue, probe consumer, and probe business store.
2. Send a unique event ID, collect publisher confirm, and verify no return.
3. Wait for consumer commit within a bounded deadline.
4. Measure round-trip p95/p99; inject a downstream probe-DB fault and verify detection.
5. Throttle frequency and clean up so the test queue never accumulates backlog.

**Conclusion:** an external probe validates a concrete path, strictly within the scope/workload it mimics.

### Pass Criteria

- Learner demonstrates at least three scenarios where TCP is UP yet messaging fails.
- Never uses quorum-critical checks as liveness restart triggers.
- Dashboards scrape **all nodes** and track queue/business metrics.
- Scenarios distinguish publisher confirm timeout/returns from consumer ACKs.
- Clearly differentiates availability, durability, and business correctness.
- Incident runbooks prioritize restoring quorum and reconciling event IDs over indiscriminate restarts.

## 24. Common Mistakes

| Mistake | Consequence | Proper practice |
| --- | --- | --- |
| Calling passing TCP `5672` "cluster healthy" | Ignores quorum, alarms, consumer stalls | Multi-layer monitoring |
| Running deep checks every second as liveness | Probe overhead, false positives, restart storms | Lightweight liveness or operator defaults |
| Putting `node-is-quorum-critical` into liveness | Restarts the node keeping critical quorum alive | Use strictly for maintenance safety gates |
| Requiring full cluster UP in readiness | Risks startup deadlocks | Lightweight node readiness, separate cluster alerts |
| Scraping Prometheus from one node | Blind to telemetry on peer nodes | Scrape every node |
| Polling `/metrics/per-object` too often on large clusters | Heavy overhead and cardinality explosion | Use aggregated/detailed endpoints |
| Seeing `messages_ready=0` and assuming all work finished | Unacked/DLQ/discarded work missed | Reconcile ACKs, DLQs, business ledgers |
| Treating high ACK rate as business success | Listener may ack early or swallow errors | Measure DB COMMIT and idempotency |
| Mistaking publisher confirm for consumer ACK | Misjudges SLOs | Separate publish vs. processing milestones |
| Treating confirm timeout as definite data loss | Broker may have committed | Mark `IN_DOUBT` and retry with same event ID |
| Checking only `cluster_status` for quorum queues | Misses per-queue replica availability | Run `quorum_status` for critical queues |
| Treating any HTTP API 503 as data-plane outage | Could be Management API or quorum-critical check | Know each endpoint's semantics |
| Ignoring backlog age | Small counts can still hide stuck old jobs | Alert on age and latency SLOs |
| Alerting on single-scrape spikes | Alert fatigue | Use baselines, `for` windows, and severity tiers |
| Monitoring without business metrics | Broker green while orders stall | Micrometer/SLO instrumentation |
| Running synthetic probes on production queues | Pollutes traffic and causes side effects | Isolated probe queues and consumers |
| Restarting multiple nodes at 2/3 quorum | Risks losing majority | Protect quorum, roll one step at a time |
| Exposing Management/Prometheus ports publicly | Leaks metadata or admin access | TLS, auth, network ACLs |
| Changing topology mid-incident without audit | Misrouting/message loss risk | Change control and reconciliation |

## 25. Self-Check Questions

1. What does a successful TCP `5672` check prove, and what does it not prove?
2. Does a successful AMQP login guarantee quorum queue `orders.created.q` is writable?
3. How does `rabbitmq-diagnostics ping` differ from `check_running` and `check_local_alarms`?
4. Why shouldn't deep health checks run every few seconds as Kubernetes liveness?
5. What readiness probe can the RabbitMQ Cluster Operator use and why?
6. What does `ready-to-serve-clients` verify? Does it send a test message?
7. Does `node-is-quorum-critical` returning 503 necessarily mean the node is broken?
8. Does a three-node cluster always mean every queue has three replicas?
9. Why is inspecting `cluster_status` alone insufficient to prove a queue holds majority?
10. For a three-replica quorum queue, how do losing one vs. losing two members differ?
11. Why must Prometheus scrape every RabbitMQ node individually?
12. When should `/metrics/detailed` be preferred over `/metrics/per-object`?
13. Distinguish `messages_ready` from `messages_unacknowledged`.
14. When `unacked` is high and ACK rate is low, what should you inspect in workers/downstream?
15. Can a publisher confirm ACK and a mandatory return occur for the same publish?
16. Does a RabbitMQ confirm timeout prove a message was lost?
17. Why are business COMMIT and consumer ACK two distinct milestones?
18. What is the risk of wiring Actuator Rabbit health into Spring Boot liveness?
19. Why do synthetic end-to-end probes need dedicated queues and rate limits?
20. Does an alert that one node's metrics target is down prove all business queues stopped?
21. How can an overly strict readiness probe deadlock a cluster whose metadata store needs majority?
22. When a quorum queue has dropped to 2/3 online replicas, why must maintenance on the next member wait?
23. What evidence belongs in a post-incident report?
24. How do you ensure a green "UP" dashboard genuinely reflects user SLOs?

## 26. Takeaways

**An open TCP port only proves listener reachability at the network layer.** It does not prove RabbitMQ is ready to serve every request, the cluster holds all members, queues have leaders and quorums, producers get confirms, consumers ACK after business COMMIT, or workflows meet SLOs.

Always **separate orchestration probes from real health monitoring**: keep Kubernetes readiness/liveness lightweight to prevent restart storms and startup deadlocks; scrape Prometheus across all RabbitMQ nodes, pairing CLI/HTTP health checks, per-queue quorum status, ready/unacked/ACK/retry/DLQ metrics, publisher outcomes, and business latency. `node-is-quorum-critical` is a **safe-maintenance signal**, not liveness.

In Java/Spring AMQP apps, never treat `convertAndSend` returning as safe delivery or an ACK as exactly-once processing. Combine correlated publisher confirms, mandatory returns, consumer acknowledgements, idempotent business handlers, and ledgers to reconcile after outages. Define "healthy" by **function, scope, and SLO**, never a single green status tile.

## Official References

- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — Management HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference)
- [RabbitMQ — Clustering and Network Partitions](https://www.rabbitmq.com/docs/partitions)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Reliability](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ Kubernetes Cluster Operator — Quorum Status Monitoring](https://www.rabbitmq.com/kubernetes/operator/quorum-status)
- [Spring Boot — Production-ready Actuator Health](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
- [Spring Boot — RabbitMQ](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html)

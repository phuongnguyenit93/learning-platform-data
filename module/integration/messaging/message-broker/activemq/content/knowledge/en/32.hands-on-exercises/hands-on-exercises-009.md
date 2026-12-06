# Building an Operations Profile with Configuration, Metrics, Alerts, and Recovery Procedures

> **Chapter:** Hands-on Exercises  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — exploring Apache ActiveMQ Classic and Artemis in asynchronous communication using queues, topics, routing, and JMS; practicing Java producers/consumers, acknowledgments, transactions, redelivery, DLQ, security, and reliable broker operations.  
> **Deliverable:** An operations profile ready to hand over to an on-call team, covering architecture and service objectives, controlled broker configuration, metrics catalog, alert suite, incident runbooks, and drilled recovery evidence.

## 1. Problem Statement and Completion Criteria

An ordering system sends events through a broker to payment, inventory, and notification services. When the broker has an incident, the on-call engineer needs to answer within minutes:

- Which broker is active and which is backup? Which endpoint are clients connecting through?
- Are messages persisted durably? Which queue has a growing backlog? Which consumers are no longer active?
- Is pressure coming from disk, memory, journal, paging, network, or the JVM?
- Which alerts require immediate paging versus opening a ticket?
- If a broker stops, a node loses connectivity, disk nears capacity, or messages hit the DLQ, what must be done and in what order?
- Up to what point in time can data be recovered, what is the maximum potential data loss, and how long does recovery take?

This exercise asks you to create an **operational profile** for a lab cluster. A profile is not a collection of dashboard screenshots. Every metric must specify its source, meaning, interpretation, and action; every alert must specify condition, hold duration, severity, and runbook; every recovery procedure must specify stop conditions and verification evidence.

### 1.1. Deliverables

Create a dedicated working directory in the lab environment, e.g., `broker-operations-profile/`, and prepare the following items:

| Deliverable File | Required Contents |
| --- | --- |
| `service-profile.md` | Diagrams, owners, endpoints, SLOs, RTO/RPO, dependencies, and responsibility boundaries |
| `broker-config/` | Scrubbed configuration files with secrets removed, specifying broker/version and checksums |
| `metrics-catalog.md` | Metrics, sources, units, scrape intervals, dimensions, thresholds, and remediation |
| `alerts.yml` | Alert rules or equivalent configuration for the monitoring platform |
| `runbooks.md` | Triage, recovery, rollback, verification, and escalation steps |
| `recovery-evidence.md` | Drill timestamps, before/after data, measured RTO/RPO, failures, and conclusions |

These filenames are a suggested structure for learners to create in their lab workspace; this lesson provides the content and templates without requiring those files to be committed inside the module's source directory.

### 1.2. Acceptance Criteria

| Criterion | Passing Evidence |
| --- | --- |
| Configuration baseline | Broker name, version, persistence, journal/store, address policies, security, and HA documented |
| Observability | Broker, queue, JVM, OS, network metrics, and synthetic probes in place |
| Actionable alerts | Alerts include severity, `for` duration, owner, action, and runbook link |
| Executable runbooks | Every step specifies commands/actions, continue/stop conditions, and expected results |
| Recovery evidence | Drilled at least broker restart and one HA/restore scenario in the lab |
| Limitations and assumptions | RTO/RPO, thresholds, versions, storage types, and unverified areas explicitly stated |

## 2. Setting Up the Lab Context and Service Objectives

### 2.1. Reference Architecture

Use a representative workload: a producer sends `orders.created` to the broker; queues `orders.payment` and `orders.inventory` receive messages per the designed routing; consumers process and ACK after completing work.

```mermaid
flowchart LR
    P["Order API\nProducer"] --> B["ActiveMQ Broker\nPersistent store"]
    B --> Q1["orders.payment"]
    B --> Q2["orders.inventory"]
    Q1 --> C1["Payment Worker"]
    Q2 --> C2["Inventory Worker"]
    B -. "JMX / Micrometer" .-> M["Metrics collector"]
    P -. "send / probe latency" .-> M
    C1 -. "ACK / processing errors" .-> M
    C2 -. "ACK / processing errors" .-> M
    M --> A["Alert manager"]
    A --> O["On-call / Runbook"]
    B -. "journal / KahaDB backup" .-> R["Backup storage"]
```

The profile must explicitly state one of two deployment modes:

- **Single broker lab:** used for learning metrics, alerts, restarts, and restores. Do not claim HA merely because a process auto-restarts.
- **HA lab:** a configured and drilled Artemis live/backup or Classic failover topology. Specify the actual shared store/replication or master/backup mechanism; never infer HA from two independent running brokers.

You may practice on Artemis or Classic. If an organization runs both, maintain two separate profiles because metrics, persistence, management APIs, and failover semantics differ.

### 2.2. Writing SLOs Before Choosing Alert Thresholds

Define sample targets and adjust them to the workload. For example:

| SLI/SLO | Illustrative Lab Target | How Measured |
| --- | --- | --- |
| Broker availability | 99.9% monthly | Synthetic connect/send/receive or health signal |
| Publish-to-ack latency | p95 under 1 second, p99 under 3 seconds | Event ID and timestamps at producer/consumer |
| Queue backlog | Not growing continuously for more than 10 minutes | Message added rate vs. acknowledged rate |
| Oldest-message age | Under 2 minutes for the payment queue | Business timestamp or synthetic probe |
| DLQ | No untriaged new messages | DLQ count/rate and message age |
| Recovery time | Target RTO 15 minutes | From detection until consumer processing stabilizes |
| Recovery point | Target RPO 0 for confirmed persistent commits in lab | Compare pre-incident committed event IDs with post-recovery data |

These figures are **illustrative targets**, not Artemis/Classic guarantees. SLOs must match business deadlines, load, persistence mode, storage, and HA design.

Distinguish:

- **Availability:** whether clients can use the service.
- **Latency:** how long a message takes from publish to processing/ACK.
- **Durability:** whether broker-confirmed messages survive the committed failure classes.
- **RTO:** maximum time to restore the service to an operational state.
- **RPO:** maximum data loss measured by time window or event count.

Do not treat a successful `send()` call as sole proof of RPO. For transacted sends, define commit boundaries; for async sends, understand what completion callbacks signify per provider; for HA, only data durably written per configuration can survive failover.

## 3. Establishing a Broker Configuration Baseline

The baseline must make clear which semantics the broker is running with. Never copy lab configuration into production without re-sizing.

### 3.1. Artemis: Metrics, Paging, DLQ, and Expiry

In the existing `broker.xml`, merge the corresponding elements into `<core>`; do not create a second `<core>`:

```xml
<core>
    <name>orders-artemis</name>

    <metrics>
        <jvm-memory>true</jvm-memory>
        <jvm-gc>true</jvm-gc>
        <jvm-threads>true</jvm-threads>
        <netty-pool>true</netty-pool>
        <file-descriptors>true</file-descriptors>
        <processor>true</processor>
        <uptime>true</uptime>
        <plugin class-name="org.apache.activemq.artemis.core.server.metrics.plugins.LoggingMetricsPlugin"/>
    </metrics>

    <message-expiry-scan-period>30000</message-expiry-scan-period>

    <address-settings>
        <address-setting match="orders.#">
            <max-size-bytes>512M</max-size-bytes>
            <address-full-policy>PAGE</address-full-policy>
            <page-size-bytes>10M</page-size-bytes>

            <dead-letter-address>DLQ</dead-letter-address>
            <max-delivery-attempts>5</max-delivery-attempts>
            <redelivery-delay>5000</redelivery-delay>

            <expiry-address>EXP</expiry-address>
        </address-setting>
    </address-settings>
</core>
```

This is a lab configuration example; validate the schema against your exact Artemis release:

- `<jvm-gc>`, `<jvm-threads>`, `<netty-pool>`, and several metric groups are optional; enable as needed for monitoring and evaluate overhead.
- `LoggingMetricsPlugin` writes metrics to logs to demonstrate Micrometer integration. It **does not create a Prometheus HTTP endpoint**. `SimpleMetricsPlugin` is for tests and stores metrics in memory only.
- To export metrics into a monitoring stack, install an `ActiveMQMetricsPlugin` creating a `MeterRegistry` suited to your exporter, or collect via a JMX exporter/operated monitoring agent. Verify actual endpoints, auth, TLS, and metric names.
- `PAGE` keeps messages in the paging store when an address exceeds its memory limit; it is not a TTL and does not delete backlogs.
- DLQ and expiry addresses need provisioned queues, access permissions, retention, and clear ownership.
- `max-size-bytes`, `page-size-bytes`, redelivery, and expiry scan intervals are parameters that require sizing/measurement in the lab; do not treat these values as production defaults.

In the profile, also record the actual paths for `journal-directory`, `paging-directory`, `large-messages-directory`, `bindings-directory`, journal type NIO/ASYNCIO/MAPPED, sync semantics, and underlying volumes. Never store passwords or truststore private keys in handover profiles.

### 3.2. Artemis: HA Policy Must Be Documented as Part of the Baseline

If the lab uses replication, the profile must describe primary and backup, group name, cluster connections, connectors/acceptors, and how clients locate the backup. If using shared store, document the shared filesystem, locking/fencing, and storage availability requirements.

Illustrative HA structure for a shared-store primary:

```xml
<ha-policy>
    <shared-store>
        <primary>
            <failover-on-shutdown>true</failover-on-shutdown>
        </primary>
    </shared-store>
</ha-policy>
```

The corresponding backup uses:

```xml
<ha-policy>
    <shared-store>
        <backup/>
    </shared-store>
</ha-policy>
```

This is only the HA policy section; an actual configuration must also share the data directories on shared storage, plus properly designed cluster connections and network connectors. Never point two brokers at the same data directory unless it is a properly configured shared-store HA setup.

If using replication, the two nodes have separate data directories and synchronize over the network. The backup is eligible to replace the primary only after completing initial synchronization. Record the metric/management signal confirming replica sync; never mark a backup healthy merely because its process is running.

### 3.3. Classic: JMX, KahaDB, and System Usage

In an existing `activemq.xml`, a lab baseline can use the following structure:

```xml
<broker brokerName="orders-classic" useJmx="true" persistent="true">
    <persistenceAdapter>
        <kahaDB
            directory="/var/lib/activemq/data/kahadb"
            journalMaxFileLength="32mb"/>
    </persistenceAdapter>

    <systemUsage>
        <systemUsage>
            <memoryUsage>
                <memoryUsage percentOfJvmHeap="60"/>
            </memoryUsage>
            <storeUsage>
                <storeUsage limit="50 gb"/>
            </storeUsage>
            <tempUsage>
                <tempUsage limit="10 gb"/>
            </tempUsage>
        </systemUsage>
    </systemUsage>
</broker>
```

This is a snippet to merge into the existing root `<broker>`. Items to document in the profile:

- `useJmx="true"` enables management MBeans; local JMX is convenient for lab use.
- Remote JMX is not open by default in Classic configurations for security reasons. If remote management is required, expose it only over a dedicated management network with authentication/TLS and source access restrictions.
- KahaDB is Classic's common default file-based persistence adapter. Document data directory path, volume, capacity, backup policy, and filesystem permissions.
- `memoryUsage`, `storeUsage`, and `tempUsage` are resource and flow-control limits; they do not replace real filesystem monitoring.
- Never manually delete journal/index files to free disk space. Use management/runbooks and documented persistence recovery procedures.

### 3.4. Mandatory Configuration Table in the Profile

| Category | Artemis | Classic |
| --- | --- | --- |
| Identity | Broker name, node ID, cluster/group | Broker name, broker ID |
| Endpoint | Acceptor, protocol, port, TLS | Transport connector, OpenWire/port, TLS |
| Persistence | Journal type, sync, journal/paging dirs | KahaDB path, journal settings |
| Capacity | Address memory, PAGE/BLOCK/DROP/FAIL, disk store | Memory/store/temp usage, producer flow control |
| Delivery | Redelivery delay, max attempts, DLQ | Redelivery policy, dead-letter strategy |
| Expiry | Expiry address, scan period | TTL, expire scan, destination policy |
| HA | Shared store or replication, backup sync | Master/Slave or failover URI/topology |
| Management | JMX/Jolokia/Core management/Web Console | JMX MBeans/Web Console |
| Security | Users/roles, address permissions, TLS | JAAS/auth plugin, destination authorization, TLS |
| Backup | Journal, bindings, paging, large messages per backup mechanism | Consistent KahaDB snapshot/backup |

Attach checksums/hashes of the deployed configuration and a release timestamp. Never put secrets into Git or `service-profile.md`; reference a protected secret manager/path instead.

## 4. Designing the Metrics Catalog

Metrics must answer specific operational questions. A metric with no owner or follow-up action usually only adds noise to dashboards.

### 4.1. Broker and Queue Metric Group

| Objective | Artemis Metric/Source | Classic JMX Metric/Source | How to Read |
| --- | --- | --- | --- |
| Broker connections | `artemis.connection.count` | Broker `TotalConnectionsCount` | Compare to baseline; sudden drop may indicate client/network failure |
| Broker active | `artemis.active` | Broker `Health.CurrentStatus` and process/connector | Distinguish live process from traffic-serving broker |
| Store pressure | `artemis.disk.store.usage` and filesystem metrics | Broker `StorePercentUsage`, filesystem metrics | Read alongside disk free/IOPS; never rely on a single gauge |
| Address memory | `artemis.address.memory.usage`, `artemis.address.memory.usage.percentage` | Broker/destination `MemoryPercentUsage` | Detect memory pressure and paging/flow control |
| Queue backlog | `message.count` (address/queue tags) | Destination `QueueSize` | Measure snapshot and growth rate |
| Persistent backlog size | `persistent.size` | KahaDB/persistence adapter `Size` and store usage | Estimate storage demand |
| Delivering | `delivering.message.count` | `InFlightCount` | Detect slow or stuck consumers |
| Scheduled | `scheduled.message.count` | Per destination/JMX/provider tooling | Scheduled/delayed messages, not ready backlog |
| Consumer count | `consumer.count` | Destination `ConsumerCount` | Compare against expected consumer replica count |
| Enqueue/ACK | `messages.added`, `messages.acknowledged` | `EnqueueCount`, `DequeueCount` | Compute rates via delta/rate, not raw monotonic counters |
| Expired/DLQ | `messages.expired`, `messages.killed`, DLQ queue count | `ExpiredCount`, DLQ QueueSize | Track failures and discarded messages |
| Auth failures | `artemis.authentication.count`/`authorization.count` by result | Security logs/plugin metrics | Distinguish bad credentials from anomalous traffic |

In Artemis, broker-level metrics are prefixed with `artemis.`; address/queue metrics carry corresponding tags and typically omit that prefix. For example, `message.count` is distinguished by tags `broker`, `address`, and `queue`. Do not arbitrarily prepend prefixes to every metric.

Metric names exported through a Prometheus registry may be normalized (dots converted to underscores, `_total` suffix on counters, tag names converted to labels). **Inspect the live exposition** before copying queries from examples into an alert manager.

### 4.2. JVM, OS, and Network Metric Group

| Layer | Metric | Warning Signs |
| --- | --- | --- |
| JVM heap | Used/committed/max, heap after GC | Live heap after GC climbing steadily |
| GC | Pause count/time, allocation/promotion rate | p95/p99 pauses rising alongside message latency |
| Native memory | Direct buffer, Netty allocator, thread stacks, RSS | Heap stable while container memory nears limit |
| CPU | Process CPU, system CPU, per-core utilization, run queue | Single core/event loop saturated or CPU quota throttling |
| Disk | IOPS, read/write throughput, await, queue depth, filesystem free | Commit p99 rising with disk await or volume filling up |
| Network | RTT, retransmits, drops, bytes/s, socket states | Slow remote clients, packet loss, reconnect storms |
| Process | Restart count, uptime, file descriptors, open sockets | Restart loops or file descriptor exhaustion |
| Container | CPU/memory throttling, OOMKilled, volume usage | Host has headroom while cgroup hits limits |

For queue age, if the broker/exporter does not expose oldest-message-age in the way you need, build a **synthetic probe** or instrument applications with event timestamps. Never infer queue age from queue depth: 100 fresh messages can be far less severe than 2 messages stuck past their deadline.

### 4.3. Choosing Scrape Intervals and Cardinality

A starting lab configuration:

- Broker/queue metrics: scrape every 15 seconds.
- OS/container metrics: 15–30 seconds.
- Synthetic end-to-end probe: 30–60 seconds.
- Alert evaluation: 15–30 seconds.
- Dashboard history: at least 24 hours for lab, longer per organizational monitoring retention.

Avoid high-cardinality labels such as `messageId`, `correlationId`, customer ID, payload values, or exception text. Put those values into controlled logs/traces; metrics should use only bounded labels like broker, address, queue, environment, and result.

## 5. Collecting Metrics per Broker

### 5.1. Artemis via Micrometer

Artemis integrates with Micrometer and provides `ActiveMQMetricsPlugin` to initialize a `MeterRegistry`. The broker ships `LoggingMetricsPlugin` for illustration and `SimpleMetricsPlugin` for testing; neither is a production metrics export solution.

To export metrics to a monitoring system:

1. Select a registry/exporter supported by your organization.
2. Place a plugin implementing `ActiveMQMetricsPlugin` on the broker classpath.
3. In `init(Map<String,String>)`, instantiate the registry and read configured options.
4. Return the registry from `getRegistry()`.
5. Expose/scrape the endpoint suited to that registry with network controls, auth, and TLS.
6. Verify actual metric names and labels by inspecting live scraped output.
7. Ensure the plugin does not crash broker startup if the monitoring endpoint is temporarily unavailable.

If using a JMX exporter, configure MBean mappings and secure the endpoint. Never expose unauthenticated JMX/Jolokia to the Internet or user networks.

### 5.2. Classic via JMX

Classic exposes MBeans for broker, destinations, connectors, connections, persistence adapters, and health. Use JConsole on the same host in the lab:

```text
jconsole
```

In JConsole, select the broker process, open MBeans, and record the required ObjectNames/attributes. Useful attributes include:

- Broker: `TotalEnqueueCount`, `TotalDequeueCount`, `TotalConnectionsCount`, `MemoryPercentUsage`, `StorePercentUsage`, `TempPercentUsage`.
- Queue/Topic: `EnqueueCount`, `DequeueCount`, `ConsumerCount`, `InFlightCount`, `QueueSize`, `ExpiredCount`.
- Persistence adapter: `Size`, `Transactions` if exposed by the adapter/version.
- Health: `CurrentStatus`.

Remote JMX requires explicit configuration. Include it in the profile only with network segmentation, credentials, TLS, and rotation. When scraping JMX via an exporter, version mapping rules alongside the broker and test on upgrades.

### 5.3. Synthetic Probe for End-to-End Latency

Broker metrics can show messages in a queue without proving applications complete the business flow. Build a dedicated probe:

1. Every 30–60 seconds, a producer sends a message with a unique `probeId` to a lab queue.
2. The probe consumer receives it, validates payload, and records timestamp.
3. The consumer ACKs/commits upon completion.
4. Compute `receivedAt - sentAt` and emit metric `messaging_probe_end_to_end_seconds`.
5. If not received within the deadline, flag a probe failure and record the event ID for investigation.

The probe must use a dedicated destination, contain no personal data in its payload, and have restricted SEND/CONSUME permissions. Never inject probe messages into business queues that trigger real side effects.

## 6. Building Actionable Alert Rules

The thresholds below are runnable lab examples; calibrate them using your baseline and SLOs. Every alert must include `summary`, `description`, `severity`, `owner`, `runbook_url`, and `for`.

### 6.1. Illustrative Alert Rules for Prometheus

Names `message_count`, `consumer_count`, `messages_added_total`, and `messages_acknowledged_total` below assume exporter-normalized names. Before deploying, verify them against live exposition or JMX exporter mappings.

```yaml
groups:
  - name: activemq-availability
    rules:
      - alert: BrokerMetricsTargetDown
        expr: up{job=~"artemis|activemq-classic"} == 0
        for: 2m
        labels:
          severity: critical
          owner: messaging-platform
        annotations:
          summary: "Cannot scrape broker"
          description: "Check process, network, exporter, and broker health."
          runbook_url: "https://runbooks.example.invalid/broker-down"

  - name: activemq-queue
    rules:
      - alert: QueueHasBacklogWithoutConsumer
        expr: |
          message_count{queue="orders.payment"} > 0
          and on (broker, address, queue)
          consumer_count{queue="orders.payment"} == 0
        for: 5m
        labels:
          severity: critical
          owner: payments
        annotations:
          summary: "Payment queue has backlog with no consumers"
          description: "Check deployment, consumer connections, and CONSUME permissions."
          runbook_url: "https://runbooks.example.invalid/queue-no-consumer"

      - alert: QueueBacklogGrowing
        expr: |
          rate(messages_added_total{queue="orders.payment"}[5m])
          -
          rate(messages_acknowledged_total{queue="orders.payment"}[5m]) > 20
        for: 10m
        labels:
          severity: warning
          owner: payments
        annotations:
          summary: "Producer is outpacing ACK rate"
          description: "Check consumer throughput, downstream latency, and prefetch."
          runbook_url: "https://runbooks.example.invalid/queue-backlog"

      - alert: DeadLetterQueueNotEmpty
        expr: message_count{queue=~"DLQ.*"} > 0
        for: 2m
        labels:
          severity: warning
          owner: messaging-platform
        annotations:
          summary: "New messages in DLQ"
          description: "Triage failures before replaying or discarding."
          runbook_url: "https://runbooks.example.invalid/dlq"

  - name: activemq-host
    rules:
      - alert: BrokerDataVolumeLowSpace
        expr: |
          node_filesystem_avail_bytes{mountpoint="/var/lib/artemis"}
          /
          node_filesystem_size_bytes{mountpoint="/var/lib/artemis"} < 0.15
        for: 5m
        labels:
          severity: critical
          owner: infrastructure
        annotations:
          summary: "Broker data volume below 15% free"
          description: "Check journal, paging, large messages, logs, and growth rate."
          runbook_url: "https://runbooks.example.invalid/disk-pressure"
```

`.invalid` URLs are placeholders; replace them with real runbook URLs before deployment. If your exporter renames metrics, update queries to match live exposition. For Classic, queries require JMX exporter-mapped metric names; do not assume series names match Artemis.

### 6.2. Additional Alerts Beyond Queue Depth Alone

Create alerts or dashboard panels for:

| Alert | Sample Condition | Severity | First Action |
| --- | --- | --- | --- |
| Oldest message age exceeds deadline | Synthetic probe p99 or app oldest age breaches SLO for 5m | Critical | Check consumers, downstream, and backlog |
| Disk store pressure | Store usage rising fast or filesystem free below 15% | Critical | Check volume, paging, journal, producer rate |
| Address memory pressure | Artemis address memory percentage above measured threshold | Warning/Critical | Check PAGE/BLOCK, consumer throughput, and memory |
| JVM GC pause | Pause p99 climbing steadily and hurting latency | Warning | Inspect post-GC heap, allocation, JFR |
| Authentication failure burst | Failure count spikes abnormally within 5 minutes | Warning/Security | Check credential rotation and client rollouts |
| Replica not synchronized | HA backup out of sync or management state unhealthy | Critical | Do not claim HA ready; investigate replication/storage |
| Restart loop | Restart count increments repeatedly in short window | Critical | Inspect startup logs, OOM, config, and disk |
| DLQ growth rate | Sudden spike in DLQ count/rate | Warning/Critical per queue | Stop retry storms, triage exceptions |

Do not page solely because queue depth exceeds a static number if the queue is designed for batch accumulation. Combine backlog, message age, enqueue/ACK rates, consumer count, and business deadlines.

### 6.3. Severity and Routing

- **Critical/page:** broker down, disk nearly full, critical queue with zero consumers, degraded RPO/HA guarantees, backlog breaching deadlines.
- **Warning/ticket:** new DLQ messages, growing backlog not yet breaching deadlines, anomalous GC or connections not yet impacting SLOs.
- **Info/dashboard:** temporary queue growth during batch windows, maintenance, scheduled failbacks.

Every alert must have an owner and an action. Alerts without owners or runbooks only increase alert fatigue.

## 7. Writing Runbooks: From Signal to Action

Every runbook follows the same structure:

1. **Trigger:** Alert or symptom activating the runbook.
2. **Impact:** Affected services, queues, and customers.
3. **Triage:** Commands, metrics, and logs to inspect before making changes.
4. **Decision:** Decision tree and stop conditions.
5. **Action:** Safe ordered steps.
6. **Verify:** Evidence confirming service stability.
7. **Escalation:** When to page storage, network, application, or platform owners.
8. **Record:** Incident ID, timestamps, message counts, and data decisions.

### 7.1. Runbook A — Broker Not Accepting Connections

**Trigger:** Synthetic probe fails, scrape target down, or clients reconnect continuously.

**Triage:**

```bash
# Linux: check process
ps -ef | grep -E 'artemis|activemq' | grep -v grep

# Check broker port (adjust port per actual acceptor/connector)
ss -lntp | grep ':61616'

# Check filesystem
df -h

# Check latest logs
tail -n 200 /var/log/artemis/artemis.log
```

For Classic, adjust the log path to your installation; on Windows, use Task Manager/PowerShell and the corresponding log directory.

**Decision:**

- Process not running: inspect exit code, startup logs, OOM, config parsing, and data directory permissions.
- Process running, port not listening: inspect broker startup state, acceptor binding, port conflicts, and TLS configuration.
- Port listening, clients cannot connect: check firewalls, routing, DNS, TLS handshake, authentication, and protocol mismatches.
- Broker active, queues not draining: switch to the backlog/consumer runbook.

**Action:**

1. Confirm whether this node is the primary/live node used by clients.
2. If HA is enabled, verify backup active/passive status and ensure no split-brain before restarting.
3. Restart only the intended node per procedure; never start a second broker on the same data directory.
4. After startup, verify management state, acceptors, authentication, and synthetic probe.
5. Verify client reconnects, duplicate events, and queue backlogs.

**Verify:** Probe sends/receives/ACKs continuously for at least 5 minutes; connection count stabilizes; queue age and error rates return to baseline.

### 7.2. Runbook B — Queue Backlog Growing Continuously

**Trigger:** `messages.added` rate exceeds `messages.acknowledged` rate or oldest-message-age breaches SLO.

**Triage:**

- Identify the specific queue/address, routing type, and owner.
- Compare producer rate, ACK rate, consumer count, delivering count, and scheduled count.
- Inspect consumer exceptions, DB/API latency, thread pools, connection pools, and downstream saturation.
- Check prefetch/window settings, redelivery storms, and DLQ growth.

**Action:**

1. If downstream is failing, repair it or throttle producer rate per business policy.
2. If consumers died, restore deployments and verify CONSUME permissions.
3. Scale consumers only when downstream has capacity and processing is idempotent.
4. Increase concurrency incrementally; monitor DB pools, CPU, disk, and duplicate side effects.
5. Never purge a queue just to clear a dashboard back to 0.
6. If moving messages is necessary, use filters/management APIs and reconcile event IDs before and after.

**Verify:** ACK rate equals or exceeds enqueue rate long enough for backlog to decline; oldest age returns within SLO; zero duplicate business effects; no unexpected DLQ growth.

### 7.3. Runbook C — Disk Pressure or Rising Paging

**Trigger:** Filesystem free space below threshold, store usage rising, paging rising, or broker blocking producers.

**Triage:**

```bash
df -h
du -sh /var/lib/artemis/data/*
iostat -xz 1
pidstat -d -p "$BROKER_PID" 1
```

For Classic, check the KahaDB directory, broker `StorePercentUsage`, `TempPercentUsage`, and `PersistenceAdapter.Size`.

**Action:**

1. Identify which directory/volume is growing: journal, paging, large messages, bindings, logs, or backups.
2. Identify the largest backlog queues and producer/consumer rates.
3. Throttle or pause producers per business runbook if needed to protect disk.
4. Restore consumers/downstream to drain the backlog cleanly.
5. Archive/delete old logs or backups per approved retention.
6. Verify paging and journal cleanup per broker mechanisms.
7. Expand the volume if planned in capacity procedures.

**Do Not:**

- Never delete journal files, KahaDB logs, or paging files using `rm` or File Explorer.
- Never delete files currently held open by the broker.
- Never disable persistence or journal sync to avoid disk-full errors.
- Never purge queues without an explicit business data-loss decision.

**Verify:** Disk free space climbs steadily, store usage stabilizes, broker unblocks producers, queues drain, and sample messages still read/ACK cleanly.

### 7.4. Runbook D — DLQ Spike

**Trigger:** New DLQ messages or growth rate above baseline.

**Triage:** Sample safely, recording original address/queue, event ID, delivery count, exception category, and consumer release version.

**Action:**

1. Classify errors: transient, schema, permissions, poison payload, or business validation.
2. If caused by a recent release, consider rolling back the consumer before replaying.
3. Fix root cause and test on a representative message.
4. Replay in small batches, preserving event ID for deduplication.
5. Monitor for messages returning to DLQ and verify business side effects.
6. Archive/discard only per policy and approval.

**Verify:** DLQ growth rate returns to 0 or baseline; messages are replayed/closed out; audit records counts and event IDs; consumers do not trigger retry storms.

### 7.5. Runbook E — Broker Failover

**Trigger:** Primary disconnects or HA monitor reports backup active.

**Artemis:**

1. Identify whether HA policy is shared store or replication.
2. Confirm backup activated and management state reports the node active.
3. Confirm clients reconnected to the backup endpoint; check DNS/load balancer/discovery.
4. Measure interruption duration, committed event IDs, and message redeliveries.
5. Do not start the old primary as a standalone broker on stale data copies.
6. When the primary returns, follow the failback policy and wait for sync completion.

**Classic:**

1. Confirm failover transport/topology is configured on clients.
2. Verify the replacement broker is active and clients reconnected.
3. Reconcile store/master-slave state and message deliveries.
4. Never let two brokers write to the same store unless supported by the HA mechanism.

**Verify:** Clients resume publishing/consuming; in-flight transactions are reconciled; committed persistent messages are checked by event ID; consumer idempotency handles redeliveries.

### 7.6. Runbook F — Restore from Backup

Backups do not replace HA. HA minimizes downtime; backups recover from data errors, operator mistakes, corruption, or total cluster loss.

**Safe lab sequence:**

1. Select a completed backup and record timestamp, broker version, data path, checksum, and retention.
2. Stop the target restore broker; isolate network access so production clients cannot connect by mistake.
3. Prepare a clean volume/data directory per runbook.
4. Restore the complete consistent dataset per the broker's persistence guide.
5. Preserve file ownership and permissions for the service account.
6. Start the broker in isolation; read startup logs and verify store/journal recovery.
7. Inspect queues/addresses, message counts, scheduled messages, DLQ, durable subscriptions, and sample payloads.
8. Run a test consumer against lab destinations and reconcile event IDs.
9. Shift traffic only once approved by owners and after verifying RPO/RTO.

**Artemis:** Shared-store HA requires all relevant data directories (journal, bindings, paging, large messages) on shared storage; replication keeps copies on the backup node. Off-cluster backups still require consistent snapshots/copies via supported procedures. Never treat copying only the journal directory as a complete backup.

**Classic/KahaDB:** KahaDB documentation requires a consistent snapshot; the documented approach freezes the filesystem hosting the database before taking the backup so the journal snapshot is synchronized. For a simple lab, cleanly stopping the broker and backing up the entire data directory is easy to control. Never copy a live KahaDB directory casually and declare the backup valid.

**Verify RPO:** Compare the set of event IDs confirmed committed before the incident against the set present after restore. Classify missing, duplicate, and redelivered items. Never compare total message count alone, since two different datasets can have the exact same count.

## 8. Controlled Incident Drills

Run fault injection only on lab brokers with synthetic data. Never kill processes, fill disks, or sever networks in production.

### 8.1. Drill 1 — Consumer Stops, Backlog Grows

1. Start a producer sending 50 messages/second for 5 minutes.
2. Start the consumer and confirm ACK rate roughly matches enqueue rate.
3. Stop the lab consumer for 3 minutes.
4. Observe `message.count`, `consumer.count`, enqueue/ACK rates, and the `QueueHasBacklogWithoutConsumer` alert.
5. Restart the consumer.
6. Measure drain time and oldest-message-age.
7. Record sent, ACKed, redelivered counts, detection time, and recovery time.

**PASS when:** alert fires after its `for` duration, runbook identifies queue/owner, consumer recovers, and backlog drains without purging.

### 8.2. Drill 2 — Bounded Disk Pressure

Do not fill the host filesystem. In an isolated lab, intentionally set low address/store limits or use a small dedicated test volume.

1. Send persistent messages at a steady rate.
2. Grow the backlog by pausing the consumer.
3. Monitor paging/store usage and disk free space.
4. Verify alert thresholds trigger before the volume runs out of space.
5. Restore the consumer or lower the producer rate.
6. Verify producers unblock and the queue drains.

**PASS when:** alerts arrive before the filesystem fills up; on-call identifies the exact volume and queue; no persistence files are deleted manually.

### 8.3. Drill 3 — Broker Restart

1. Send a batch of persistent messages and commit.
2. Save the committed batch's event IDs.
3. Stop the broker as chosen (graceful restart in the first pass).
4. Start it back up against the same data directory.
5. Confirm broker recovery and queue state.
6. Consume/ACK the batch; reconcile event IDs and duplicates.

You may run a separate crash-test pass in the lab once backups and recovery plans exist. Document the crash method; a graceful restart does not prove resilience to power loss.

**PASS when:** messages committed under persistence settings survive; consumers process accurately; every redelivery/duplicate is accounted for.

### 8.4. Drill 4 — HA Failover

Run only if a properly configured live/backup pair has been built.

1. Confirm the backup is synced/ready.
2. Send a batch of persistent messages with event IDs.
3. Stop/crash the primary per the lab scenario.
4. Record backup activation and client reconnect timestamps.
5. Inspect committed messages, in-flight messages, and redeliveries.
6. Restore the primary per the failback policy.
7. Confirm no two nodes simultaneously claim the active role outside design.

**PASS when:** failover time meets lab RTO; backup activates only when HA conditions are met; event IDs and transaction uncertainty are reconciled.

### 8.5. Drill 5 — Backup Restore

1. Populate a queue with 100 distinct event IDs.
2. Commit and cleanly stop the broker.
3. Take a consistent backup per the broker's procedure.
4. Restart, add 20 new events, and simulate an incident requiring restore.
5. Isolate the target restore broker and restore from backup.
6. Verify the 100 events from backup time; verify whether the 20 post-backup events fall outside the RPO.
7. Record actual RTO and the procedure to route traffic back.

**PASS when:** the on-call engineer knows precisely which data was recovered, which data falls outside the recovery point, and never confuses an old backup with current state.

## 9. Complete Operational Profile Template

Use the following template as a handover skeleton; replace every placeholder with real measurements from your lab or deployment environment.

```markdown
# Operational Profile — Orders Messaging

## Service ownership
- Service owner: team-orders
- Broker owner: team-messaging-platform
- On-call: messaging-primary
- Environment: staging
- Broker: Artemis <version>
- Topology: live/backup replication
- Client endpoint: <dns-or-load-balancer>:61616

## Service objectives
- Publish-to-ACK p95: <target>
- Queue oldest age: <target>
- Availability: <target>
- RTO: <target>
- RPO: <target>
- Business data classification: <classification>

## Persistence and HA
- Journal type: <NIO|ASYNCIO|MAPPED>
- Transactional sync: <value>
- Non-transactional sync: <value>
- Data directories/volumes: <paths>
- HA mode: <shared-store|replication|single>
- Backup readiness signal: <metric-or-management-state>
- Backup cadence and retention: <policy>

## Destinations
| Address | Queue | Owner | Routing | Consumer min | Retention |
|---|---|---|---|---:|---|
| orders | orders.payment | payments | ANYCAST | 2 | <policy> |
| orders | orders.inventory | inventory | ANYCAST | 2 | <policy> |

## Metrics and alerts
| SLI/metric | Source | Warning | Critical | Owner | Runbook |
|---|---|---|---|---|---|
| queue oldest age | synthetic/app | <value> | <value> | payments | queue-backlog |
| queue backlog growth | broker counters | <value> | <value> | payments | queue-backlog |
| disk free | node exporter | <value> | <value> | infra | disk-pressure |
| DLQ count/rate | broker queue | >0 | <value> | messaging | dlq |

## Recovery
- Broker down: <runbook link>
- Disk pressure: <runbook link>
- Queue backlog: <runbook link>
- DLQ: <runbook link>
- HA failover: <runbook link>
- Backup restore: <runbook link>

## Last validation
- Date/time:
- Operator:
- Test scenario:
- RTO measured:
- RPO measured:
- Missing/duplicate event IDs:
- Follow-up actions:
```

This template is a living document. Every release changing broker/client versions, storage, TLS, destination policies, or HA topology must update the profile and re-run relevant checks.

## 10. Routine Operations Schedule

| Cadence | Checks | Evidence |
| --- | --- | --- |
| Every shift | Broker active, scrape targets, critical alerts, queue age, DLQ | Dashboard/alert review |
| Daily | Backlog trends, enqueue/ACK rates, expiry, auth failures, disk free | Daily operations note |
| Weekly | Consumer distribution, slow queues, JVM/GC, journal/paging growth | Capacity/health review |
| Monthly | Restore test, backup integrity, credential/certificate expiry, alert ownership | Recovery evidence/change record |
| After every release | Client reconnect, transactions, redelivery, TLS, destination policies, metric names | Release checklist |
| Post-incident | Timeline, impact, RTO/RPO, event reconciliation, alert quality | Post-incident review |

Never schedule backups without testing restores. A backup job reporting success proves only that the copy/snapshot ran; only a restore test proves the backup is usable.

## 11. Integrated Scenario Analysis

### Scenario A — Producer Keeps Sending, ACK Rate Is 0

Dashboards show `messages.added` rising steadily, `messages.acknowledged` nearly flat, consumer count dropped from 4 to 0, and disk free at 35%.

**Prompt:** Select the priority alert, identify the runbook, and explain why disk expansion is not yet needed.

*Guidance:* A critical queue with a backlog and zero consumers requires paging. Inspect deployments, connections, auth/permissions, and downstream health. Disk is not yet the primary symptom; monitor growth rate to forecast when storage pressure would occur.

### Scenario B — Broker Active, Backup Not Synced

Primary operates normally, backup process is running, yet the replica sync metric/state has not finished.

**Prompt:** Can HA status be marked healthy? What must on-call do?

*Guidance:* Never mark HA ready based solely on process uptime. Inspect network/replication throughput, storage, and initial sync; keep the primary serving and never force backup promotion while data sync is unconfirmed.

### Scenario C — Disk Free at 8%, Queue Backlog Growing

The broker is paging messages, consumer DB is timing out, and disk is nearly full.

**Prompt:** Determine the order of actions to prevent data loss.

*Guidance:* Throttle/rate-limit the producer, restore downstream/consumers, evaluate volume and paging growth, and expand storage per plan. Never delete journal/paging files manually and never disable persistence.

### Scenario D — Restore Has Matching Message Count, Missing Events

The backup held 10,000 messages. After restore, the queue still shows 10,000 messages, yet event ID reconciliation reveals 50 older events missing and 50 different events present.

**Prompt:** Why is count insufficient to prove a valid restore? What evidence is needed?

*Guidance:* Compare event IDs/checksums/business keys, transaction boundaries, duplicates/redeliveries, and backup timestamp. Report actual RPO by lost data, not solely by count.

### Scenario E — Classic Remote JMX Unreachable

Local JConsole on the broker host can view MBeans; the monitoring server cannot reach remote JMX.

**Prompt:** Should JMX be opened on all interfaces? What must be added to the profile?

*Guidance:* Remote JMX is disabled by default; it requires management-network design, authentication/TLS, firewall allowlists, credential rotation, and exporter mappings. Never expose unprotected JMX.

### Scenario F — Backlog Alert Fires Repeatedly During Batch Window

Queue `reports.daily` accumulates messages during the day, and consumers process them on schedule at 23:00.

**Prompt:** How should the alert be tuned to avoid false positives while still catching broken consumers?

*Guidance:* Align alert windows with operational schedules, monitor oldest age and expected consumer schedule; alert when deadlines are breached or backlogs fail to drain after the batch window, rather than on queue count alone.

## 12. Profile Acceptance Checklist

### Configuration

- [ ] Broker name/version, endpoints, protocols, and TLS documented.
- [ ] Persistence adapter/journal type, sync semantics, and data paths documented.
- [ ] Capacity/flow-control, paging, expiry, redelivery, and DLQ policies documented.
- [ ] HA mode, primary/backup state, sync conditions, and client reconnect documented.
- [ ] Management interfaces secured; zero secrets in the profile.

### Metrics and Alerts

- [ ] Broker, queue, JVM, OS, disk, network, and application probe metrics defined.
- [ ] Enqueue/ACK rates, backlog, oldest age, consumer count, delivering, and DLQ covered.
- [ ] Exporter mappings and verified metric names documented.
- [ ] Alerts specify severity, `for`, owner, action, and runbook link.
- [ ] Alerts exist for unsynchronized backups and filesystem pressure.
- [ ] Thresholds calibrated from baselines/SLOs rather than copied blindly from examples.

### Runbooks and Recovery

- [ ] Runbooks for broker down, backlog, disk pressure, DLQ, failover, and restore.
- [ ] Every runbook includes trigger, triage, decision, action, verify, and escalation.
- [ ] Stop conditions defined when HA state, ownership, or data state is unclear.
- [ ] Backups include timestamp, checksum, retention, and restore evidence.
- [ ] Drilled broker restart and restore; HA failover if supported by topology.
- [ ] Measured RTO/RPO and missing/duplicate event IDs recorded.

## 13. Extended Exercises

1. **Capacity forecast:** given average/peak enqueue rate, payload size, and expected consumer outage duration, estimate required queue/paging capacity; add journal overhead and headroom.
2. **Alert tuning:** using 24 hours of metrics, tune `for`, thresholds, and severities to separate normal batch windows from deadline-breaching backlogs.
3. **Provider comparison:** draft two profiles (Artemis and Classic), highlighting differences in metrics, management APIs, persistence, and HA.
4. **Failure game day:** assign one incident commander, one broker operator, and one scribe; drill broker down and disk pressure.
5. **Recovery review:** have a teammate execute a restore using only the handed-over profile. Anywhere they have to ask the author for help indicates missing runbook detail.

## 14. Official References

1. Apache ActiveMQ Artemis — [Metrics](https://artemis.apache.org/components/artemis/documentation/latest/metrics.html): Micrometer plugin contract, broker/address/queue metrics, and optional JVM metrics.
2. Apache ActiveMQ Artemis — [Management](https://artemis.apache.org/components/artemis/documentation/latest/management.html): JMX, Jolokia, Core/JMS management APIs, and resource inspection.
3. Apache ActiveMQ Artemis — [High Availability and Failover](https://artemis.apache.org/components/artemis/documentation/latest/ha.html): shared store, replication, backup synchronization, failover, and failback.
4. Apache ActiveMQ Artemis — [Persistence](https://artemis.apache.org/components/artemis/documentation/latest/persistence.html): journal, bindings, paging, large messages, and persistence behavior.
5. Apache ActiveMQ Artemis — [Using the Server](https://artemis.apache.org/components/artemis/documentation/latest/using-server.html): server configuration, data directories, and operational commands.
6. Apache ActiveMQ Classic — [JMX](https://activemq.apache.org/components/classic/documentation/jmx): Broker, Destination, Connection, PersistenceAdapter, and Health MBeans.
7. Apache ActiveMQ Classic — [KahaDB](https://activemq.apache.org/components/classic/documentation/kahadb): journal files, persistence settings, and recovery.
8. Apache ActiveMQ Classic — [How do I back-up KahaDB](https://activemq.apache.org/components/classic/documentation/how-do-i-back-up-kahadb): filesystem freeze and consistent snapshots.
9. Apache ActiveMQ Classic — [Automatic Reconnection](https://activemq.apache.org/components/classic/documentation/how-do-i-configure-automatic-reconnection): failover transport and client reconnect.
10. Prometheus — [Recording rules and alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): rule groups, `for`, labels, and annotations.
11. Prometheus — [Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, range vectors, and counter analysis.

> **Final Lab Outcome:** Another on-call engineer can identify which broker is serving, which queue is congested, how well data is protected, which alert requires action, and how to recover in a safe order. The profile is considered complete only once thresholds are validated, runbooks are drilled, and RTO/RPO are backed by measured evidence.

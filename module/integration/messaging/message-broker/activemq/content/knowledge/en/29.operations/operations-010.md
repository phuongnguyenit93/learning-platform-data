# Building Incident Runbooks for Backlog Growth, DLQ Spikes, and Capacity Incidents

> **Chapter:** Operations  
> **Scope:** Building response runbooks for three common Apache ActiveMQ Classic and Artemis operational incidents: **growing queue backlogs**, **dead-letter queue (DLQ) spikes**, and **broker/store/disk capacity thresholds**. The goal is controlled processing recovery, preserving valuable messages, and verifying true post-incident system stability.

When a queue jumps from 10,000 to 200,000 messages, reflexively adding consumers can overload the database. When a DLQ spikes, purging the DLQ just to zero out dashboards can destroy evidence of business bugs. When disk nears full, restarting the broker does not automatically shrink the journal and may prevent the broker from booting back up. A solid incident runbook must determine **where messages sit, arrival vs. processing rates, failure root causes, which resource is running out, and which actions are safe**.

Three guiding operational principles:

1. **Preserve evidence before changing state:** record queue depth, in-flight counts, rates, DLQ state, broker logs, disk/store usage, and incident timestamps.
2. **Stabilize ingress before scaling processing:** control producers/rates when backlogs grow fast or downstream is overloaded.
3. **Replay or discard messages only after classification:** verify root cause, business IDs, idempotency, and authorization to handle failed data.

The runbooks below apply to both Classic and Artemis; metric names, admin tools, and policies are separated by broker.

## 1. Incident Classification and Severity

Not every high queue depth is an incident. Assess based on **backlog trend, message age, business SLA, DLQ activity, and resource headroom**.

| Severity | Typical Signals | Impact | Initial Action |
|---|---|---|---|
| **SEV-1 — Critical** | Store/disk nearly full risking broker stop; multiple critical queues stalled; rapid DLQ growth in payment/order flows; widespread producer blocking. | Core transactions disrupted or at risk of losing intake capability. | Declare incident, page broker + app + infra teams, throttle producers, protect data and capacity. |
| **SEV-2 — High** | Backlog rising continuously with oldest age breaching SLA; DLQ climbing on a key flow; store usage rising fast yet headroom remains. | Partial business delay, elevated retries, or cascading risk. | Assign incident owner, pinpoint offending queue, tune rates/capacity carefully. |
| **SEV-3 — Medium** | One queue growing slowly, minor DLQ additions at low rate, no SLA breach; resources stable. | Limited impact or manageable during shift. | File ticket, investigate root cause, and track trends. |
| **SEV-4 — Low** | Brief spike self-recovered, DLQ holds known/test data, zero SLA impact. | Negligible impact. | Log event, tune alert noise, and refine thresholds. |

Specific thresholds must come from each queue's SLO and baseline. For example, a transaction queue might alert when oldest message age exceeds 2 minutes, whereas a batch reporting queue tolerates hours. **Never apply one uniform depth threshold across all queues.**

### 1.1. Conditions Requiring Immediate Incident Escalation

- Filesystem hosting journal/store falls below defined operational headroom or fills faster than response time allows.
- Broker reports store full, paging failures, journal write failures, or widespread producer blocking.
- Critical queues breach oldest-age business limits and continue climbing.
- DLQs receive error messages across multiple queues/tenants or a schema/dependency bug triggers mass poison messages.
- Any signs of message loss, duplicate business effects, or unsafe split-brain/replication states.

## 2. Standard Response Workflow for the First 15 Minutes

```mermaid
flowchart TD
    A["Alert: backlog / DLQ / capacity"] --> B["Open incident, record timestamp and owner"]
    B --> C["Capture queue, broker, disk, and log state"]
    C --> D{"Risk of broker/store halt?"}
    D -->|"Yes"| E["Protect disk/store, throttle or block producers cleanly"]
    D -->|"No"| F["Identify queue/address and backlog velocity"]
    E --> G["Classify root cause and affected data"]
    F --> G
    G --> H{"Is DLQ growing?"}
    H -->|"Yes"| I["Preserve samples, classify errors, prevent blind replay"]
    H -->|"No"| J["Recover consumers/downstream or throttle producers"]
    I --> K["Choose fix, controlled replay, or quarantine"]
    J --> L["Verify rates, age, queues, and business completion"]
    K --> L
    L --> M["Monitor stability, close incident, and run postmortem"]
```

### 2.1. Pre-Intervention Evidence Checklist

Record the following at consistent timestamps:

| Category | Data to Capture |
|---|---|
| Identity | Environment, broker name/ID, broker version, node, queue/address, tenant/business flow. |
| Queue | Pending/depth, delivering/in-flight, scheduled, consumer count, enqueue/dequeue or added/acknowledged counters. |
| Rates | Enqueue rate, ACK/dequeue rate, handler success/failure rate, backlog growth. |
| Message age | Oldest pending age, p95/p99 queue wait, timestamp when the first message breached SLA. |
| DLQ | Depth, growth rate, source queue, delivery count, error class, redacted sample business IDs. |
| Broker | Memory/store/temp usage, paging, journal health, connections, producer flow control, broker uptime. |
| Host/storage | Free disk bytes and inodes, filesystem mounts, I/O latency, throughput, JVM heap/GC, CPU, memory. |
| Recent changes | App deploys, schema/config changes, producer rate jumps, consumer concurrency changes, network/storage events. |

Never capture only a single snapshot. Capture at least three points: **at alert**, 5 minutes later, and 10–15 minutes later. That reveals whether backlog is rising, plateauing, or draining.

### 2.2. Incident Roles

- **Incident commander:** sets severity, coordinates responders, maintains timeline.
- **Broker operator:** reads queue/store/HA state, executes approved broker actions.
- **Application owner:** inspects consumers/producers/downstream, fixes handler bugs and idempotency.
- **Platform/storage owner:** checks disk, filesystem, I/O, volumes, and capacity.
- **Business owner:** confirms SLAs, prioritizes flows, authorizes quarantine/replay/drop per business policy.

One person can cover multiple roles in smaller teams, yet **one person must own coordination and decision logging**.

## 3. Diagnosing Backlog: Pinpointing Why a Queue Is Growing

Let:

- `λin`: message arrival rate at the queue (messages/second).
- `λack`: rate at which the broker records ACKs/dequeues.
- `B`: current backlog, using clearly defined pending or outstanding metrics.

When `λin > λack` persists, backlog grows. Approximate growth rate is `λin - λack` assuming no expiry, DLQ, purge, transfer, or accounting differences alter the balance.

### 3.1. Computing Growth Rate and Drain ETA

5-minute example:

| Metric | Value |
|---|---:|
| Enqueue rate | 120 msg/s |
| ACK rate | 70 msg/s |
| Starting backlog | 30,000 |
| Estimated net growth | +50 msg/s |
| Backlog after 5 minutes | ~45,000 under steady conditions |

If after fixing consumers, enqueue drops to 40 msg/s and ACK reaches 100 msg/s, net drain is 60 msg/s. On a 45,000 backlog:

\[
\text{Drain ETA} \approx \frac{45\,000}{100-40}=750\text{ seconds}
\]

The 12.5-minute ETA is an estimate. If handler throughput degrades under DB load, payloads are large, retries spike, or consumers hit paging/disk bottlenecks, actual time will be longer.

**If ACK rate does not exceed enqueue rate, there is no finite drain ETA under a linear model.** Reduce arrival rate, restore downstream health, or add capacity once the bottleneck is confirmed scalable.

### 3.2. Backlog Root-Cause Matrix

| Pending | Delivering | ACK Rate | Consumer Count | Causes to Check |
|---|---|---|---|---|
| Rising fast | Low | Near 0 | 0 | Listeners down, wrong destination, ACL/selector, or consumer undeployed. |
| Rising | Low | Low | > 0 | Consumers exist but no dispatch: prefetch/flow control, selector, thread starvation, or queue binding. |
| Dropping/steady | Very high | Low | > 0 | Consumers pulled many messages yet handlers/DB stuck; transactions uncommitted. |
| Rising | Rising | Non-zero but < arrival | > 0 | System is processing yet capacity cannot match producers. |
| Low | Low | High | > 0 | Queue may be draining; verify oldest age and business completion. |
| Sudden spike post-deploy | Fluctuating | Dropping | > 0 | Consumer regression, schema/converter mismatch, dependency or config change. |

### 3.3. Locating the Bottleneck Along the Processing Chain

```text
Producer
   |
   v
Broker accept / persistence
   |
   v
Queue dispatch / prefetch
   |
   v
Consumer handler
   |
   v
Database / HTTP / downstream
   |
   v
JMS ACK / transaction commit
```

Inspect in order:

1. **Producer → broker:** did enqueue rate jump abnormally? Did producer send latency/exceptions spike? Are producer retries creating duplicates?
2. **Broker accept/persistence:** are store usage, journal I/O, paging, memory usage, or producer flow control abnormal?
3. **Dispatch:** are consumer count, delivering count, prefetch, and queue bindings reasonable?
4. **Handler:** check p95/p99 duration, exceptions, thread pools, GC, lock contention.
5. **Downstream:** check DB connection pools, query latency, HTTP 429/5xx, circuit breakers, rate limits.
6. **ACK/commit:** check transaction duration, rollbacks, connection losses, redeliveries, and ACK rates.

Never increase consumer concurrency when the database is already at connection saturation. Adding consumers may just shift backlog from the broker into in-flight buffers and push downstream deeper into failure.

## 4. Responding to Backlog Growth by Branch

### 4.1. Consumers Stopped or Not Receiving Messages

**Signals:** pending rising, delivering low, consumer count at 0 or below baseline.

Actions:

1. Check deployments/replicas, health checks, listener container state, and broker connections.
2. Check destination names, queue/address bindings, routing types, selectors, and authorization.
3. Inspect broker logs for authentication failures, connection resets, closed consumers, or missing addresses/queues.
4. Restore the right consumer version/config; scale replicas only after confirming downstream headroom.
5. Watch consumer count, delivering, ACK rate, and oldest age until backlog starts dropping.

Never delete/recreate a queue to "refresh" consumers; that can lose or alter queue state.

### 4.2. Consumers Running Yet Processing Slowly

**Signals:** normal consumer count, rising handler p95/p99, low ACK rate, possibly high in-flight.

Actions:

- Inspect thread dumps, CPU/GC, executor queues, and lock wait times.
- Check database/HTTP dependencies, pool exhaustion, and rate limits.
- Lower concurrency if multiple consumers contend on the same resource.
- Lower prefetch if one consumer buffers too many messages while handlers lag; adjust incrementally and re-measure fairness/throughput.
- Fix slow queries, batch sizes, timeouts, or downstream bottlenecks before adding replicas.

### 4.3. Producers Sending Faster Than Capacity

**Signals:** enqueue rate rose while consumers/handlers stay healthy; net backlog climbs steadily.

Priorities:

1. Apply rate limits or backpressure at producers/APIs.
2. Temporarily reduce upstream batch sizes/parallelism where possible.
3. Scale consumer concurrency only if downstream has headroom.
4. Prioritize queues by SLA/business criticality; keep batch workloads from starving critical transactions.
5. Calculate drain ETA and communicate realistic recovery estimates from live measurements.

### 4.4. Broker Flow Control Blocking Producers

Flow control protects the broker when memory/store/address capacity fills. When producer send latency climbs or sends block:

- Identify whether the broker is guarding memory, persistent store, temp store, or address capacity.
- Check free disk, journal I/O, and consumer draining.
- Never disable producer flow control just to lower latency; doing so can exhaust broker memory/disk and crash the broker.
- Throttle producers upstream, clear backlogs, and restore headroom before raising limits.

## 5. Handling DLQ Spikes: Classify Before Replaying

A growing DLQ **signals messages are failing normal processing**. Causes include poison messages, schema bugs, dependency outages, authorization errors, exceeded delivery attempts, or expired messages routed by configuration. A DLQ is never "trash" to purge routinely without classification.

### 5.1. Classifying DLQ Messages

| Category | Signals | Handling |
|---|---|---|
| **Transient dependency failure** | DB/HTTP timeouts, 429/503, network resets; clustered timestamps. | Restore dependency, verify retry policy, and run bounded replay. |
| **Poison message / invalid data** | Specific payloads/schemas always fail parsing/validation. | Quarantine, repair data or consumer compatibility; replay after testing. |
| **Authorization/configuration** | Permission denied, destination mismatch, missing credentials. | Fix ACLs/config first; do not replay while consumers remain unauthorized. |
| **Business rejection** | Invalid per business rules; should not auto-retry. | Keep audit trail, route to business review or manual resolution workflow. |
| **Expired/too-late message** | Message age exceeded TTL/SLA; expiry count rising. | Decide if late processing is valid or must be canceled/reconciled by business. |
| **Duplicate/idempotency conflict** | Business ID already exists or prior side effect may have committed. | Reconcile source of truth; never replay blindly. |

### 5.2. Collecting Minimum Metadata

Before replaying, capture:

- Broker, source queue/address, DLQ name, DLQ entry timestamp.
- `JMSMessageID`, `JMSCorrelationID`, business request ID/event ID.
- Original destination/source metadata if supplied by the broker.
- `JMSRedelivered`, delivery count/provider-specific delivery attempts.
- Exception class/reason, stack trace stripped of secrets/PII.
- Payload hash or saved payload copy per data-handling policy.
- Business reconciliation status: not executed, executed, or unknown.

Never paste full payloads, tokens, payment info, or PII into logs/incident chats. Reference secure saved records using message IDs and payload hashes.

### 5.3. Deciding Between Replay, Quarantine, and Drop

```mermaid
flowchart TD
    A["Message in DLQ"] --> B["Save metadata and classify error"]
    B --> C{"Root cause fixed?"}
    C -->|"No"| D["Hold / quarantine"]
    C -->|"Yes"| E{"Did business effect occur? "}
    E -->|"No"| F["Bounded replay, preserve idempotency key"]
    E -->|"Occurred or unknown"| G["Reconcile source of truth"]
    G --> H{"Provably safe?"}
    H -->|"Yes"| F
    H -->|"No"| D
    F --> I["Monitor ACKs, duplicates, and DLQ"]
    I --> J["Close batch once fully reconciled"]
```

**Start replaying only when** the root cause is fixed, the target destination is ready, consumer versions are compatible, business IDs stay intact, and rate/batch limits are set. If prior outcomes are unknown, reconcile before re-sending.

### 5.4. Safe Replay Procedure

1. Select a small batch filtered by source queue, error type, and time window; never replay an entire DLQ at once.
2. Save metadata and counts before replaying.
3. Verify consumers process the matching payload cleanly in staging or test.
4. Preserve business idempotency keys and correlation IDs; never mint new IDs to bypass deduplication.
5. Replay to the **verified source destination** or a dedicated recovery queue; never dump messages into default queues.
6. Throttle replay rate/concurrency to avoid creating a secondary backlog.
7. Watch accepted, ACKed, failed, redelivered, duplicate business IDs, and DLQ recurrence metrics.
8. Reconcile replayed message counts against business outcomes; retain any messages still failing.

Never execute un-audited bulk move/purge commands. When using broker management UIs/CLIs, verify whether commands browse, move, retry, or delete before running in production; several admin operations are irreversible.

## 6. Configuring DLQs and Retries to Prevent Repeat Incidents

### 6.1. ActiveMQ Classic: Individual Dead-Letter Queues

In `activemq.xml`, policy entries can use `IndividualDeadLetterStrategy` to route each queue's failed messages to its own DLQ:

```xml
<destinationPolicy>
    <policyMap>
        <policyEntries>
            <policyEntry queue=">" producerFlowControl="true">
                <deadLetterStrategy>
                    <individualDeadLetterStrategy
                        queuePrefix="DLQ."
                        useQueueForQueueMessages="true"
                        processExpired="false"/>
                </deadLetterStrategy>
            </policyEntry>
        </policyEntries>
    </policyMap>
</destinationPolicy>
```

This snippet goes in Classic broker configuration. Messages from `orders.in` route to `DLQ.orders.in` after exceeding configured client/broker retry policies. `processExpired="false"` keeps expired messages out of this dead-letter strategy; to inspect expired messages separately, configure an appropriate expiry destination/policy and monitor it independently.

Classic clients use `RedeliveryPolicy` to configure delays and retry limits. Brokers can also use redelivery plugins where appropriate; pick **one clear retry mechanism** to avoid unbounded overlapping client and broker retries.

Client policy example:

```java
import org.apache.activemq.ActiveMQConnectionFactory;
import org.apache.activemq.RedeliveryPolicy;

ActiveMQConnectionFactory factory =
        new ActiveMQConnectionFactory("tcp://broker-a:61616");

RedeliveryPolicy policy = new RedeliveryPolicy();
policy.setInitialRedeliveryDelay(1_000);
policy.setRedeliveryDelay(5_000);
policy.setUseExponentialBackOff(true);
policy.setBackOffMultiplier(2.0);
policy.setMaximumRedeliveries(5);
factory.setRedeliveryPolicy(policy);
```

This is a **client-side policy**: every consumer using this factory inherits it. Other consumers with separate factories may behave differently. Test actual delivery counts and DLQ destinations with your exact client/broker versions.

### 6.2. Artemis: Dead-Letter Addresses and Delivery Attempts

In `broker.xml`, address settings can govern an address family:

```xml
<address-settings>
    <address-setting match="orders.#">
        <dead-letter-address>DLQ</dead-letter-address>
        <expiry-address>ExpiryQueue</expiry-address>
        <redelivery-delay>1000</redelivery-delay>
        <redelivery-delay-multiplier>2.0</redelivery-delay-multiplier>
        <max-redelivery-delay>30000</max-redelivery-delay>
        <max-delivery-attempts>5</max-delivery-attempts>
    </address-setting>
</address-settings>
```

`orders.#` matches addresses prefixed with `orders.` using Artemis wildcard syntax. `max-delivery-attempts` caps delivery tries before applying dead-letter handling; `redelivery-delay` and the multiplier create exponential waits bounded by `max-redelivery-delay`. Provision the DLQ address and matching queues/bindings so messages actually land somewhere operators can inspect.

### 6.3. Retries Must Fit Within a Time Budget

With exponential backoff, total retry duration can breach SLAs. For example, delays of 1s, 2s, 4s, 8s, 16s already span 31 seconds before counting handler and broker time. For payments/orders, decide:

- Maximum time a message may spend waiting on retries.
- Retry counts tailored to failure class.
- Which errors retry vs. move immediately to DLQ.
- When circuit breakers halt downstream calls.
- Who owns replaying once dependencies recover.

Never retry validation/business rejections like transient network errors. Retrying deterministic errors only amplifies load and swells DLQs.

## 7. Responding to Capacity Incidents in ActiveMQ Classic

Classic enforces `systemUsage` thresholds for memory, persistent store, and temporary store. When any hits its limit, the broker activates producer flow control or rejects sends per config. Distinguish:

- **Memory usage:** broker memory tracking messages/cursors; rapid spikes pressure the heap.
- **Store usage:** persistence adapter space for persistent messages/journal.
- **Temp usage:** temporary storage for cursors/spooling or non-persistent messages per broker mechanics.
- **Filesystem free space:** actual bytes left on the volume, distinct from logical broker limits.

Low logical usage alongside a full filesystem (due to logs, snapshots, or other files) is still a capacity outage. Conversely, free filesystem space alongside a hit broker store limit still triggers flow control on producers.

### 7.1. Configuring `systemUsage` Limits

Illustrative `activemq.xml` snippet:

```xml
<systemUsage>
    <systemUsage>
        <memoryUsage>
            <memoryUsage percentOfJvmHeap="60"/>
        </memoryUsage>
        <storeUsage>
            <storeUsage limit="80 gb"/>
        </storeUsage>
        <tempUsage>
            <tempUsage limit="20 gb"/>
        </tempUsage>
    </systemUsage>
</systemUsage>
```

These are **example limits**, not default sizings. Store/temp limits must be smaller than allocated volume size after reserving journal recovery headroom, logs, backups/snapshots, and other files. `percentOfJvmHeap` does not replace checking actual heap/GC metrics. Before changing settings, verify persistence adapters, data directories, and underlying filesystems.

### 7.2. Procedure When Classic Store Usage Rises

1. Identify which queue/destination contributes the largest persistent backlog via JMX queue stats and enqueue/dequeue trends.
2. Check consumer count, ACK rate, oldest age, and DLQ; store growth often stems from stalled consumers or long retention.
3. Check journal/data directories, free disk, inodes, I/O latency, and broker logs.
4. Throttle producers or pause low-priority flows if consumers/downstream cannot drain.
5. Restore consumers or blocked dependencies; never delete data directories/KahaDB files to reclaim space.
6. Monitor store usage and free filesystem space while draining; confirm usage drops via persistence adapter reclaim/cleanup.

**Never directly delete journal/DB files managed by the broker.** Manual deletion loses messages, corrupts journal indexes, or prevents recovery. Old data cleanup must go through broker management per destination type with business approval.

### 7.3. Producer Flow Control and Send Failures

`producerFlowControl="true"` creates protective backpressure when destinations/resources hit limits. During an incident:

- Check whether producers are blocking in `send` or catching exceptions.
- Check broker logs for usage-limit/flow-control events.
- Check producer send latency and timeouts, not just connection counts.
- Throttle producers upstream before increasing usage limits.

Never disable flow control or raise store limits above volume capacity just to let producers keep sending. That turns a recoverable backlog into a full filesystem and complete broker outage.

### 7.4. Inspecting Classic via JMX

Read `BrokerView` and `QueueView` MBeans over secured JMX. Useful attributes:

| MBean | Attribute | Purpose |
|---|---|---|
| BrokerView | `MemoryPercentUsage` | Broker memory pressure. |
| BrokerView | `StorePercentUsage` | Persistent store pressure. |
| BrokerView | `TempPercentUsage` | Temporary store pressure. |
| BrokerView | `CurrentConnectionsCount` | Active connection count. |
| QueueView | `QueueSize`, `InFlightCount` | Pending/in-flight counts per version semantics. |
| QueueView | `EnqueueCount`, `DequeueCount`, `ExpiredCount` | Receive, ACK, and expiry rates via deltas. |

Note that counters reset on broker restarts or statistics resets. Correlate metrics with `Uptime` and host filesystem metrics at the same timestamps. If JMX is unreachable during an incident, never expose unauthenticated JMX publicly; use pre-configured secure management paths.

## 8. Responding to Capacity Incidents in Artemis

Artemis manages capacity per address and broker-wide. When an address fills, `address-full-policy` decides whether to page, block, drop, or fail sends. Picking the wrong policy can lose messages or cause cascading backpressure.

### 8.1. Address Full Policies

| Policy | Behavior When Address Hits `max-size-bytes` | Operational Risk |
|---|---|---|
| `PAGE` | Broker pages messages to paging storage | Relieves memory yet still consumes disk; monitor paging volume |
| `BLOCK` | Producers block/experience backpressure sending to full address | Preserves messages better, though latency propagates upstream |
| `FAIL` | Sends rejected when address is full | Producers must handle exceptions/retries; prevent retry storms |
| `DROP` | New messages may be discarded when address is full | Data loss risk; use only with explicit business approval |

### 8.2. Configuring Address Capacity

Example in `broker.xml`:

```xml
<address-settings>
    <address-setting match="orders.#">
        <max-size-bytes>536870912</max-size-bytes>
        <page-size-bytes>10485760</page-size-bytes>
        <address-full-policy>PAGE</address-full-policy>
    </address-setting>
</address-settings>
```

Here `max-size-bytes` caps logical memory for addresses matching `orders.#`; `page-size-bytes` sets page file size. Choosing `PAGE` only shifts pressure from memory to paging storage—**it creates no physical disk space**. Place the paging directory on a volume with sufficient capacity and monitor the underlying filesystem.

If business requires producers to wait when full, use `BLOCK`; if sends must fail fast so producers apply backoff, consider `FAIL`. Choose `DROP` only when business requirements allow losing messages and metrics/audits track drops.

### 8.3. Procedure When Artemis Paging/Disk Grows

1. Identify which addresses are paging and which queues hold backlog; inspect `MessageCount`, `DeliveringCount`, `MessagesAdded`, and `MessagesAcknowledged`.
2. Read paging metrics, broker logs, and filesystems hosting paging/journal directories.
3. Verify consumer demand, ACK rates, address routing, and cluster redistribution; never assume messages automatically moved to another node.
4. If producers block, inspect downstream and apply upstream rate limits; never switch to `DROP` just to silence alerts.
5. Restore consumers or dependencies; expand capacity only when physical volumes/IOPS have headroom.
6. As queues drain, monitor paging/store usage and confirm the broker reclaims page files per its lifecycle.

Never delete files inside `paging` or `journal` directories while the broker is running. Never delete queues/addresses solely to free disk before verifying message ownership and retention.

### 8.4. Reading Queue Stats with Artemis CLI

From the Artemis install directory, management commands can query queue stats:

```bash
./artemis queue stat \
  --url tcp://127.0.0.1:61616 \
  --user monitor \
  --password "$ARTEMIS_MONITOR_PASSWORD"
```

This syntax is illustrative; check CLI options for your exact release and use an account with least-privilege read/management permissions. Never put literal passwords into shell history; inject secrets safely per environment. Read per-queue/address output and reconcile against JMX/management metrics, paging usage, and filesystems.

### 8.5. Distinguishing Address-Full From Global Broker Pressure

One address can hit `max-size-bytes` while other addresses run normally. Conversely, broker-wide disk can fill from combined journal/paging across many addresses, logs, or snapshots even before any single address hits its limit. During incidents, check all of:

- Per-address/queue backlogs and address-full policies.
- Global broker memory/store limits.
- Paging/journal directory usage.
- Free filesystem space, inodes, and I/O latency.
- Peer brokers if clustered; never infer cluster-wide health from a single node.

## 9. Scaling Capacity Without Amplifying the Incident

Adding capacity only helps if the bottleneck lies in a scalable resource. Use this table to pick actions:

| Bottleneck | Candidate Action | Prerequisites Before Scaling |
|---|---|---|
| Consumer CPU-bound | Increase listener concurrency/replicas or scale consumer service | CPU has headroom, downstream is unconstrained, queue ordering allows parallelism |
| Consumer DB-bound | Optimize queries/indexes/batches; expand DB pool carefully | DB has connection/I/O headroom and short transactions |
| Producer burst | Rate limits, token buckets, upstream backpressure, batch scheduling | Identify which producer drives most arrival traffic |
| Broker memory pressure | Lower prefetch, shrink message/batch sizes, increase heap only after profiling | Host RAM and GC headroom suffice without swapping |
| Persistent store pressure | Drain backlog, expand storage capacity/IOPS, or adjust retention per policy | Storage layout and recovery headroom accounted for |
| Paging pressure | Recover consumers, throttle producers, expand paging volume if needed | Paging directory sits on a volume with sufficient capacity and I/O |
| Retry storm | Backoff, jitter, circuit breakers, retry caps, classify deterministic failures | Failing dependency identified with recovery mechanisms |

### 9.1. Safe Consumer Scaling Rules

1. Increase concurrency in small steps, e.g., 2 → 4 → 6, observing after each step.
2. Monitor ACK rate, handler p95/p99, DB pool waits, downstream error rates, and in-flight counts.
3. If throughput stalls while downstream latency climbs, roll concurrency back down.
4. If queues rely on ordering/grouping, confirm parallelism preserves ordering by business key.
5. Once backlog drops, scale concurrency back to baseline if elevated levels were only for temporary drain.

Never scale based on consumer count alone. **Effective capacity is completion throughput**, not running listener thread count.

### 9.2. Sizing Capacity From Arrival Rate and Drain Targets

Suppose normal arrival is 80 msg/s, backlog is 72,000, and you need to drain within 20 minutes. Minimum required drain rate:

\[
\lambda_{ack,target}
= \lambda_{in} + \frac{B}{T}
= 80 + \frac{72\,000}{1\,200}
= 140\text{ msg/s}
\]

The consumer fleet must sustain roughly 140 ACK/s under real conditions to handle fresh arrivals while draining the backlog in 20 minutes. If a single consumer reliably achieves 14 ACK/s, linear division suggests 10 consumers, though overhead, downstream capacity, prefetch, and message distribution must be checked before applying.

## 10. Recovery, Verification, and Closing the Incident

Never close an incident as soon as queue depth drops. Confirm backlog processed cleanly, DLQ stops growing, and broker headroom is restored.

### 10.1. Technical Recovery Criteria

- Enqueue and ACK rates return to healthy normal-load ratios.
- Pending drops along expected trend; oldest age returns within SLA.
- Delivering/in-flight stabilizes without abnormal spikes.
- Consumer counts, handler durations, and error rates return to baseline.
- DLQ rate stops exceeding known baselines; new messages no longer fail.
- Memory/store/temp or Artemis paging usage retains headroom and does not grow unbounded.
- Filesystem free space/inodes/I/O latency sit in safe ranges; broker logs show no store-full/journal/paging errors.
- Producer send latency/exceptions and consumer reconnects/rollbacks stabilize.

### 10.2. Business Recovery Criteria

- Reconcile received, completed, pending, and DLQ business event counts.
- Check for duplicate business IDs and repeated side effects.
- Replayed messages reached final outcomes; unresolved items remain quarantined with clear owners.
- Business owner confirms delayed workflows completed or have compensation plans.
- No messages were purged/dropped outside audited decisions.

### 10.3. Sample Incident Timeline

| Time | Record |
|---|---|
| T0 | Initial alert, affected queue/address, and severity. |
| T+5m | Pending/in-flight, enqueue/ACK rates, DLQ rate, disk/store usage. |
| T+10m | Suspected root cause, evidence, producer/consumer throttling decision. |
| T+15m | Applied changes, approvers, before/after metrics. |
| T+30m | Backlog/oldest age/ETA, DLQ recurrence, remaining resource headroom. |
| Recovery | Technical and business criteria met, owner sign-off. |

### 10.4. Blameless Postmortem

After resolving the incident, answer:

1. Which conditions pushed backlog/DLQ/capacity past thresholds?
2. Which alerts fired early, and which fired too late or created noise?
3. Why couldn't consumers/downstream absorb the arrival rate?
4. Did retry/backoff amplify the outage?
5. Did the DLQ hold sufficient metadata and a clear replay procedure?
6. Were disk/store headroom and paging/retention sized for peak bursts?
7. Were any manual interventions risky or missing audit trails?
8. Which action items have clear owners, due dates, and verifiable completion criteria?

Every action item should tie to a testable improvement: oldest-age alerting, replay runbooks, capacity tests, consumer idempotency, disk forecasting, or producer rate limits.

## 11. Practice Response Drills

Run drills in an isolated lab using synthetic data; never generate artificial backlogs/DLQs or fill disks in production.

### 11.1. Scenario A — Producers Faster Than Consumers

**Setup:** producer sends 100 msg/s; consumer processes 60 msg/s.

**Execution:** observe pending, delivering, enqueue rate, ACK rate, and oldest age every 30 seconds. After 3 minutes, reduce producer rate to 40 msg/s or scale consumer capacity if downstream has headroom.

**Expected result:** before tuning, backlog grows ~40 msg/s; afterward, ACK rate exceeds arrival and backlog falls. Compute drain ETA and compare against actual measurement.

### 11.2. Scenario B — Poison Messages Spiking DLQ

**Setup:** consumer throws deterministic errors on invalid-schema payloads; configure lab max retry limits.

**Execution:** send a small batch mixing valid and poison messages. Monitor delivery attempts, redeliveries, source queue, and DLQ.

**Expected result:** valid messages are ACKed; poison messages retry per policy then land in DLQ. Classify metadata and test replaying after fixing parser/validation in staging.

### 11.3. Scenario C — Address/Store Approaching Full

**Setup:** configure low address/store limits in a lab broker and send persistent messages with consumers stopped.

**Execution:** observe memory/store/paging usage and producer send latency. Test `PAGE` and `BLOCK` policies in Artemis; test producer flow control in Classic.

**Expected result:** understand the difference between paging to disk and blocking producers; confirm logical limits do not replace physical disk capacity. Afterward, start consumers and verify drain/reclaim.

### 11.4. Scenario D — Downstream Outage Causing a Retry Storm

**Setup:** consumer calls a mock HTTP service returning 503/timeouts.

**Execution:** observe handler failures, redeliveries, DLQ rate, connection pools, and enqueue/ACK gap. Add exponential backoff/jitter or circuit breakers in the consumer.

**Expected result:** retries are bounded, downstream avoids hammering, queue backlog stabilizes; once dependency recovers, throughput returns under control.

## 12. Operator Action Checklists

### When Backlog Grows

- [ ] Identify broker, address/queue, business flow, and SLA.
- [ ] Record pending, delivering, consumer count, enqueue/ACK rates, and oldest age.
- [ ] Check consumer health, handler latency, and downstream capacity.
- [ ] Check producer bursts, duplicate retries, and broker flow control.
- [ ] Choose producer throttling or consumer scaling based on the bottleneck.
- [ ] Calculate drain ETA and track trends after every change.

### When DLQ Grows

- [ ] Record DLQ depth/rate, source queue, error class, and delivery attempts.
- [ ] Save metadata/payload hashes per data protection policies.
- [ ] Classify transient, poison, auth/config, business rejection, expired, and duplicate items.
- [ ] Fix root cause before replaying.
- [ ] Reconcile business effects and keep idempotency keys intact.
- [ ] Replay in small batches, cap rates, watch recurrence, and audit outcomes.

### When Capacity Climbs

- [ ] Check memory/store/temp/paging usage alongside actual filesystems.
- [ ] Check free disk, inodes, I/O latency, and journal/paging/log directories.
- [ ] Identify queues/addresses driving the largest backlog.
- [ ] Reduce arrivals or restore draining; never manually delete store/journal files.
- [ ] Never disable flow control or switch to `DROP` to hide alerts.
- [ ] Confirm headroom and space reclamation once backlog shrinks.

## 13. Self-Check Questions

**1.** Queue backlog grows while consumer count is 0. Should you increase prefetch?

**Answer:** No. No consumers are receiving messages; inspect listener deployments, connections, destinations, ACLs, and selectors first.

**2.** Pending drops while delivering climbs sharply and ACK rate is near 0. Can you conclude the backlog is processed?

**Answer:** No. Messages are dispatched yet unacknowledged; consumers may be holding them without completing processing.

**3.** DLQ spiked due to HTTP 503s. Should you replay everything as soon as the service returns one HTTP 200?

**Answer:** No. Verify dependency stability, fix retry/backoff, replay a small batch, and watch rates/errors/duplicates.

**4.** A DLQ message's business ID already exists in the database while the JMS commit outcome was unknown. What is safe?

**Answer:** Reconcile the source of truth and idempotency first. Never mint a new business ID or replay blindly.

**5.** Artemis address full uses `PAGE`. The paging disk volume is nearly full. Will increasing `max-size-bytes` fix it?

**Answer:** Not if the physical volume lacks headroom. `PAGE` shifts pressure to disk; you must cut arrivals, drain backlog, or expand storage appropriately.

**6.** Classic `StorePercentUsage` is low while the filesystem hosting KahaDB is nearly full. Can you ignore it?

**Answer:** No. Logical store usage and free filesystem space measure different things; the broker can hit journal write errors even before logical metrics hit limits.

**7.** Should you disable producer flow control so sends do not block?

**Answer:** No. Flow control is protective backpressure for the broker; disabling it can lead to memory/disk exhaustion and a wider outage.

**8.** Does DLQ depth hitting 0 after a purge prove an incident is resolved?

**Answer:** No. Messages may simply have been deleted while the root cause remains broken. Audit affected messages, inspect producers/consumers, and reconcile business state.

## 14. Key Takeaways

Responding to backlogs, DLQ spikes, and capacity incidents is one unified workflow: **measure state → pinpoint root cause → stabilize arrivals → restore processing → handle failed messages → verify business state and capacity**. Queue depth must always be read alongside delivering/in-flight counts, rates, and oldest age. DLQs require classification before replay. Capacity must be observed at both broker logical limits and physical filesystems.

With **ActiveMQ Classic**, monitor `systemUsage`, memory/store/temp usage, producer flow control, and JMX BrokerView/QueueView; never manually delete KahaDB/journal files. With **Artemis**, monitor address settings, `max-size-bytes`, `address-full-policy`, paging/journal, and filesystems; understand `PAGE`, `BLOCK`, `FAIL`, and `DROP` before choosing them. Close an incident only once queues, DLQs, consumers, broker resources, and business reconciliations all pass recovery criteria.

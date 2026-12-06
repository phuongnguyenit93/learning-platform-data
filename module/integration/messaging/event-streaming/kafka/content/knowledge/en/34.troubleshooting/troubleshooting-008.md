# CommitFailedException and continuous rebalances

`CommitFailedException` typically occurs when a consumer attempts to commit offsets after losing valid membership in the consumer group. A common cause is the application taking too long to process data, exceeding `max.poll.interval.ms`; during that window, the group rebalances and partitions may be handed to another consumer. When the commit fails, offsets are not confirmed as saved, so already-processed records can be redelivered.

Rebalancing is normal behavior when consumers join or leave a group, partitions change, or the coordinator needs to redistribute assignments. The problem to resolve is continuous rebalancing, which causes consumers to repeatedly lose partitions, spike lag, and duplicate business processing. Accurate diagnosis requires distinguishing the interval between `poll()` calls, heartbeat/session timeouts, coordinator connectivity errors, and application restarts.

## 1. Understanding CommitFailedException

Consumer groups use generation and member identities to track which member owns an assignment. Once a rebalance completes, older generations become invalid. If a consumer submits an offset commit using an expired generation or for partitions it no longer owns, the coordinator rejects the commit and the client can throw `CommitFailedException`.

Example of a processing cycle that triggers the error:

1. Consumer A polls a batch and receives records from partition `orders-2`.
2. The application processes the batch, calling databases or HTTP services, taking a long time.
3. Consumer A fails to call `poll()` within `max.poll.interval.ms`.
4. Kafka treats Consumer A as stalled, triggers a group rebalance, and assigns the partition to another consumer.
5. Consumer A finishes the old processing and calls `commitSync()`, or the container triggers a commit.
6. The coordinator rejects the commit because membership/assignment has changed.

The business side effect in step 2 may already be persisted, while the offset remains uncommitted. The new consumer can therefore re-read the record. That is why `CommitFailedException` often accompanies duplicate processing.

`CommitFailedException` does not mean the broker lost records, nor does it prove the handler failed to run. It indicates that specific commit attempt was rejected. Inspect both states separately: how far business work progressed and which offsets Kafka actually acknowledged. Design consumers for at-least-once delivery and idempotency so replays do not cause duplicate side effects.

## 2. Distinguishing consumer timers

Three settings frequently confused are `max.poll.interval.ms`, `session.timeout.ms`, and `heartbeat.interval.ms`.

| Config | Meaning | When exceeded / unresponsive |
|---|---|---|
| `max.poll.interval.ms` | Maximum time between two consecutive `poll()` calls by the application | Consumer fails to show processing progress; group can evict the consumer and rebalance |
| `session.timeout.ms` | Time the coordinator waits for valid heartbeats before considering the member disconnected | Consumer is considered dead; partitions are reassigned |
| `heartbeat.interval.ms` | Interval at which the client sends heartbeats when using client-side heartbeating | Must be small enough relative to session timeout to detect disconnects promptly |

With the classic consumer group protocol, `heartbeat.interval.ms` is commonly set to no more than roughly one-third of `session.timeout.ms`. Valid values for `session.timeout.ms` also depend on broker-configured bounds. With the newer group protocol, certain heartbeat parameters are controlled server-side; verify the exact protocol and Kafka version in use.

Modern Kafka clients run a dedicated heartbeat thread, so a slow handler does not immediately stop heartbeats. However, staying alive via heartbeats does not waive the requirement to call `poll()` on time. An application can keep sending heartbeats yet still be evicted from the group for exceeding `max.poll.interval.ms`.

**How to tell them apart:**

- If logs mention `max.poll.interval.ms`, `poll timeout`, or overly long batch processing times, measure the interval between `poll()` calls first.
- If logs show heartbeat timeouts, session expired, connection resets, or coordinator unavailable, inspect the network, JVM pauses, brokers, and heartbeat/session timeouts.
- If rebalances coincide with deployments, autoscaling, or pod restarts, inspect instance lifecycles and member identification.
- If consumers repeatedly gain and lose partitions without obvious processing errors, check whether multiple processes are unexpectedly joining/leaving or sharing a `group.id`.

## 3. Finding the root cause of continuous rebalances

### 3.1. A single poll cycle takes too long

`max.poll.interval.ms` measures the time between two `poll()` calls, not just the duration of a single handler method. Real cycle duration includes fetching, processing the entire batch, synchronous retries/backoffs, committing offsets, lock contention, GC pauses, and any other delays before the next poll.

For sequential processing, you can estimate:

\[
T_{cycle} = T_{fetch} + T_{batch} + T_{retry} + T_{commit} + T_{pause} + T_{jitter}
\]

`T_cycle` must stay below `max.poll.interval.ms` with adequate headroom. Never look only at averages; measure p95/p99 and worst-case scenarios when databases slow down or downstream services fail. Retries with long backoffs directly on the poll thread can push total duration past the limit even when individual attempts are quick.

`max.poll.records` caps the maximum records returned in one poll. If processing each record takes 1.5 seconds and a batch has 200 records, sequential processing alone takes around 300 seconds, excluding fetches, commits, and retries. With a 300-second `max.poll.interval.ms`, this config has zero safety margin.

Remediation:

- Reduce `max.poll.records` to cap the work per batch.
- Optimize database queries, HTTP calls, serialization, and CPU-heavy logic.
- Set timeouts on downstream dependencies; prevent requests from hanging indefinitely.
- Move prolonged retries to retry topics or out-of-band processing off the poll thread when ordering rules permit.
- Increase `max.poll.interval.ms` only after measuring processing duration and confirming batches genuinely require more time.

### 3.2. Lost heartbeats or coordinator

If a consumer stops sending heartbeats within `session.timeout.ms`, the coordinator evicts the member and initiates a rebalance. Potential causes include:

- Flaky network between consumer and broker, DNS errors, or route/firewall changes.
- Broker restarts, coordinator migrations, or overloaded brokers.
- Long JVM pauses due to GC, CPU starvation, or container CPU throttling.
- `session.timeout.ms` set too low for real network latency.
- Client auth, TLS, or connectivity failures to the broker/coordinator.

Correlate timestamps across consumer and broker logs. If multiple consumers in the same group lose heartbeats simultaneously, infrastructure or brokers are likely involved. If only one instance is affected, inspect that instance's JVM/container resources, network path, and specific configuration.

Never increase `session.timeout.ms` to fix `max.poll.interval.ms` errors: they are separate mechanisms. Raising session timeout delays detection of dead members and lengthens group recovery time.

### 3.3. Continuously changing group membership

Rebalances happen when instances restart, scale up/down, health checks kill containers, or multiple processes join the group. Check:

- Do replicas intentionally share the same `group.id` and identical subscriptions?
- Are deployments rolling too aggressively or is an autoscaler flapping around a threshold?
- Are Kubernetes liveness/readiness probes killing consumers mid-batch?
- Is an instance OOMKilled, crash-looping, or continuously rescheduled?
- Is a `group.id` accidentally shared across dev, staging, and production?
- Is the application repeatedly creating/destroying listener containers or calling `subscribe()` unexpectedly?

Changes to partition counts, subscriptions, or assignors also trigger rebalances. A single rebalance after a config change is normal; recurring rebalance loops must be explained via membership logs and deployment history.

### 3.4. Assignment strategy amplifying impact

Eager assignors can revoke all partitions during a rebalance. `CooperativeStickyAssignor` supports incremental partition migration, reducing revoked partitions during compatible rebalances. However, a cooperative assignor cannot fix slow consumer processing, heartbeat timeouts, or continuously restarting members.

When switching assignors, ensure all consumers in the group have compatible configs and follow the upgrade steps for your Kafka version. Do not treat changing the assignor as the primary fix before identifying why rebalances occur.

## 4. Gathering evidence before changing configurations

### 4.1. Reading consumer and listener logs

Search for these phrases in logs sharing the same `group.id` and correlate by timestamp:

| Log / symptom | What to verify |
|---|---|
| `CommitFailedException` | Commit rejected due to stale membership or assignment |
| `max.poll.interval.ms` | Gap between two polls exceeded the limit |
| `Heartbeat failed`, `session timed out`, `member ... failed` | Heartbeat or coordinator connection disrupted |
| `Revoking previously assigned partitions` | Consumer relinquishing partitions during rebalance |
| `Successfully joined group`, `Setting newly assigned partitions` | Consumer rejoined and received assignments |
| `coordinator unavailable` or connection error | Check coordinator broker, network, DNS, TLS, and auth |

In Spring Kafka, enable appropriate logging levels on listener containers and consumers during investigation. Record `group.id`, client ID, member ID, revoked/assigned partitions, listener start/end times, and per-batch processing duration. Avoid leaving `TRACE` enabled broadly for long periods if log volume is high; scope by package/client and timeframe.

### 4.2. Checking group state via CLI

Basic command:

```bash
kafka-consumer-groups.sh \
  --bootstrap-server broker-1:9092 \
  --describe \
  --group order-service
```

Output shows topic, partition, committed offset, log end offset, and lag per partition. Depending on Kafka version, you can inspect group state and member lists with `--state`, `--members`, or `--members --verbose`:

```bash
kafka-consumer-groups.sh \
  --bootstrap-server broker-1:9092 \
  --describe \
  --group order-service \
  --members --verbose
```

If your CLI version does not support an option above, run `kafka-consumer-groups.sh --help` to check available syntax. In secured environments, pass matching client properties to authenticate with the cluster.

Observe:

- Does the group cycle continuously between `Stable`, `PreparingRebalance`, and `CompletingRebalance`?
- Do member IDs or client IDs change periodically?
- Which partitions show rapidly rising lag and frequent owner changes?
- Do actual consumers outnumber partitions? Extra consumers may sit idle; by itself that does not necessarily cause continuous rebalances.
- Are committed offsets frozen while log end offsets grow?

### 4.3. Monitoring metrics

Metric names vary by Kafka client version and collection stack. Prioritize equivalent metric groups:

| Group | Metrics to monitor | Abnormal signs |
|---|---|---|
| Poll | `time-between-poll-avg`, `time-between-poll-max`, `poll-idle-ratio-avg` | Poll gap approaching configured limit |
| Heartbeat | `heartbeat-rate`, `heartbeat-response-time-max`, `last-heartbeat-seconds-ago` | Heartbeats drop, response latency climbs, or time since last heartbeat grows |
| Rebalance | `rebalance-rate-per-hour`, `rebalance-total`, `rebalance-latency-avg/max` | Sudden spike in rebalance frequency or duration |
| Commit | `commit-rate`, `commit-latency-avg/max` | Commits slow down or drop while records are still being processed |
| Throughput/lag | `records-consumed-rate`, `records-lag-max`, bytes/records consumed | Persistent lag growth, throughput below producer rate |
| Runtime | JVM GC pauses, CPU throttling, heap, thread contention | Pauses or CPU starvation coinciding with membership loss |

Not every client exposes metrics with the exact names above. Check your running Kafka client's JMX metric catalog to map actual names. Build dashboards segmented by `client.id`, `group.id`, and instance so metrics from multiple consumers are not blended together.

## 5. Remediating by root cause

### 5.1. Tuning batch size and poll interval

Example Spring Boot configuration to reduce batch size and allow sufficient poll cycle time:

```yaml
spring:
  kafka:
    consumer:
      enable-auto-commit: false
      max-poll-records: 50
      properties:
        max.poll.interval.ms: 300000
```

This is an illustrative example, not an optimal configuration for every app. Measure p95/p99 batch processing times, then select `max-poll-records` and `max.poll.interval.ms` with safety margin. If handlers perform synchronous retries, include backoff time. Raising the interval too high delays group detection of a consumer hung in processing logic.

When per-record duration varies widely, consider smaller batches or offloading slow work to bounded workers. Keep the consumer thread calling `poll()` on schedule.

### 5.2. Managing asynchronous processing properly

Offloading work to a thread pool can keep the poll loop spinning, yet introduces new pitfalls. `KafkaConsumer` is not thread-safe; never invoke `poll()`, `commitSync()`, `seek()`, or arbitrary consumer methods from worker threads. An asynchronous design must:

1. Cap in-flight tasks and apply backpressure.
2. Pause partitions when queues fill up, while continuing to poll to preserve group membership.
3. Track contiguous completed offsets per partition; commit only the highest offset where all preceding records are done.
4. When partitions are revoked, stop accepting new work and wait for or cancel running tasks per a clear policy.
5. When partitions are lost, never attempt to commit offsets for partitions no longer owned.
6. Use idempotency keys because in-flight tasks may finish after a rebalance and be re-executed by another consumer.

If per-partition ordering is required, never let workers finish records for the same partition out of order and commit an offset higher than an unfinished record. A committed offset skips all lower offsets on subsequent reads.

In Spring Kafka, prefer framework-supported listener containers, pause/resume, acknowledgements, and concurrency. If using async listeners or returning `CompletableFuture`/async types, consult the docs for your exact Spring Kafka version to see when acknowledgements and commits occur. Never spawn custom threads that commit the consumer directly.

### 5.3. Safe rebalance and commit handling in Java

With raw `KafkaConsumer`, `ConsumerRebalanceListener` provides callbacks when partitions are revoked, assigned, or lost. You can commit offsets for completed records during revocation:

```java
ConsumerRebalanceListener listener = new ConsumerRebalanceListener() {
    @Override
    public void onPartitionsRevoked(Collection<TopicPartition> partitions) {
        Map<TopicPartition, OffsetAndMetadata> completed =
            offsetsCompletedFor(partitions);
        if (!completed.isEmpty()) {
            consumer.commitSync(completed);
        }
    }

    @Override
    public void onPartitionsAssigned(Collection<TopicPartition> partitions) {
        initializePartitionState(partitions);
    }

    @Override
    public void onPartitionsLost(Collection<TopicPartition> partitions) {
        discardLocalState(partitions);
    }
};
```

This is an illustrative skeleton; `offsetsCompletedFor`, `initializePartitionState`, and `discardLocalState` represent application logic. Commit only offsets of finished records, where the committed value is the next offset to read. `onPartitionsLost` signals partitions were already lost; do not attempt commits inside this callback. With cooperative rebalancing, handle only the partitions revoked in the callback rather than assuming the entire assignment was revoked.

If committing inside the revoke callback fails, log the error and ensure business logic tolerates replays. Do not block the thread inside callbacks for long; rebalances must finish so other members can proceed. With Spring Kafka, usually let the container manage rebalance callbacks and offset commits rather than registering a raw `ConsumerRebalanceListener` on a container-managed consumer.

### 5.4. Stabilizing member identity across restarts

For applications with stable instance identities, static membership via `group.instance.id` can reduce rebalances during brief restarts. Example config for one consumer instance:

```yaml
spring:
  kafka:
    consumer:
      properties:
        group.instance.id: order-service-pod-0
```

Every consumer instance in the same group must have a unique `group.instance.id` that stays stable across restarts of that instance. Never share the same value across multiple concurrent replicas; duplicate IDs trigger fencing and membership errors. Static membership can also delay replacing a missing member depending on timeouts and version. It reduces churn from brief restarts, not slow polling or lost connections.

### 5.5. Choosing a suitable assignor

If rebalances occur due to frequent scaling or membership changes, consider cooperative sticky assignment to reduce partitions revoked per cycle. Before switching:

- Confirm your Kafka client version and assignor support the cooperative protocol.
- Ensure group members share compatible configurations during rollout.
- Evaluate ordering and partition handoff timing in the application.
- Measure rebalance duration and revoked partition counts after the change.

Assignors only govern how partitions are distributed. They do not solve member eviction caused by `max.poll.interval.ms`, session timeouts, or crash loops.

## 6. Handling CommitFailedException without corrupting data

When a commit fails, never reflexively re-invoke handlers or force-commit the same offset at all costs. First determine whether the consumer still owns the partition and whether the current generation is valid. If a rebalance changed assignments, the old commit cannot be treated as successful just because the application sent the request.

Handling principles:

- Log `group.id`, client ID, topic/partition, offset, exception, and record processing time.
- Treat unacknowledged offsets as uncommitted; records may replay.
- Allow the consumer to continue its poll/rejoin lifecycle via the client or listener container.
- Ensure handlers are idempotent using event IDs, unique constraints, outbox/inbox tables, or idempotency keys on target services.
- Commit offsets only after protected side effects are durably completed.
- Never commit an offset higher than an unfinished record in the same partition.
- Never swallow commit failures and emit fake success metrics.

In Spring Kafka, the container manages consumers and commits per `AckMode`. Many default container configurations commit by batch; actual behavior varies. Check `spring.kafka.listener.ack-mode`, `enable.auto.commit`, and how the listener acknowledges. Never enable Kafka client auto-commit alongside container-managed commits unless you thoroughly understand their interaction.

Example synchronous listener with manual acknowledgement:

```java
@KafkaListener(topics = "orders", groupId = "order-service")
public void consume(OrderCreated event, Acknowledgment acknowledgment) {
    orderHandler.applyIdempotently(event); // Complete business transaction first.
    acknowledgment.acknowledge();         // Signal container the record is processed.
}
```

This listener requires `AckMode.MANUAL` or `AckMode.MANUAL_IMMEDIATE` matching application needs. `acknowledge()` informs the container of processing completion; it does not guarantee the listener directly catches broker exceptions if a subsequent commit fails. Monitor container logs/events and commit metrics to spot real failures.

## 7. Ordered investigation runbook

When continuous rebalances begin, follow this order to avoid changing multiple settings simultaneously:

1. **Isolate the group:** identify affected `group.id`, instances, client IDs, topics, and partitions.
2. **Correlate timeline:** match rebalance logs against deployments, autoscaling, restarts, broker errors, and lag spikes.
3. **Measure poll cycle:** record time between polls and p95/p99 batch processing duration.
4. **Inspect membership:** check member IDs, generations, partition revocations/assignments, and group state via CLI.
5. **Inspect heartbeats:** correlate heartbeat/session timeouts against network, coordinator broker, and JVM pauses.
6. **Verify commit semantics:** inspect auto-commit, ack mode, committed offsets, and whether records already produced side effects.
7. **Change one factor:** reduce batch size, optimize handlers, tune timeouts, or fix deployment based on evidence.
8. **Monitor post-change:** confirm rebalance rate drops, lag stabilizes, commits succeed, and duplicate business effects do not rise.

Never increase `max.poll.interval.ms`, `session.timeout.ms`, `heartbeat.interval.ms`, and `max.poll.records` all at once without knowing the cause. Changing multiple variables together makes it nearly impossible to tell which fixed the issue and which merely delayed failure detection.

## 8. Symptom and resolution matrix

| Symptom | Likely cause | Priority action |
|---|---|---|
| `CommitFailedException` after a long batch | Exceeded `max.poll.interval.ms` | Measure poll cycle, shrink batch, optimize handler, consider justified interval bump |
| Multiple consumers hit heartbeat timeout together | Shared broker/coordinator or network | Inspect broker logs, network, DNS, TLS, and session timeout |
| One pod repeatedly leaves and rejoins group | GC, CPU throttling, OOM, crash/restart | Inspect JVM, container events, probes, and resources |
| Rebalances match rolling deployment | Member identity changes on restart | Adjust rollout; consider static membership with unique IDs |
| Rebalances finish yet many partitions move | Eager assignor or membership churn | Evaluate cooperative sticky assignor and stabilize member count |
| Commit failed yet database updated | Uncommitted offset after side effect | Add inbox/idempotency; tolerate safe replay |
| Lag grows while group is stable | Processing throughput below producer rate | Optimize processing, check partitions/concurrency, and downstream capacity |

## 9. Verification criteria for resolution

- [ ] Time between `poll()` calls stays below `max.poll.interval.ms` with measured headroom.
- [ ] No unexplained streams of heartbeat/session timeouts remain.
- [ ] Group remains stable; rebalances occur only on expected membership or subscription changes.
- [ ] Consumers never commit offsets for incomplete records.
- [ ] Replayed records after commit failures create no duplicate business side effects.
- [ ] Lag and throughput return to levels matching producer load.
- [ ] Logs and metrics clearly identify members, partitions, poll times, commits, and rebalances.

`CommitFailedException` is a signal to check membership and commit timing. When poll loops, heartbeats, assignments, and business processing are monitored separately, you can isolate the exact cause of rebalances and restore consumer groups while preserving Kafka's safe replay guarantees.

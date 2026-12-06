# Monitoring Backlog, Message Age, Throughput, and Dead-Letter Queues

Queues decouple request intake from processing time, yet create a waiting buffer that accumulates whenever producers emit faster than consumers process. An API returning HTTP 200 does not prove background work finishes on time. Backlogs can grow silently, old messages can sit idle too long, and failing messages can retry endlessly or land in dead-letter queues (DLQs) unnoticed.

This lesson belongs to the **Queues and Background Jobs** chapter of `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, the module comparing Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk. It helps learners monitor backlogs, message age, throughput, consumer lag, in-flight messages, and DLQs; build actionable dashboards and alerts; diagnose congested queues; tune consumers safely; and assess how these signals behave when deploying new versions on Kubernetes or cloud platforms.

## 1. Four core signals to monitor

When observing a queue, never look solely at queued message counts. Combine at least four signal groups:

1. **Backlog / queue depth:** how many messages remain unprocessed or unacknowledged by consumers?
2. **Message age:** how long has the oldest message waited? Is wait time breaching business SLAs/SLOs?
3. **Throughput:** at what rates are producers enqueueing messages and consumers completing them?
4. **Dead-letter queue:** how many messages were ejected from normal flow due to failures, expiration, or retry exhaustion?

Supporting signals include active consumer counts, in-flight/unacknowledged messages, per-partition consumer lag, retry rates, processing durations, payload sizes, queue storage, dependency errors, and success rates.

| Signal | Operational question | What deterioration may indicate |
| --- | --- | --- |
| Backlog | Is waiting message count rising steadily? | Under-provisioned consumers, slow dependencies, or producer spikes |
| Message age | How long has the oldest job waited? | Users receive delayed outcomes even if queue depth looks modest |
| Throughput | Are intake and completion rates balanced? | Slow consumers, rising retries, or producer load exceeding capacity |
| Consumer lag / in-flight | Are consumers keeping up and holding reasonable work? | Skewed partitions, hung workers, slow acks, or misconfigured concurrency |
| DLQ | Are messages diverted to the error path? | Bad payloads, code regressions, schema mismatches, or dependency failures |

There is no universal "good" backlog number across all systems. Email queues may tolerate minutes of delay; payment or entitlement queues may demand seconds. Set thresholds from business commitments and job completion deadlines.

## 2. Backlog and queue depth

**Backlog** is accepted work that has not yet completed. Brokers count backlogs differently: some count ready messages, others count uncommitted offsets, while cloud queues separate visible, in-flight, and delayed messages.

To understand trends, compare arrival rates against completion rates:

\[
\Delta Q \approx (\lambda_{in} - \lambda_{done})\,\Delta t
\]

Where:

- \(Q\): backlog per the queue's definition.
- \(\lambda_{in}\): message enqueue/publish rate.
- \(\lambda_{done}\): message processing and completion-acknowledgement rate.
- \(\Delta t\): observation interval.

If arrival exceeds completion long enough, backlog grows. If consumers finish faster than arrival, backlog shrinks. A brief burst is not necessarily an incident if the system has headroom and drains before business deadlines.

For example, producers emit 120 messages/second while consumers finish 100 messages/second. Backlog grows by ~20 messages/second; after 10 minutes, it grows by ~12,000 messages assuming steady rates and no other factors. If consumers later process 150 messages/second while producers drop to 100 messages/second, backlog shrinks by ~50 messages/second.

### Do not confuse queue depth with unstarted work

Some brokers separate messages into multiple states:

- **Ready/visible:** messages waiting for a consumer to fetch them.
- **In-flight/unacknowledged/invisible:** received by consumers but not yet acknowledged; may be actively running or hung.
- **Delayed/scheduled:** messages not yet eligible for delivery.
- **Completed/acknowledged/committed:** messages acknowledged or whose offsets committed per broker semantics.
- **Dead-lettered:** messages moved to an error queue.

If a dashboard only plots Ready counts, metrics drop as soon as consumers fetch messages, even when zero work has finished. Monitor in-flight counts, processing durations, and ack/commit rates alongside Ready depth.

## 3. Message age and wait times

**Message age** generally measures elapsed time from message creation/enqueue to the present or when processing starts. For multi-state queues, specify whether you measure waiting message age, in-flight age, or end-to-end latency.

Often the most useful backlog alert signal is **age of the oldest unprocessed message**, showing how long work has been stranded. However, a single old message might be a poison pill or intentionally delayed; inspect age distributions and message types too.

Distinguish these measurements:

| Metric | Definition | Meaning |
| --- | --- | --- |
| Oldest message age | Age of the oldest waiting message | Detects stuck work or sustained slowdown |
| Queue wait time | Time from enqueue until consumer starts processing | Measures queueing delay before worker pickup |
| Processing duration | Time from processing start until completion/ack | Measures worker and dependency speed |
| End-to-end completion time | From business job creation to final result completion | Measures real user experience and business SLA |
| Age percentiles | p50/p95/p99 of message age over an appropriate set | Shows distribution rather than a single outlier |

For example, queue depth may be just 30 messages while oldest age hits 25 minutes; against a 2-minute SLA, that is an incident. Conversely, 50,000 backlogged messages during a scheduled batch import may be normal if the deadline is 2 hours and current throughput clears it on time.

### Timestamps must be trustworthy

Accurate age measurement requires creation timestamps or broker enqueue timestamps. When using producer timestamps, verify clock skew across hosts and timezones. In Kafka, record timestamps reflect creation or log-append time depending on configuration. For retried/requeued messages, distinguish original creation time from the most recent delivery attempt.

Never overwrite original creation timestamps on retries if total message age matters. Store `created_at`, `first_enqueued_at`, `last_attempt_at`, and `attempt_count` separately in appropriate metadata.

## 4. Throughput: arrival and completion rates

Throughput measures message count or data volume processed per unit time. Measure both messages/second and bytes/second when payload sizes vary significantly.

Key rates:

- **Publish/enqueue rate:** new messages entering the queue per second.
- **Delivery/receive rate:** messages pushed by broker to consumers per second.
- **Completion/ack/commit rate:** messages finished and confirmed per second.
- **Retry rate:** messages redelivered or retried per second.
- **Dead-letter rate:** messages moved to DLQ per second.
- **Redelivery rate:** previously delivered messages delivered again.

Delivery rate does not equal completion rate. A consumer can pull 1,000 messages/second yet finish only 700 messages/second; the rest sit in flight or retry. Looking solely at receive rates can make throughput appear healthy while real backlogs never drain.

### Computing throughput over measurement windows

With monotonic counters, compute rates from counter deltas over intervals, handling counter resets on process restarts. Conceptually:

\[
\text{Completion rate} = \frac{\text{Completed messages in window}}{\text{Window duration (seconds)}}
\]

If 18,000 messages are acked over 5 minutes, average completion rate is 60 messages/second. Distinguish averages from peak rates and choose windows short enough to expose fluctuations.

### Little's Law and the backlog–wait-time relationship

In a steady-state system under proper measurement conditions, Little's Law states:

\[
L = \lambda W
\]

Where \(L\) is average items in the system, \(\lambda\) is average throughput, and \(W\) is average time an item spends in the system. For example, a steady system processing 50 messages/second with 500 messages waiting/in-flight averages ~10 seconds per message in the system.

This describes steady-state averages, not exact predictions during bursts, unstable queues, or widely varying message costs. Never use it to replace oldest message age or latency percentiles.

## 5. Consumer lag and in-flight messages

Consumer lag is the gap between data produced/written to a broker and positions processed/committed by consumers. This concept is central to Kafka and offset-based logs/streams.

In Kafka, lag is typically counted as records between the log end offset and a consumer group's committed offset per partition. Rising lag stems from producers outpacing consumers, halted consumers, prolonged rebalances, or skewed partitions. Record-count lag does not directly show wait time; add record timestamp age to gauge time delay.

In RabbitMQ or competing-consumer queues, track `messages_ready`, `messages_unacknowledged`, consumer counts, publish/deliver/ack rates, and redeliveries. Do not label all unacknowledged messages as waiting backlog: some are actively running while others may be stuck on hung workers.

In Amazon SQS, common metrics separate visible, not-visible, and delayed messages; `ApproximateAgeOfOldestMessage` estimates the oldest waiting message's age. Because it is approximate with specific semantics, read it alongside counts and DLQ metrics.

| Broker/queue type | Signals to watch | Interpretation notes |
| --- | --- | --- |
| RabbitMQ | `messages_ready`, `messages_unacknowledged`, consumer count, publish/deliver/ack rates, redelivery | Ready excludes delivered-but-unacked messages; unacked may reflect slow work or dead workers |
| Kafka | Per-partition consumer group lag, committed offset, log end offset, records consumed rate, record timestamp age | Lag counts records/offsets; total lag can mask per-partition skew |
| Amazon SQS | `ApproximateNumberOfMessagesVisible`, `ApproximateNumberOfMessagesNotVisible`, `ApproximateNumberOfMessagesDelayed`, `ApproximateAgeOfOldestMessage` | Approximate metrics; visibility timeouts and redrive policies affect counts |
| Azure Service Bus | Active, scheduled, dead-letter, transfer dead-letter, and message age/active metrics per tier | Separate queue/subscription DLQs and transfer DLQs; metric availability varies by tier |
| Google Cloud Pub/Sub | Undelivered message backlog, oldest unacked message age, ack/dead-letter metrics per subscription | Track per subscription; ack deadlines and retry policies shape redelivery |

Never compare identically named metrics across different brokers without verifying semantics. Dashboards should annotate source metrics and message states.

## 6. What is a dead-letter queue (DLQ)?

A **dead-letter queue (DLQ)** receives messages that cannot continue normal processing after meeting configured conditions. Depending on the broker, messages dead-letter upon consumer reject/nack without requeue, exceeding max delivery counts, TTL expiration, queue overflow, or subscription redrive policies.

DLQs isolate failing messages so they do not block main queues and allow investigation. A DLQ neither fixes bugs itself nor serves as permanent storage to ignore failures.

Common triggers:

- Invalid payload schemas or missing required fields.
- Messages containing enum values or formats unsupported by current consumers.
- Non-retryable business failures, e.g., nonexistent reference IDs.
- Repeated dependency failures exhausting retry limits.
- Messages exceeding TTL or processing deadlines.
- Consumers flagging poison messages that trigger crashes or infinite retry loops.
- Broker overflow or routing policies redirecting messages to the DLQ.

### Retries vs. dead-lettering

Retries suit transient issues like timeouts, rate limits, or unavailable dependencies. Dead-lettering suits messages exceeding retry budgets or requiring human/system intervention before reprocessing.

Never retry immediately in infinite loops. Retries without backoff create hot loops, hammer dependencies, and congest queues further. Use exponential backoff, jitter, retry caps, and transient/permanent classification.

## 7. Tracking DLQs and investigation metadata

A minimal DLQ dashboard should show:

- Total messages in the DLQ and growth/drain trends.
- Rate of newly dead-lettered messages.
- Age of the oldest message in the DLQ.
- Breakdown by reason/error code, source queue, consumer version, and message type.
- Attempt counts prior to dead-lettering.
- First failure timestamp and dead-letter timestamp.
- Counts under investigation, replayed, intentionally discarded, or resolved.

Retain enough metadata to diagnose failures without exposing sensitive data:

| Field | Purpose |
| --- | --- |
| `message_id` / event ID | Unique identification and deduplication support |
| `correlation_id` / trace ID | Links back to originating request or workflow |
| `created_at` / enqueue time | Measures age and establishes origin timestamp |
| `source_queue` / topic / subscription | Identifies original stream |
| `attempt_count` | Tracks deliveries/processing attempts |
| `first_failure_at`, `last_attempt_at` | Separates initial failure from latest retry |
| `error_code` / reason | Actionable error categorization |
| `producer_version`, `consumer_version` | Spots release-correlated schema/code regressions |
| `schema_version` | Identifies event/payload format |
| `tenant_key` or pseudonymized entity key | Groups impacted cohorts without exposing raw PII |

Never put full payloads, tokens, emails, phone numbers, or payment data into metric labels or public logs. When storing payloads for replay, apply strict access controls, encryption, retention policies, and auditing.

## 8. Diagnosing rising backlogs

Rising backlogs do not share a single root cause. Read signals in relation to one another to pinpoint bottlenecks.

| Observation | Possible cause | Investigation focus |
| --- | --- | --- |
| Publish rate spikes, completion steady | Producer burst or new campaign/batch | Check emitters, batch schedules, and queue burst headroom |
| Publish steady, completion drops | Consumer errors, slowdown, or degraded dependency | Check processing duration, errors, CPU/RAM, DB latency, and thread/connection pools |
| Ready rises, unacked low, consumers drop | Consumers stopped or disconnected | Check Deployment/Job, autoscalers, subscriptions, auth, and networking |
| Ready drops while unacked spikes | Workers pull messages but stall/hang | Check prefetch, concurrency, timeouts, acks, and dependencies |
| High delivery rate, low ack/commit | Retries/redeliveries or incomplete processing | Check error rates, ack timeouts, poison messages, and idempotency |
| Kafka lag rises on one partition | Partition key skew or single faulty consumer | Inspect per-partition lag, key distribution, and rebalances |
| Oldest age climbs despite small depth | Stuck message, blocked partition, or starved low-priority queue | Inspect oldest messages, consumer ownership, and scheduling |
| DLQ climbs under one error code | Regression or schema incompatibility | Group by consumer release, payload schema, and source |
| DLQ spikes post-deploy | New consumer bug or contract shift | Compare releases, halt/roll back consumer per plan, preserve messages |
| Queue storage grows faster than message count | Large payloads or message size growth | Inspect byte rates, compression, payload changes, and retention |

### Investigation sequence

1. Identify affected queues/topics/subscriptions and onset time.
2. Compare enqueue rates against completion/ack/commit rates.
3. Inspect oldest age, wait time percentiles, and per-partition/queue lag.
4. Check consumer counts, in-flight/unacked counts, restarts, CPU/RAM, and processing duration.
5. Inspect downstream errors: databases, APIs, rate limits, DNS, and networks.
6. Group retries/redeliveries and DLQs by error code, schema version, and consumer release.
7. Correlate with deployments, config changes, migrations, or traffic campaigns.
8. Apply load-shedding/recovery actions, then confirm backlog and age trend down.

Never blindly scale up consumers when backlogs rise before locating the bottleneck. If the database is saturated, adding workers increases connections and lock contention, lowering real throughput even further.

## 9. Capacity and estimating backlog drain time

To check whether a backlog clears before its deadline, estimate net drain speed:

\[
\text{Drain rate} = \text{Completion rate} - \text{Arrival rate}
\]

If current backlog is \(Q\) and drain rate is positive, approximate drain duration is:

\[
T_{drain} \approx \frac{Q}{\text{Drain rate}}
\]

Example: a queue holds 36,000 messages, consumers complete 180 messages/second, and producers emit 60 messages/second. Net drain rate is 120 messages/second; drain time is roughly 300 seconds (5 minutes), assuming steady throughput and uniform message cost.

If completion rate is less than or equal to arrival rate, the backlog cannot shrink under current conditions. You must add capacity, throttle producers, resolve dependency bottlenecks, or change load partitioning.

### Estimating consumer count

Rough estimate:

\[
N \approx \frac{\lambda_{target}}{\mu_{worker}}
\]

Where \(\lambda_{target}\) is target throughput and \(\mu_{worker}\) is sustained throughput per worker. For example, targeting 240 messages/second when one worker handles 30 messages/second within resource limits suggests starting at 8 workers. In practice, add headroom and re-measure under scale, because contention, shared dependencies, partition counts, and message sizes reduce per-worker throughput.

This is only a starting point for load testing, not an exact capacity formula. When message costs vary widely, measure by work type or weighted workload rather than raw counts.

## 10. Tuning consumers safely

Common backlog mitigation levers:

- Increase replicas/concurrency when workers are the bottleneck and dependencies have headroom.
- Increase prefetch/batch sizes when delivery overhead dominates, while bounding in-flight counts and memory.
- Reduce concurrency if databases, downstream APIs, or brokers are overloaded.
- Optimize queries, connection pools, serialization, and per-message execution time.
- Use backoff and jitter to avoid retry storms.
- Rate-limit producers or enforce admission control when queues exceed thresholds.
- Separate queues by workload type or priority so critical tasks aren't blocked behind slow batches.
- Increase partitions or adjust Kafka key strategies when partition skew occurs; plan topology and consumer group migrations carefully.

### Backpressure

Backpressure propagates load signals back to producers or upstream callers as consumers/queues near limits. For example, APIs can shed load by returning `429`/`503` with retry hints or slowing publishing. Batch producers can pause, reduce concurrency, or throttle rates.

If producers consistently outpace consumers, simply raising queue retention delays failure rather than fixing root causes. Queues have capacity, retention, and cost bounds; growing backlogs fill disks, raise latency, and expire messages.

## 11. Autoscaling consumers on backlog and age

Consumer autoscaling can trigger on queue depth, consumer lag, oldest age, or custom metrics. CPU-only scaling often fails for I/O-bound workers: CPU stays low while backlogs explode.

Policies should consider:

- Backlog per consumer or lag per partition.
- Oldest message age relative to business deadlines.
- Arrival/completion rates and drain rates.
- Consumer processing duration and error rates.
- Downstream database/API/broker capacity.
- Concurrency/partition caps and scale-up warmup time.
- Scale-down stabilization to prevent replica flapping.

Example KEDA `ScaledObject` illustrating scaling a Deployment by queue length:

```yaml
apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata:
  name: invoice-worker-scaler
  namespace: billing
spec:
  scaleTargetRef:
    name: invoice-worker
  minReplicaCount: 2
  maxReplicaCount: 20
  pollingInterval: 15
  cooldownPeriod: 120
  triggers:
    - type: rabbitmq
      metadata:
        protocol: amqp
        queueName: invoice-jobs
        mode: QueueLength
        value: "100"
      authenticationRef:
        name: rabbitmq-trigger-auth
```

This illustrates KEDA's RabbitMQ scaler; verify KEDA version, trigger schema, vhosts, TLS, authentication, and secret delivery per environment. `value: "100"` sets the target queue length per replica under scaler semantics, not a universal alert threshold. `maxReplicaCount` must respect downstream capacity; scaling to 20 workers can overwhelm databases if each worker opens many connections.

### Limits of single-metric autoscaling

Scaling solely on depth can spin up replicas for delayed or unprocessable messages. Scaling solely on age lets a single poison message pin oldest age high and force wasteful max scale-out. Combine depth, age, throughput, consumer health, and DLQ signals.

With Kafka, active parallel consumers in a group are bounded by assigned partitions. Scaling replicas beyond partition counts cannot raise throughput; it merely leaves idle consumers and triggers extra rebalances. On other queues, concurrency remains bounded by brokers, prefetch, and dependencies.

## 12. Dead-letter policies and controlled retries

DLQs require explicit policies. Before dead-lettering a message, record why and how many attempts occurred. Typical policy:

1. Classify errors: transient, throttling, dependency unavailable, invalid payload, or business rejection.
2. Retry transient failures with exponential backoff and jitter.
3. Cap attempt counts or total retry duration.
4. Beyond thresholds, dead-letter messages alongside error metadata.
5. Alert on DLQ rate, depth, and oldest age.
6. Investigate root cause and fix code/data/config before replaying.

Illustrative backoff formula:

\[
delay_n = \min(delay_{max}, delay_{base} \times 2^n) + jitter
\]

Capping retries and adding jitter avoids synchronized worker bursts against dependencies. Some brokers implement delays via retry queues/TTLs, scheduled messages, or visibility timeouts; semantics differ and must avoid cyclic dead-letter loops.

### Not every error should be retried

| Error type | Recommended action |
| --- | --- |
| Timeouts, network resets, dependency 5xx | Retry with backoff, max attempts, and total timeout |
| HTTP 429 / throttling | Honor `Retry-After` if provided, lower concurrency |
| Database deadlocks/transient conflicts | Bounded transaction retries with idempotency |
| Invalid schema/payload | Dead-letter or quarantine for inspection; no infinite retries |
| Permanent business-rule rejection | Persist business outcome; DLQ only if manual review needed |
| Invalid credentials/permissions | Pause or alert; continuous retries rarely help |
| Release-induced code regression | Halt rollout/new consumer, preserve messages, ensure compatibility before replay |

## 13. Handling and replaying DLQ messages

Replaying returns dead-lettered messages to processing once root causes are fixed. Replaying is not blindly copying the entire DLQ back to the main queue.

Before replaying:

- Confirm root cause and verify code/config/schemas are fixed.
- Check whether messages remain valid per business rules and expiration windows.
- Confirm current consumers understand message schema versions.
- Check whether messages executed partial side effects in prior attempts.
- Guarantee idempotency/deduplication so replays never duplicate side effects.
- Start with small batches, rate-limit replays, and watch throughput/new DLQ rates.
- Retain original copies or audit trails for traceability.

Never replay huge DLQs all at once. Bulk replays create traffic bursts, starve live traffic, and overload dependencies. Test a small batch, verify outcomes, and ramp gradually.

### Avoiding DLQ loops

If messages return from the DLQ to the main queue before the underlying bug is fixed, they loop right back into the DLQ. Attach replay counts, replay sources, and timestamps; cap replay counts and route persistently failing messages to manual handling.

Never delete DLQ messages until business outcomes are verified or retention/deletion policies authorize disposal. For messages containing PII, enforce appropriate retention and deletion rules.

## 14. Actionable dashboards and alerts

Dashboards should quickly answer: which queue is backing up, how long the oldest job has waited, whether consumers are keeping up, and whether errors are climbing.

### Per-queue dashboard

| Panel | Metric/visualization | How to interpret |
| --- | --- | --- |
| Backlog | Ready/visible/lag and in-flight over time | Separate waiting work from delivered work |
| Oldest age | Oldest message age and p95 wait time | Compare against deadlines/SLOs |
| Rates | Publish, delivery, ack/commit, retry, and DLQ rates | Spot arrival/completion imbalances |
| Consumer health | Active consumers, replicas, restarts, processing duration | Detect missing or hung workers |
| Partition/tenant skew | Lag or depth per partition/tenant cohort | Spot isolated bottlenecks |
| DLQ | Depth, oldest age, inflow rate, and reasons | Detect poison messages/regressions |
| Dependencies | DB latency, connection pools, API errors, throttling | Locate off-broker bottlenecks |
| Capacity | Queue bytes, disk, broker utilization, retention | Spot impending storage exhaustion |

### Designing alerts

Tie alerts to impact and trends rather than arbitrary static counts:

- Oldest message age exceeds business deadlines persistently.
- Backlog grows continuously while completion rate trails arrival rate.
- Estimated drain time exceeds deadlines or processing windows.
- DLQ inflow spikes abnormally or any message enters a critical queue's DLQ.
- Consumer count drops to 0 while messages wait in queue.
- Kafka lag grows persistently on critical partitions or consumer groups stall.
- In-flight/unacked counts climb steadily while ack rates fall.
- Queue storage/broker disk approaches capacity limits.
- Retry/redelivery rates jump right after a release.

Base thresholds on queue SLOs and baselines. Use warnings when age rises ahead of deadlines, and critical alerts when vital jobs risk SLA breach or consumption halts completely. Critical payment or data queues may alert even on a single DLQ message.

Never create alerts like "queue depth > 10,000" without clear next actions. Every alert needs an owner, runbook, severity, and queue/consumer/release context.

## 15. Release-tagged metrics to catch regressions during worker deployments

In deployment strategies, queue metrics form part of release health. A buggy consumer can leave HTTP health green while throughput collapses, retries surge, or messages flood the DLQ.

When rolling out workers via Rolling Update, Blue-Green, or Canary, tag logs and metrics with `consumer_version`/`release_id`. Compare pre- vs. post-deploy:

- Completion rate per replica and total consumer group.
- Processing duration p50/p95/p99.
- Retry, redelivery, nack/reject, and DLQ rates.
- Error codes broken down by consumer version and schema version.
- Queue age and lag before, during, and after rollout.
- Dependency load: databases, downstream APIs, connection pools, and brokers.
- In-flight message counts during Pod terminations.

### Rolling Update for workers

Old and new workers consume concurrently during rollouts. Both must understand message schemas across the compatibility window. On Pod stop, enforce graceful shutdown: stop pulling new messages, finish or safely nack/requeue active work per broker semantics, then exit. Avoid shrinking replicas too rapidly when long jobs exist.

### Canary consumers

Run a small pool of new consumers or route a subset of message types to candidates. Monitor throughput, age, and DLQ by version. Ensure stable consumers do not starve on messages candidates ignore, and candidates do not duplicate side effects.

### Consumer rollback

If new workers fail, stop intake on candidates and shift workloads back to the stable version. However, messages candidates already acked/committed or executed side effects on will not automatically re-run. Before rolling back, audit in-flight work, committed offsets, idempotency, and partially executed messages.

## 16. Querying and observing on Kubernetes

Kubernetes does not natively expose every broker's backlog; you need exporters, integrations, or app-emitted metrics. These commands inspect consumer workloads and logs, but must be paired with broker dashboards:

```bash
kubectl get deployment invoice-worker -n billing
kubectl get pods -n billing -l app=invoice-worker -o wide
kubectl describe deployment invoice-worker -n billing
kubectl logs deployment/invoice-worker -n billing --since=15m
kubectl get events -n billing --sort-by=.lastTimestamp
```

Inspect HPA/KEDA if configured:

```bash
kubectl get hpa -n billing
kubectl get scaledobject -n billing
kubectl describe scaledobject invoice-worker-scaler -n billing
```

Correlate backlog spikes against Pod restarts, rollouts, OOMKills, autoscaling events, and dependency errors. A Deployment having full replicas does not prove consumers are pulling messages; verify broker subscriptions, consumer groups, queue bindings, permissions, and progress.

### Emitting application metrics

Consumer applications should emit metrics with stable names and labels, e.g.:

- `worker_messages_completed_total{queue,consumer_version}` — counter of completed messages.
- `worker_messages_failed_total{queue,error_class,consumer_version}` — counter of errors by class.
- `worker_processing_duration_seconds{queue,consumer_version}` — histogram of processing times.
- `worker_inflight_messages{queue,consumer_version}` — gauge of currently active messages.
- `worker_retries_total{queue,consumer_version}` — counter of retry attempts.

These are suggested metric names, not defaults built into Kubernetes or brokers. Never place `message_id`, user IDs, or order IDs into metric labels, as cardinality explodes unboundedly. Use controlled logs/traces to follow individual messages.

## 17. Conceptual PromQL query examples

Broker and exporter metric names vary by version and installation. The expressions below illustrate calculating rates/ratios from counters/gauges your environment exposes; substitute your actual metric names.

Completion rate:

```promql
sum by (queue) (
  rate(worker_messages_completed_total[5m])
)
```

Retry rate by queue and consumer version:

```promql
sum by (queue, consumer_version) (
  rate(worker_retries_total[5m])
)
```

Error ratio over total processed messages, guarding against division by zero:

```promql
sum by (queue, consumer_version) (
  rate(worker_messages_failed_total[5m])
)
/
clamp_min(
  sum by (queue, consumer_version) (
    rate(worker_messages_completed_total[5m])
    + rate(worker_messages_failed_total[5m])
  ),
  0.001
)
```

In-flight message count:

```promql
sum by (queue) (worker_inflight_messages)
```

Never copy these suggested names directly into production alerts assuming they already exist. Verify exporters, metric types, labels, and semantics first. For counters, apply `rate()`/`increase()` to handle resets; for gauges like queue depth, never wrap current values in `rate()`.

## 18. Practice: investigating rising backlogs and DLQs after deploying a new worker

**Context:** `invoice-worker:v1` processes messages from queue `invoice-jobs`. The team rolls out `v2` via Rolling Update to add new tax logic. Post-rollout, the API serves requests normally, yet oldest message age rises, completion rate drops, and the DLQ begins receiving messages with `tax_region` parse errors.

### Part A — Read the signals

1. Record backlog/ready, in-flight/unacked, or consumer lag per broker.
2. Measure oldest message age and queue wait time against invoice SLAs.
3. Compare publish, delivery, completion/ack, and retry rates pre/post deploy.
4. Check consumer counts, replicas, restarts, processing duration, and dependency latency.
5. Group DLQ entries by error code, schema version, and consumer release.

### Part B — Identify root cause

1. Check which schema version messages containing `tax_region` use.
2. Verify whether `v2` expects a new parser field producers or legacy messages do not yet send.
3. Check whether `v1` and `v2` consumers concurrently read messages during rollout.
4. Check whether parse errors loop continuously or dead-letter after thresholds.
5. Determine whether dependencies are overloaded or throughput dropped mainly from code regressions.

### Part C — Mitigate and remediate

1. Pause rollout or stop scaling candidates if errors correlate with `v2`.
2. Preserve DLQ messages and metadata; never purge or bulk-replay.
3. If schemas allow, revert consumers to a compatible version or ship a patch falling back when `tax_region` is absent.
4. Audit in-flight messages, acks/commits, and side effects before terminating candidate Pods.
5. Post-fix, replay a small DLQ batch with rate limits while watching idempotency.

### Part D — Verify recovery

1. Confirm completion rate exceeds arrival rate enough to shrink backlogs.
2. Confirm oldest age falls back within SLO.
3. Confirm retries/redeliveries and DLQ inflow return to baseline.
4. Reconcile processed invoice counts to catch missing or duplicate transactions.
5. Document release version, failure timestamp, root cause, and remediation actions.

### Record sheet

| Item | Evidence to retain |
| --- | --- |
| Queue identity | Broker, queue/topic/subscription, consumer group, and owner |
| Backlog | Ready/visible/lag, in-flight, and trend over time |
| Age | Oldest age, wait time p95/p99, and SLA |
| Throughput | Publish, delivery, completion/ack, retry, and DLQ rates |
| Consumer | Replicas, active consumers, processing duration, restarts, and release |
| DLQ | Depth, oldest age, reason/error code, schema version, and attempt count |
| Root cause | Producer/schema, consumer regression, dependency, or partition skew |
| Recovery | Pause/rollback/fix, replay batches, rate limits, and idempotency |
| Verification | Backlog drain, age, DLQ trend, SLO, and business reconciliation |

## 19. Lab completion criteria

Learners complete the lesson when they can:

1. Distinguish backlog, ready/visible, in-flight/unacknowledged, delayed, and consumer lag.
2. Measure and interpret oldest message age, queue wait time, processing duration, and end-to-end completion time.
3. Compare publish, delivery, completion/ack, retry, redelivery, and dead-letter throughput.
4. Explain backlog growth via the relationship between arrival rate and completion rate.
5. Differentiate queue metric semantics across RabbitMQ, Kafka, SQS, and cloud brokers.
6. Identify poison messages, retry loops, and causes of DLQ spikes.
7. Design SLO-driven dashboards and alerts using age, backlog trends, throughput, and DLQs.
8. Tune consumers and autoscaling while respecting dependency capacities and partition limits.
9. Replay DLQs in controlled batches ensuring idempotency and reconciliation.
10. Evaluate release-tagged queue health during Rolling Updates, Canaries, and worker rollbacks.

Backlog reveals how much work remains, message age reveals how long work has waited, throughput reveals how fast the system processes, and DLQs reveal work ejected from normal flow under policy. Tracking all four together helps operations detect bottlenecks early, pinpoint root causes, and scale or recover consumers without amplifying load or duplicating work.

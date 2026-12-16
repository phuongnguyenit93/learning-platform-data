# Consumer Lag, Backlog, and Post-Recovery Consumption Rate

## Learning Objectives

After completing this lesson, learners will be able to:

- Distinguish consumer lag, backlog, message age, and end-to-end processing time.
- Measure message arrival rate, consumer completion rate, and post-incident backlog drain rate.
- Estimate backlog drain time while new traffic continues arriving.
- Identify limits where adding consumers does not proportionally increase throughput.
- Design recovery scenarios following consumer outages, broker failovers, rebalances, or overloads.
- Verify retries, dead-letter queues, ordering, idempotency, and message completeness after replay.
- Define recovery criteria based on business latency, watermarks, and SLIs/SLOs rather than looking solely at queue depth.

## 1. Why Measure Lag and Backlog After Recovery

In event-processing systems, producers may continue writing messages while consumers are stopped, slow, or disconnected. Once consumers return, the system must process accumulated work while simultaneously ingesting new messages. A running consumer process or a healthy broker status does not mean the business flow has recovered.

If consumers process slower than the message arrival rate, the backlog continues growing. If consumers process faster than the arrival rate, the backlog shrinks, yet drain time depends on the gap between the two rates. While the backlog remains large, users may see stale states, delayed reports, late notifications, or incomplete transactions. A queue's depth might be dropping while a critical message remains stuck at the tail for too long.

Therefore, reliability testing must answer:

1. Where does consumer lag/backlog start, and how fast does it grow?
2. After recovery, do consumers achieve higher throughput than the arrival rate?
3. How long until backlog and message age return to normal bounds?
4. Does adding consumers improve consumption rate, or is it constrained by partitions, databases, or dependencies?
5. Does replay cause lost, duplicate, or out-of-order business actions?
6. Does the system continue meeting SLIs/SLOs while draining the backlog?

Measure both technical progress and business outcomes. Zero consumer lag does not prove all side effects completed; low queue depth does not prove old messages were not stuck or routed to dead-letter queues.

## 2. Distinguishing Measurable Concepts

Queue and streaming platforms use slightly different terminology. Document exact metric definitions according to the platform in use.

| Concept | Meaning | Interpretation |
| --- | --- | --- |
| Queue depth / backlog | Number of pending or incomplete messages per queue semantics | Indicates accumulated workload volume, yet does not directly show how long the oldest message waited. |
| Consumer lag | Distance between created/written message position and consumer processed/committed position | Often measured in offsets/sequences; calculation depends on broker and consumer group. |
| Message age | Age of unprocessed messages, typically from enqueue/publish to present | Reveals delay of the oldest pending work or age distribution. |
| Processing latency | Time from consumer receiving a message to finishing processing | Separates slow per-message processing from wait time before pickup. |
| End-to-end lag | Time from event creation until business outcome is observable | Reflects downstream experience and may span multiple queues/services. |
| In-flight | Messages delivered to consumers yet awaiting acknowledgment/commit | May not appear in visible queue depth, yet still represent unfinished work. |
| Retry backlog | Messages waiting for retry after error or backoff | Can increase total pending work even as the primary queue shrinks. |
| Dead-letter queue (DLQ) | Messages moved to isolation after exhausting retries or per policy | Must not be counted as successfully processed; requires triage and a replay/investigation process. |

For offset-based brokers, lag is typically calculated as log end offset minus committed offset per partition. This is a positional distance, not necessarily the exact count of unprocessed messages when compacted records, transactions, or special semantics are present. For competing-consumer queues, depth may exclude invisible/in-flight messages. Understand broker metrics before drawing conclusions.

### 2.1 Lag Is Not Equal to Backlog Count

A consumer group may show large offset lag with low arrival rate, or small lag count with very high oldest message age because one partition is stalled. A deep queue of fresh, fast-processing messages may have less impact than a small queue containing a single payment message stalled for hours.

Track simultaneously:

- Pending messages/offsets.
- Oldest message age and age percentiles if available.
- Arrival and completion rates.
- In-flight, retry, and DLQ counts.
- End-to-end business latency.

## 3. Arrival Rate and Consumption Rate Model

Let:

- \(\lambda\): message arrival rate, in messages/second.
- \(\mu\): message completion rate, in messages/second.
- \(B(t)\): backlog at time \(t\).

Over a short interval with roughly steady rates:

\[
\frac{dB}{dt} \approx \lambda - \mu
\]

If \(\lambda > \mu\), the backlog grows. If \(\lambda < \mu\), the backlog can shrink. If the two rates are nearly equal, the system has little spare capacity to clear old backlogs or new bursts.

Once consumers recover with throughput \(\mu\) exceeding arrival rate \(\lambda\), the net drain rate is:

\[
r_{drain} = \mu - \lambda
\]

Given initial backlog \(B_0\), assuming steady rates and no new retry/partition bottlenecks, approximate drain time is:

\[
T_{drain} \approx \frac{B_0}{\mu - \lambda}
\]

The critical condition is \(\mu > \lambda\). If consumers only match the incoming rate, the existing backlog never decreases. If \(\mu < \lambda\), the backlog keeps growing even though consumers are running.

### 3.1 Drain Time Calculation Example

Suppose after an outage:

- Initial backlog: 720,000 messages.
- New arrival rate: 400 messages/second.
- Consumer cluster completion rate: 1,000 messages/second.

Net drain rate:

\[
1,000 - 400 = 600\text{ messages/second}
\]

Theoretical drain time:

\[
720,000 / 600 = 1,200\text{ seconds} = 20\text{ minutes}
\]

Dividing backlog solely by consumer throughput (720,000 / 1,000 = 12 minutes) ignores the 400 messages/second still arriving. The 12-minute estimate would be overly optimistic.

The 20-minute figure is only an estimate. Actual throughput can vary due to payload size, key distribution, batch size, dependency latency, rebalances, retries, and partition limits. Measure actual drain rate during tests and compare against the model.

### 3.2 Time-Varying Load

In practice, arrival and completion rates fluctuate. Backlog at the end of an interval can be approximated as:

\[
B(t_1) \approx B(t_0) + \int_{t_0}^{t_1}(\lambda(t)-\mu(t))dt
\]

When multiple message types exist, calculate separately per queue, topic, partition, or class of service. One message class may drain quickly while another stalls due to poison messages or separate dependencies.

## 4. Consumer Throughput and Capacity Limits

Adding consumers does not always scale throughput linearly. Consumption capacity is constrained by multiple limits simultaneously:

- Number of partitions or shards available for parallel processing.
- Consumer concurrency and worker thread counts.
- Per-message processing duration and payload size.
- Database connection pools, lock contention, and query latency.
- Dependency rate limits, API quotas, and timeouts.
- Network throughput, broker fetch size, and batch configuration.
- CPU, memory, garbage collection, and disk I/O.
- Per-key or per-partition ordering requirements.

If a topic has only 8 partitions, scaling a consumer group to 32 instances cannot create 24 extra useful processing lanes for that topic. If every message requires a slow database transaction, adding consumers can increase database contention and lower aggregate throughput.

### 4.1 Estimating Throughput from Service Time

If a worker averages \(s\) seconds per message, the theoretical throughput of a single sequential worker is roughly:

\[
\mu_{worker} \approx \frac{1}{s}
\]

With \(c\) independent workers:

\[
\mu_{cluster} \lesssim c \times \mu_{worker}
\]

This is an approximate upper bound when workers do not contend for resources and have enough partitions. With a 50 ms service time, one sequential worker reaches roughly 20 messages/second theoretically. Ten workers can reach at most around 200 messages/second under ideal conditions. Actual numbers must be measured because workers typically share databases, networks, and brokers.

### 4.2 Batch Size and Efficiency

Larger batches reduce fetch/commit overhead and boost throughput, yet bring trade-offs:

- Longer processing time per batch.
- Higher memory footprint and more in-flight messages.
- A single error within a batch may force retrying many messages.
- Latency of the first message in a batch can increase.
- Rebalances/shutdowns may have to wait for batch completion or reprocess work.

Select batch size based on throughput, p99 processing latency, memory, retry behavior, and commit semantics. Never optimize throughput at the expense of violating business processing deadlines.

### 4.3 Partition Skew and Hot Keys

In key-ordered systems, a hot key can concentrate load onto a single partition. Other partitions drain completely while that partition keeps high lag. Total cluster throughput may look healthy while one business entity group falls behind.

Track lag, arrivals, and completions per partition/key class. When changing partition counts or partition keys, evaluate ordering, data migration, and consumer assignment; do not treat it purely as a capacity adjustment.

## 5. Distinguishing Backlog Drain from End-to-End Recovery

Consumers may finish reading all messages from the broker while downstream work remains incomplete. For example, a consumer commits offsets after writing events to a second queue; the downstream queue still has a backlog. Or a message was ACKed while a transaction remains pending in another service.

To determine business recovery, trace the full path:

```text
Producer
   |
   v
Broker / Queue A
   |
   v
Consumer A -- commit/ack
   |
   v
Database / Outbox
   |
   v
Broker / Queue B
   |
   v
Consumer B
   |
   v
Business state visible
```

A message is complete per contract only once required side effects are durable and observable. In multi-stage pipelines, each stage needs watermarks/correlation IDs to measure end-to-end lag.

Recovery criteria may include:

- Consumer lag returns to operational thresholds.
- Oldest message age falls below business limits.
- Retry backlogs and DLQs are processed or have explicit dispositions.
- Business transactions are confirmed in the ledger.
- Downstream queues and workflows have converged.
- Error rate, p95/p99, and SLIs remain within targets over a stability window.

Do not use `queue depth = 0` as the sole criterion. A queue can be empty because messages moved to DLQ, expired/deleted, consumers committed offsets erroneously, or producers stopped sending.

## 6. Backlog Accumulation Scenarios During Outages

A test must create representative conditions to observe both backlog growth and system recovery.

### 6.1 Complete Consumer Outage

Producers continue sending messages while the consumer group is stopped. Measure:

- Arrival rate and backlog growth.
- Retention headroom and time until potential retention expiry.
- Queue storage, broker disk, and quotas.
- Message age over time.
- Producer behavior as the broker approaches capacity or quota limits.

When consumers return, measure rebalance duration, time until actual processing resumes, throughput ramp-up, and drain time.

### 6.2 Partial Consumer Degradation

Stopping all consumers is unnecessary. You can reduce concurrency, throttle CPU, or inject dependency latency to observe slow backlog growth. This scenario is valuable because production often experiences partial degradation before full outage.

Verify whether alerts detect rising lag/age early enough, whether autoscaling responds properly, and whether scaling consumers overloads dependencies.

### 6.3 Broker Failover or Rebalance

Broker restarts, leader changes, or consumer membership changes can pause consumers and trigger message redelivery. Check:

- Rebalance detection and completion times.
- Partition assignment and consumer ownership.
- Offset/ack commit behavior.
- Message redeliveries and duplicate side effects.
- Per-partition lag before, during, and after rebalance.
- Impact of consecutive rebalances.

### 6.4 Poison Messages and Retry Loops

An unprocessable message can retry repeatedly, slowing a partition or tying up workers. Define retry policies, backoff, max attempts, DLQ routing, and post-fix replay procedures.

Do not treat moving a message to DLQ as successful processing. DLQ is a quarantine state requiring an owner, triage, and an approved decision to replay, repair data, or discard per policy.

## 7. Calculating and Verifying Drain Time

### 7.1 Measure Rates at the Right Boundaries

Arrival rate should be measured at the broker/queue as durably accepted messages, not merely producer send attempts. Completion rate should be measured at the defined business boundary, not merely messages fetched or handler invocations started.

For example, if consumers fetch 1,500 messages/second yet commit only 900 messages/second, effective completion throughput is near 900, not 1,500. Committing offsets before durable side effects can make consumption metrics look good while losing data.

Measure over identical time windows and units. Across multiple partitions, report both totals and distributions; never let averages hide a single high-lag partition.

### 7.2 Measuring Observed Drain Rate

Net drain rate can be estimated from the backlog slope:

\[
r_{drain,observed} \approx -\frac{B(t_2)-B(t_1)}{t_2-t_1}
\]

When the backlog shrinks, this value is positive. This formula reflects net backlog change, already accounting for new arrivals during the interval. Use consistent backlog metrics and avoid intervals where retention cleanup or DLQ transfers artificially drop depth.

Compare observed drain rate against \(\mu-\lambda\). Large discrepancies may stem from fluctuating throughput, retries, rebalances, partition skew, or mismatched metric boundaries.

### 7.3 Forecasting Continuous Drain Time

If arrival rate varies hourly, forecast across intervals:

1. Estimate future arrival rates per workload forecast.
2. Measure safe completion capacity for consumers and dependencies.
3. Compute net drain rate per interval.
4. Accumulate backlog cleared across intervals.
5. Verify retention, message expiry, and SLOs throughout the process.

If at any point \(\mu(t) \leq \lambda(t)\), the backlog will not shrink during that window. Recovery plans then require surplus capacity in subsequent windows or controlled ingress throttling.

## 8. Controlled Consumer Scaling After Outages

Post-outage scaling strategy affects both recovery time and dependency stability.

### 8.1 Stepwise Scaling

Instead of launching all consumers simultaneously, scale in steps and observe:

- How much completion throughput actually increases.
- How lag and message age decline.
- Whether database QPS, lock waits, and connection pools stay within guardrails.
- Whether dependency latency and error rates rise.
- Whether CPU, memory, GC, and network retain headroom.
- Whether duplicates/retries/DLQs change.

If throughput stops increasing when adding consumers, locate the bottleneck before scaling further. Unbounded concurrency can saturate databases or dependencies, causing completion rate to drop.

### 8.2 Autoscaling on Lag and Age

Autoscaling can use lag, queue depth, oldest age, or processing utilization. However, relying on a single metric can misfire:

- Brief producer bursts spiking lag may cause overly aggressive scale-out.
- Low queue depth with high message age may fail to trigger scaling.
- Scale-out may exceed partition counts.
- New consumers create connection bursts or cold caches.
- Premature scale-in before backlog stabilizes can cause lag to climb again.

Combine backlog/age metrics with throughput, resource pressure, partition assignments, and dependency capacity. Use cooldowns, stabilization windows, and scale caps to prevent oscillation.

### 8.3 Prioritizing by Message Class

In some systems, queues or classes of service can be separated so critical messages are not blocked behind lower-priority work. For instance, payment status events may have different SLAs than analytics events.

Prioritization must be designed upfront with capacity isolation and fairness. Boosting one class without limits can starve others. Never alter processing order within the same aggregate if business invariants require ordering.

## 9. Preserving Correctness During Backlog Replay

### 9.1 At-Least-Once and Duplicates

After a crash or rebalance, messages may be redelivered if consumers processed them without ACKing/committing offsets. This is normal under at-least-once semantics. Handlers must be idempotent or backed by durable deduplication.

Reconcile:

- Message IDs and event IDs.
- Transaction IDs and idempotency keys.
- Consumer offset/ack states.
- Database commits and outbox events.
- Downstream/provider side effects.

Do not merely count handler invocations. A handler invoked twice can produce one business outcome when properly idempotent; conversely, a handler invoked once can produce multiple side effects if unguarded.

### 9.2 Ordering and Partitions

If ordering is guaranteed only within a partition or key, replay and consumer scaling must respect that boundary. Merging partitions into one worker or changing partition keys can alter observed order.

Tests should generate monotonically increasing sequences for the same business key, induce rebalances/restarts, and verify consumers never apply newer events before older ones when ordering is contracted.

### 9.3 Retries and Dead-Lettering

Retries require bounds and backoff. Permanently failing messages must not block a partition or worker indefinitely. When routing to DLQ, retain sufficient metadata for investigation and controlled replay:

- Original message ID and partition/offset.
- Error class and attempt count.
- First and last attempt timestamps.
- Schema/version and correlation ID.
- Disposition decision, owner, and replay batch ID.

DLQ replay must avoid duplicate side effects. Payloads, code, or dependencies may need fixes prior to replay. Record which messages were replayed, which were discarded per policy, and who approved.

## 10. Observability for Backlog Recovery

### 10.1 Core Metrics

| Metric | Purpose | How to Read |
| --- | --- | --- |
| Publish/arrival rate | Measure incoming message volume | By topic/queue/partition and producer. |
| Successful completion rate | Measure business-completed messages | Count after the defined commit/ack boundary. |
| Consumer lag | Measure offset/sequence distance | By consumer group and partition. |
| Queue depth | Measure pending message count | Separate visible vs. in-flight if broker supports it. |
| Oldest message age | Measure age of oldest pending work | Alerts on critical messages getting stuck. |
| Processing latency | Measure per-message processing time | Use histograms/percentiles, not averages alone. |
| Retry rate/attempts | Measure retried work | Detect retry storms or poison messages. |
| DLQ count/age | Measure isolated messages | Do not count DLQ as completed work. |
| Rebalance duration/count | Measure disruption from membership changes | Detect consumer group churn. |
| Dependency pressure | Measure DB/API/lock/pool latency | Ensure scale-out does not overload downstream. |

### 10.2 Recovery Dashboard

Dashboards should align on the same time axis:

- Arrival rate and completion rate.
- Backlog/lag and oldest age.
- Consumer count, active partitions, and rebalances.
- Retries/DLQ/in-flight counts.
- Database/dependency QPS, latency, and errors.
- Consumer and broker CPU/memory/network.
- Business completions and end-to-end lag.

A chart showing shrinking backlog alongside low completion rate could mean producers stopped or messages moved to DLQ. Placing metrics side by side prevents misinterpretation.

### 10.3 Alerting by Business Objectives

Alerting solely when lag exceeds a static number does not fit all queues. Analytics queues may tolerate minutes of delay; payment or inventory queues may require much shorter age thresholds.

Design alerts around:

- Message age versus freshness/processing SLO.
- Lag growth rate and projected time to retention limit.
- Sustained completion rate below arrival rate.
- Backlog failing to shrink after consumer recovery.
- Rising DLQ or aged critical messages.
- Frequent consumer rebalances or unassigned partitions.
- Dependency pressure hitting thresholds during scale-out.

Alerts require runbooks and owners. Avoid alerting on raw depth alone without context on message class and processing rate.

## 11. Designing Reliability Tests for Backlog Recovery

### 11.1 Workload and Baseline Preparation

Record:

- Arrival rate over time and per partition.
- Message sizes, key distribution, and operation mix.
- Consumer count, concurrency, batch size, and dependency capacity.
- Processing latency and completion boundaries.
- Retention, TTL, retry policies, and DLQ behavior.
- Business SLOs, freshness objectives, and recovery deadlines.
- Transaction ledger/message IDs for correctness reconciliation.

Ensure the load generator is not bottlenecked ahead of the target system. If the generator fails to follow the arrival schedule, the test will mismeasure backlog growth.

### 11.2 Scenario Matrix

| Scenario | Purpose | Required Evidence |
| --- | --- | --- |
| Stop all consumers | Measure backlog growth rate and retention headroom | Arrival rate, depth, age, broker storage. |
| Partial consumer reduction | Measure degradation tolerance and lag detection | Completion rate, lag slope, alert time. |
| Consumer restart/rebalance | Verify offsets, redelivery, and recovery time | Rebalance duration, duplicates, commit position. |
| Slow dependency | Check consumer throughput under downstream bottleneck | Processing latency, pool wait, DB/API pressure. |
| Poison message | Verify retries, partition blocking, and DLQ | Attempt count, DLQ metadata, progress of subsequent messages. |
| Post-outage scale-up | Measure scale-out effectiveness and capacity limits | Throughput per replica, partition utilization, dependency pressure. |
| Producer stays at peak during recovery | Verify drain under high arrival rate | Net drain rate and completion time forecast. |
| DLQ replay | Verify correctness and duplicate side effects | Replay ledger, idempotency outcomes, business reconciliation. |
| Multiple downstream queues | Measure end-to-end convergence | Watermarks/age at each stage and business completion. |

### 11.3 Test Execution Sequence

1. Run baseline with representative workload and record arrival/completion rates.
2. Induce consumer outage or reduce capacity within authorized bounds.
3. Maintain producer arrival profile; track backlog and age.
4. Restore consumers stepwise or per runbook.
5. Measure rebalance duration, throughput ramp-up, and drain rate.
6. Monitor dependency pressure while increasing concurrency.
7. Verify retries, DLQ, duplicates, and ordering.
8. Reconcile message ledger against business outcomes.
9. Identify when backlog, age, and end-to-end SLIs return within thresholds.
10. Continue observing a stability window to confirm lag does not climb again.

## 12. Guardrails and Stop Conditions

Backlog recovery tests can generate heavy load on brokers, databases, and dependencies. Set guardrails beforehand:

- Maximum backlog, disk usage, and retention headroom.
- Maximum consumer concurrency and connection counts.
- Database CPU, lock wait, query latency, and connection pool wait.
- Dependency error rate and rate limits.
- Maximum message age by criticality.
- Duplicate/missing business operation threshold (usually zero for critical invariants).
- DLQ growth and poison-message thresholds.
- Scope of partitions, tenants, regions, and fault duration.

Halt load increases or scale-out if dependencies hit safety thresholds, retention nears exhaustion, data corruption appears, or fault scope exceeds plan. Stopping a test does not mean abandoning messages; remove faults, restore consumers, and clear the backlog per runbook.

## 13. Example: Order-Processing Queue Recovery

Suppose the `order-events` queue averages 500 messages/second. The consumer group stops for 15 minutes while producers continue operating steadily.

Backlog grows by roughly:

\[
500 \times 15 \times 60 = 450,000\text{ messages}
\]

When consumers return, the cluster sustains a 1,400 messages/second completion rate within downstream limits. Producers continue at 500 messages/second, giving a net drain rate of:

\[
1,400 - 500 = 900\text{ messages/second}
\]

Theoretical drain time:

\[
450,000 / 900 = 500\text{ seconds} \approx 8\text{ minutes }20\text{ seconds}
\]

In practice, the team must measure per-partition lag because one partition may hold a hot key. They must also check downstream payment, inventory, and notification queues; the `order-events` group may have committed all offsets while `payment-events` still carries a backlog.

A sensible recovery plan:

1. Start consumers at pre-validated initial concurrency.
2. Confirm partition assignments stabilize without continuous rebalances.
3. Step up concurrency within database/dependency limits.
4. Track completion rate, oldest age, and downstream queues.
5. Check duplicates via event ID/idempotency key.
6. Verify order statuses and payment side effects.
7. Conclude recovery only when end-to-end order status age meets SLO and backlog is stable.

## 14. Evaluating SLIs/SLOs Post-Recovery

An event-driven service may require multiple SLIs:

- **Processing availability:** proportion of valid messages processed to completion.
- **Processing latency:** time from publish to business completion.
- **Freshness:** data/event age when consumers update downstream state.
- **Correctness:** proportion of transactions without loss, duplication, or out-of-order violations per contract.
- **Recovery:** time from consumer/broker recovery until backlog and business lag return within thresholds.

SLOs can be set per event class. Analytics events rarely share the freshness requirements of payment events. With multiple classes of service, report per class to avoid averages masking critical flows.

### 14.1 Recovery Completion Requires a Stability Window

A single instant touching zero backlog may merely precede the next producer burst or consumer rebalance. Define a stability window—long enough to cover normal workload variations and at least one related job cycle. Within that window:

- Arrival and completion rates balance at normal steady state.
- Lag/age shows no sustained upward trend.
- Retries/DLQ do not spike abnormally.
- Downstream business state has converged.
- Error rates and latencies remain inside SLO.

Stability window duration must fit workload and business schedules; never apply one universal number to all queues.

## 15. Common Mistakes When Assessing Backlog Recovery

| Mistake | Consequence | Fix |
|---|---|---|
| Dividing backlog only by consumer throughput | Ignores ongoing new arrivals, predicting overly short drain times. | Use net rate \(\mu-\lambda\). |
| Inspecting only queue depth | Misses old messages, in-flight, retries, or DLQ. | Track age, lag, in-flight, retries, and DLQ. |
| Scaling consumers unboundedly | Overloads databases/dependencies, lowering throughput. | Scale stepwise with downstream guardrails. |
| Ignoring partition skew | Total lag falls while one key/partition stays stuck. | Monitor per partition and hot keys. |
| Treating offset commit as business completion | Side effects may be incomplete or lost. | Define completion boundaries and reconcile business ledgers. |
| Treating DLQ as handled | Critical messages dropped from main flow without disposition. | Manage DLQ as a separate backlog with owners and replay policies. |
| Non-idempotent replay | Duplicate payments/orders/events. | Use event IDs, idempotency keys, and reconciliation. |
| Testing only with stopped producers | Fails to reflect production traffic arriving during recovery. | Maintain representative arrival rates in recovery tests. |
| Ending test when lag hits zero | Downstream queues or business states have not converged. | Use end-to-end SLIs and stability windows. |
| Ignoring retention | Messages may expire before draining completes. | Calculate retention headroom and stop conditions. |

## 16. Pre-Acceptance Checklist

- [ ] Queue depth, consumer lag, message age, and completion boundaries clearly defined.
- [ ] Arrival rate and successful completion rate measured in identical units/windows.
- [ ] Drain estimates use net rate after subtracting ongoing arrivals.
- [ ] Throughput measured per partition/queue accounting for hot keys.
- [ ] Consumer scaling stays within partition counts and downstream capacity.
- [ ] Retries, in-flight, DLQ, and redeliveries tracked separately.
- [ ] Replay preserves idempotency and ordering per business contract.
- [ ] Producers continue sending representative load during recovery.
- [ ] Guardrails cover broker storage, retention, databases, and dependencies.
- [ ] Transaction/event ledgers reconciled to detect missing/duplicate items.
- [ ] Downstream queues and business states converged.
- [ ] Lag, oldest age, and SLIs/SLOs stable across the stability window.
- [ ] Report documents actual drain time, assumptions, and measurement limits.

## Conclusion

Consumer lag and backlog indicate pending work, yet recovery speed depends on the margin between completion rate and ongoing arrival rate. Measure lag, depth, oldest age, retries, DLQ, and end-to-end business latency; inspect partition skew and dependency capacity before scaling consumers. A passing test must prove the backlog drains within target, replay neither drops nor duplicates business work, downstream converges, and SLIs/SLOs remain stable after recovery.

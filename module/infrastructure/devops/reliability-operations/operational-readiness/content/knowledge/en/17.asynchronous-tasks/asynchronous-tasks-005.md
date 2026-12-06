# Monitoring Processing Latency, Backlog Depth, and Queue Growth Rate

Queues decouple work intake from work execution, absorb traffic bursts, and reduce synchronous coupling across components. Yet a queue can keep accepting messages successfully while downstream processing falls behind. When consumers slow down, pending message counts rise, the oldest message age grows, and business outcomes arrive late. If teams only monitor broker health or current message counts, operations may detect issues too late or confuse a brief burst with sustained capacity loss.

In the **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS** module, operational readiness spans ownership, SLIs/SLOs, capacity, alerting, runbooks, and incident response. Monitoring processing latency, pending messages, and queue growth rates helps prove an asynchronous service can finish work within business-acceptable timeframes, possesses adequate capacity, and has clear responses when backlogs climb.

This lesson explains how to distinguish queue depth, backlog, message age, and processing latency; measure arrival and completion rates; apply Little's Law to understand backlog, throughput, and wait times; evaluate consumer, partition, and dependency capacity; and design alerts, autoscaling, backpressure, and runbooks. The focus is turning queue metrics into operational signals tied to SLIs/SLOs and business outcomes.

## 1. Understanding the states of an asynchronous job

An asynchronous job typically passes through multiple states: created, published, broker-accepted, queued for consumers, processing, completed, or failed. Depending on the platform, messages reside in queues, partitions, subscriptions, streams, or dedicated job stores.

### Concepts to distinguish

- **Queue depth:** the number of messages currently reported by the broker as waiting for processing. Exact counting rules depend on the broker and message states.
- **Backlog:** total accepted work that has not yet completed. Backlog can include undelivered messages, in-flight messages, and deferred work depending on system semantics.
- **Oldest message age:** age of the oldest incomplete or unacknowledged message. This is a direct indicator of how long work has been waiting.
- **Queue wait time:** time from broker acceptance until a consumer starts processing.
- **Processing duration:** time the consumer spends executing work once started.
- **End-to-end completion latency:** time from business work origination until the final outcome is recorded.
- **Arrival rate:** rate at which new messages or jobs enter the system.
- **Completion rate:** rate at which jobs finish successfully.
- **Retry rate:** rate at which jobs are retried after errors or timeouts.
- **Consumer lag:** distance between the latest produced message position and the position committed/processed by a consumer, common in stream or log-based brokers.

These concepts are not interchangeable. Low queue depth does not guarantee low oldest message age if one message is stuck or a partition is starved. Consumer lag can rise even if queue depth is not exposed identically. High completion rates can still mask growing backlogs if arrival rates are even higher.

### Message lifecycle

~~~mermaid
flowchart LR
    A[Producer creates work] --> B[Broker accepts message]
    B --> C[Message queued]
    C --> D[Consumer receives message]
    D --> E[Processing]
    E --> F{Outcome}
    F -- Success --> G[Commit or ACK]
    F -- Retryable failure --> H[Retry or requeue]
    F -- Terminal failure --> I[Dead-letter or quarantine]
    H --> C
~~~

When measuring latency, define start and end markers based on platform semantics. Some brokers decrement queue depth only upon acknowledgement; others count delivered messages as still outstanding. Without understanding semantics, dashboards can be misread.

## 2. Selecting SLIs for asynchronous services

Users care when work finishes, not merely whether a message published cleanly. Asynchronous flow SLIs should therefore reflect end-to-end business outcomes.

### Useful SLIs

- Percentage of jobs succeeding within the target deadline.
- Percentage of messages processed before a deadline or age threshold.
- End-to-end completion latency at p50, p95, and p99.
- Percentage of messages ending in terminal failure or DLQ.
- Rate of lost, duplicated, or misprocessed work where measurable.
- Queue publish/accept success rate.
- First-attempt and post-retry consumer success rates.

Example SLI: "99% of invoice generation requests complete within 2 minutes of intake." Measuring this requires an operation ID or correlation ID linking intake time to outcome recording time.

### Separating latency stages

End-to-end completion latency can be decomposed into:

1. Producer preparation: creating and serializing the message.
2. Publish latency: sending and receiving broker confirmation.
3. Queue wait: time spent waiting for a consumer.
4. Processing duration: consumer execution time.
5. Retry delay: waiting intervals between attempts.
6. Finalization: committing results and acknowledging.

Not every system can instrument every stage. Measure markers that can be collected reliably and document blind spots. Total end-to-end latency should be tracked independently whenever business requires an end-to-end SLO.

### SLOs must reflect business deadlines

Certain jobs carry hard deadlines or processing windows:

- Delivering OTPs or confirmation notices.
- Completing payments or reconciliations.
- Updating inventory.
- Generating invoices.
- Processing data synchronization commands.
- Generating hourly or end-of-day reports.

SLOs can be expressed as the percentage of jobs finishing before a deadline rather than only p95 processing duration. A consumer that executes quickly once started still degrades user experience if messages sit queued for 30 minutes.

## 3. Measuring queue depth, backlog, and oldest message age

### Queue depth

Queue depth shows how many messages are waiting at observation time. Verify what the broker counts:

- Only undelivered messages.
- Unacknowledged messages.
- Locked or invisible messages during visibility timeouts.
- Messages waiting in retry delays.
- Messages in specific partitions or subscriptions.

Dashboards must document each metric's semantics. Never sum state buckets that may overlap or already roll up into a total metric.

### Backlog by state

Where the platform exposes states, separate:

- Ready/pending: eligible for delivery.
- In-flight/unacknowledged: held by consumers but unfinished.
- Delayed/retry: waiting for the next retry attempt.
- Dead-letter/quarantine: exhausted retries or requiring intervention.
- Scheduled/future: not yet eligible for execution.

Separating these identifies whether backlogs grow from missing consumers, slow execution, retry storms, or poisoned batches.

### Oldest message age

Oldest message age measures elapsed time since the oldest unfinished message in a category was created or accepted. It typically indicates business lateness far better than raw queue depth.

For example, 50,000 messages arriving in the last 5 seconds may simply be a brief burst. A queue of 100 messages whose oldest entry has waited 45 minutes indicates a stuck partition or job class.

For intentionally delayed or scheduled messages, exclude legitimate scheduled wait times. Never alert on future-scheduled jobs as overdue backlog.

### Slicing by queue, partition, and work type

System-wide aggregates can hide a degraded queue or partition. Break metrics down by:

- Queue/topic/subscription.
- Partition or shard.
- Consumer group/worker pool.
- Work type or event type.
- Priority class.
- Permitted tenant or customer tier.
- Region/cluster.

Constrain high-cardinality labels. Never attach message IDs, user IDs, or order IDs as metric labels; use logs or traces to inspect individual jobs.

## 4. Measuring arrival rate, completion rate, and backlog growth rate

Queues grow when work arrives faster than it finishes. To see trends, track inflow and outflow over the same window.

### Arrival rate

Arrival rate is the number of broker-accepted messages or newly created jobs per unit time. Distinguish:

- Producer attempt rate: publish attempts made.
- Accepted rate: messages accepted by the broker.
- Unique business operation rate: distinct new intents.
- Redelivery/retry rate: older messages re-emitted or redelivered.

Counting retries as new arrivals inflates arrival rate. Counting only producer attempts while ignoring broker rejections overstates accepted work.

### Completion rate

Completion rate should track business successes, not merely broker ACKs. A consumer might ACK after forwarding work elsewhere before final business completion. Align the completion point with your SLI.

Distinguish:

- Processed rate: messages handled by consumers.
- Acknowledged rate: messages ACKed/committed.
- Successful completion rate: jobs achieving valid business outcomes.
- Terminal failure rate: jobs failing permanently or routed to DLQs.

### Queue growth rate

Over a given interval, approximate backlog growth equals arrival rate minus completion rate, accounting properly for retries, drops, and state transitions:

**Backlog growth rate = Accepted arrival rate − Successful completion rate**

If arrival rate is 900 jobs/second and completion rate is 750 jobs/second, backlog grows by roughly 150 jobs/second. Sustained for 10 minutes, pending work grows by around 90,000 jobs.

This is a windowed estimate. Exact reconciliation must account for expired/deleted messages, dead-lettered items, batch ACKs, duplicates, and in-flight work.

### Trends matter more than a snapshot

Watch backlog trajectories over time:

- Rapidly increasing.
- Slowly but persistently climbing.
- Flat at an elevated level.
- Draining, with estimated drain time.
- Cyclical spikes matching traffic patterns.
- Sudden jumps following releases or dependency outages.

A flat elevated backlog is not automatically healthy. Evaluate baseline, capacity limits, oldest age, and drain time to judge acceptability.

## 5. Using Little's Law to understand queues

Little's Law relates average work in a system, throughput, and average residence time:

**L = λ × W**

Where:

- L: average work items in the system (backlog or work-in-system for the chosen scope).
- λ: average throughput—completed items per unit time in steady state.
- W: average time an item spends in the system.

Rearranging gives:

**W = L / λ**

For instance, with an average of 12,000 items in the system and 400 completions/second, modeled average residence time is roughly 30 seconds.

Little's Law is useful for estimating wait times and sanity-checking metrics, provided scope and units match and the system is near steady state. During rapid backlog accumulation, fluctuating throughput, or multi-stage queues, the formula may not accurately reflect the oldest message's wait time.

### Backlog drain time

If new arrivals stop and consumers maintain steady throughput, approximate drain time is:

**Drain time ≈ Backlog / Net drain rate**

Under live traffic with continued arrivals, net drain rate equals completion rate minus arrival rate:

**Net drain rate = Completion rate − Arrival rate**

If completion rate does not exceed arrival rate, the backlog cannot drain. With a 120,000 backlog, completion rate of 800/second, and arrival rate of 500/second, net drain rate is 300/second, giving roughly 400 seconds to drain.

This estimate assumes uniform workload cost and steady throughput. If message costs vary significantly, calculate in work units or group by job type.

## 6. Measuring processing latency and wait time

Measure processing duration and queue wait time separately to isolate causes of slowness.

### Queue wait time

Queue wait time = consumer start timestamp − broker/producer acceptance timestamp.

Start timestamps must be recorded consistently. Clock skew between producers and consumers corrupts subtraction. Synchronize clocks, prefer broker-assigned timestamps, or measure elapsed duration within a consistent clock domain.

### Processing duration

Processing duration = processing finish timestamp − consumer start timestamp.

Instrument separately:

- Time to fetch messages.
- Business logic execution time.
- Database/dependency call time.
- Result commit time.
- Time until acknowledgement.

If processing duration climbs while queue wait stays flat, consumers or dependencies are slowing down. If processing duration stays flat while queue wait climbs, inspect arrival rates, consumer capacity, partition assignments, or scheduling.

### End-to-end latency

End-to-end latency spans business origination to confirmed business outcome, encompassing publish, queue wait, retry delays, processing, and downstream steps.

Use histograms for p50/p95/p99 broken down by operation type and priority. Means hide long-tail delays. For deadline-bound jobs, also track on-time completion rates and oldest overdue age.

## 7. Evaluating consumer capacity and bottlenecks

Consumer capacity depends on worker counts, concurrency, per-message execution time, parallelizability, and dependency limits.

### Basic capacity estimation

If one consumer averages 20 messages/second and 10 independent consumers run, theoretical capacity nears 200 messages/second. Real capacity is often lower due to:

- Varying message complexity.
- Consumers waiting on databases or external providers.
- Partition/key affinity limiting parallelism.
- Locks, transaction contention, or connection pools.
- Dependency rate limits, quotas, and concurrency caps.
- Retry, timeout, and batch overhead.
- CPU, memory, network, or I/O saturation.

Never multiply consumer count by single-consumer throughput blindly when workers contend on shared dependencies or cannot run concurrently.

### Consumer metrics

Track:

- Active/idle consumer count.
- Processed messages and successful completions.
- Processing duration histograms.
- In-flight/unacknowledged counts.
- Retry, timeout, failure, and dead-letter rates.
- Consumer restarts, crashes, and rebalance counts.
- CPU, memory, threads, connection pools, and dependency wait times.
- Partition assignments and unassigned partitions.

### Distinguishing consumer capacity from dependency capacity

Scaling consumers may briefly shrink queue depth while overloading databases, APIs, or external providers. Monitor dependency saturation and error rates whenever adjusting concurrency.

If consumers are blocked on database locks, adding workers simply queues more contending transactions. If a provider caps requests at 500/second, scaling consumers past that cap only triggers more timeouts and retries.

### Partitions and parallelism

In partition-based brokers, parallelism is bounded by partition count or key-ordering semantics. Adding more consumers than partitions will not raise throughput. A hot partition or high-volume key can build localized lag while other partitions sit idle.

Monitor lag, arrival rate, and processing duration per partition. Before increasing partitions, assess effects on ordering, key distribution, consumer groups, and data migration.

## 8. Retries, redeliveries, and dead-letter queues

Retries smooth over transient errors but amplify load when dependencies degrade. An unbounded retry policy accelerates backlog growth.

### Metrics to monitor

- Retry attempt rate.
- Average attempts per operation.
- Retry success rate.
- Message redelivery count.
- Retry delay and time spent in retry queues.
- Dead-letter ingress rate and depth.
- Age of oldest message in DLQ.
- Poison or repeatedly failing message counts.

### Retry policies

Policies must define:

- Retryable vs. terminal errors.
- Maximum retry counts.
- Exponential backoff and jitter.
- Total operation deadline.
- Retry concurrency caps.
- Criteria for moving to dead-letter/quarantine.
- Replay steps once root causes are fixed.

Never retry immediately without bounds. Backoff and jitter keep consumers from hammering dependencies in lockstep.

### DLQs are not where responsibility ends

Dead-letter queues hold messages unprocessable under normal policies. They require owners, alerts, triage workflows, resolution SLAs, and safe replay procedures.

Before replaying, verify schemas, root causes, business states, and idempotency. Never replay an entire DLQ blindly if some messages already applied side effects or are no longer valid.

## 9. Backpressure and intake rate control

Backpressure communicates overload signals to throttle or bound incoming work. The goal is protecting consumers and dependencies, capping backlogs, and keeping critical workflows responsive.

### Options

- Rate-limit publishing at producers.
- Enforce per-tenant or per-work-type quotas.
- Cap in-flight message counts.
- Throttle consumer concurrency when dependencies saturate.
- Pause or defer non-critical work types.
- Isolate queues or worker pools by priority.
- Reject early or return retryable overload responses at thresholds.
- Apply load shedding to droppable or deferrable tasks per policy.

### Priority-based design

If all tasks share one queue, a large or slow batch can block higher-priority work. Separate queues or worker pools by priority while preventing starvation of lower-priority tiers.

Document:

- Priority classes and per-tier SLAs/deadlines.
- Minimum guaranteed capacity for critical tiers.
- Worker allocation rules under rising load.
- Per-tenant fairness rules.
- Behavior when both critical and non-critical queues overload.

### Protecting producers

Producers must handle broker rejections or slowdowns gracefully:

- Bounded timeouts and retries.
- Proper handling of publish confirmations.
- Outboxes or durable buffers if zero work loss is required.
- No producer retry storms.
- Metrics for publish failures and producer-side queues.

Backpressure only works end-to-end. If producers retry infinitely in memory, the broker stays stable while producer apps exhaust memory or drop work upon restart.

## 10. Autoscaling consumers by backlog and latency

Consumer autoscaling adds capacity as backlogs grow. However, scaling solely on queue depth misfires when message costs vary or downstream dependencies are already saturated.

### Autoscaling signals

- Queue depth or backlog.
- Oldest message age.
- Consumer lag.
- Arrival/completion rate gap.
- CPU or worker utilization.
- Processing duration and busy worker count.
- Deadline miss rate.

For uniform workloads, backlog per consumer can work well. For heterogeneous workloads, oldest age, work units, or processing duration signal demand more accurately.

### Limits to configure

- Minimum and maximum consumer counts.
- Partition count and maximum parallelism.
- Per-consumer concurrency.
- Target backlog/consumer or target lag.
- Scale-out step sizes and evaluation windows.
- Scale-in cooldown/stabilization intervals.
- Dependency quotas and connection budgets.
- Provisioning, startup, and readiness delays.

Never set max consumers higher than databases or providers can handle. Autoscalers must respect downstream limits and either throttle concurrency or bound backlog intentionally.

### Safe scale-in

Scale-in must:

- Stop pulling new messages on terminating workers.
- Drain or complete in-flight work.
- Commit/ACK in proper order.
- Avoid abandoning leases or locks abruptly.
- Allow safe redelivery if workers terminate early.
- Monitor rebalances and partition reassignments.

If scale-in kills an active worker, the broker will redeliver messages. Consumers must remain idempotent to avoid duplicate side effects.

## 11. Alerting on backlogs and completion times

Alerts must reflect user impact or deadline risk, not merely high message counts.

### Recommended alert groups

- Oldest message age breaching warning or deadline thresholds.
- Sustained backlog growth across multiple windows.
- Arrival rate exceeding completion rate continuously.
- Estimated drain time exceeding allowed bounds.
- Growing or stalled consumer lag.
- Dropping completion rate while publishing stays normal.
- Spikes in retry or DLQ rates.
- Single partition exhibiting anomalous lag.
- Consumer counts below minimum or repeated worker crashes.
- Dependency saturation or quotas throttling consumer capacity.

### Combining conditions

Raw queue depth alone causes false pages during brief bursts. Combine conditions such as:

- Oldest age exceeding threshold continuously for a window.
- Positive and rising backlog growth rate.
- Completion rate trailing arrival rate.
- Rising SLO deadline misses or burn rate.

For example, an alert might fire when oldest age exceeds 60 seconds for 5 minutes while completion rate stays below arrival rate. Derive concrete thresholds from actual SLOs and workloads rather than copying examples blindly.

### Alerts must be actionable

Every alert needs:

- Severity and owner.
- Affected queue/topic/consumer/partition.
- Relevant metrics and dashboards.
- Runbook link and first diagnostic steps.
- Escalation rules.
- Resolution criteria.

Do not page merely on large DLQ depth if it holds historical handled entries with no new arrivals. Monitor ingress rates, oldest age, and triage state for meaningful alerts.

## 12. Dashboards for queues and workers

Dashboards must show on-call engineers whether backlogs are growing, where they are growing, how long work waits, and whether consumers have sufficient capacity.

### Overview dashboard

Display:

- Accepted arrival rate and successful completion rate.
- Backlog/queue depth per queue.
- Oldest message age.
- Backlog growth rate.
- Estimated drain time.
- End-to-end completion latency p50/p95/p99.
- Deadline success rate.
- Retry and DLQ ingress rates.
- Consumer counts, active/in-flight work, and processing duration.
- Dependency latency, error rates, and saturation.

### Detailed drill-down dashboard

Enable filtering by:

- Queue/topic/subscription.
- Partition/shard.
- Consumer group and worker pool.
- Event type/priority class.
- Permitted tenant or load tier.
- Release version and region.

Never use message IDs or user IDs as metric dimensions. Use log/trace explorers with access-controlled IDs to inspect specific jobs.

### Trend charts

Plotting arrival and completion rates on the same timeline reveals exactly when imbalance begins. Overlaying backlog and oldest age separates brief bursts from sustained incidents.

Overlay deployment events, dependency incidents, and autoscaling changes on the same timeline to spot correlations. Correlation does not prove causation; verify via traces, logs, and specific changes.

## 13. Runbook for growing backlogs or stuck messages

Runbooks must guide on-call engineers from signals to controlled actions.

### Step 1: Identify scope

- Which queue/topic/subscription is affected?
- Is it system-wide or isolated to one partition, tenant, or event type?
- How are oldest age, backlog, and growth rate trending?
- Which business deadlines are at risk?

### Step 2: Compare arrival and completion

- Did accepted arrival rate spike?
- Did successful completion rate drop?
- Are retries/redeliveries amplifying load?
- Is the backlog shrinking or continuing to grow?
- Is estimated drain time within bounds?

### Step 3: Inspect consumers

- Are enough consumers running and healthy?
- Are there crashes, rebalances, locks, or skewed partition assignments?
- Which processing stage shows higher duration?
- Are workers constrained by CPU, memory, threads, or connection pools?

### Step 4: Inspect dependencies

- Are databases, APIs, or providers slow, failing, or rate-limiting?
- Is there connection exhaustion, lock contention, or quota exhaustion?
- Did a recent release or config change raise retries or processing time?

### Step 5: Choose an action

- Scale consumers if downstream has capacity and work parallelizes.
- Throttle producers or engage backpressure if overloaded.
- Isolate or prioritize critical queues per policy.
- Halt retry storms or adjust backoff per runbook.
- Quarantine poison messages and triage the DLQ.
- Recover dependencies or roll back releases if evidence points to them.

### Step 6: Verify recovery

- Completion rate exceeds arrival rate long enough for backlog to shrink.
- Oldest message age returns below thresholds.
- Estimated drain time meets deadlines.
- Retry/DLQ rates return to baseline.
- Dependencies are no longer saturated.
- Business outcomes complete accurately without duplicate side effects.

Never purge queues, reset offsets, or discard messages just to zero dashboards without approvals and data-impact reviews.

## 14. Capacity testing and backlog drills

Before production, verify that queues absorb bursts, consumers drain backlogs, and the system responds cleanly when dependencies slow down.

### Test scenarios

- Steady load at expected arrival rate.
- Short bursts exceeding normal capacity.
- Sustained high load to establish sustainable throughput.
- Partial or complete consumer outage.
- Elevated dependency latency or rate limiting.
- Hot partitions or expensive message types.
- Retry storms or poison messages.
- Autoscaler scale-out and scale-in.
- Mid-processing worker restarts.
- Delayed or lost broker/collector metrics.

### Acceptance criteria

- Arrival/completion metrics are accurate and share matching semantics.
- Backlogs stay within approved safe bounds.
- Oldest message age and deadline success meet SLOs.
- Consumer capacity suffices under normal load and failure scenarios.
- Retries do not amplify incidents uncontrollably.
- DLQs have alerts, owners, and triage workflows.
- Autoscaling stays within downstream quotas.
- Scale-in neither drops nor duplicates side effects.
- Backlogs drain within target recovery times after bursts.
- Runbooks enable on-call engineers to pinpoint bottlenecks and act properly.

### Backlog drain test

Build a known backlog in a test environment and measure:

- Time until oldest age drops.
- Completion rate with zero new arrivals.
- Net drain rate alongside continued arrivals.
- Resource consumption and dependency load.
- Error/retry rates during draining.
- Time to return to baseline.

Never use production data or live traffic to induce side effects without explicit approval. Use synthetic messages or test tenants with thorough cleanup.

## 15. Example: growing backlog in payment workers

Suppose a payment worker receives an average of 500 messages/second and completes 520 messages/second. During a promotion, arrivals jump to 900 messages/second while completions drop to 700 messages/second. The backlog grows by roughly 200 messages/second.

After 5 minutes, backlog increases by about 60,000 messages. Oldest age exceeds 90 seconds against an SLO requiring 99% of payment operations to finish within 2 minutes.

The on-call team investigates:

1. Dashboards confirm rising arrivals, lagging completions, and climbing oldest age.
2. Per-partition breakdowns reveal one hot partition holds most of the backlog.
3. Payment worker traces show rising provider call latency and retry rates.
4. Provider metrics show quotas nearing exhaustion; adding consumers now would worsen errors.
5. The team reduces retry concurrency, applies backoff with jitter, and throttles producers for non-critical work.
6. Once the provider stabilizes, they gradually scale consumers within quota bounds.
7. Completion rate overtakes arrival rate, backlog shrinks, and oldest age returns below thresholds.
8. They reconcile payment operations, confirm idempotency, and update the incident record.

This illustrates why scaling consumers is not always the right response. Identify the bottleneck and verify dependency capacity before raising concurrency.

## 16. Evidence required in Operational Readiness Review

ORR must confirm asynchronous flows can be observed, forecasted, and recovered under load spikes or consumer/dependency degradation.

| Evidence | What to verify |
|---|---|
| Queue inventory | Queues/topics, owners, producers, consumers, and business functions |
| SLIs/SLOs | Completion deadlines, success rates, and latency objectives |
| Metric definitions | Queue depth, backlog, oldest age, and arrival/completion semantics |
| Capacity tests | Sustainable throughput, burst handling, and drain times |
| Consumer design | Concurrency, partitions, in-flight limits, and dependency budgets |
| Retry/DLQ policy | Retryable/terminal errors, backoff, max attempts, and replays |
| Backpressure policy | Producer rate limits, quotas, priority, and load shedding |
| Autoscaling policy | Signals, min/max, cooldowns, and downstream limits |
| Dashboards/alerts | Growth rates, age, lag, completion gaps, and actionable alerts |
| Runbooks | Investigating backlogs, stuck messages, dependencies, and recovery |
| Failure rehearsals | Consumer outages, dependency slowdowns, retry storms, and drains |
| Ownership | Owners for queues, consumers, dependencies, and change approvers |

### ORR questions

- Do SLIs measure end-to-end business completion or only consumer execution?
- Are queue depth and oldest message age defined cleanly per broker semantics?
- Do arrival and completion rates cover identical scopes and work types?
- Can backlog growth and drain time be estimated?
- Has consumer capacity been tested against realistic dependencies?
- Are hot partitions, retries, redeliveries, and DLQs monitored?
- Is autoscaling capped by quotas and downstream capacity?
- Does backpressure protect the system when consumers fall behind?
- Do alerts have owners, runbooks, and resolution criteria?
- Has on-call rehearsed clearing backlogs and verifying business outcomes?

Having only a queue depth dashboard without oldest age, completion rates, or deadline success fails to give ORR adequate evidence of business latency in asynchronous flows.

## 17. Pre-handover checklist

Before signing off on queue and consumer monitoring readiness:

- [ ] Queues/topics, producers, consumers, owners, and work types are inventoried.
- [ ] SLIs/SLOs reflect business completion times and deadlines.
- [ ] Queue depth, backlog, in-flight, retry, and DLQ semantics are unambiguous.
- [ ] Oldest message age is measured and sliced appropriately.
- [ ] Arrival, accepted, retry, and successful completion rates are distinguished.
- [ ] Backlog growth rate and estimated drain time are displayed.
- [ ] Processing duration and queue wait time are measured separately.
- [ ] Metrics break down by queue, partition, consumer, and priority.
- [ ] Consumer capacity and downstream dependency limits are verified.
- [ ] Retry/backoff, idempotency, DLQ, and replay policies are confirmed.
- [ ] Backpressure, quotas, and load shedding have owners and thresholds.
- [ ] Autoscaling defines min/max, cooldowns, partitions, and dependency budgets.
- [ ] Scale-in drains messages safely and handles redeliveries cleanly.
- [ ] Dashboards and alerts link to runbooks, owners, and resolution criteria.
- [ ] Bursts, consumer outages, dependency slowdowns, and backlog drains are tested.
- [ ] Evidence, gaps, and accountable owners are documented in ORR.

## Conclusion

Queue depth shows pending work per broker semantics; oldest message age reveals how long the oldest job has waited; arrival and completion rates show whether the system is building or clearing backlogs; processing duration and end-to-end latency show how long users wait for results.

When metrics share consistent scopes, link to SLIs/SLOs, and break down by queue, partition, consumer, and dependency, operations can catch imbalances early. Capacity tests, retry policies, backpressure, autoscaling, and runbooks keep backlog recovery controlled. Key ORR evidence proves the system absorbs load, finishes work within deadlines, and clears backlogs without losing or duplicating business side effects.

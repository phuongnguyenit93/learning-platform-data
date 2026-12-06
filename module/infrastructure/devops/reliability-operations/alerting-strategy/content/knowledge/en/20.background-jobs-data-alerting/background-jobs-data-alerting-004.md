# Monitoring Queue Depth, Message Age, and Processing Rate

A queue buffers work between where tasks are created and where they are executed. It absorbs traffic bursts, decouples producer and consumer lifecycles, and allows retries on transient failures. However, queues can also hide system degradation: APIs continue returning success because requests were enqueued, while background work piles up for minutes or hours.

Under the alerting strategy of `DEVOPS_ALERTING_STRATEGY`, background job monitoring must answer three questions: how much work is waiting, how long has the oldest work been waiting, and is the system completing work faster or slower than it arrives? These three views complement one another. Queue depth shows backlog size, message age shows the delay work is experiencing, and processing rate reveals real capacity and backlog direction. Combining them with completion-time or data-freshness SLOs allows on-call teams to detect incidents before queues become user-impacting bottlenecks.

## 1. Understanding the three core signals

### Queue depth

Queue depth is the number of messages or jobs sitting in a queue state at a point in time. Depending on the system, metrics may count separately:

- **Ready / pending:** messages ready but not yet picked up by a consumer.
- **In-flight / unacknowledged:** messages delivered to a consumer but not yet acknowledged as complete.
- **Delayed / scheduled:** messages waiting until a scheduled execution time or retry backoff expires.
- **Dead-letter queue (DLQ):** messages that exceeded retry policies or cannot be processed normally.

Do not add these states mechanically. Some brokers report queue depth as ready messages only; others include in-flight messages. Dashboards must state definitions clearly and avoid double counting. With log-based brokers like Kafka, consumer lag is typically the offset difference between the latest offset and the consumer's committed offset; it is not strictly identical to ready message count in a traditional queue.

High queue depth can be normal when a producer just emitted a large batch and consumers are processing at expected speed. Low queue depth is not guaranteed to be safe either: a single stuck message in a FIFO queue can block an important transaction. Do not use one static depth threshold across every service.

### Message age

Message age measures the elapsed time from a message timestamp to the observation time. Agree on which timestamp is being measured:

| Age type | Start point | Question answered |
| --- | --- | --- |
| Queue waiting age | Time the broker received the message or marked it ready | How long has the message waited in the queue? |
| Event age / data age | Time the business event or source record was created | How old is the data when it reaches processing? |
| Processing duration | Time the consumer started processing | How long does one processing attempt take? |
| End-to-end latency | Time work was created until final completion | How long do users or downstream systems wait in total? |

These metrics cannot substitute for each other. A message newly placed into a queue has near-zero queue waiting age, yet its event age may already be huge if the producer sent data late. A fast consumer facing a large backlog can still leave messages waiting long before pickup. When measuring a data freshness SLO, event age or end-to-end latency is usually needed; when investigating consumer capacity, queue waiting age and processing duration are more useful.

For FIFO queues, the age of the oldest ready message is usually straightforward. For partitioned queues, examine maximum age or percentiles per partition and consumer group; a hot partition can be hidden by a system-wide average. In Kafka, supplement offset lag with the age of unprocessed records or timestamp lag if business requirements are time-based.

Producer and consumer clocks can skew. If calculating age from a producer-supplied timestamp, synchronize clocks, check for future timestamps, and distinguish business creation time from publish time. If the broker provides a reliable receive timestamp, use it to measure queue waiting age. Never silently treat missing or invalid timestamps as zero age.

### Arrival and processing rate

Processing rate should reflect successfully completed jobs per unit of time, such as messages/minute or jobs/second. Distinguish among these events:

- **Enqueued / published rate:** messages pushed into the system per interval.
- **Delivered / dequeued rate:** messages handed to consumers by the broker.
- **Started rate:** jobs that began running.
- **Successful completion rate:** jobs completed successfully and acknowledged or committed.
- **Retry / failure rate:** processing attempts failed or scheduled for retry.

Do not use delivered rate as processing rate. Consumers can pull many messages and then fail, time out, or crash before acknowledging. When measuring real capacity, count successful completions per the business definition. If a job spans multiple steps, count final completion once rather than incrementing counters on each retry.

Compare arrival rate \(\lambda\) with successful completion rate \(\mu\):

- If \(\mu > \lambda\) over a stable interval, the system has capacity for incoming work and can shrink existing backlog.
- If \(\mu = \lambda\), the existing backlog will not shrink significantly; the system is barely keeping pace with arrivals.
- If \(\mu < \lambda\), the backlog tends to grow. Sustained imbalance drives up message age and can breach SLOs.

Rates must use the same units and scope. Comparing 100 jobs/second on one queue with 100 jobs/minute system-wide is wrong. When job types vary widely in cost, raw message counts can misrepresent capacity. Complement counts with processing duration, job weights, or per-task-type throughput.

## 2. Reading the three signals together

Each signal captures only part of the picture. The table below helps distinguish common patterns:

| Queue depth | Message age | Processing rate vs. arrival rate | Interpretation and what to check |
| --- | --- | --- | --- |
| High | Rising | Processing lower than arrival | Backlog is accumulating; check consumers, dependencies, concurrency, and retry errors |
| High | Stable or falling | Processing higher than arrival | Likely draining a batch backlog; estimate drain time and watch SLOs |
| Low | High | Processing near 0 | Possible stuck message, hot partition, poison message, or consumers not receiving work |
| Low | Low | Processing equals arrival | System may be healthy; confirm no other queues or jobs are being missed |
| Rising | Low | Processing higher than arrival | Possible new burst; observe growth rate and absorption capacity in the next window |
| Flat | Rising | Processing low or absent | Old messages not progressing; check in-flight, stuck consumers, and retry loops |

For example, a queue holds 50,000 messages, yet consumers complete 8,000 messages/minute while producers send only 5,000 messages/minute. The backlog shrinks by roughly 3,000 messages/minute. That can represent healthy recovery from a load spike, provided message age and completion times are trending back toward target. Conversely, a queue with only 20 messages where the oldest has waited 40 minutes can be a severe incident if those messages are payment orders with a 2-minute deadline.

## 3. Estimating backlog drain time

Let:

- \(B\): number of jobs currently in the backlog.
- \(\lambda\): arrival rate of new work.
- \(\mu\): successful consumer completion rate.

When rates are relatively steady and \(\mu > \lambda\), estimated time to drain the backlog while still accepting new work is:

\[
T_{drain} \approx \frac{B}{\mu - \lambda}
\]

If \(\mu \leq \lambda\), the backlog cannot drain on its own under current conditions. Either arrival rate must fall, processing capacity must rise, or job scheduling must change. If producers pause completely, time to clear the current backlog approximates \(B/\mu\), though that assumes no live incoming traffic.

For example, the backlog has 12,000 jobs, producers send 1,200 jobs/minute, and consumers complete 1,600 jobs/minute. Net excess capacity is 400 jobs/minute, so returning near empty takes about 30 minutes if both rates hold steady. Calculating \(12,000/1,600 = 7.5\) minutes assumes zero new arrivals and is overly optimistic for a live system.

This is only an operational estimate. Actual drain time shifts when job costs vary, consumers scale up/down, retries occur, partitions skew, or dependencies hit limits. Dashboards should display backlog, arrival rate, successful processing rate, and estimated drain time, while stating the formula and assumptions.

### Relation to Little's Law

In a steady-state system with consistent measurement boundaries and time units, Little's Law states:

\[
L = \lambda W
\]

Where \(L\) is the average number of jobs in the system, \(\lambda\) is average throughput, and \(W\) is average time a job spends in the system. This serves as a sanity check for dashboards: if the system completes 100 jobs/second and holds an average of 2,000 jobs, average residence time is roughly 20 seconds.

Little's Law assumes steady state over the measurement interval and metrics covering the same scope. When backlog is climbing rapidly, traffic is bursty, or jobs hang indefinitely, do not use this average to infer oldest-message age. It does not replace percentile measurements or oldest-message age.

## 4. Choosing SLIs and SLOs for background jobs

Not all queues share the same objective. An email-sending pipeline may tolerate minutes of lag; an inventory-update or fraud-check pipeline may need processing in seconds. Define targets from user or downstream commitments:

- **Timeliness:** fraction of jobs completed within a deadline from creation or receipt.
- **Freshness:** age of data when reaching the consuming system or upon publication.
- **Completion:** fraction of jobs completing successfully within the defined window.
- **Correctness:** fraction of jobs completing with valid outcomes, not merely acknowledged.
- **Durability:** acknowledged published work is not lost if a broker or consumer fails.

An SLO example for an asynchronous payment queue might be: 99% of tasks complete within 2 minutes of creation; 99.9% complete successfully within 24 hours, excluding requests validly canceled per business rules. For a data pipeline: 99% of partitions have their latest watermark lag no more than 10 minutes behind event time.

Define start and end points clearly. "Message received by consumer" is not "job completed." For long-running tasks, use heartbeats or progress states to distinguish validly running jobs from hung jobs. For retried jobs, completion SLOs should measure through final completion, not only the first attempt.

Measure age where it matches the commitment. If the commitment is for data to reach the warehouse within 15 minutes of event occurrence, broker queue waiting age is insufficient. Measure end-to-end event age at the warehouse or pipeline watermark. If the commitment is for workers to start processing orders within 30 seconds, queue waiting age can be a direct SLI.

## 5. Designing metrics and dashboards

A practical metric set should cover these groups:

| Group | Suggested metrics | Metric type | Purpose |
| --- | --- | --- | --- |
| Backlog | `queue_messages_ready`, `queue_messages_in_flight` | Gauge | Messages waiting and currently being processed |
| Age | `queue_oldest_message_age_seconds` | Gauge | Age of the oldest ready message |
| Arrival | `queue_messages_enqueued_total` | Counter | Total messages published |
| Completion | `queue_messages_completed_total` | Counter | Total jobs completed successfully |
| Failure | `queue_messages_failed_total`, `queue_messages_retried_total` | Counter | Errors and retry counts |
| Dead letter | `queue_messages_dead_lettered_total` | Counter | Work moved to DLQ |
| Processing time | `queue_processing_duration_seconds` | Histogram | Processing time per attempt or job per chosen definition |
| Consumer health | `queue_consumer_active`, `queue_consumer_in_flight` | Gauge | Active consumers and jobs currently held |
| Partition lag | `queue_partition_lag`, `queue_partition_oldest_age_seconds` | Gauge | Detect lagging partitions or consumer groups |

These metric names are illustrative; real adapters and exporters may differ. Document which metrics are per-queue, per-partition, per-consumer, or service-wide aggregates. Counters must increase monotonically and be queried with `rate()` or `increase()`; gauges represent state at scrape time and must not be wrapped in counter-style `rate()`.

Prefer labels like `service`, `queue`, `environment`, `region`, `consumer_group`, and `priority` when operationally valuable. Avoid high-cardinality labels such as `message_id`, `user_id`, `order_id`, `request_id`, or message payloads. Individual identifiers belong in access-controlled logs or traces.

Dashboards for each critical queue should display:

1. Queue depth split across ready, in-flight, delayed, and DLQ states.
2. Oldest message age and age percentiles if a suitable distribution exists.
3. Arrival rate, successful processing rate, failure rate, and retry rate in the same time unit.
4. Processing duration p50/p95/p99 and active consumer count.
5. Backlog growth rate and estimated time to drain.
6. Breakdown by partition, priority, or job type to spot hot spots.
7. SLO or business deadline reference lines showing the gap between current state and target.

Do not draw only a queue depth graph. Place charts on a shared timeline so the on-call engineer sees when arrivals spike, processing drops, age climbs, and consumers change. Provide links to logs, traces, runbooks, and DLQ management pages.

## 6. Illustrative PromQL queries

Assuming the exporter emits metrics matching the illustrative names above, these queries show how to compute rates and detect backlogs:

```promql
# Ready messages by queue
sum by (service, queue) (
  queue_messages_ready{environment="production"}
)
```

```promql
# Message arrival rate over 5 minutes
sum by (service, queue) (
  rate(queue_messages_enqueued_total{environment="production"}[5m])
)
```

```promql
# Successful job completion rate over 5 minutes
sum by (service, queue) (
  rate(queue_messages_completed_total{environment="production"}[5m])
)
```

```promql
# Oldest ready message age by queue
max by (service, queue) (
  queue_oldest_message_age_seconds{environment="production"}
)
```

```promql
# p95 processing duration computed from histogram buckets
histogram_quantile(
  0.95,
  sum by (le, service, queue) (
    rate(queue_processing_duration_seconds_bucket{environment="production"}[5m])
  )
)
```

```promql
# Net rate of arrivals minus completions; positive means backlog is growing
sum by (service, queue) (
  rate(queue_messages_enqueued_total{environment="production"}[10m])
)
-
sum by (service, queue) (
  rate(queue_messages_completed_total{environment="production"}[10m])
)
```

Adjust queries to match real labels and exporter semantics. If completion counters lack the same `service` and `queue` labels as enqueue counters, normalize labels before subtracting. When a queue receives no messages, some exporters emit no series; dashboards should handle missing data separately rather than treating "no series" as zero without checking scrape health.

## 7. Setting thresholds and actionable alerts

### Alerting on message age

This is usually the signal closest to user impact. Pick thresholds based on job deadlines or SLOs. If 99% of jobs must complete within 2 minutes, alert when oldest message age crosses a threshold below or near the deadline so time remains to act. Levels can be split:

- **Warning:** age exceeds the warning budget for several minutes; create a ticket or notify the service owner.
- **Page:** age crosses a critical deadline, or overdue job ratio rises on a core journey; wake the on-call team.
- **Critical:** queue age rises continuously, completions stop, or essential tasks halt; trigger the corresponding incident process.

Never apply one 5-minute threshold to every queue. Batch marketing emails and payment confirmations have different deadlines. Account for schedules, peak hours, maintenance windows, legitimate upstream latency, and job priority.

### Alerting on backlog and growth rate

Queue depth is useful when combined with sustained growth or estimated drain time. Alerting whenever depth passes a static number can page on every valid batch. A sound rule should require:

1. Backlog exceeds capacity or a calibrated threshold.
2. Arrival rate exceeds completion rate over a sufficiently long window.
3. Message age or estimated time to drain is approaching the SLO.

All three conditions do not need to live in a single alert. You can build a forecast alert for growing backlog to file an early ticket, and an age-past-deadline alert to page. What matters is that every alert has meaning, an owner, and a concrete action.

### Alerting on errors, retries, and DLQs

Retry spikes can drive up load without increasing completed jobs. Poison messages can cause the same job to fail repeatedly, occupying workers and triggering a retry storm. Rising DLQs indicate work has left the normal path; alert on meaningful rates or counts with job type and owner included. Never automatically replay an entire DLQ before knowing the root cause and verifying consumer idempotency.

### Illustrative Prometheus alert rules

The example below illustrates two independent alerts: message age exceeding deadline and significant sustained backlog growth.

```yaml
groups:
  - name: background-queue-alerts
    rules:
      - alert: BackgroundQueueOldestMessageTooOld
        expr: |
          max by (service, queue) (
            queue_oldest_message_age_seconds{environment="production"}
          ) > 300
        for: 2m
        labels:
          severity: page
          team: data-platform
        annotations:
          summary: "Queue messages have waited too long"
          description: "Check backlog, consumer health, and dependencies for queue {{ $labels.queue }}."
          runbook_url: "https://runbooks.example.invalid/background-queues/age"

      - alert: BackgroundQueueBacklogGrowing
        expr: |
          (
            sum by (service, queue) (
              rate(queue_messages_enqueued_total{environment="production"}[10m])
            )
            >
            sum by (service, queue) (
              rate(queue_messages_completed_total{environment="production"}[10m])
            )
          )
          and
          (
            sum by (service, queue) (
              queue_messages_ready{environment="production"}
            ) > 10000
          )
        for: 10m
        labels:
          severity: warning
          team: data-platform
        annotations:
          summary: "Backlog growing continuously"
          description: "Arrival rate exceeds completion rate and queue holds a large backlog; estimate drain time."
          runbook_url: "https://runbooks.example.invalid/background-queues/backlog"
```

The values `300` seconds, `10,000` messages, and `for` durations are examples only. Replace them using actual SLOs, normal throughput, batch sizes, and measured service capacity. `team` and `severity` labels must match real routing conventions. The `.example.invalid` URL is a placeholder; replace it with a maintained runbook. If a queue serves multiple priorities, consider separate alerts for high-priority queues so low-priority job backlogs do not obscure urgent work.

## 8. Investigating rising backlogs or aging messages

When alerted, responders should move from impact to scope before isolating root cause.

### Step 1: Identify affected queues and jobs

- Which queue, service, consumer group, and environment are alerting?
- What job type and priority are involved, and roughly when were they created?
- Are any business deadlines or users impacted?
- Is the age metric queue waiting age or event age? Are metrics reporting valid data?
- Is a single queue growing or multiple queues together? One partition or all partitions?

Inspect representative sample messages or traces without exposing sensitive data. If a single job type is impacted, prioritize investigating the corresponding producer, schema, or handler. If multiple queues sharing a dependency degrade together, inspect the database, downstream API, network, or broker.

### Step 2: Compare arrivals, completions, and errors

Plot arrival rate, successful completion rate, failure rate, and retry rate over the same window. Check whether the backlog is growing or shrinking. If arrivals spiked suddenly, determine whether it is a campaign, batch, replay, or abnormal producer loop. If completions dropped, check active consumers, processing duration, in-flight count, and dependency health.

Do not check CPU alone. Workers can appear idle while waiting on database connections, concurrency caps, expired credentials, or a blocked downstream call. Conversely, high CPU can result from a retry loop reprocessing the same message repeatedly.

### Step 3: Check consumers and dependencies

- Are consumers running and still holding partition/lease assignments?
- Was there a deployment, config change, autoscaling event, or restart near onset?
- Does worker count align with connection limits, quotas, and downstream capacity?
- Did processing p95/p99 rise? Are there timeouts, lock contention, or thread starvation?
- Is there a hot partition, oversized message, or abnormally slow job type?
- Is the broker throttling, constantly rebalancing, under storage pressure, or seeing publish/ack errors?

In partitioned systems, scaling consumers beyond the partition count may not raise throughput. With competing consumers, excessive concurrency can overload the database, slowing every worker and cutting total throughput. Concurrency adjustments must be guided by downstream limits and measurements.

### Step 4: Inspect retries, poison messages, and DLQs

A repeatedly failing message can consume resources or block a FIFO queue. Inspect retry counts, error reasons, backoff, retry limits, and dead-letter policies. Distinguish transient errors like timeouts from permanent errors like invalid schemas. Unbounded or overly fast retries can amplify an ongoing dependency outage.

If isolating a poison message, follow DLQ policy and preserve enough metadata for investigation. Before replaying, confirm handler idempotency, ordering requirements, side effects, and duplicate risks. Replay in bounded batches with a fast stop mechanism if errors return.

### Step 5: Recover and verify

After remediation, confirm simultaneously that backlog is shrinking, oldest age is falling, successful processing rate stays above arrival rate for a sustained period, retry/DLQ counts stop rising, and SLOs return to safe territory. Never close an incident merely because queue depth dips temporarily; consumers may have stopped pulling or producers may be interrupted. Verify producers are active, new work is completing, and no messages were lost.

## 9. Common causes and initial responses

| Cause | Typical signs | Initial action |
| --- | --- | --- |
| Producer burst or oversized batch | Arrival rate spikes suddenly, depth climbs while consumers remain healthy | Check batch schedule, rate-limit publishing, split batches, or adjust schedule if allowed |
| Consumer stopped or crash-looping | Completions near 0, in-flight low or erratic, age rises | Check deployments, logs, health checks, credentials, and broker connectivity |
| Downstream slow or failing | Processing duration and retries rise, multiple queues sharing dependency affected | Check dependency, apply backpressure/circuit breaker per runbook, and reduce concurrency if overloading |
| Concurrency too low | Consumers healthy yet throughput low, spare resource headroom | Step up workers carefully if partitions, connection pools, and downstream allow |
| Concurrency too high | CPU, connections, or downstream quotas saturated; timeouts climb | Lower concurrency to safe levels, check limits, and tune autoscaling |
| Poison message | One message or partition has very high age, identical error repeating | Quarantine per policy, route to DLQ, and investigate payload/handler |
| Hot or skewed partition | Aggregate lag looks acceptable while one partition shows high age | Check key distribution, partition assignment, and skewed work |
| Retry storm | Retry rate surges without matching rise in completions | Enforce jittered backoff, cap retries, break loops, and protect dependencies |
| Broker or network degradation | Publish/ack latency rises, multiple consumers fail together | Check broker, network, quotas, and affected region; fail over per contingency plan if available |
| Overdue job or misconfigured schedule | Messages arrive late periodically, age spikes at a fixed time | Check scheduler, time zones, watermarks, and upstream inputs |

## 10. Scaling capacity without creating new incidents

When backlogs grow, adding consumers is the obvious instinct but not always the right move. Effective capacity is bounded by partition counts, worker resources, connection pools, quotas, and downstream speed. Scale incrementally and watch completion rate, processing duration, errors, and downstream load after each change.

Common techniques:

- **Backlog- and age-based autoscaling:** scale on queue depth per worker, oldest age, or estimated drain time. Set min/max replicas, cooldowns, and scale-rate limits to prevent oscillation.
- **Backpressure:** slow producers or throttle publishing when consumers cannot keep up instead of letting backlogs grow without bound.
- **Bounded concurrency:** size concurrent workers to downstream capacity and job characteristics; do not exceed partition counts or quotas.
- **Batching:** group batchable operations to cut overhead while capping batch size and wait time so age SLOs stay safe.
- **Work prioritization:** isolate queues or reserve capacity for urgent jobs so low-priority batches do not starve them. Monitor low-priority queue starvation.
- **Controlled retries:** exponential backoff with jitter, retry caps, and DLQs for unrecoverable errors.
- **Handler optimization:** reduce repeated queries, add proper indexes, use idempotency keys, and eliminate unnecessary work.

Autoscaling solely on queue depth can scale too late when a backlog is already huge, or scale uselessly when the bottleneck is the database. Scaling on age aligns better with deadlines, though it can be overly sensitive to one outlier message; combine it with backlog, throughput, and downstream health. For partitioned logs, useful consumer count is typically capped by assigned partitions.

## 11. Testing the monitoring and alerting pipeline

Successfully scraping a metric does not prove alerting works. Test data, rules, routing, and responder actionability together.

| Scenario | Safe way to test | What to confirm |
| --- | --- | --- |
| Valid burst | Publish a controlled test batch in staging | Depth climbs then drains; no page fires if age and SLO remain safe |
| Producer faster than consumer | Throttle consumer or raise arrivals in a controlled test | Backlog growth is detected; drain estimate reflects trend accurately |
| Consumer stopped | Stop test workers or sever broker connection in staging | Completions drop, age climbs, routes to right team with runbook |
| Slow consumer | Inject controlled processing delay | Processing p95 rises and age or deadline alert fires on time |
| Poison message | Send an invalid test payload with a test identifier | Bounded retries, message lands in DLQ, notification includes investigative context |
| Hot partition | Concentrate test keys onto a single partition | Dashboard exposes per-partition lag/age skew |
| Retry storm | Simulate dependency failure and inspect backoff | Retries use jitter, avoiding unbounded load amplification |
| Missing metric data | Stop scrape/exporter in test environment | Missing-telemetry alert fires; missing series is never interpreted as an empty queue |
| Backlog recovery | Restore workers and observe draining | Age, depth, and estimated drain move together toward target; no messages lost |

Tag test data so it can be excluded from production SLOs if required by policy. Never inject load or stop consumers in production without an approved procedure. Test default routes, acknowledgement timeouts, escalations, and runbook links. After changing metric names, exporters, queue topologies, or consumer groups, verify dashboards and rules still match the new schema.

Track operational metrics of the alerting system itself: ratio of actionable pages, time from alert to acknowledgement, alerts lacking owners, failed escalations, and pages caused by legitimate bursts. If a queue depth alert fires frequently while age stays low and backlogs drain quickly, recalibrate thresholds or downgrade it to a tracking notification. If age SLOs are breached without paging, inspect metrics, `for` windows, routes, and thresholds.

## 12. End-to-end example: order-processing pipeline falling behind

A pipeline receives order-creation events and passes them to workers updating inventory. The SLO specifies that 99% of events must be processed within 5 minutes of receipt. During peak hours, the dashboard shows:

| Metric | Before load increase | During incident |
| --- | ---: | ---: |
| Arrival rate | 700 jobs/min | 1,200 jobs/min |
| Successful processing rate | 720 jobs/min | 900 jobs/min |
| Ready backlog | 1,500 jobs | 12,000 jobs |
| Oldest queue age | 40 seconds | 8 minutes |
| Retry rate | Low and steady | 4x increase |

Oldest message age has already exceeded the 5-minute SLO. Arrival rate also exceeds completion rate by 300 jobs/minute, so the backlog keeps growing. This warrants a page because inventory data may fail to reflect new orders and the system is breaching its processing-time target.

The on-call engineer verifies impact scope, checks logs and traces, and discovers workers spend most of their time waiting on database connections. A recent deployment increased the number of queries per job. The team lowers concurrency to a level the database can handle, rolls back the offending change, and optimizes the query per the runbook. Once the dependency stabilizes, the team gradually increases workers while watching throughput.

Suppose post-recovery completion rate reaches 1,600 jobs/minute while arrivals stay at 1,200 jobs/minute. With a 12,000-job backlog, excess capacity is 400 jobs/minute; estimated drain time is about 30 minutes. The team watches oldest message age, not just depth shrinking. Only when age returns below threshold, the 5-minute completion ratio recovers, retry rates stabilize, and the backlog continues falling does the Incident Commander lower severity or close the incident per procedure.

Merely cranking up worker count without checking the database would have kept overloading connection pools and prolonged the incident. Looking only at queue depth might have led the team to blame the 12,000-job size while missing that consumers were running slowly. Combining depth, age, and successful processing rate pins down backlog size, delay, and resolution capacity together.

## 13. Operational checklist

- [ ] Ready, in-flight, delayed, and DLQ are distinguished; dashboards state how queue depth is calculated.
- [ ] Queue waiting age, event age, processing duration, and end-to-end latency are clearly defined.
- [ ] Arrival rate and successful completion rate are measured in matching units and scope.
- [ ] Retries, failures, deliveries, and completions are separated to avoid misjudging throughput.
- [ ] SLOs specify start point, end point, deadline, and retry counting rules.
- [ ] Alert thresholds reflect SLOs, normal load, and responder reaction time.
- [ ] Backlog growth, oldest age, processing rate, and estimated time to drain can be viewed together.
- [ ] Dashboards break down by queue, priority, consumer group, and partition where needed.
- [ ] Retries use backoff, jitter, attempt caps, and DLQ policies; replays are controlled.
- [ ] Autoscaling and concurrency respect broker, partition, and downstream limits.
- [ ] Runbooks cover scope identification, consumer/dependency checks, load shedding, DLQ handling, and recovery verification.
- [ ] Alert rules, routing, acknowledgement, escalation, telemetry loss, and backlog recovery are tested.
- [ ] Service owners are assigned to review metrics, SLOs, thresholds, and runbooks when topology changes.

Monitoring queue depth, message age, and processing rate lets operations see pending volume, the delay borne by users or downstream systems, and actual worker capacity. A reliable system does more than keep queue depth low; it finishes the right work within committed deadlines, detects early when processing cannot keep up, and gives responders enough context to recover without overloading other dependencies.

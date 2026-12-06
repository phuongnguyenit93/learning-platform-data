# Distinguishing Transient Accumulation from Unrecoverable Queues

A rapidly growing queue is not necessarily an incident. After a traffic spike, a large batch, or brief dependency slowness, pending messages can climb and then fall back down as workers catch up. Conversely, a small queue can still be a severe incident if critical messages are stuck, consumers are not making progress, data is about to expire, or work cannot finish before its deadline.

In `DEVOPS_ALERTING_STRATEGY`, alerting for background tasks must reflect the ability to finish work on time and safely. This lesson explains how to distinguish a temporary backlog from a backlog that has lost its ability to self-recover by tracking message arrival rate, processing rate, queue depth, oldest-message age, consumer progress, retries, dead-letter queues, and business deadlines. The goal is to avoid paging solely on transient queue spikes while catching early when a queue is building up beyond its ability to drain on time or faces data loss risk.

## Expected outcomes

After this lesson, you can:

- Distinguish temporary backlog growth from a stuck queue or one that cannot finish before its deadline.
- Read queue depth, enqueue rate, completion rate, and oldest-message age together.
- Estimate drain rate and the time needed to clear a backlog under current load conditions.
- Recognize stalled consumers, failing dependencies, poison messages, retry loops, and skewed partitions.
- Assess deadlines, retention, ordering, and business impact when messages are delayed.
- Design alerts around SLOs and recovery capability rather than static queue depth thresholds alone.
- Choose the appropriate response tier: dashboard, ticket, warning, or page.
- Test alerts against short bursts, sustained backlogs, stopped consumers, dependency failures, and rising DLQs.

## 1. High queue depth alone is not enough to declare an incident

### A backlog is unfinished work

A backlog is the count of messages or jobs accepted into the system that have not yet finished processing. A queue can build a backlog because:

- Traffic arrives in bursts, such as batch imports, report runs, or sales campaigns.
- Producer rate temporarily exceeds consumer rate.
- Workers just restarted or autoscaling needs time to add capacity.
- Slow dependencies make each job take longer.
- A group of messages requires heavier processing than usual.
- Consumer concurrency is capped to protect downstream databases or APIs.

Backlogs are not always bad. A queue absorbs bursts and smooths load for downstream systems. What matters is whether the backlog clears fast enough to meet deadlines.

### Distinguishing three operational states

| State | Signs | Meaning |
|---|---|---|
| Transient accumulation | Queue depth rises during a burst, consumers keep completing jobs, oldest age stays low, and backlog starts shrinking after the burst | System is absorbing load; monitoring alone may suffice |
| Sustained yet recoverable backlog | Queue remains elevated, completion rate exceeds arrival rate, estimated drain time falls inside deadline | Watch closely and consider controlled capacity scaling |
| Unrecoverable queue | Backlog grows continuously or fails to shrink, oldest age crosses deadline, completions stay near 0 or below arrivals persistently, retries/DLQ rise, or messages approach retention | Needs investigation and escalation; intervention may be required |

A queue with 100,000 messages can still recover if consumers process fast and enough deadline margin remains. A queue with just 3 messages can be critical if all three are payment orders or data-control jobs stuck indefinitely.

### Defining "unrecoverable" by completion capability

Operationally, "unrecoverable" does not necessarily mean every message is permanently lost. It usually means the system cannot clear the backlog within acceptable time or retention limits on its own without intervention such as restoring a dependency, fixing consumers, quarantining poison messages, or replaying data.

Distinguish among:

- **Slow yet on time:** backlog will drain and messages still finish before deadlines.
- **At risk of missing deadline:** current drain rate is insufficient; capacity must rise or arrivals must slow.
- **Stuck:** zero forward progress; consumers are neither pulling nor acknowledging messages.
- **Unable to process automatically:** messages fail repeatedly, land in DLQs, or require manual data/workflow fixes.
- **Unrecoverable data:** messages were dropped, expired past retention, or left in an irreconcilable state. This requires a dedicated high-severity procedure.

## 2. Measuring the necessary signals

Using queue depth alone leads to alerts lacking context. Combine at least four signal groups: pending work volume, arrival rate, completion rate, and oldest pending work age.

### Queue depth and message states

Depending on the technology, distinguish:

- **Ready / visible:** messages waiting for a consumer to pick up.
- **Unacked / in-flight:** messages delivered to a consumer but not yet acknowledged or completed.
- **Delayed / scheduled:** messages held back by a schedule or retry policy.
- **Dead-letter:** messages that exceeded max attempts or were rejected per policy.
- **Consumer lag:** offset gap between producer position and consumer position in a stream/partition.

Do not sum these metrics arbitrarily. Some systems include in-flight messages in total queue depth; others report only ready messages. Understand broker semantics before comparing or summing numbers.

### Arrival rate and completion rate

- Arrival rate (λ): newly enqueued messages per unit of time.
- Completion rate (μ): successfully processed and completed messages per unit of time.

When μ exceeds λ over a stable window, the queue can shrink. When λ equals or exceeds μ persistently, the backlog continues growing or fails to shrink under current conditions.

Measure completions using business-completion events or successful acknowledgements matching the queue definition. Do not use message-delivery counts as completion rate if messages can retry or be rejected after pickup.

### Oldest-message age

Oldest-message age is the age of the oldest unfinished message. This signal usually ties much closer to business deadlines than queue depth does.

Examples:

- An email queue has 50,000 messages with an oldest age of 20 seconds and a 30-minute SLA: likely a normal burst.
- An order-confirmation queue has 12 messages with an oldest age of 18 minutes against a 5-minute deadline: needs immediate response.

Measure oldest age from enqueue time or due execution time. For retried messages, clarify whether the metric tracks original enqueue age or age since re-enqueue; resetting age on retry can hide work that has already waited far too long.

### Consumer health and progress

Track:

- Active consumers and consumers actively picking up work.
- Jobs currently processing / in-flight.
- Completion rate per consumer or partition.
- Processing duration p50/p95/p99.
- Restarts, crashes, rebalances, and lost leases/locks.
- Retry rate, nack/reject rate, and timeouts.
- DLQ message count and DLQ growth rate.
- Errors on dependencies called by consumers.

A live consumer process does not guarantee forward progress. A worker may still pass health checks while deadlocked, stuck on a full thread pool, or failing continuously on writes. Check actual completions and acknowledgements.

## 3. Calculating backlog drain capability

### Net growth rate

Over a representative measurement interval, backlog rate of change can be estimated as:

**Net growth rate = Arrival rate − Completion rate**

- If positive, the backlog is growing.
- If near 0, the queue is not shrinking appreciably.
- If negative, the queue is draining.

For example, producers send 80 messages/second while consumers complete 65 messages/second. Net backlog grows by roughly 15 messages/second. Over 10 minutes, the backlog grows by roughly 9,000 messages, before accounting for traffic variance.

### Estimating drain time

When completion rate exceeds arrival rate and other conditions remain relatively steady:

**Estimated drain time = Current backlog / (Completion rate − Arrival rate)**

Example:

- Current backlog: 18,000 messages.
- Arrival rate: 40 messages/second.
- Completion rate: 70 messages/second.
- Net drain capacity: 30 messages/second.
- Estimated drain time: 18,000 / 30 = 600 seconds, or 10 minutes.

With a 30-minute message deadline and a 2-minute oldest age, this backlog can recover under steady load.

If arrival rate is 80 messages/second while completion rate is only 70 messages/second, the denominator in the drain formula is zero or negative. There is no finite drain time at current capacity; the backlog continues climbing until arrivals drop or completions rise.

### Limits of the estimate

Drain time is only an approximate forecast. It assumes relatively steady arrivals and completions, uniform processing cost per message, and constant capacity. Estimates break down when:

- New messages are heavier to process than older ones.
- A partition or tenant is skewed.
- Consumer autoscaling is not ready or hits limits.
- Dependency latency or rate limits shift.
- Retries generate extra load.
- Prioritized batch jobs or competing schedules intervene.
- Old poison messages cannot complete automatically.

Calculate per queue/partition or uniform workload group. Compare forecasts against oldest age and real deadlines; never treat drain time alone as sole proof.

## 4. Recognizing transient backlogs

Transient accumulation typically shows these signs:

1. Arrival rate spikes abruptly from an expected cause, such as a batch or traffic burst.
2. Consumers remain active and completion rate rises in response.
3. Once the burst ends, completion rate exceeds arrival rate.
4. Queue depth peaks and then falls steadily.
5. Oldest-message age stays below the deadline or stabilizes.
6. Retries and DLQs do not spike abnormally.
7. Business SLIs continue to hold or remain on track to finish before deadline.

For example, thumbnail-generation jobs triple for 15 minutes after users upload photos in bulk. Queue depth jumps from 2,000 to 20,000, while consumers autoscale from 10 to 30 workers; completion rate reaches 1,500 jobs/minute once arrivals return to 500 jobs/minute. The backlog shrinks and oldest age remains under the 10-minute target. This is a burst absorbed as designed.

In this situation, a dashboard or warning suffices. Paging is warranted only if forecasts show a missed deadline, capacity fails to catch up, or other failure signs appear.

### Do not ignore bursts that can still cause harm

A burst still warrants a page if it causes:

- Critical work to miss deadlines.
- Queues to exceed retention before draining.
- Downstream dependencies to overload.
- Data to be processed twice or become inconsistent.
- High-priority queues to be starved by lower-priority work.

Legitimate traffic does not mean the system always has enough capacity to serve it. Evaluate outcomes and risks, not only what triggered the burst.

## 5. Recognizing stuck or unrecoverable queues

### Zero processing progress

Strong indicators:

- Queue depth stays flat or climbs over multiple windows.
- Completion rate stays near 0 despite ready messages in the queue.
- Consumers are down, crash-looping, or failing to pull messages.
- In-flight/unacked counts rise without acknowledgements.
- Consumer lag grows continuously.
- Oldest-message age climbs past deadlines.

A consumer can hang after pulling a message and before acknowledging it. In that case, ready depth can look low while in-flight stays high. Watching only ready depth misses the failure.

### Unrecovered dependencies

Consumers may run cleanly yet fail to finish because a dependency is unavailable:

- Database rejects connections or times out transactions.
- Downstream API rate-limits or returns persistent errors.
- Object storage rejects writes.
- DNS, networking, or credentials expired.
- Schema registry or service discovery is unreachable.

Retrying continuously while a dependency remains down adds load and prolongs recovery. Check retry backoff, circuit breakers, and concurrency caps before adding workers.

### Poison messages and retry loops

A poison message always fails due to malformed data, incompatible schema, or a deterministic processing bug. If the system retries immediately without caps, the same message occupies workers, causes starvation, or spins in a loop.

Signs:

- The same message ID or error signature repeats continuously.
- Retry count climbs rapidly without matching completions.
- One partition remains stuck at the exact same offset.
- DLQ grows steadily.
- Consumer logs repeat identical parse, validation, or deserialization errors.

Never delete messages or bypass validation just to lower queue depth. Follow policy for quarantining, DLQ routing, data repair, or controlled replay.

### Retention and deadlines turning backlogs unrecoverable

A finite-retention queue can drop older messages before consumers process them. When oldest age nears the retention limit, the system risks data loss even while the queue stays operational.

Compare:

- Oldest-message age.
- Remaining retention time.
- Business deadline.
- Projected drain time.
- Time needed to fix the root cause and restart consumers.

If drain time exceeds remaining time before retention or deadline, escalate early. Never wait until messages actually expire before paging.

## 6. Monitoring queues by business characteristics

Not every queue carries the same semantics. Identify job types and completion deadlines.

| Queue type | Key SLI/condition | Signals to monitor |
|---|---|---|
| Email/notifications | On-time send ratio, successful delivery ratio | Oldest age, delivery rate, provider errors |
| Orders/payments | Transactions complete accurately before deadline | Oldest age, completions, retries, reconciliation |
| Data sync | Sync lag and data completeness | Consumer lag, checkpoints, watermarks, failed records |
| Image/video processing | Completion time and throughput | Queue depth, job duration, worker capacity |
| Event stream | Consumer lag and event processing time | Per-partition lag, offset progress, rebalances |
| Batch/reporting | Jobs finish before publication schedule | Job age, schedule delay, completion duration |

For queues mixing multiple message types, split by priority or workload class when deadlines differ. Sharing one queue lets low-priority jobs starve urgent work.

### Checking fairness and partition skew

Aggregate completion rate can look healthy while one partition makes zero progress. Check:

- Lag and completions per partition.
- Message distribution across tenants/keys.
- Consumer assignment and rebalances.
- Hot keys or one tenant emitting abnormal volume.
- Ordering constraints letting one message block an entire partition.

If only one partition is stuck, adding total consumers may not help. Address key skew, poison messages, or sequential ordering bottlenecks.

## 7. Designing tiered alerts

A sound policy generally pairs warnings for growing backlogs with pages for missed objectives or loss of processing capability.

| Tier | Example condition | Response |
|---|---|---|
| Dashboard | Queue depth fluctuates while completions stay above arrivals and oldest age stays low | Watch trends |
| Warning | Backlog grows steadily, drain time exceeds baseline yet stays within deadline | Send team alert or ticket, review capacity |
| Page | Oldest age breaches critical deadline, completions stall, or forecast misses deadline | Page on-call and investigate immediately |
| Critical escalation | Messages near retention expiry, DLQ holds critical data, data loss/corruption confirmed, or entire queue stuck | Trigger incident response and protect data |

Concrete numbers must come from SLOs, retention, baselines, and workload types. Never apply one queue-depth threshold across all queues.

### Combining backlog with oldest age and completions

Example generic paging rule for an orders queue:

~~~yaml
groups:
  - name: order-queue-alerts
    rules:
      - alert: OrderQueueAtRisk
        expr: |
          queue_oldest_message_age_seconds{queue="orders"} > 900
          and on (service, queue)
          (
            rate(queue_enqueued_total{queue="orders"}[5m])
            >
            rate(queue_completed_total{queue="orders"}[5m])
          )
        for: 5m
        labels:
          severity: page
          service: order-processing
          team: commerce
        annotations:
          summary: "Order queue is not draining before its processing target"
          description: >-
            The oldest order message is older than 15 minutes and arrivals
            exceed successful completions. Check consumer progress, retries,
            downstream dependencies and the order-processing runbook.
~~~

Metric names and labels in the example are illustrative. Confirm that the completion counter increments only when business completion succeeds. If a queue has multiple partitions or priorities, evaluate per protected group.

### Alerting on stalled consumers

Another rule can catch queues with ready messages and zero completions:

~~~yaml
groups:
  - name: worker-progress-alerts
    rules:
      - alert: OrderWorkerNoProgress
        expr: |
          queue_messages_ready{queue="orders"} > 0
          and on (service, queue)
          rate(queue_completed_total{queue="orders"}[10m]) == 0
        for: 5m
        labels:
          severity: page
          service: order-processing
          team: commerce
        annotations:
          summary: "Order worker has no completion progress"
          description: >-
            Orders are waiting but no job has completed in the last 10 minutes.
            Check consumer health, in-flight messages and dependency failures.
~~~

This rule needs no-data handling and counter-semantics verification. When a queue has no traffic, zero completions are normal; the queue_messages_ready > 0 guard avoids paging on empty queues, yet you still need separate alerts for lost telemetry or absent consumers when queues are active.

### Alerting on retention risk

If metrics exist for retention limits or remaining time before expiry, compare oldest age against that limit. For example, warn when oldest age exceeds 70% of retention and page past 90% if projected drain time is insufficient. Do not wait until the broker drops messages to react.

## 8. Avoiding pages on transient backlogs

### Using confirmation windows and trends

A few-minute burst can spike queue depth sharply. Use `for`, rate windows, or combined conditions to confirm sustained trouble. However, `for` does not replace deadline awareness: if a critical message is already overdue, waiting extra minutes may be inappropriate.

### Comparing against periodic baselines

Queues can climb on predictable schedules:

- Start of business hours.
- End-of-day batch runs.
- Campaign launches or releases.
- Scheduled data syncs.

Use hourly/daily baselines and batch schedules to separate normal cycles from anomalies. Baselines must never rationalize continuous SLO breaches; if normal workloads miss SLOs, adjust capacity or commitments.

### Using drain forecasts instead of fixed queue depth

Where arrivals, completions, and backlog are measurable, display:

- Current queue depth.
- Net drain rate.
- Estimated drain time.
- Oldest age.
- Remaining deadline/retention.

A dashboard showing high queue depth with an 8-minute drain time against a 25-minute deadline gives far better guidance than a rigid depth threshold.

## 9. Handling queues that do not self-recover

When evidence shows a queue is stuck or will miss its deadline, follow a controlled workflow:

1. Identify the queue, partition, workload, and impact scope.
2. Check whether consumers are running, pulling messages, and completing work.
3. Inspect error logs, retry counts, in-flight/unacked counts, and DLQ.
4. Check dependencies, quotas, connection pools, credentials, and networking.
5. Spot poison messages or hot partitions.
6. Evaluate retention, deadlines, and projected drain time.
7. Choose mitigations: restore dependencies, scale consumers safely, throttle arrivals, isolate workloads, or quarantine bad messages.
8. Watch completion rate, oldest age, duplicate rate, and business outcomes after acting.
9. If data loss threatens, trigger incident response and preserve evidence.

### Scaling consumers is not always right

Scaling consumers boosts completion rate when the bottleneck is worker capacity. Yet if a dependency is already overloaded, adding consumers increases downstream connections and requests, making things worse. Before scaling, check:

- Worker CPU, memory, thread pools, and concurrency.
- Dependency capacity and connection limits.
- External API rate limits.
- Lock contention and transaction durations.
- Partition counts or consumer group limits.
- Average processing cost and retry rates.

Scale incrementally, observe impact, and set stop limits. Never push concurrency past what dependencies can serve safely.

### Handling retries and DLQs

Retries need backoff, jitter, and sensible attempt caps. For deterministic errors, continuous retries cannot recover. You need to:

- Separate transient errors from unprocessable data errors.
- Quarantine poison messages to DLQ per policy.
- Log error reasons, message IDs, and attempt counts.
- Assign an owner to review DLQs and decide whether to fix, drop, or replay.
- Replay at controlled rates while ensuring idempotency and business-required ordering.

Never purge DLQs just to make dashboards look clean. Never replay an entire DLQ to production without confirming root cause and consumer/dependency capacity.

## 10. Protecting correctness during recovery

Returning a queue to low depth does not prove all work completed properly. After clearing a backlog, verify:

- Critical messages were acknowledged only after proper completion.
- No messages were lost or expired past retention.
- No transactions were processed twice.
- Ordering constraints held where business logic requires them.
- DLQ items were reviewed with explicit disposition for each error group.
- Per-tenant/per-partition backlogs show nothing left behind.
- Downstream data is consistent and checkpoints/watermarks advance.
- Delayed jobs finished before deadlines or received exception handling notifications.

For financial transactions or critical datasets, source-to-target count and state reconciliation may be required. Never declare recovery solely because queue depth reached zero.

## 11. Examples: drainable burst vs. stuck queue

### Case A — Temporary backlog after a batch

- Queue depth climbs from 5,000 to 40,000 messages after a batch import.
- Arrival rate hits 200 messages/second for 3 minutes.
- After the batch, arrivals drop back to 30 messages/second.
- Consumers complete 150 messages/second.
- Oldest age rises from 40 seconds to 3 minutes and begins falling.
- Processing deadline is 30 minutes; DLQ does not grow.

Post-batch net drain is 120 messages/second. With 36,000 messages remaining, estimated drain time is about 5 minutes. If conditions stay steady and deadline margin holds, monitoring via dashboard or warning suffices.

### Case B — Consumers stuck on a dependency

- Queue depth climbs continuously from 2,000 to 25,000.
- Arrival rate is 60 messages/second.
- Completion rate drops to 5 messages/second.
- Oldest age grows from 2 minutes to 22 minutes.
- Consumers stay alive, yet logs show database timeouts.
- Retry counts and in-flight messages climb.
- Processing deadline is 15 minutes.

Net backlog grows by 55 messages/second; the system cannot drain at current capacity. Oldest age has already breached the deadline. This is a paging situation: inspect the database, cap retries, assess recovery options, and avoid blindly scaling consumers.

### Case C — A single poison message blocking a partition

- Total queue depth is only 80 messages.
- The consumer group processes other partitions cleanly.
- One partition shows growing lag and an offset that stops advancing.
- The same schema-error message repeats multiple times.
- DLQ grows slowly; the partition's oldest age breaches the deadline.

Low total queue depth hides severity. Isolate the blocking message, quarantine it per policy, and check ordering before replaying. If the partition carries critical transactions, immediate paging may be needed.

## 12. Queue triage record template

The YAML below is an operational triage record template, not a configuration schema for a specific broker.

~~~yaml
queue_triage:
  queue: orders
  service: order-processing
  environment: production
  observed_at: "2026-12-01T10:30:00Z"

  backlog:
    ready: 18000
    in_flight: 1200
    oldest_message_age_seconds: 720
    retention_remaining_seconds: 5400

  rates:
    arrival_per_second: 40
    completed_per_second: 70
    net_drain_per_second: 30
    estimated_drain_seconds: 600

  objective:
    processing_deadline_seconds: 1800
    oldest_age_within_deadline: true

  consumers:
    active: 24
    expected: 24
    completion_progress: true
    retry_rate: stable
    dead_letter_growth: false

  assessment:
    state: temporary_backlog
    user_impact: no_confirmed_slo_breach
    confidence: medium
    next_review_at: "2026-12-01T10:35:00Z"

  action:
    type: monitor
    owner: order-processing-oncall
    escalation_if:
      - "oldest age approaches 1800 seconds"
      - "completion rate falls below arrival rate for 10 minutes"
      - "consumer progress stops"
~~~

Figures in the template are illustrative. The `temporary_backlog` state is valid only when arrival/completion metrics are trustworthy, deadline headroom suffices, and consumer/DLQ signals show no severe errors.

## 13. Testing queue alerts

Before enabling paging, validate these scenarios:

| Scenario | How to simulate | Expected outcome |
|---|---|---|
| Short burst | Raise producer rate briefly then drop it | Queue climbs then drains; no page if deadline remains safe |
| Sustained backlog | Sustain arrivals above completions | Warning or page per deadline and burn/drain risk |
| Stopped consumer | Stop consumers in test environment | Completions hit 0, oldest age climbs, alert escalates |
| Alive but stuck consumer | Simulate workers failing to finish jobs | Health check stays green yet progress alert fires |
| Dependency failure | Make dependency time out in a controlled manner | Retries/backoff work; alert points to dependency and queue risk |
| Poison message | Send schema-invalid message | Message quarantined/DLQ'd per policy; no infinite retries |
| Partition skew | Direct messages to a single key/partition | Per-partition alert detects local lag |
| Retention risk | Slow processing so oldest age nears retention | Pages before messages expire |
| No traffic | Empty queue with zero producers | Does not page due to zero completion rate |
| Telemetry loss | Stop exporter/collector | Separate telemetry alert fires; never assumes empty queue |
| DLQ replay | Replay a test batch of messages | Idempotency, ordering, and downstream capacity are protected |
| Post-recovery drain | Restore dependency or consumers | Completions exceed arrivals, backlog shrinks, and oldest age falls |

Log false pages, detection time, drain duration, and messages missing deadlines. A solid rule detects unrecoverable queues early while avoiding pages on normal drainable bursts.

## 14. Alert design checklist

- [ ] Understood whether queue depth reflects ready, in-flight, delayed, or combined counts.
- [ ] Arrival rate and completion rate share units, scope, and windows.
- [ ] Oldest-message age and business deadlines are tracked.
- [ ] Net drain and drain time estimates state their assumptions explicitly.
- [ ] Consumer progress, retries, timeouts, and DLQs are monitored.
- [ ] Per-partition/tenant/priority tracking exists where aggregates could hide local backlogs.
- [ ] Separate alerts exist for missing or stale telemetry.
- [ ] Paging triggers on deadlines, zero progress, retention risk, or user impact.
- [ ] Static queue depth alone is not used to page across all workloads.
- [ ] Dependency capacity is checked before scaling consumers.
- [ ] Policies cover poison messages, DLQs, replay, and idempotency.
- [ ] Criteria exist to confirm recovery after a queue drains.

## 15. Practice exercise

An order-confirmation queue has a 20-minute deadline. Currently 24,000 messages are ready, oldest age is 8 minutes, arrival rate is 50 messages/second, and completion rate is 90 messages/second. Consumers are active and DLQ is steady.

1. Compute the net drain rate and estimated drain time.
2. Evaluate whether the backlog can recover before the deadline if load stays steady.
3. Identify what additional data to inspect to verify the forecast is reliable.
4. Suppose completions drop to 30 messages/second for 10 minutes. Calculate backlog growth rate and reassess risk.
5. Suppose completions hit 0 while ready queue keeps growing. List checks across consumers, dependencies, retries, and in-flight messages.
6. Design one warning rule and one paging rule; specify oldest age, completions, deadline, and confirmation window.
7. Propose how to handle a single partition stuck on a poison message.
8. Write verification criteria confirming recovery once the backlog drops near baseline.

After completing the exercise, explain why high queue depth can be merely a transient burst while low queue depth can still warrant a page. If your decision relied on a single depth number, add arrival/completion rates, oldest age, deadline, and consumer progress.

A queue is considered recovered only when work continues completing properly, the backlog can drain within acceptable bounds, no messages were lost or duplicated, and business outcomes are verified. Tracking arrival rate, completion rate, message age, and deadlines helps operations distinguish routine accumulation from a queue that has lost its ability to self-recover.

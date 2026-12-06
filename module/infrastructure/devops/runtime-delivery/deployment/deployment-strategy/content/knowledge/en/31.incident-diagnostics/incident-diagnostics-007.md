# Handling Growing Backlogs After Replacing Consumers or Background Jobs

**Chapter: Incident and Diagnostics**

This lesson belongs to module DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY. When executing Recreate, Rolling Update, Blue-Green, or Canary deployments on Kubernetes/cloud, replacing consumers or background workers can reduce processing speed while producers continue publishing messages/jobs. The result is a growing queue backlog, longer wait times, delayed data, and disrupted dependent business flows.

Backlog growth after a release does not automatically mean the queue lacks compute resources. Causes may lie in the new consumer version, group rebalances, partition counts, concurrency limits, database connections, API rate limits, retry loops, poison messages, duplicate scheduler runs, or producer load spikes. Immediately scaling up workers can overload databases, amplify duplicate side effects, or worsen retry storms.

The goal of this lesson is data-driven diagnostics: comparing message arrival rate against successful processing rate, measuring backlog age, separating producer spikes from consumer regressions, isolating by version/partition/dependency, and picking safe containment and recovery steps. Throughout remediation, protect messages, checkpoints, processing order, and side-effect idempotency.

## 1. Recognizing Backlog Incidents and Business Impact

A backlog is the volume of messages/jobs waiting to be processed or not yet confirmed complete. Some systems measure backlog as queue depth; Kafka typically uses consumer lag; worker schedulers may track pending, overdue, or unclaimed jobs.

Common signs:

- Queue depth or consumer lag climbs continuously.
- Age of oldest message/job rises.
- Successful processing throughput drops after deployment.
- Workers remain Running yet completed job count is low.
- Retry counts, visibility timeouts, or unacked messages increase.
- Database connections, lock waits, or downstream latencies rise.
- Business SLAs slip: unsent emails, un-updated orders, out-of-sync inventory.
- Queue partitions become unbalanced: certain partitions lag far behind others.
- Autoscaler adds workers yet backlog keeps growing or dependencies begin saturating.

Do not judge solely by total message count. A queue with 100,000 brand-new messages arriving over a few seconds may pose lower risk than a queue with only 500 messages where the oldest has waited 6 hours for payment/reconciliation jobs. Always tie backlog to message age, business type, and SLAs.

## 2. Arrival Rate and Service Rate Model

Let:

- `λ`: arrival rate of new messages/jobs, in messages/second.
- `μ_worker`: successful processing rate of a single worker while meeting SLOs.
- `N`: number of workers actively fetching and processing work.
- `μ_total`: total service rate of the consumer group.
- `B`: current backlog.

Simple model:

~~~text
μ_total ≈ N × μ_worker
ΔB/Δt ≈ λ - μ_total
~~~

Backlog shrinks sustainably only when:

~~~text
μ_total > λ
~~~

If `μ_total = λ`, the queue has no spare capacity to clear existing backlog. If `μ_total < λ`, backlog keeps growing even while workers remain busy.

When load and capacity stabilize, estimated time to drain the backlog is:

~~~text
T_drain ≈ B / (μ_total - λ)
~~~

This formula is an approximation assuming steady arrival rate, service rate, and workload mix. It ignores bursts, retries, poison messages, partition skew, downstream throttling, and warm-up time. If producers can throttle input temporarily, `λ` changes; if adding workers slows down the database, `μ_total` does not scale linearly.

Example: backlog is 72,000 jobs, arrival rate is 80 jobs/s, and workers succeed at 140 jobs/s. Net drain rate is 60 jobs/s, giving ~1,200 seconds, or 20 minutes to drain. If arrival rate rises to 130 jobs/s, drain time jumps to ~72,000/10 = 7,200 seconds, or 2 hours. If arrival rate meets or exceeds 140 jobs/s, the backlog will never drain on its own.

## 3. Distinguishing Queue Depth, Lag, and Message Age

Queue systems do not share identical definitions:

| System | Common Metrics | Meaning and Limitations |
|---|---|---|
| Kafka | Consumer lag per partition/group | Difference between end offset and committed offset; not directly seconds of delay |
| RabbitMQ | Ready, Unacked, consumer count, publish/deliver/ack rates | Ready is waiting; Unacked is delivered but unacknowledged |
| Amazon SQS | ApproximateNumberOfMessagesVisible, NotVisible, ApproximateAgeOfOldestMessage | Visible is waiting, NotVisible is in-flight; metrics are delayed/approximate |
| Kubernetes Job/controller | Pending/active/failed jobs, completion time | Depends on how controllers and applications create jobs |
| Custom worker queue | Pending count, oldest `created_at`, lease/claim state | Depends on application instrumentation |

Kafka lag is an offset delta, not wait time in seconds; the same lag corresponds to vastly different delays depending on partition throughput. For low-traffic partitions, oldest message age is especially important. Queue depth can also drop as messages move into in-flight without completing successfully. Therefore, always track at least:

- Pending/visible backlog.
- In-flight/unacked/processing count.
- Successful completion/ack rate.
- Age of oldest message/job.
- Retry and DLQ counts.
- Arrival rate and processing rate.
- Lag per partition or shard.
- End-to-end business completion latency.

A dashboard showing only queue depth may indicate a shrinking backlog while unacked messages and failed jobs climb. Cross-check against completion rates and business outcomes.

## 4. Determining Scope and Severity

Before changing worker counts, determine:

- Which queues/topics are affected.
- Whether one service or multiple consumer groups are affected.
- All partitions/shards or only a few partitions.
- Only Candidate or also Stable.
- Only new messages or also old backlog.
- One job/payload type or all types.
- Whether there are lost messages, duplicates, ordering errors, or wrong side effects.
- Which business flows breach SLAs and which data takes priority.

Severity classification:

| Severity | Signal | Initial Action |
|---|---|---|
| Sev 1 | Critical jobs lost/wrong side effects, widespread payment/order impact | Incident command, stop failing exposure, preserve evidence |
| Sev 2 | Oldest age breaches critical SLA, fast-growing backlog, downstream impacted | Freeze rollout, isolate version/dependency, contain |
| Sev 3 | Backlog growing while age/SLA remain within limits | Monitor rates, inspect capacity and rollout |
| Unknown | Metrics stale, completion unmeasurable, or queue state unclear | Do not scale/delete/replay blindly; restore telemetry and verify |

Do not use queue count as the sole severity indicator. Prioritize business impact and age of critical messages.

## 5. Capturing Baselines and Building a Deployment Timeline

Compare at least one pre-release window against a post-release window under similar load profiles. Record:

- Deployment start/end and each rollout wave.
- Image digest, release ID, and config revision for Stable/Candidate.
- Consumer group ID, partition assignments, and consumer count.
- Arrival rate, completion rate, retry rate, and backlog age.
- CPU, memory, GC, restarts, throttling, and network.
- Database latency, pool usage, lock waits, and errors.
- Downstream API latency/rate limits.
- Scheduler, queue config, and concurrency changes.

A timeline reveals whether backlog began growing right when Candidate started taking work or already grew prior to release. If producer rate jumped simultaneously, do not blame the new consumer version exclusively.

Do not compare only deploy timestamps and backlog charts; check concurrent config changes, autoscaling, broker maintenance, database failovers, network incidents, and scheduled batches.

## 6. Separating Producer Spikes from Consumer Regressions

Backlog grows whenever arrival rate exceeds service rate. Measure both sides independently.

| Observation | Likelihood | How to Verify |
|---|---|---|
| Arrival rate rises, completion rate unchanged | Producer spike/campaign/upstream retries | Producer metrics, scheduler, upstream events |
| Arrival steady, completion drops after Candidate | Consumer regression | Compare per-worker throughput by image |
| Arrival rises and completion drops | Both causes simultaneously | Separate producer and consumer timelines |
| Pending drops yet in-flight rises | Consumer pulls fast but processes/acks slowly | Processing duration, unacked, visibility timeout |
| Retries surge, successes flat | Poison message or dependency failure | Retry reasons, payload classes, error distribution |
| One partition has huge lag | Hot key/partition skew or consumer assignment | Lag/throughput by partition and key |
| Worker CPU low yet throughput low | I/O wait, locks, pool starvation, throttling | Dependency latency, thread pools, sockets, DB |
| Worker CPU high, latency high | CPU-bound, serialization, or loops | CPU profile, GC, hot paths, payload sizes |

If producers emit malformed messages or upstream retries, merely adding consumers can spread errors faster. Before scaling, determine whether workers complete tasks cleanly or merely pull and retry.

## 7. Inspecting Consumer Changes Between Stable and Candidate

A consumer release may alter:

- Batch size and poll interval.
- Concurrency, thread pools, or async task limits.
- Prefetch, max in-flight, or visibility timeouts.
- Deserialization and schema validation.
- Database queries, transaction sizes, or connection pools.
- Ack/commit timing.
- Retry policies, backoff, and DLQ routing.
- Lock/lease durations.
- Idempotency keys or deduplication logic.
- Consumer group ID or subscriptions.
- Timeouts and max processing duration.

Compare the live config loaded inside Pods against intended config. Environment variables or ConfigMaps may have changed without being fully visible in Pod templates/release records. Check config hashes/versions without logging secrets.

If Candidate pulls fewer messages yet per-worker throughput drops sharply, benchmark with identical payload mixes and dependencies. If Candidate processes more messages yet backlog fails to shrink, check retries, duplicates, or whether metrics count deliveries instead of successful completions.

## 8. Inspecting Consumer Group Rebalances and Partition Assignments

In Kafka, consumers in the same group share partitions. When changing versions, scaling Pods, or restarting repeatedly, groups can rebalance. During rebalances, some consumers pause processing; repeated rebalances degrade throughput.

Signs:

- Rising rebalance counts.
- Continuously shifting partition assignments.
- Consumers frequently joining/leaving.
- Heartbeat/session timeouts.
- Processing exceeding max poll interval.
- One consumer holding a partition too long or crashing mid-batch.
- Some partitions having no active consumer.

Check:

- Whether consumer group ID changed between Stable and Candidate.
- Whether Rolling Update caused many consumers to leave the group simultaneously.
- Whether Candidate and Stable share the same group ID as designed.
- Whether processing time exceeds poll/session timeouts.
- Whether shutdown hooks properly commit offsets and leave the group.
- Whether partition count is large enough to utilize desired consumer counts.

If Stable and Candidate share the **same group ID**, they split partition assignments; each partition is assigned to one consumer in the group at a time. If they use **different group IDs**, each group maintains independent offsets and may consume the same messages (depending on offset/reset policy), doubling load and risking duplicate side effects if Candidate writes to live systems. Never change group IDs to "test in parallel" in production without designed isolation.

Example checking lag and assignment:

~~~bash
kafka-consumer-groups.sh   --bootstrap-server kafka.example:9092   --describe   --group billing-worker
~~~

This command is an example Kafka CLI; binary names, authentication, and access depend on your environment. Never put credentials into command history.

## 9. Checking Partitions, Shards, and Parallelism Limits

Adding consumer replicas does not always increase throughput.

In Kafka, active consumers in a group cannot usefully exceed the number of assigned partitions; extra consumers sit idle. Each partition is typically handled by one consumer per group at a time to preserve per-partition ordering.

In other queues, throughput can be capped by:

- Message group/FIFO ordering.
- Shard or subscription counts.
- Lock/lease semantics.
- Queue prefetch settings.
- Broker connection/channel limits.
- Downstream rate limits.
- A hot key concentrating most messages onto a single partition.

Inspect lag and processing rate per partition/shard. If one partition lags heavily while others sit near zero, adding replicas won't help. Inspect partition keys, key distribution, and hot-key workloads. Changing partitioning strategies requires evaluating ordering and compatibility.

## 10. Checking Worker Throughput and Concurrency

Measure per worker/version:

- Messages received/polled.
- Messages completed successfully.
- Processing duration p50/p95/p99.
- In-flight counts and batch sizes.
- Retries, timeouts, and ack/commit failures.
- CPU, memory, GC, thread counts, and event-loop delay.
- Connection pool waits and downstream request rates.
- Worker restarts and graceful shutdown durations.

Higher concurrency can boost throughput when workers are I/O-bound, yet it can also trigger:

- Database connection exhaustion.
- Lock contention and transaction deadlocks.
- External API rate limits.
- Rising memory from many payloads in flight simultaneously.
- Context switching and GC pressure.
- Queue leases/visibility timeouts expiring mid-processing.

Increase concurrency incrementally and measure successful throughput, not just message receipt rate. Bound limits by dependency capacity.

## 11. Diagnosing Dependency Bottlenecks

Consumers are often orchestration layers; the real bottleneck may reside in a dependency.

| Dependency | Symptoms | Checks |
|---|---|---|
| Database | Pool waits, locks, slow queries, max connections | Active connections, query latency, lock waits, IOPS |
| External API | 429/503, timeouts, retries | Rate-limit headers, quotas, latency, and errors |
| Cache | Rising misses, evictions, timeouts | Hit ratio, memory, backend QPS |
| Object storage | Slow uploads/downloads, throttling | Request latency, throughput, retries |
| Broker | Publish/ack latency, disk/network pressure | Broker health, partition leaders, queue storage |
| DNS/network | Connect timeouts, retransmits, TLS errors | DNS latency, flow logs, connection errors |
| CPU/runtime | CPU saturation, GC pauses, event-loop lag | Profiles, throttling, heap, runtime metrics |

If Candidate increases queries or opens larger connection pools, the DB can slow down for Stable too. In that scenario, rolling back Candidate can relieve load; however, if migrations/schemas changed, verify compatibility before rolling back code.

Do not scale workers past downstream quotas. The goal is increasing successful service rate while keeping dependencies inside SLO.

## 12. Poison Messages, Retry Storms, and DLQs

A poison message fails consistently due to payload, schema, data, or logic. If workers retry rapidly with short backoff, one message can occupy workers, amplify load on brokers and dependencies, and block healthy messages behind it.

Signs:

- Same message ID or partition offset appearing repeatedly.
- Retries climbing while successful completions stay flat.
- Abnormally high processing durations on a specific payload class.
- Growing DLQ or continuous redrives.
- One head-of-partition message blocking subsequent messages due to ordering.

Actions:

- Log failure category and correlation ID without logging raw PII/secrets.
- Distinguish transient errors from permanent/poison errors.
- Apply exponential backoff with jitter and max retry caps.
- Route unprocessable messages to a DLQ per policy.
- Preserve source queue, original message ID, attempt count, and failure reason.
- Never delete messages or reset offsets just to zero out dashboards.
- Redrive in small batches after fixing the cause, with rate limits and idempotency.

A DLQ is not a place to "dump" messages and forget them. Assign owners, retention, alerts, triage processes, and audited replay/discard decisions.

## 13. Ack, Commit, Visibility Timeout, and Duplicate Processing

Backlogs and duplicates can arise from message acknowledgment semantics.

- **Kafka:** committing offsets before durable processing risks losing work on crashes; committing after processing risks reprocessing if a crash occurs before commit. Design idempotent handlers.
- **RabbitMQ:** ack after completion; if a consumer dies before acking, messages can be requeued. Overly large prefetch holds many messages unacked.
- **SQS:** visibility timeout must cover processing duration or be properly extended; if it expires while workers are still running, messages get redelivered.
- **Custom lease queues:** lease expiry, heartbeats, and fencing tokens must prevent old workers from writing after ownership changes.

Do not "fix" a backlog by acking/committing early. Doing so drops messages before side effects complete. Equally, do not set infinite visibility timeouts, as stuck messages become hard to detect and recover.

## 14. Checking Retry Policies and Backpressure

Retries are appropriate only for recoverable errors. If downstream returns 429/503, immediate retries worsen the problem.

Retry design:

- Exponential backoff and jitter.
- Max attempts or max elapsed time.
- Classification of retryable vs. permanent errors.
- Circuit breakers or concurrency limiters for dependencies.
- DLQ/parking queues for messages exhausting retry policies.
- Alerts on retry rate and oldest retry age.

Backpressure can be applied at producers, schedulers, or consumers:

- Slow down non-urgent job creation.
- Pause overlapping batch/cron jobs.
- Cap concurrency to protect DB/APIs.
- Prioritize critical business queues.
- Use admission control or per-tenant quotas.
- Keep messages in the broker instead of buffering everything in worker memory.

Never drop critical messages just to shrink backlog. When throttling producers, ensure upstream has retries/durable buffering and can tolerate delays.

## 15. Backlog-Based Consumer Autoscaling

CPU-based HPA may fail to reflect queue backlogs. Workers waiting on DB/APIs have low CPU yet low throughput; the autoscaler won't scale even as queue age climbs.

Scale on appropriate metrics such as:

- Pending messages or consumer lag.
- Oldest message age.
- Messages per active worker.
- Queue processing latency.
- Partition lag and consumer utilization.

Configure:

- Min/max replicas.
- Scale-up stabilization and cooldown.
- Scale-down protection while jobs are in flight.
- Pod disruption/termination handling.
- Node quotas and startup time.
- Dependency-aware concurrency caps.

Do not scale linearly with queue depth if each worker opens extra DB connections or external API calls. Set upper bounds based on dependency capacity. In Kafka, do not scale consumers beyond useful partition parallelism. In FIFO/grouped queues, parallelism bounds may sit below total message counts.

## 16. Impact of Rollout Strategies on Consumers

Consumer rollouts differ from stateless HTTP services because workers hold partition assignments, leases, connections, and in-flight jobs.

| Strategy | Behavior When Replacing Consumers | Risks to Check |
|---|---|---|
| Recreate | Stop old consumers, then start new ones | Processing gap, rebalances, lease expiries, backlog spike during downtime |
| Rolling Update | Old and new consumers coexist during Pod swap | Rebalances, mixed-version behavior, duplicate side effects if group/identity is wrong |
| Blue-Green | Two pools exist before/after cutover | Group ID/partition ownership, both pools consuming concurrently, or Blue rollback |
| Canary | Candidate processes a slice of workload or message group | Routing by key/group, sample bias, Candidate writes/side effects, and separate backlog |

Do not apply HTTP traffic weights directly to queue consumers. Queues typically route by partition, subscription, consumer group, message attributes, or routing keys. If Canary is needed for workers, clearly define which messages belong to Candidate, how ordering is preserved, and how duplicate processing is prevented.

A safer pattern is having Candidate read from a shadow/test stream or a dedicated consumer group against sandbox dependencies. If Candidate reads a production topic using a separate group ID, it consumes the entire stream on its own offsets—it does not automatically receive just 5% of messages.

## 17. Checking Schema Compatibility and Mixed-Version Consumers

During Rolling Update or Blue-Green, old and new consumers can concurrently process messages produced by the active producer. Message schemas must remain compatible across the entire overlap window.

Check:

- Whether producers began emitting new fields or changing data types.
- Whether old consumers safely ignore unknown fields.
- Whether new consumers read old messages.
- Whether new enums break old consumers.
- Serialization format/schema registry compatibility mode.
- Whether database migrations still support both old and new consumer versions.
- Whether event versions, idempotency keys, and ordering are preserved.

Use expand-contract for schemas: add optional fields first, deploy compatible consumers, switch producers, backfill/validate, and contract only in a separate release after the rollback window. Never drop fields or change semantics while old consumers may still receive messages.

If Candidate fails due to schema mismatch, pause progression and identify which messages were already read/committed or sent to DLQ before deciding to roll back.

## 18. Selecting Containment by Root Cause

No single action fits every backlog.

| Confirmed Cause | Appropriate Containment | Avoid |
|---|---|---|
| Candidate processing regression | Halt rollout progression, isolate Candidate, consider shifting to Stable after compatibility check | Continuing to ramp Candidate share |
| Valid producer spike | Rate limit/backpressure, controlled capacity scale-up | Dropping messages |
| Retry storm | Cut retry rate, circuit breaker, quarantine poison messages | Rapid continuous retries |
| DB bottleneck | Cap worker concurrency, address queries/pools/locks | Unbounded consumer scaling |
| Partition skew | Investigate keys/partitions, handle hot keys per plan | Merely adding replicas |
| Rebalance loop | Stabilize membership/config, tune timeouts and shutdown | Continuously restarting all consumers |
| Schema incompatibility | Pause consumer progression, fix compatibility/roll forward | Resetting offsets or purging queues |
| Downstream outage | Backpressure, durable buffering, backoff retries | Flooding the dependency |

When rolling back Candidate, verify it no longer holds leases/connections or running side effects. If Candidate already wrote data under a new schema, rolling back to old code may be unsafe.

## 19. Recovery: Draining Backlog Without Losing or Duplicating Work

Once the cause is resolved:

1. Confirm the new consumer version/config passes health gates.
2. Set initial concurrency to a safe level.
3. Bring up workers in waves and monitor dependencies.
4. Compare arrival rate against successful completion rate.
5. Add capacity only when per-worker throughput is steady and downstream retains headroom.
6. Process the DLQ separately in small batches, with owner and audit trail.
7. Check idempotency, duplicates, and missing side effects.
8. Confirm backlog age shrinks steadily.
9. Keep the observation window long enough to cover batch/scheduler cycles.
10. Scale down gradually once the queue returns to normal operating levels.

When replaying messages, preserve original message IDs or idempotency keys when deduplication is required. Never replay the entire DLQ at once. Verify key/partition ordering if jobs depend on one another.

Do not close an incident merely because queue depth hit 0. Confirm business completions, failed/DLQ dispositions, data reconciliation, and downstream state.

## 20. Post-Release Backlog Diagnostic Runbook

**Step 1 – Confirm Impact**

- Identify queue/topic, job type, and business SLA.
- Record backlog count, oldest age, in-flight, and DLQ.
- Scope affected services/tenants/partitions.
- Open incident and assign an owner.

**Step 2 – Freeze Changes**

- Halt rollout waves or Candidate exposure.
- Record release ID, image digest, and config revision.
- Do not purge queues, reset offsets, or bulk-ack messages.
- Preserve required evidence/logs/metrics.

**Step 3 – Measure Arrival and Completion**

- Measure producer arrival rate.
- Measure successful completion/ack rate.
- Calculate net drain rate and estimate drain time.
- Compare pre/post release and Stable vs. Candidate.

**Step 4 – Isolate Consumer Issues**

- Check replicas, restarts, readiness, CPU/memory/GC.
- Check consumer groups, rebalances, and partition lag.
- Check batch size, concurrency, prefetch, timeouts, and acks.
- Compare processing duration by version.

**Step 5 – Check Dependencies and Retries**

- DB pools/locks/queries, API 429/5xx, caches, storage, and brokers.
- Retry reasons, attempt counts, poison messages, and DLQ.
- Verify workers are not creating duplicate side effects.

**Step 6 – Choose Containment**

- Candidate regression: freeze or reduce exposure, roll back/roll forward after compatibility checks.
- Producer spike: backpressure and job prioritization.
- Dependency bottleneck: cap concurrency and restore dependency.
- Poison message: quarantine/DLQ per policy.
- Rebalance: stabilize consumer membership and timeouts.

**Step 7 – Controlled Recovery**

- Increase workers/concurrency incrementally.
- Monitor dependencies and successful throughput.
- Replay DLQ in batches with idempotency.
- Verify ordering, duplicates, and missing records.

**Step 8 – Verify and Close Incident**

- Oldest age sits inside SLA across the observation window.
- Arrival rate and completion rate stabilize.
- Queue lag returns to baseline.
- DLQ and retries have clear dispositions.
- Business transactions and data invariants pass.
- Record RTO, peak backlog, drain duration, and action items.

## 21. Reference Kubernetes Inspection Commands

Inspect Deployments, Pods, HPA, and events:

~~~bash
kubectl get deploy,rs,pods,hpa -n production -l app=invoice-worker
kubectl describe deployment invoice-worker -n production
kubectl get events -n production --sort-by=.lastTimestamp
kubectl logs deployment/invoice-worker -n production --since=30m
~~~

Check rollout status:

~~~bash
kubectl rollout history deployment/invoice-worker -n production
kubectl rollout status deployment/invoice-worker -n production
~~~

If needing to pause the rollout:

~~~bash
kubectl rollout pause deployment/invoice-worker -n production
~~~

Pause only stops the Deployment controller from advancing the rollout. It does not stop running consumers, pause queues, or stop workers from pulling messages. To halt Candidate processing, use routing/consumer ownership controls or controlled scaling/stopping while handling in-flight jobs and ack semantics.

Before scaling or rolling back, check which Pods belong to which version, consumer group IDs, configs, and downstream connections. Never scale to 0 without knowing queue/lease/worker shutdown behavior.

## 22. Lab Exercise: Handling Growing Backlog After Worker Replacement

Run in staging/lab using a test queue, two worker versions, synthetic data, and a sandbox downstream.

**Step 1 – Create Baseline**

- Deploy Stable worker.
- Generate steady producer load.
- Measure arrival rate, successful processing rate, oldest age, and queue depth.
- Record per-worker throughput and dependency metrics.

**Step 2 – Deploy Candidate**

- Apply a controlled change to batch size or processing logic.
- Deploy Candidate via Rolling Update or Canary.
- Record release ID, config, group ID, and schema version.
- Monitor lag per partition/queue.

**Step 3 – Simulate Regression**

- Lower processing throughput or inject dependency latency in the sandbox.
- Confirm backlog grows and oldest age rises.
- Compare producer rate against successful completion rate.
- Identify whether Candidate or the dependency is the bottleneck.

**Step 4 – Stop Exposure**

- Pause rollout progression.
- Preserve queue data and checkpoints.
- Isolate Candidate using designed worker/consumer controls.
- Verify in-flight work, leases, ack/commit, and side effects.

**Step 5 – Remediate**

- Fix config/concurrency or restore the dependency.
- Handle test poison messages via retry/DLQ.
- Verify schema compatibility and idempotency.
- Resume or roll back per decision.

**Step 6 – Drain Backlog**

- Scale up workers incrementally.
- Monitor DB connections, latency, and queue lag.
- Estimate drain time from net service rate.
- Replay test DLQ in small batches.

**Step 7 – Verify**

- Backlog age and lag drop back to baseline.
- Zero duplicate/missing side effects.
- Business transaction tests pass.
- Record timeline, root cause, containment, and recovery duration.

### Tracking Sheet

| Item | Result to Record |
|---|---|
| Release | Stable/Candidate ID, image digest, config revision |
| Queue | Type, topic/queue, partitions/shards |
| Arrival | Producer rate and bursts |
| Processing | Success rate, throughput/worker, duration |
| Backlog | Pending, in-flight, lag, and oldest age |
| Consumer | Replicas, group ID, rebalances, concurrency |
| Dependency | DB, API, cache, broker, and network |
| Retry/DLQ | Attempts, failure category, DLQ count |
| Data safety | Ack/commit, idempotency, ordering, schema compatibility |
| Action | Freeze, scale, backpressure, resume, or rollback |
| Recovery | Net drain rate, estimated/actual drain time |
| Result | PASS / FAIL / INCONCLUSIVE and action items |

## 23. Completion Criteria

An operations team satisfies post-release backlog handling requirements when demonstrating:

- Backlog count, oldest age, in-flight, retries, and DLQ are distinguished.
- Arrival rate and successful service rate are measured independently.
- Net drain rate and backlog drain time are estimated with explicit assumptions.
- Producer spikes are separated from consumer regressions.
- Stable/Candidate throughput is compared by version and workload mix.
- Consumer group rebalances, partition skew, and parallelism limits are inspected.
- CPU/runtime, concurrency, ack/commit, leases, and visibility timeouts are checked.
- Database, cache, broker, and external API bottlenecks are identified.
- Poison messages and retry storms are handled via controlled backoff/DLQ.
- Autoscaling uses appropriate metrics without exceeding dependency capacity.
- Mixed-version consumers stay schema-compatible across the rollout window.
- Pause/rollback neither loses messages nor triggers uncontrolled side effects.
- Replay and recovery maintain idempotency, ordering, and audit evidence.
- Backlog age, business completion, and data invariants pass within the observation window.
- Post-incident timeline, root cause, RTO, peak backlog, and action items are documented.

Growing backlogs result from a mismatch between message arrival speed and successful completion speed. After changing consumers or background jobs, inspect the release, consumer groups, partitions, retries, dependencies, and message acknowledgment semantics. Scaling workers helps only when true service rate rises without overloading downstream. By freezing exposure at the right layer, preserving messages/checkpoints, restoring compatible consumers, and draining backlog incrementally with measurement, teams can restore SLAs while protecting data and business side effects.

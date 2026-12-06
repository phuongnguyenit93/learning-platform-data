# Lag growth from slow consumers, skewed keys, or downstream bottlenecks

Consumer lag grows when records are written to partitions faster than the consumer group processes and commits offsets. The cause can lie in the consumer application, key distribution, partition count, poll/fetch configuration, rebalances, or downstream systems such as databases and HTTP APIs. Adding consumers or raising fetch settings only helps once you have identified the actual bottleneck.

This lesson teaches data-driven lag investigation: pinpointing which partitions/members are falling behind, comparing ingress against processing rates, finding hot partitions/hot keys, measuring processing time and downstream dependencies, and applying controlled fixes. The goal is restoring processing speed while preserving ordering, delivery semantics, and data correctness.

## 1. Understanding consumer lag

For a topic partition, a consumer group has a committed offset indicating the next position the group will read. Log end offset (LEO) is the end of the log in offset coordinates. A commonly used approximation is:

\[
Lag_{records} = LogEndOffset - CommittedOffset
\]

Example:

| Partition | Log end offset | Committed offset | Lag |
|---|---:|---:|---:|
| 0 | 1,250,000 | 1,245,000 | 5,000 |
| 1 | 980,000 | 979,900 | 100 |
| 2 | 1,100,000 | 1,080,000 | 20,000 |
| **Total** | | | **25,100** |

Lag is the number of uncommitted offsets observed by the group. It does not necessarily equal the exact count of business records queued for processing: offsets can have gaps from compaction, transaction control records, or log bookkeeping. Consumers may also have already polled records without committing offsets yet.

Three progress states must be separated:

- **Fetch progress:** how far the consumer has pulled records from brokers.
- **Processing progress:** how far the application has executed business logic.
- **Commit progress:** how far offsets have been recorded for the consumer group.

If the application commits early and hands work off to an internal executor, Kafka lag looks low while internal queues grow and data has not reached the target system yet. Conversely, completed work paired with slow commits can make displayed lag look larger than the remaining work.

Lag is also not end-to-end latency. A group with zero lag can still have high business delay if consumers commit offsets before async requests or downstream tasks finish, or if internal queues back up after commit.

### Lag growth rate matters more than a single snapshot

Let:

- \(R_{in}\): rate of records written into partitions, records/second.
- \(R_{out}\): rate of records completed and committed by consumers, records/second.
- \(L(t)\): lag at time \(t\).

When a backlog is growing:

\[
\frac{dL}{dt} \approx R_{in} - R_{out}
\]

If ingress is 8,000 records/s while consumers only complete 6,500 records/s, the backlog grows by roughly 1,500 records/s. When ingress drops, consumers need surplus throughput to catch up.

To catch up, \(R_{out}\) must exceed \(R_{in}\) for a sustained period to drain the backlog. If consumer throughput merely matches ingress, lag will not shrink.

## 2. Identifying causes along the processing pipeline

A typical consumer pipeline:

~~~mermaid
flowchart LR
    P["Producer"] --> T["Topic partitions"]
    T --> F["Consumer fetch / poll"]
    F --> D["Deserialize"]
    D --> H["Business handler"]
    H --> Q["DB / HTTP / downstream"]
    Q --> C["Commit offset"]
    T -. "lag per partition" .-> M["Metrics"]
    F -.-> M
    H -.-> M
    Q -.-> M
    C -.-> M
~~~

Investigate along potential choke points:

1. **Broker/fetch:** consumer cannot fetch fast enough, network is slow, broker is overloaded, or fetch limits restrict throughput.
2. **Partition assignment:** fewer consumers than needed, continuous rebalances, or one partition carries disproportionate traffic.
3. **Key distribution:** a few hot keys funnel onto one partition while other partitions sit idle.
4. **Application:** heavy deserialization, high CPU, lock contention, GC pauses, synchronous processing, or oversized batches.
5. **Downstream:** exhausted DB connection pools, slow queries/locks, HTTP API rate limits, timeouts, or congested external queues.
6. **Commit/rebalance:** processing exceeds `max.poll.interval.ms`, commit failures, or consumers repeatedly leaving the group.

Never conclude "Kafka is slow" solely from rising lag. Prove where time is actually spent.

## 3. Starting the investigation: establish scope and trends

Before altering configs, capture:

- Cluster, topic, consumer group, and when lag began growing.
- Total lag and per-partition lag across multiple timestamps.
- Ingress records/s and bytes/s.
- Consumer records/s, fetch rate, and commit rate.
- Current member count and partitions assigned per member.
- Consumer errors, rebalances, commit failures, and downstream latencies.
- Recent releases/config changes and traffic spike events.

Interpret lag as a time series:

| Observation | Investigation direction |
|---|---|
| All partitions grow similarly | Consumer group lacks total throughput, shared downstream bottleneck, or traffic surge |
| Only a few partitions grow | Key skew, specific partition leader/broker, assignment, or hot shard |
| Lag spikes periodically then drops | Traffic bursts, batch schedules, or downstream rate limits |
| Lag grows right after deploy | Regression in code, serializer, thread pool, DB query, or config |
| Lag jumps after rebalance | Member restarts, poll timeouts, deployments, or overly long processing |
| Kafka lag low yet business delay high | Early commit, internal async queue, or post-commit downstream work |
| High lag that is not growing | Consumer is catching up or topic has old backlog; if `CURRENT-OFFSET` is missing, group may lack committed offsets—check `auto.offset.reset` |

### Inspecting the consumer group via CLI

List groups:

~~~bash
bin/kafka-consumer-groups.sh \
  --bootstrap-server kafka.example.net:9092 \
  --list
~~~

View lag per partition:

~~~bash
bin/kafka-consumer-groups.sh \
  --bootstrap-server kafka.example.net:9092 \
  --describe \
  --group orders-consumer
~~~

Output normally shows `TOPIC`, `PARTITION`, `CURRENT-OFFSET`, `LOG-END-OFFSET`, `LAG`, and `CONSUMER-ID`/`HOST`/`CLIENT-ID` depending on state and version. Save output with timestamps for post-change comparison.

Some versions support inspecting detailed members and assignments:

~~~bash
bin/kafka-consumer-groups.sh \
  --bootstrap-server kafka.example.net:9092 \
  --describe \
  --group orders-consumer \
  --members \
  --verbose
~~~

Inspect group state:

~~~bash
bin/kafka-consumer-groups.sh \
  --bootstrap-server kafka.example.net:9092 \
  --describe \
  --group orders-consumer \
  --state
~~~

The `--members`, `--verbose`, and `--state` flags depend on Kafka CLI version. If unsupported, rely on basic `--describe` and client/coordinator metrics.

Never run an offset reset to make dashboards look clean or erase lag. Resetting offsets changes the read position and can skip or replay data. Only do so after a business decision, stopping the group, and reviewing a dry-run.

## 4. Measuring ingress, processing, and commit rates

To verify whether consumers are genuinely slow, compare rates over the same time window:

| Group | Suggested metrics | Question |
|---|---|---|
| Producer/topic | bytes in, messages in, records/s per topic/partition | How much did ingress traffic rise? |
| Consumer fetch | fetch rate, fetch latency, bytes consumed, records consumed | Is the client pulling data from brokers? |
| Application | handler duration, records processed/s, queue depth, active threads | Which stage consumes the time? |
| Commit | commit rate, commit latency, commit failures | Are offsets committing on time? |
| Group | lag per partition, assigned partitions, rebalance count | Where is lag concentrated, and are assignments stable? |
| Downstream | DB pool active/pending, query latency, HTTP 429/5xx, timeouts | Can the target system absorb the load? |

Exact metric names depend on Kafka client, JMX exporter, Spring Boot Actuator, and monitoring stack. Kafka consumer clients expose metric groups such as fetch rate/latency, `records-consumed-rate`, `records-lag`, and `records-lag-max`; inspect your client version's metric catalog and exporter naming.

Align these on one timeline dashboard:

- Total lag and per-partition lag.
- Records in/s versus records processed/s.
- p50/p95/p99 handler duration.
- Commit latency and commit failures.
- Rebalance rate and member count.
- CPU, heap, GC pauses, thread pools, and network.
- DB pool saturation, DB query latency, HTTP errors/latencies.

### Calculating catch-up time

If current lag is \(L\), ingress is \(R_{in}\), and consumers sustain \(R_{out}\) with \(R_{out} > R_{in}\), estimated catch-up time is:

\[
T_{catchup} = \frac{L}{R_{out} - R_{in}}
\]

For example, with lag 600,000 records, ingress 4,000 records/s, and consumer throughput 6,000 records/s:

\[
T_{catchup} = \frac{600{,}000}{6{,}000 - 4{,}000} = 300s
\]

This is a simplified estimate. Record size, partition distribution, downstream latency, rebalances, and traffic bursts can extend real recovery time. For heterogeneous event workloads, measuring bytes or business processing time is more accurate than counting records alone.

## 5. Distinguishing slow consumers from slow brokers/fetches

### Signs of slow consumer fetching

- Low `records-consumed-rate` while topic ingress is high.
- High fetch latency or abnormally low fetch request rate.
- Low network receive throughput or high packet retransmissions.
- Low consumer CPU while waiting on network/brokers.
- Elevated broker request queues, network processor saturation, or disk read latency.

Check:

- Broker health, request handler idle, network processors, disk utilization, and request latency.
- Network path between consumers and brokers, DNS, TLS handshakes/reconnects.
- Consumer bootstrap servers, advertised listeners, and routing.
- Whether fetch configs overly constrain record/batch sizes.
- Whether auth, deserialization, or fetch exceptions are triggering retries.

### Signs of slow application handlers

- Normal fetch rate yet rising handler duration.
- Consumer polls batches cleanly, followed by long processing times.
- Rising CPU, GC, lock waits, or thread pool queues.
- Dropping commit rate because listeners have not finished.
- Specific event types carrying oversized payloads or requiring extra processing steps.

Measure deserialization, business handlers, downstream calls, and commits separately. A single aggregate listener duration metric cannot pinpoint which code segment is bottlenecked.

## 6. Finding hot partitions and key skew

Kafka only guarantees ordering within a single partition. Producers commonly select partitions by key to keep events for the same entity in one partition. This preserves per-key order yet turns a high-volume key into a hot key.

Example:

| Partition | Ingress records/s | Consumer records/s | Lag growth/s |
|---|---:|---:|---:|
| 0 | 8,000 | 7,900 | +100 |
| 1 | 1,000 | 1,500 | -500 |
| 2 | 900 | 1,300 | -400 |
| 3 | 1,100 | 1,400 | -300 |

Total consumer throughput may nearly match total ingress, yet partition 0 still falls behind. Idle consumers on other partitions cannot pick up partition 0 unless group assignment and partition ownership change.

### Inspecting key distribution

- Sample keys and count frequencies over short intervals.
- Compare bytes/records in and lag per partition.
- Inspect producer partitioners, key serializers, and null-key ratios.
- Check whether one tenant, customer, account, or entity is generating abnormal traffic.
- Check for key format changes causing distinct keys to hash to the same value.

Never log full keys if they contain PII or sensitive data. Use hashes or aggregated counters per group to analyze distribution.

### Handling hot keys

1. **Reduce per-event work:** optimize queries, cache reference data, eliminate redundant computation.
2. **Batch downstream:** group multiple events into bulk transactions or batch APIs when business semantics allow.
3. **Isolate workloads:** route heavy events or large tenants to dedicated topics or partitioning strategies when needed.
4. **Increase partitions:** helps only if key distribution can spread further; identical keys still route to a single partition under current partitioners.
5. **Intentional key sharding:** append shard/salt suffixes only if altered ordering is acceptable or the application re-establishes order.

Never add random suffixes to keys arbitrarily. That spreads load yet breaks per-entity ordering. If sharding is required, design per-entity sequence/version tracking, routing tables, and merge/ordering logic before deployment.

### Does adding partitions solve it?

Adding partitions raises maximum consumer group parallelism and provides finer load-distribution units. However:

- A single specific key still maps to one partition.
- Default hash partitioning can remap existing keys to different partitions after partition expansion, breaking continuity between old and new records for the same key.
- Adding partitions does not automatically add consumer instances or downstream capacity.
- Every extra partition adds overhead to brokers, file handles, replication, and recovery.

For topics requiring per-key ordering, evaluate migration impact before increasing partitions.

## 7. Consumer groups lacking parallelism

A partition can be assigned to at most one consumer in the same group at any point in time. Thus:

\[
ActiveConsumers \leq AssignedPartitions
\]

If a topic has 6 partitions and the group has 12 consumers, at most 6 consumers receive partitions; the rest remain idle. Conversely, with only 2 consumers for 12 partitions, each consumer handles multiple partitions.

Check:

- Topic partition count.
- Active member count.
- Partitions assigned per member.
- Spring listener container `concurrency`.
- Actual replica/pod count after autoscaling.
- Whether any member is continuously joining/leaving the group.

Spring Boot example:

~~~yaml
spring:
  kafka:
    listener:
      concurrency: 4
    consumer:
      group-id: orders-consumer
      enable-auto-commit: false
      max-poll-records: 200
~~~

`concurrency` is the number of consumer threads managed by the listener container inside each application instance. Running 3 pods with concurrency 4 yields up to 12 consumer members in the group. Active consumers remain capped by assigned partition count.

Scale pods or concurrency when:

- Enough partitions exist to distribute load.
- CPU/DB/downstream have headroom.
- Consumers are not bottlenecked by a single hot partition.
- Rebalance overhead does not outweigh scaling gains.

Scaling consumers while the database is already saturated can increase DB timeouts, slowing handlers further and accelerating lag growth.

## 8. Finding bottlenecks inside the consumer application

### CPU and deserialization

If CPU is high:

- Profile handlers and serializers/deserializers.
- Inspect JSON parsing, schema lookups, compression/decompression, and object allocations.
- Avoid excessive temporary allocations or serializing identical data repeatedly.
- Use batch/bulk operations where suitable.
- Check container CPU throttling; overly tight CPU requests/limits throttle containers even when the host has spare capacity.

If CPU is low yet throughput is low, check wait times on locks, network, databases, semaphores, or thread pools.

### GC and heap

Large payloads or oversized batches raise allocation rates and GC pauses:

- Track heap usage, allocation rates, GC pause times, and old-gen occupancy.
- Avoid holding large batches in memory during sequential processing.
- Size payload limits and `max.poll.records` according to available RAM.
- Check for leaks from unbounded caches, maps, or retry queues.

Increasing heap does not fix memory leaks or oversized batches; it merely delays when failures surface.

### Thread pools and lock contention

If listeners hand work off to an executor:

- Monitor queue depth, active threads, rejected tasks, and task durations.
- Use bounded queues to apply backpressure.
- Never commit offsets before async tasks complete if processing-before-commit semantics are required.
- If tasks complete out of order, track contiguous offset completion per partition so you never commit past unfinished records.

An unbounded queue can make Kafka lag drop while in-JVM backlogs grow until OOM. Put queue depth on the same dashboard as Kafka lag.

## 9. When downstream systems are bottlenecked

Consumers may fetch quickly yet process slowly because every record writes to a database, calls an API, or publishes to another service.

### Database saturation

Symptoms:

- HikariCP active connections hit max while pending threads rise.
- Connection acquisition timeouts or query timeouts.
- High DB CPU/IO, lock waits, and deadlocks.
- Query p95/p99 latency climbs alongside consumer handler duration.
- Consumer throughput drops even though app CPU stays low.

Investigate:

1. Measure connection acquisition time separately from query execution time.
2. Inspect slow queries, execution plans, and indexes.
3. Check for transactions holding locks too long.
4. Compare pool size against DB connection limits and application replica count.
5. Verify whether batch inserts/updates can cut round trips.

Never blindly raise Hikari pool sizes. If the database is out of capacity, extra connections raise contention and worsen latency.

### Downstream HTTP/API saturation

Monitor:

- HTTP 429, 5xx, timeouts, and retry rates.
- Request concurrency and connection pool pending waits.
- API p95/p99 latency.
- Per-tenant or per-credential rate limits.
- Circuit breaker open/half-open states and bulkhead saturation.

When downstream returns 429/503, throttle send rates smoothly, apply exponential backoff with jitter, and honor `Retry-After` headers when provided. Never retry immediately in tight loops, as that amplifies outages.

### Retries can accelerate lag growth

If every record retries multiple times against a failing downstream, consumers spend most of their time repeating identical failing requests. A retry policy should:

- Classify transient versus permanent errors.
- Enforce a maximum retry count.
- Use exponential backoff with jitter.
- Bound per-request and total processing durations.
- Route unrecoverable errors to a DLT/quarantine per policy.
- Use circuit breakers/bulkheads to protect downstream systems.

Retries must preserve idempotency. If a request succeeded in the database yet the response timed out, a retry can duplicate writes; use business keys/idempotency keys or safe upserts.

## 10. Backpressure and rate control

Backpressure prevents consumers from pulling or spawning work faster than downstream dependencies can absorb.

Techniques:

- Lower `max.poll.records` to bound batch sizes and processing times.
- Bound executor queues and concurrent request counts.
- Apply semaphores/bulkheads around dependencies.
- Temporarily pause partitions when queues or downstream cross thresholds; resume upon recovery.
- Tune batch sizes and flush intervals.
- Lower concurrency during downstream saturation.
- Enforce per-service or per-tenant rate limiters when APIs have quotas.

Spring Kafka supports pausing/resuming listener containers and flow control tied to app health. When manually pausing partitions, ensure consumers continue polling per client requirements to keep group membership intact. Pause/resume design must handle rebalances and shutdown cleanly.

Never use pausing as a permanent substitute for error handling. When downstream stays down, alerts, circuit breakers, and recovery runbooks are required.

## 11. Targeted consumer configuration tuning

| Config | Effect | When to adjust |
|---|---|---|
| `max.poll.records` | Max records returned per poll | Batches too large or processing exceeds poll interval |
| `max.poll.interval.ms` | Max time between polls | Valid batches genuinely take longer; measure first |
| `fetch.min.bytes` | Min data broker tries to batch before returning fetch | Want larger batches and accept extra latency |
| `fetch.max.wait.ms` | Time broker waits to satisfy `fetch.min.bytes` | Balance batching versus latency |
| `max.partition.fetch.bytes` | Fetch limit from a single partition | Large records/batches constrained during fetch |
| `fetch.max.bytes` | Total data limit per fetch response | Tune overall response memory/network footprint |
| `session.timeout.ms` | How long coordinator waits for heartbeats | Tune disconnected member detection |
| `heartbeat.interval.ms` | Heartbeat cadence in classic group protocol | Align with session timeout and protocol |

Spring Boot properties example:

~~~yaml
spring:
  kafka:
    consumer:
      enable-auto-commit: false
      max-poll-records: 200
      properties:
        max.poll.interval.ms: 300000
        fetch.min.bytes: 1
        fetch.max.wait.ms: 500
        max.partition.fetch.bytes: 1048576
        fetch.max.bytes: 52428800
~~~

These are illustrative values, not universal optima. Check your Kafka client version and broker limits before applying. Fetch sizes must align with `max.message.bytes`, `message.max.bytes`, and real payloads; clients may need to handle larger record batches than expected.

### Tuning max.poll.records

If a handler takes 80 ms per record and `max.poll.records=500`, sequential batch processing alone reaches ~40 seconds, excluding deserialization, DB work, and commits. If poll intervals exceed `max.poll.interval.ms`, the consumer is treated as stalled and triggers group rebalances.

Reducing batch size keeps processing under the poll interval, though it increases poll/fetch frequency and lowers batching efficiency. Measure p95/p99 batch processing times to choose the right value.

### Tuning max.poll.interval.ms

Raise this only after confirming valid batches require longer processing and applications are still making steady progress. Setting it excessively high delays detecting hung consumers. If handlers block forever, raising the poll interval only postpones detection.

### Tuning fetch settings

Raising `fetch.min.bytes` improves batch efficiency at high load yet adds latency during low traffic. Raising fetch byte limits cuts round trips at the cost of higher memory footprint. Never adjust everything simultaneously; change one group at a time, measure before/after, and preserve rollback options.

## 12. Rebalances and offset commits

Lag can climb during rebalances because partitions temporarily stop being processed. Common causes:

- Pod restarts/deployments or liveness probes killing consumers.
- Long GC pauses, CPU throttling, or suspended processes.
- Handlers exceeding `max.poll.interval.ms`.
- Network flaps or unstable brokers/coordinators.
- Continuous membership churn in the consumer group.

Track rebalance rates, partition assignments/revocations, heartbeat failures, and commit failures. If lag spikes coincide with rebalance spikes, fix membership churn before scaling out further.

With manual acknowledgement, acknowledge only once records meet the chosen delivery semantics. With parallel processing inside the same partition, never commit offsets higher than the lowest unfinished record; otherwise, a crash can lose in-flight records.

Spring Kafka provides ack modes including `RECORD`, `BATCH`, `MANUAL`, and `MANUAL_IMMEDIATE` (details depend on version/container config). Pick the mode matching your listener logic and verify behavior across exceptions, retries, shutdowns, and rebalances.

## 13. Lag incident runbook

Proceed in order to avoid adding load to an already congested pipeline:

1. **Confirm impact:** identify topic/group, business SLA, lag trend, and whether data is lost or merely delayed.
2. **Segment lag:** locate partitions with highest lag, fastest growth, and their owning members.
3. **Compare rates:** ingress, fetch, processed, and committed records/s.
4. **Check rebalances:** member count, assignments, restarts, poll timeouts, heartbeats, and commit errors.
5. **Check hot keys:** compare ingress/lag by partition, key distribution, and payload size.
6. **Check application:** CPU, GC, handler duration, queue depth, thread pools, and deserialization.
7. **Check downstream:** DB pools/queries/locks, HTTP latency/429/5xx, timeouts, and rate limits.
8. **Apply smallest fix:** optimize queries, batching, cut retries, tune concurrency/poll/fetch, or scale if partitions and downstream have headroom.
9. **Monitor catch-up:** lag growth must turn negative; processed rate must surpass ingress during catch-up.
10. **Verify business state:** reconcile processed event counts, duplicates, missing events, ordering, and downstream consistency.

### When is emergency load shedding needed?

If downstream DB/APIs are collapsing:

- Reduce concurrency or cap concurrent requests.
- Pause a subset of partitions if needed while keeping consumer polling/heartbeats healthy.
- Temporarily throttle producer ingress or apply quotas if business allows.
- Halt tight retry loops and engage backoff/circuit breakers.
- Prioritize critical events if the architecture uses separate topics/consumer groups.

The primary goal is keeping downstream from total collapse. Lag may grow during intentional load shedding; monitor retention to ensure backlogs remain within retention windows.

## 14. Real-world diagnostic examples

### Scenario A: One partition grows lag while others stay near zero

Observations:

- Partition 4 grows at 2,000 records/s.
- Other partitions hold low lag.
- Overall consumer CPU is only 35%.
- One customer key accounts for most records in partition 4.

Conclusion: suspected hot key or key distribution skew. Adding consumers will not help because partition 4 is still processed by only one consumer in the group. Inspect business keys, tenant traffic, and per-record processing. If sharding is needed, redesign ordering/version semantics first.

### Scenario B: All partitions grow lag after deployment

Observations:

- Ingress unchanged.
- Handler p95 climbed from 40 ms to 350 ms.
- DB connection pool active connections hit max; pending waits climb.
- Query p95 spiked sharply.

Conclusion: code regression or downstream database saturation. Roll back the release if the change introduced the regression; inspect queries/indexes/transactions and pools. Never scale consumers until the database has headroom.

### Scenario C: Periodic lag spikes that drain afterward

Observations:

- Batch import generates a 20-minute burst.
- Consumer throughput exceeds ingress once the import finishes.
- Lag returns to baseline within expected windows.
- No commit errors or rebalance spikes.

Conclusion: burst is expected workload behavior. Verify catch-up time against retention/SLOs; tune capacity or batch schedules if recovery targets are missed.

### Scenario D: Low Kafka lag yet high business delay

Observations:

- Consumers commit offsets right after submitting records to an executor.
- Executor queue grows continuously.
- Database writes complete several minutes late.

Conclusion: the backlog moved out of Kafka into an internal queue. Scaling consumers could grow that queue faster. Alert on queue depth/oldest task age, cap queue size, and commit only per async completion semantics.

## 15. Actions likely to worsen incidents

| Action | Risk | Safe alternative |
|---|---|---|
| Blindly scaling consumer replicas | Idle extra consumers or overloaded DB/API | Check partition count and downstream headroom |
| Immediately adding partitions | Alters key-to-partition mapping, breaks ordering | Evaluate key semantics and migration |
| Raising `max.poll.interval.ms` to hide hung handlers | Delays detecting broken consumers | Measure batch processing and fix blocking |
| Raising `max.poll.records` | Oversized batches, high memory, timeouts/rebalances | Tune based on p95/p99 processing |
| Raising DB pool size | Increases contention, exceeds DB connection limits | Measure queries/locks and DB capacity |
| Retrying continuously on downstream errors | Amplifies load and accelerates lag | Backoff, jitter, circuit breaker, DLT |
| Resetting offsets to zero out lag | Loses or replays data | Reset only after approval and dry-run |
| Committing before async work finishes | Low Kafka lag yet lost work on crash | Manage commits by completion |

## 16. Alerts and SLOs for consumer lag

Never apply one fixed lag threshold to all topics. A 10 records/s topic and a 100,000 records/s topic have completely different baselines; some pipelines tolerate minutes of backlog while others need near-real-time delivery.

Alerts should combine:

- Total lag and maximum per-partition lag.
- Lag growth rate over 5/15-minute windows.
- Estimated catch-up time.
- Unprocessed record age or end-to-end processing latency.
- Consumer throughput versus ingress.
- Rebalance/commit failures.
- Downstream saturation and queue age.

Illustrative policy example:

| Level | Example condition | Action |
|---|---|---|
| Warning | Lag grows continuously for 10 minutes or catch-up time exceeds warning target | Inspect dashboards and trends |
| Critical | Catch-up time breaches SLA or oldest-event age nears retention/SLO | Incident response, isolate bottleneck |
| Emergency | Rapid lag growth, widespread downstream errors, or backlog nears retention | Shed load / fence workload per runbook |

Thresholds must align with SLOs, normal throughput, retention, and load-tested catch-up capacity. Alerting solely on total lag can miss a single hot partition.

## 17. Post-remediation checklist

- [ ] Total and per-partition lag stabilized or draining as planned.
- [ ] Consumer processed rate exceeds ingress long enough to catch up.
- [ ] Consumer group members and assignments are stable.
- [ ] No abnormal rebalances or commit failures remain.
- [ ] Handler latency, CPU, GC, and thread pools returned to baseline.
- [ ] Downstream databases/APIs are no longer saturated.
- [ ] Internal queues hold no hidden backlogs.
- [ ] No duplicates or missing records outside delivery policy.
- [ ] Ordering per business key preserved.
- [ ] Retention still provides enough window to clear remaining backlog.
- [ ] Root cause, before/after metrics, config changes, and rollback plan documented.

## 18. Self-check exercises

1. Which offsets calculate consumer lag, and why doesn't it always equal unprocessed business records?
2. Why measure fetch progress, processing progress, and commit progress separately?
3. If only partition 0 is growing lag, why might adding consumers not help?
4. How do hot keys affect throughput?
5. How can adding partitions impact ordering for existing keys?
6. Why can an exhausted DB connection pool increase Kafka lag even when consumer CPU is low?
7. When is lowering `max.poll.records` helpful?
8. What problems can raising `max.poll.interval.ms` conceal?
9. Why does committing offsets before async tasks finish create risk?
10. How do you estimate catch-up time while ingress continues?
11. Why is resetting offsets not a standard lag-remediation action?
12. Which dashboards/alerts reveal backlogs shifted into internal queues?

## Conclusion

Rising lag indicates an imbalance between ingress and processing/commit speed. Investigation must drill down from total lag to per-partition and per-member metrics, separating fetch, handler, commit, and downstream latencies. If lag concentrates in one partition, investigate key skew/hot keys; if all partitions grow together, look for insufficient overall throughput or a shared downstream bottleneck. If Kafka lag is low while business delay is high, check internal queues and post-commit async work.

Remediate by root cause: optimize handlers, batching, and queries; adjust concurrency only when partitions and downstream capacity allow; bound retries and apply backpressure; change key/partitioning only after evaluating ordering. Monitor catch-up time and verify end-to-end data correctness afterward. Never reset offsets or tweak all settings at once merely to make lag disappear from dashboards.

# Load Testing, Soak Testing, and Backlog Recovery Testing

Kafka may operate smoothly under normal load yet run into incidents when traffic spikes suddenly, consumers stop for an extended period, or downstream processing slows down. Load tests, soak tests, and backlog recovery tests verify three different capabilities: handling peak load, sustaining long-term stability, and catching up after disruptions.

In a KAFKA system, producers append records to topic-partitions, brokers store logs and maintain replicas, and consumer groups split partitions for processing. When producers keep writing while consumers stop or slow down, a backlog accumulates. When consumers resume, the system must process both the accumulated backlog and incoming events. Measuring messages per second over a short window does not prove that recovery capability.

This lesson explains how to design workloads, prepare test environments, measure throughput and latency, execute load/soak tests, build controlled backlogs, calculate drain rates, inject faults, and define acceptance criteria. Examples use Kafka CLI tools and standard metrics; adapt them to your actual Kafka version, clients, and deployment platform.

## 1. Goals of the Three Test Types

### 1.1. Load Testing

Load testing measures how Kafka and the application behave as traffic ramps from low volume to target load or beyond design limits. Key questions:

- What throughput does the cluster achieve for a specific message size and replication policy?
- How do p95/p99 produce latency and end-to-end latency change?
- Do CPU, disk, network, heap, GC, and request handlers still have headroom?
- Does the consumer group keep pace with producer ingress?
- When adding partitions or consumer instances, does throughput scale proportionally?
- Where is the saturation point: producer, broker, network, disk, or downstream?

A load test needs ramp-up, steady load, peak/burst, and occasionally controlled overload phases. Do not run a single fixed load level and report only average throughput.

### 1.2. Soak Testing

Soak testing sustains a steady workload for an extended period to uncover issues that surface only after hours or multiple operational cycles:

- Memory leaks, rising heap baselines, or growing direct memory.
- Increasing GC pause times over time.
- Leaked file descriptors, connections, or threads.
- Disk filling up toward retention limits or log segments failing to delete as expected.
- Compaction, indexes, page cache, and filesystem behavior altering latency.
- Consumer lag creeping upward slowly yet continuously.
- Repeated connector task restarts, Streams state restorations, or rebalances.
- Expiring certificates, credentials, or tokens.
- Monitoring metrics, logs, and alerts dropping data due to observability retention.

Soak tests typically run from several hours to several days depending on objectives. Duration must be long enough to span retention, compaction, backups, batch jobs, and representative traffic peaks.

### 1.3. Backlog Recovery Testing

Backlog recovery testing intentionally slows or stops consumers for a set period so records accumulate in topics. Consumers are then restored and drain capability is measured while producers continue writing.

Questions to answer:
- How many records and bytes accumulated in the backlog?
- How long does it take consumers to catch up?
- During drain, do consumers elevate latency or cause producer errors?
- Does the system sustain a processing rate higher than the ingest rate?
- How old is the oldest remaining record?
- Are there duplicates, missing records, ordering violations, or repeated side effects?
- If a consumer restarts mid-drain, does progress resume safely?

These three test types complement each other. Load tests find capacity ceilings; soak tests uncover long-term degradation; backlog recovery tests prove the system returns to normal after disruptions.

## 2. Defining SLOs and Acceptance Criteria

Before running tests, translate business requirements into measurable metrics. Never pick thresholds after seeing results, as it is tempting to adjust criteria to rationalize a failing test.

Sample SLO set:

| Metric | Example Target | Meaning |
|---|---:|---|
| Ingress throughput | 50,000 records/s | Rate at which producers write to the cluster |
| Produce p99 latency | Under 100 ms | Producer write-acknowledgement latency |
| End-to-end p99 | Under 2 s in steady state | Time from event creation to processing completion |
| Consumer lag | Stable, not rising continuously | Consumers keep up with producers |
| Recovery drain rate | At least 1.5x ingress | Headroom available to burn down backlog |
| Backlog recovery time | Under 20 minutes | Time to return to target lag threshold |
| Error rate | Under 0.1% | Error ratio as defined by the test |
| Data integrity | 100% of event IDs reconciled | Zero lost or corrupted records |

These numbers are examples for building a test plan. Real SLOs must reflect actual workloads, RPO/RTO, business latency, and operating costs.

### 2.1. Defining Latency Precisely

Distinguish:
- **Produce latency:** time from producer request submission to receiving acknowledgement.
- **Broker request latency:** time the broker spends processing requests per broker metrics.
- **Consumer processing latency:** time the application takes to process a record after polling.
- **End-to-end latency:** time from event creation timestamp to downstream side-effect or sink completion.
- **Backlog age:** age of the oldest unprocessed record.

Do not substitute broker request latency for end-to-end latency. Consumers might poll rapidly while database writes stall; producers might write fast while downstream backs up.

### 2.2. Setting Percentile Thresholds

Average latency hides tail latency. Record at least p50, p95, p99, and max over consistent time windows.

Do not merge all partitions into one histogram if a single hot partition could be masked by healthy partitions. Break down analysis by topic, partition, or key range when tooling supports it.

### 2.3. Defining System Scope

Document which components the test measures:
- Producer and serializer.
- Network from load generators to brokers.
- Brokers, replication, and storage.
- Consumer group and application processing.
- Downstream database or HTTP service.
- Kafka Connect or Kafka Streams.
- Monitoring and alerting pipeline.

If the database is the bottleneck, you cannot conclude Kafka lacks capacity based solely on end-to-end throughput. Conversely, you cannot claim the whole system meets SLOs just because brokers benchmark well.

## 3. Designing Representative Workloads

### 3.1. Message Size and Data Distribution

Record:
- Average, p95, and maximum sizes of keys, values, and headers.
- Mix of small, medium, and large messages.
- Compression codec and compression level.
- Ratio of null keys, repeated keys, and skewed keys.
- Header count and header sizes.
- Timestamp type and how event time is generated.

Message size directly drives bytes/s, batching, network, disk, and compression CPU. A test using only 100-byte records misrepresents production if real payloads are multi-kilobyte JSON objects.

### 3.2. Key Distribution and Partition Skew

Kafka chooses partitions using keys and the partitioner. If a few keys carry most traffic, a single partition can run hot even when total partition count is high.

Workloads should include at least three profiles:
1. **Uniform keys:** evenly distributed keys to measure overall scalability.
2. **Skewed keys:** a subset of keys carrying heavy traffic to uncover hot partitions.
3. **Null/custom partitioning:** mirrors actual application behavior if default keying is not used.

Measure record rate and byte rate per partition. High aggregate throughput with one partition's lag steadily climbing still signals an unacceptable design.

### 3.3. Producer Concurrency

Simulate production-like producer instances, threads, connections, and batching behavior. Record:
- `acks`, idempotence, and retries.
- `batch.size` and `linger.ms`.
- `compression.type`.
- `max.in.flight.requests.per.connection`.
- `buffer.memory` and `max.block.ms`.
- Delivery timeout and request timeout.
- Transactional ID if using transactions.

Do not optimize a benchmark by disabling durability or retries if production requires them. Comparing configurations must preserve identical semantics so results stay meaningful.

### 3.4. Consumer Concurrency

A consumer group can assign each partition to at most one consumer member in that group at a time. Therefore, scaling consumer instances past the partition count will not necessarily raise throughput.

Record:
- Partition count and consumer member count.
- `max.poll.records`, `fetch.min.bytes`, `fetch.max.bytes`.
- `max.poll.interval.ms` and `session.timeout.ms`.
- Internal worker threads inside each consumer.
- Batch sizes and processing duration per record.
- Commit mode and commit interval.
- Retries, pause/resume, and dead-letter behavior.

Parallel in-application consumer processing can reorder completion across workers compared to poll order. If ordering is required, tests must verify per-key/partition order and offset commits.

### 3.5. Workload Matrix

Example workload matrix for an order system:

| Profile | Message Size | Ingress | Consumer | Objective |
|---|---:|---:|---:|---|
| Baseline | 1 KB | 5,000 records/s | 5,000 records/s | Verify environment and metrics |
| Normal | 1 KB | 20,000 records/s | 20,000 records/s | Measure steady state |
| Peak | 1 KB | 50,000 records/s | 50,000 records/s | Validate high-load SLOs |
| Burst | 1 KB | 80,000 records/s for 5 min | 50,000 records/s | Observe lag growth |
| Large payload | 32 KB | 5,000 records/s | 5,000 records/s | Verify byte throughput |
| Skewed | 1 KB | 20,000 records/s | 20,000 records/s | Detect hot partitions |
| Recovery | 1 KB | 20,000 records/s | Stopped 10 min then drain | Measure backlog recovery |

This matrix is illustrative. Substitute real traffic forecasts, peak factors, message distributions, and SLOs.

## 4. Preparing the Test Environment

### 4.1. Production-Like Environment

Keep parity in:
- Kafka version and KRaft topology.
- Broker count, CPU, RAM, and JVM settings.
- Disk type, IOPS, throughput, and filesystem.
- Network bandwidth and latency.
- Topic partition count, replication factor, and min ISR.
- Retention, cleanup policy, and compression.
- Security protocols, TLS/SASL, and ACLs.
- Producer/consumer client versions.
- Connectors, Streams apps, and downstream databases.

Testing on a single broker when production runs three brokers with RF=3 fails to capture real replication and networking costs.

### 4.2. Isolating Load Generators from the Cluster

Never run all producer/consumer benchmarks on the broker hosts themselves. Generator CPU or network usage competes with Kafka and skews results.
Use multiple generator hosts when high throughput is needed. Monitor generator CPU, NICs, file descriptors, and process saturation. If generators hit 100% CPU before brokers do, you hit a load-generator ceiling rather than a Kafka limit.

### 4.3. Isolating Test Data

- Use dedicated topic names and explicit retention policies.
- Never write test events to production topics without approval and fencing.
- Assign unique event IDs for reconciliation.
- Define how test topics or data will be deleted afterward.
- Never use payloads containing real personal data or secrets.
- Ensure tests do not exhaust disk space or quotas on a shared cluster.

If testing on a production-like cluster, enforce a change window, owner, rate caps, and automated stop criteria.

### 4.4. Time Synchronization

Producers, brokers, consumers, and monitoring hosts must sync via NTP/chrony. Clock drift can make event-timestamp-based end-to-end latency negative or inaccurate.

Record source timestamps, broker timestamps, and processing timestamps. For millisecond-level timing tests, clock skew must stay smaller than acceptable error margins.

### 4.5. Verifying Observability Before Generating Load

Before starting, verify:
- Kafka broker metrics are being scraped.
- Consumer lag and per-partition lag are visible.
- Producer metrics are collected.
- Host metrics cover CPU, memory, disk, and network.
- Application metrics expose processing duration and error counts.
- Dashboards share consistent time ranges and timezones.
- Alerts detect offline partitions, ISR shrinks, disk pressure, and consumer lag.

You cannot analyze a test if the metric pipeline is incomplete or scrapes only once per minute while you are trying to inspect a 30-second burst.

## 5. Metrics to Measure

### 5.1. Producer

| Category | Metrics |
|---|---|
| Throughput | records/s, bytes/s |
| Latency | request latency p50/p95/p99, record queue time |
| Reliability | error rate, retries, record errors, timeouts |
| Buffer | buffer available bytes, waiting threads |
| Batch | batch size, compression rate, requests in flight |
| Delivery | record send rate, acknowledgement rate |

A producer can report high send rates simply while records sit in its buffer. Count only broker-acknowledged records when measuring successful throughput.

### 5.2. Broker

Monitor:
- Bytes in/out per second.
- Messages in per second.
- Produce/Fetch request rates and latency.
- Request queue time and request handler idle ratio.
- Network processor idle ratio.
- Active connections and connection creation rate.
- CPU, heap, GC pauses, and thread counts.
- Disk utilization, disk latency, queue depth, and log flushes.
- Page cache and memory pressure.
- Under-replicated partitions, offline partitions, and ISR shrink/expand events.
- Leader elections and controller/quorum health.
- Replication fetcher lag and replica catch-up.

### 5.3. Consumer

| Category | Metrics |
|---|---|
| Throughput | records/s, bytes/s |
| Lag | records behind, lag per partition |
| Age | age of the oldest unprocessed record |
| Processing | processing time p50/p95/p99 |
| Poll | records per poll, poll interval |
| Commit | commit latency, commit failures |
| Group | member count, rebalance count, assignments |
| Reliability | deserialization errors, retries, DLT rate |

Consumer lag is the offset distance between log end and committed position as computed by tooling. Zero lag does not prove end-to-end processing completed if the application commits offsets before side effects finish. Cross-check against application processing metrics and event IDs.

### 5.4. Downstream

If consumers write to a database or call services:
- Connection pool usage.
- Query latency and lock waits.
- HTTP request latency and error rates.
- Thread pool queues.
- Retry counts and circuit breaker states.
- Database write throughput.
- Deadlocks, timeouts, and saturation.

A consumer group can read Kafka rapidly while piling up a backlog in database queues. Measure each layer separately to locate the bottleneck.

## 6. Running Load Tests in Stages

A load test should follow clear phases with recorded timestamps.

### 6.1. Baseline

Run a low load to verify:
- Generators achieve the requested rate.
- Record counts at source and sink match.
- Producer acknowledgements succeed.
- Consumer group receives the expected partitions.
- Metrics and dashboards populate.
- No serializer, ACL, or network errors occur.

If the baseline is unhealthy, do not ramp up load.

### 6.2. Ramp-Up

Increase load in steps, e.g., 10%, 25%, 50%, 75%, 100% of target. Hold each step long enough for the system to stabilize and metrics to settle.

Observe where:
- Latency starts climbing sharply.
- Consumer lag flips from steady to rising.
- CPU or disk nears saturation.
- Request queues grow.
- ISR begins shrinking.
- Producer buffer waits or retries rise.

Do not advance to the next step until the current step reaches steady state.

### 6.3. Steady Load

Hold target load long enough to capture a stable baseline. Compare:
- Ingress vs. egress records/s.
- Produce and end-to-end latency.
- Consumer lag per partition.
- CPU, disk, network, and GC.
- Error/retry rates.
- Resource headroom.

A healthy steady state shows lag hovering low without drifting upward. If lag grows steadily, consumer capacity trails ingest even if producer throughput hits target.

### 6.4. Peak and Burst

Apply higher-than-normal load briefly, then return to normal. The goal is measuring burst absorption and how fast lag returns to baseline.

Do not record only peak throughput. Also record:
- Maximum lag.
- Maximum record age.
- Time to recover.
- Error rate during the burst.
- Producer throttling and backpressure.
- CPU/disk/network after the burst ends.

### 6.5. Controlled Overload

If the goal is finding the saturation point, step load beyond capacity in small increments. Set automated stop limits:
- Free disk space drops below threshold.
- Broker CPU stays pinned too high.
- Offline partitions appear.
- ISR falls below safe thresholds.
- Error rate exceeds limit.
- Producer retry storm occurs.
- Consumer lag exceeds retention limits or business RTO.

Overload tests need not break the cluster. Once the saturation point is identified, stop increasing load and restore the system to baseline.

## 7. Using Kafka Performance Tools

Kafka ships basic benchmarking utilities. They are helpful for testing brokers and network paths, though they do not replace real application workloads.

### 7.1. Producer Performance Test

Example running producer perf test with 1 KB records, 100,000 records:

~~~bash
bin/kafka-producer-perf-test.sh \
  --topic perf-load \
  --num-records 100000 \
  --record-size 1024 \
  --throughput -1 \
  --producer-props \
    bootstrap.servers=kafka-1:9092 \
    acks=all \
    compression.type=snappy
~~~

This tool generates fixed-size records and reports throughput and latency per the version's capabilities. Check `--help` on your exact Kafka release for full options.

To simulate capped throughput, set `--throughput` to a records-per-second target instead of `-1`. Run multiple generator processes when higher concurrency is needed, recording process counts and per-process rates.

### 7.2. Consumer Performance Test

Example measuring consumer reads from a topic:

~~~bash
bin/kafka-consumer-perf-test.sh \
  --bootstrap-server kafka-1:9092 \
  --topic perf-load \
  --messages 100000 \
  --group perf-consumer-group
~~~

Option syntax can vary across releases. Check `--help` on the running binary and verify consumer groups/offsets afterward.

### 7.3. Kafka Streams or Application Benchmarks

To measure end-to-end, use a production-like application:
- Producers generate events with IDs, keys, and timestamps.
- Consumers process events and persist outcomes or confirm at the sink.
- The app exports processing rates, processing durations, and error metrics.
- Event IDs can be reconciled between source and sink.

Perf tools do not simulate transactions, custom serializers, database writes, retry topics, or business logic unless explicitly built into a benchmark harness.

### 7.4. Recording Exact Configurations

Every test run must archive:
- Kafka version and JDK.
- Client library versions.
- Producer/consumer properties.
- Topic configs and partition counts.
- Replication factor and min ISR.
- Message sizes and compression.
- Generator count and host specs.
- Test duration and target rates.
- Metric outputs and start/end timestamps.

Never compare two benchmarks if their workloads or durability semantics differ.

## 8. Soak Testing: Long-Term Stability Checks

### 8.1. Choosing Duration

Pick duration based on the cycles you need to observe. For example:
- 2–4 hours for basic stability checks.
- 12–24 hours to cover daily peaks and batch jobs.
- 48–72 hours or longer to observe retention, compaction, credential rotation, or memory trends.

Duration must fit the objective; no single number fits every system.

### 8.2. Maintaining a Realistic Workload

During soak tests, keep throughput and key distribution close to steady production. You can cycle through:
- Normal load.
- Peak windows.
- Low-traffic periods.
- Batch ingests.
- Consumer restarts or rolling broker maintenance if within test scope.

Ensure the test does not accidentally alter message sizes or producer counts mid-run.

### 8.3. Detecting Resource Leaks and Degradation

Track trends over time:
- Does post-GC heap trend upward?
- Does direct buffer or native memory grow?
- Does p99 GC pause worsen over time?
- Do file descriptor and connection counts climb?
- Do thread counts grow abnormally?
- Does disk usage grow in line with retention?
- Does consumer lag drift upward despite balanced average throughput?
- Do connector tasks restart repeatedly?
- Do Streams state stores/changelogs grow beyond projections?

A single snapshot at the end is insufficient. Plot time series over uniform windows and annotate events such as restarts, rebalances, compactions, or backups.

### 8.4. Retention and Disk Growth

Estimate log storage from byte ingress and retention:

\[
Storage \approx IngressBytesPerSecond \times RetentionSeconds \times ReplicationFactor
\]

This formula is a rough estimate excluding compression, indexes, segment overhead, compaction, replication traffic, and free-space reserves.

For example, with 20 MiB/s ingress, 24-hour retention, and replication factor 3:

\[
20 \times 86{,}400 \times 3 = 5{,}184{,}000\ MiB
\]

Roughly 4.94 TiB before overhead and compression. Use real disk figures observed during tests to calibrate capacity plans.

### 8.5. Soak Tests with Fault Injection

When scope allows, introduce small, controlled faults:
- Restart a consumer instance.
- Rolling-restart a broker per runbook.
- Briefly interrupt a downstream dependency.
- Slow down processing on one consumer.
- Trigger a connector task restart.
- Perform a scheduled credential rotation.

After each fault, measure recovery time and confirm zero data errors. Do not inject multiple faults simultaneously if isolating each fault's impact is the goal.

## 9. Building a Controlled Backlog

A backlog builds whenever producer rate exceeds consumer rate or consumers pause while producers keep writing.

### 9.1. Three Ways to Build a Backlog

**Method A — Stop the consumer group**

Stop consumer instances for a set period while keeping producers running. This simply simulates a consumer outage.

**Method B — Throttle the processing rate**

Keep consumers running while adding delay or lowering worker concurrency so consumer throughput falls below ingress. This simulates slow downstream dependencies without a complete outage.

**Method C — Inject an ingest burst**

Raise producer rate above consumer capacity briefly. Afterward, return producers to normal and measure drain.

Each method yields a distinct backlog profile. Record which method was used along with start and stop timestamps.

### 9.2. Controlling Backlog Size

Estimate backlog record count:

\[
B_{records} = (\lambda_{in} - \mu_{out}) \times T
\]

Where \(\lambda_{in}\) is ingest rate in records/s, \(\mu_{out}\) is processing rate in records/s while building the backlog, and \(T\) is backlog-accumulation duration in seconds.

If consumers stop completely, \(\mu_{out} = 0\), so backlog approximates ingress rate times downtime.

For example, if producers write 20,000 records/s and consumers stop for 10 minutes:

\[
B = 20{,}000 \times 600 = 12{,}000{,}000\ records
\]

This is an initial estimate. Reconcile against log end offsets, committed offsets, and actual per-partition records.

### 9.3. Estimating Backlog Bytes

\[
B_{bytes} \approx B_{records} \times AverageRecordBytes
\]

With 12 million records averaging 1.5 KiB:

\[
B_{bytes} \approx 17.2\ GiB
\]

Actual disk footprint also depends on compression, replication factor, indexes, and segment overhead. Ensure retention and disk capacity hold the backlog plus ongoing traffic.

### 9.4. Backlog Distribution Across Partitions

Aggregate lag can hide a hot partition. Collect per-partition lag and compute:
- Maximum partition lag.
- Median and p95 lag across partitions.
- Partition with the highest record age.
- Partitions with unhealthy leaders or replicas.
- Which consumer member owns which partition.

If one key dominates traffic, the backlog can pile up in a single partition. Adding consumer instances will not help if partition count and key distribution stay unchanged.

## 10. Calculating Drain Rate and Recovery Time

This is the core of backlog recovery testing.

Let \(\lambda\) be the current ingress rate, \(\mu\) be the consumer processing rate during drain, and \(B\) be the backlog when drain begins.

For the backlog to shrink, we must have:

\[
\mu > \lambda
\]

The net drain rate is:

\[
DrainRate = \mu - \lambda
\]

Approximate drain time:

\[
T_{drain} = \frac{B}{\mu - \lambda}
\]

If \(\mu \le \lambda\), the backlog cannot shrink while producers keep writing. Increasing consumer capacity or reducing ingress is mandatory.

### 10.1. Calculation Example

Suppose:
- Producers continue writing 20,000 records/s.
- Consumers can process 50,000 records/s.
- Initial backlog is 12 million records.

Then:

\[
DrainRate = 50{,}000 - 20{,}000 = 30{,}000\ records/s
\]

\[
T_{drain} = \frac{12{,}000{,}000}{30{,}000} = 400\ seconds
\]

Roughly 6 minutes 40 seconds, excluding warm-up, rebalances, database throttling, or throughput variance.

### 10.2. Byte-Based Formula

When message sizes vary, calculate in bytes as well:

\[
DrainBytesPerSecond = ConsumerBytesPerSecond - IngressBytesPerSecond
\]

\[
T_{drain} \approx \frac{BacklogBytes}{DrainBytesPerSecond}
\]

Track both record rate and byte rate. Consumers may hit high records/s with small messages yet fail with large payloads.

### 10.3. Example of an Undrainable Backlog

Producers write 30,000 records/s while consumers process 28,000 records/s:

\[
DrainRate = 28{,}000 - 30{,}000 = -2{,}000
\]

The backlog keeps growing by 2,000 records every second. Even though consumers are back online, the system has not recovered.

You must increase processing capacity, apply controlled ingress throttling, or enforce producer backpressure. Never mark recovery successful merely because the consumer group came back online.

### 10.4. End-to-End Recovery Time

Realistic recovery time should include:
1. Detection time: detecting the consumer outage or rising lag.
2. Decision time: identifying the cause and choosing an action.
3. Restore time: starting consumers/dependencies and completing rebalances.
4. Warm-up time: warming caches, connection pools, and state stores.
5. Drain time: burning down the backlog.
6. Stabilization time: lag and record age returning within SLO bounds.

Measuring each component reveals where to optimize. Measuring only from consumer process startup ignores incident detection and triage time.

## 11. Executing a Backlog Recovery Test

### 11.1. Initial State

Before creating a backlog:
- Producers and consumers are in steady state.
- Lag is near baseline.
- Brokers, ISR, and KRaft quorum are healthy.
- Disk has ample free space.
- Downstream databases/services are unsaturated.
- Event IDs and sink reconciliation are working.
- Baseline ingress and processing rates are recorded.

### 11.2. Building the Backlog

1. Select a dedicated test topic and consumer group.
2. Record committed offsets and log end offsets per partition.
3. Stop consumers or throttle their processing rate.
4. Keep producers running at the target rate.
5. Hold backlog accumulation per the test plan.
6. Watch disk, retention, partition lag, and oldest record age.
7. Stop building the backlog upon hitting the target or a stop condition.

Never build a backlog larger than storage and retention can retain. If records expire past retention before consumers read them, the test induces unintended data loss.

### 11.3. Restoring Consumers

1. Start consumers with the chosen configuration.
2. Wait for group join and partition assignment to complete.
3. Verify consumer processing rate exceeds ingress.
4. Watch lag drop across each partition.
5. Watch processing latency and downstream saturation.
6. Check retry/DLT rates and duplicate events.
7. Keep producers at normal rate throughout the entire drain.
8. Record when lag and record age return to target thresholds.

### 11.4. Verifying Post-Drain Stability

Once the backlog is drained:
- Hold steady workload for an additional window.
- Verify lag does not climb again.
- Verify the consumer group is not rebalancing repeatedly.
- Reconcile sink counts and event IDs.
- Check database connection pools and queues.
- Check retry topics and DLTs.
- Verify broker disk, ISR, and request latency returned to baseline.
- Verify remaining capacity if temporary consumer scale-up is scaled back down.

Recovery is complete only once the system returns to steady state and data is reconciled.

## 12. Testing Failure and Recovery

### 12.1. Consumer Process Failure

Scenario:
- Stop one consumer instance while the group is processing.
- Observe the rebalance and partition reassignment time.
- Restart the instance.
- Verify offset commits and duplicate handling.
- Measure lag and time to recover.

If consumers commit offsets before side effects finish, a crash can lose processing. If they commit after side effects, a crash can produce duplicates. Applications need appropriate idempotency or transaction strategies.

### 12.2. Broker Rolling Restart

Scenario:
- Pick a broker hosting partition replicas.
- Perform a rolling restart per runbook.
- Monitor leader election, ISR, and producer retries.
- Check consumer fetch latency and lag.
- Wait for replicas to catch up before proceeding.

Do not restart multiple brokers simultaneously in a basic test. Ensure topic replication factor and min ISR tolerate the planned outage.

### 12.3. Network Degradation

In a dedicated test environment, you can simulate latency or packet loss across:
- Producer-to-broker.
- Broker-to-broker replication.
- Consumer-to-broker.
- Consumer-to-database.

Measure request timeouts, retries, reconnects, and lag. Inject network faults only when scope is bounded and networking can be restored immediately.

### 12.4. Downstream Outage

Pause or throttle the database/service consumers depend on:
- Verify whether consumers pause or retry as designed.
- Verify retries do not cause a retry storm.
- Verify thread pools and connection pools do not exhaust.
- Verify DLQs receive failing events properly.
- Once downstream recovers, measure drain rate and duplicate behavior.

### 12.5. Connect and Streams

If using Kafka Connect:
- Stop one worker.
- Observe task rebalancing.
- Restore the worker.
- Check connector offsets and sink/source behavior.
- Measure time until tasks return to `RUNNING`.

If using Kafka Streams:
- Stop one instance.
- Watch rebalancing and state restoration from changelogs.
- Inspect local state, standby replicas if enabled, and processing lag.
- Confirm outputs are neither missing nor duplicated beyond designed semantics.

## 13. Backpressure and Recovery Bottlenecks

Raising consumer concurrency does not always help. Consumers can be bottlenecked by:
- Partition count.
- Key skew.
- CPU and serialization.
- Database throughput.
- External API rate limits.
- Thread pools and connection pools.
- Network bandwidth.
- Broker fetch capacity.
- Garbage collection.
- Retry/DLT handling.

### 13.1. When to Scale Consumer Instances?

Add members when:
- Enough partitions exist to assign.
- Consumers process independently per partition/key.
- Brokers and downstream still have headroom.
- Rebalance overhead does not outweigh gains.
- Each instance has sufficient resources for its workload.

Do not scale members past the partition count expecting all instances to process concurrently. Excess members receive no partition assignments.

### 13.2. When to Increase Partitions?

Adding partitions can raise parallelism yet impacts:
- Key-to-partition mapping when using the default partitioner.
- Per-key ordering.
- Consumer group assignments.
- File descriptors, metadata, and broker overhead.
- Rebalances and storage distribution.

Never increase partitions mid-recovery during an incident without assessing impact. It can be an architectural change requiring separate migration and testing.

### 13.3. Throttling Ingress or Applying Backpressure

If consumer capacity cannot grow fast enough:
- Reduce producer rates or throttle upstream.
- Enforce per-client quotas/rate limits.
- Prioritize critical events per business policy.
- Pause non-essential batch jobs.
- Increase downstream capacity before scaling consumers.
- Cap retries to prevent retry storms.

Backpressure stabilizes the system yet can raise upstream latency. Clearly define application behavior when producers are throttled.

## 14. Data Integrity and Ordering During Tests

High throughput is meaningless if records are lost or processed incorrectly.

### 14.1. Event IDs and Reconciliation

Every test event should carry:
- Unique event ID.
- Business key.
- Per-key sequence number if verifying ordering.
- Producer timestamp.
- Payload checksum or deterministic value.
- Test run ID.

After the test, reconcile:
- Count of events broker-acknowledged to producers.
- Count of events successfully processed by consumers.
- Count of events in retry topics/DLT.
- Count of duplicate events.
- Count of missing events.
- Whether event IDs are out of order for any key.

Never naively compare raw topic record count against database row count if the sink performs deduplication or business filtering. Define expected transformations explicitly.

### 14.2. At-Least-Once and Duplicates

Under at-least-once processing, consumers can reprocess records after crashes or when offset commits are not atomic with side effects. Tests must verify downstream idempotency.

Use unique constraints on event IDs, idempotency keys, or inbox tables depending on architecture. Record duplicate counts and confirm no repeated side effects occur.

### 14.3. Ordering

Kafka guarantees ordering within a partition. Ordering tests must:
- Use fixed keys so events with the same key land in the same partition.
- Attach monotonically increasing sequence numbers per key.
- Verify ordering at both consumers and sinks.
- Verify whether retries/DLTs alter processing order.
- Test parallel processing inside consumer applications.

Do not require total ordering across partitions unless the architecture provides that guarantee.

## 15. Analyzing Results and Finding Bottlenecks

### 15.1. Producer Bottleneck

Symptoms:
- High producer CPU.
- CPU-heavy serialization or compression.
- Full buffer pool, rising waiting threads.
- Growing producer record queue times.
- Network unsaturated yet low throughput.

Inspect serializers, batching, compression, thread counts, and generator capacity.

### 15.2. Broker/Network Bottleneck

Symptoms:
- Broker CPU/network/disk near saturation.
- Elevated Produce/Fetch request latency.
- Low request handler idle ratio.
- Replication fetcher lag or ISR shrinks.
- High cross-AZ traffic.
- Increasing producer retries and timeouts.

Inspect partition distribution, broker capacity, disk IOPS/throughput, network paths, and replication traffic.

### 15.3. Consumer Bottleneck

Symptoms:
- Producer steady yet lag climbing.
- Growing consumer processing duration.
- Low poll rates or small batches.
- High consumer CPU or downstream wait time.
- One partition lagging far behind the rest.
- Frequent rebalances.

Inspect partition assignments, key skew, application thread pools, database performance, and commit strategies.

### 15.4. Backlog Not Shrinking

If lag refuses to drop, measure ingress and processing rates in the same units. Verify whether consumers are actually completing records or merely polling and retrying.

Check:
- Is consumer throughput truly higher than ingress?
- Is a partition stuck on a poison message?
- Is retry delay too long?
- Is downstream rate-limiting?
- Is the consumer rebalancing continuously?
- Are committed offsets advancing?
- Is retention deleting records before processing?

Do not blindly scale consumers when a poison message or downstream failure is the root cause.

## 16. Stop Conditions and Test Safety

Define stop conditions before running:
- Offline partitions appear.
- Controller quorum becomes unhealthy.
- ISR drops below durability threshold.
- Free disk space crosses safety margin.
- Broker CPU or network stays saturated too long.
- Producer error rate exceeds threshold.
- Consumer lag exceeds storage/retention budget.
- Downstream database risks impacting other workloads.
- Load generators lose rate control.
- Signs of test data entering out-of-scope production topics.

On stop:
1. Stop ramping load.
2. Drop producers to baseline or halt per runbook.
3. Restore consumers/downstream.
4. Verify broker and controller quorum health.
5. Monitor backlog drain.
6. Reconcile event IDs and data.
7. Document timestamp and stop reason.

Never delete topics or reset offsets during investigation before preserving needed evidence.

## 17. Test Result Reporting

A useful report tells readers what workload ran, what conditions changed, and whether results met SLOs.

### 17.1. Test Metadata

| Field | Value |
|---|---|
| Test run ID | |
| Kafka version | |
| Cluster topology | |
| Broker count / controller count | |
| Topic / partition count | |
| Replication factor / min ISR | |
| Producer client/version | |
| Consumer client/version | |
| JDK / Spring Kafka | |
| Message size distribution | |
| Compression / `acks` | |
| Generator count | |
| Test duration | |
| Downstream dependencies | |

### 17.2. Phase-by-Phase Results

| Phase | Ingress records/s | Consumer records/s | p99 latency | Max lag | Error rate |
|---|---:|---:|---:|---:|---:|
| Baseline | | | | | |
| Ramp 25% | | | | | |
| Ramp 50% | | | | | |
| Ramp 75% | | | | | |
| Target steady | | | | | |
| Peak/burst | | | | | |
| Backlog drain | | | | | |
| Stabilization | | | | | |

### 17.3. Backlog Recovery Results

Specify:
- Backlog records/bytes when drain started.
- Ingress rate during drain.
- Consumer processing rate during drain.
- Net drain rate.
- Rebalance/warm-up duration.
- Time until lag reached target threshold.
- Age of oldest record.
- Duplicate/missing event counts.
- Error/retry/DLT counts.
- Resource utilization during drain.
- Overall recovery time.

### 17.4. Findings and Actions

Each finding should include:
- Symptom and metric evidence.
- Confirmed root cause or hypothesis to test.
- Impact on SLOs.
- Remediation action.
- Owner and deadline.
- Retest required for verification.

Never write "Kafka is slow" without specifying the topic/partition, metric, timestamp, and workload.

## 18. Hands-On Labs

### Lab 1 — Baseline and Load Ramp

1. Create a test topic with appropriate partitions and replication factor.
2. Run producer perf test at low volume.
3. Run consumer perf test and inspect lag.
4. Step up throughput incrementally.
5. Record p95/p99 latency, broker CPU/disk/network, and consumer lag.
6. Identify where saturation begins.

Deliverables: workload table, dashboards, and bottleneck analysis.

### Lab 2 — Soak Test

1. Select a representative steady workload.
2. Run continuously for at least one defined test cycle.
3. Collect heap, GC, disk usage, file descriptors, connections, and lag.
4. Annotate restarts, rebalances, and compactions.
5. Compare metrics at start, middle, and end of the run.
6. Identify abnormal upward trends.

Deliverables: time-series charts and list of detected degradations/leaks.

### Lab 3 — Backlog Recovery

1. Record baseline ingress and consumer rates.
2. Stop consumers for a controlled window.
3. Keep producers writing.
4. Record backlog records/bytes per partition.
5. Start consumers at initial concurrency.
6. Measure drain rate and recovery time.
7. Scale concurrency or tune downstream if drain misses SLO.
8. Reconcile event IDs, duplicates, and ordering.

Deliverables: drain forecast calculation vs. actual recovery time.

### Lab 4 — Consumer/Downstream Failure

1. Keep producers at normal rate.
2. Pause downstream or throttle database speed.
3. Observe consumer retries, pauses, lag, and DLT.
4. Restore downstream.
5. Measure drain time and check for duplicates.
6. Write a runbook for handling poison messages.

Deliverables: failure/recovery timeline and backpressure recommendations.

## 19. Common Anti-Patterns

- **Measuring only records/s:** ignores message size, latency, errors, and data integrity.
- **Running benchmarks on broker hosts:** generators compete with brokers for resources.
- **Disabling replication or acks for pretty numbers:** results fail to represent production semantics.
- **Using only tiny messages:** understates real network and disk pressure.
- **Using uniform keys when production is skewed:** misses hot partitions.
- **Scaling consumers indefinitely:** partition counts or downstream remain the bottleneck.
- **Tracking aggregate lag only:** hides a single stuck partition.
- **Checking only that consumer processes are online:** does not prove offsets advance.
- **Stopping producers during backlog drain:** underestimates recovery difficulty under live traffic.
- **Skipping event-ID reconciliation:** risks missing dropped records or duplicates.
- **Running soak tests too briefly:** misses retention, compaction, or slow leaks.
- **Lacking stop conditions:** risks impacting shared clusters or other workloads.
- **Not saving test configurations:** prevents reproducing and comparing runs.
- **Treating average throughput as the SLO:** tail latency and recovery times can still fail.

## 20. Production Checklist

### Before the Test
- [ ] SLOs and acceptance criteria are defined upfront.
- [ ] Workloads cover representative message sizes, key distributions, and peak profiles.
- [ ] Cluster versions, topology, and topic configs are documented.
- [ ] Generators are isolated from broker hosts.
- [ ] Test topics and data are isolated.
- [ ] Clocks and monitoring are verified.
- [ ] Stop conditions and test coordinators are assigned.

### Load Testing
- [ ] Baseline succeeded.
- [ ] Ramp-up uses steps with steady windows.
- [ ] Peaks/bursts are measured.
- [ ] Producer acknowledged throughput and p99 latency are recorded.
- [ ] Consumer lag is tracked per partition.
- [ ] Broker CPU, disk, network, GC, and ISR are tracked.

### Soak Testing
- [ ] Workload remains steady for the planned duration.
- [ ] Post-GC heap and native memory are monitored.
- [ ] Disk growth and retention are verified.
- [ ] Connections, threads, and file descriptors are tracked.
- [ ] Compaction, backups, batches, and maintenance are observed if in scope.
- [ ] Lag does not drift continuously upward.

### Backlog Recovery
- [ ] Backlog is built under control within retention/capacity limits.
- [ ] Ingress and processing rates are measured in matching units.
- [ ] Drain rate exceeds zero and meets target.
- [ ] Lag and oldest record age return within SLO bounds.
- [ ] Consumer rebalances and downstream saturation are monitored.
- [ ] Duplicates, missing events, and ordering are reconciled.
- [ ] Steady state is confirmed after drain.

### After the Test
- [ ] Results, configs, and metric evidence are archived.
- [ ] Topics/test data are handled per cleanup plan.
- [ ] Cluster returns to baseline.
- [ ] Findings have owners and action items.
- [ ] Tests are reproducible from the report.

## 21. Conclusion

Load testing reveals how much load Kafka can sustain; soak testing reveals whether stability holds over time; backlog recovery testing proves a consumer group can catch up after disruptions while producers keep running.

The essential condition for backlog draining is that processing rate must exceed ingress rate. Calculate drain time beforehand, measure per partition, watch the age of the oldest record, and reconcile data via event IDs. If consumers merely match or trail ingest speed, the backlog will never clear even with consumer processes running.

A passing test suite must simultaneously prove throughput, tail latency, durability, data integrity, recovery time, and resource headroom. Document workloads and configurations thoroughly so tests remain repeatable after every change to Kafka, clients, partitions, brokers, or downstream services.

## References

- Apache Kafka Documentation — Monitoring: https://kafka.apache.org/documentation/#monitoring
- Apache Kafka Operations — Basic Kafka Operations: https://kafka.apache.org/documentation/#basic_ops
- Apache Kafka Producer Configs: https://kafka.apache.org/documentation/#producerconfigs
- Apache Kafka Consumer Configs: https://kafka.apache.org/documentation/#consumerconfigs
- Apache Kafka Performance tools: https://kafka.apache.org/documentation/#perf
- Apache Kafka Connect Monitoring: https://kafka.apache.org/documentation/#connect_monitoring
- Apache Kafka Streams Monitoring: https://kafka.apache.org/documentation/#streams_monitoring
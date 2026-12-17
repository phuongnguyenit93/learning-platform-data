# Deploying a Kafka Tier and Verifying Replay When the Ingester Stops

Kafka can sit between the Jaeger Collector and trace storage to temporarily buffer span batches while the Ingester is stopped or the backend is slow. When the Ingester comes back online, the consumer group resumes reading unprocessed records from its committed offset and writes spans to storage. This mechanism absorbs brief disruptions, but it only works properly if the topic still retains the records, the consumer group is preserved, and the pipeline acknowledges offsets only after storage writes succeed.

This hands-on exercise builds a Collector → Kafka → Ingester → trace storage → Jaeger Query pipeline, then stops the Ingester while continuing to send traces. You will observe records accumulating in the topic, consumer lag climbing, and lag dropping once the Ingester restarts. Next, you will simulate a process crash while a record is awaiting storage, confirm the offset was not committed, and verify the record is redelivered after restart. These two scenarios differ: stopping the Ingester before it reads records only builds a backlog; crashing before commit specifically tests redelivery of an in-flight record.

The key requirement is keeping the same consumer group across restarts and configuring acknowledgement properly. If an offset commits before storage writes finish, Kafka may skip records even though traces were never saved. If an offset has not committed yet storage succeeded before a crash, records may be reprocessed and written again. Hence, the expected guarantee is at-least-once delivery, not exactly-once.

## Learning Objectives

After this lesson, you can:

- Provision a Kafka topic for trace telemetry and configure partitions and retention.
- Connect the Jaeger Collector to Kafka using the Kafka exporter.
- Connect the Jaeger Ingester to Kafka using the Kafka receiver.
- Write spans to the storage backend used by Jaeger Query.
- Distinguish Kafka backlog from searchable traces.
- Stop the Ingester, continue sending traces, and measure consumer lag.
- Restart the Ingester with the same consumer group to drain the backlog.
- Simulate a crash while a storage write remains unacknowledged.
- Compare committed offsets before and after the crash to prove redelivery.
- Explain message marking, exporter queues, and retries.
- Recognize duplicates from at-least-once delivery and avoid accidental offset resets.
- Write a lab report backed by Trace IDs, Span IDs, partitions, and offsets.

## 1. Lab Architecture

The pipeline consists of four data and processing layers:

1. The Collector receives OTLP from applications and publishes records to Kafka.
2. Kafka retains records in topics by partition, offset, and retention.
3. The Ingester consumes records and writes spans to trace storage.
4. Jaeger Query reads trace storage to serve Search and Trace details.

~~~mermaid
flowchart LR
    A["Application / OTLP generator"] -->|OTLP gRPC/HTTP| C["Jaeger Collector"]
    C -->|Kafka exporter| K[("Kafka topic: jaeger-spans")]
    K -->|Kafka receiver| I["Jaeger Ingester"]
    I -->|Storage exporter| S[("Trace storage")]
    S --> Q["Jaeger Query"]
    Q --> U["Jaeger UI"]
~~~

Kafka serves as an intermediate buffer. Jaeger Query does not search traces directly inside Kafka topics. If the Collector publishes successfully while the Ingester is stopped, records reside in Kafka while the Jaeger UI cannot yet find the Trace IDs.

### States to Observe

| State | Evidence | Meaning |
|---|---|---|
| Collector accepted | Receiver metrics/logs | The Collector received spans |
| Kafka produced | Producer success, topic offset | The broker accepted the record per acknowledgement policy |
| Ingester assigned | Consumer group assignment | Partitions were assigned to the consumer |
| Ingester consumed | Consumer progress/logs | The Ingester read the record |
| Storage acknowledged | Storage exporter result | The backend acknowledged the write per configuration |
| Offset committed | Consumer group offset | Records up to the offset are confirmed processed |
| Searchable | Jaeger Query finds Trace ID | Trace is queryable |

Do not treat Kafka produce success as proof that traces are stored. Nor treat zero consumer lag as a substitute for verifying storage and Query.

## 2. Distinguishing Backlog from Redelivery

Two scenarios are often lumped together as "replay," yet they test different behaviors.

### Scenario A — Ingester Stopped Before Receiving Records

- No Ingester consumers are running.
- The Collector keeps publishing to Kafka.
- Log-end offset increases.
- Consumer group committed offset stays stationary.
- Consumer lag rises.
- When the Ingester restarts with the same group ID, it reads waiting records.

This is backlog draining. Those records were never read by a consumer beforehand, so this is not strictly redelivery of an already-processed record.

### Scenario B — Ingester Crashes Before Committing Offset

- The Ingester received a record from Kafka.
- The storage write has not yet been confirmed successful.
- With post-processing acknowledgement, the record's offset is not yet committed.
- The process crashes.
- The consumer group restarts from its prior committed offset.
- Kafka redelivers the uncommitted record to the consumer.

This is redelivery. If storage actually committed the write while the process crashed before committing the offset, the record can be redelivered and written again.

| Characteristic | Backlog after stopping Ingester | Redelivery after crash |
|---|---|---|
| Was the record already read by consumer? | No | Potentially yes |
| Was the offset committed? | Not yet reached | In-flight record not yet committed |
| What happens on restart? | Consumer reads queued backlog | Consumer rereads from committed offset |
| Can duplicate writes occur? | Usually no on first read | Yes, if storage write succeeded before crash |
| Test objective | Catch-up capability | Delivery guarantee and offset acknowledgement |

This exercise runs both scenarios to avoid drawing false conclusions about Kafka behavior.

## 3. Preparing the Lab Environment

Use a dedicated environment consisting of:

- A Kafka cluster or single lab broker.
- Jaeger v2 Collector.
- Jaeger v2 Ingester.
- Jaeger v2 Query.
- Elasticsearch or OpenSearch as trace storage.
- An OTLP generator or test application.
- Kafka command-line tools.
- Tools to inspect logs and metrics.

Use isolated resource names:

| Component | Example name |
|---|---|
| Kafka topic | `jaeger-spans-lab` |
| Consumer group | `jaeger-ingester-lab` |
| Service name | `kafka-replay-lab` |
| Run A | `ingester-paused-a` |
| Run B | `ingester-crash-b` |
| Storage index prefix | `jaeger-lab` |

These names are lab examples. Adapt them to your environment and ensure Jaeger Query reads from the exact backend the Ingester writes to.

### Prerequisites

- Kafka broker is healthy with sufficient disk space.
- Topic has an appropriate partition count.
- Topic retention exceeds the expected outage and catch-up duration.
- Collector can publish records to the topic.
- Ingester has permissions to consume the topic and group.
- Storage can accept writes and Jaeger Query can read data.
- Components share the same encoding.
- Ingester can be stopped and started without affecting other workloads.
- A Trace ID/Span ID manifest exists for reconciliation.

With a single-broker lab, replication factor must be `1` because a broker cannot create more replicas than available brokers. In production, use higher replication factors and configure `min.insync.replicas` to match durability needs. Do not infer production fault tolerance from a single-broker setup.

## 4. Creating the Kafka Topic

Create the topic before starting the Collector if automatic topic creation is disabled on the broker. Example:

~~~bash
kafka-topics.sh --bootstrap-server kafka:9092 \
  --create \
  --topic jaeger-spans-lab \
  --partitions 3 \
  --replication-factor 1
~~~

Inspect the topic:

~~~bash
kafka-topics.sh --bootstrap-server kafka:9092 \
  --describe \
  --topic jaeger-spans-lab
~~~

Record:

- Partition count.
- Replication factor.
- Leader and ISR per partition.
- Retention time/bytes.
- Cleanup policy.
- Producer and consumer ACLs.

### Partition Count

Partitions enable parallel processing within a consumer group. Inside a consumer group, each partition is assigned to at most one consumer at a time. Therefore, partition count bounds how many Ingester consumers can process in parallel.

Three partitions in the lab let you observe record distribution and consumer assignment. Do not raise partitions solely to add replicas if the storage backend lacks capacity to absorb higher concurrent writes.

### Retention

Kafka retains records according to retention policy, not until the Ingester finishes reading them. If the Ingester stays down longer than retention, older records may be deleted even though the consumer group has not processed them yet.

Choose retention larger than:

~~~text
outage duration + restart time + catch-up time + safety margin
~~~

Also size disk for incoming rate, record size, compression, and replication factor.

## 5. Checking the Consumer Group Before Running

A consumer group tracks consumption progress in Kafka. In this lab, use a fixed group ID such as `jaeger-ingester-lab`.

Inspect the group:

~~~bash
kafka-consumer-groups.sh --bootstrap-server kafka:9092 \
  --group jaeger-ingester-lab \
  --describe
~~~

If the group does not exist yet, Kafka may not display offsets until a consumer starts and commits for the first time.

Key columns to read:

- `CURRENT-OFFSET`: offset committed by the consumer group, i.e., the next position to read.
- `LOG-END-OFFSET`: latest offset currently in the partition.
- `LAG`: number of records behind the log end as calculated by Kafka.
- `CONSUMER-ID`/`HOST`/`CLIENT-ID`: consumer currently holding the partition, if active.

Save an offset snapshot before each scenario. Compare per partition rather than looking only at total lag.

### Do Not Use the Primary Consumer Group with Console Consumer

If inspecting records with `kafka-console-consumer.sh`, pass a separate group ID for the inspection tool. Never reuse `jaeger-ingester-lab`, because the console consumer will join the same group and can steal partitions from the Ingester, skewing lab results.

## 6. Configuring Jaeger Collector to Publish to Kafka

The Collector receives OTLP and exports traces to the topic. Minimal example configuration:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

exporters:
  kafka:
    brokers:
      - kafka:9092
    traces:
      topic: jaeger-spans-lab
      encoding: otlp_proto

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: []
      exporters: [kafka]
~~~

This is an illustrative configuration for a Jaeger v2/Collector distribution bundling the Kafka exporter. Verify the component list and schema of your exact Jaeger image; not every Jaeger build includes every Contrib component.

### Key Fields

- `brokers`: broker addresses reachable by the Collector.
- `traces.topic`: topic holding trace records.
- `encoding`: payload format, e.g., OTLP Protobuf.
- `receivers.otlp`: endpoint receiving data from SDKs/agents.

The Ingester must use the same topic and encoding. A mismatched topic name or encoding can leave both processes healthy while unable to process each other's data.

### Producer Acknowledgement

In production, inspect producer acknowledgements, retries, compression, and TLS/SASL. Producer success confirms Kafka delivery per the configured acknowledgement policy. It does not prove the Ingester read the record or storage persisted the span.

Topic replication factor, `min.insync.replicas`, and producer `acks` must be designed together. `acks=all` provides no durability if the topic has only one replica.

## 7. Configuring the Ingester to Read Kafka and Write to Storage

The Ingester uses the Kafka receiver and Jaeger storage exporter. Example:

~~~yaml
receivers:
  kafka:
    brokers:
      - kafka:9092
    traces:
      topics:
        - jaeger-spans-lab
      encoding: otlp_proto
      initial_offset: earliest

exporters:
  jaeger_storage_exporter:
    trace_storage: primary_store

extensions:
  jaeger_storage:
    backends:
      primary_store:
        elasticsearch:
          server_urls:
            - http://elasticsearch:9200

service:
  extensions: [jaeger_storage]
  pipelines:
    traces:
      receivers: [kafka]
      processors: []
      exporters: [jaeger_storage_exporter]
~~~

This example outlines pipeline structure. Add authentication, TLS, index settings, resource limits, and backend options per environment. If using OpenSearch, Cassandra, or another backend, configure the corresponding supported storage extension.

### Meaning of `initial_offset`

`initial_offset: earliest` only determines the starting position when a consumer group has no committed offset yet. Once the group has committed offsets, Kafka resumes from the committed offset. This is why you must keep the same group ID after stopping the Ingester.

Creating a new group or deleting the old group can make the consumer start over from `earliest` and reread everything still in retention; with `latest`, the consumer can skip older backlogs and start at the log end. Never change the group ID to "fix lag" without understanding the consequences.

## 8. Configuring Post-Storage-Write Acknowledgement

To verify redelivery when the Ingester crashes, ensure Kafka offsets are marked only after the pipeline completes successfully.

Key configuration points:

- Kafka receiver uses `message_marking.after: true`.
- `message_marking.on_error: false` so failed pipelines do not mark records.
- Do not place a batch processor that returns success before storage writes finish.
- Exporter queue uses `wait_for_result: true` so the caller waits for the storage outcome.
- Queue uses `block_on_overflow: true` to avoid rejecting early when the queue fills.
- Retries are configured so batches are not silently dropped.
- With Elasticsearch/OpenSearch, use storage `write_mode: sync` when write failures must propagate back up the pipeline.
- Define a poison-pill/dead-letter policy for records that can never be written.

Key snippet example:

~~~yaml
receivers:
  kafka:
    brokers: [kafka:9092]
    traces:
      topics: [jaeger-spans-lab]
      encoding: otlp_proto
      initial_offset: earliest
    message_marking:
      after: true
      on_error: false

processors: []

exporters:
  jaeger_storage_exporter:
    trace_storage: primary_store
    retry_on_failure:
      enabled: true
      max_elapsed_time: 0
    queue:
      wait_for_result: true
      block_on_overflow: true
~~~

This illustrates the at-least-once path, not a complete Ingester file. Options must be verified against your deployed Jaeger and Collector versions. Placing a `batch` processor in the traces pipeline can cause the receiver to receive an acknowledgement before storage writes complete, violating the post-storage offset acknowledgement assumption.

### Storage Sync Mode

With Elasticsearch/OpenSearch, an async writer may return success as soon as spans enter a buffer, before bulk requests finish. If the bulk write later fails, the Kafka receiver may already have marked the offset. Sync mode waits for the backend response and propagates failures back to the pipeline.

Cassandra or ClickHouse have their own semantics; consult storage documentation for your target version rather than applying Elasticsearch options across all backends.

### Infinite Retries Are Not Resource-Free

`max_elapsed_time: 0` may represent unbounded retries depending on the exporter helper version. During prolonged storage outages, queues and consumer partitions stay held. Capacity planning, alerts, and adequate retention remain essential; never treat infinite retries as a substitute for availability.

## 9. Configuring Jaeger Query to Read the Same Storage

Query must point to the backend the Ingester writes to. Example:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      primary_store:
        elasticsearch:
          server_urls:
            - http://elasticsearch:9200

  jaeger_query:
    storage:
      traces: primary_store
    http:
      endpoint: 0.0.0.0:16686

service:
  extensions: [jaeger_storage, jaeger_query]
~~~

In real deployments, storage configs may live in separate files/Secrets or use another backend. What matters is that the backend reference name matches identically between the Ingester exporter and the Query extension.

Jaeger Query does not read Kafka topics. If the Ingester consumes records yet writes to a different backend than Query reads, traces will still be absent from the UI.

## 10. Generating Test Traces and a Manifest

To prove the backlog was reprocessed, you must know exactly which traces were sent while the Ingester was stopped.

Create a manifest containing:

| Field | Purpose |
|---|---|
| `run_id` | Groups traces for a scenario |
| `trace_id` | Trace identifier |
| `span_id` | Span identifier |
| `parent_span_id` | Structure verification |
| `service.name` | Identifies test service |
| `operation` | Operation name |
| `expected_span_count` | Expected span count |
| `sent_at_utc` | Send timestamp |
| `collector_result` | Export result |
| `kafka_partition/offset` | If obtainable from producer logs |

Use a dedicated service name like `kafka-replay-lab` and attribute `lab.run_id`. Do not use real customer request IDs or data.

Illustrative Trace ID example:

~~~text
4bf92f3577b34da6a3ce929d0e0e4736
~~~

You can use an OTLP generator or a test app. If the generator cannot set custom Trace IDs, record SDK-generated IDs into the manifest prior to sending or capture them from test emitter logs.

### Test Volume

A small lab can generate:

- 30 traces for baseline.
- 50 traces while the Ingester is stopped.
- 10 traces during the crash/retry window.
- 2–4 spans per trace across at least two services.

These counts are for lab convenience. To test throughput, scale gradually within Kafka, Ingester, and storage capacity.

## 11. Baseline While Pipeline Is Healthy

Before stopping the Ingester:

1. Start Kafka.
2. Verify the topic and consumer group.
3. Start the storage backend.
4. Start Query and verify UI accessibility.
5. Start the Ingester and Collector.
6. Send 30 baseline traces.
7. Wait for consumer lag to reach 0.
8. Search Trace IDs in Jaeger Query.
9. Reconcile Span IDs and parent-child relationships.
10. Save offsets and a metrics snapshot.

The baseline must confirm normal flow works prior to fault injection. If baseline traces fail to appear, pause the lab and fix topic, encoding, storage, or Query references first.

### Recording Baseline Offsets

~~~bash
kafka-consumer-groups.sh --bootstrap-server kafka:9092 \
  --group jaeger-ingester-lab \
  --describe
~~~

Record `CURRENT-OFFSET` and `LOG-END-OFFSET` for every partition. After the baseline finishes, lag should reach 0 or an explainable steady level.

## 12. Scenario A: Stopping the Ingester and Continuing to Send Traces

The objective is to confirm Kafka holds the backlog while the Ingester is stopped and that the Ingester processes it upon restarting.

### Step 1 — Stop the Ingester

For a lab Kubernetes Deployment:

~~~bash
kubectl -n observability scale deployment/jaeger-ingester --replicas=0
~~~

Wait for the pod to terminate. Leave the Collector and Kafka running. If running locally, stop only the Ingester process while keeping the broker up.

### Step 2 — Send New Traces

Send 50 traces with run ID `ingester-paused-a`. Record all Trace IDs and Span IDs in the manifest.

The Collector remains active and publishes records to Kafka. Jaeger UI will not yet find these Trace IDs because the Ingester is not writing to storage.

### Step 3 — Inspect the Topic

Check partition log-end offsets:

~~~bash
kafka-topics.sh --bootstrap-server kafka:9092 \
  --describe \
  --topic jaeger-spans-lab
~~~

Check the consumer group:

~~~bash
kafka-consumer-groups.sh --bootstrap-server kafka:9092 \
  --group jaeger-ingester-lab \
  --describe
~~~

Expected:

- `LOG-END-OFFSET` increases as the Collector publishes.
- `CURRENT-OFFSET` does not advance while the Ingester is absent.
- `LAG` increases.
- Trace IDs do not yet appear in Jaeger Query.

If offsets stay flat and lag remains 0, verify whether the Collector is actually publishing to the right topic.

### Step 4 — Restart the Ingester

~~~bash
kubectl -n observability scale deployment/jaeger-ingester --replicas=1
~~~

Keep the same configuration and group ID `jaeger-ingester-lab`. Do not create a new consumer group.

### Step 5 — Monitor Catch-Up

Repeat `consumer-groups --describe`. Expected:

- The Ingester is assigned partitions.
- `CURRENT-OFFSET` steadily advances.
- `LAG` decreases.
- The storage exporter writes successfully.
- Queues return to normal levels.

### Step 6 — Reconcile Traces

Look up every Trace ID belonging to run A. Confirm actual span counts match expected span counts and check parent-child links.

Expected outcome: all traces still within retention are processed by the Ingester and appear in Jaeger Query after backend refresh.

## 13. Scenario B: Crashing While a Record Is Unacknowledged

This scenario verifies redelivery when the process terminates mid-processing. Run it only in a lab because it involves simulating a process crash.

### Preparation

- Confirm the at-least-once configuration from Section 8.
- Record current consumer group offsets.
- Use run ID `ingester-crash-b`.
- Keep Kafka and the Collector running.
- Prepare a reversible way to make storage unavailable.

### Step 1 — Make Storage Unavailable

Temporarily block Ingester connections to lab storage or stop the test storage service. Do not stop Kafka.

### Step 2 — Send New Traces

Send 10 traces with Trace IDs recorded in the manifest. The Collector publishes records to Kafka. The Ingester receives records but cannot finish storage writes.

### Step 3 — Observe Retries and Offsets

Inspect Ingester logs:

- Storage write errors.
- Retry attempts/backoff.
- Queue waits.
- Topic, partition, and offset if logged.

Inspect consumer group offsets. With `message_marking.after` and `wait_for_result`, records not yet confirmed by storage should not be marked successful. The offset for the partition holding that record should stay positioned before the unfinished record.

Do not look solely at aggregate lag. One partition may stall while other partitions continue progressing.

### Step 4 — Crash the Process While Waiting

Abruptly terminate the Ingester process in the lab, such as sending `SIGKILL` or using your environment's crash test mechanism. Never do this in production.

The intent is to prevent the process from finishing in-flight pipelines or committing offsets. Graceful scaling to 0 lets the Ingester finish in-flight work and commit offsets, which does not test mid-flight crash recovery.

### Step 5 — Restore Storage

Restore network access or start the test storage service. Confirm the backend is healthy and ready to accept writes.

### Step 6 — Start the Ingester with the Same Group ID

Restart the Ingester while keeping identical:

- Consumer group ID.
- Topic.
- Encoding.
- Storage backend reference.
- Message marking/retry configuration.

Kafka redelivers records starting from the group's committed offset. Any record uncommitted prior to the crash should be consumed again.

### Step 7 — Verify Redelivery

Use topic/partition/offset logs, consumer group offsets, and the manifest to confirm:

- The Ingester reread the uncommitted records.
- Storage writes completed.
- Offsets advanced after pipeline success.
- Trace IDs appear in Jaeger Query.
- Span counts match the manifest.

If storage actually persisted a record prior to the crash while the offset stayed uncommitted, re-consuming may write the same span again. This is expected under at-least-once delivery.

## 14. Reading Offsets to Prove Reprocessing

Kafka consumer groups store committed offsets per partition. This offset indicates the next position the consumer will read.

Example:

| Partition | Offset before crash | Record being processed | Offset after restart |
|---|---:|---:|---:|
| 0 | 120 | 120 | Resumes from 120 |
| 1 | 87 | 87 | Resumes from 87 |
| 2 | 205 | 205 | Resumes from 205 |

These are illustrative values, not live measurements. If offset 120 was not committed, the consumer rereads the record at position 120 upon restart.

Once the pipeline succeeds, the consumer commits the new offset. Capture snapshots before the crash and after recovery for comparison.

### Offsets May Advance on Other Partitions

A single Ingester processes multiple partitions. If partition 0 hits a storage error while partition 1 succeeds, partition 1's offset can keep advancing. Do not assume the entire consumer group stalled or preserved all records based purely on total lag.

### Do Not Reset Offsets to Simulate Replay

`kafka-consumer-groups.sh --reset-offsets` can move a group back to `earliest` or an older offset, causing many records to be reprocessed. That introduces artificial duplicates and invalidates the lab test.

Only use `--reset-offsets` in an intentional separate scenario with a dedicated test group and manifest. Natural crash testing must keep the original group and offsets intact to prove genuine behavior.

## 15. Graceful Shutdown vs. Crash

Stopping the Ingester with `SIGTERM` or scaling the Deployment to 0 allows the process to receive shutdown signals, stop polling new records, finish in-flight pipelines, and commit offsets. Under graceful shutdown, records are not necessarily redelivered.

When a process crashes abruptly:

- In-flight records may remain unfinished.
- Uncommitted offsets are reread.
- Committed records are not automatically reread.
- Records whose storage write finished before offset commit may be duplicated.

Therefore, name the two tests distinctly:

- **Pause/resume test:** stop the Ingester before sending traces, accumulate a backlog, then restart.
- **Crash/replay test:** hold a record in-flight, crash the process before offset commit, then verify redelivery.

Do not cite pause/resume results as proof of crash recovery.

## 16. Why Must the Same Consumer Group ID Be Kept?

The consumer group ID binds committed offsets to a consumer group. Restarting the Ingester with a different group ID makes Kafka treat it as a brand-new group.

When a new group has no committed offsets:

- `initial_offset: earliest` may cause it to read every record still within retention.
- `initial_offset: latest` may cause it to start at the log end and skip the backlog.

This risks two opposite mistakes:

- Replaying all retained records and generating massive duplicate writes.
- Dropping queued backlog records because the new group starts at the tail of the topic.

In this lab, always keep the group ID fixed. Never delete or rename a group to clear lag.

## 17. At-Least-Once Is Not Exactly-Once

At-least-once guarantees that records not yet confirmed processed can be redelivered. It does not guarantee each record is processed only once.

Example:

1. Ingester reads a record.
2. Storage writes the span successfully.
3. Process crashes before committing the offset.
4. Kafka redelivers the record.
5. Ingester writes the span again.

Depending on the storage adapter and document key, the second write may overwrite the same document or create duplicate records. Do not assume all backends deduplicate identically.

When verifying:

- Compare unique Trace IDs.
- Compare unique Span IDs within each trace.
- Check backend document counts if needed.
- Record retry/replay counts.
- Verify timestamps and attributes were not altered.
- Distinguish duplicate processing from duplicate traces caused by application request retries.

The Jaeger UI may display a single trace even if the pipeline processed a record multiple times. To verify physical duplicates, inspect backend schemas and document IDs.

## 18. Consumer Lag, Partitions, and Catch-Up Capacity

While the Ingester is stopped, lag grows at the producer rate. When the Ingester restarts, lag shrinks only if total processing rate exceeds the incoming record rate.

Estimate:

~~~text
backlog_records = incoming_records_per_second × outage_seconds

net_drain_rate = ingester_processing_rate - incoming_rate

catch_up_time ≈ backlog_records / net_drain_rate
~~~

If `net_drain_rate` is zero or negative, consumers cannot catch up while live traffic continues arriving.

### Ingester Count and Partitions

Within a group:

- Each partition is processed by only one consumer at a time.
- One Ingester can handle multiple partitions.
- Adding replicas beyond the partition count provides no benefit.
- Rebalances can cause brief pauses when replica counts change.
- One partition stuck on a poison pill can retain lag while other partitions run normally.

To boost catch-up capacity, scale Ingester instances up to the partition count, increase partitions under a planned change, or improve storage write throughput. Never alter partition counts mid-lab, as doing so invalidates offset comparisons.

## 19. Observing Metrics and Logs

Monitor the broker, Collector, Ingester, and storage together.

### Kafka

- Consumer group lag per partition.
- Current offset and log-end offset.
- Partition assignments/rebalances.
- Under-replicated/offline partitions.
- Broker disk usage.
- Produce/fetch latency and errors.
- Retention cleanup.

### Collector

- OTLP accepted/refused spans.
- Kafka exporter sent/failed spans.
- Producer retries and acknowledgement errors.
- Exporter queue size/capacity.
- Process restarts and memory.

### Ingester

- Kafka receiver records consumed.
- Consumer group lag.
- Storage exporter errors.
- Retry counts/backoff.
- Queue size and saturation.
- Partition assignments.
- Logs containing topic, partition, offset, and errors.

### Storage and Query

- Bulk/CQL/insert errors.
- Item-level rejections.
- Storage cluster health.
- Index refresh delay.
- Query latency/errors.
- Trace ID search results.

Exact metric names depend on Jaeger and OpenTelemetry Collector versions. Check the metrics endpoint of your running build before setting up alerts; Kafka tooling/broker consumer group lag serves as an independent cross-check.

### Point-in-Time Snapshots

Save four snapshots:

1. Baseline before stopping the Ingester.
2. After sending traces while the Ingester is stopped.
3. Immediately before and after the crash.
4. After the Ingester catches up and Query finds traces.

Each snapshot needs a UTC timestamp, run ID, and group ID for valid comparisons.

## 20. Topic Security and Operations

The Collector principal needs produce permission on the spans topic. The Ingester principal needs consume permission on the topic and the corresponding consumer group. Do not grant broker admin rights to either component unnecessarily.

- Enable TLS between Collector/Ingester and Kafka.
- Use SASL or an organization-approved authentication mechanism.
- Scope ACLs to specific topics and consumer groups.
- Prevent untrusted applications from publishing directly to the topic.
- Secure Kafka UI/admin endpoints.
- Store credentials in Secrets or a secret provider.
- Enforce retention and disk quotas per capacity plan.
- Monitor producer/consumer authorization errors.

In Kubernetes, NetworkPolicies should allow only the Collector and Ingester to reach broker ports. Jaeger Query does not need Kafka access in this architecture; Query reads trace storage.

## 21. Deploying and Stopping the Ingester in Kubernetes

A Deployment can run multiple Ingester replicas in the same consumer group. When testing backlog, scale the deployment to 0 and then back up:

~~~bash
kubectl -n observability scale deployment/jaeger-ingester --replicas=0
kubectl -n observability get pods -l app=jaeger-ingester
~~~

After sending traces and confirming lag increases:

~~~bash
kubectl -n observability scale deployment/jaeger-ingester --replicas=1
kubectl -n observability rollout status deployment/jaeger-ingester
~~~

This tests graceful pause/resume. For crash/replay, use an isolated lab pod and abruptly terminate the process while a record awaits storage. Never force-delete pods belonging to production workloads.

### Running Multiple Replicas

- Keep the same group ID across replicas of one Ingester deployment.
- Ensure partition count supports desired concurrency.
- Watch rebalances during scaling.
- Do not run two independent deployments under the same group if both need full copies of all data.
- If two independent pipelines are needed, use separate group IDs and account for both reading the full topic.

## 22. Troubleshooting Table

| Symptom | Possible cause | How to check |
|---|---|---|
| Collector fails to write records | Broker unavailable, wrong topic, or ACLs | Kafka exporter logs and topic metadata |
| Topic has records, but lag stays 0 | Wrong group ID or consumer reading another topic | Ingester config and `consumer-groups --describe` |
| Lag grows while Ingester looks healthy | Slow storage, stuck partition, or consumer unassigned | Assignments, storage latency, and logs |
| Ingester restarts, but backlog is ignored | New group ID, `initial_offset: latest`, or wrong topic | Group ID and committed offsets |
| Traces missing from UI after lag drops to 0 | Storage write failure, Query reading wrong backend, or refresh lag | Storage exporter logs, backend, and Query config |
| Offset advances during storage outage | Early commit or exporter returning success pre-write | `message_marking`, batch processor, queue `wait_for_result`, and write mode |
| Offset stalls permanently | Storage outage, poison pill, or infinite retry | Partition/offset logs and storage errors |
| Duplicates after crash | Write succeeded before commit or replay | Trace/Span IDs and storage document IDs |
| One partition has much higher lag | Hot partition or malformed record | Per-partition lag, key distribution, and logs |
| Consumer group loses offsets | Group deleted or offset retention expired | Kafka group metadata and broker logs |
| Records expire before recovery | Topic retention shorter than outage + catch-up | Retention config and log segment cleanup |
| New Ingester replica gets no partitions | Replica count exceeds partitions or group assignment | Consumer group describe |

## 23. Hands-On Result Report Template

Record results for the two scenarios separately:

~~~text
Lab ID:
Jaeger version:
Kafka version:
Storage backend/version:
Topic:
Partitions:
Replication factor:
Consumer group:
Encoding:
Ingester replicas:

Scenario A - pause/resume:
Run ID:
Ingester stop time UTC:
Records produced:
Offset before stop:
Offset while stopped:
Peak lag:
Ingester restart time UTC:
Offset after catch-up:
Trace IDs generated:
Trace IDs searchable:
Expected spans:
Found spans:
Missing IDs:

Scenario B - crash/replay:
Run ID:
Storage outage start/end UTC:
Record partition/offset under test:
Committed offset before crash:
Committed offset after restart:
Redelivery observed:
Storage write result:
Trace ID searchable:
Span IDs found:
Duplicate/replay evidence:

Conclusion:
- Backlog recovery:
- Uncommitted record redelivery:
- Offset acknowledgement behavior:
- Duplicate risk:
- Retention headroom:
Evidence/log references:
~~~

Do not mark "redelivery confirmed" merely because lag dropped. Reconcile the specific record/offset reread or provide equivalent evidence from logs and committed offsets.

## 24. Integrated Exercise

### Phase A — Build the Pipeline

1. Create Kafka topic `jaeger-spans-lab`.
2. Configure the Collector Kafka exporter.
3. Configure the Ingester Kafka receiver.
4. Point the Jaeger storage exporter and Query to the same backend.
5. Set a fixed consumer group ID.
6. Enable post-storage acknowledgement if testing at-least-once delivery.
7. Confirm a baseline Trace ID is searchable.

### Phase B — Pause/Resume

1. Scale the Ingester to 0.
2. Send 50 traces with a manifest.
3. Check topic end offsets.
4. Check consumer group lag.
5. Confirm traces do not yet appear in Query.
6. Scale the Ingester back to 1.
7. Monitor lag draining.
8. Reconcile all Trace IDs and Span IDs.

### Phase C — Crash/Replay

1. Make lab storage unavailable.
2. Send a new batch of traces.
3. Wait for the Ingester to receive records and begin retrying.
4. Record the partition's committed offset.
5. Crash the process before storage acknowledgement/offset commit.
6. Restore storage.
7. Restart the Ingester with the same group ID.
8. Observe uncommitted records being redelivered.
9. Verify storage writes and Query results.
10. Inspect duplicates/replays by Span ID.

### Phase D — Wrap-Up

1. Wait for consumer lag to return to normal.
2. Confirm queues have no remaining backlog.
3. Verify Kafka retention remains adequate.
4. Verify trace completeness.
5. Fill out the report template.
6. Restore lab configurations and services.
7. Delete lab topics/indices only after saving evidence and confirming replay is no longer needed.

Expected outcome: prove that backlogs remain in Kafka while the Ingester stops, drain when the Ingester restarts, and uncommitted records are redelivered after a crash when acknowledgement is properly configured.

## 25. Completion Checklist

- [ ] Kafka topic exists with documented partitions and retention.
- [ ] Collector publishes to the right topic and encoding.
- [ ] Ingester consumes the right topic and group ID.
- [ ] Jaeger Query reads from the same storage the Ingester writes to.
- [ ] Baseline Trace IDs and Span IDs are searchable.
- [ ] Pause/resume creates a backlog and raises lag.
- [ ] Restarting with the same group ID drains the backlog.
- [ ] Crash/replay test ran separately in the lab.
- [ ] Committed offsets before and after the crash are recorded.
- [ ] `message_marking.after` and `on_error` are configured as intended.
- [ ] The pipeline does not acknowledge early before storage writes.
- [ ] The storage writer returns errors properly when backend writes fail.
- [ ] Retry/queue capacity and policy are clearly defined.
- [ ] Kafka retention exceeds outage plus catch-up duration.
- [ ] Duplicate risk is explained in terms of at-least-once semantics.
- [ ] Trace IDs and Span IDs are reconciled against the manifest.
- [ ] Consumer lag is inspected per partition.
- [ ] No unplanned offset resets or group ID changes occurred.
- [ ] Lab has been restored and evidence saved.

## Conclusion

Kafka lets Jaeger decouple ingest rate from storage write rate. When the Ingester stops, the Collector keeps publishing and Kafka holds records within retention; when the Ingester restarts with the same consumer group, it resumes from the committed offset and drains the backlog. To prove redelivery after a crash, configure offset marking after the pipeline and storage complete, avoid early acknowledgement from a batch processor, wait for exporter queue results, and use a storage writer that propagates errors. At-least-once semantics ensure uncommitted records are redelivered, though they can create duplicates if storage writes succeeded prior to the crash. Combine offsets, consumer lag, logs, and Trace ID/Span ID reconciliation to confirm results.

## References

- [Jaeger v2.23 — Kafka Buffer](https://www.jaegertracing.io/docs/2.23/storage/kafka/)
- [Jaeger v2.23 — Data Durability and Delivery Guarantees](https://www.jaegertracing.io/docs/2.23/deployment/delivery-guarantees/)
- [Jaeger v2.23 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger v2.23 — Storage Backends](https://www.jaegertracing.io/docs/2.23/storage/)
- [Jaeger v2.23 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Apache Kafka — Consumer Groups](https://kafka.apache.org/documentation/#consumerconfigs)
- [Apache Kafka — Topic Configuration](https://kafka.apache.org/documentation/#topicconfigs)
- [Apache Kafka — Operations and Monitoring](https://kafka.apache.org/documentation/#operations)
- [OpenTelemetry Collector — Kafka Exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/kafkaexporter)
- [OpenTelemetry Collector — Kafka Receiver](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/receiver/kafkareceiver)

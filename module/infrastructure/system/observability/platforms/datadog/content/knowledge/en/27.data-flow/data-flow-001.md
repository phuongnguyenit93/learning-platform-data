# Data Streams Monitoring and Observing Event-Driven Applications

In an event-driven application, an API can respond very quickly while work still sits in a queue for minutes. A live broker does not mean data has reached the consumer; a reading consumer also does not mean business impact has completed. To operate based on data, you need to track both the path of an event and the processing milestones that users actually care about.

Datadog Data Streams Monitoring (DSM) helps observe pipelines across producers, queues/topics, and consumers, making it possible to find where latency, backlog, or throughput changes occur. This lesson explains the data model, interpretation boundaries, and how to verify a lab Kafka pipeline instrumented on both ends.

## 1. Start from Questions About the Work

Suppose a system accepts orders and processes them asynchronously:

```mermaid
flowchart LR
    A[orders-api] -->|order.created| Q[Topic orders-lab]
    Q --> B[fulfillment-worker]
    B -->|result event| R[Topic results-lab]
    R --> C[notification-worker]
```

Different operational questions require different evidence:

| Question | Appropriate signal |
|---|---|
| Which services and topics is the event passing through? | Pipeline topology/checkpoints |
| How long does it take from producer to consumer? | Latency with clear start/end milestones |
| Is the consumer keeping up with incoming volume? | Throughput, lag/backlog, and resources |
| Why is the worker processing slowly? | Traces, logs, profiling, or dependency metrics |
| Has the order completed exactly once? | Business state, idempotency, and processing evidence |

DSM adds a pipeline perspective; it does not replace the system that stores business results. An edge with data indicates that part of the stream was observed via instrumentation; it is not a guarantee that every event was processed successfully or that the payload data is valid.

An observability objective should be written explicitly: "track data from orders-api to the receive point at fulfillment-worker" or "measure until the processing result has been emitted to results-lab." The two objectives use different end milestones.

## 2. DSM Complements Broker Metrics and APM

| Data source | Perspective | Limitations to remember |
|---|---|---|
| Broker/queue integration | Resources, queues/topics, and platform status | May not show which services form the entire path |
| DSM | Producer–queue–consumer relationships and event delivery data | Depends on checkpoints, context, and supported combinations |
| APM | Application operations within instrumented executions | Does not replace overall backlog metrics |
| Logs | Specific milestones and errors emitted by the application | Requires the right schema, scope, and search time window |
| Custom business metric | Outcomes such as completed orders or final failures | Requires reliable unit definitions and counting mechanisms |

Datadog DSM provides topology and latency tracking across pipelines, and supports pivoting to related application and infrastructure signals. Supported languages, libraries, and technologies should be checked against the setup matrix. [Data Streams Monitoring](https://docs.datadoghq.com/data_streams/).

Having Kafka broker metrics in Datadog does not prove DSM has instrumented the producer or consumer. Having a trace for a message-send operation also does not prove DSM context has passed through every adapter between hops.

DSM is also distinct from telemetry processing pipelines: here the observed subject is application events and work flowing through queues/streams, not every step of ingesting logs or metrics into Datadog.

## 3. Context Travels with the Event to Connect Checkpoints

You can picture the minimal path as follows:

```text
Producer creates/emits event
  -> produce checkpoint and context metadata
  -> queue/topic holds message along with appropriate metadata
  -> consumer receives event and extracts context
  -> consume checkpoint
  -> processes and may produce the next event
```

On automatically supported paths, the SDK records and propagates the required information through the message client integration. For paths without suitable auto-instrumentation, you need to design manual checkpoints and an appropriate carrier. [DSM manual instrumentation](https://docs.datadoghq.com/data_streams/manual_instrumentation/).

Metadata must stay attached to the right message across intermediate steps. An adapter that only takes the body and constructs a new message can drop context, splitting the pipeline into disconnected segments even though the business payload remains intact.

Do not use an event ID in place of DSM context. Business IDs serve work reconciliation; tool metadata serves linking the observation path. The two ID types have different lifecycles and interpretations.

With fan-out, one event creates multiple branches. With fan-in, one operation may be influenced by multiple events. Do not force every relationship into a linear chain if the actual processing model is not linear. When adding concurrency or batching, verify how context is preserved for each unit of work.

## 4. Define Latency Before Reading Numbers

The same latency metric can carry different meanings depending on tags and measurement milestones. The pathway types distinguished by DSM include:

| Type | General meaning |
|---|---|
| `full` | From the tracked data source to a downstream point |
| `edge` | From upstream produce to downstream consume |
| `partial_edge` | A partial relationship when either the producer or consumer is not instrumented |
| `internal` | From consume to the next produce operation inside a service |

Choose the right `start`, `end`, `pathway_type`, and scope when querying. `full` starts at the origin of the pathway; it does not mean picking any mid-stream service and treating it as a new origin. [DSM metrics and tags](https://docs.datadoghq.com/data_streams/metrics_and_tags/).

Consider a hypothetical timeline, in ms from when the event is emitted:

```text
0      orders-api produces order.created
1200   fulfillment-worker consumes
1700   fulfillment-worker produces result
1900   notification-worker consumes result
2100   business notification completes
```

In this example:

- The first edge to `fulfillment-worker` is about 1,200 ms.
- The consume → produce interval inside `fulfillment-worker` is about 500 ms.
- To the receive point at `notification-worker` is about 1,900 ms from the origin.
- Completing the notification at 2,100 ms is a separate business milestone.

Do not call a metric ending at consume "order completion time" if post-consume processing is not measured. A consumer that reads a message quickly and then waits on an external API can still make users wait a long time despite low edge latency.

Percentiles across different segments cannot be summed arbitrarily either: p95 of edge A and p95 of edge B may belong to different events. Use the appropriate pathway to evaluate end-to-end latency and keep distributions within the right scope.

## 5. Throughput, Lag, and Payload Size Answer Distinct Questions

| Signal | Question | Mistake to avoid |
|---|---|---|
| Throughput by message | How many produce/consume operations occurred? | Equating this with the number of unique business jobs |
| Throughput by bytes | How large is the data being transferred? | Assuming high volume is necessarily an error |
| Lag/backlog | How far behind the source data is the consumer? | Equating offset lag with business completion time |
| Latency | How long does data take between tracked milestones? | Ignoring start and end milestones |
| Payload size | How does message size vary? | Assuming the payload contents have been inspected |
| Errors/retries/DLQ | Is work being retried or leaving the main path? | Using invocation errors alone to count failed records |

In Kafka, multiple consumer groups can read the same topic independently. Lag must be interpreted per group and partition, not merely by topic name. One group keeping up does not prove another group is keeping up.

Synthetic example: a producer emits 120 events/s, and a consumer sustainably processes 100 events/s. If conditions stay the same, backlog tends to grow by about 20 events/s. After 60 seconds, that is roughly 1,200 additional events, before accounting for retries, filtering, batching, or capacity changes.

When input stops, the latency of events still in the backlog can remain high even when input throughput is 0. If the consumer has stopped completely, having no new latency samples also does not mean the pipeline is healthy. Look at lag/backlog, activity cadence, and outcomes together.

## 6. Choose a Verifiable Deployment Combination

DSM instruments message clients; support depends on language, library, Agent, and technology. For Python/Kafka, `confluent-kafka` is a listed supported path; choose compatible SDK and client versions and pin them in the lab environment. [DSM for Kafka](https://docs.datadoghq.com/data_streams/setup/technologies/kafka/).

Do not assume that because a library has an APM integration it also has DSM auto-instrumentation. Do not assume an upstream OpenTelemetry SDK provides the same DSM behavior as the Datadog SDK; check the product-supported instrumentation path before choosing an architecture.

A preflight record can include:

```text
Datadog site and DSM availability:
Runtime / SDK / message client:
Agent version and telemetry submission path:
Broker/queue technology and hosting model:
Producer / consumer services:
Topics/queues and consumer groups:
Adapters, batching, concurrency, and retries:
Business milestones to observe:
```

Keep the scope small on the first run: one producer, one topic, one consumer, sequential processing. Only expand to multiple branches or parallel workers after verification.

## 7. Prepare the Kafka Lab and Enable DSM in the Applications

The lab uses a dedicated, initially empty topic, such as `dsm-orders-lab`, and a dedicated consumer group `dsm-lab-worker`. Use an already configured lab Kafka cluster; do not connect examples to production topics or alter offsets of groups serving real business workloads.

Prepare the prerequisites:

1. Producer and consumer can reach Kafka's bootstrap servers and advertised endpoints.
2. Credentials/ACLs are scoped only to the lab topic/group needed.
3. The Agent and DSM telemetry submission path are operational.
4. Python dependencies including `ddtrace` and `confluent-kafka` are pinned compatibly.
5. Machine clocks are accurate and service/environment naming conventions are consistent.

For both producer and consumer, provide configuration before starting the process:

```text
DD_DATA_STREAMS_ENABLED=true
DD_ENV=lab
DD_VERSION=1.0
LAB_KAFKA_TOPIC=dsm-orders-lab
LAB_KAFKA_CLIENT_CONFIG=<LAB_ENVIRONMENT_PROVIDED_KAFKA_CLIENT_CONFIG_JSON>
```

The producer uses `DD_SERVICE=dsm-order-producer`. The consumer uses `DD_SERVICE=dsm-order-worker` and `LAB_KAFKA_GROUP=dsm-lab-worker`. The two services keep distinct identities so the producer–consumer relationship can be read clearly.

Python DSM uses auto-instrumentation to inject/extract metadata; Kafka uses message headers to carry context. Check the message format and library requirements for the path you use. [Setup DSM for Python](https://docs.datadoghq.com/data_streams/setup/language/python/).

`LAB_KAFKA_CLIENT_CONFIG` is a client configuration supplied securely for the lab, which may include bootstrap servers along with required TLS/SASL settings. Both scripts read it without printing its value. This is a configuration-injection design pattern, not advice to store credentials in a repository.

Do not set `DD_DATA_STREAMS_ENABLED` only on the broker or Agent and assume application processes have picked it up. Verify the effective configuration on both sides and initialize instrumentation before the message client is used.

## 8. Producer Sends a Bounded Batch of Events

The example creates 30 synthetic messages. `event_id` aids lab reconciliation, while DSM context is handled by client instrumentation.

```python
# producer_lab.py
import json
import os
import time
import uuid

from confluent_kafka import Producer


def main():
    config = json.loads(os.environ["LAB_KAFKA_CLIENT_CONFIG"])
    producer = Producer(config)
    topic = os.environ["LAB_KAFKA_TOPIC"]
    run_id = str(uuid.uuid4())
    state = {"delivered": 0, "failed": False}

    def on_delivery(error, message):
        if error is not None:
            state["failed"] = True
            return
        state["delivered"] += 1
        print(json.dumps({
            "stage": "broker_delivery_confirmed",
            "run_id": run_id,
            "topic": message.topic(),
            "partition": message.partition(),
            "offset": message.offset(),
        }))

    for sequence in range(30):
        event = {
            "event_type": "order.created.lab",
            "event_id": str(uuid.uuid4()),
            "run_id": run_id,
            "sequence": sequence,
        }
        producer.produce(
            topic,
            key=str(sequence),
            value=json.dumps(event).encode("utf-8"),
            on_delivery=on_delivery,
        )
        producer.poll(0)
        time.sleep(0.05)

    remaining = producer.flush(10)
    if remaining or state["failed"] or state["delivered"] != 30:
        raise RuntimeError("lab_delivery_not_fully_confirmed")

    print(json.dumps({
        "stage": "producer_lab_completed",
        "run_id": run_id,
        "delivered": state["delivered"],
    }))


if __name__ == "__main__":
    main()
```

`produce` may enqueue messages into the client's internal queue; callbacks and `flush` help verify delivery results according to the configured producer semantics. It does not prove the consumer processed them successfully. [Confluent Python Producer API](https://docs.confluent.io/platform/current/clients/confluent-kafka-python/html/index.html#producer).

Start using the chosen auto-instrumentation path:

```sh
ddtrace-run python producer_lab.py
```

Run only after the lab topic and configuration are ready. For an older topic that already contains data, establish a clear offset/group plan instead of assuming the first 30 events the consumer reads are definitely the batch just sent.

## 9. Consumer Processes Sequentially and Logs a Separate Completion Milestone

The consumer below uses the lab group, disables auto-commit, and commits after synthetic processing. Processing time can be increased via lab configuration to create a small backlog.

```python
# consumer_lab.py
import json
import os
import time

from confluent_kafka import Consumer


def main():
    config = json.loads(os.environ["LAB_KAFKA_CLIENT_CONFIG"])
    config.update({
        "group.id": os.environ["LAB_KAFKA_GROUP"],
        "auto.offset.reset": "earliest",
        "enable.auto.commit": False,
        "enable.auto.offset.store": False,
    })
    consumer = Consumer(config)
    consumer.subscribe([os.environ["LAB_KAFKA_TOPIC"]])
    delay = min(1.0, max(0.0, float(os.getenv("LAB_PROCESS_DELAY", "0"))))
    deadline = time.monotonic() + 90
    processed = 0

    try:
        while processed < 30 and time.monotonic() < deadline:
            message = consumer.poll(1.0)
            if message is None:
                continue
            if message.error():
                raise RuntimeError("lab_consumer_poll_error")

            event = json.loads(message.value().decode("utf-8"))
            print(json.dumps({
                "stage": "processing_started",
                "event_id": event["event_id"],
                "run_id": event["run_id"],
                "partition": message.partition(),
                "offset": message.offset(),
            }))

            time.sleep(delay)
            # Do not call payments, send emails, or write real data.
            print(json.dumps({
                "stage": "processing_completed",
                "event_id": event["event_id"],
                "run_id": event["run_id"],
            }))
            consumer.commit(message=message, asynchronous=False)
            processed += 1
    finally:
        consumer.close()

    if processed != 30:
        raise RuntimeError("lab_consumer_incomplete")


if __name__ == "__main__":
    main()
```

Run the consumer in a separate process/terminal with the worker's service identity:

```sh
ddtrace-run python consumer_lab.py
```

`auto.offset.reset=earliest` only applies when the group does not yet have a valid committed offset under client rules; it does not automatically rewind every group that has previously run. Commit handling must be understood separately from business processing and duplicate delivery. [Confluent Python Consumer API](https://docs.confluent.io/platform/current/clients/confluent-kafka-python/html/index.html#consumer).

This code is only for a sequential lab. It does not implement idempotency, dead-letter routing, or guarantee that side effects and offset commits form an atomic transaction. Do not use a completed log or offset commit as an exactly-once guarantee for a real system.

### Running Baseline and Slow-Processing Batches

With an initially empty lab topic, start the consumer and then the producer. Confirm both producer deliveries and 30 consumer completed milestones by run ID. Next, run another batch keeping the group/topic with known offsets, set `LAB_PROCESS_DELAY=0.4` on a new consumer process, and send 30 more events.

The producer emits faster than sequential 0.4-second-per-event processing can handle, so a short backlog can build up. This is a small bounded load, not a Kafka stress test.

Observe an important detail: the delay happens after consume. The edge latency of the message just received does not include the subsequent sleep. However, later messages may have to wait longer before the next poll, so latency to consume and lag can gradually rise.

## 10. Reading Topology and Metrics from the Test Run

In DSM, select the `lab` environment and the time window of the run. Look up the producer, topic, and consumer by their actual names. Do not start with a topic/service filter that has no data yet without confirming the values have appeared.

Verify:

| Evidence | Lab expectation |
|---|---|
| Producer service | Activity emitting to the lab topic |
| Topic/queue node | Identity matches actual configuration and cluster |
| Consumer service | Activity receiving from the right topic/group |
| Edge/pathway | Reflects the instrumented segment; does not automatically extend to business outcomes |
| Throughput | Inbound and outbound burst matching the test window |
| Logs | Run ID / event ID showing synthetic processing completed |

If multiple clusters have a topic with the same name, identify the cluster endpoint and related metadata. If an old consumer group still has another worker running, messages may be distributed to another instance; keep control of the lab group instead of treating that as lost messages.

Find the pathway latency matching the producer → consumer milestones. When inspecting `data_streams.latency`, always keep the pathway type and both endpoints in the filter; do not mix multiple segments with different meanings into one average line.

If you need to measure time to business completion in this lab, use a specifically designed application milestone. The completed log helps verify order and synthetic outcome; reliably quantifying end-to-end latency requires defining the clock, origin milestone, retries, and aggregation method. Do not simply rename a DSM chart to "order completed latency."

## 11. Diagnosing Missing or Disconnected Pathways

When only one end appears, distinguish business failures from telemetry gaps:

| Symptom | Possibilities to check | Next probe |
|---|---|---|
| Producer not visible | DSM flag or instrumentation not effective | Process config, driver, and delivery results |
| Producer present, consumer missing | Consumer not running, wrong group/topic, or missing telemetry | Poll logs, assignment, SDK, and submission path |
| Both services present, pathway disconnected | Context dropped across adapter or missing checkpoint | Carrier/headers and message transformation steps |
| Topic name differs from expected | Alias, different cluster, or different effective config | Actual endpoint, cluster, and topic value |
| Latency appears suspiciously low | Wrong milestones, missing segment, or only recent events visible | Pathway type, origin/end, and coverage |
| High lag while worker is idle | Poll/assignment, group, or upstream error | Broker/group evidence and logs |
| No new latency samples | No observed events or collector failure | Throughput, backlog, and positive control |

Start from delivery/consume evidence for the lab events. If the producer has not confirmed delivery, do not troubleshoot DSM metadata yet. If the consumer has logged completion but topology is missing, inspect instrumentation and the telemetry submission path separately.

Do not add manual checkpoints on top of an automatic integration just to make the map appear. Double counting or misplaced checkpoints can make metrics harder to interpret. Identify which segment lacks support first, then apply the manual API and guide for the right runtime.

With custom middleware, check whether context is transferred when messages are re-serialized, moved between queues, or batched. Do not copy the first record's context to an entire multi-source batch. If the full relationship cannot be represented yet, document the approximated segment or incomplete coverage.

## 12. Important Limitations in Real Pipelines

### Multi-Threaded and Batch Processing

A service may poll multiple messages and dispatch them to a thread pool. If message context does not follow the right task, a subsequent produce may be attributed to the wrong origin. Datadog notes that multi-threaded pathways may require manual instrumentation for accurate latency; some views will display approximated latency. [DSM latency troubleshooting](https://docs.datadoghq.com/data_streams/#troubleshooting).

Starting with sequential processing in the lab establishes a baseline. When reintroducing concurrency, verify context and throughput per partition/group rather than looking only at service-wide totals. One hot partition can accumulate backlog even when group-wide average CPU and throughput look fine.

### Fan-Out, Fan-In, and Event Transformation

One input can produce two outputs for two branches, or many inputs can merge into one output. Therefore, input throughput does not always equal output throughput. Differences can also come from legitimate filtering, batching, errors, or retries.

Document expected business cardinality: "each order produces one fulfillment event and one audit event" differs from "every input must produce one output." DSM helps locate where the flow changes, while verifying business completeness and correctness requires application rules and data.

### Retries, Replays, and Dead-Letter Queues

A redelivered message can increase the count of observed operations without increasing unique business work. A replay can carry old data through a new pathway in current wall-clock time. Record the replay's purpose, source, and how attempts are distinguished.

A main queue's backlog dropping because messages moved to a DLQ does not mean the system finished the work. Read backlog and errors on the failure path alongside business outcomes. Before replaying, fix the root cause and determine side effects and idempotency.

### Different Technologies Have Different Carriers and Limits

Do not carry Kafka header assumptions over unchanged to every technology. For example, SQS DSM uses a message attribute and must leave attribute capacity within service limits. [DSM for Amazon SQS](https://docs.datadoghq.com/data_streams/setup/technologies/sqs/).

Some paths have approximations or special requirements when a context carrier is unavailable. Build a matrix by technology, library, and version at each hop; seeing a node on the topology does not prove the entire pathway has the same level of accuracy.

### Lag Is Not Synonymous with Business Completion Time

Offset/consumer lag reflects the positions tracked by the metric source. Clients may prefetch or applications may buffer; commit policies also affect how each lag type is read. Check the exact metric and the processing point it represents.

Similarly, `data_streams.payload_size` describes the byte-size distribution of observed messages. To derive volume or throughput, use the proper aggregation and unit for the available data; do not label a size distribution as a rate without the appropriate calculation.

## 13. From a Slow Path to a Fixable Cause

Consider a hypothetical pipeline:

```text
order-api -> orders-topic -> worker -> results-topic -> notifier
```

Users report receiving results slowly. Do not immediately increase all consumer replicas. Check in sequence:

1. Up to which checkpoint is it slow: worker consume, worker produce, or notifier consume?
2. Did input throughput increase or did payloads grow larger?
3. On which topic/group/partition is lag concentrated?
4. Does the worker show errors, retries, CPU/memory pressure, or abnormal dependencies?
5. Are there relevant platform limits in the broker/queue integration?
6. Did observability miss an adapter or multi-threaded processing?

Different patterns of evidence lead to different actions:

| Evidence | Hypothesis | Action to evaluate |
|---|---|---|
| Input increases, worker handles items steadily but cannot keep up | Insufficient capacity for the new load | Scale within partition and dependency limits |
| Internal segment rises alongside slow HTTP calls | Post-consumer dependency bottleneck | Investigate external API and retry budget |
| One partition has high lag, others are healthy | Key skew or hot partition | Key distribution and parallelism options |
| Consumes remain steady, completed logs are missing | Post-checkpoint processing failures | Code/error handling and business outcomes |
| Backlog drops while DLQ rises | Errors are being shunted off the main path | Payload/logic errors and DLQ handling plan |

Kafka broker/consumer integrations or managed-service integrations add platform health visibility; lag availability and other metrics should be verified against the actual collection path. DSM app instrumentation does not replace every broker integration. [Kafka deployment integrations](https://docs.datadoghq.com/data_streams/setup/technologies/kafka/#supported-kafka-deployments).

After making a change, verify that data continues completing, latency returns to baseline, and backlog drains properly. Throughput dropping to 0 can make a chart look quiet, but it is not a recovery criterion if the system has stopped consuming.

## 14. Alerting, Data Access, and Cost

Choose start and end milestones before setting pathway latency thresholds. If the goal is time from request acceptance until data is ready for the user, a DSM checkpoint ending at consume may cover only part of the objective. Supplement with business outcome metrics for the remainder.

A useful set of alerts may include:

- Critical pathway latency exceeding baseline for long enough.
- Lag/backlog growing steadily in a monitored group/queue.
- Consumer inactive while input or backlog remains present.
- Final failures or DLQ growth requiring human intervention.

Use existing templates and metrics as a starting point, then tune scope, evaluation windows, missing-data behavior, and minimum traffic thresholds for the pipeline. A single threshold across every topic can generate noisy alerts with no clear action.

Keep tags to bounded value sets such as `env`, `service`, technology, and managed topic/group names. Event IDs, run IDs, customer IDs, and full payloads belong in selective investigation data; do not turn them into service names or unbounded metric dimensions.

You do not need to enable message body capture/viewing just to observe topology, payload size, and latency. Review dedicated payload-collection features separately if used, along with viewing permissions and data retention. Topic names, group names, and metadata should also not contain secrets or customer information.

Observability context modifies transport metadata; check size limits, schemas, and adapters that must preserve it. Measure overhead and telemetry volume when scaling from a lab to a large pipeline. Temporary sampling or collection changes should be documented and reverted according to operational goals.

## 15. Completing the Lab with an Observability Contract

For the Kafka lab, record both configuration and evidence:

```text
Environment / Datadog site:
Runtime / SDK / client / Agent versions:
Producer and consumer service identities:
Lab cluster endpoint, topic, and group:
Events emitted and confirmed deliveries:
Events completed by run ID:
Defined produce/consume/complete milestones:
Pathway type, start, and end observed:
Observed throughput, lag, and latency:
Difference between baseline and worker delay run:
Segments lacking metrics or approximated:
Logs/traces/broker signals used for correlation:
Temporary configurations and resources to clean up:
```

Finish by cleanly stopping the lab processes, verifying offsets/backlog within the test scope, and removing resources you own when no longer needed. Do not delete shared topics or reset shared groups just to make a dashboard return to 0.

You have met the objective when you can read the producer–queue–consumer path, accurately explain latency between checkpoints, and use lag/throughput to choose the next segment to investigate. Business outcomes, retries, and completion times still have their own evidence; keeping that distinction prevents mistaking a pipeline that looks "running" for a system delivering work on time to users.
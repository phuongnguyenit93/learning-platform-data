# Correlating Serverless Requests with External Services and Queues

A Lambda returning success only proves that invocation's work finished as defined by the application. The request might still be waiting in SQS, failing in an HTTP service, or being retried by another consumer. To operate based on data, you must trace the flow of work, boundaries of responsibility, and when the job actually completes.

This lesson uses AWS Lambda, an HTTP service, and Amazon SQS to practice signal correlation in Datadog. The goal is to distinguish three questions: what did the request call, how long did each hop take, and what was the final business outcome? Examples use standard event-handling Lambdas; other execution modes must check corresponding runtime and instrumentation support.

## 1. Map the Flow of Work Before Viewing Traces

Suppose an order-intake system follows this flow:

```mermaid
flowchart LR
    U[Caller] --> A[Lambda order-api]
    A -->|Synchronous HTTP| I[Inventory service]
    A -->|SendMessage| Q[SQS orders-lab]
    Q -->|Event source mapping| F[Lambda fulfillment-worker]
    F --> N[Notification service]
    F --> D[(Order state store)]
```

`order-api` returns right after checking inventory and sending the message successfully. Order fulfillment takes place in `fulfillment-worker`. Receiving an `accepted` status does not mean notifications went out or the state store updated.

| Business Milestone | Minimum Evidence | What Remains Unknown |
|---|---|---|
| `request_received` | Invocation received the request | Did inventory accept it? |
| `inventory_checked` | HTTP response was handled | Did the message send? |
| `message_sent` | SQS returned a send result | Did the consumer process it yet? |
| `processing_started` | Consumer started a record | Did it complete or retry? |
| `processing_completed` | Application confirmed outcome | Do external side effects need reconciliation? |

This map avoids using a green Lambda status to conclude an entire transaction succeeded. It also identifies where aggregate metrics, event logs, and individual execution traces belong.

## 2. Keep Three Types of Identifiers Separate

One flow can traverse multiple invocations, messages, and attempts. A single generic `request_id` field easily misleads.

| Identifier | Usage Scope | Example |
|---|---|---|
| Trace ID and Span ID | Relationships among traced operations | HTTP client span links to server span |
| AWS Lambda request ID | One specific invocation | Producer invocation differs from consumer invocation |
| SQS message ID | Message in SQS transport | Correlate send, receive, and record processing |
| Application `workflow_id` | Business work across stages | One lab order can be processed multiple times |
| `env`, `service`, `version` | System and deployment build | `lab`, `order-api`, `1.0` |

Sharing a `workflow_id` does not automatically create a parent-child relationship in APM. Sharing `env` does not prove two spans came from the same request. Conversely, a broken trace can still be investigated via a `workflow_id` deliberately carried in payloads and logs.

Business IDs need their own rules: who generates them, where uniqueness holds, whether replays keep them, and whether they contain sensitive data. Trace context serves observability; it does not replace idempotency keys or transaction identifiers.

## 3. Context Must Propagate Across Every Boundary

Distributed tracing links segments of a request using context carrying trace, span, and sampling info. The sender injects context into a carrier; the receiver extracts it before creating processing spans. HTTP typically uses headers. Messaging uses integration-supported metadata or payload fields. Datadog supports formats such as Datadog and W3C Trace Context; check configuration for your SDK. [Trace Context Propagation](https://docs.datadoghq.com/tracing/trace_collection/trace_context_propagation/).

```text
Current Lambda span
  -> HTTP client span
  -> headers containing context
  -> proxy / load balancer
  -> receiving service tracer extracts context
  -> inventory server span
```

For the chain to connect, both sender and receiver must be properly instrumented, carriers must not strip context, and both sides must understand compatible formats. Enabling the Extension on Lambda alone does not make an arbitrary HTTP service emit internal spans.

Never generate a trace ID manually and copy it into logs to simulate propagation. That fails to represent parent spans, sampling, or multi-operation structure. On supported protocols, prefer tracer propagation before adding custom code.

## 4. Observation Boundaries at a Dependency

Datadog Lambda Library and SDKs for Python and Node.js support various HTTP paths and AWS managed services, including SQS, SNS, EventBridge, and other async paths. When traffic passes through a host/container, that application needs instrumentation too. Exact capabilities depend on runtime, library, version, and event path. [Distributed Tracing with AWS Lambda](https://docs.datadoghq.com/serverless/aws_lambda/distributed_tracing/).

| Visible Component | What Can Be Concluded | What Cannot Yet Be Concluded |
|---|---|---|
| HTTP client span in Lambda | Lambda performed an instrumented HTTP call | What steps happened inside the remote service |
| Inventory server span | Receiver has instrumentation and span data | That every call is retained in Datadog |
| SQS send span | Producer invoked the send operation | That the consumer finished the work |
| Inferred managed-service span | Data modeling the managed-service boundary | That an Agent runs inside SQS |
| Database client span | Application executed a database operation | Full execution internals inside the database |

Datadog can infer spans for certain AWS managed resources from incoming Lambda events. That models the upstream resource boundary rather than measuring all internal activity of that resource. `DD_TRACE_MANAGED_SERVICES` relates to this feature. [Collect traces from non-Lambda resources](https://docs.datadoghq.com/serverless/aws_lambda/configuration/#collect-traces-from-non-lambda-resources).

A 1.5-second HTTP span is not enough to blame inventory CPU. That interval can include connection setup, network transit, waiting for response, or client retries. Cross-check dependency server spans, logs, and metrics before picking a fix.

## 5. Prepare a Lab with Clear Verification Scope

The lab uses two Python Lambdas, a dedicated SQS standard queue, and a mock inventory HTTP endpoint. Use synthetic data. Never point an error-testing consumer at a queue serving real systems.

Setup:

1. `order-api`: makes an HTTP request then sends a message to the queue.
2. `fulfillment-worker`: invoked by SQS event source mapping to process each record.
3. `orders-lab`: standard queue in the same Region as the consumer, with a DLQ and redrive policy for error tests.
4. Inventory endpoint capable of returning success, delay, or error based on lab headers.
5. Datadog AWS integration collecting queue metrics alongside app instrumentation sending traces and logs.

On each Lambda, install Datadog Lambda Library and Extension per Python docs, choosing layers for the exact Region, runtime, and architecture, and recording deployed versions. With handler redirection, Lambda handler is `datadog_lambda.handler.handler`; `DD_LAMBDA_HANDLER` points to the original handler. Other deployment methods can configure via IaC or wrappers. [Instrumenting Python Serverless Applications](https://docs.datadoghq.com/serverless/aws_lambda/instrumentation/python/).

These variables are illustrative fragments, not a complete deployment template:

```yaml
# Lambda order-api
DD_ENV: lab
DD_SERVICE: order-api
DD_VERSION: "1.0"
DD_TRACE_ENABLED: "true"
DD_LAMBDA_HANDLER: producer.handler
DD_SITE: "<DATADOG_SITE>"
DD_API_KEY_SECRET_ARN: "<DATADOG_API_KEY_SECRET_ARN>"
INVENTORY_URL: "<INVENTORY_LAB_HTTPS_ENDPOINT>"
QUEUE_URL: "<ORDERS_LAB_QUEUE_URL>"
```

The consumer uses `DD_SERVICE: fulfillment-worker` and `DD_LAMBDA_HANDLER: consumer.handler`. The `env`, `service`, and `version` tags let you filter telemetry by deployment identity. Do not give two applications the same service name just to make a map look continuous. [Connect telemetry using tags](https://docs.datadoghq.com/serverless/aws_lambda/configuration/#connect-telemetry-using-tags).

The producer needs permission to send to the exact queue; the consumer needs queue permissions required by event source mapping. Permissions to read the Datadog secret, KMS if used, and network egress for telemetry must also work. Datadog AWS integration IAM is separate from application execution roles.

Before wiring the full flow, verify each Lambda produces a trace and a log marker in Datadog independently. If a standalone function lacks telemetry, adding dependencies makes diagnosing breakages harder.

## 6. Producer: Call HTTP Then Send Message

The example uses `requests`, `boto3`, and synthetic data. Package dependencies properly for the deployment environment. Datadog must initialize before instrumented clients are used. Lambda instrumentation sets up the tracing lifecycle; do not add a second tracer provider just to run this example.

```python
# producer.py
import json
import os
import uuid

import boto3
import requests

sqs = boto3.client("sqs")


def handler(event, context):
    event = event or {}
    mode = event.get("mode", "ok")
    allowed_modes = {"ok", "http_slow", "http_error", "consumer_error"}
    if mode not in allowed_modes:
        raise ValueError("unsupported_lab_mode")

    workflow_id = str(uuid.uuid4())
    print(json.dumps({
        "stage": "request_received",
        "workflow_id": workflow_id,
        "producer_request_id": context.aws_request_id,
        "lab_mode": mode,
    }))

    response = requests.post(
        os.environ["INVENTORY_URL"],
        json={"workflow_id": workflow_id, "sku": "LAB-001"},
        headers={"X-Lab-Mode": mode},
        timeout=(1.0, 3.0),
    )
    response.raise_for_status()

    result = sqs.send_message(
        QueueUrl=os.environ["QUEUE_URL"],
        MessageBody=json.dumps({
            "event_type": "order.created",
            "workflow_id": workflow_id,
            "lab_mode": mode,
        }),
    )

    print(json.dumps({
        "stage": "message_sent",
        "workflow_id": workflow_id,
        "sqs_message_id": result["MessageId"],
        "producer_request_id": context.aws_request_id,
    }))
    return {
        "status": "accepted",
        "workflow_id": workflow_id,
        "sqs_message_id": result["MessageId"],
    }
```

This code illustrates observability; it does not implement idempotency, authentication, or transactional state/event consistency for real business logic. If HTTP succeeds yet SQS send fails, keep the outcomes of both operations distinct rather than logging a blanket `success`.

Python's `requests` integration creates HTTP client spans; the `botocore` integration covers `boto3` calls and supports injecting context into corresponding AWS paths. You do not need to manually add trace fields into this SQS body when using standard instrumentation. [Python SDK integrations](https://ddtrace.readthedocs.io/en/stable/integrations.html).

`SendMessage` returns the queue send outcome. The consumer does not need to finish by then. Keep `message_sent` separate from `processing_completed` to observe work happening outside the producer. [Amazon SQS SendMessage](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/APIReference/API_SendMessage.html).

`workflow_id` is generated anew per producer call. For APIs with caller retries, design how business identifiers and idempotency keys are preserved; minting a fresh UUID every call does not resolve duplicate transactions.

## 7. HTTP Service Must Receive and Export Its Own Telemetry

If your team owns inventory, instrument the server framework and send traces to Datadog. The server tracer must extract context from incoming HTTP requests. Inspect intermediary proxies too, as proxies can strip or overwrite headers.

If inventory is a third-party API you cannot instrument, you still have client spans, HTTP statuses, timeouts, and selective logs. Proof stops at the API boundary. Use vendor request IDs for reconciliation if the API contract provides them; never claim internal visibility into the vendor.

For Python on hosts/containers, one instrumentation method installs `ddtrace`, configures APM on the Agent, and launches via `ddtrace-run`. Lambda Extension serves the Lambda execution environment; containerized services need their environment's APM delivery path. [Tracing Python Applications](https://docs.datadoghq.com/tracing/trace_collection/automatic_instrumentation/dd_libraries/python/).

The lab inventory endpoint should expose this contract using a supported, instrumented HTTP framework:

| `X-Lab-Mode` Header | Endpoint Behavior | Producer Expectation |
|---|---|---|
| `ok` | HTTP 200 | Sends message |
| `http_slow` | Sleeps ~500 ms then HTTP 200 | Longer HTTP span, still sends message |
| `http_error` | HTTP 503 | `raise_for_status()` fails handler before send |
| `consumer_error` | HTTP 200 | Sends message to test consumer failure |

These values are lab-only. Never let external callers control failure modes on production endpoints. The 500 ms delay is test data for timeline visibility, not a general alert threshold.

## 8. Consumer: Observe Each Record and Report Batch Failures Properly

With SQS event source mapping, Lambda polls the queue and invokes the function with a batch. One invocation can hold multiple records. Delivery is at-least-once, so the application must tolerate duplicate record processing. [Using Lambda with Amazon SQS](https://docs.aws.amazon.com/lambda/latest/dg/with-sqs.html).

Start the lab with batch size 1 to verify a single message, then increase it to observe multi-record relationships. That clarifies the example rather than serving as a universal tuning value.

The code below uses a custom span for per-record business work. This added span lives inside the current invocation; it does not extract per-message context by itself or replace Lambda Library SQS instrumentation.

```python
# consumer.py
import json

from ddtrace import tracer


def process_record(record, context):
    with tracer.trace("order.process", resource="order.created") as span:
        payload = json.loads(record["body"])
        workflow_id = payload["workflow_id"]
        span.set_tag("workflow_id", workflow_id)
        span.set_tag("event.type", payload["event_type"])

        print(json.dumps({
            "stage": "processing_started",
            "workflow_id": workflow_id,
            "sqs_message_id": record["messageId"],
            "consumer_request_id": context.aws_request_id,
            "receive_count": record.get("attributes", {}).get(
                "ApproximateReceiveCount"
            ),
        }))

        if payload.get("lab_mode") == "consumer_error":
            raise RuntimeError("intentional_consumer_lab_error")

        # Lab performs no payments, emails, or real writes.
        print(json.dumps({
            "stage": "processing_completed",
            "workflow_id": workflow_id,
            "sqs_message_id": record["messageId"],
            "consumer_request_id": context.aws_request_id,
        }))


def handler(event, context):
    failures = []
    for record in event.get("Records", []):
        try:
            process_record(record, context)
        except Exception as exc:
            print(json.dumps({
                "stage": "processing_failed",
                "sqs_message_id": record["messageId"],
                "consumer_request_id": context.aws_request_id,
                "error_type": type(exc).__name__,
            }))
            failures.append({"itemIdentifier": record["messageId"]})

    return {"batchItemFailures": failures}
```

An exception exiting the context manager is recorded on the span before the handler catches it to assemble the batch response. The stable resource `order.created` groups operations. `workflow_id` is an investigative attribute, not placed in span names or service names. [Python custom instrumentation](https://docs.datadoghq.com/tracing/trace_collection/custom_instrumentation/python/).

`ReportBatchItemFailures` must be enabled on the event source mapping for per-record failure responses to take effect. Without it, returning `batchItemFailures` will not cause Lambda to retry individual failed records as intended. For FIFO queues, break out of the loop on the first failure and return both failed and remaining unprocessed records to preserve order. [Handling errors for an SQS event source](https://docs.aws.amazon.com/lambda/latest/dg/services-sqs-errorhandling.html).

In the standard queue lab, `consumer_error` fails deliberately every attempt. Bound tests using a redrive policy/DLQ and stop sending failing messages once evidence is gathered. Before production use, add idempotency, retryable error classification, and durable result persistence.

## 9. Verify the Happy Path in Two Directions

Send test event `{"mode":"ok"}` to the producer using the lab environment's Lambda invoke tool. Save timestamp, Region, function version/alias, `workflow_id`, and returned SQS message ID. Never substitute the invoke API's success status for reading the handler's outcome.

### Trace from Producer to Dependencies

In Datadog, filter to the recent run window, service `order-api`, and environment `lab`. Open the specific invocation/trace and verify:

1. Is there a Lambda span for the exact invocation?
2. Is there an HTTP client span for inventory?
3. If inventory is instrumented by you, is there a matching server span?
4. Is there an SQS send operation span?
5. Is there a link to the consumer in the trace or supported correlation UI?

Operation names can vary across SDK versions and span naming schemas. Identify spans by operation kind, dependency, and actual resource rather than demanding one static span name across versions.

### Trace from Business Work to Execution

From Logs Explorer, search by lab data:

```text
env:lab @workflow_id:<WORKFLOW_ID>
```

If pipelines have not promoted JSON into attributes yet, inspect raw logs and parsing before concluding the app emitted no logs. When locating `message_sent` and `processing_started`, match the SQS message ID. Grab the consumer request ID to pinpoint the invocation, then open its logs and trace.

With the Lambda Extension, Datadog uses the AWS Lambda request ID to correlate Lambda logs and spans. The custom `consumer_request_id` field in the example is extra application data, not automatically Datadog's standard correlation key. [Connect logs and traces](https://docs.datadoghq.com/serverless/aws_lambda/configuration/#connect-logs-and-traces).

Not finding a trace with a single filter is insufficient to declare the message lost. Check source logs, parsing, search scope, ingested traces, and query retention at the time of investigation.

## 10. Separate Send Time, Queue Wait Time, and Processing Time

A fast SQS send can still accompany a very slow business experience. Consider this synthetic timeline, in milliseconds from request receipt:

```text
0      producer receives request
10     starts HTTP inventory call
160    inventory returns response
170    starts SendMessage
200    SendMessage completes
220    producer returns accepted
5200   consumer begins processing record
5300   work completes
```

In this hypothetical data:

- HTTP client took ~150 ms.
- SQS send operation took ~30 ms.
- Roughly 5 seconds elapsed between send completion and consumer start.
- Consumer processing took ~100 ms.
- End-to-end from request start to work completion took ~5.3 seconds.

Intervals measure different things. That 5-second gap is an estimate between chosen timestamps and may include polling, batching, configured delays, and other factors. Never label that whole gap “SQS is slow” before checking consumer capacity and configuration.

To measure end-to-end in production, define start/end milestones, clock synchronization assumptions, and retry handling. Messages processed multiple times require distinguishing latency to first attempt, latency to final success, and total job age.

If steps run in parallel, do not sum all span durations to get user wait time. Two 200 ms dependencies running concurrently overlap; the critical path governs serial request latency.

## 11. Batches, Fan-Out, and Retries Change How You Read Traces

### One Invocation with Multiple Messages

Producer P1 sends M1, producer P2 sends M2, and Lambda receives a batch holding both M1 and M2. The consumer invocation is a single execution with two upstream work origins. A single parent-child link cannot represent every causal source.

When raising batch size, inspect how your current SDK represents context and links each record. Never attach the first record's context to all remaining records. The custom `order.process` span in our example helps separate per-record duration, yet `workflow_id` and message ID remain essential to confirm provenance.

### One Event Spawning Multiple Branches

An SNS event can fan out to several queues or subscribers. Each consumer completes on its own timeline. Identify which branch governs the outcome the user awaits; never infer full fan-out completion from one branch's status.

### One Message Delivered Again

Multiple `processing_started` logs sharing a message ID may reflect retries or redelivery rather than duplicate log shipping. Cross-check invocation IDs, receive counts, failure timestamps, visibility timeout, and DLQ state.

One `workflow_id` appearing across multiple message IDs may stem from producer retries or the app deliberately emitting a new event. Traces provide execution evidence; the application still needs business rules defining which side effects may repeat.

When a consumer returns a valid partial batch response, the invocation can finish normally while some records still require retries. Invocation error metrics and failed business record counts can diverge. Name metrics/logs for their true measurement unit rather than calling everything `error_count`.

## 12. When Traces Break: Investigate the Exact Boundary

Use this table to narrow hypotheses. Every row needs evidence on both sending and receiving sides.

| Symptom | Boundary to Inspect | Next Verification Step |
|---|---|---|
| Lambda trace exists, no HTTP client span | Client instrumentation | Are the client library and initialization order supported? |
| Client span exists, server starts a separate trace | HTTP propagation | Did context leave client, survive proxies, and get extracted by server? |
| SQS send succeeds, consumer has no logs | Transport and trigger | Check target queue, mapping, permissions, filters, and concurrency |
| Consumer has logs, trace not yet visible | Telemetry collection | Check tracing config, delivery path, time window, and sampling |
| Consumer starts an unlinked trace | Event propagation | Check SDK/version, event envelope, and intermediary metadata |
| Consumer span misses records | Batching and linking model | Check per-record spans, batch handling, and SDK capabilities |
| Only one deployment loses linkage | Deployment config | Check actual version/alias, runtime, library, and env vars |
| Traces vanish after hours | Retention and query scope | Check retention, timeframe, and filters |

Adapters that copy message bodies while dropping metadata break context links. A service consuming a message, building a new message, and sending to another queue needs instrumentation on both operations or explicit propagation design. Identical business payloads do not preserve context.

For S3 change events or DynamoDB Streams, Datadog supports Span Auto-linking across supported technologies, operations, and versions. Links may appear as Span Links rather than one unified trace tree. Sampling and retention also affect whether linked spans remain visible. [Span Auto-linking](https://docs.datadoghq.com/serverless/aws_lambda/distributed_tracing/#span-auto-linking).

Record findings like “producer span exists, consumer log exists, context lost across adapter X” once proven. That leads directly to action compared to saying “serverless tracing is broken.”

## 13. Use Metrics to Gauge Scope of Impact

Traces illuminate individual executions. Queue metrics reveal system-wide health and tell whether an issue goes beyond a single sample. Datadog's Amazon SQS integration pulls SQS metrics via AWS integration; having queue metrics does not automatically enable distributed tracing for applications. [Amazon SQS Integration](https://docs.datadoghq.com/integrations/amazon_sqs/).

Monitor these signal groups, selecting exact metrics available in your Datadog account:

| AWS/SQS Signal | Operational Question | Reading Alongside Other Signals |
|---|---|---|
| `ApproximateNumberOfMessagesVisible` | How many messages are ready to receive? | Rising backlog plus falling consumer throughput points to capacity shortage |
| `ApproximateNumberOfMessagesNotVisible` | How many messages are in-flight? | Correlate with duration, concurrency, and visibility timeout |
| `ApproximateAgeOfOldestMessage` | Is backlogged work aging? | Read alongside backlog, errors, and redrive policy |
| Messages received/deleted | Is the consumer active? | Do not equate with unique completed orders |
| Visible messages in DLQ | Is work falling off the main path? | Investigate cause before replaying |

Many SQS metrics are approximate. A single message can be received multiple times, so `NumberOfMessagesReceived` does not count unique jobs. Age metrics have specific behavior for repeatedly failing messages and DLQs; check definitions before setting business SLOs. [Available CloudWatch metrics for Amazon SQS](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-available-cloudwatch-metrics.html).

A useful lab dashboard places side by side: inventory latency/errors, consumer duration/throttles, queue backlog/age, and `processing_failed` logs. Match Region, environment, and queue/function scope; never put a production queue chart next to lab function traces and infer causality.

If inventory HTTP is healthy and consumer duration is flat while backlog and age climb, check incoming rate, polling, and concurrency limits first. If every consumer waits seconds on a notification API, raising concurrency can push excess load onto that API. Check dependencies before blindly scaling consumers.

## 14. When Pipeline Visibility at Scale Is Needed

Systems with many producers, queues, and consumers may need pathway latency and throughput beyond individual traces. Datadog Data Streams Monitoring targets pipeline visibility to locate bottlenecking producers, consumers, or queues. This capability requires separate setup and support checks; never assume it is active just because APM shows SQS spans. [Data Streams Monitoring](https://docs.datadoghq.com/data_streams/).

For SQS, verify language, tracer, and Lambda Library support matrices before deploying. Data Streams Monitoring uses a message attribute to track pathways; reserve attribute space within SQS limits. Observability metadata therefore becomes part of the message transport contract. [Data Streams Monitoring for Amazon SQS](https://docs.datadoghq.com/data_streams/setup/technologies/sqs/).

In the lab, distributed traces, logs, and queue metrics suffice to verify the two basic hops. Only expand into pipeline monitoring when driven by a clear question like “which branch drives end-to-end completion delay?” and with clear plans to evaluate returned data.

## 15. Custom Protocols Need a Propagation Contract

Some systems use custom APIs, event transformers, or third-party brokers that drop standard context. Design a contract before adding extractors:

1. Specify the carrier holding context without breaking message schemas or signatures.
2. Use tracer inject APIs to format context; never concatenate trace IDs and parent IDs manually.
3. Have the receiver extract context before initializing the linked work span.
4. Define behavior when context is missing, malformed, or untrusted.
5. Test retries, batches, fan-out, and intermediate adapters.

Datadog documents custom propagation/extractors for unsupported paths. Use examples matching your runtime and version; never apply a single-record extractor verbatim to multi-source batches. [Trace propagation for Lambda](https://docs.datadoghq.com/serverless/aws_lambda/distributed_tracing/#trace-propagation).

Trace context is not an authentication token. Never use trace IDs to authorize actions or decide which orders a customer may access. Across partner boundaries, agree on header/metadata handling policies and maintain proper business correlation IDs for reconciliation when traces cannot span across.

You do not need full request, response, or message body logging just to prove propagation. Verify context in lab environments using redacted required metadata; keep tokens, personal data, and unrelated payloads out of logs.

## 16. Sampling, Retention, and Cost Follow Observability Goals

Multi-hop flows generate many spans, especially with large batches, HTTP retries, or failing consumers. Before tuning sampling, locate where data disappears: did the SDK emit spans, were spans sent, did the backend ingest them, and are they still queryable?

Datadog Lambda uses `DD_TRACE_SAMPLING_RULES` to configure invocation sampling; ingestion and retention are distinct stages. [Select sampling rates for APM spans](https://docs.datadoghq.com/serverless/aws_lambda/configuration/#select-sampling-rates-for-ingesting-apm-spans).

Never use found trace counts as a denominator replacing total messages or requests. In a low-traffic lab, pick a policy capturing test runs within authorized scope and revert after verification. For long-queued or late-replayed events, check timestamps of both send and processing; one end disappearing can reflect retention rather than broken propagation.

Keep metric tags bounded—like `env`, `service`, `event_type`, and `outcome`. Put workflow IDs, message IDs, and invocation IDs in logs or span attributes for targeted lookup. Creating metric series per ID scales cost with job volume without improving operational aggregation.

Counting retries by attempt and counting business outcomes by job are two different measurements. Dashboards must label units explicitly: invocations, records, message delivery attempts, or completed workflows.

## 17. End-to-End Verification Lab Exercise

Run each scenario with a small event count, wait long enough for processing, and archive evidence.

| Scenario | Intentional Change | Evidence to Collect |
|---|---|---|
| Happy path | `mode=ok` | HTTP success, SQS send, consumer completed with same workflow |
| Slow HTTP | `mode=http_slow` | Longer HTTP span; distinguish queue wait |
| HTTP error | `mode=http_error` | Producer fails before SQS send; expect no consumer run |
| Consumer error | `mode=consumer_error` | Producer accepted, record error span, receives/retries, and DLQ per config |
| Multi-source batch | Increase batch size, send several lab events | Distinguish single invocation from individual messages/workflows |
| Intentional trace split | Drop propagation in a separate lab adapter | Logs prove work passed through; pinpoint exact context-loss boundary |

Never turn off propagation on shared resources to test the last case. Without a separate lab adapter, describe the test design for the final scenario instead of altering user-serving routes.

The output record should contain:

```text
Environment / Region:
Producer version and service:
Consumer version and service:
Runtime / Lambda Library / tracer / Extension:
Queue and event source mapping:
Batch size / partial batch response / DLQ:
Workflow ID:
Producer invocation ID:
SQS message ID:
Consumer invocation ID or retry runs:
Observed HTTP hop:
Observed queue/consumer hop:
Measured send / wait / processing times:
Business outcome evidence:
Unobserved gaps and next hypothesis:
```

After the lab, stop sending error events, check lab messages remaining in the queue/DLQ, and handle per test plan. Restore temporary sampling or propagation settings, keep learning evidence, and tear down unused lab resources within ownership boundaries.

You achieve the goal when you can trace from a request to an HTTP dependency, from a queue send to each consumer attempt, and explain wait intervals and final outcomes. When a full trace cannot connect, you can still point to the hop with evidence, the hop missing context, and the signal that will test your next hypothesis.
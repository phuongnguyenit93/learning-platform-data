# Correlating Traces With Logs and Runtime Metrics

A trace shows which steps a request went through and where time was spent. Logs can explain a specific error or business state during a step. Runtime metrics add process context, such as memory, CPU, garbage collection, or thread counts.

These three signals correlate through different keys. **Trace ID and span ID** locate logs tied to a specific operation. **Service, environment, version, and runtime identity** align application state within the relevant time window.

This lesson guides configuring, verifying, and investigating with all three sources. Main examples use Python, the Datadog SDK, and the Agent in a lab. Code and outputs below have not been executed on a live system.

## 1. Pick the Right Question for Each Signal

| Signal | Typical Question | Unit of Observation |
|---|---|---|
| Trace/span | Which step slowed down the request? | An operation and its relationships |
| Log | What was the specific error and context? | An event record |
| Runtime metric | Is the process under resource pressure or changing behavior? | Time series of a runtime or runtime group |
| Host/container metric | Is the underlying infrastructure having an issue? | Host, container, or infrastructure resource |

Example:

```text
Trace:
payment.call took 850 ms

Log attached to same span:
dependency timeout when calling payment system

Runtime:
Process RSS and CPU in the relevant window

Infrastructure:
Container CPU throttling or network errors, if corresponding data exists
```

A log with a matching timestamp belonging to a different request does not automatically explain the trace. Rising CPU metrics across the whole service also do not prove the inspected request caused the CPU increase.

Correlating data narrows the context. Concluding a root cause requires additional supporting evidence.

## 2. Map of Correlation Keys

| Key | Used to Connect | What to Preserve |
|---|---|---|
| Trace ID | Spans and logs within one trace | Valid format, not type-converted in a way that loses precision |
| Span ID | Logs to the active operation | Captured at the time the log is emitted |
| service | Service identity across telemetry | Stable and consistent name |
| env | Environment separation | Matching value and casing |
| version | Deployment release distinction | Reflects actual deployed version |
| runtime_id | Distinguishes runtime instances when supported | Do not confuse with Trace ID or job ID |
| host/container metadata | Infrastructure context | Correct resource and time range |

Datadog recommends injecting trace ID, span ID, and Unified Service Tagging values into logs. Logs must be parsed into attributes for correlation mechanisms to work. [Correlate Logs and Traces documentation](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/)

### A log has two levels of relationship

For example:

```text
service=checkout-api, env=lab
```

helps find logs for that service in that environment.

Adding trace ID narrows down to logs from the request under investigation. Adding span ID narrows down to a single operation inside that request.

Do not treat these three levels as equivalent:

```text
Same service
Same trace
Same span
```

A trace can cross multiple services; within one service, many requests execute concurrently.

## 3. Separating the Three Collection Paths

```mermaid
flowchart LR
    A["Application and Datadog SDK"] --> T["Traces path"]
    A --> L["Logger and log output"]
    A --> M["Runtime metrics path"]
    T --> G["Agent and appropriate intake"]
    L --> C["Collect, parse, and index logs"]
    M --> R["DogStatsD or chosen export path"]
    G --> D["Datadog APM"]
    C --> D
    R --> D
```

The diagram depicts paths to verify, not a claim that every deployment passes through a single endpoint.

Enabling log injection only adds correlation info to log records per integration. It does not prove logs were collected, parsed, and retained in the index.

Similarly, having traces flow through the APM port does not prove the runtime metrics path works. In this lesson's DogStatsD setup, that is a separate metric path.

A verification plan must answer all three:

```text
Where do traces go?
Where are logs written and collected?
Which path delivers runtime metrics?
```

## 4. Establish Shared Identity First

Example lab application configuration:

```text
DD_ENV=lab
DD_SERVICE=checkout-api
DD_VERSION=correlation-lab-v1
```

These three values support linking across traces, metrics, and logs. `version` should distinguish different releases while `service` maintains a stable service identity. [Unified Service Tagging documentation](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/)

Check actual ingested data, not just manifests:

| Source | What to See |
|---|---|
| Trace | Effective `env`, `service`, `version` from SDK |
| Log | Canonical `service` and normalized environment/version values |
| Runtime metric | Corresponding tags and identifiable instance |
| Agent/container | Supporting metadata for cross-checking when needed |

A JSON log containing an `env` field does not ensure every `env:lab` query works as expected. Check whether it is stored as a tag, an attribute, or normalized by an integration.

If logs store environment as an attribute, queries may require `@env:lab`. If your organization uses Unified Service Tagging tags, use the matching tag syntax. The goal is consistent values and semantics, not forcing identical raw shapes across every schema.

### Subtle mismatches easily overlooked

```text
Trace: service=checkout-api
Log: service=python
Metric: service=checkout

Trace: env=lab
Metric: env=Lab
```

Similar-looking values can still cause navigation or filtering mismatches. Confirm exact casing and names at the receiving end.

## 5. Log Injection Must Happen Inside the Right Context

Logs should pull IDs from the context active at the moment of logging. Once execution leaves that scope, the logger must not keep attaching the previous request's ID.

Correct intent example:

```text
Start request span
    → start payment span
        → log call error
    → finish payment span
Finish request span
```

Logs emitted inside the payment span can bind to that span. Application startup logs outside any trace will lack valid IDs; that is normal and does not call for inventing a fake Trace ID.

### With Python logging

Datadog guides enabling auto instrumentation and outputting log record attributes `dd.trace_id`, `dd.span_id`, `dd.env`, `dd.service`, and `dd.version`. Having attributes on the record is insufficient if the formatter does not write them out. [Correlating Python Logs and Traces documentation](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/python/)

Steps:

1. Load the SDK before using the logging path to instrument.
2. Enable the corresponding logging integration.
3. Formatter preserves correlation fields.
4. Application logs while a span is active.
5. Collection pipeline preserves the fields intact.
6. Log processing parses and maps them accurately.

Do not store a request's context in a global variable reused across subsequent logs. In multi-job workers, that causes misattributed log links.

## 6. Python Example: JSON Logs Inside Spans

Assumptions:

- SDK and Agent are installed per compatible versions.
- Run with `ddtrace-run` to load instrumentation.
- Stdout logs are collected as one JSON record per line.
- No downstream formatter strips the new fields.
- Traces and runtime metrics share the same `service`/`env`/`version`.

Lab configuration by intent:

```text
DD_ENV=lab
DD_SERVICE=checkout-api
DD_VERSION=correlation-lab-v1
DD_LOGS_INJECTION=true
DD_TRACE_AGENT_URL=http://datadog-agent:8126
DD_RUNTIME_METRICS_ENABLED=true
DD_AGENT_HOST=datadog-agent
DD_DOGSTATSD_PORT=8125
```

Hostnames are illustrative. Trace and metric variables must match the actual SDK, transport, and Agent location. Do not assume `localhost` inside a container points to the Agent.

Application code:

```python
import json
import logging
from datetime import datetime, timezone
from time import sleep

from ddtrace.trace import tracer


class CorrelationJsonFormatter(logging.Formatter):
    def format(self, record):
        fields = record.__dict__

        event = {
            "timestamp": datetime.fromtimestamp(
                record.created, timezone.utc
            ).isoformat(),
            "message": record.getMessage(),
            "status": record.levelname.lower(),
            "service": fields.get("dd.service", ""),
            "env": fields.get("dd.env", ""),
            "version": fields.get("dd.version", ""),
            "dd.trace_id": str(fields.get("dd.trace_id", "0")),
            "dd.span_id": str(fields.get("dd.span_id", "0")),
            "lab_run": getattr(record, "lab_run", "correlation-42"),
        }

        if record.exc_info:
            event["error.stack"] = self.formatException(record.exc_info)

        return json.dumps(event, ensure_ascii=False)


handler = logging.StreamHandler()
handler.setFormatter(CorrelationJsonFormatter())

log = logging.getLogger("correlation-lab")
log.handlers.clear()
log.addHandler(handler)
log.setLevel(logging.INFO)
log.propagate = False


def process_order(sequence):
    with tracer.trace(
        "checkout.process",
        resource="process_order",
    ):
        log.info("Started lab order seq=%s", sequence)

        with tracer.trace(
            "payment.call",
            resource="lab_payment",
        ):
            sleep(0.03)
            log.info("Lab payment completed seq=%s", sequence)

        log.info("Finished lab order seq=%s", sequence)


if __name__ == "__main__":
    log.info("Lab process started outside a request span")

    try:
        for number in range(60):
            process_order(number)
            sleep(1)
    finally:
        tracer.shutdown()
```

Assuming the file is `correlation_lab.py`:

```bash
ddtrace-run python correlation_lab.py
```

This keeps the lab process running for roughly one minute to provide observation time. It is not a guarantee that runtime metrics always appear after exactly one minute; check actual emission intervals and collection behavior.

The code creates spans manually so scope is explicit. When applying to an already auto-instrumented application, do not add a duplicate server span with the same meaning merely to mimic this example.

### What to look for in output

Logs from the same `process_order` iteration should share the related Trace ID. The log inside `payment.call` should carry that operation's Span ID, different from the outer span's Span ID.

The startup log outside any span must not be expected to carry a valid request Trace ID.

SDK-generated IDs must not be hardcoded to sample numbers. Do not put an arbitrary ID into correlation fields just to make navigation buttons appear.

## 7. Parsing and Mapping IDs in the Logs Pipeline

Fields present in JSON must be recognized as attributes by the logs system. For plain-text formats, parsing must precede mapping.

When using self-managed pipelines, a Trace Remapper specifies which attribute acts as the log's official trace ID. Appropriate log integrations may already handle this step. [Trace Remapper documentation](https://docs.datadoghq.com/logs/log_configuration/processors/trace_remapper/)

Illustrative configuration snippet:

```json
{
  "type": "trace-id-remapper",
  "name": "Use SDK trace ID for correlation",
  "is_enabled": true,
  "sources": ["dd.trace_id"]
}
```

This is a single processor object for explanation, not a complete API request to create or update a pipeline.

Before adding a remapper:

```text
Inspect ingested logs
    → verify fields and types
    → check existing integration/pipeline
    → identify canonical trace ID
    → add mapping only if actually needed
```

Do not stack multiple competing remappers without knowing which rule is currently active.

### IDs must keep the exact representation supplied by the SDK

Trace IDs and Span IDs are not numbers for arithmetic. Keep them as strings per SDK output and documentation.

Common mistakes:

- Parsing long IDs as floating-point numbers and losing precision.
- Truncating IDs to fit an old field.
- Converting decimal to hex or vice versa inconsistently with pipeline rules.
- Stripping leading zeros when the format requires keeping them.
- Choosing a business request ID as the trace ID.
- Leaving IDs inside the message string without parsing them into attributes.

Python log correlation instructs parsing IDs as strings and remapping appropriately when not using a standard log integration. [Correlating Python Logs and Traces documentation](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/python/)

When using 64-bit or 128-bit IDs depending on configuration, rely on matching SDK and pipeline support; do not truncate them just to resemble screenshots from older tutorials.

## 8. Runtime Metrics Use a Separate Collection Path

Runtime metrics describe runtime state such as memory, garbage collection, and execution activity. Support, enablement, and metric sets depend on language and version. A generic flag does not create capabilities unsupported by the runtime. [Runtime Metrics documentation](https://docs.datadoghq.com/tracing/metrics/runtime_metrics/)

This lesson uses the DogStatsD path:

```text
SDK runtime metrics
    → Agent DogStatsD endpoint
    → Datadog Metrics
```

In Python, `DD_RUNTIME_METRICS_ENABLED` enables runtime metric collection; DogStatsD host, port, or URL settings must match the chosen delivery path. `DD_TRACE_AGENT_URL` does not replace all metric settings. [Configuring the Python SDK documentation](https://docs.datadoghq.com/tracing/trace_collection/library_config/python/)

A verification matrix:

| Traces | Logs | Runtime Metrics | How to Read |
|---|---|---|---|
| Yes | Yes | Yes | Ready to begin cross-checking |
| Yes | No | Yes | Check logging, collection, and processing |
| Yes | Yes | No | Check support, enablement, and metric path |
| No | Has ID | Yes | Check trace ingestion/retention and SDK |
| No | No | No | Check process, SDK, Agent, and common config |

### Do not skip checking metric transport just because traces work

In containers, the TCP path for APM may be open while the UDP or socket path for DogStatsD is missing.

Check:

- Does the Agent accept DogStatsD over the chosen transport?
- Are the host/port or socket used by the app accurate?
- If in separate containers, do network paths and listeners align?
- If using a socket, are mounts and permissions correct?
- Does the process stay alive long enough to emit metrics per collection intervals?
- Are metrics present in Metrics Explorer yet hidden by wrong query filters?

Do not test a UDP port by extrapolating from a TCP probe. Use tools and evidence matching the transport.

## 9. Linking Metrics to the Right Runtime

A single service can run multiple processes and replicas. Looking only at service-wide averages can hide one unhealthy instance behind others.

When the SDK supports enhanced runtime metrics, `runtime_id` distinguishes an individual runtime instance; configuration and defaults vary by language. It is not a key attaching a separate metric to each request. [Runtime Metrics documentation](https://docs.datadoghq.com/tracing/metrics/runtime_metrics/)

Example questions:

```text
On which replica were requests slow?
During that window, did that runtime experience memory or CPU pressure?
Which version was running?
Did other replicas show the same behavior?
```

If you need runtime ID in Python per your version's capabilities, check documentation and received data before adding filters on that tag.

Do not copy the runtime ID of a restarted process and expect it to represent the new process.

### Runtime ID differs from PID and Trace ID

| Value | Role |
|---|---|
| Trace ID | One distributed trace |
| Span ID | One operation |
| PID | OS process ID within its scope |
| runtime_id | Telemetry runtime identity when supported |
| container ID | Container identity |
| service | Set of applications sharing a role |

A metric with runtime ID helps select the right process. It still aggregates activity from all concurrent requests running inside that process.

## 10. Navigating From Trace to Log and Log to Trace

An investigation workflow:

1. Select the service, environment, and incident time range.
2. Open a representative trace.
3. Identify the span to inspect, such as `payment.call`.
4. Use the correlated logs view to read related records.
5. Check each log's timestamp, service, and operation.
6. If needed, open the log to inspect error type, message, and permitted business data.
7. Return to the trace and evaluate hypotheses.

In the reverse direction:

1. Find error logs matching explicit criteria.
2. Verify they carry valid correlation.
3. Open the linked trace if still available.
4. Inspect outer spans and dependency operations.

Do not search all logs of a service across an entire day and call them "logs of the trace."

### Maintain the right time range

An async task may execute after the creating request. With queue propagation, related logs can sit at a different timestamp.

Too narrow a time range can make a valid link look empty. Too wide a time range pulls unrelated logs into manual review.

Start around the operation under inspection, then expand based on evidence like queue wait or retries.

### Span ID clarifies where a log belongs

A trace has three spans:

```text
checkout.process
├── inventory.call
└── payment.call
```

A timeout log belonging to `payment.call` has a different meaning than one from `inventory.call`. Having only Trace ID without Span ID still locates logs within the request, yet leaves the exact operation needing further verification.

## 11. Why Might a Log Have a Trace ID Yet Fail to Open a Trace?

Logs and traces are sampled and retained under independent policies. A log can hold a valid Trace ID while the trace was never ingested or is no longer retained. This does not automatically prove injection failed. [Logs Troubleshooting documentation](https://docs.datadoghq.com/logs/troubleshooting/#log-has-a-trace-id-but-the-associated-trace-is-missing)

Verification order:

```text
Is the ID valid and parsed accurately?
Does data belong to the right organization/site and environment?
Is the time range appropriate?
Did SDK or Agent report trace-sending errors?
Did sampling or retention affect availability?
Do logs and traces share retention policies covering the investigation window?
```

Conversely, a trace existing without logs may stem from collection, exclusion, quota, retention, or read permissions.

Do not "fix" a valid ID field just because data on the other side is unavailable.

### Distinguish three reporting states

| State | What Is Known |
|---|---|
| Correlation written | ID was present when the log was emitted |
| Correlation recognized | Logs system parsed the linking attribute accurately |
| Opposite signal available | Trace or log can be opened per permissions and retention |

It is possible to satisfy the first two states without the third. When handing off, state accurately which part was verified.

## 12. Aligning Traces With Runtime Metrics by Scope

After selecting a slow trace, inspect runtime metrics in a window bracketing the operation and for the exact instance if supported.

Hypothetical analysis example:

```text
10:02:00–10:03:00:
Several checkout requests slower than baseline

Representative trace:
Most time spent inside render step

Correlated logs:
Render start and end messages present, no dependency errors

Runtime:
Memory and GC activity elevated on the corresponding instance
```

This observation supports investigating allocations or in-process work. It is not yet sufficient to conclude GC caused every slow request.

Additional evidence needed:

- Multiple representative traces showing the same pattern.
- Behavior on other instances.
- Related release version or workload shifts.
- Profiles or detailed measurements when needed.
- Ruling out dependencies and queue wait if plausible.

### Metrics have their own resolution and aggregation

An 80 ms request may sit inside a longer metric bucket. The bucket value is not an isolated measurement of that exact 80 ms alone.

Narrowing the time range and interpolating does not turn metrics into measurements at a resolution never collected.

Check:

```text
What does the metric measure?
Gauge, count, or another type?
What is the unit?
Which rollup is applied?
Is it averaged, maxed, or summed across instances?
Does it match the trace's runtime and version?
```

A name containing "gc" does not tell you whether the value is count, duration, rate, or fraction. Read metric metadata before stating conclusions or setting thresholds.

## 13. Designing an Investigation Dashboard

You do not need every runtime metric on one page. Pick views tied to questions:

| Section | Content |
|---|---|
| Requests | Throughput, errors, latency by service/version |
| Traces | Links or views leading to representative traces |
| Logs | Correlated logs in the same scope |
| Runtime | Memory, CPU, GC, or threads appropriate to runtime |
| Infrastructure | Host/container resources to evaluate hypotheses |
| Changes | Relevant deployment or config milestones |

Keep environment, service, and version filters prominent. When investigating a single instance, know which widgets actually support and apply an instance filter.

### Avoid aggregations that hide a failing instance

Suppose two processes in the same service have RSS:

```text
Process A: 900 MiB
Process B: 100 MiB
```

The average is 500 MiB. That figure does not describe process A. If slow traces belong to A, reading only the average can misdirect the investigation.

Likewise, summed CPU across multiple instances cannot be compared directly against a per-process CPU figure without aligning units and aggregations.

### Avoid using Trace ID as a metric tag

Runtime metrics should not be tagged by Trace ID to force a one-to-one mapping with requests. That explodes combinations and breaks the process-resource observation model.

Keep request and trace IDs in traces and logs for investigation. Use operationally meaningful, bounded dimensions for metrics.

## 14. Layer-by-Layer Verification in the Lab

### Application layer

Inspect stdout or test log files:

- Is each log line valid JSON?
- Are business messages still readable?
- Do logs inside spans carry correlation IDs?
- Do logs across different scopes change IDs appropriately?
- Do logs outside spans avoid inheriting the previous request's ID?

### Logs layer

After ingestion:

- Do timestamps match the test window?
- Are `service`/`env`/`version` preserved accurately?
- Were IDs kept as strings rather than precision-loss numbers?
- Is canonical trace ID mapping active?
- Are quotas, exclusions, or permissions interfering?

### Traces layer

In APM:

- Does the lab session trace appear?
- Does `payment.call` sit properly beneath `checkout.process`?
- Can payment logs be opened from the corresponding operation?
- Does the next loop iteration create a fresh span and Trace ID as designed?

### Runtime metrics layer

In metrics or service views:

- Are metrics present for the running runtime?
- Do `service`/`env`/`version` tags match?
- Can individual instances be selected when supported?
- Do metrics cover the lab window?
- Is metric transport failing or configured differently from trace transport?

Once every layer shows evidence, test a controlled error path. Confirm which span holds the error log and verify scope cleanup afterward.

### Result matrix to save

```text
SDK and runtime versions
Agent and deployment model
How injection is enabled
Formatter or logger integration
One Trace ID and Span ID from the test run
Parsing and remapping names/paths
How runtime metrics are enabled
Metric transport and tags
Absolute time range
Pass, missing, or inconclusive items
```

Do not save a pile of screenshots without queries, timestamps, or data sources; others will struggle to reproduce them.

## 15. Common Errors and Fixes

| Symptom | Check First |
|---|---|
| Logs have message only, no IDs | SDK logging integration and formatter |
| Local logs have IDs, ingested logs do not | Agent collection, parsing, field rename/drop |
| IDs inside message yet not linked | Missing parsing or incorrect mapping |
| IDs mutated after parsing | Data type and precision |
| Logs outside requests carry stale IDs | Leaked scope or cached ID in logger |
| ID present yet trace missing | Sampling, retention, send error, org/site |
| Traces present yet runtime metrics empty | Support, enable flag, DogStatsD path, or export |
| Metrics exist yet do not appear alongside trace | `env`/`service`/runtime scope and supported version |
| Fast trace yet high service memory | Could be other operations in the same process |
| Error logs and CPU rise together | Initial correlation only; verify scope and hypotheses |
| Same runtime missing after restart | Runtime identity changed |
| Async worker links logs to wrong trace | Context passing and closing per execution |

Fix at the layer with evidence of failure. Do not enable every SDK feature or replace entire pipelines just because one link is missing.

## 16. Exercises and Self-Check

### Exercise A — Formatter drops IDs

The SDK added correlation fields to the log record, yet the formatter outputs only `message`. Why do ingested logs fail to link to traces?

The values were never written into output for the collection pipeline to read. Adjust the formatter or logger integration, then verify both raw logs and post-ingest attributes.

### Exercise B — Traces work yet metrics are empty

The app sends traces to the Agent on 8126. Runtime metrics via DogStatsD show no data. Can you skip checking metric networking just because traces work?

No. The two paths use distinct transports and listeners. Verify metric configuration for the environment.

### Exercise C — Logs exist yet trace is gone

Logs have valid Trace IDs, yet trace data was not retained per policy. Should you edit the IDs or add another remapper?

There is no basis for doing so. Check ingestion/retention policies and data availability first; a valid ID cannot resurrect an unretained trace.

### Exercise D — Runtime metrics do not belong to one request

A slow 100 ms trace sits inside a metric bucket with high CPU. Can you state that specific request caused the high CPU?

Not yet. The metric can reflect many operations in the same process and time window. Gather further evidence on scope, instance, workload, and timing.

### Self-check questions

1. How does "same service" differ from "same trace" and "same span"?
2. Why are injection and collection two separate steps to verify?
3. Which correlation fields should the formatter keep?
4. Why should IDs be parsed as strings?
5. When is a Trace Remapper needed?
6. How does `runtime_id` differ in role from Trace ID and PID?
7. Why not use Trace ID as a runtime metric tag?
8. Having traces without metrics suggests checking which path?
9. Why might logs and traces not both be available even with valid IDs?
10. What additional evidence is needed to conclude root cause from all three signals?

You have mastered this topic when you can move from a trace to specific logs, select matching runtime context, and clearly separate observed evidence from hypotheses about error or latency causes.

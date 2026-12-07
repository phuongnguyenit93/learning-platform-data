# Applying Sampling Policies and Verifying Retained Data

Trace sampling helps control how much telemetry is stored, yet policies must retain traces with diagnostic value. In this hands-on lab, we configure a Java/Spring Boot application to produce three groups of requests: normal requests, error requests, and slow requests. The Collector will retain every error trace, retain traces whose duration exceeds a threshold, and retain only a small percentage of normal traces.

The lab also compares **head sampling** in the Java SDK with **tail sampling** in the Collector. Head sampling decides when a span is created; tail sampling waits for trace data before deciding. If the SDK already drops a trace before export, the Collector cannot recover those spans. Therefore, when tail sampling must select based on errors or latency, participating applications must send candidate spans to the Collector.

## 1. Objectives and Expected Outcomes

After this lab, learners can:

- Distinguish head sampling from tail sampling.
- Configure the `ParentBased` `TraceIdRatio` sampler in the Java SDK.
- Configure the `tail_sampling` processor with error, latency, and probabilistic policies.
- Explain why error traces cannot be retained if a head sampler already dropped them.
- Generate workloads with known outcomes to verify retained data.
- Count traces by Trace ID rather than confusing span count with trace count.
- Identify causes of missing spans or inaccurate trace sampling decisions.
- Tune `decision_wait`, `num_traces`, and routing when deploying multiple Collectors.

## 2. Practice Scenario

A `checkout-service` handles requests and may call downstream services. We create three operation groups:

| Group | Behavior | Tail Sampling Expectation |
| --- | --- | --- |
| Normal | Returns quick success | Retain roughly 10% |
| Error | Marks span `ERROR` and returns HTTP 500 | Retain 100% |
| Slow | Trace duration exceeds 1,000 ms | Retain 100% |

Policies in this lab combine using OR logic: a trace is kept if it matches at least one policy. Normal traces matching neither of the first two policies are evaluated by the 10% probabilistic policy.

The goal is to verify three distinct outcomes rather than merely seeing a few spans in the backend:

1. Error traces are always present after sampling decisions finish.
2. Slow traces are always present after sampling decisions finish.
3. Across a sufficiently large set of normal traces, the retained ratio is roughly 10%, though not necessarily exactly 10%.

## 3. Distinguishing Head Sampling and Tail Sampling

| Criterion | Head Sampling | Tail Sampling |
| --- | --- | --- |
| Decision timing | When the span starts | After the Collector receives required data or wait window expires |
| Typical config location | Java SDK/Agent | OpenTelemetry Collector |
| Data available for decision | Context and information present at span creation | Status, duration, attributes, and received spans |
| Application resources | Reduces recorded/exported spans from the start | Applications must record/export candidate traces |
| Retain all errors | Cannot depend on errors occurring after decision time | Possible if Collector receives the span showing the error |
| Complexity | Lower | Higher; requires memory, wait windows, and Trace ID routing |

A head sampler generally does not know whether a request will fail or how long it will take in the future. It decides when the span is created, before most processing completes.

A tail sampler can inspect trace status and duration after receiving spans. In return, the Collector must buffer data temporarily in memory and wait for related spans to arrive.

## 4. Head Sampling with ParentBased TraceIdRatio

With the Java SDK or Java Agent, proportional sampling can be configured using:

~~~bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
~~~

This sampler applies the ratio to root traces. Child spans respect the sampling decision from their parent, keeping services within the same trace more consistent.

For example, if a root trace is sampled, child spans with a sampled parent continue to be recorded; if the root is dropped and that decision is propagated, child spans follow that decision.

The `0.10` ratio is a probabilistic sampling rate by Trace ID, not an exact per-minute quota. With a small set of requests, the retained trace count may deviate significantly from 10%.

## 5. Configuring the Java Agent for the Head Sampling Branch

PowerShell example:

~~~powershell
$env:OTEL_SERVICE_NAME = "checkout-service"
$env:OTEL_RESOURCE_ATTRIBUTES = "deployment.environment.name=lab"
$env:OTEL_EXPORTER_OTLP_PROTOCOL = "grpc"
$env:OTEL_EXPORTER_OTLP_ENDPOINT = "http://localhost:4317"
$env:OTEL_TRACES_SAMPLER = "parentbased_traceidratio"
$env:OTEL_TRACES_SAMPLER_ARG = "0.10"

java -javaagent:"C:\otel\opentelemetry-javaagent.jar" -jar .\target\checkout-service.jar
~~~

Environment variables are read when the process starts. Restart the JVM after changing settings. Ensure the OTLP endpoint targets an active receiver and the Java Agent is compatible with the application version.

In the head sampling branch, the Collector receives only traces selected by the SDK. If a request errors out yet its Trace ID was not picked by the head sampler, the Collector has no data to retain that trace.

## 6. Why 10% Head Sampling Fails the Goal of Keeping All Errors

Suppose 1,000 requests include 20 failing requests and the SDK head-samples only 10%:

- Roughly 100 traces reach the Collector.
- Some of those 20 error traces may never be recorded or exported.
- The tail sampler can evaluate only traces that arrive.
- Error traces dropped by the SDK cannot be recovered by the Collector.

This is a key limitation of pipelines combining head and tail sampling. If the objective is retaining every error trace within a defined scope, do not place a head sampler that drops most traces upstream of the Collector.

## 7. Configuring the SDK for Collector Tail Sampling

In the tail sampling branch of this lab, configure the Java Agent to record all spans:

~~~powershell
$env:OTEL_SERVICE_NAME = "checkout-service"
$env:OTEL_RESOURCE_ATTRIBUTES = "deployment.environment.name=lab"
$env:OTEL_EXPORTER_OTLP_PROTOCOL = "grpc"
$env:OTEL_EXPORTER_OTLP_ENDPOINT = "http://localhost:4317"
$env:OTEL_TRACES_SAMPLER = "always_on"

java -javaagent:"C:\otel\opentelemetry-javaagent.jar" -jar .\target\checkout-service.jar
~~~

Use `always_on` in the lab to ensure the Collector receives candidate traces. In production, evaluate throughput, network cost, CPU, SDK/Collector memory, and storage policies before enabling full recording.

If downstream services receive an unsampled parent context, a `ParentBased` sampler may continue dropping child spans. For full cross-service tail sampling, align recording settings across all participating services rather than configuring a single service in isolation.

## 8. Configuring Collector Tail Sampling

Example single-instance Collector Contrib config for the lab:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024

  tail_sampling:
    decision_wait: 10s
    num_traces: 10000
    expected_new_traces_per_sec: 100
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]

      - name: keep-slow-traces
        type: latency
        latency:
          threshold_ms: 1000

      - name: sample-normal-traces
        type: probabilistic
        probabilistic:
          sampling_percentage: 10

  batch:
    timeout: 5s

exporters:
  debug:
    verbosity: detailed

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [debug]
~~~

This configuration uses the `debug` exporter to inspect retained traces in the lab. Replace it with an OTLP backend exporter once policies are verified. The `tail_sampling` processor belongs to the Collector Contrib/K8s distributions and currently carries beta stability for traces; verify your running binary includes this component and check the exact version's schema before deploying.

## 9. Understanding How Policies Combine

In this example, three policies are declared:

- `keep-errors`: retains traces containing a span with `ERROR` status.
- `keep-slow-traces`: retains traces with duration of 1,000 ms or higher.
- `sample-normal-traces`: probabilistically retains 10% of remaining traces.

Top-level policies are evaluated with OR logic: as soon as one policy returns a sample decision, the trace is retained. Therefore, the 10% probabilistic policy does not reduce the retention rate of traces already matching the error or latency policies.

If AND logic is needed—such as keeping only traces that both errored and belong to a specific service—use an `and` policy with appropriate sub-policies. Do not assume the top-level policy list uses AND logic by default.

## 10. Semantics of status_code and latency Policies

The `status_code` policy inspects span statuses within the trace. To retain error traces, instrumentation must set `ERROR` status on the relevant span. HTTP server instrumentation may assign status automatically depending on semantics and version; in this lab, we set the status explicitly so outcomes are easy to verify.

The `latency` policy computes trace duration from the earliest start time to the latest end time among the spans received by the Collector. It does not measure just a single isolated span.

This means a trace can cross the threshold due to an async span finishing late. Conversely, if the final span is lost or arrives after the decision, the duration observed by the Collector may be shorter than actual duration.

## 11. Preparing Spring Boot Endpoints for the Lab

Example controller using HTTP server spans created by the Java Agent. Three endpoints generate three trace groups:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.Map;

@RestController
@RequestMapping("/lab")
public class SamplingLabController {

    @GetMapping("/ok")
    public Map<String, String> ok() {
        Span.current().setAttribute("lab.case", "normal");
        return Map.of("result", "ok");
    }

    @GetMapping("/slow")
    public Map<String, String> slow() throws InterruptedException {
        Span.current().setAttribute("lab.case", "slow");
        Thread.sleep(1200);
        return Map.of("result", "slow");
    }

    @GetMapping("/error")
    public ResponseEntity<Map<String, String>> error() {
        Span.current().setAttribute("lab.case", "error");
        Span.current().setStatus(StatusCode.ERROR);
        return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
            .body(Map.of("result", "error"));
    }
}
~~~

These endpoints are strictly for the lab. `Thread.sleep` is used only to introduce controlled delay in a test environment; never use it to simulate latency in production. When using the Java Agent, confirm Spring MVC server instrumentation is active so requests create server spans.

If using a Spring Boot starter or manual SDK, ensure HTTP instrumentation and the OTLP exporter are configured equivalently.

## 12. Starting the Collector and Application

Deployment order:

1. Select a Collector Contrib/K8s distribution containing the OTLP receiver, `memory_limiter`, `tail_sampling`, `batch`, and `debug` exporter.
2. Save the Collector configuration to the lab file.
3. Run the validation command for your binary and version, for example:

~~~powershell
otelcol-contrib validate --config=.\collector.yaml
~~~

4. Start the Collector.
5. Configure the Java Agent with `always_on` and the OTLP endpoint.
6. Start the Spring Boot application.
7. Confirm the receiver is listening on port 4317 or 4318.
8. Send test requests and inspect the `debug` exporter output.

Do not proceed to policy testing if the Collector fails to start or the Java Agent cannot send spans.

## 13. Sending Requests for Error and Slow Traces

Send sequentially:

~~~powershell
Invoke-WebRequest -UseBasicParsing http://localhost:8080/lab/ok

1..10 | ForEach-Object {
    Invoke-WebRequest -UseBasicParsing http://localhost:8080/lab/slow |
        Out-Null
}

1..10 | ForEach-Object {
    try {
        Invoke-WebRequest -UseBasicParsing http://localhost:8080/lab/error |
            Out-Null
    } catch {
        # HTTP 500 is the expected outcome in this lab.
    }
}
~~~

Expected results:

- `/lab/ok` returns HTTP 200 and generates a normal trace.
- `/lab/slow` takes at least ~1,200 ms and generates a trace exceeding the 1,000 ms threshold.
- `/lab/error` returns HTTP 500 and the span has `ERROR` status.

The tail sampler waits `decision_wait` before deciding. With the lab setting of 10 seconds, wait longer than that interval before concluding a trace was dropped.

## 14. Generating Enough Samples for the Probabilistic Policy

A single normal trace may be kept or dropped by a 10% policy. That alone neither proves nor disproves the policy. You need a sufficiently large sample to evaluate the ratio.

Example generating 500 normal requests via PowerShell:

~~~powershell
1..500 | ForEach-Object {
    Invoke-WebRequest -UseBasicParsing http://localhost:8080/lab/ok |
        Out-Null
}
~~~

The single `/lab/ok` request from the previous step is just a smoke test; exclude it from the 500-request set used to measure the ratio. Wait for the Collector to finish all sampling decisions. Count distinct Trace IDs retained for the normal group; do not count spans because a single trace can contain multiple spans.

With 500 independent traces and a 10% rate, the average expectation is around 50 retained traces. Actual counts fluctuate around that mean due to probabilistic sampling; do not expect an exact 50.

## 15. Verification Results Table

Record actual observations in the table:

| Group | Traces Sent | Traces Retained | Expectation |
| --- | ---: | ---: | --- |
| Error | 10 | 10 | Retain all if Collector receives complete traces and span has `ERROR` status |
| Slow | 10 | 10 | Retain all if observed duration exceeds 1,000 ms |
| Normal | 500 | Roughly 50 | Roughly 10%, with variance |
| Total | 520 | Varies with normal results | Do not sum span counts in place of trace counts |

Error and Slow counts represent the lab's target workloads. If fewer are kept, first verify SDK span export, span status/duration, and `decision_wait`. Do not hastily tweak probabilistic percentages to mask instrumentation bugs.

## 16. Verifying Retained Data by Trace ID

In the `debug` exporter output, find exported spans and group them by Trace ID:

- Every span in a retained trace must share the same Trace ID.
- Error traces must contain a span with `ERROR` status.
- Slow traces must have an observed duration above the threshold.
- Normal traces appear only according to the policy rate.
- No trace should be declared dropped before `decision_wait` expires.

If using a tracing backend, query by `service.name` and the lab time range. Open individual traces and verify the span tree, status, duration, and attributes. Save the Trace ID of at least one error trace, one slow trace, and one retained normal trace as evidence.

## 17. Distinguishing Trace Count, Span Count, and Request Count

A single request can generate multiple spans: server spans, client spans, database spans, and internal spans. Thus:

- Request count is the number of business requests.
- Trace count is the number of distinct Trace IDs.
- Span count is the total number of recorded operations across traces.

Do not divide exporter-sent spans by receiver-accepted spans to infer trace retention rate when traces contain varying numbers of spans. Group by Trace ID or use backend tools with dedicated trace statistics.

Business metrics such as request counters must still be collected independently. Trace sampling does not replace complete metrics for request rates or SLOs.

## 18. Verifying Head Sampling Independently

After completing the tail sampling branch, change the Java Agent configuration to:

~~~powershell
$env:OTEL_TRACES_SAMPLER = "parentbased_traceidratio"
$env:OTEL_TRACES_SAMPLER_ARG = "0.10"
~~~

Restart the JVM and generate a new set of requests. Observe:

- Root traces are sampled proportionally based on Trace ID.
- Child spans follow the parent's decision when using `ParentBased`.
- Unselected traces are not exported to the Collector.
- Tail sampling policies cannot recover traces already dropped by the SDK.

Compare the number of distinct Trace IDs received by the Collector across both runs. The `always_on` branch sends all candidate traces; the ratio branch sends only those picked by the head sampler.

## 19. Controlling decision_wait and Late Spans

`decision_wait` is how long the Collector waits before evaluating a trace against the sampling policies. If too short:

- Final spans may arrive after the decision has already been made.
- The latency policy may evaluate a trace before all spans arrive.
- Traces may be retained with missing spans or dropped because the error was not yet seen.
- Late spans may fail to join an already-decided trace.

If too long:

- More traces stay buffered simultaneously.
- Collector memory consumption grows.
- Time until telemetry appears in the backend increases.
- Queuing and shutdown become more complex.

Choose `decision_wait` based on trace duration distribution, network latency, batch/export delays, and async task completion times. Measure p95/p99 trace completion times rather than picking an arbitrary number.

## 20. Estimating num_traces and Memory

The tail sampler holds traces in memory while waiting for decisions. An initial estimate:

~~~text
active traces ≈ new traces per second × decision_wait seconds
~~~

For example, 100 traces/sec with a 10-second `decision_wait` keeps roughly 1,000 pending traces under steady load. Add headroom for bursts, long traces, late spans, and trace size.

`num_traces` limits how many traces the processor holds in memory. When exceeded, overflow behavior can evict older traces or cause backpressure depending on configuration/version. Monitor memory and internal tail-sampler metrics; do not raise `num_traces` without sizing the heap.

`expected_new_traces_per_sec` helps the processor size internal data structures for expected traffic. It does not replace `num_traces` and is not a rate limiter.

## 21. Scaling Tail Sampling Across Multiple Collectors

Tail sampling is stateful. All spans sharing a Trace ID must reach the same Collector instance so a complete decision can be made.

If multiple tail-sampling Collectors sit behind a round-robin load balancer, spans of a single trace can split across instances. Each instance sees only a partial trace and may make inconsistent decisions.

Common architecture:

~~~mermaid
flowchart TD
    A[Java services] --> B[Stateless OTLP ingress]
    B --> C[Load balancing by Trace ID]
    C --> D[Tail sampler 1]
    C --> E[Tail sampler 2]
    D --> F[Trace backend]
    E --> F
~~~

Use Trace-ID-based routing, such as the `load_balancing` exporter in Collector Contrib, to keep spans of the same trace on the same downstream instance. The current component name is `load_balancing`; the older `loadbalancing` alias is deprecated. Verify behavior during membership changes and Collector restarts.

Illustrative ingress-tier exporter skeleton:

~~~yaml
exporters:
  load_balancing/tail:
    routing_key: traceID
    protocol:
      otlp:
        timeout: 1s
        tls:
          insecure: true
    resolver:
      static:
        hostnames:
          - tail-collector-1:4317
          - tail-collector-2:4317

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [load_balancing/tail]
~~~

This configuration illustrates a lab network; production needs proper TLS/auth, a resolver reflecting real membership, and consistent routing per Trace ID. Both target tail Collectors run an OTLP receiver with the `tail_sampling` processor.

## 22. Metrics and Logs Do Not Automatically Follow Trace Sampling

The `tail_sampling` processor operates on the `traces` pipeline. It does not automatically sample metrics or logs by the same policy.

- The Metrics SDK still records and exports metrics per its own configuration.
- Logs can still be exported even when the associated trace is dropped.
- A log record carrying a Trace ID does not guarantee that trace was retained.
- Metrics generated directly from instruments do not shrink with trace sampling.
- Metrics derived from traces after sampling reflect only the retained subset of traces.

Do not use sampled traces to compute exact request totals. Use the `metrics` pipeline for counters and SLOs; use traces to investigate representative requests or policy-prioritized requests.

## 23. Checking Whether Sampling Policies Match Actual Data

Policies rely on span data emitted by instrumentation:

| Policy | Condition to Check |
| --- | --- |
| `status_code` | Does the span have `StatusCode.ERROR`? |
| `latency` | Are span start/end times complete and has the trace finished? |
| `string_attribute` | Do key/value match exact name, type, and scope? |
| `numeric_attribute` | Is the value numeric and within range? |
| `probabilistic` | Are full Trace IDs received and is the policy applied? |
| `span_count` | Does the trace have enough spans to meet the threshold? |

Before deploying a new policy, inspect several unsampled traces to confirm actual attributes, status, Resource, and span names. A policy referencing a misspelled key can pass config validation while matching zero traces.

## 24. Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Error traces missing | SDK head sampler dropped the trace | Use `always_on` in tail sampling branch and check exporter |
| Error trace lacks ERROR status | Instrumentation did not set status | Check HTTP instrumentation or set status explicitly in lab |
| Slow trace not retained | Duration under threshold or final span arrived late | Check timestamps and increase `decision_wait` appropriately |
| Normal traces never appear | Probabilistic policy dropped small sample | Generate a larger batch and check statistical ratio |
| Trace has missing spans | Decision made too early or spans split across Collectors | Check `decision_wait` and Trace ID routing |
| Collector memory grows | High `num_traces`/`decision_wait` or traffic burst | Resize, monitor active traces, and set limits |
| Traces dropped before sampling | Tail sampler overflow or oversized trace | Inspect processor metrics, capacity, and max trace size |
| Retention rate higher than expected | OR policies keep multiple groups or traces match several policies | Review each policy and use `and`/`drop` where needed |
| No output from debug exporter | Pipeline omits exporter or receiver receives nothing | Check `service.pipelines` and OTLP endpoint |
| One service starts a new trace | Inconsistent propagation or samplers | Check `traceparent` and samplers across all services |
| Multi-replica gives inconsistent results | Round-robin splits spans of one trace | Route by Trace ID to the same tail sampler |

## 25. Extension Exercises

After completing the main scenario, try these changes:

1. Change the latency threshold from 1,000 ms to 500 ms and compare retained trace counts.
2. Add a `string_attribute` policy to retain traces with attribute `lab.priority=critical`.
3. Use an `and` policy to keep traces that both belong to `checkout-service` and have `ERROR` status.
4. Disable the `probabilistic` policy and measure the reduction in normal traces.
5. Set `decision_wait` too short and send a request with a slow async span.
6. Reduce `num_traces` below active trace count and observe overflow behavior.
7. Run two tail-sampling Collectors behind a round-robin load balancer to see split traces.
8. Switch to Trace-ID routing and compare trace completeness.
9. Run 10% head sampling while keeping the error tail policy; document errors lost upstream of the Collector.
10. Put sampling configurations under version control and write tests validating policies.

For each change, record the config, traces sent, traces kept, traces with missing spans, and explanation. Do not simply log "ran it"; explain why results changed.

## 26. Completion Criteria

The lab is complete when supported by evidence:

- [ ] Java Agent sends traces to Collector via OTLP.
- [ ] Tail sampler receives candidate traces from the application.
- [ ] Error traces are retained after sampling decisions finish.
- [ ] Slow traces exceeding the threshold are retained.
- [ ] Normal trace batch retains approximately the probabilistic policy percentage.
- [ ] Counts are grouped by distinct Trace ID, not span count.
- [ ] Evidence confirms a retained trace contains all expected spans.
- [ ] Head sampling and tail sampling were run and compared separately.
- [ ] Understood the limitation that traces dropped by a head sampler cannot be recovered.
- [ ] Collector has adequate capacity and proper routing if running multiple replicas.
- [ ] Request metrics still reflect traffic independently of trace sampling.

## 27. Production Deployment Checklist

- [ ] Defined objectives: reduce volume, retain errors, retain high latency, or prioritize services/tenants.
- [ ] Selected head sampling, tail sampling, or a hybrid while accounting for data dropped at each tier.
- [ ] If using tail sampling for errors, ensured SDK does not drop candidate traces upstream.
- [ ] Aligned samplers and propagation across services.
- [ ] Verified attributes/statuses needed by policies are actually emitted.
- [ ] Tuned `decision_wait` to real trace durations and delays.
- [ ] Sized `num_traces` for throughput, wait windows, and bursts.
- [ ] Monitored overflow, dropped-too-early, and sampling decision latency if emitted by the version.
- [ ] Routed all spans sharing a Trace ID to the same tail sampler instance.
- [ ] Configured memory limiter and monitored heap.
- [ ] Checked shutdown/restart impact on in-flight pending traces.
- [ ] Avoided using sampled traces as exact request totals.
- [ ] Tested policies with representative data before rollout.
- [ ] Version-controlled Collector Contrib version and policy configurations.

A sampling policy is valuable only when you can prove the right data is retained. Head sampling lowers costs early but cannot select based on errors or latencies occurring after span creation. Tail sampling decides based on trace contents, but requires stateful Collectors, wait windows, memory, and Trace ID routing. In this Java/Spring Boot scenario, send sufficient candidate traces to the Collector, retain all error and slow traces per policy, probabilistically sample normal traffic, and verify via Trace IDs and span trees rather than raw span counts.

## References

- [OpenTelemetry Java SDK configuration](https://opentelemetry.io/docs/languages/java/configuration/)
- [OpenTelemetry SDK environment variables — sampler configuration](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/)
- [OpenTelemetry Collector Contrib — Tail Sampling Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/tailsamplingprocessor)
- [OpenTelemetry Collector — Scaling with the tail sampling processor](https://opentelemetry.io/docs/collector/scaling/#tail-sampling-processor)
- [OpenTelemetry Collector — Gateway deployment and load-balancing exporter](https://opentelemetry.io/docs/collector/deploy/gateway/)
- [OpenTelemetry Collector Contrib — Load Balancing Exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/loadbalancingexporter)
- [OpenTelemetry sampling concepts](https://opentelemetry.io/docs/concepts/sampling/)

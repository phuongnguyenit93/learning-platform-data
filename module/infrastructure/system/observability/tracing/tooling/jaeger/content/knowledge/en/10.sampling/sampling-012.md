# Coordinating Head Sampling with Tail Sampling and Analytical Biases

Head sampling and tail sampling make decisions at two different points in a trace's lifecycle. Head sampling decides whether to keep or drop a trace right when the root span is created, before knowing the full processing outcome. Tail sampling waits in the Collector to receive a trace's spans before deciding based on observed information, such as whether the trace had errors, took a long time, or belongs to a monitored group.

Combining both sampling approaches can balance ingest costs with the need to keep important traces. However, a head sampling decision dropping a trace in the application prevents the tail sampler from ever seeing that trace. Tail sampling policies also create a trace dataset with a different distribution from real traffic: error or slow traces may be kept at much higher probabilities than normal traces. Using the sampled trace set directly to calculate error rates, latency percentiles, or service usage yields biased results.

In Jaeger v2, traces arrive via OTLP and flow through the traces pipeline before writing to storage. Head sampling typically lives in the OpenTelemetry SDK or Java agent inside the application; tail sampling typically resides at an OpenTelemetry Collector gateway before Jaeger, or inside the Jaeger v2 pipeline if your distribution includes the component. This lesson explains how to coordinate both stages, calculate trace keep probabilities, route by TraceId, and assess analytical biases.

## 1. Two Sampling Decision Points

### 1.1. Head Sampling

The head sampler decides when a trace's root span is created. At that moment, the system does not yet know whether the request will succeed or fail, make a slow database call, or what the total duration of the entire trace will be.

Head sampling typically uses a TraceId-based ratio. For instance, configuring a 10% rate means the SDK keeps a fraction of traces using a deterministic sampling rule; when using a parent-based sampler, child spans follow the parent's decision so the trace is not split into segments with conflicting sampling flags.

Advantages:

- Reduces spans created and exported from applications.
- Reduces bandwidth to the Collector or Jaeger.
- Reduces downstream processing and storage costs.
- Simple, requiring little centralized memory to hold in-flight traces.

Limitations:

- Cannot prioritize traces for errors or high latency if those signals appear only after the request finishes.
- Traces dropped at the SDK never reach the Collector, so the tail sampler cannot recover them.
- Low head sampling rates reduce granular visibility and can miss rare incidents; high rates retain more traces but increase ingest and storage costs.

### 1.2. Tail Sampling

The tail sampler defers the decision until it has received part or most of a trace's spans. It can keep traces using criteria emerging at the end of execution:

- Contains a span with status ERROR.
- Total trace duration exceeds a threshold.
- Contains specific business or service attributes.
- Matches an operation type under investigation.
- Randomly selected as a baseline sample to retain a share of normal traces.

For example, you can keep 100% of error traces, keep traces slower than one second, and randomly keep 5% of remaining traces. This concentrates storage on cases with high diagnostic value.

Tail sampling must hold state for traces awaiting decisions. It uses memory, waits for a time window, and needs spans of the same trace to arrive at the same sampler instance. If spans arrive late after a decision has already been made, data may not be processed as desired.

### 1.3. Comparison

| Criterion | Head Sampling | Tail Sampling |
|---|---|---|
| Decision timing | When root span is created | After Collector receives spans |
| Available information | TraceId, parent decision, attributes available at start | Errors, latency, span attributes, and received spans |
| Can prioritize error traces? | No if errors appear only later | Yes, if error spans arrive before decision time |
| Reduces traffic from application? | Yes | No; traces are already sent to Collector |
| Centralized memory requirement | Low | Must store state of traces awaiting decisions |
| Sensitive to late spans? | Does not wait for full trace | Yes |
| TraceId routing requirement | Parent-based decision must be consistent across services | All spans of a trace must reach the same tail sampler |
| Typical goal | Early cost reduction | Selecting traces by actual outcome |

~~~mermaid
flowchart LR
    A["Request starts"] --> B["SDK creates root span"]
    B --> C{"Head sampler"}
    C -->|"Drop"| X["Do not export trace"]
    C -->|"Keep"| D["SDK exports OTLP"]
    D --> E["Collector receives spans"]
    E --> F["Group spans by TraceId"]
    F --> G{"Tail sampler"}
    G -->|"Keep"| H["Jaeger storage pipeline"]
    G -->|"Drop"| Y["Discard trace"]
    H --> I["Jaeger UI / Query"]
~~~

Key takeaway: tail sampling only selects from the set of traces that actually reached the Collector. If the head sampler drops a trace, tail sampling policies never see that trace's errors or latency.

## 2. Keeping Sampling Decisions Consistent Across Services

In multi-service systems, the root span usually starts at the edge or the first service receiving the request. Downstream services receive `traceparent` and continue the trace context.

If each service samples independently, a trace can break into pieces: service A keeps its span while service B drops its span, or vice versa. Use a parent-based sampler so child spans adhere to the parent's decision. Example with a 20% ratio for root traces:

~~~bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.20
~~~

With this setting, root spans use a 20% TraceId ratio; spans with a sampled or non-sampled parent obey the corresponding decision. Configure SDKs and agents uniformly along the flow. W3C Trace Context propagates the sampling flag in `traceparent`; services must continue honoring that decision properly.

Parent-based head sampling preserves consistency, yet also means a trace dropped at the root will not appear in downstream services. You cannot configure a downstream service to unilaterally retain a full error trace if upstream sent an unsampled context and the downstream SDK obeys the parent decision.

### 2.1. Two Coordination Strategies

**Strategy A — Send Everything to the Tail Sampler**

Configure SDKs to keep traces at the head, then let the Collector decide over the full trace. In environments with appropriate policies, you can use:

~~~bash
OTEL_TRACES_SAMPLER=parentbased_always_on
~~~

With this setup, root traces are kept at the SDK and child spans continue the parent's decision. The Collector receives candidate traces and applies tail sampling policies. This offers better coverage for error or slow traces because spans are not dropped prior to reaching the Collector. In trade-off, applications export higher volume, Collectors ingest and hold more pending traces, and the ingest network carries traffic close to raw volume.

**Strategy B — Head Prefilter Followed by Tail Sampling**

Use a head sampling ratio to trim traffic before the Collector, then let the tail sampler select from what remains. For instance, 20% of root traces are kept at the head, the tail sampler keeps all errors within that subset plus a 5% baseline sample of traces not matching error/latency conditions.

This saves more money, yet cannot guarantee catching all system-wide errors. An error trace already dropped by the head sampler will never be evaluated by the tail sampler.

| Goal | Suitable Strategy |
|---|---|
| Prioritize detecting all errors within ingest capacity | Send full traces to the tail sampler |
| Reduce network and Collector costs | Head prefilter followed by tail sampling |
| Keep a baseline sample for analyzing normal behavior | Add a probabilistic policy at the tail sampler |
| Rare incidents needing full visibility | Avoid low head sampling before the tail decision |
| Very high traffic, constrained budget | Quantify head rate, tail rate, and acceptable bias |

No single sampling configuration simultaneously retains all error traces, drastically cuts SDK traffic, and requires zero extra resources. You must weigh detection capability, trace completeness, and cost.

## 3. Configuring Tail Sampling in the OpenTelemetry Collector

The tail sampling processor is typically provided by OpenTelemetry Collector Contrib or a distribution packaging this processor. Check whether the component exists in your running image. Jaeger v2 builds on the OpenTelemetry Collector and configures receivers, processors, and exporters in pipelines; if the Jaeger binary lacks the desired tail sampling processor, deploy a separate Collector Contrib tier in front of Jaeger.

Example Collector pipeline receiving OTLP, keeping error traces, keeping slow traces, and adding a 5% baseline sample:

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
    limit_mib: 2048
    spike_limit_mib: 512

  tail_sampling:
    decision_wait: 15s
    num_traces: 50000
    expected_new_traces_per_sec: 1000
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]

      - name: keep-slow
        type: latency
        latency:
          threshold_ms: 1000

      - name: baseline-sample
        type: probabilistic
        probabilistic:
          sampling_percentage: 5

  batch:
    timeout: 1s
    send_batch_size: 1024

exporters:
  otlp/jaeger:
    endpoint: jaeger.observability.svc.cluster.local:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [otlp/jaeger]
~~~

Policies in the example are evaluated to keep a trace if at least one policy matches. Thus, traces with status ERROR are kept; traces with latency exceeding 1,000 ms are also kept; traces matching neither condition can still be randomly kept under the 5% baseline sample.

This configuration is a starting example, not default production resource sizing. Component names and configuration fields must match the running Collector Contrib version. If the pipeline sits inside Jaeger v2, verify your Jaeger distribution contains the `tail_sampling` component and supports the corresponding policies.

### 3.1. Meaning of Core Parameters

| Parameter | Meaning | Considerations |
|---|---|---|
| **decision_wait** | Time to wait before deciding on a trace | Long enough to receive spans from slow or async services |
| **num_traces** | Number of traces the processor can hold awaiting decision | Must cover peak concurrent pending traces |
| **expected_new_traces_per_sec** | Estimated new traces per second for allocating data structures | Use actual ingest metrics with headroom |
| **status_code policy** | Selects traces with matching span status | Effective only if error spans were exported |
| **latency policy** | Selects traces exceeding duration threshold | Needs enough spans to calculate trace duration |
| **probabilistic policy** | Samples a percentage of traces | Acts as baseline; document the ratio clearly |

Too short a `decision_wait` can make the tail sampler decide before critical spans arrive. Too long increases pending traces and memory consumption. `num_traces` is not how many traces sit in Jaeger storage; it is the capacity of traces awaiting decisions inside the processor.

A rough estimate of pending traces can start with:

\[
N_{\text{pending}} \approx \lambda_{\text{traces}} \times T_{\text{decision}}
\]

Where \(\lambda_{\text{traces}}\) is new traces per second and \(T_{\text{decision}}\) is the wait duration in seconds. For instance, 800 traces/sec with a 15-second `decision_wait` can generate about 12,000 pending traces under steady load. Add margin for bursts, late traces, span sizes, and processor overhead; do not set `num_traces` equal to the raw estimate.

### 3.2. Processor Ordering

Place the memory limiter before tail sampling to safeguard Collector memory. Tail sampling needs to hold pending trace data; batching is typically placed after tail sampling to group kept traces before export.

Illustrative pipeline:

1. OTLP receiver ingests spans.
2. Memory limiter protects the process against memory pressure.
3. Tail sampler groups spans by TraceId and decides keep/drop.
4. Batch processor groups kept data.
5. OTLP exporter sends data to Jaeger.
6. Jaeger continues processing and writes to storage.

Batching before tail sampling can shift when spans reach the processor and raise decision latency; verify ordering and behavior against your actual Collector configuration.

## 4. Routing All Spans of a Trace to the Same Tail Sampler

Tail sampling is only accurate when the processor has sufficient spans of the trace under evaluation. If a trace includes spans from multiple services sent to different Collector replicas, each replica only sees part of the trace. One replica might miss the error span; another might miss the root span or full duration.

A standard Kubernetes Service balances connections across pods without guaranteeing all spans with the same TraceId reach the same tail sampling instance. A TraceId-consistent routing tier is required.

~~~mermaid
flowchart LR
    A["SDK service A"] --> AG["Agent / upstream Collector"]
    B["SDK service B"] --> AG
    C["SDK service C"] --> AG
    AG --> LB["TraceId-aware routing"]
    LB --> T1["Tail sampler 1"]
    LB --> T2["Tail sampler 2"]
    T1 --> J["Jaeger v2"]
    T2 --> J
~~~

Options:

- Use a load-balancing exporter or gateway with routing key `TraceId` to send spans of the same trace to the same Collector.
- Use an agent or upstream Collector tier close to applications, then forward via consistent hashing.
- Avoid letting applications send directly to randomly load-balanced tail-sampling replicas without TraceId affinity guarantees.

In multi-replica setups, test routing during scale-up/down, pod restarts, and endpoint changes. Hash ring shifts can send spans of an in-flight trace to another instance. Choose `decision_wait` and routing mechanisms aligned with trace lifetimes, and monitor incomplete or prematurely decided trace counts.

## 5. Trace Keep Probability When Combining Two Tiers

When head sampling and tail sampling apply sequentially, the final probability that a trace is kept equals the head sampling probability multiplied by the conditional tail sampling probability over the set that passed head sampling.

\[
P(\text{final keep}) = P(\text{pass head}) \times P(\text{pass tail}\mid\text{pass head})
\]

Example:

- Head sampling keeps 20% of root traces.
- Among traces reaching the Collector, the tail sampler keeps 100% of error traces.
- Non-error, non-slow traces are kept at a 5% baseline.

For normal traces, the final keep probability is:

\[
0.20 \times 0.05 = 0.01 = 1\%
\]

For error traces, if the tail policy keeps 100% of error traces reaching the Collector:

\[
0.20 \times 1.00 = 0.20 = 20\%
\]

Thus, even though the tail sampler keeps every error trace it sees, the whole system still only expects to keep 20% of error traces because 80% were already dropped earlier by the head sampler.

If keeping 100% of error traces is required, potentially failing traces must reach the tail sampler. A head sampler cannot foresee whether a request will fail downstream. You can send all traces to the Collector, or partition head policies by workloads with known risk, though partitioning still cannot guarantee catching rare errors outside selected groups.

### 5.1. Calculating Ratios Across Multiple Policies

Suppose the tail sampler has two groups:

- Group A: error or slow traces, kept if matching the policy.
- Group B: remaining traces, randomly selected at 5%.

If the head rate is 20%, Group A's tail rate is 100%, and Group B's is 5%, then:

| Trace Type | Head Rate | Conditional Tail Rate | Final Keep Probability |
|---|---:|---:|---:|
| Error or slow | 20% | 100% | 20% |
| Normal | 20% | 5% | 1% |

These are expected probabilities assuming head sampling is independent of outcome and policies operate as assumed. If head sampling is stratified by service, tenant, route, or time, compute probabilities separately per group. If multiple tail policies overlap, final keep probability cannot be computed by summing individual policy ratios; you must evaluate the union of conditions and intersection probabilities.

## 6. Analytical Biases Introduced by Sampling

Sampling cuts stored trace volume, yet also alters the distribution of traces operators observe. Distinguish two goals:

1. **Incident root cause analysis:** you can intentionally prioritize errors, slow traces, and critical service groups.
2. **System-wide behavior estimation:** requires samples with known selection probabilities suited to statistical analysis.

A trace dataset selected for diagnostics is not necessarily representative of overall traffic.

### 6.1. Survivorship Bias

If the tail sampler keeps 100% of error traces and only 5% of normal traces, the Jaeger UI will show a higher error ratio than the real error rate. Analysts can easily conclude the system fails constantly because successful traces appear less frequently.

Suppose a system handles 100,000 requests:

- 1,000 failing requests.
- 99,000 successful requests.
- Tail sampler keeps all 1,000 error traces and 5% of successful traces.

Jaeger will hold roughly 1,000 error traces and 4,950 successful traces. Within the stored dataset, the error trace proportion is approximately:

\[
\frac{1000}{1000+4950} \approx 16.8\%
\]

In original traffic, the error rate was only 1%. Sampled traces serve error investigation, so 16.8% is not the production error rate.

### 6.2. Latency Bias

If tail policies prioritize slow traces, duration distributions in Jaeger shift toward high latency. P95 or p99 computed from kept traces will not reflect percentiles across all requests.

For example, keeping all traces over one second and only 1% of faster traces fills stored traces mostly with slow requests. This helps examine anomalous requests in detail, yet must not be used directly to report system-wide p95.

Use latency metrics collected via proper methods to calculate percentiles across all traffic. Traces explain why a specific request was slow, whereas metrics are suited to aggregating latency distributions at scale.

### 6.3. Head Sampling and Random Sample Variance

TraceId-based head sampling at a fixed ratio can yield a near-random sample if hashing and policies are outcome-independent. When analyzing counts, know the sampling probability. If keeping 10% of traces, a rough estimate of original trace volume multiplies observed counts by 10, provided sampling is uniform and no other filtering policy applies.

Do not apply this multiplier to traces tail-sampled by error/latency if keep probabilities differ across groups. An error trace may be kept at 100% of what passes the head sampler, while normal traces sit at 5%. Using one blanket multiplier skews estimates.

### 6.4. Service and Tenant Skew

If services use different sampling rates, comparing trace counts between them misleads analysts. Service A might keep 100% of traces while Service B keeps only 1%. Seeing more traces for A in Jaeger does not mean A receives more requests.

Similarly, a policy keeping all traces for priority tenants while sampling other tenants lightly produces an unrepresentative tenant distribution. Document policies, ratios, and scopes so readers understand the dataset.

### 6.5. Incomplete Trace Bias

Tail sampling can only inspect spans that reach the processor before decision time. If a service exports slowly, a message consumer takes a long time, or a span arrives after `decision_wait`, the sampler may evaluate an incomplete trace.

Consequences can include:

- Missing the error span so the trace fails to match the error policy.
- Insufficient spans to determine full-trace latency.
- Traces appearing to terminate early or missing services.
- Decisions to keep or drop made on partial data.

Choose `decision_wait` from the distribution of trace completion times and export delays, not merely typical HTTP handling times. For long-running asynchronous workflows, assess whether tail sampling fits or whether another sampling policy is needed.

### 6.6. Rare-Event Bias

Low-ratio random head sampling can miss rare errors. If an error hits one request in millions, a 1% sample has a high chance of missing it entirely. Tail sampling only helps if the error trace reaches the Collector.

For high-severity rare events, combine metrics/alerting, controlled logging, and suitable sampling policies. Never treat trace sampling as the sole incident-detection mechanism.

## 7. Reading Sampled Traces Responsibly

When opening the Jaeger UI, view each trace as an observation selected under a policy. Before drawing conclusions, verify:

- Which service, environment, and version did the trace come from?
- What ratio is the SDK head sampler using?
- Does the tail sampler have error, latency, attribute, or baseline policies?
- Do policies vary across services, tenants, or routes?
- Does the trace contain spans from all involved services?
- Which policy kept the trace, if the system records decision metadata?
- Is there a sampling rate or keep probability required when estimating counts?

If the backend or pipeline does not record sampling reasons, record sampling config versions in deployment metadata, config logs, or runbooks. Never assign a single fixed sampling probability to every span when actual policies have varying probabilities.

A trace kept due to an error holds high diagnostic value, yet does not represent an average request. A trace randomly chosen from a baseline fits normal-flow analysis better, provided the sampling probability is known and has not silently shifted across groups.

## 8. Metrics and Traces Serve Different Roles

Trace sampling answers "which individual requests should be stored in detail?". Metrics answer "how is the system performing overall or across aggregates?". The two signals complement each other.

| Operational Question | Appropriate Source |
|---|---|
| System-wide request error rate | Metrics counters or RED metrics |
| P50/P95/P99 latency across all traffic | Histogram metrics |
| Why a specific request was slow | Kept trace |
| Which service in a trace caused an error | Trace and span status |
| How many traces the tail sampler kept/dropped | Collector internal metrics |
| Which traces are missing spans | Trace inspection combined with stage metrics/logs |

Do not compute error rates or percentiles from traces prioritized for errors/slowness without probability weighting. If statistical trace analysis is required, maintain a baseline sample with an explicit sampling probability and separate it from error-prioritized traces.

## 9. Operating Tail Sampling on Kubernetes

Tail sampling requires in-memory trace state. When running multi-replica Collector gateways, spans sharing a TraceId must route to the same replica. Simply scaling replicas behind a standard Kubernetes Service does not guarantee this.

Common pattern:

1. SDKs or agent Collectors send spans to the routing tier.
2. Load balancing exporter routes by TraceId.
3. Tail sampling gateways hold trace spans during the decision window.
4. Gateways send kept traces to Jaeger v2 via OTLP.
5. Jaeger writes traces to the backend and serves queries.

Metrics to monitor:

- New traces per second and traces awaiting decisions.
- Actual Collector memory and memory limiter refusal counts.
- Kept and dropped traces per policy.
- Late-arriving spans or incomplete traces if the processor exposes corresponding metrics.
- Exporter failures, sending queue size/capacity, and retries.
- Replica counts, load distribution, and routing changes during rollouts.

During Collector gateway rolling updates, pending traces in RAM can be lost if pods stop before decisions and exports complete. Readiness, termination grace periods, and draining procedures must account for the decision window and queues. If higher durability is required, evaluate appropriate buffering/persistent queue mechanisms, keeping in mind that tail sampling state and persistent exporter queues are two distinct forms of state: a persistent queue does not automatically restore in-progress traces awaiting decisions in the tail sampler.

## 10. Sampling Policy Design Workflow

### Step 1: Define Objectives

Classify objectives into reducing ingest costs, keeping error traces, investigating latency, observing baselines, or satisfying audit requirements. A single policy rarely optimizes every objective simultaneously.

### Step 2: Measure Incoming Traffic

Measure traces/sec, spans/trace, average span size, bursts, and trace completion times. Use real figures to size the memory limiter, `num_traces`, and `decision_wait`.

### Step 3: Choose Head Sampling

If traffic must be reduced before the Collector, pick an acceptable head sampling ratio. Use a parent-based sampler to maintain decisions across services. If the tail sampler must see every error trace, do not randomly drop traces at the head prior to tail decisions.

### Step 4: Choose Tail Policies

Start with clear conditions such as status ERROR, threshold-exceeding latency, and a probabilistic baseline. Verify policies combine via OR/AND properly for your config and processor version. Avoid creating excessive overlapping policies that are hard to explain.

### Step 5: Guarantee TraceId Routing

Design agents/gateways or load-balancing exporters so spans of the same TraceId reach the same tail sampler. Test with multiple services emitting spans and while replicas change.

### Step 6: Estimate Memory and Wait Time

Roughly calculate pending traces from new trace rate times decision window. Add headroom for bursts and long traces. Monitor memory usage under load tests before deploying to production.

### Step 7: Check Analytical Bias

Document head and tail probabilities per group. Compare error rates and latencies against full-traffic metrics. Never treat an error/slow-prioritized trace set as a random sample.

### Step 8: Failure Testing

Simulate late spans, disconnected services, Collector restarts, full queues, pod scaling, and rollouts. Verify the system handles missing data as expected and dashboards surface dropped/failed counts.

## 11. Deployment Checklist

- [ ] Distinguished head sampling and tail sampling by decision timing.
- [ ] Identified which traces head sampling drops before reaching the Collector.
- [ ] Parent-based sampler configured consistently across services.
- [ ] Decided whether to send all traces to the tail sampler or use a head prefilter.
- [ ] Computed final keep probabilities per trace group.
- [ ] Verified tail sampling processor exists in deployed Collector distribution.
- [ ] Error, latency, and baseline policies have clear goals.
- [ ] Memory limiter precedes tail sampler and resources are sized under load.
- [ ] `decision_wait` covers real span arrival times.
- [ ] `num_traces` and expected trace rate fit peak-hour traffic.
- [ ] All spans sharing a TraceId route to the same tail sampler.
- [ ] Tested behavior when spans arrive late or traces miss spans.
- [ ] Documented sampling policies and ratios by service/tenant/environment.
- [ ] Not using error/slow-prioritized trace sets directly for system-wide error rates or percentiles.
- [ ] Full-traffic metrics used for error rates and latency percentiles.
- [ ] Tested Collector gateway restarts, scaling, and rollouts.

## References

- [OpenTelemetry Collector — Tail Sampling Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/tailsamplingprocessor)
- [OpenTelemetry — Sampling](https://opentelemetry.io/docs/concepts/sampling/)
- [OpenTelemetry Trace SDK — Sampling specification](https://opentelemetry.io/docs/specs/otel/trace/sdk/#sampling)
- [OpenTelemetry Collector — Resiliency](https://opentelemetry.io/docs/collector/resiliency/)
- [OpenTelemetry Collector — Load Balancing Exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/loadbalancingexporter)
- [Jaeger v2 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)

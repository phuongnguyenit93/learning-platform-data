# Comparing Head Sampling, Remote Sampling, and Tail Sampling Policies

Sampling controls the volume of traces retained when a system handles high request rates. Choosing the right sampling approach directly affects ingest, network, CPU, collector memory, and storage costs, while determining whether you can find error traces or slow requests during an incident.

The three terms head sampling, remote sampling, and tail sampling are often placed side by side, yet they describe two different dimensions. Head and tail describe **when the decision is made**. Remote sampling describes **how head sampling policies are centrally distributed from Jaeger to SDKs**. Therefore, remote sampling is a remotely managed form of head sampling, not a third decision timing alongside head and tail.

## 1. Objectives and Scope of Sampling

A trace represents a request traversing multiple services. Each service creates one or more spans; total span count depends on call graph depth, instrumentation, and operations such as database queries or messaging.

Retaining 100% of traces gives the most complete dataset at corresponding cost. As traffic grows, sampling reduces the volume of traces to process and store. The goal is to keep a representative sample of normal traffic while prioritizing traces with high diagnostic value.

Sampling does not replace good instrumentation, metrics, or logs. Nor does it automatically redact sensitive data. Retained traces can still contain inappropriate attributes or events; data hygiene must be enforced at the source and via redaction processors separately.

Key terms in this lesson:

- **Sampled trace:** a trace selected for recording and exporting per the sampler's decision.
- **Unsampled trace:** a trace not selected and therefore not exported as a complete trace under the sampler policy.
- **Sampling probability:** the likelihood a trace is selected, e.g., `0.1` corresponds to an expected 10%.
- **Sampling rate:** the number of traces selected per unit of time, e.g., 5 traces/second.
- **Decision window:** the duration a tail sampler buffers spans waiting for more data before making a decision.

## 2. High-Level Comparison

| Criterion | Head sampling | Remote sampling | Tail sampling |
| --- | --- | --- | --- |
| Nature | Early decision at trace start | Head sampling with policies fetched from the Jaeger backend | Decision after the collector receives a trace's spans |
| Decision location | Usually in the SDK at the service creating the root span | SDK decides; Jaeger serves centralized policies | Tail sampling processor in the Collector/Jaeger |
| Data used for decision | Information available at trace start | Information at trace start plus remote policy | Received attributes, status, latency, and spans |
| Capturing rare errors | Cannot foresee errors occurring after decision | Same as head sampling | Can prioritize traces with errors |
| Capturing slow traces | Cannot know total latency at start | Same as head sampling | Can select by total latency |
| Reduces traffic to collector | Yes, if SDK drops traces before export | Yes, if remote sampler runs in SDK | No; collector must receive traces before deciding |
| Collector resource usage | Lower when head sampling rate is small | Similar to head sampling; adds policy endpoint/service | Higher due to holding trace state, evaluating policies, and waiting |
| Operational complexity | Low to moderate | Moderate; adds sampling API and policy service | Higher; requires trace ID routing, memory sizing, and decision window monitoring |
| Best suited for | High traffic needing low-cost representative sampling | Many services needing unified policies and central tuning | Needing to retain traces by actual outcome such as errors or high latency |

Key takeaway: remote sampling can use probabilistic or rate-limiting strategies at trace start. Tail sampling can evaluate error status, latency, or attributes after collecting spans. The two mechanisms solve different problems.

## 3. How Head Sampling Works

Head sampling makes its decision at the start of a trace, typically when the SDK creates the root span. The sampler does not yet know which services will be called, how long the request will take, or whether an error will occur. It relies on available data such as trace ID, parent context, service, sampler configuration, or attributes known at start time.

Processing flow:

~~~text
New request
    |
    v
SDK creates root span
    |
    v
Sampler makes decision
    |
    +---- Not sampled ----> Do not export trace
    |
    +---- Sampled --------> Record spans and export
                                  |
                                  v
                           Downstream services
                           follow parent decision
~~~

A common OpenTelemetry configuration uses `ParentBased` combined with `TraceIdRatioBased` for root traces:

~~~text
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
~~~

This example sets a 10% rate for new traces without a parent. Child spans inherit the parent's sampling decision so services participating in the same trace do not make conflicting decisions. Exact sampler names and environment variable configuration depend on the SDK/language; check your SDK's documentation.

### Advantages

- Early decision reduces span recording and export overhead in the application.
- Reduces network and ingest load when the SDK drops traces before sending.
- Simple to deploy using built-in OpenTelemetry SDK samplers.
- Can use the trace ID to make consistent sampling decisions across services.

### Limitations

- Final request outcome is unknown at decision time.
- Can miss rare but critical traces, such as an error occurring only in a downstream branch.
- Cannot select by total latency when latency is only known upon trace completion.
- If parent-based propagation is inconsistent, traces may miss spans in some services.

Head sampling fits when the primary objective is controlling telemetry volume while keeping a reasonably representative traffic sample.

## 4. Common Head Sampling Policies

### Probabilistic Sampling

A probabilistic sampler selects traces according to a configured probability. For example, probability `0.1` expects roughly one in ten traces to be selected over a sufficiently large sample.

Out of 100,000 traces in a time window, a 10% rate yields an expected ~10,000 retained traces. Actual counts fluctuate around the expected value, especially in small sets.

Its advantage is simplicity and predictable averages. Its limitation is no guarantee of retaining a specific trace just because it errored or had high latency.

### Rate-Limiting Sampling

A rate-limiting sampler caps the number of traces selected per second using a token bucket or leaky bucket depending on implementation. For example, a rate of 5 traces/second retains a nearly fixed count as traffic climbs.

This policy is useful when capping ingest throughput. However, during traffic bursts, many traces are dropped without distinguishing failed from successful requests.

### Parent-Based Sampling

A parent-based sampler honors the parent span's decision. Root spans use the underlying root sampler; child spans follow the sampled flag of the remote or local parent. This preserves completeness in distributed traces.

If a child service independently uses an always-on sampler, it may export spans even when the parent was unsampled, producing fragmented data. Conversely, if a child ignores a sampled parent's decision, selected traces can end up missing spans.

## 5. Remote Sampling in Jaeger v2

Remote sampling is head sampling driven by centralized policies. The SDK queries the Jaeger Remote Sampling API to fetch strategies for services and operations; the SDK then makes decisions at trace start. Jaeger v2 provides the `remote_sampling` extension to serve this API.

Key benefits:

- Manage policies for many services in one place.
- Adjust sampling rates without redeploying individual applications, if SDKs and remote samplers support policy polling/updates.
- Configure different rates per service or operation.
- Use static policy files or traffic-driven adaptive sampling.

Remote sampling does not give SDKs foresight into future errors or latency. If the policy is 10% probabilistic, decisions still happen at trace start just like standard head sampling.

### File-Based Extension Configuration

Example Jaeger v2 configuration snippet:

~~~yaml
extensions:
  remote_sampling:
    file:
      path: /etc/jaeger/sampling-strategies.json
    http: {}
    grpc: {}

service:
  extensions: [remote_sampling]
~~~

The file path must exist inside the container or filesystem of the Jaeger process. In Kubernetes, you can mount a ConfigMap at that location. The extension watches file changes and reloads strategies; still check logs and API responses to verify the new policy took effect.

Example `sampling-strategies.json` file:

~~~json
{
  "service_strategies": [
    {
      "service": "checkout",
      "type": "probabilistic",
      "param": 0.2,
      "operation_strategies": [
        {
          "operation": "POST /checkout",
          "type": "probabilistic",
          "param": 1.0
        }
      ]
    },
    {
      "service": "catalog",
      "type": "ratelimiting",
      "param": 5
    }
  ],
  "default_strategy": {
    "type": "probabilistic",
    "param": 0.05
  }
}
~~~

Meaning:

- `checkout` retains 20% of traces overall.
- Operation `POST /checkout` on `checkout` is sampled at 100%.
- `catalog` is capped at roughly 5 traces/second.
- Services without a dedicated policy use the 5% default rate.

Jaeger remote sampling supports probabilistic and rate-limiting strategies at the service level. Rate limiting is not supported in `operation_strategies`; per-operation policies must use probabilistic sampling.

If neither a strategy file nor adaptive configuration is set, Jaeger v2 returns a default probabilistic policy of `0.001` (0.1%). Do not let this default fallback silently become your production policy.

### Does the SDK Need Remote Sampler Support?

Yes. The Jaeger backend serves the API, but the SDK must include a sampler client that speaks the Jaeger Remote Sampling protocol. Not all OpenTelemetry SDKs integrate remote samplers identically. For SDKs without support, configure a local sampler or use an appropriate OpenTelemetry Collector/agent to distribute policies.

Before deploying, check:

- Whether your SDK and version support the Jaeger Remote Sampling protocol.
- Whether the sampling endpoint is reachable from the application's network namespace.
- Whether service names and operation names in requests match the policy.
- What fallback behavior occurs when the endpoint is unavailable.
- Whether parent-based decisions propagate across multi-service traces.

## 6. What Is Adaptive Sampling?

Adaptive sampling dynamically generates remote sampling policies. Jaeger observes incoming spans, computes probabilities per service/endpoint toward a target trace rate (`target_samples_per_second`), and serves updated probabilities to SDKs via the Remote Sampling API.

When a new service or endpoint appears, the system can apply `initial_sampling_probability` until enough data accumulates to calculate an appropriate probability.

Adaptive sampling requires:

- An Adaptive Sampling Processor observing traffic.
- A sampling store saving traffic statistics and calculated probabilities.
- The Remote Sampling extension serving strategies to SDKs.

Depending on configuration, Jaeger v2 supports memory sampling stores for all-in-one deployments and backends such as Cassandra, Badger, Elasticsearch, or OpenSearch. Memory stores fit labs or single-process deployments; restarts lose state and state is not shared across replicas.

Adaptive sampling is still remote head sampling. It changes how policies are calculated, not when the SDK makes its decision.

## 7. How Tail Sampling Works

Tail sampling defers the decision until the collector has received all or nearly all spans of a trace. The processor buffers spans in memory keyed by trace ID, waits for a configured window, and evaluates policies against the collected data.

Processing flow:

~~~text
Service A ----\
Service B -----+----> Jaeger / Collector
Service C ----/             |
                            v
                     Group spans by trace ID
                            |
                            v
                      Wait decision_wait
                            |
                            v
                     Evaluate policies
                       /        \
                      /          \
                 Keep trace    Drop trace
                    |
                    v
                 Export
~~~

Tail sampling can select traces based on:

- Presence of a span with `ERROR` status.
- Total trace duration exceeding a threshold.
- Span or resource attributes, such as service, environment, or approved tenant.
- A specific set of operations.
- Combinations of multiple conditions per policy.

Its major advantage is capturing error or slow traces that head samplers cannot foresee. The trade-off is that applications must record and export all candidate spans to the collector, and the collector must hold trace state and evaluate decisions.

## 8. Configuring Tail Sampling in Jaeger v2

Jaeger v2 supports tail sampling through the OpenTelemetry Collector `tail_sampling` processor. The minimal example below retains traces whose `service.name` matches one of the listed services:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
      http:

processors:
  tail_sampling:
    decision_wait: 5s
    policies:
      - name: keep-selected-services
        type: string_attribute
        string_attribute:
          key: service.name
          values: [checkout, payment]

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [tail_sampling]
      exporters: [jaeger_storage_exporter]
~~~

This is an illustrative pipeline fragment; combine it with `jaeger_storage`, `jaeger_query`, `jaeger_storage_exporter`, and the actual extensions of your deployment. Verify component availability in your Jaeger distribution and check the exact version's schema before applying.

`tail_sampling` policy types can evaluate status codes, latency, attributes, or OTTL conditions. Configuration examples and field names change across Collector Contrib versions; never copy policies from another release without checking the schema.

### Important Operational Parameters

| Parameter | Role | Trade-off |
| --- | --- | --- |
| `decision_wait` | Wait time for spans before deciding | Longer waits catch late spans but increase memory usage and latency |
| `num_traces` | Number of concurrent traces the processor expects to hold | Too low causes memory pressure or premature eviction under spikes |
| `expected_new_traces_per_sec` | Estimate of new traces for sizing internal data structures | Should match real load to reduce resizing overhead |
| `policies` | Rules selecting traces | Complex policies increase CPU usage and operational complexity |

Do not set `decision_wait` based solely on average request duration. Account for slow services, retries, queues, and delayed spans. Deciding too early risks evaluating traces before a downstream error span arrives.

## 9. Routing and Trace Completeness Requirements for Tail Sampling

The tail sampler must see all spans belonging to the same trace. In multi-replica deployments, all spans sharing a trace ID must be routed to the same tail sampling instance or shard with appropriate shared state.

If a load balancer distributes individual spans randomly across multiple collectors, an instance may see only part of a trace. When that happens:

- An error span may land on a different instance than the root span.
- Traces may be evaluated on incomplete data.
- Latency or status conditions may fail to match.
- Some spans may be dropped even when the full trace should have been kept.

Routing design requires trace-ID affinity. You can place a gateway/collector tier supporting trace-ID-based load balancing in front of the tail sampling tier. Test distribution behavior during scale-up/scale-down and instance restarts.

## 10. Comparing Cost and Data Quality

| Dimension | Head sampling | Remote head sampling | Tail sampling |
| --- | --- | --- | --- |
| Application CPU | Reduced proportionally to traces dropped before export | Similar to head sampling | Higher because apps record and export spans before decision |
| Network to collector | Reduced when SDK drops traces | Reduced when remote sampler runs in SDK | Nearly full unsampled traffic |
| Collector CPU | Lower in downstream pipelines | Adds API/policy handling, still head decision | Higher due to trace assembly and policy evaluation |
| Collector RAM | Minimal per-trace state | Minimal per-trace state at sampler | Must hold spans/traces during decision window |
| Storage | Reduced per retained trace ratio | Reduced per centralized policy | Reduced per policy after ingestion |
| Rare error capture | Not guaranteed | Not guaranteed merely because policy is remote | Can capture if error span reaches right sampler |
| Slow request capture | Cannot foresee | Cannot foresee | Can select by latency |
| Complexity | Low | Moderate | High; routing, memory, timeouts, and state |

Remote sampling improves policy governance rather than cutting more cost than the same head policy configured locally in the SDK. Its primary benefit is centralized policy updates and distribution.

Tail sampling reduces storage cost but not total ingest cost. It generally increases network, CPU, and RAM usage at the collector tier compared to head sampling with the same final storage rate.

## 11. Can Head Sampling and Tail Sampling Be Combined?

Yes, they can be combined, provided you recognize that upstream head sampling limits what the tail sampler ever sees.

Example:

~~~text
Application
   |
   v
Head sampling 20%
   |
   | Only selected traces are exported
   v
Collector tail sampling
   |
   +--> Keep error traces within the received 20%
   |
   +--> Keep slow traces within the received 20%
   |
   +--> Further sample normal traffic
   |
   v
Jaeger storage
~~~

If the root SDK drops a trace, the tail sampler cannot recover it. Thus, hybrid sampling fits when you must protect the collector from overwhelming traffic while still applying advanced selection over the head-sampled subset.

An overly low head sampling rate drops most rare errors before the tail sampler sees them. Choose a high enough head rate or use a separate higher-rate path for critical services when higher coverage is required.

## 12. Example Policy Selection for an E-Commerce System

Suppose a system has these services:

- `frontend`: receives user requests.
- `checkout`: orchestrates orders.
- `payment`: calls the payment gateway.
- `catalog`: reads product info.
- `notification`: sends emails or messages after transactions.

Observability goals:

1. Keep a representative sample of normal traffic.
2. Keep all error traces if the collector receives complete spans.
3. Keep checkout traces slower than 1 second.
4. Avoid spending excess capacity on health checks.
5. Manage service policies centrally.

Possible approach:

| Traffic group | Suggested policy | Rationale |
| --- | --- | --- |
| Normal traffic | Remote probabilistic 5–10% | Keeps representative sample, reduces ingest and storage |
| `checkout` and `payment` | Higher rate or dedicated remote policy | Critical business flows |
| Error traces | Tail policy on `ERROR` status | Errors can be rare and only known after processing |
| Checkout latency > 1s | Tail policy on latency | Total duration is only known upon completion |
| Health checks | Operation strategy probability `0` where appropriate | Cuts low-value traces, though keep data when debugging health issues |

If 10% remote head sampling sits ahead of tail sampling, the error-retention policy applies only to the 10% reaching the collector. If retaining all errors is a strict requirement, design the ingest path so errors are not discarded by a head sampler before the collector evaluates them.

## 13. Decision Matrix: Which Approach to Choose?

| Need | Suitable choice | Prerequisites |
| --- | --- | --- |
| Moderate traffic, simplicity needed | Head sampling | SDK sampler and parent-based propagation |
| Many services, central policy changes needed | Remote sampling | SDK supports Jaeger remote sampler or suitable agent/Collector |
| Must retain error and slow traces | Tail sampling | Trace-ID routing affinity, sufficient RAM/CPU, tuned decision window |
| Very high ingest, still prioritize errors in received set | Hybrid head + tail | Head rate high enough for coverage goals |
| Hard traces/sec cap per service needed | Remote rate limiting | Service-level policy and sampling API monitoring |
| Auto-adjusting rate by traffic needed | Remote adaptive sampling | Adaptive processor and durable/shared sampling store |

No single option fits every service. You can apply remote head sampling to most traffic and tail sampling to a critical subset of services, provided infrastructure capacity is sized and policies are tested.

## 14. Common Pitfalls in Comparison and Deployment

| Symptom | Cause | How to check |
| --- | --- | --- |
| Remote sampling does not change rates | SDK is not using remote sampler or cannot reach API | Check sampler implementation, endpoint, and policy response |
| Service falls back to very low default rate | Missing strategy file/adaptive config or mismatched service name | Check `default_strategy`, `service.name`, and extension logs |
| Operation policy does not apply | Operation name in policy differs from span name emitted by SDK | Compare sampling requests with operation strategies |
| Downstream spans missing from trace | Inconsistent sampling decision or context propagation | Check `ParentBased` sampler and sampled flag |
| Tail sampler misses error traces | Error span arrives after decision or hits another instance | Check `decision_wait` and trace-ID routing |
| Tail sampler consumes excessive RAM | Long decision window, high trace rate, or large traces | Measure active traces, heap/RSS, and trim unnecessary data |
| Tail sampler drops valid traces under load | Capacity falls behind, eviction, or memory pressure | Check processor telemetry, queues, and resource limits |
| Storage still receives too many traces | Tail policy keeps too much or upstream does not reduce ingest | Measure trace counts across each pipeline stage |
| Hybrid sampling misses rare errors | Low head rate ahead of tail sampler | Raise head rate or adjust where sampling occurs |

Sampling policies must be observed using SDK and Collector metrics and logs. Never infer sampling rates purely from UI trace counts, because traffic varies and ingestion may lag.

## 15. Integrated Hands-On Exercise

Deploy Jaeger v2 with an OTLP receiver, `remote_sampling` extension, `tail_sampling` processor, and a test storage backend. Use a demo application with services `frontend`, `checkout`, `payment`, and `catalog`.

### Part A — Head Sampling

1. Configure the SDK with `ParentBased` and `TraceIdRatioBased` at 10%.
2. Send at least several thousand mixed successful and failing requests.
3. Count exported traces and compare with the 10% statistical expectation.
4. Confirm child services preserve the same trace ID and sampled decision.
5. Record app CPU, OTLP bytes, and spans received by the collector.

### Part B — Remote Sampling

1. Enable the `remote_sampling` extension in Jaeger v2.
2. Create a strategy file with dedicated policies for `checkout`, `payment`, and `catalog`.
3. Configure SDKs with a Jaeger remote sampler pointing to Jaeger's endpoint.
4. Verify the policy returned for each service.
5. Change a rate from 10% to 25% and verify the SDK picks up the updated policy.
6. Test a service name without an explicit policy to verify `default_strategy`.
7. Disable the sampling endpoint in the lab and record the SDK's actual fallback behavior.

### Part C — Tail Sampling

1. Configure the `tail_sampling` processor with an appropriate decision window.
2. Create a policy retaining traces with specified services or attributes.
3. Extend the lab with `ERROR` status and latency policies if supported by your processor version.
4. Route spans with the same trace ID to the same tail sampler instance.
5. Send normal, error, and slow requests.
6. Verify error/slow traces are retained despite low occurrence in traffic.
7. Increase traffic and monitor RAM, active trace state, queues, and decision latency.

### Part D — Hybrid and Evaluation

1. Place 20% head sampling ahead of tail sampling.
2. Send a known set of error traces and count how many reach the collector.
3. Compare against tail sampling without upstream head sampling.
4. Explain why the tail sampler cannot retain errors already dropped by the SDK.
5. Compare app CPU, network, collector RAM/CPU, and storage growth.
6. Select a final policy per service and document trade-offs.

### Deliverables

- Configuration summary for all three mechanisms.
- Counts of traces generated, sent to collector, and stored.
- Retention rate of error and slow traces.
- CPU/RAM and network usage per scenario.
- Verification results for trace IDs and parent-child relationships.
- Rationale for the final policy selected per service group.

Learners complete the exercise when they can explain that remote sampling is head sampling with centralized policies, configure Jaeger v2 remote sampling and tail sampling, prove the timing difference in decisions, measure resource trade-offs, and design a hybrid policy without mistakenly assuming a tail sampler can recover traces dropped upstream.

## 16. Production Deployment Checklist

- [ ] Define objective: reduce ingest, centralize governance, or prioritize errors/latency.
- [ ] Choose head, remote head, tail, or hybrid per service needs.
- [ ] Use a `ParentBased` sampler to preserve sampling decisions across distributed traces.
- [ ] Set an explicit `default_strategy` for remote sampling.
- [ ] Verify the SDK genuinely supports the Jaeger Remote Sampling protocol.
- [ ] Confirm service names and operation names match policies.
- [ ] Restrict access to and secure the Remote Sampling API.
- [ ] Ensure tail samplers have trace-ID routing affinity.
- [ ] Tune `decision_wait` long enough for late spans without causing excessive memory pressure.
- [ ] Size tail sampler capacity based on trace rate and trace size.
- [ ] Have metrics/logs observing dropped spans, queues, memory, and policy decisions.
- [ ] Test fallback behavior when the remote sampling API or sampling store fails.
- [ ] Evaluate error and slow trace coverage after every policy change.
- [ ] Do not place low head sampling ahead of tail sampling if retaining all error traces is required.
- [ ] Remember sampling does not replace redaction or sensitive-data protection policies.

## 17. References

- [Jaeger v2.23 — Sampling](https://www.jaegertracing.io/docs/2.23/architecture/sampling/): head sampling, tail sampling, remote sampling, file strategy, and adaptive sampling.
- [Jaeger v2.23 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): configuring the `remote_sampling` extension and Collector pipeline.
- [Jaeger v2.23 — Tail Sampling Example](https://github.com/jaegertracing/jaeger/blob/v2.23.0/cmd/jaeger/config-tail-sampling-service-name-policy.yaml): sample `tail_sampling` configuration in Jaeger v2.23.
- [OpenTelemetry — Sampling](https://opentelemetry.io/docs/concepts/sampling/): concepts, head/tail sampling, cost, and operational limits.
- [OpenTelemetry Collector Contrib — Tail Sampling Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/tailsamplingprocessor): policies and parameters of the tail sampling processor.
- [OpenTelemetry Go — Sampling](https://opentelemetry.io/docs/languages/go/sampling/): `ParentBased` and `TraceIDRatioBased` samplers.

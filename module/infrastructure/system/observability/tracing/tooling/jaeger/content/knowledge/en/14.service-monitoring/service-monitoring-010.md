# Impact of Sampling, Span Kind, and Error Status Conventions on RED

In the **OBSERVABILITY_TRACING_TOOLING_JAEGER** module, this lesson explains why RED metrics generated from spans can change dramatically depending on sampling, the span kinds included in counts, and error-marking conventions. Jaeger v2 ingests traces via OpenTelemetry/OTLP, processes data in Collector pipelines, stores traces, and provides query capabilities. In many architectures, a telemetry branch also converts spans into metrics to display request rate, error rate, and duration. These metrics are trustworthy only when the pipeline counts the right operation type, understands span status, and accounts for where data is sampled.

RED consists of **Rate**, **Errors**, and **Duration**. Counting both CLIENT and SERVER spans as two independent requests can double-count a single call between two services. Computing metrics only over sampled traces can make rates and duration histograms unrepresentative of total traffic. When instrumentation does not mark errors consistently, error rates can appear artificially low or spike due to business outcomes that are actually normal. This lesson describes how to read and design pipelines to prevent those distortions.

## 1. How RED Is Generated from Spans

RED is an operational metrics suite commonly used to monitor a service or operation:

- **Rate:** number of operations recorded per unit of time.
- **Errors:** number of failed operations or percentage of operations classified as errors.
- **Duration:** duration of the operation, typically expressed as histograms and percentiles such as p50, p95, and p99.

When metrics are generated from traces, a component such as the OpenTelemetry Collector span metrics connector receives spans and converts them into counts and histograms. Common grouping dimensions include service name, span name, span kind, and status code. Exact metric names and labels depend on connector version, exporter, and configuration.

A RED view must clarify the unit being counted:

| Metric | Question to clarify |
|---|---|
| Request rate | Counting inbound requests to the service, outbound calls, or both? |
| Error rate | What counts as an error: status ERROR, HTTP codes, RPC codes, or business outcome? |
| Duration | Measuring server processing time, client wait time, or internal spans? |
| Scope | By service, operation, span kind, environment, or dependency? |
| Data source | Metrics generated from all spans or only spans remaining after sampling/filtering? |

A chart may show a rate number without stating whether it counts SERVER, CLIENT, or both. Before comparing services or declaring a change a regression, verify the span dimension and metric-generation rules.

## 2. Span Kind Determines the Meaning of a Count

OpenTelemetry defines span kind to describe a span's role in communication. Common kinds:

| Span kind | Role | Example |
|---|---|---|
| SERVER | Receives and handles a request from outside the service | HTTP server handling `POST /orders` |
| CLIENT | Sends a request to another service or dependency | HTTP client calling `payment-service` |
| PRODUCER | Creates or sends a message | Service publishing `order.created` event |
| CONSUMER | Receives and processes a message | Worker consuming `order.created` |
| INTERNAL | Internal operation within a service | Calculating fees, checking business rules |

For an HTTP request where A calls B, instrumentation typically creates a CLIENT span in A and a SERVER span in B. Those two spans describe two sides of the same interaction. If a dashboard sums all CLIENT and SERVER spans into a single request rate, one call may be counted as two operations. That figure might make sense if measuring total communication spans, but it is not the number of requests arriving at service B.

For per-service RED, a commonly useful split is:

- Use SERVER spans to measure inbound requests to a service.
- Use CLIENT spans separately to measure outbound dependency calls.
- Track PRODUCER and CONSUMER as distinct messaging activities, with an appropriate rate definition.
- Do not include every INTERNAL span in service-level request counts; use them when analyzing internal operations.

This is a metrics design convention, not a requirement that every dashboard filter on a single span kind. If the goal is measuring outbound dependency latency, CLIENT spans are the right data to inspect. If measuring message processing load, CONSUMER spans may be the right unit. What matters is naming charts and units so distinct activity types are not mixed.

## 3. Double Counting When Combining CLIENT and SERVER

Suppose `checkout-api` receives 1,000 requests/second. Each request calls `payment-service` once. If both services are instrumented:

- `checkout-api` emits 1,000 SERVER spans/second for incoming requests.
- `checkout-api` emits 1,000 CLIENT spans/second for calls to payment.
- `payment-service` emits 1,000 SERVER spans/second for received requests.

Summing all three groups into a single rate number makes a dashboard display 3,000 spans/second. This is not 3,000 independent business requests; it is three instrumented perspectives of 1,000 requests and one dependency call per request.

| Counting scope | Rate in example | Meaning |
|---|---:|---|
| `checkout-api` SERVER | 1,000/s | Requests entering checkout |
| `checkout-api` CLIENT | 1,000/s | Calls from checkout to payment |
| `payment-service` SERVER | 1,000/s | Requests entering payment |
| Sum of all three groups | 3,000 spans/s | Spans across three groups, not independent requests |

Nor should you discard one side from all analysis. SERVER spans measure how long the receiving service takes to handle a request; CLIENT spans measure how long the caller waits for the dependency. The difference between the two sides can point to network transfer, proxies, or steps outside the server span, though you must understand instrumentation and each span's start/end boundaries.

With messaging, a single message can produce a PRODUCER span and a CONSUMER span. These are two separate stages that may sit apart in a queue for some time. Summing both kinds into an HTTP request rate mixes synchronous requests with asynchronous work and distorts the chart.

## 4. INTERNAL Spans and the Risk of Inflating Request Rate

A single server request may contain multiple INTERNAL spans:

~~~text
checkout-api SERVER: POST /orders
├── validate-order INTERNAL
├── calculate-tax INTERNAL
├── reserve-inventory INTERNAL
└── persist-order INTERNAL
~~~

If span metrics count every span kind, one request contributes five times to total calls: one SERVER span and four INTERNAL spans. When the number of instrumented steps changes after a release, aggregated request rate can jump even though real traffic is unchanged.

This also affects duration. A histogram across all spans mixes request-handling time with internal step durations. A combined p95 no longer clearly answers how long inbound requests take or how long an internal function takes.

Scope according to the question:

- Monitoring inbound service load: group SERVER spans by service and operation.
- Monitoring dependencies: group CLIENT spans by calling service, peer, and operation.
- Monitoring message processing: group CONSUMER spans; track PRODUCER separately for message publishing.
- Monitoring business steps: group INTERNAL spans by operation names with bounded value sets.

Do not use dynamic span names containing order IDs, user IDs, or arbitrary request values as metric dimensions. Rising cardinality can consume excessive metrics backend memory and slow down queries. Use stable operation names alongside small value-set attributes.

## 5. How Sampling Skews RED

Sampling decides which traces or spans are retained and forwarded. If metrics are generated from sampled data, RED reflects the remaining subset of spans rather than necessarily reflecting all actual requests.

Three cases must be distinguished:

**Head sampling at the SDK**

The SDK decides when a trace starts. If a trace is not selected, its spans are typically not exported. Collector-side span metrics cannot count spans that never reached the Collector. With probabilistic head sampling, span counts can be lower than real traffic according to the sampling ratio.

**Probabilistic sampling in the Collector**

Spans have been sent over the network to the Collector, where a processor selects a fraction to forward. If the span metrics connector only receives data downstream of that processor, metrics reflect the selected portion. If the goal is RED for all traffic, design a metrics branch receiving data upstream of sampling or generate RED metrics independently.

**Tail sampling**

The Collector buffers spans to decide whether to retain traces based on errors, latency, or other policies. If metrics are computed from traces after tail sampling, distributions are biased by the policy. For example, a policy prioritizing error traces and slow traces makes error rates and latency in the retained set higher than real traffic.

Do not treat metrics from sampled traces as complete RED metrics without calibration and method verification. Random head sampling may support count estimates in some cases, but scaling back up by the ratio does not accurately reconstruct every histogram, cannot compensate for non-random sampling, and does not handle per-service differing policies.

## 6. Placing the RED Branch Before Trace-Dropping Steps

If you need RED representing all traffic, generate metrics from the full span stream before processors drop traces, or instrument metrics directly in the application. Conceptualize two data branches:

~~~text
Application
   |
   | OTLP spans
   v
OpenTelemetry Collector
   |
   +----> Full metrics branch
   |         |
   |         v
   |    Span metrics connector
   |         |
   |         v
   |    Metrics backend
   |
   +----> Trace branch
             |
             v
        Sampling / filtering
             |
             v
        Jaeger v2 trace storage
             |
             v
        Jaeger Query / UI
~~~

The diagram illustrates separating goals: metrics receive full spans to measure RED; trace storage receives a sampled trace set to manage cost. Actual Collector configuration must ensure the receiver is connected to the required traces pipelines and the span metrics connector receives data at the proper point.

An alternative architecture instruments RED metrics directly inside the application using the OpenTelemetry Metrics API, while tracing applies sampling independently. This decouples request counts and duration histograms from whether a trace is retained. Avoid emitting duplicate metrics from both application instrumentation and the span metrics connector and summing them as a single source.

If head sampling happens inside the SDK, the Collector cannot generate metrics from spans never sent. When all-traffic metrics are needed, instrument metrics in the application or adjust the sampling/collection strategy so a metrics stream is not head-sampled. Enabling the span metrics connector in the Collector cannot recover data already dropped at the source.

## 7. Span Status Conventions and Error Definitions

OpenTelemetry span status has three states:

| Status | Meaning |
|---|---|
| UNSET | Status not set; the default state |
| OK | Operation explicitly marked successful |
| ERROR | Operation explicitly marked failed |

UNSET does not mean error. Nor is it necessarily proof of business success; it simply means instrumentation did not set an explicit status. Many successful spans remain UNSET under OpenTelemetry conventions. Therefore, error metrics usually need to rely on status ERROR or a configured mapping rule rather than treating every non-OK status as an error.

A span may record an exception event, yet not every exception means the operation failed. A caught and handled exception may simply be an internal event. Conversely, a failed operation may throw no exception—for instance, returning a business error response. Design instrumentation so status and attributes accurately reflect the outcome you want to measure.

For an error rate metric, define the denominator clearly. For example:

\[
\text{Error rate} =
\frac{\text{Operations classified as errors}}
{\text{Total operations in the same scope}}
\times 100\%
\]

Numerator and denominator must share the same span kind, service/operation, time range, and filters. If the numerator counts SERVER spans with status ERROR while the denominator counts CLIENT, SERVER, and INTERNAL spans together, the ratio is meaningless.

## 8. HTTP and RPC: Protocol Codes Are Not a Single Error Rule

For HTTP, status codes must be interpreted by span role and active semantics. A 4xx response may be a valid rejection from the server's perspective, while representing a failed call from the client's perspective. A 5xx response usually indicates a server-side failure and signals a request error. Exact instrumentation conventions must be checked against the semantic conventions version and library in use.

Common scenarios:

| Scenario | Typical interpretation | What to verify |
|---|---|---|
| Server returns 2xx | Request handled successfully at protocol level | Did the business logic actually succeed? |
| Server returns 4xx | Invalid or rejected request; usually not a server operational error | Should it count toward client/API error SLOs? |
| Server returns 5xx | Server failed to process the request | Are span status and error metrics set properly? |
| Client receives 4xx | Client-side call did not achieve the desired result | Does the client span convention mark ERROR? |
| Client timeout or connection error | Dependency call failed | Are exceptions/statuses recorded consistently? |

Do not use an HTTP status code attribute alone to replace span status completely without an agreed convention. Some systems filter errors by status code, some use status ERROR, and some combine both. Pick one definition and document it so dashboards do not report conflicting error rates.

For RPC, protocol status codes are often an important signal. Non-OK result codes may be marked as errors per RPC instrumentation semantics. Still, distinguish infrastructure failures from business outcomes modeled as normal responses. Cross-check span status with RPC code attributes and application logs when needed.

## 9. Technical Errors vs. Business Outcomes

Not every undesirable business outcome is an operational error. For example, a payment request declined for insufficient eligibility may be an expected business result. If the API returns a valid response according to its contract, marking the span ERROR can inflate infrastructure error rates even while the system works as designed.

Conversely, if a required operation fails to complete due to a timeout at the payment provider, that is typically a technical error that should show up in RED.

Two outcome layers can be represented separately:

- **Span status:** reflects whether the technical operation failed under tracing conventions.
- **Business outcome attribute:** reflects a normalized business outcome, such as approved, declined, rejected, or pending.

Example:

~~~java
span.setAttribute("app.payment.outcome", "declined");

// Only set ERROR if the operation failed by operational definition.
// A valid decline outcome may still be a normal business outcome.
~~~

Do not use high-cardinality values such as order IDs, emails, or card details as metric dimensions. Business attributes must be normalized into a bounded value set and comply with data policies. If a dashboard needs the payment decline rate, build a dedicated business metric instead of forcing all declines into technical error rate.

## 10. Span Metrics Configuration and Span Filters

An illustrative span metrics configuration can select dimensions such as service name, span name, span kind, and status code. Component names and config fields depend on the Collector distribution version:

~~~yaml
connectors:
  span_metrics:
    dimensions:
      - name: service.name
      - name: span.name
      - name: span.kind
      - name: status.code
    histogram:
      explicit:
        buckets: [2ms, 5ms, 10ms, 25ms, 50ms, 100ms, 250ms, 500ms, 1s, 2s, 5s]
~~~

This is an illustrative configuration for dimensions and histograms. Check the schema of your deployed connector; some versions use different component names, histogram structures, or dimension properties. Do not copy configurations verbatim into Jaeger v2 without checking that the component is built into the distribution and the pipeline is wired properly.

When designing dimensions:

- Use `service.name` and `span.name` to group by service and operation.
- Use `span.kind` to separate inbound requests, outbound dependencies, and messaging.
- Use status code to analyze errors by convention.
- Only add business attributes with small value sets and genuine query needs.
- Avoid unique IDs, URLs with dynamic paths, user IDs, and free-form values as dimensions.

If you need RED for inbound service requests, filter or segment metrics by SERVER spans. If you need dependency RED, build a separate group by CLIENT spans and peer/target service. With messaging, separate producer and consumer so publish timing is not mixed with message-processing time. For INTERNAL spans, create dedicated metrics for key business steps rather than adding them into request rate.

## 11. Example of RED Skew from Sampling and Span Kind

Suppose `checkout-api` receives 10,000 requests/second. Each request creates one SERVER span and calls `payment-service` once, creating one CLIENT span. `payment-service` emits one SERVER span per call. On the full stream:

| Span group | Spans/second |
|---|---:|
| checkout SERVER | 10,000 |
| checkout CLIENT | 10,000 |
| payment SERVER | 10,000 |

If metrics count all three groups as one request rate, dashboards can show 30,000 calls/second. If SDK head sampling keeps only 10% of traces and span metrics are generated after sampling, observed counts may be near 1,000 spans/second per group depending on sampling behavior and traffic. Dashboards must not treat 1,000 as total real requests.

Suppose 2% of payment requests actually time out. If random sampling retains 10%, observed error spans also scale down in expectation; error ratio may remain approximately accurate given sufficient sample volume and error-independent sampling. However, if tail sampling only keeps error traces and slow traces, error rate in the retained set will be much higher than real traffic. You cannot use the ratio on a tail-sampled set as the overall error rate.

Better design:

1. Generate RED metrics from the full span stream or from the OpenTelemetry Metrics API inside the application.
2. Count checkout SERVER spans to measure requests entering checkout.
3. Count CLIENT spans separately to measure calls from checkout to payment.
4. Count payment SERVER spans to measure requests entering payment.
5. Use consistent status/error mapping and dedicated business metrics for decline outcomes.
6. Apply sampling to trace storage within budget, retaining traces with investigative value.
7. Compare full RED metrics with sample traces to find root causes; do not use trace samples as the default denominator.

## 12. Diagnosing When RED Disagrees with Reality

| Symptom | Possible cause | How to check |
|---|---|---|
| Request rate rises after adding instrumentation | INTERNAL spans or CLIENT spans are being summed into SERVER count | Group by `span.kind` and operation |
| Rate lower than access logs or gateway | Head sampling or a processor drops spans upstream of span metrics | Check SDK sampling and pipeline ordering |
| Error rate near 0 despite many errors in logs | Status not set to ERROR, only exception event recorded, or wrong mapping | Compare `status.code`, HTTP/RPC status, and logs |
| Error rate unusually high | Counting both client and server, or treating all 4xx as server errors | Separate span kinds and verify protocol code conventions |
| Error rate shifts after enabling tail sampling | Metrics generated from a trace set biased toward errors/latency | Move metrics branch upstream of tail sampling or use independent metrics |
| Duration p95 drops after sampling | Histogram covers a different span subset than full traffic | Check where histogram is generated and span kinds |
| Dependency latency higher than server latency | Client span includes network time and receiver queuing | Compare corresponding CLIENT and SERVER spans |
| A single request is counted multiple times | CLIENT/SERVER/INTERNAL or producer/consumer combined | Clarify the unit of measurement per dashboard |

When numbers disagree, check in order: span kind, operation filters, status mapping, SDK sampling, Collector processors, span metrics connector position, and metrics backend. Cross-check against access logs, gateway metrics, or independent application metrics to determine whether the gap stems from real traffic or how RED is generated.

## 13. Workflow for Designing Reliable RED

1. Clarify the question: measuring inbound service requests, outbound dependencies, messages, or business steps.
2. Pick the right span kind; never sum CLIENT, SERVER, PRODUCER, CONSUMER, and INTERNAL into one request rate.
3. Define errors by service and protocol; separate ERROR status from business outcomes.
4. Choose the metrics source: application metrics or span metrics from the full span stream.
5. If using Collector span metrics, place the connector on a branch free of sampling/dropping to produce full RED.
6. Use duration histograms with buckets aligned to SLOs and tail regions.
7. Bound dimensions to prevent high cardinality.
8. Keep trace sampling independent of RED measurement requirements; if metrics must come from sampled spans, label them clearly as sampled/estimated and assess bias.
9. Compare request rate with gateway/access logs and test error rate across success, protocol error, and business outcome scenarios.
10. Open representative traces in Jaeger v2 to investigate root causes once RED highlights an abnormal service or operation.

## 14. Checklist for Auditing Sampling, Span Kind, and Error Mapping

- [ ] Confirmed whether RED is generated from application metrics or span metrics.
- [ ] Documented the unit of request rate and service/operation scope.
- [ ] SERVER spans properly used to measure inbound service requests.
- [ ] CLIENT spans separated to measure outbound dependencies.
- [ ] PRODUCER and CONSUMER analyzed as separate messaging activities.
- [ ] INTERNAL spans not summed into request rate unless intentional.
- [ ] Identified whether sampling occurs at the SDK, Collector, or both.
- [ ] RED metrics receive data upstream of sampling/dropping if representing full traffic.
- [ ] Tail-sampled traces are not used to infer overall error rate or latency.
- [ ] UNSET is not automatically treated as ERROR.
- [ ] HTTP statuses interpreted by client/server side and instrumentation conventions.
- [ ] RPC status, exception events, and span status cross-checked.
- [ ] Business outcomes separated from technical errors when needed.
- [ ] Histograms and dimensions fit SLOs, operations, and cardinality limits.
- [ ] RED cross-checked with gateway/application metrics and sample traces in Jaeger v2.

Reliable RED depends on measuring the right operation type, preserving a representative distribution, and defining errors consistently. Separate spans by CLIENT/SERVER/messaging/internal role, generate metrics from a data stream aligned with sampling goals, and separate technical error statuses from business outcomes. RED then points accurately to where to investigate, while traces in Jaeger v2 supply the detailed context to explain what happened.

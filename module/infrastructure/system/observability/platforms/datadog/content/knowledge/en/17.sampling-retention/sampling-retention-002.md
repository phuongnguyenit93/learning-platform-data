# Controlling Ingestion at the SDK, Agent, and Per Service

A system may handle 100 requests per second yet generate thousands of spans because each request passes through multiple services and dependent operations. Reducing the retention rate for historical search can shrink the indexed portion while the volume of traces entering Datadog remains high. To control ingestion, you need to identify the decisions that occur before the intake point rather than only changing downstream retention policies.

In the Datadog APM flow, the SDK or tracer in the application, the Trace Agent, and per-service configurations play different roles. A sampling decision may start where the trace is created and then propagate to other services. A collector limit may protect processing capacity when load spikes. They are not independent knobs you can turn down arbitrarily while keeping investigative capability intact.

This lesson focuses on traces. Mechanisms for metrics, logs, or other telemetry products have their own contracts; do not apply trace sampling configurations to those data types.

## 1. Learning objectives

After this lesson, you can:

- Distinguish instrumentation, sampling, ingestion, and retention.
- Identify which decisions reside in the SDK/tracer and which involve the Agent.
- Explain why an entry service's policy can affect downstream data.
- Distinguish a sampling rate from a rate limit or overload protection mechanism.
- Estimate span volume rather than looking only at request count.
- Design policies around investigative value and per-service usage.
- Verify changes using new data, context, and coverage evidence.

You should understand that a trace consists of multiple spans, a service is a logical identity, and context propagation connects operations across multiple processes.

## 2. Identify the exact part you want to control

There are at least four different questions:

```text
How many spans does the application generate?
How much data is sent to the Agent?
How much data is ingested into Datadog?
How many spans are indexed and retained for historical search?
```

One configuration does not necessarily affect all four questions equally.

```mermaid
flowchart LR
    A[Request or job] --> B[Instrumentation in SDK / tracer]
    B --> C[Sampling and export decision]
    C --> D[Trace Agent: receive, process, and forward]
    D --> E[Datadog ingestion]
    E --> F[Policy selecting data to index]
    F --> G[Historical search within retention period]
```

This is a responsibility model; it does not describe every processing path or specialized sampling mechanism.

### Retention does not change ingestion

A span that reached ingestion might not be selected for indexing. That does not make the data never ingested.

If the goal is to reduce volume before ingestion, you must look at upstream collection and export mechanisms. Changing an index filter has a different purpose and must be evaluated separately.

### Reducing ingestion does not automatically reduce all source overhead

The tracer may still perform work such as creating context, tracking spans, or computing statistical data according to its mechanism. Reducing exported data does not mean all instrumentation cost decreases at the same ratio.

If the goal is application CPU or memory, you must measure directly and inspect instrumentation scope. Do not use a percentage drop in ingestion to infer a percentage drop in overhead.

## 3. Control points have different responsibilities

| Control point | Scope typically examined | Do not assume |
| --- | --- | --- |
| SDK or tracer | Supported sampling rules, export limits, instrumentation scope, and runtime options | All languages share the same variable names, precedence, or defaults |
| Trace Agent | Sampling decisions or feedback per the corresponding mechanism, intake capacity, queues, and protective limits | It can recover spans the source never sent |
| Per-service configuration | Targets and rules applied to supported services, entry points, or sources | It only affects spans bearing that service name |
| Datadog-side retention | Selecting a portion of ingested data to index and search longer | It reduces volume that already passed ingestion |

"Per-service configuration" is a policy scope, not necessarily a third software component sitting behind the Agent. Values can be supplied via environment variables, deployment files, or supported centralized configuration capabilities.

You must locate the effective configuration source on the actual process, not just a management screen or a template the team intended to apply.

## 4. SDK and tracer within the scope of this lesson

In many Datadog setups, the tracing library inside an application is called a tracer. Other SDK ecosystems have their own sampler and exporter models. This lesson uses "SDK/tracer" to refer to the application component that generates and exports data, without treating their APIs as equivalent.

Before making changes, record:

```text
Language and runtime.
Tracing library and version.
Enabled frameworks or integrations.
How the library is loaded.
Export model: via Agent or another supported path.
Configuration source and update mechanism.
```

An application using the OpenTelemetry SDK sending to a receiver should not be tuned with Datadog tracer variables if that SDK does not read them. Both streams can appear together in Datadog yet have different sampling decision points.

Nor should you attach multiple samplers or SDKs simultaneously assuming they will reconcile automatically. Interoperability must be designed along supported paths.

## 5. A decision at the source can affect the entire trace

In a trace-based sampling model, the decision is made for the trace at an appropriate point, typically related to the root or entry point of the processing flow. Context propagates sampling state to subsequent hops according to mechanisms supported by the tracer.

Example:

```text
storefront → checkout-api → payment-api
```

If the trace starts at `storefront` and the decision is propagated consistently, checkout and payment data can be governed by the entry decision. A policy on `payment` is not automatically an independent rate applied only to `payment` while keeping the entire trace tree intact.

### Root service differs from every service in the trace

A rule selecting traces by service at the decision point might only match when that service is the origin or root per the tracer's semantics. If `checkout` mainly receives context from a caller, a rule written for `checkout` might not have the impact the author expects.

You must verify:

- Which service starts the trace or unit evaluated by the sampler?
- When remote context is present, how does the receiver honor or handle the decision?
- On which span are service/resource/name rules evaluated?
- Are there other entry sources, such as jobs or message consumers, starting separate traces?

Do not treat a service name on the ingestion page as proof that all data volume decisions for that service are made in that process itself.

## 6. Context unifies but does not guarantee absolute completeness

Propagation can carry trace ID, parent, and sampling state. It helps compatible components coordinate instead of independently picking each span and making the tree hard to read.

However, a trace can still be incomplete due to:

- A library not instrumenting an operation.
- Context lost across async boundaries, proxies, or queues.
- A component not supporting or honoring the same format.
- Exporter, queue, network, or Agent errors.
- Protective limits at one hop.
- Subsequent span selection or retention policies.

A selected trace is not a guarantee that every span across every service will appear and be retained for the same duration.

### Do not manually edit IDs or sampling headers to force results

Use supported sampler and propagation mechanisms. Setting static headers or copying context from a previous request can create invalid relationships rather than genuinely increasing coverage.

When testing is needed, use a lab flow and check the actual structure and state at the relevant hops.

## 7. SDK rules: purposeful rates with clear scope

A supported sampling rule can select a rate for traces matching conditions. Available conditions and precedence order depend on the tracer.

Illustrative example for a Datadog tracer supporting the corresponding syntax:

```text
DD_TRACE_SAMPLING_RULES=[{"service":"checkout-api","sample_rate":0.2}]
```

The configuration intent is to sample at a rate of 0.2 for the service scope per the tracer's rule semantics. This is not a universal configuration for all SDKs or languages.

Before using on a real system, verify version documentation, decision placement, rule order, handling of remote decisions, and other limits. The JSON string must be passed properly through the shell or deployment tool; do not add escape characters from another layer without checking.

### A 0.2 rate does not mean keeping strictly one out of every five requests

In a random sampling model or a decision mechanism with corresponding properties, the number is an expectation over the matching set. A small interval can have counts differing from the expectation.

For example, 100 traces with a 0.2 selection probability have an expected value of 20 traces, without guaranteeing exactly 20 are observed in a single trial. Datasets using deterministic selection by ID still must be understood according to the algorithm in use.

### Rules need a reason

Document why a group needs that rate: low traffic but critical, high error diversity, or a time-boxed investigation. Do not copy the same rate to every service just to make configs look uniform.

## 8. Sampling rate differs from rate limit

A sampling rate controls the fraction selected by a rule. A rate limit caps throughput by a specific unit and scope.

An illustrative model:

```text
1,000 eligible traces per second.
Target rate: 20%.
Expectation before limit: about 200 traces/second.
Assumed cap for the same stream: 50 traces/second.
```

If the implementation applies that cap after selection and all assumptions hold, output cannot be inferred solely from 20% while ignoring the 50 level. The effective rate can be lower.

This is an explanatory model, not a default formula or ordering for every Datadog tracer.

### Know the limit's unit

A limit may apply to traces, spans, bytes, export requests, or another unit. The scope may be a single process, an Agent, or a configured group.

Five instances each having a cap do not automatically equal a service-wide cap of that same number. When scaling, total capacity and volume can change.

Do not take a variable name or a default number from another language as the budget for the whole system.

## 9. Trace Agent and sampling feedback

In supported Datadog tracer flows, the Agent can participate in decisions or provide rate information for tracers to use under priority sampling mechanisms and related configurations.

This is conditional coordination, not a rule that the Agent always overrides every user decision at the source.

Distinguish between:

```text
Sampling decisions coordinated by design.

Protective limits when the Agent is under pressure.

Data lost due to errors or exceeding queue capacity.
```

All three can make ingested volume lower than actual operations, yet they have different quality implications.

### Overload loss is not successful sampling optimization

An intentional sampling policy has an understood scope and coverage level. Unexpected drops due to queues or resources can be biased by bursts, payload size, or source.

Do not use reduced ingestion due to Agent errors as evidence of achieving designed savings.

### The Agent is not a tail sampler that knows every outcome

Do not assume the Trace Agent always buffers every span of an entire trace, waits for all services to finish, and then selects based on the final error.

A rule applied early cannot reliably depend on an error that has not yet occurred downstream. If you need the ability to select based on later outcomes, you must verify a model supporting that need along with its own limits and costs.

## 10. Protective limits must be read separately

At the Agent hop, check the version's capabilities regarding:

- Intake and processing throughput.
- Queues or buffers and policies when full.
- Rejected or dropped data by reason.
- Parse, payload, or size errors.
- CPU, RAM, and forwarding path resources.
- Endpoint, authentication, proxy, or TLS errors.

Internal metric names and parameters must match the deployed version. This lesson does not give a single universal pair of limit settings for all Agents.

If a destination fails, data may wait or retry according to pipeline limits. Do not treat the Agent as an infinite store where every trace is eventually backfilled.

### Every change must state its target clearly

Increasing Agent capacity can help when the collector is the bottleneck. Reducing sampling at the SDK can reduce exported data per supported mechanisms. Fixing the endpoint resolves routing errors.

These three actions do not substitute for one another. Do not change rates to mask a wrong API key or expand every buffer before knowing which hop is filling up.

## 11. Per service: measure span volume instead of only requests

Suppose within the same window there are two request groups, each generating a known and fixed number of spans by assumption:

| Group | Requests/second | Spans per request | Spans generated/second |
| --- | --- | --- | --- |
| Read-order route | 500 | 4 | 2,000 |
| Create-order route | 100 | 30 | 3,000 |

The create-order route has fewer requests yet generates more spans. Looking only at request rate is insufficient to pick where volume-reduction potential lies.

If a trace sampling decision with an assumed 20% rate is used, with no other limits or data loss, the corresponding expectations are:

```text
Read-order: 2,000 × 0.2 = 400 spans/second.
Create-order: 3,000 × 0.2 = 600 spans/second.
Total: about 1,000 spans/second.
```

The calculation must explicitly state that all spans of a trace are kept under the assumed model. In reality, multiple services, trace chunks, variable span counts, and separate policies can yield different results.

### Bytes can differ from span-count ratios

Spans with many attributes or large stack traces can vary in size. Reducing span count by 50% does not automatically guarantee ingested bytes drop by exactly 50%.

Measure in the units provided by the product and usage tools. Do not infer billing solely from a spreadsheet multiplying requests by spans.

## 12. Avoid multiplying rates across all services by guesswork

A common reasoning error is setting 20% on gateway, checkout, and payment and then computing:

```text
0.2 × 0.2 × 0.2 = 0.008.
```

That formula only fits a model of three truly independent sequential selections occurring on the same unit. A trace sampling flow with propagated decisions is not automatically such a model.

Conversely, there is also no guarantee of only a single decision across every boundary in a mixed system. A service with lost context may start a new trace, another SDK may apply its own sampler, or a limit may drop data outside the initial decision.

Draw the real decision points and verify on lab requests. Do not deduce solely from the number of services or files containing the same configuration variable.

### The caller may be the place where the policy must change

If payment receives most of its data from traces starting at checkout, changing a rule only at payment might not achieve the desired goal.

You must identify roots/entry points, payment's independent origins, and interacting policies. Measure volume per service to evaluate impact, but make edits at the effective control point.

## 13. Prioritize by investigative value

A policy table may distinguish:

| Workload group | Operational question | Direction to evaluate |
| --- | --- | --- |
| High volume, fairly repetitive behavior | Need samples to understand dependencies and variance | Representative rate paired with aggregate metrics |
| Low volume, critical tasks | Losing a sample may make re-investigation hard | Higher coverage within capacity and budget |
| Investigating a regression | Need fresh data within a clear window | Time-boxed increase with explicit scope and stop conditions |
| Simple health checks | Is every trace needed or is another signal enough? | Reduce detail via supported mechanisms without losing necessary health checks |
| Payloads or unauthorized data | Must be handled before the proper boundary | Reducing sampling is not a sufficient data protection mechanism |

This is guidance, not recommended rate numbers.

### Do not keep only anomalies and treat them as the full distribution

A set prioritizing errors or slow requests is useful for investigation but skewed when calculating error rates and percentiles across all requests.

Use metrics or statistics with an appropriate contract for global questions. Do not divide found error traces by all retained traces and assume that is the service's error rate.

## 14. Error rules and span sampling must be separated

An error is only known after the operation executes. If a trace is decided not to be exported early on, post-ingestion retention rules cannot see a span that never arrived.

Some tracers or pipelines can selectively keep individual spans based on supported conditions. That can help retain evidence of an operation, but must not be assumed equivalent to keeping the entire distributed trace.

Before relying on that capability, verify:

- When is the condition evaluated?
- Does it select traces or spans?
- Are other spans with the same context still sent?
- Are there separate limits and sampling?
- How do searchability and usage differ?

This lesson focuses on ingestion at the SDK, Agent, and per-service levels. Supplementary mechanisms must be designed separately if goals require them, without treating them as a guarantee that every error will always have full context.

## 15. Verify effective configuration

Gather non-secret information:

```text
Configuration source: file, environment variable, or central management.
The right process receives the configuration.
The version supports the options.
Matching rules and their order.
Remote context and propagation.
Rate limits or other limits that may apply.
Agent address, site, and organization of the data path.
```

If you change a variable in a shell, a running JVM or service does not automatically reload all options. Some changes require a restart or rollout per actual mechanics; dynamic updates, if supported, also have their own conditions.

Do not put secrets in commands or print the entire environment for debugging. Use references and only the non-secret configuration parts needed.

### Centralized and local configurations can interact

If the product supports remote management, check permissions, connectivity, versions, and precedence rules. A value saved in the UI does not itself prove every instance received it.

During a rollout, multiple versions or policies may coexist. Record the scope applied rather than claiming the whole service changed after a single pod updated.

## 16. Test a small change before expanding

A test design includes:

1. Select an appropriate lab service or entry point.
2. Record baseline under the same load, source count, and time window.
3. Confirm instrumented operations and typical span counts.
4. Change one control mechanism within a clear scope.
5. Generate small load or representative workload within authorized scope.
6. Verify actual rule matching, remote decisions, and other limits.
7. Compare ingestion volume by service and provided units.
8. Open several traces to verify context remains sufficient for investigation questions.
9. Measure application resources, Agent resources, export errors, and latency.
10. Record impact and next decision.

Do not inspect a single request and demand counts match the percentage. A small set confirms paths and rules; evaluating rates also requires a representative sample and understanding variance.

### Do not create IDs as metric tags for reconciliation

If markers are needed, use permitted lab attributes on logs or spans. Do not attach per-request IDs to every test metric, because the test itself can create high cardinality.

## 17. Indicators to inspect before and after

| Group | Question |
| --- | --- |
| Workload | Are actual requests, jobs, or messages comparable? |
| Instrumentation | Did spans per unit of work or span types change? |
| Ingestion | How did volume change by service, source, and time? |
| Sampling reasons | Which mechanisms are making decisions, per available telemetry? |
| Pipeline errors | Are there drops, queue issues, export errors, or forwarder errors? |
| Investigation | Can necessary samples and context still be found? |
| Resources | How did CPU, RAM, network, and application/Agent latency change? |
| Usage | By which exact product units are data and costs measured? |

Metric names, screens, and reason classifications must follow available capabilities. Do not build dashboards with a guessed internal name from a conceptual table.

Reduced ingestion during the loss of an Agent group is not proof of a successful sampling policy. Keep coverage and freshness in the check.

## 18. Handling unexpected results

| Symptom | Direction to check |
| --- | --- |
| Rule changed but ingestion barely changed | Rule does not match entry point, config not picked up, workload changed, or another limit is deciding |
| Only downstream service lacks data | Propagation, separate SDK config, export error, or limits at the relevant Agent |
| Traces split after change | Context format, scope, trust boundaries, and sampler interaction |
| Volume dropped more sharply than expected | Rate limit, queue, drops, lost source, or multiple independent decisions actually exist |
| Application overhead barely decreased | Instrumentation still works before export; measure the right component |
| Indexed set decreased but ingest did not | Retention downstream of intake was changed |
| More spans despite steady requests | Added instrumentation, retries, loops, or changed dependency call counts |
| Scaling instances changes volume | Per-process limits, Agent topology, and traffic mix |

Do not raise all rates to 100% to mask a propagation error. Do not lower rates to mask a full queue without understanding impact if coverage goals still need to be met.

Choose actions based on the hop with evidence.

## 19. Temporary policies need an end condition

An investigation may require increasing data volume in a small scope. Record:

```text
Reason for increase.
Applicable service, entry point, resource, or environment per supported capabilities.
Understood budget and limits.
Owner.
End time or stop condition.
Evidence to collect.
Post-completion configuration.
```

If scheduling an actual change time, use the organization's change management system to execute it; a note does not revert configuration automatically.

When returning to baseline, confirm affected instances updated and downstream still has data meeting goals. Previously ingested data remains subject to its own retention policy and is not automatically deleted when the rate is lowered.

## 20. Ingestion control contract template

```text
Service / env / owner:
Runtime, tracer, and version:
Entry point or root source:
Relevant downstream services:

Investigation questions to preserve:
Representative workload and span/byte count:
SDK rate or rules:
Rule matching, precedence, and remote decisions:
Per-process limits if any:

Trace Agent role and configuration:
Queues, errors, and protective limits:
Management source and rollout method:
Post-ingestion retention policy, recorded separately:

Baseline and test scope:
Ingestion results by service:
Trace context and investigation sample evidence:
Resource impact:
Evaluated usage:
Coverage limits:
End or review condition:
```

This template is a design document, not tracer YAML or JSON configuration. Do not put API keys or credentials into the record.

## 21. Thought exercise

`Checkout` receives context from `gateway` and calls `payment`. The team sets a 20% rule on all three services, thinking only 0.8% of traces remain by multiplication. Then they lower a retention filter, see indexed spans drop, and conclude ingestion volume decreased. At the same time, an Agent reports drops due to overload.

Answer the following:

1. Which decision points and propagation must be verified before multiplying rates?
2. On which span or entry point must `checkout`'s service rule be checked according to the actual tracer?
3. Does lowering retention prove lower ingestion?
4. How do unexpected drops differ from an intentional sampling policy?
5. Why is incoming request count insufficient to estimate trace bytes?
6. What must be checked if a cap is applied per process and the instance count increases?
7. What data confirms investigative capability still meets requirements after the change?
8. Which factors should a small experiment keep equivalent before and after?

A satisfactory response separates instrumentation, sampling decisions, protective limits, ingestion, and retention; and does not use a single reduction number to conclude all goals were achieved.

## 22. Self-check

1. What four different goals are reducing generated data, data sent to the Agent, ingested data, and indexed data?
2. In which control responsibilities do the SDK/tracer and Trace Agent differ?
3. Why can a policy at the entry point affect downstream?
4. How does a sampling rate differ from a rate limit in semantics and units?
5. When must rates on individual services not be multiplied as independent selections?
6. Why can the Agent neither recover spans it never received nor automatically know all future outcomes?
7. How does selecting a single span via supported mechanisms differ from keeping the whole trace?
8. What evidence is needed to distinguish intentional reduction from unexpected data loss?
9. When temporarily increasing sampling, how must scope, cost, and end conditions be managed?

Answer using a concrete request flow, decision points, and actual ingestion data. Ingestion control is valuable when collected volume fits the budget and operations teams still know clearly which evidence remains usable to understand the system.
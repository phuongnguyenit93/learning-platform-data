# Adding Log Probes, Metric Probes, and Span Probes When Supported

When existing logs, metrics, and traces cannot fully explain a bug, you may need extra visibility right at a specific point in running code. Probes let you collect targeted information at that location in Datadog-supported environments instead of immediately adding debug code and redeploying.

The key is choosing the right data type, right scope, and right lifecycle. A logpoint helps inspect concrete state; a metric measures frequency or values; a span reveals duration and trace relationships. They do not replace one another and do not automatically share identical capabilities across every runtime.

## 1. Understanding Naming in Current Interfaces

Across documentation or UI versions, you may encounter "log probe," "logpoint," "metric probe," or "dynamic instrumentation." In this lesson, "probe" is the general term for a dynamically configured telemetry collection point.

Datadog currently distinguishes:

| Need | Corresponding Product Capability |
| --- | --- |
| Capture logs or variable snapshots for investigation | Logpoints in Live Debugger |
| Generate a metric from a code location | Dynamic Instrumentation metric |
| Create a span wrapping a supported operation | Dynamic Instrumentation span |
| Add a tag to an existing span | Dynamic Instrumentation span tag |

Live Debugger and Dynamic Instrumentation share an underlying instrumentation platform but have different lifecycles. Logpoints inside a Debug Session can auto-expire; dynamic metrics/spans/tags persist until disabled. [Dynamic Instrumentation Documentation](https://docs.datadoghq.com/tracing/trace_collection/dynamic_instrumentation/).

Do not look for an item literally named "Log probe" in a newer UI and conclude the service is unsupported merely because feature names evolved. Conversely, do not apply instructions from an older UI or different runtime verbatim to every environment.

## 2. Start From an Unproven Question

For example, `orders-api` has slow pricing requests, yet traces only show total time inside the service. The team suspects a fallback branch is firing more often after a release.

Three questions lead to three observation methods:

| Question | Appropriate Data Type |
| --- | --- |
| What classified inputs does the fallback branch receive? | Logpoint with selected message/variables |
| How often does fallback execute under current traffic? | Count metric at the right boundary |
| How long does the pricing step take inside the request? | Dynamic span around a supported method |

Do not turn on all three just to "have more data." Pick the smallest observation point capable of confirming or refuting the hypothesis. If an existing span merely lacks a classification attribute, adding a span tag may suffice without creating a new span.

Write down expected outcomes beforehand: what data would shift the investigation's direction, and when evidence is sufficient to stop the probe.

## 3. Check Support Before Configuring

Probe capability depends on the combination of:

```text
Datadog site and account permissions
Language/runtime and SDK version
Datadog Agent and Remote Configuration
Service/environment enablement mechanism
Probe type and code location
Symbol/source metadata of the running artifact
```

Do not assume "we already have APM so every probe works." A runtime may support method instrumentation without supporting corresponding file/line targets, or a capability may be limited or in preview.

For Live Debugger, verify requirements for the exact language, log delivery pipeline, and Debug Session read/write permissions. For Dynamic Instrumentation, verify instrumentation management permissions and environment scope. Valid UI configuration is insufficient if the Agent does not receive Remote Configuration or the SDK lacks support.

If manually enabling for a Java service per applicable SDK guidance, settings might include:

```text
DD_SERVICE=orders-api
DD_ENV=staging
DD_VERSION=2.7.1
DD_DYNAMIC_INSTRUMENTATION_ENABLED=true
```

This is only an illustrative partial declaration for a supported runtime, not a substitute for full Agent/SDK/permission setup. Some versions support in-app enablement in Datadog; some manual paths require an initial restart/rollout. "Adding probes without redeploying" assumes the baseline platform is already ready.

## 4. Select the Right Artifact, Method, and Location

A probe with the right class name pointing at the wrong version may fail to install or observe the wrong code. Before adding:

| Detail | How to Verify |
| --- | --- |
| `service`/`env`/`version` | Exact group of processes experiencing the issue |
| Repository/commit | Matches deployed artifact |
| Class/module and method | Exact name, overload/signature if needed |
| File/line | Use only when runtime and artifact support it, with line matching deployed build |
| Entry/exit/line scope | Do the variables you want to read exist at that point? |

Source Code Integration helps pick locations and inspect matching code. Without source view, you still need reliable artifact/symbol details; never use line numbers from a development branch to place a probe on an older production version.

Example code contract used in this lesson:

```java
QuoteResult calculateQuote(List<LineItem> items, String channel)
```

Assume:

- `channel` is a controlled label such as `web`, `mobile`, `other`.
- `QuoteResult` has fields `fallbackUsed`, `itemCount`, and `outcome`.
- The method is synchronous in this example.

Those fields are hypothetical application data, not auto-generated Datadog attributes.

## 5. The Expression Language Is Not an Arbitrary Java Runner

Probes use a dedicated expression language to read context and define conditions/values. Never treat it as a place to call arbitrary application methods or run scripts that mutate state.

Conceptual examples:

```text
len(items)
channel == "web"
@return != null
@return.fallbackUsed == true
```

`@return` and `@duration` are meaningful only at supported locations/contexts, typically method exit. Metric expressions must produce numbers; conditions must evaluate to Boolean. Message templates embed expressions in curly braces per product syntax. [Expression Language Documentation](https://docs.datadoghq.com/tracing/trace_collection/dynamic_instrumentation/expression-language/).

Do not replace `len(items)` with `items.size()` simply because the application is written in Java. Likewise, do not invent arithmetic expressions or native syntax unsupported by the active expression language.

Distinguish:

| Status | Meaning |
| --- | --- |
| Condition false | Data was not emitted because the condition did not match |
| Evaluation error | Expression could not be read/evaluated in context |
| Redacted/missing/truncated | Value was masked or capped by policy/capture limits |
| No execution | Code never reached the probe point |

Do not interpret all four as "variable was null" or "branch never executed."

## 6. Log Probe / Logpoint: Targeted State Inspection

Use a logpoint when you need several samples to understand data or execution branches. In the pricing example, select method exit if the runtime supports it and you need the return result.

Illustrative message design:

```text
quote outcome={@return.outcome} fallback={@return.fallbackUsed} items={@return.itemCount} channel={channel}
```

Illustrative condition for a supported runtime:

```text
@return != null && @return.fallbackUsed == true
```

This message is valid only if those fields exist in real context and output is not unexpectedly blocked by redaction/capture limits. Check evaluation errors rather than assuming the template works for every return value type.

Live Debugger workflow:

1. Create a Debug Session for the right `service`/`environment`.
2. Select the code location matching the artifact.
3. Define a concise message and appropriate condition.
4. Enable variable capture only if needed when the message alone is insufficient.
5. Apply, wait for instrumentation confirmation, and run a test case.
6. Inspect log events in the session or Logs Explorer per configured ingest/index path.

Logpoints do not halt the application like traditional breakpoints. Still, capturing/evaluating/serializing/uploading is runtime work that must be managed. Live Debugger enforces different limits for logpoints with variable snapshots versus message-only logpoints; rate-limited data must not be treated as an exact counter of every invocation. [Live Debugger Documentation](https://docs.datadoghq.com/tracing/live_debugger/).

## 7. Pick Specific Variables Instead of Capturing Whole Object Graphs

A few categorical or numeric values often suffice to answer a hypothesis:

| Worth Considering | Why |
| --- | --- |
| `itemCount` | Workload size without full payload |
| `fallbackUsed` | Execution branch taken |
| `outcome` from defined enum/set | Operation result |
| `channel` with bounded values | Useful business grouping |

Capturing an entire order, customer, or request object can pull in tokens, personal data, large payloads, and irrelevant fields. Depth/size limits or redaction can also leave snapshots partial, so never treat a snapshot as a complete application state dump.

Datadog provides scrubbing for logs and variable snapshots. Apply appropriate collection policies and inspect real output; never assume built-in redaction recognizes every sensitive value regardless of arbitrary field names. [Live Debugger Sensitive Data Scrubbing Documentation](https://docs.datadoghq.com/tracing/live_debugger/sensitive-data-scrubbing/).

Do not carve out redaction exceptions just so a template prints a poorly understood field. First check whether the question can be answered with counts, Booleans, or safer categories.

## 8. Metric Probe: Counting or Measuring Values at Code Points

Metrics fit when you need trends/frequencies rather than individual samples. Choose the metric type by semantics:

| Type | Example Need | How to Read |
| --- | --- | --- |
| Count | How often the fallback branch runs | Counts events at the exact instrumented point |
| Gauge | A recorded state value | Latest value per series and aggregation method |
| Histogram | Distribution of item counts or duration | Distribution analysis per actual metric semantics |

Example creating a histogram for item count at method entry:

```text
Logical name: orders.quote.item_count
Metric expression: len(items)
Location: calculateQuote entry
Scope: service=orders-api, env=staging, version=2.7.1
```

Datadog applies a prefix to dynamic metrics, currently documented as `dynamic.instrumentation.metric.probe.`. Verify the resulting metric name after creation so you do not duplicate the prefix accidentally. [Creating Dynamic Metrics Guide](https://docs.datadoghq.com/tracing/trace_collection/dynamic_instrumentation/#creating-dynamic-metrics).

To count fallbacks, pick a line inside that branch if the runtime supports line instrumentation, or a dedicated method that genuinely represents fallback execution. Never put a count at the entry of every quote and name it `"fallback count"`. Metric names do not change which executions get counted.

If measuring duration with `@duration`, verify exit context and the unit returned by the expression; do not multiply/divide with unsupported arithmetic syntax. Configure metric units and dashboard formulas to match real values.

## 9. Metric Probes Do Not Share Log Capture Rate Limits

A critical note in current Dynamic Instrumentation documentation: metric instrumentations execute on every matching invocation and are not rate-limited like logpoints with capture.

Consequently, a probe placed on a very hot method evaluates constantly even though metric data points are aggregated. For example:

```text
5,000 calls/sec/instance
24 instances matching scope
→ ~120,000 metric probe executions per second
```

This models code traversal frequency, not the number of metric points shipped to the backend. Never use visible log snapshot counts to estimate how often a metric probe executes.

Instrumentations can apply across every instance matching the configured `service`/`environment`/`version`. Never assume selecting a service targets only a single instance. For small trials, use `version`/`environment` scoping actually supported by the tool and know how many instances match.

Keep metric names and tags stable. Never put order IDs, request IDs, or unbounded dynamic values into metric names or tags. Replacing logs with metrics helps only when series and tag value cardinality remain controlled.

## 10. Span Probe: Clarifying a Timing Boundary

Use a dynamic span when you need to see a supported method as a distinct step inside a trace. For instance, `calculateQuote` sits between HTTP entry and dependencies without a clear business boundary yet.

Desired trace tree:

```text
HTTP POST /orders
└─ calculateQuote                 ← dynamic span on method
   ├─ HTTP pricing-provider       ← auto instrumentation if present
   └─ SQL lookup                  ← auto instrumentation if present
```

Workflow:

1. Select Span in Dynamic Instrumentation.
2. Select `service`, `environment`, `version`, and a supported method/location.
3. Apply and check instrumentation delivery/installation status.
4. Generate new requests passing through that method.
5. Open the trace to inspect parent/child structure and duration.
6. Run a controlled error case to verify exception capture per runtime capabilities.

Dynamic spans measure the boundary supported by instrumentation. For methods returning futures or publishers, do not assume method duration equals total async completion time. Check the feature/SDK async contract before treating that number as end-to-end latency.

If the same method already has `@Trace`, an OpenTelemetry custom span, or another instrumentation, avoid creating duplicate spans with identical semantics. Adding a probe must fill an observability gap, not clutter traces and make them harder to read.

## 11. Span Probes and Span Tag Probes Serve Two Different Goals

If you only need to classify by `fallbackUsed`, you can attach a dynamic span tag to an existing span instead of adding a new span.

| Option | When Appropriate |
| --- | --- |
| Dynamic span | Need an added timing boundary for an operation |
| Dynamic span tag | Need metadata on an existing span |

Datadog lets you attach tags to either the active span or the service entry span in supported scenarios. Pick the target intentionally:

```text
Tag: orders.fallback_used
Logical value: fallbackUsed result in valid context
Target: span that needs searching/grouping per investigation needs
```

If the tag sits on a child span, queries targeting the entry span will not automatically carry that attribute. Conversely, attaching a tag to the service entry span helps locate requests, but requires ensuring its semantics hold true for the entire request.

Created spans or tagged spans are not necessarily indexed for retention as separate searchable objects. Searching Live/ingested data differs from searching indexed history. Verify both tag placement and dataset before concluding a probe failed.

## 12. Distinguish Config Created, Installed, and Emitting Data

Saving successfully in the UI is only the start of the chain:

```text
Configuration created
    ↓ Remote Configuration / supported delivery path
SDK receives configuration
    ↓ checks location, symbols, and instrumentability
Instrumentation installed or reports error
    ↓ code actually executes and condition matches
Telemetry emitted
    ↓ upload / ingest / index
Operator finds results
```

Steps take time and can vary across instances. Watch product-provided diagnostics/status; never claim "captured" just because a probe ID exists.

When data is missing, check in sequence:

| Layer | Question |
| --- | --- |
| Target | Are `service`/`env`/`version` and artifact exact? |
| Delivery | Did Agent/SDK receive the configuration? |
| Install | Is the method/line instrumentable, or what error occurred? |
| Execution | Is traffic hitting that branch? |
| Expression | Did condition match, or were there evaluation errors? |
| Capture | Was the value redacted, capped, or out of scope? |
| Transport | Did telemetry reach the backend? |
| Search | Are source, timeframe, index, or retention settings right? |

A probe on a rare branch may be properly installed yet silent. Before relaxing capture rules, prove the branch executed using an appropriate signal.

## 13. Reading Logs, Metrics, and Spans Together

Example after deploying a test build:

| Data | Illustrative Observation | What It Helps Answer |
| --- | --- | --- |
| Conditional logpoint | Several fallback cases show high `itemCount` | Input shape across observed samples |
| Count metric on fallback branch | Frequency rises during comparable-load window | Whether the branch genuinely executes more often |
| Dynamic span | `calculateQuote` duration increases when fallback runs | Relevant timing boundary |
| Dependency spans | Provider shows timeouts or multiple calls | Evidence for deeper cause investigation |

Do not treat the proportion of captured logpoints as the traffic-wide fallback ratio because logpoints can be rate-limited and conditional. Do not sum parent and child span durations to calculate request latency.

To compute fallback ratio:

```text
Fallback ratio = fallback operations from an accurate counting source
                 / quote operations in the same scope and window
```

Check whether each quote can trigger fallback multiple times. With retries, a numerator of "fallback call count" differs in unit from "quotes that used fallback"; adjust where you count or rename the metric.

Each probe adds one type of evidence. Root cause still needs verification via call paths, data, and code logic—not merely three charts rising together.

## 14. Managing Overhead, Volume, and Probe Lifespan

A non-breaking probe still incurs costs: evaluating conditions, reading fields, serializing data, generating telemetry, and shipping it. Before scaling up, measure CPU/memory/latency alongside data volume on representative workloads.

A simple log volume estimate using the actual post-limit emission rate:

```text
Volume ≈ log events/sec × average event size × duration
```

Do not treat this as a billing invoice or exact ingested byte count; metadata, encoding, compression, and pipelines vary. For metrics, watch cardinality too; for spans, watch call counts, metadata size, and retention.

Write down a short operational contract:

```text
Goal and hypothesis
Service/env/version and code location
Probe type and permitted capture data
Owner
Start time and review checkpoint
Stop conditions
Disable method and verification of stopping
```

Writing a stop time in documentation does not mean the tool enforces a TTL on every instrumentation type. Live Debugger sessions have their own expiration; dynamic metrics/spans/tags must be explicitly disabled or lifecycle-managed.

## 15. End-to-End Walkthrough: From Hypothesis to Probe Removal

Hypothesis: version `2.7.1` falls back more often because item lists exceed a condition not described by current logs.

### Phase 1: Prove the Branch and State

Place a logpoint at the right location, recording only `outcome`, `fallbackUsed`, and `itemCount`. Scope to the target `version`/`environment` and add a condition for the investigated case if supported. Verify symbols, evaluation, and redaction using synthetic data.

### Phase 2: Measure Frequency

If an accurate rate is needed, add a count metric at a semantically clear point. Compare against total quotes in the same scope, accounting for retries and repeated method calls.

### Phase 3: Isolate Latency

If it is still unclear which step takes time, add a span on an uninstrumented method boundary. Open traces to inspect internal work and dependencies; do not alter service-wide sampling just to find one test run more easily.

### Phase 4: Confirm and Retain Needed Observability

Once code and data confirm the cause, deploy a fix through standard workflows. If the instrumentation provides lasting value, consider promoting it to managed code/config instrumentation instead of leaving an unowned temporary probe behind.

### Phase 5: Stop Collection and Re-Verify

Disable unneeded logpoints/sessions and dynamic instrumentations. Confirm instances applied the change and stopped emitting new unwanted telemetry. Historical data may still show per retention; do not mistake it for an active probe.

## 16. Handling Limitations Instead of Forcing One Approach Everywhere

| Limitation Encountered | How to Handle |
| --- | --- |
| Line instrumentation unsupported | Pick a supported method or instrument in code |
| Local variable unavailable at location | Use a scoped parameter/field/return or move location |
| Expression language blocks method calls | Use valid fields and built-in expressions rather than arbitrary execution |
| Specific condition unsupported | Narrow targets via supported mechanisms or use another instrumentation approach |
| Async lifecycle poorly represented | Use supported integration or code instrumentation tracking completion |
| Site/runtime unsupported yet | Use existing logs/metrics/traces and add instrumentation via code workflow |
| Probe installed on too many instances | Review actual scope and matching instance count before expanding |
| Metric probe burdens a hot method | Pick a different measurement point or add a stable managed counter |

"No redeploy" is an advantage when platform and use case fit. It is not a rule to uphold at all costs when a small code change offers clearer semantics and a cleaner lifecycle.

## 17. Common Pitfalls

| Mistake | How to Re-Check |
| --- | --- |
| Having APM means all probes work | Check runtime/site/SDK/Agent and probe type |
| Saving a probe successfully means data is flowing | Check delivery, install, execution, and ingest |
| Condition emitted nothing so variable is null | Check evaluation errors, scope, and traffic |
| Capturing everything is fastest | Select minimal values answering the hypothesis |
| Built-in redaction guarantees safety for all data | Check schema, fields, and actual policies |
| Metric probes share snapshot rate limits | Read invocation and rate-limit semantics per type |
| Gauge instead of total counter | Match metric type to the question |
| Method entry count equals request count | One request may call multiple times or retry |
| Creating a new span just to add a tag | Use a span tag when a boundary already exists |
| Tag on child span appears on entry span automatically | Check tag target and query target |
| Future-returning method measures full async job | Check supported completion lifecycle |
| Temporary probe auto-expires without lifecycle management | Distinguish Debug Sessions from long-lived dynamic instrumentation |

## 18. Hands-On Exercise

In a supported test environment, pick a business method with parameters, a return value, and a clear fallback branch.

Steps:

1. State the question to answer and the runtime's actual probe capabilities.
2. Verify `service`/`env`/`version`, source/commit, and method/location.
3. Create a logpoint recording only necessary classification fields.
4. Test condition match, non-match, and a controlled expression evaluation error.
5. Create an appropriate metric, explaining its unit and execution frequency.
6. Create a span or span tag if it adds missing information.
7. Run a bounded workload and correlate logs, metrics, and traces with known input data.
8. Measure overhead/volume in the test scope and confirm no unintended data leaked.
9. Record conclusions and move any long-term observability into managed workflows if needed.
10. Disable temporary probes and verify no further new telemetry emits.

The exercise succeeds when you can state which probe answered which question, where it was applied, what limits apply to observed data, and confirm additional collection has been stopped or placed under clear lifecycle ownership.
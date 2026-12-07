# Investigating traces with lost context, missing spans, and unexpected sampling

A request traverses multiple services yet only a fragment of the trace appears in Datadog because context failed to propagate, instrumentation failed to create enough spans, data was dropped in transit, or only part of the data remains queryable. These causes produce similar symptoms, yet their fixes live at different layers.

The goal of an investigation is to pinpoint the exact boundary where the break occurs: before span creation, during context handoff, on span completion and export, during ingestion selection, or when searching retained data. You do not need to raise sampling system-wide to begin. You need a repeatable test flow with explicit expectations and evidence at every checkpoint.

This lesson frames tracing within application and infrastructure observability: linking errors or latency to the right services, correlating with logs and metrics, and keeping collection volume controlled. Examples represent investigative models; exact settings and support depend on your SDK, Agent, and deployed versions.

## 1. Distinguish four symptoms often lumped together as "missing traces"

| Symptom | What is known | What to inspect next |
| --- | --- | --- |
| One request splits into two traces | Both sides emit data | Propagation, parent assignment, and trace-start policy |
| One trace lacks expected operations | Partial structure exists | Instrumentation, span lifecycle, and delivery path |
| Request has logs, no trace found | Business logic ran | Were spans created, sampling, and search mode |
| Kept rate or volume differs from config | Received data differs from expectation | Decision point, rate limiters, rules, and denominator |

A trace missing spans does not automatically prove lost context. If downstream linked the right Trace ID yet its exporter dropped data, changing the propagator will not fix the problem.

Conversely, two services both shipping spans successfully under different Trace IDs still constitute a linking bug if design requires one continuous trace. Raising retention will not reconstruct parent–child links that were never created.

Before editing anything, write a concrete description: "For a lab request from A to B over HTTP, B creates an entry span with a different Trace ID than A; this started after upgrading the HTTP client." This pinpoints the right boundary immediately.

## 2. Map the business flow and telemetry paths separately

Hypothetical business flow:

```text
Client → A: checkout → B: payment → database
                    → queue → C: fulfillment
```

Telemetry paths may differ:

```text
A + Datadog SDK → Agent A → Datadog intake
B + Datadog SDK → Agent B → Datadog intake
C + OTel SDK → Collector → exporter → Datadog intake
```

Do not assume every service uses the same SDK, propagator, or sampling policy. During instrumentation migrations, adjacent services can use entirely different intake paths.

Record on the map:

- Transport at each boundary: HTTP, RPC, queue, or local async task.
- SDK, version, and active framework/client libraries.
- Inject/extract points or in-process context handoff points.
- Agent/Collector and target endpoints.
- Points authorized to make sampling decisions.
- Span completion and flush points.

Investigate the request path and span delivery path in parallel. Service A successfully calling B does not prove B exported traces successfully. Agent A being healthy does not prove C's path through its Collector is healthy.

## 3. Pick a test with explicit structural expectations

Use a repeatable lab endpoint or workflow. Before running, define at minimum:

```text
Business path: A → B → database
Expectation: entry A, client A→B, entry B, database operation
Scope: env:lab, recorded versions
Time: UTC interval with start and end
Reference: known success or error request at source
Sampling: active policy within test scope
```

Do not expect every internal method to produce a span. Auto-instrumentation only covers supported integrations and versions; expected spans must align with operations you actually intend to observe.

Pick a simple synchronous path before introducing queues, retries, or fan-out. Once the simple path passes, expand one boundary at a time. This prevents confusing one basic context bug with multiple variants of the same failure.

If adding a marker to locate test runs, use a bounded environment-appropriate value such as `test_case:context_boundary`. Never embed payloads or user data inside spans to identify tests.

## 4. Gather evidence before changing configuration

For each test run, record required values:

| Checkpoint | Evidence |
| --- | --- |
| A before calling B | Trace ID, active span, context about to be injected |
| Request actually leaving A | Tracing header format or carrier |
| Before B processes request | Carrier actually received by B |
| B after extract | Trace ID, parent context, and entry span |
| Upon completion | Did span finish and enter writer/exporter? |
| Agent/Collector | Receipt, processing, send errors, or drops in same window |
| Datadog | Which trace/spans are found, in which mode and scope |

Capture only context needed for investigation; do not dump full HTTP headers or message payloads. A scoped table of IDs is usually enough to verify linkage.

Separate observations from hypotheses. "Header present leaving A, absent arriving at B" is boundary evidence. "Gateway stripped headers" requires checking before and after the gateway to confirm.

Record timestamps and versions. Debug output from a replaced pod does not represent the configuration of the pod serving your new test run.

## 5. Check Trace ID, Span ID, and Parent ID

In a continuous trace over HTTP:

```text
A entry:       trace=T, span=a1
A client A→B:  trace=T, span=a2, parent=a1
B entry:       trace=T, span=b1, parent=a2
B database:    trace=T, span=b2, parent=b1
```

Symbols here are illustrative names, not valid IDs for ingestion. When client span `a2` exists, context injected into the request should represent that span; B's entry span links to `a2`.

Two distinct checks:

1. Does Trace ID remain continuous per design?
2. Does Parent ID point to the expected parent span?

Matching Trace IDs with wrong Parent IDs still produces confusing structures. Different Trace IDs may not be a bug if a boundary intentionally starts a new trace linked via span links. Verify the intended design first.

Do not compare IDs by glancing at the first few characters. Verify encoding and bit width. One log printing decimal IDs while a header carries hexadecimal IDs makes identical values look completely different.

Datadog supports 64-bit or 128-bit Trace IDs and 64-bit Span IDs. Check the formats used by your SDK and log formatter before declaring a mismatch. [Trace and Span ID Formats](https://docs.datadoghq.com/tracing/guide/span_and_trace_id_format/)

## 6. Read tracing headers according to protocol

W3C Trace Context version 00 looks like:

```text
traceparent: 00-7ac921f064e347e1b3d90a2c5f68e413-9b10c8e26a7f04d3-01
             v  32-char hex trace-id           16-hex parent-id flags
```

All-zero Trace IDs and Parent IDs are invalid. The sampled flag propagates sampling decision metadata in context; it does not prove every downstream span was ultimately retained and queryable in the backend. [W3C Trace Context](https://www.w3.org/TR/trace-context/)

Use the SDK's propagator for inject/extract. Never hand-assemble headers from log IDs, arbitrarily truncate 128-bit Trace IDs, or override sampled flags with generic middleware.

Datadog supports Datadog headers, W3C, and other formats depending on SDK. Inject and extract settings can differ; verify effective config and language support. [Trace Context Propagation](https://docs.datadoghq.com/tracing/trace_collection/trace_context_propagation/)

In mixed-SDK systems, verify which formats the sender emits and which formats the receiver parses. If multiple formats coexist, confirm they carry the exact same context. Conflicting contexts in one request can cause the receiver to continue an unintended trace.

Do not enable every propagation format blindly just to test. Select the required compatible set, confirm precedence rules in SDK docs, and plan transitions for unmigrated services.

## 7. Locate context loss across HTTP or RPC

Walk boundaries rather than starting in the waterfall view:

1. Does A have an active span when initiating the request?
2. Is the actual HTTP/RPC client instrumented or injecting explicitly?
3. Does the final request leaving A carry the carrier?
4. Do proxies/gateways preserve required headers?
5. Which carrier does B receive?
6. Does B extract before creating its entry span?
7. Does B have a policy continuing context vs. starting a fresh trace?

An auto-instrumented HTTP client does not guarantee custom wrappers or transport overrides are covered. Middleware can recreate request objects after injection and drop earlier headers. Retries may also take an uninstrumented code path.

If A has active context yet outgoing requests lack headers, prioritize client instrumentation/injection. If outgoing requests carry headers yet B receives none, inspect intermediaries. If B receives valid headers yet starts a new trace, inspect extraction, propagator config, and instrumentation init timing.

For HTTP/2 or RPC, inspect carriers matching that transport instead of looking for headers in the wrong metadata layer. Header case sensitivity and library metadata APIs must match transport behavior.

Never copy static headers from one request to another. Every call must inject the live context active at call time.

## 8. Context lost across threads or async tasks

Current-thread context does not automatically survive custom callbacks, executors, or schedulers. If the entry span works while background work starts a new trace, inspect the task-handoff boundary first.

Pseudocode illustrating the pattern:

```text
captured = current_context()

submit_task(
    function:
        scope = activate(captured)
        try:
            span = start_child_span("background.work")
            try:
                do_work()
            finally:
                finish(span)
        finally:
            close(scope)
)
```

This is not copy-paste API syntax for a specific SDK. Use the capture/activate primitives or wrappers supported by your language and instrumentation.

Distinguish two common bugs:

- Missing capture/activate: background tasks lack the expected parent.
- Activated without closing scope: stale context leaks into subsequent tasks on that thread pool.

Verify success, exception, cancellation, and timeout paths. A `finally` block only guarding synchronous submission does not guarantee spans finish after async callbacks.

Do not hold scopes open on the caller thread waiting for background jobs. Model job lifecycles and choose parent vs. span-link semantics appropriately, managing scopes inside the actual execution block.

Custom instrumentation docs cover adding spans for uninstrumented async code; choose APIs matching your runtime and provider. [Server-Side Custom Instrumentation](https://docs.datadoghq.com/tracing/trace_collection/custom_instrumentation/)

## 9. Queues, batches, and fan-out need explicit expectations

Over queues, carriers usually travel in message properties or headers rather than automatically inside the business payload. Inspect producer, broker/adapter, and consumer.

Questions at the producer:

- Is context active at publish time?
- Does instrumentation inject into the exact message object?
- Does a wrapper copy properties after injection?
- Does each message preserve its own carrier?

Questions at the consumer:

- Is the carrier still intact on receipt?
- Does extraction occur before starting the processing span?
- Is context activated inside the right worker unit?
- Is the scope closed after each message?

For multi-message batches, do not force every item to inherit the last-read message's context. Define parent spans or span links per instrumentation design. For fan-out, every branch should follow expected linking; one working branch does not prove sibling branches work.

Retries or redeliveries can emit multiple processing spans for one business message. That is not necessarily duplicate telemetry. Reconcile against real processing attempts and retry counts before disabling instrumentation.

Long-delayed queue jobs can fall outside your initial search window. Widen query times around execution time and verify whether starting a new trace with span links is intentional.

## 10. Missing spans because instrumentation never created them

If an operation ran yet shows no evidence of span creation at source, check:

- Does the integration support the exact library, version, and transport?
- Did instrumentation load before the target library initialized?
- Was the integration disabled or excluded by config?
- Did execution actually traverse the instrumented code path?
- Is another tracer/provider routing custom spans to a separate pipeline?
- Was the expected span actually within auto-instrumentation scope?

For example, a service produces HTTP entry spans yet lacks spans for a new database SDK. If that library version is unsupported or uses an uninstrumented driver, that is missing instrumentation, not sampling.

Wrapping the target operation in a scoped custom span can help test. Avoid instrumenting every method, as inflated volume and overhead complicate troubleshooting. Keep operation names bounded; put variable details in attributes rather than creating unbounded operation/resource names.

If two tracers/providers run concurrently, clarify which owns span creation, current context management, and export. Two sets of spans appearing does not guarantee they share a trace or parent.

## 11. Span created but unfinished or unexported

An open span has a different lifecycle from a finished span handed to the writer. Trace:

```text
start → activate → operation → finish → writer queue → export → intake
```

Check exception, cancellation, and shutdown paths. Short-lived processes can exit before buffers flush; abrupt shutdowns drop unshipped spans. Use SDK-supported flush/shutdown hooks rather than arbitrary sleeps to mask symptoms.

For long-running tasks, distinguish finished spans from still-open spans. Do not call an entire trace "lost" just because late spans arrive incrementally.

For instance, the Java SDK supports partial flushing to ship finished spans in massive or long-lived traces under specific configs and version requirements. That is incremental shipping, not lost context. [Configuring the Java SDK](https://docs.datadoghq.com/tracing/trace_collection/library_config/java/)

Do not tune partial-flush thresholds across every runtime based on Java examples. First establish whether the issue is unfinished spans, unflushed writers, oversized payloads, or partial arrival.

Clock skew can make waterfall views misleading. Compare parent/child IDs and source timestamps before trusting horizontal alignment to infer execution order.

## 12. Separate delivery failures from sampling decisions

If the tracer creates spans yet the Agent/Collector receives nothing, check endpoint, transport, socket mounts, permissions, and network namespaces. `localhost` inside an app container is not automatically the host-node Agent.

Datadog advises looking for SDK–Agent connection errors in startup/debug logs. For Java, the diagnostic CLI can emit a sample trace to verify connectivity under runtime config. [APM Connection Errors](https://docs.datadoghq.com/tracing/troubleshooting/connection_errors/)

Example only when matching your version and environment:

```shell
java -jar /path/to/dd-java-agent.jar sampleTrace -c 1
```

One successful `sampleTrace` proves only that test path. It does not verify all services, async context, sampling rules, or consumers.

At the Agent/Collector, inspect receive/send counters, queues, retries, drops, resource pressure, and errors in the same window. For Collectors, check if processors drop or sample spans, and confirm exporters point to the right organization/site.

If A ships to Agent A while B ships to a different site, request context can be completely accurate while each org sees only half a trace. Verify destination settings before changing propagators.

## 13. Understand sampling by decision point

Datadog head-based sampling decides at the start of a trace and propagates that decision through context. SDK rules can override Agent settings; ingestion reasons identify which mechanism admitted data. Agent target sampling for Datadog SDKs does not govern OpenTelemetry SDKs. [Ingestion Mechanisms](https://docs.datadoghq.com/tracing/trace_pipeline/ingestion_mechanisms/)

Investigation questions:

| Question | Why it matters |
| --- | --- |
| Which service starts the trace? | Likely owns sampling decision for downstream |
| Is there a remote parent? | Local rules may not control the decision |
| Datadog SDK or OTel SDK? | Applicable policies and knobs differ |
| Which rule actually matched? | Expected rule may not match live attributes |
| Are downstream limiters or policies active? | Sample rate alone ignores pipeline caps |
| Are single spans retained separately? | Partial traces may be intentional |
| Inspecting ingested or indexed data? | Two layers have different retention rules |

A "keep 100%" rule downstream will not restore spans already dropped upstream. Before editing rules, verify who owns the decision and what decision context carried.

Do not assume every service samples independently at identical rates. Propagation exists to preserve coherent decisions and trace graphs across supported mechanisms.

## 14. Inventory effective sampling configuration

A config file in a repository does not fully describe runtime state. Collect:

```text
Service / instance / version:
Datadog SDK or OTel SDK:
Remote parent and received sampling decision:
Local sampling rules:
Remote configuration if enabled:
Relevant rate limiters/targets:
Manual keep/drop if used:
Single-span rules if used:
Collector processors if used:
Relevant retention filters:
Timestamp and source of config evidence:
```

Separate declared config from runtime-loaded config. Inspect startup diagnostics or appropriate runtime telemetry instead of reading manifests from a different rollout.

Rules can filter by service, resource, or attributes. Verify attribute values at decision time. An attribute added only after an operation finishes cannot act as if present during head sampling.

If using remote configuration, record version/revision timestamps and compare against local config. Do not assume environment variables always override everything in every SDK.

Edit one scoped place and confirm runtime picked it up. Changing Agent, SDK, and Collector simultaneously makes attributing outcomes nearly impossible.

## 15. Why does the kept rate differ from the configured number?

First, record numerator and denominator. These ratios do not mean the same thing:

```text
Ingested traces / business requests
Ingested spans / spans created at source
Indexed spans / ingested spans
Searchable traces / requests with logs
```

One request can emit many spans; retries generate extra calls; batches combine multiple business units. Never divide spans by requests and call it a trace sample rate.

Causes to inspect:

- Sample size too small or window too brief.
- Traffic volume or trace-root service mix shifted.
- Rules only match a subset of traffic.
- Upstream parent decisions override local rules.
- Rate limiters, dynamic targets, or other policies apply.
- Data traverses multiple pipelines.
- Only a subset is indexed, or queries filter further.
- More spans or heavier payloads despite stable trace count.

Hypothetical example: independent selection at 10% across 20 trials. Observed kept count is not guaranteed to be 2 on every trial. Sufficient sample sizes, complete windows, and matching denominators are required to evaluate variance.

Conversely, large persistent gaps under steady traffic require runtime evidence; never shrug off everything as random variance.

## 16. Limiters, manual decisions, and single-span sampling

A 100% rate expresses one sampling rule, not unlimited delivery capacity, pipeline health, or full retention. Inspect limiters for your active mechanism instead of treating "100%" as a guarantee.

Manual keep must be set before context propagates if it is meant to persist across services. Datadog also offers single-span sampling to retain targeted spans without keeping full traces. [Ingestion Mechanisms](https://docs.datadoghq.com/tracing/trace_pipeline/ingestion_mechanisms/)

If you see isolated child spans without full parent–child trees, check ingestion reasons and single-span rules before blaming propagators. That may be intentional partial retention.

Do not leave broad manual keep enabled as a permanent troubleshooting crutch. When boosting visibility for a test flow, bound service/resource/env, owner, duration, and usage monitoring. Afterward, revert or ratify a justified policy.

Never apply one language's limiter variable to another SDK purely because names look similar. Read runtime docs and verify effective settings.

## 17. For OTel, check both head and tail sampling if present

Head sampling decides early; tail sampling inspects complete or near-complete traces before deciding and requires stateful processing. Data dropped earlier by a head sampler never reaches the tail sampler for reconsideration. [OpenTelemetry Sampling](https://opentelemetry.io/docs/concepts/sampling/)

For Collectors performing tail sampling, add these checks:

- Do all spans of the same trace route to the same decision node per required topology?
- Is the wait window long enough for slow branches and late spans?
- Does the sampling node have sufficient memory and CPU capacity?
- Do policies match actual received attributes?
- Does an earlier processor drop spans before tail sampling?
- Did scaling or load balancing split traces across Collector instances?

Do not assume an "error-keeping" policy keeps all errors if error spans fail to reach the sampler, arrive too late, or get dropped upstream. Inspect the exact dataset entering the policy.

In pure Datadog SDK/Agent setups, do not assume a tail sampler exists simply because retention keeps error traces. Interpret ingestion and retention according to your actual architecture.

## 18. Distinguish Live Search from indexed data

Trace Explorer provides Live Search over all ingested spans in a rolling 15-minute window, distinct from querying indexed spans. Live Search does not mean every span emitted by applications was ingested. [Trace Explorer](https://docs.datadoghq.com/tracing/trace_explorer/)

For a new test run:

1. Select the right site/org and time range.
2. Confirm whether you are viewing Live or Indexed mode.
3. Start with a minimal scope sufficient to locate the test run.
4. Check whether the view lists root/entry spans only or all spans.
5. Open the full trace to inspect structure rather than counting list rows.
6. Save Trace IDs and key fields before the window shifts.

If a span appears in Live Search yet cannot be queried later by attribute, inspect retention/indexing before editing SDKs.

Retention filters execute post-ingestion and do not modify ingested traffic. Filter order matters. A span visible inside an open trace waterfall is not necessarily indexed for standalone attribute search. [Trace Retention](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/)

Never adjust retention to recover data never generated or dropped pre-ingestion. Never call a trace "lost context" simply because an attribute query on unindexed spans returns nothing.

## 19. Reconcile volume by the right service and mechanism

Datadog provides estimated usage metrics for ingested bytes, spans, traces, and indexed spans. For ingested bytes, `sampling_service` attributes volume to the service making the sampling decision rather than the span-emitting service; `ingestion_reason` breaks down ingestion paths. [APM Usage Metrics](https://docs.datadoghq.com/tracing/trace_pipeline/metrics/)

Thus, if B emits heavy spans whose sampling decision belongs to A, changing rules on B may not take effect as expected. Track both emitting and deciding services where dimensions support them.

Use Ingestion Controls to inspect settings and volume by service/origin alongside resource limits or sampling mechanisms. [Ingestion Controls](https://docs.datadoghq.com/tracing/trace_pipeline/ingestion_controls/)

These are aggregate clues to target deeper checks. They do not replace tracing one request across every boundary.

Before and after changes, hold scope, window length, and traffic mix steady. Byte increases can reflect larger attributes or extra spans; never deduce trace sample rate directly from bytes alone.

When comparing trace metrics, custom span-based metrics, and search counts, confirm the underlying dataset for each before comparing. Never use divergence between two different datasets as sole proof that traces were lost.

## 20. Three complete investigation scenarios

### A. Trace breaks at a new HTTP client

A shows an entry span and client span; outgoing requests from A lack context headers. B creates an entry span with a brand-new Trace ID. The symptom began when replacing the HTTP client.

Priority hypothesis is missing instrumentation/injection in the new client. A scoped test confirms the old client emits headers while the new client omits them; receiver and gateway stay untouched.

Fix by configuring compatible instrumentation or SDK injection at the exact call boundary, then verifying outgoing requests from A and entry spans in B. Never patch headers in a gateway from a log ID.

Done when Trace IDs stay continuous, B's parent points to A's client span, retry paths also link cleanly, and no duplicate spans appear.

### B. Background task starts a separate trace

Synchronous requests link properly, while work inside an executor gets a new Trace ID. Context exists before `submit` and vanishes inside the task. Auto-instrumentation does not cover the custom executor in use.

The team applies supported capture/activate primitives, closes scopes inside the task, and tests success, exception, and cancellation paths. They also run two tasks from different requests on the same thread pool to verify zero context leakage.

Done when every task inherits designed context, span lifecycles complete cleanly, and no request contexts cross-contaminate.

### C. Expected high sampling yet very few searchable results

A downstream service expects high retention, yet incoming requests carry upstream sampling decisions. Furthermore, the investigator queries Indexed mode after the 15-minute Live Search window passed.

The team separates two questions: by what decision is data ingested, and which spans are indexed for search. They inspect context propagation, runtime rules, ingestion reasons, and search mode.

Evidence-driven fixes: update policy at the actual decision point if needed, and add scoped retention filters for search needs. Avoid cranking every service to 100%.

Done when both rates are clear, critical flows remain observable, and usage stays within plan.

## 21. Controlled tests and stop conditions

A sound test plan states:

```text
Scope: specific service/resource/environment
Expectation: span structure and parent/link relationships
Trials and window: sufficient for the hypothesis under test
Pre/post config: one primary change
Evidence: source, carrier, tracer, pipeline, Datadog
Quality: rare errors, slow traces, critical async branches preserved
Volume: ingestion/indexing and resource impact
Owner, duration, rollback procedure
Stop conditions: context leaks, lost flows, unexpected overhead or volume
```

Never induce errors in production just to verify instrumentation. Use authorized scenarios in suitable environments or known test traffic.

A forced-keep test confirms observability on one sample, not normal sampling behavior. After testing, verify real runtime conditions and outcomes on representative traffic.

Reverting config only affects future data; it cannot recreate spans never collected. Gather test evidence before reverting changes that would erase comparison data.

## 22. Investigation record template

```text
Symptom and start time:
Site / organization / environment:
Business flow and transports:
SDK/Agent/Collector versions:
Trace ID and representation format:
Expected spans/parents/links:
Observed spans and search mode:

Context before send:
Carrier leaving source:
Carrier arriving at target:
Context after extract:
Span lifecycle:
Writer/exporter outcome:
Agent/Collector evidence:

Sampling at trace root:
Effective rules/limiters/remote config:
Collector policy if present:
Retention and query scope:
Hypothesis:
Test:
Result:
Confirmed root cause:
Change, owner, expiration:
Structure/quality/usage verification:
Remaining limitations:
```

If escalating, supply time range, versions, minimal topology diagram, properly formatted IDs, and relevant errors. Redact secrets and unnecessary payloads. Never auto-export full debug logs or diagnostic bundles externally.

## 23. Post-fix verification

| Axis | Passing evidence |
| --- | --- |
| Propagation | Context crosses boundaries per design |
| Relationships | Parents or links are accurate, not merely shared Trace IDs |
| Instrumentation | Expected operations actually emit spans |
| Lifecycle | Finish and scopes handled across all branches |
| Delivery | Relevant pipelines receive/ship with no unexplained errors |
| Sampling | Decision point and active mechanisms are verified |
| Search | Ingested, indexed, and span-in-context properly distinguished |
| Quality | Rare errors, slow traces, and critical branches remain investigable |
| Usage | Volume and resources stay within expectations |

One clean trace does not prove every path works. Test retries, async/queue paths, and at least one rollout/restart if hypotheses tie to lifecycle.

Never use rising trace counts as the sole success metric. You might just be emitting fragmented traces, duplicate spans, or extra instrumentation still missing parents.

Investigation results should connect symptoms to boundary evidence, root cause, fix, and verification. If the cause was misreading search mode, document proper search usage and update runbooks instead of altering collection policies.

## 24. Lab exercise

Use the flow `A → B → queue → C` in a lab environment or on paper. Sketch expected structure and document per boundary: carrier, propagator, active context, parent/link, delivery path, and sampling point.

Analyze these scenarios:

1. A holds context, yet requests leaving A lack headers.
2. Headers leave A intact, yet B receives none.
3. B receives valid headers yet intentionally starts a new trace by config.
4. B links cleanly, while an executor task drops context.
5. C consumes messages with carriers, yet only one callback preserves the parent.
6. Span is created yet remains unfinished when the process exits.
7. Span appears in Live Search, yet attribute queries in Indexed return nothing.
8. Downstream rule behaves unexpectedly because upstream made the decision.
9. Only selected spans are retained via single-span sampling.
10. An intermediate Collector runs sampling policies missing from the diagram.

For each case, write one confirming observation, one hypothesis, one narrow test, and completion criteria. Never answer "raise all sampling to 100%" as a generic fix.

The deliverable is a workflow another on-call engineer can execute directly. Once the team knows where context breaks, spans go uncreated, or spans get dropped, they can fix the right layer and maintain observability without unjustified collection growth.
# Sampling by Traffic Volume and Investigation Needs

When a Spring AI application begins handling high request volume, retaining 100% of traces can substantially inflate export bandwidth, storage cost, and collector load. Yet cutting sampling too aggressively leaves operations teams unable to find traces for rare errors, unusual tool calls, or a misbehaving RAG response. The design question is not merely "what percentage should we sample?" but **which traces should we keep so we both track traffic trends and preserve enough evidence for investigations?**

This lesson belongs to the **Trace Design** chapter of the `SPRING_AI_EVALUATION_OBSERVABILITY` module. The module teaches evaluating Spring AI application quality with datasets, relevance, fact checking, and RAG/tool-calling tests, while tracking metrics, traces, cost, and latency across prompt, model, and pipeline versions. Therefore, sampling must be designed alongside SLOs, evaluation coverage, and telemetry budgets.

After this lesson, you will be able to:

- Distinguish head sampling, tail sampling, parent-based sampling, and trace ID ratio sampling.
- Choose sampling rates based on traffic volume, cost, error rarity, and investigation goals.
- Configure basic sampling in Spring Boot/Micrometer and understand the role of the OpenTelemetry Collector.
- Keep spans within a trace consistent across multiple services.
- Combine sampling with error/latency policies, canary releases, and incident investigations.
- Ensure sampling never distorts pass rates, valid coverage, or evaluation dataset results.

## 1. What problem does sampling solve?

A single **trace** can hold HTTP server spans, RAG spans, database/client spans, model calls, tool executions, and downstream service spans. As traffic grows, traces generated per second grow accordingly. Sampling selects a subset of traces to store and inspect in detail.

Sampling helps:

- Reduce telemetry volume sent from applications to collectors/backends.
- Lower storage and query costs.
- Retain enough representative traces for normal traffic.
- Prioritize error, slow, or high-risk operation traces when using suitable policies.
- Maintain visibility to investigate changes across prompts, models, indexes, and pipelines.

Sampling is **not** a mechanism for counting requests, grading quality, or replacing metrics. If you keep only 10% of traces, you cannot use stored trace counts as total request counts, nor compute evaluation pass rates from verdicts found inside sampled traces.

### 1.1. Four data layers to distinguish

| Data | Role | Dependent on trace sampling? |
|---|---|---|
| Metrics | Counting requests, errors, latency distributions, tokens/cost | Should not be |
| Traces | Investigating a specific execution | Yes |
| Logs | Event/error details, often tagged with trace/span IDs | Possibly, depending on pipeline |
| Evaluation results | PASS/FAIL/INVALID/ERROR and per-case provenance | No |

Example: an API receives 10,000 requests with 10% uniform sampling, so the backend retains roughly 1,000 traces. Request counters must still record 10,000; latency histograms must still receive every observation; and the evaluation result store must still store every case in the run.

### 1.2. Sampling rate is the probability of keeping a trace

With sampling probability \(p\) across \(N\) independent root traces, the expected number of retained traces is:

\[
E[\text{sampled traces}] = N \times p
\]

For example, with \(N=100{,}000\) and \(p=0.05\), we expect roughly 5,000 retained traces. This is a statistical expectation, not a guarantee of exactly 5,000 traces every day.

When traffic spans skewed subgroups, one global rate can miss low-volume groups. For instance, if tool execution appears in only 0.2% of traffic, 1% random sampling may fail to retain enough tool traces for investigation. Consider stratified sampling or tail policies for that operation.

## 2. Two decision points: head and tail sampling

The key distinction is **whether sampling decides before or after knowing the trace outcome**.

### 2.1. Head sampling

A head sampler decides when the trace/root span starts. The app/SDK knows initial metadata like service, operation, parent context, or trace ID, yet does not know whether the request will time out, return HTTP 500, take 4 seconds, or receive a FAIL from the judge.

```text
Request starts
    |
    v
SDK sampler decides keep/drop
    |
    +---- DROP: spans are not exported per sampling decision
    |
    +---- RECORD: spans are recorded and exported
                   |
                   v
             RAG / model / tool
                   |
                   v
             final outcome
```

Advantages:

- Decides early, cutting overhead and telemetry traffic right at the application.
- Simple to configure in SDKs/agents with minimal collector dependency.
- Can use trace ID ratio sampling to maintain a stable rate.
- Parent-based sampling keeps services within the same trace aligned with the parent's decision.

Limitations:

- Cannot selectively retain every error/slow trace when failures happen after the decision is made.
- If the root is dropped, child spans normally cannot appear as a complete trace on their own.
- Low random rates can miss rare errors or uncommon tool paths.

### 2.2. Tail sampling

A tail sampler decides after the collector receives all or most spans of a trace. It can inspect final status, duration, attributes, span errors, and span count to choose keep or drop.

```text
Application SDK (record/export)
          |
          v
OpenTelemetry Collector
          |
          v
Group spans by trace ID
          |
          v
Wait decision window / trace completion
          |
          v
Apply policies:
  - error
  - high latency
  - critical operation
  - baseline percentage
          |
     +----+----+
     |         |
    KEEP      DROP
```

Advantages:

- Can retain traces with errors or high latency even when unknown upfront.
- Can prioritize special operations like tool execution or RAG pipelines.
- Allows combining multiple policies with a baseline rate.

Costs and limitations:

- Applications still record and export spans to the collector; tail sampling does not eliminate SDK/network overhead before the collector.
- The collector needs memory to buffer traces during the decision window.
- Spans can arrive late or incomplete; policies may decide on partial traces.
- All spans of a trace must route to the same tail-sampling instance/shard (trace affinity).
- Long-lived traces, streaming, or long async jobs require carefully sized decision windows and memory.

### 2.3. Quick comparison

| Criterion | Head sampling | Tail sampling |
|---|---|---|
| Decision timing | When root span starts | After collector receives spans |
| Knows final errors? | Usually no | Can inspect |
| Knows total latency? | No | Can inspect |
| Cuts SDK export volume? | Yes | Usually no; SDK still ships to collector |
| Infrastructure complexity | Lower | Higher |
| Requires collector memory/trace affinity | Not required | Yes |
| Best suited for | Baseline traffic sampling, early telemetry reduction | Capturing errors/slow traces and outcome-based investigation |

Both approaches can be combined. For example, SDKs head-sample 100% into an internal collector, which tail-samples to keep errors/slow traces plus 5% of normal traffic. Note that if a head sampler already dropped 90% before the collector, the tail sampler cannot recover those dropped traces.

## 3. Common sampling strategies

### 3.1. Trace ID ratio sampling

A trace ID ratio sampler selects traces deterministically from the trace ID against a configured ratio. Given identical config and trace ID, the decision is consistent, allowing services to agree on the sampled decision under parent-based propagation.

Examples:

- 100%: retain all traces.
- 20%: retain roughly one in five.
- 5%: retain roughly one in twenty.
- 1%: retain roughly one in a hundred.

Do not implement independent random sampling per span. If root and children roll dice separately, a trace ends up missing spans, breaking relationships and hindering investigation.

### 3.2. Parent-based sampling

A parent-based sampler inspects the parent context's sampled decision so child spans behave consistently. If the parent is sampled, children continue recording; if the parent is not sampled, children do not appear independently.

This is vital in multi-service systems:

```text
answer-api (root decision: sampled)
  └── retriever-service (child follows parent)
      └── vector-db client (child follows parent)
  └── model-provider client (child follows parent)
```

If each service picks an independent ratio, traces appear with missing retriever or model branches. Establish a clear root sampling decision point and propagate the sampled flag across services.

### 3.3. Rate-limited sampling

A rate-limited sampler caps retained traces per time interval, such as at most N traces per second or minute. It protects systems during sudden traffic spikes.

However, pure rate limiting can skew samples:

- Traffic bursts can exhaust the quota.
- Rare operations may be starved if they arrive after common ones.
- High-traffic services can consume the entire budget unless partitioned.

For fairness, partition budgets by operation/service or pair with tail policies prioritizing errors/critical paths. Never treat a rate-limited sample as a purely uniform random sample.

### 3.4. Stratified sampling

Stratified sampling divides traffic into meaningful strata and samples each at its own rate:

| Group | Illustrative sampling rate | Reason |
|---|---:|---|
| Standard Answer API | 2% | High volume, covered by baseline metrics |
| RAG pipeline | 5% | Need visibility into retrieval/source paths |
| Tool-assisted answers | 20% | Infrequent branch, harder to debug |
| Admin/critical workflows | 50% or 100% per policy | High business impact |
| Evaluation workers | Per run/incident | Need provenance for cases |

These rates are illustrative only. When stratifying, use normalized, low-sensitivity operation/route/feature attributes. Never stratify by raw queries, user IDs, or tenant IDs that explode cardinality.

### 3.5. Adaptive sampling

Adaptive sampling adjusts rates based on traffic, errors, latency, or telemetry budgets. For example, when traffic jumps 5x, the system lowers the baseline rate to keep export volume within budget. During an incident, a target operation group can temporarily raise its rate.

An adaptive policy needs:

- A minimum floor rate so baseline samples persist.
- A maximum cap rate to prevent overload.
- Hysteresis/cooldown so rates do not oscillate wildly.
- Per-service/operation caps so no single group starves others.
- A version/config ID showing which policy sampled a trace.
- Audit/expiry controls for incident sampling overrides.

Never adjust sampling dynamically from sensitive data or unvalidated verdicts. Keep metrics independent so the policy receives trustworthy inputs.

## 4. Choosing sampling rates by traffic and budget

There is no single sampling rate right for every application. Start from your **telemetry budget** and **investigation needs**.

### 4.1. Estimating trace counts and storage volume

A simple estimation model:

\[
\text{traces/day} =
\text{requests/day} \times p
\]

\[
\text{bytes/day} \approx
\text{traces/day} \times
\text{average spans/trace} \times
\text{average bytes/span}
\]

Hypothetical example:

- 2,000,000 requests/day.
- Sampling rate \(p=0.02\) (2%).
- Average 12 spans/trace.
- Average serialized span size 1.5 KB.

Then:

\[
2{,}000{,}000 \times 0.02 = 40{,}000
\text{ sampled traces/day}
\]

\[
40{,}000 \times 12 \times 1.5
= 720{,}000\text{ KB/day}
\]

That is roughly 720 MB/day (decimal), before accounting for batch overhead, compression, indexes, replication, retention, and logs. Treat this as a rough baseline; measure actual sizes in your collector/backend.

### 4.2. Defining budgets by purpose

| Purpose | Question to answer | Suggested sampling |
|---|---|---|
| Operational baseline | How are latency/errors distributed? | Stable representative baseline rate |
| Release investigation | How did the new version alter behavior? | Time-bounded higher sampling on canary/variant |
| Rare error investigation | Are traces captured for special tool/RAG errors? | Tail sampling on errors or operations |
| Security/critical workflows | Must every operation be audited? | Use dedicated audit logs/event stores; never treat traces as an audit ledger |
| Evaluation datasets | Are results recorded for every case? | Persist all results; never sample evaluation records |

### 4.3. Tie sampling rates to statistical goals

If you estimate error rates from samples, overly small samples yield wide uncertainty. For \(n\) independent observations, the approximate standard error of proportion \(\hat p\) is:

\[
SE \approx \sqrt{\frac{\hat p(1-\hat p)}{n}}
\]

For example, if the true error rate is around 1% and you only have 100 sampled traces, you might observe one error or zero errors. Never conclude an error vanished just because it did not show up in a small trace sample. Full-traffic request/error counters are far better for tracking rates; traces explain individual instances.

### 4.4. Reserving budget for rare operations

A Spring AI system might see:

- 95% direct or cached answers.
- 4% RAG retrieval.
- 0.8% tool-assisted flows.
- 0.2% fallback or multi-hop flows.

Using 1% sampling across everything leaves very few tool/fallback traces. Partition sampling rates per root operation, or use tail sampling to retain traces containing tool/fallback spans. Track **raw counts** for each group with metrics so you know whether retained traces suffice for investigation.

## 5. Configuring head sampling in Spring Boot and OpenTelemetry

### 5.1. Spring Boot Micrometer Tracing

In Spring Boot versions supporting the Micrometer Tracing sampling property, you can configure sampling probability:

```yaml
management:
  tracing:
    sampling:
      probability: 0.10
```

The value `0.10` sets a 10% head sampling rate for root traces under the tracing bridge's default configuration. Verify exact properties and behavior for your Spring Boot version and bridge (Brave or OpenTelemetry). Never copy configuration across major releases without checking effective settings.

When using Micrometer Tracing with the OpenTelemetry bridge, confirm parent-based behavior and exporter/propagator wiring. If custom sampler beans, customizers, or agents are present simultaneously, inspect which effective sampler actually takes precedence.

### 5.2. OpenTelemetry Java Agent

With the OpenTelemetry Java agent, samplers can be selected via environment variables:

```bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
```

This illustrates a parent-based sampler wrapping a 10% trace ID ratio sampler. Exact sampler names, arguments, and configuration precedence depend on the agent/SDK version. Never stack multiple sampling layers without knowing which decides first; once a head sampler drops a trace, a downstream tail sampler cannot resurrect it.

### 5.3. Why parent-based?

In a distributed trace:

1. The root service makes the head sampling decision.
2. The root injects `traceparent` with the sampled flag via the propagator.
3. Downstream services extract the context.
4. Child spans follow the parent's decision.

If every service applies an independent ratio, traces end up missing crucial branches. Parent-based sampling keeps traces coherent across HTTP, RAG services, model gateways, and tool services.

### 5.4. Sampling probability is not the percentage of errors kept

Configuring 10% head sampling chooses 10% of root traces at start—it does not mean "keep 10% of error traces". Keeping most error traces requires tail sampling or making an upfront decision from reliable pre-execution signals. A head sampler cannot foresee an exception at the end of a request.

## 6. Tail sampling in the OpenTelemetry Collector

Tail sampling typically lives at the collector/gateway layer:

1. SDKs record and export spans per head sampling config.
2. The collector receives spans and groups them by trace ID.
3. The processor holds traces during the decision window.
4. Policies decide to keep based on status, latency, attributes, or baseline percentage.
5. Exporters forward kept traces to the backend.

### 6.1. Common policies

| Policy | Condition | Use when |
|---|---|---|
| Status code | Trace contains an ERROR span per status | Keeping error traces |
| Latency | Duration exceeds threshold | Investigating tail latency |
| String/numeric attribute | Attribute matches condition | Keeping tool/RAG/critical operations |
| Probabilistic | Keep baseline percentage | Maintaining normal traffic samples |
| Rate limiting | Cap traces/second | Protecting collector/backend |
| Span count | Trace has abnormal span count | Investigating tool loops/retry explosions |
| OTTL condition | Compound condition | Custom attribute-based policies |

Exact policy names and syntax depend on the OpenTelemetry Collector/contrib version. Pin image versions and check the exact schema before deploying.

### 6.2. Illustrative configuration

The example below illustrates tail sampling concepts, not a drop-in production config:

```yaml
processors:
  tail_sampling:
    decision_wait: 10s
    num_traces: 50000
    expected_new_traces_per_sec: 2000
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]

      - name: keep-slow-traces
        type: latency
        latency:
          threshold_ms: 2000

      - name: keep-tool-assisted
        type: string_attribute
        string_attribute:
          key: app.ai.mode
          values: [tool_assisted]

      - name: baseline-sample
        type: probabilistic
        probabilistic:
          sampling_percentage: 5

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [otlp/backend]
```

In this illustration, policies combine as supported by the processor; verify OR/AND semantics and policy ordering for your exact version. Size `decision_wait`, `num_traces`, and `expected_new_traces_per_sec` to real traffic, trace duration, and memory limits. `app.ai.mode` must be set before spans are exported and use stable values.

### 6.3. Do not detect errors solely on the root span when errors occur in children

A downstream service may mark a child span ERROR while the root span catches the exception and falls back without ERROR. Configure tail policies to inspect all spans in the trace, or record explicit outcome/fallback attributes on the business span. Test traces with child errors and successful roots to verify policy behavior.

### 6.4. Trace affinity when scaling collectors

A tail sampler must receive every span sharing a trace ID on the same decision-owning instance. When running multiple collectors:

- Route/load-balance by trace ID at the appropriate tier.
- Never round-robin spans arbitrarily across tail-sampling instances.
- Ensure retries/export batching do not fragment traces beyond processor bounds.
- Monitor dropped spans, late spans, decision cache usage, memory, and queue pressure.

Without trace affinity, collector A might see only the root while collector B sees only the child error; both make decisions on incomplete traces.

## 7. Designing sampling for each Spring AI path

Not every AI request carries the same risk. Direct answers, RAG, tool calling, streaming, and evaluation workers have different observability needs. Identify the **root operation** and grouping attributes before writing policies.

### 7.1. Answer API with RAG

The root/business span can attach operation/mode before sampling:

```text
SERVER POST /api/answers
  app.ai.answer
    app.ai.mode = rag
    app.ai.pipeline.version = rag-v4
    ├── app.rag.retrieve
    ├── app.rag.rerank
    ├── app.rag.context.build
    └── app.ai.model.generate
```

With head sampling, `app.ai.mode=rag` helps only if the sampler can read that attribute at span start. Attributes attached after the span starts cannot drive initial head sampling decisions. Either classify by known route/operation upfront or use tail sampling.

### 7.2. Tool calling and rare operations

Tool executions have high diagnostic value because they read external data or cause side effects. You can:

- Keep a baseline rate for all answer traces.
- Use tail sampling to retain traces containing tool spans or tool errors.
- Raise sampling on canaries when changing tool schemas/policies.
- Record full metrics for tool dispatch/execution counts, denials, timeouts, and latency.

Never keep traces based on raw tool arguments or user/order IDs. Use allowlisted tool names, outcomes, and schema versions.

### 7.3. Streaming and long traces

Streaming can stretch a span across many chunks. Tail samplers need a `decision_wait` long enough to observe final status or timeout/cancellation. If `decision_wait` is shorter than stream duration, the collector decides before trailing spans arrive.

Track:

- Time to first token (TTFT).
- Stream duration.
- Cancellations/timeouts.
- Confirmed chunk counts or token counts.
- Late spans and incomplete trace rates at the collector.

Never create one span per token; traces should preserve operation boundaries and key milestones.

### 7.4. Evaluation workers

An evaluation worker can run in a separate trace linked to the answer trace. Sample worker traces according to investigation needs, yet write result records for every case in the evaluation run. Even if you keep only 5% of judge traces, you still need 100% of verdict/ERROR/INVALID records when the run requires full dataset coverage.

For expensive judge models, cutting **judge invocations** is a cost/evaluation policy decision, not trace sampling. Never skip running evaluations and then report as if the full dataset were graded.

## 8. Keeping metrics complete when traces are sampled

Metrics must be recorded independently of trace sampling decisions. If counters are incremented only inside callbacks guarded by whether a span is sampled, metrics get sampled alongside traces and report false numbers.

### 8.1. Metrics to record on 100% of traffic

| Metric | Counts/measures | Why it must not be sampled |
|---|---|---|
| HTTP requests total | Every request by route/outcome | SLO denominator |
| HTTP errors total | Every error by status/type | Accurate error rate |
| Request latency histogram | Every request | True p50/p95/p99 |
| RAG retrieval requests | Every retrieval | Hit/empty/error rates |
| Tool executions | Every dispatch/execution | Tool usage and error rates |
| Model tokens | Actual usage when reported | Quota/cost tracking |
| Evaluation cases total | Every scheduled case | Valid coverage |
| Evaluation verdict counts | PASS/FAIL/INVALID/ERROR | Quality and judge health |

### 8.2. Example Counter independent of sampling

The counter updates whenever the operation completes, regardless of whether the trace was exported:

```java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
final class EvaluationOutcomeMetrics {
    private final MeterRegistry meters;

    EvaluationOutcomeMetrics(MeterRegistry meters) {
        this.meters = meters;
    }

    void record(String verdict, String feature) {
        meters.counter(
                "app.ai.evaluation.cases",
                "verdict", normalize(verdict),
                "feature", normalize(feature))
                .increment();
    }

    private String normalize(String value) {
        return switch (value) {
            case "PASS", "FAIL", "INVALID", "ERROR" -> value;
            default -> "UNKNOWN";
        };
    }
}
```

This demonstrates low cardinality: `verdict` is a finite enum and `feature` must come from an allowlist. Never put `runId`, `caseId`, `traceId`, or model response text into metric tags. To aggregate by prompt variant, add it only when the variant set is small and governed.

### 8.3. Sampling must never alter business behavior

Never check `if (span.isRecording())` to decide whether to run the judge, persist answers, write audit logs, or enforce tool permissions. Sampling is a telemetry policy. Business operations and security checks must always run per business rules regardless of trace sampling.

## 9. Coordinating sampling with evaluation datasets

In the evaluation/observability module, keep these distinct:

- **Offline evaluation:** runs versioned datasets and golden facts. Usually requires all defined cases to compute pass rate, valid coverage, and A/B comparisons.
- **Online evaluation:** grades a slice of production traffic due to cost/latency; must record selection policy, denominator, and coverage.
- **Trace sampling:** selects traces for operational debugging. Never decides which cases get evaluated.

### 9.1. Offline evaluation must keep full coverage

Suppose a dataset has 500 cases and the run requires executing all of them:

| Outcome | Count |
|---|---:|
| PASS | 420 |
| FAIL | 50 |
| INVALID | 10 |
| ERROR | 20 |
| Total scheduled | 500 |
| Valid verdicts | 470 |
| Valid coverage | 94% |

Pass rate over valid verdicts is \(420/470 \approx 89.36\%\). Never count ERROR/INVALID as PASS or exclude them from the denominator without reporting coverage. Even if trace sampling keeps only 5% or 10%, the evaluation result store must still hold all 500 records if the run contract requires full coverage.

### 9.2. Sampled online evaluation must record its selection policy

If an online judge runs on only a sample of traffic:

- Record total eligible requests (denominator).
- Record count selected for evaluation.
- Record selection probability or stratum.
- Record counts of valid verdicts, ERROR, and INVALID.
- Record the sampling/evaluation policy version.
- When estimating full-traffic rates from non-uniform samples, use proper weighted estimators; never take a simple unweighted mean when selection probabilities differ.

This is **evaluation sampling**, distinct from trace sampling. Both policies may read some shared metadata, yet they must have separate names, counters, and goals.

### 9.3. Do not blindly use trace ID as a random seed for evaluation

Selecting online evaluation by trace ID ratio may be consistent per trace, yet ensure the sampling key matches your statistical unit (request, conversation, user/session, or case). When a conversation spans many requests, sampling traces independently produces correlated observations that break independence assumptions.

## 10. Sampling for investigation needs

Sampling policies should trace back to **investigation questions**. Every policy should state its trigger signal, what traces it keeps, its duration, and its budget.

### 10.1. Baseline traffic

Retain a steady fraction of root operations to:

- Inspect typical span trees.
- Detect structural shifts in RAG/tool loops.
- Compare latency and metadata across versions.
- Have samples ready when metrics show anomalies.

You do not need 100% baseline retention at high traffic when metrics already capture full-traffic distributions.

### 10.2. Error traces

Tail sampling can retain traces containing spans with status ERROR. Remember:

- An app may catch an exception and fall back, leaving the root without ERROR.
- A quality FAIL is not a span ERROR.
- A business 404 may be a valid response.
- A judge ERROR does not prove the answer FAILED.

Record `outcome`, `fallback.used`, `error.type`, and `evaluation.verdict` on the appropriate operations; tail policies can inspect child spans or normalized attributes.

### 10.3. Slow traces

Choose latency thresholds aligned with SLOs and operations. For example:

| Operation | Example threshold | Reason |
|---|---:|---|
| HTTP answer | > 2,000 ms | Long user wait |
| RAG retrieval | > 500 ms | Slow source query |
| Tool execution | > 1,000 ms | Downstream/tool bottleneck |
| Judge worker | > 10,000 ms | Async background job |

Thresholds are illustrative; base them on p95/p99 baselines, SLOs, streaming semantics, and user impact. Tail samplers inspect trace or span duration depending on processor configuration; verify which duration yours evaluates.

### 10.4. Rare-path traces

Rare branches like tool denials, fallbacks, multi-hop retrieval, or model retries can be retained by operation/outcome policies. Ensure attributes are set before the collector decides and contain no PII. When a rare path is only known after a child span runs, the policy must inspect the whole trace or child attributes.

### 10.5. Release/canary traces

During a prompt/model/pipeline rollout:

1. Attach assigned version/variant to the root or operation span.
2. Raise sampling for the canary for a bounded time window.
3. Keep baseline sampling on control for comparison.
4. Monitor full metrics on both control and canary.
5. Dial sampling back down after investigation and record the policy change history.

Never leave elevated system-wide sampling on indefinitely. Enforce expiry/rollback on incident overrides.

## 11. Combining policies without overloading the collector

Tail sampling often combines multiple policies: keep errors, keep slow traces, keep critical operations, and keep a baseline rate. Understand how policies combine, as misconfigurations can retain far more traces than planned.

### 11.1. Investigation priority plus baseline

A common logical structure:

```text
KEEP if:
  trace contains an ERROR span
  OR trace latency exceeds operation threshold
  OR trace contains a critical tool/fallback operation
  OR trace is selected by baseline probability
```

In many tail-sampling processors, sibling policies at the same level combine with OR logic; some processors offer combinators for AND/NOT. Verify exact version semantics before assuming. Under OR logic, matching any single policy retains the trace.

### 11.2. Budgeting for error spikes

An incident can trigger massive bursts of failing requests simultaneously. Keeping 100% of error traces without caps can still overload collectors and backends. Put safeguards in place:

- Dedicated rate limits or quotas for error traces.
- Priority tiers favoring high-impact error types/operations.
- Caps on spans per trace and attribute sizes.
- Alerts on collector queue depth, memory pressure, and late spans.
- Full metrics so error magnitude stays visible even when not all traces are kept.
- Ability to throttle baseline sampling when error policies consume heavy budget.

Do not drop all error traces on overload; design priority tiers and emit metrics counting traces dropped by each policy.

### 11.3. Multi-layer trace budgets

| Layer | Goal | Safeguard |
|---|---|---|
| SDK/process | Avoid excessive latency/CPU overhead | Batch processor, sampling, exporter queue limits |
| Collector | Avoid buffering too many traces in decision window | Memory limiter, trace affinity, capacity planning |
| Backend | Stay within ingest/storage budgets | Rate limits, retention, index policies |
| Analyst/query | Prevent overly broad scans | Attribute dictionary, access controls, query limits |

### 11.4. Limits of keep-all-errors

A keep-all-errors tail policy does not guarantee capturing every failure:

- An error might not be recorded as span status ERROR.
- The error span might never be exported if upstream head sampling dropped the trace.
- The collector may lose spans due to network/exporter failures.
- Error spans might arrive after the decision window closes.
- The collector may shed load under rate limits or memory pressure.

Therefore, track dropped spans/traces and error counters independently. "Zero error traces found" does not prove "zero errors occurred".

## 12. Tracing context and sampling across multiple services

A distributed Spring AI trace can cross an API gateway, answer service, retriever, vector DB proxy, model gateway, and tool service. To keep traces coherent:

1. The root service makes the head sampling decision.
2. The propagator injects trace context into HTTP/message carriers.
3. Downstream services extract context.
4. Parent-based samplers preserve the sampled decision on child spans.
5. Exporters/collectors receive spans and apply tail sampling if configured.

### 12.1. Do not re-sample independently at every service

Suppose `answer-api` samples 10%, `retriever-service` independently samples 5%, and `model-gateway` independently samples 20%. You can end up with:

```text
answer-api:       root kept
retriever:        child dropped
model-gateway:    child kept
tool-service:     child dropped
```

The trace appears yet misses branches needed to explain RAG or tools. Parent-based sampling keeps children aligned with the parent; if multiple tracing SDKs/agents coexist, verify sampler configs are compatible.

### 12.2. Async workers and span links

A judge worker starting its own trace and linking to an answer trace does not automatically inherit the answer's sampled decision. To keep both:

- Define explicit sampling policies for worker roots.
- Tail-sample workers by errors, latency, or rubric operations.
- Keep business correlation in the result store.
- Never assume a link forces the backend to retain the source trace.

If the answer trace was head-sampled out, the worker's link still carries a `SpanContext`, yet the source trace will not exist in the backend.

### 12.3. Missing or invalid trace context

When downstream receives no trace context:

- Start a new root trace per policy and record a normalized outcome such as `context_missing`.
- Never synthesize parent IDs from trace ID strings.
- Never use trace headers for authentication or tenant selection.
- Keep business correlation IDs separate.
- Check whether proxies stripped headers, exporters/propagators disagree, or async context was lost.

## 13. Testing sampling policies

Sampling is part of observability architecture; test keep/drop decisions, trace completeness, and metric/evaluation independence.

### 13.1. Unit-testing samplers

For directly testable samplers:

- Identical trace IDs and ratio configs yield consistent decisions.
- Sampled parent leads children to follow parent-based policy.
- Unsampled parent prevents children from emitting detached traces outside policy.
- Boundary ratios 0 and 1 behave accurately.
- Sampling decisions never depend on raw queries or user data.

Do not verify statistical ratios using just a handful of traces; use a large sample for approximate checks or deterministic known trace IDs.

### 13.2. Integration tests for distributed traces

Using a test exporter or test collector instance:

1. Send an HTTP request through `answer-api`.
2. Let it invoke the retriever and tool service.
3. Assert all child spans are either retained or dropped together with the parent decision.
4. Assert trace IDs and parent span IDs link accurately.
5. Trigger a downstream error span while the root span has no ERROR; verify the tail policy retains the trace.
6. Trigger a slow trace exceeding the threshold; verify it is retained.
7. Trigger a normal trace; verify baseline sampling behavior.

### 13.3. Testing tail sampling

| ID | Scenario | Expectation |
|---|---|---|
| `SAMPLE-01` | Root + children, root sampled | Children follow parent decision |
| `SAMPLE-02` | Root head-dropped | Tail sampler cannot recover trace |
| `SAMPLE-03` | Child ERROR, root success | Error policy inspects child and keeps trace if configured |
| `SAMPLE-04` | Trace duration exceeds threshold | Latency policy retains trace |
| `SAMPLE-05` | Normal trace | Baseline probabilistic policy may retain |
| `SAMPLE-06` | Rare tool operation | Attribute policy retains per config |
| `SAMPLE-07` | Multiple collector instances | Spans with same trace ID hit the same tail-sampler shard |
| `SAMPLE-08` | Late spans after decision window | Warning/incomplete trace metrics increment |
| `SAMPLE-09` | Collector memory pressure | Dropped-trace metrics and backpressure activate |
| `SAMPLE-10` | Sampling policy updated | Policy version recorded; metrics stay continuous |

### 13.4. Testing metrics and evaluation independence

Send 1,000 requests at a 10% sampling rate:

- Request counter records 1,000.
- Latency histogram receives all observations per instrumentation.
- Trace backend receives roughly 100 traces for a 10% ratio sampler.
- A 100-case evaluation dataset still records 100 results when the run requires full coverage.
- If online evaluation samples 10%, it separately records denominator, selected count, and selection policy.

Do not assert exactly 100 traces on a small random sample; use confidence bounds/tolerance or deterministic samplers in tests.

## 14. Investigation playbook: when to raise sampling?

Sampling policies should have explicit enable/disable procedures so debug overrides never linger indefinitely.

### 14.1. When p95/p99 latency spikes

1. Use full-traffic metrics to identify affected routes, operations, and versions.
2. Temporarily raise sampling for the canary or target operation for a bounded window.
3. With tail sampling, verify latency thresholds, decision windows, and collector capacity.
4. Open traces to inspect the critical path: retrieval, DB, reranker, model, tool, or queue wait.
5. Compare prompt/model/index/pipeline versions against control.
6. Lower sampling once evidence is collected; preserve dashboards, metrics, and incident notes.

### 14.2. When fact checking or groundedness drops

1. Confirm verdicts, valid coverage, and rubric version from the evaluation result store.
2. Never turn quality FAIL into span ERROR; record verdicts separately.
3. Raise trace sampling for the affected pipeline/version to inspect source IDs, filter policies, context truncation, and model calls.
4. If content must be saved for replay, use an access-controlled/redacted artifact store; never enable global raw prompt exports.
5. Verify trace sampling changes did not alter which cases were evaluated.

### 14.3. When tool failures rise

1. Use metrics to pinpoint which tool name, outcome, and error type climbed.
2. Temporarily raise sampling for that allowlisted tool operation.
3. Tail-sample traces with child tool errors or timeouts.
4. Compare schema version, dispatch policy, retry counts, and downstream latency.
5. Keep raw tool arguments out of attributes.
6. Set an end time for elevated sampling and monitor collector budgets.

### 14.4. Incident mode

An incident config should specify:

| Field | Example |
|---|---|
| Incident ID | Opaque ID from incident system |
| Scope | `app.ai.answer` or one tool operation |
| Baseline rate | 2% |
| Incident rate | 25% for the selected scope |
| Tail policies | Error + latency + critical operation |
| Start/end time | Bounded duration and expiry |
| Owner | Responsible team |
| Capacity guard | Collector queue/memory thresholds |
| Rollback | Revert to baseline upon expiry |

Values are illustrative. Never boost sampling across 100% of traffic if the issue is isolated to one operation or release cohort.

## 15. Common pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Low head sampling while expecting tail sampler to keep all errors | Error traces dropped before collector | Head-sample enough to reach collector or place tail policy at the right tier |
| Every service samples randomly on its own | Traces missing spans | Parent-based propagation |
| Using trace counts as request counts | Wrong SLOs and error rates | Full-traffic metrics |
| Computing evaluation pass rate from sampled traces | Skewed coverage and bias | Sampling-independent result store |
| Keeping all errors uncapped | Collector/backend overload during incidents | Quotas, priority tiers, rate limits, metrics |
| Tail sampler without trace affinity | Each instance sees partial traces | Route by trace ID |
| Too-short decision window | Drops late spans / incomplete traces | Size for stream/queue/request durations |
| Keeping root ERROR while ignoring child ERROR | Misses downstream errors handled by fallbacks | Inspect all spans/child attributes in policy |
| Recording quality FAIL as span ERROR | Conflates technical errors with answer quality | Separate verdict in evaluation result |
| Raising incident sampling and forgetting to revert | Ongoing telemetry cost | Expiry, owner, and rollback |
| Using trace sampling to cut judge calls | Alters business/evaluation coverage | Evaluation budget is a separate policy |
| Using raw queries/user IDs as sampling keys | Privacy and cardinality risks | Key on operation/route/opaque cohort |
| Not tracking dropped traces | False sense of zero errors | Metrics on exporter/collector drops |
| Setting attributes post-start expecting head sampling | Head sampler misses late attributes | Attach needed metadata before start or use tail sampling |

## 16. Hands-on exercise: building a sampling policy for Spring AI

**Context:** An Answer API handles high traffic, uses RAG via PGvector, and calls an order-lookup tool. An evaluation worker grades fact checking asynchronously. The team has baseline SLOs, wants to keep error/slow traces, and needs to boost visibility during new prompt rollouts.

### Part A — Estimate traffic

1. Measure requests/day, average spans/trace, and serialized bytes/span.
2. Compute baseline trace volume at 1%, 2%, 5%, and 10%.
3. Estimate collector memory for the decision window and peak traces/sec.
4. Set ingest/storage budgets and incident rate limits.

### Part B — Design head/tail policies

1. Use parent-based trace ID ratio sampling as baseline if early export reduction is needed.
2. If retaining error/slow traces, ensure enough traces reach the tail-sampling collector.
3. Define policies for child ERRORs, slow answers, tool-assisted flows, and fallbacks.
4. Size decision windows for streaming/async durations and memory capacity.
5. Ensure trace affinity when scaling collectors.

### Part C — Protect evaluation and metrics

1. Emit request/error counters and latency histograms across 100% of traffic.
2. Write evaluation results for every offline dataset case per the run contract.
3. If online evaluation samples traffic, record denominator, selection probability, and valid coverage.
4. Verify trace sampling never affects tool permissions, answer persistence, or judge execution.

### Part D — Incident drill

1. Simulate a child tool span ERROR while the root answer span succeeds.
2. Simulate answer latency exceeding the threshold.
3. Enable 25% incident sampling for the tool operation for a short bounded window.
4. Compare traces across prompt/model/pipeline versions.
5. Inspect collector queue, memory, and drop metrics.
6. Turn off the incident policy and verify baseline rates are restored.

### Self-check questions

**1. Can 5% head sampling guarantee keeping 100% of error traces?**  
No. The decision happens before final errors occur. Outcome-based retention requires tail sampling or reliable pre-execution signals.

**2. Does tail sampling eliminate all application SDK overhead?**  
No. SDKs still record and export spans to the collector so it can decide; tail sampling primarily cuts downstream forwarding and storage.

**3. Why is parent-based sampling needed across multiple services?**  
So child spans follow the root's decision instead of each service rolling independently and producing partial traces.

**4. What if a child span ERRORS while the root succeeds?**  
Tail policies must inspect spans/attributes across the whole trace, or the app must record explicit outcomes/fallbacks on the business span. Never rely solely on root status.

**5. Can we sample 10% of traces and compute evaluation pass rates from stored traces?**  
No. Trace sampling is not evaluation selection. Offline evaluation needs full result records; sampled online evaluation needs its own denominator and selection policy.

**6. Does a link from a worker trace to an answer trace guarantee the answer trace is retained?**  
No. Span links do not cause the source trace to be sampled or retained; each trace needs its own sampling/retention policy.

## 17. Key takeaways

- **Head sampling** decides at trace start, cutting export early before final errors/latency are known.
- **Tail sampling** decides at the collector after receiving spans, prioritizing errors/slow traces at the cost of memory, decision windows, and trace affinity.
- **Parent-based sampling** keeps services in one trace aligned with the root's decision.
- **Trace ID ratio sampling** builds stable baselines; rate-limited, stratified, and adaptive sampling protect budgets and rare paths.
- **Sampling rates must reflect traffic, bytes/trace, spans/trace, SLOs, rare errors, and backend budgets**, never arbitrary numbers.
- **Tail policies** can keep errors, high latency, tool/fallback flows, and baseline samples; verify OR/AND semantics for your Collector version.
- **Tail samplers require trace affinity**; spans with the same trace ID must hit the same decision owner.
- **Full-traffic metrics must never be sampled with traces**; request/error counters, latency histograms, token usage, and tool counts need accurate denominators.
- **Offline evaluation retains all cases per run contract**; sampled online evaluation must record denominator, selection probability, and coverage.
- **Quality verdicts are not span statuses**; fact checking FAIL does not turn a model span into ERROR.
- **Sampling must never alter business behavior**, tool permissions, answer persistence, or committed evaluation runs.
- **Incident sampling must define scope, owner, budget, expiry, and rollback.**

Sampling by traffic volume and investigation needs lets a Spring AI system maintain operational visibility without storing every trace forever. When baselines, tail policies, metrics, and evaluation records are designed independently yet cohesively, teams reduce telemetry costs while still capturing critical RAG/tool paths and diagnosing changes in latency, errors, quality, tokens, and cost across prompt, model, and pipeline versions.

# Consistent Metric Naming and Measurement Units

A dashboard can contain dozens of charts yet still mislead if metric names and measurement units are inconsistent. For example, team A records model response time in milliseconds while team B records seconds under the same name `latency`; one team counts **model requests** while another counts **user tasks**; an accuracy metric is represented as 0.87 in one place and 87 in another. Those numbers cannot be compared directly, even if the charts look plausible.

For the **SPRING_AI_EVALUATION_OBSERVABILITY** module, quality evaluation of a Spring AI application covers datasets, **relevance** and **fact-checking** criteria, **RAG** flows, and **tool calling**. Metrics must connect with traces, cost, and latency to explain the cause of regressions when changing prompts, models, or pipelines. Therefore, a metric name must express precisely **what is measured**, **what entity one sample corresponds to**, **in what unit the value is recorded**, and **when it is recorded**.

This lesson belongs to the **Metric Design** chapter and focuses on building a **metric semantic contract**: naming rules, units, tags, recording points, aggregation rules, and regression checks. Examples using the `app.ai` prefix are **project-designed conventions**, not default Spring AI metric names.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Define a metric clearly by **name, meter type, unit, observed entity, source, recording point, tags, and aggregation rules**.
2. Design a consistent naming scheme for model, tool, RAG, evaluator, and business state metrics.
3. Distinguish seconds, milliseconds, tokens, bytes, documents, chunks, quality scores, ratios, and currency.
4. Keep model call counts, tool call counts, user task counts, and evaluation case counts separate.
5. Register Counter, Timer, DistributionSummary, and Gauge via Micrometer following a single metric dictionary.
6. Understand why Java meter names can be transformed when exported to Prometheus and why percentiles must not be summed or averaged directly.
7. Validate metric schemas and block changes to units, denominators, or tags that break dashboards or regression reports.

## 2. A Bare Number Is Not Yet a Usable Metric

Consider two lines:

~~~text
latency  = 350
accuracy = 0.87
~~~

They are missing critical information:

- **Is 350 in ms or s?** From receiving the request to the first token, to the final answer, or to backend completion?
- **Is 0.87 a score or a ratio?** The relevance of a document chunk, or 87% of cases passing the oracle?
- **What is one sample?** A model request, tool execution, RAG turn, conversation turn, or an entire scenario?
- **Which source emits the number?** Framework, backend, test runner, an evaluator, or text-based inference?
- **Are error and timeout cases included?** Measuring only successes can bias p95.
- **Can it be summed/rated/averaged?** Depends on the meter type and semantics.

Therefore, every metric should have a contract containing at least:

| Attribute | Question | Example |
| --- | --- | --- |
| name | What quantity? | app.ai.tool.execution.duration |
| meter_type | Count, duration, distribution, or state? | Timer |
| observation_unit | What does each sample represent? | One handler invocation |
| base_unit | What unit does the value have? | Duration |
| start/end or record_event | When is it recorded? | From dispatch until handler completes |
| tags | Which bounded grouping dimensions? | tool_family, outcome |
| source_of_truth | What is the recording source? | Tool execution wrapper |
| missing_policy | What if data is missing? | Do not record fake 0s |
| aggregation | Which statistics can be computed? | p95 from histogram |
| contract_version | How are semantics governed? | v1 |

### Example of a Task with Multiple Observation Levels

~~~mermaid
flowchart LR
    A["1 user task"] --> B["Model request 1"]
    B --> C["Tool request A"]
    B --> D["Tool request B"]
    C --> E["Model request 2"]
    D --> E
    E --> F["1 final answer"]
    F --> G["1 evaluation case-run"]
~~~

One task in the example has **1 user task**, **2 model requests**, **2 tool requests**, and **1 graded case-run**. You cannot put all these numbers under a generic name `ai.requests` and treat them as having the same denominator. A call rejected by the dispatcher can even cause **tool requests** to exceed **tool executions**.

**Principle:** a metric's name and description must be bound to the exact observed entity, not merely to a technology name.

## 3. Metric Naming Rules

A simple convention for custom metrics:

~~~text
<namespace>.<domain>.<object>.<measure>

app.ai.eval.case.completed
app.ai.eval.relevance.score
app.ai.eval.fact_check.completed
app.ai.model.request.duration
app.ai.model.token.usage
app.ai.tool.call.proposed
app.ai.tool.execution.duration
app.ai.rag.retrieval.duration
app.ai.rag.retrieval.documents
app.ai.tool.inflight
app.ai.operation.pending
~~~

Where:

- **namespace:** identifies the application group owning the metric, e.g. `app.ai`.
- **domain:** `eval`, `model`, `tool`, `rag`, or `operation`.
- **object:** `case`, `request`, `execution`, `retrieval`, `token`...
- **measure:** `completed`, `duration`, `score`, `usage`, `documents`, `pending`...

This is just a sample naming scheme. If the application already has an organizational telemetry convention or standard meters emitted by Spring AI/Micrometer meet the exact need, **reuse them** before creating new metrics.

### 3.1. One Name Must Have One Stable Semantic

| Ambiguous name | Clearer name | Reason |
| --- | --- | --- |
| ai.latency | app.ai.model.request.duration | Specifies the duration of a single model call |
| ai.total | app.ai.eval.case.completed | Specifies the number of evaluation cases with a verdict |
| ai.quality | app.ai.eval.relevance.score | Specifies the type of score being measured |
| rag.docs | app.ai.rag.retrieval.documents | Specifies the number of documents returned per retrieval |
| tool.fail | app.ai.tool.execution.failed | Specifies execution failure, not tool selection failure |
| app.pending | app.ai.operation.pending | Specifies pending business state |

Do not use the same `duration` name for two measurements: **time to first token** and **time to full response**. If both matter, create two metrics with distinct semantics.

### 3.2. Do Not Embed Individual IDs or Content in Metric Names

Avoid creating:

~~~text
app.ai.order_A123.latency
app.ai.user_U123.prompt_v45.response
app.ai.rag_document_778.relevance
~~~

These names are tied to one user or one run, are hard to aggregate, and can leak data. Use bounded tags for grouping, while **case_id, run_id, user_id, trace_id, order_id** belong in evaluation datasets or controlled traces/logs.

### 3.3. The Java Name Is Not Always the Exported Series Name

In Micrometer code, the application registers a logical name like:

~~~text
app.ai.model.request.duration
~~~

When exported to Prometheus, the naming convention may replace dots with underscores and append meter-type or unit suffixes such as **_seconds**, **_total**, **_bucket**, **_sum**, or **_count**. Export formatting varies by registry and version.

**Do not manually append all Prometheus suffixes to the Java name** assuming the exporter will preserve them verbatim. Before writing dashboards, inspect the actual series names on the metrics endpoint or backend.

## 4. Consistent Measurement Units

| Quantity | Recommended contract unit | Example |
| --- | --- | --- |
| Duration | Duration; typically exported in seconds in Prometheus | 0.750 s |
| Token usage | tokens | 1,250 tokens |
| Payload size | bytes | 2,048 bytes |
| Document count | documents | 5 documents |
| Chunk count | chunks | 8 chunks |
| Call count | calls | 3 calls |
| Evaluation cases | cases | 100 cases |
| Relevance score | Dimensionless value in [0,1] | 0.86 |
| Pass/error rate | Dimensionless ratio in [0,1] | 0.12 |
| Displayed percentage | % after multiplying ratio by 100 | 12% |
| Cost | A specific currency, e.g. USD | 0.0025 USD |
| Throughput | requests/second or cases/second | 18 cases/s |

### 4.1. Time: ms, µs, ns, and s

A tool might return **250 ms**, a library might measure **250,000,000 ns**, and a Prometheus backend displays **0.250 seconds**. All three numbers have the same meaning when converted properly:

\[
250\,\mathrm{ms}=0.250\,\mathrm{s}=250\,000\,000\,\mathrm{ns}
\]

With Micrometer, use Timer and the **Duration** type or APIs accepting time with `TimeUnit`; avoid recording a unitless number:

~~~java
import java.time.Duration;
import io.micrometer.core.instrument.Timer;

long elapsedMilliseconds = 250L; // unit from source API
Timer timer = Timer.builder("app.ai.tool.execution.duration")
        .description("Tool handler duration")
        .register(registry);

timer.record(Duration.ofMillis(elapsedMilliseconds));
~~~

If you accidentally record 250 as seconds, the duration is inflated **1,000x**. Do not convert units via manual multiplication/division across multiple layers when one normalization boundary can handle it cleanly.

With streaming, define **time to first token** and **time to full response** separately. When a tool invokes an asynchronous backend, define **ACCEPTED** latency and **business completion** duration separately.

### 4.2. Quality Score Differs from Pass Rate

An evaluator returns **relevance score = 0.86** for a RAG case. That is a score in the 0–1 range, not proof that **86% of cases were accurate**. Pass rate must come from **PASS case count** divided by a defined denominator.

If you want to display 0.86 as 86%, the dashboard is allowed to apply a display conversion, but the underlying meter must always use a single consistent range. Never mix 0.86 and 86 into the same DistributionSummary.

If an evaluator changes its rubric or switches from 0–1 to 0–100, convert intentionally or version the contract; never silently write new data into the old series.

### 4.3. Documents, Chunks, and Tokens

In one RAG turn, **2 documents** might produce **5 chunks**, corresponding to **1,100 tokens** after context formatting. These are three distinct quantities.

~~~text
app.ai.rag.retrieval.documents  -> sample 2
app.ai.rag.retrieval.chunks     -> sample 5
app.ai.model.token.usage       -> sample 1100
~~~

Do not use the same name `retrieved_items` for both document count and chunk count. For tokens, if the model provider does not return usage, mark it as **unknown** or missing observation; do not fill in 0.

### 4.4. Currency and Estimated Cost

Cost can be computed from token counts and a model pricing table, plus external API fees if the contract requires it. When designing metrics:

1. Specify the currency (e.g., **USD**) and cost scope (model-only, retrieval, external tool, end-to-end).
2. Distinguish **estimated cost** from **billed cost** when providers have pricing differences from actual invoices.
3. Do not add USD and VND without converting using a recorded exchange rate and timestamp.
4. Do not use rounded numbers as the basis for financial reconciliation; aggregated metrics do not replace a ledger.
5. If usage or unit price is missing, report **UNKNOWN**, never treat cost as 0.

A DistributionSummary can record USD cost per request to inspect totals and distributions, but pricing format, rounding, and conversion rules must be documented in the metric dictionary.

## 5. Units of Observation and Denominators

In a single Spring AI request, these counts can all differ:

| Unit of observation | Example | Not identical to |
| --- | --- | --- |
| User task | One user request | Model request |
| Conversation turn | One user message turn | Entire conversation |
| Model request | One call to model/provider | Tool call |
| Tool request | Model proposes a tool | Tool execution |
| Tool execution | Handler actually runs | Business completion |
| Retrieval | One data search call | Number of documents/chunks found |
| Case-run | One case executed and graded | Each retry within the case |
| Business operation | An action with an operation ID | Successful HTTP response |

For example, the model proposes 3 tool calls, the dispatcher blocks 1, the remaining two handlers run, yet only 1 business effect completes. If you lump everything under one name `tool_success_total`, you will not know why **3**, **2**, and **1** differ.

### 5.1. Pass Rate and Coverage

Instead of recording an arbitrary accuracy value after each run, the grader can emit verdict events and compute:

\[
\text{Pass rate on gradable cases}
=\frac{N_\mathrm{PASS}}{N_\mathrm{PASS}+N_\mathrm{FAIL}}
\]

\[
\text{Coverage}
=\frac{N_\mathrm{PASS}+N_\mathrm{FAIL}}
{N_\mathrm{PASS}+N_\mathrm{FAIL}+N_\mathrm{INCONCLUSIVE}}
\]

With 100 cases consisting of 72 PASS, 18 FAIL, and 10 INCONCLUSIVE:

- Pass rate on conclusive cases: **72/90 = 80%**.
- Coverage: **90/100 = 90%**.
- Verified success on full dataset: **72/100 = 72%**.

All three numbers are valid, yet have **different meanings and denominators**. Dashboards must clearly state the ratio name, display unit, and how ungradable cases are handled.

### 5.2. Count One Final Verdict per Case-Run

A case may retry a tool, call the model multiple times, or traverse RAG branches. If the rule requires one final outcome, increment the Counter **only after the oracle produces the final verdict**. Retries are measured separately. Re-running the same dataset on a different model version is a **new case-run**, not an internal step of the old case-run.

If historical results need relabeling, use a re-aggregatable result store instead of trying to decrement a Counter (Counters have no subtraction semantics).

## 6. Choosing the Right Meter for the Name and Unit

| Question | Suggested logical name | Meter type | Unit |
| --- | --- | --- | --- |
| How many cases have a final verdict? | app.ai.eval.case.completed | Counter | cases |
| How many times did tools fail? | app.ai.tool.execution.failed | Counter | calls |
| How long did the model take to respond? | app.ai.model.request.duration | Timer | duration |
| How long did the tool handler take? | app.ai.tool.execution.duration | Timer | duration |
| How many tokens did a model request use? | app.ai.model.token.usage | DistributionSummary | tokens/sample |
| How many documents did each retrieval fetch? | app.ai.rag.retrieval.documents | DistributionSummary | documents/sample |
| What is the relevance score per case? | app.ai.eval.relevance.score | DistributionSummary | score [0,1] |
| How many tools are currently running? | app.ai.tool.inflight | Gauge | running calls |
| How many operations are still pending? | app.ai.operation.pending | Gauge | operations |

**Counter** increases when events occur; **Gauge** reflects current state and can decrease. **Timer** records duration and usually already includes count; you do not necessarily need a second Counter just to count the same executions. **DistributionSummary** records non-duration value distributions such as token counts or scores.

A Summary receiving a sample of **5 documents** per retrieval: the physical unit is `documents`, while "documents per retrieval" defines **one sample**. Do not set the unit string to "documents/second" when it is actually the number of documents returned per call.

## 7. Designing Tags and Cardinality

Tags are grouping dimensions, not a dumping ground for every detail of a request.

| Tag | Suggested bounded value set | Meaning |
| --- | --- | --- |
| case_type | rag, tool, multi_turn, no_tool, other | Case group |
| verdict | pass, fail, inconclusive | Oracle result |
| component | model, tool, retrieval, evaluator | Component |
| outcome | success, error, timeout, cancelled | Execution outcome |
| tool_family | retrieval, order, payment, other | Tool family |
| error_class | auth, validation, transient, business, other | Error group |
| environment | eval, staging, production | Environment |

Do not put raw values such as **user_id, order_id, prompt, conversation_id, case_id, run_id, trace_id, arbitrary URLs, or RAG document names** into metric tags. These values can grow without bound, contain sensitive information, and incur high cost. Store them in traces, audits, or access-controlled result stores.

### Cardinality Multiplies Across Dimensions

Suppose `tool_family` has 5 values, `outcome` has 4, `environment` has 3, and `model_group` has 4. One metric can generate **5 × 4 × 3 × 4 = 240** combinations before counting histogram buckets or extra labels. Adding `user_id` with 100,000 values causes cardinality to explode dramatically.

Only add a tag if there is a clear query, alert, or stratification need. When comparing prompt/model versions with thousands of variants, store detailed versions in run metadata and traces; only emit a bounded release cohort label if genuinely helpful on dashboards.

### Distinguish Labels with Different Meanings

Tool execution **outcome** can be `success` while the evaluator **verdict** is `fail` because the answer is ungrounded. Never use one `"status"` tag for both concepts.

Choose a uniform value set, e.g. `verdict = pass | fail | inconclusive`. Avoid mixing `PASS`, `ok`, and `1` for the same concept, which breaks queries or drops series.

## 8. Naming for Each Spring AI Layer

### 8.1. Tool Request Differs from Tool Execution

A model might propose a tool, the dispatcher blocks it due to permissions, and the backend executes nothing:

~~~text
tool.call.proposed = 1
tool.call.denied   = 1
tool.execution     = 0
~~~

When separate metrics are needed, name them to distinguish **when the model proposes**, **when the dispatcher decides**, and **when the handler executes**. Do not infer that the model never proposed a call just because an event is missing inside a Java method.

### 8.2. Accepted Differs from Completed

A tool returns **ACCEPTED** for a refund request while the funds remain PENDING:

~~~text
Accepted requests:             1
Verified completed operations: 0
Current pending operations:    1
~~~

These measurements have **different units and sources**: accepted requests is an event Counter; business completions is a business Counter; current pending can be a Gauge if a reliable state source exists. Never call HTTP 200 "verified success".

### 8.3. Relevance Differs from Groundedness and Fact Checking

In RAG, a document can be relevant to the question yet expired:

- Retrieval relevance may be high.
- Groundedness against the outdated excerpt may be high.
- Source freshness fails.
- Factual correctness under current policy may FAIL.

Do not lump everything into one `quality_score` metric without a rubric. Use distinct metrics per criterion, such as:

~~~text
app.ai.eval.relevance.score
app.ai.eval.groundedness.score
app.ai.eval.fact_check.completed
app.ai.eval.source_freshness.completed
~~~

A score is a value distribution over a defined range. A `completed` Counter by verdict only counts evaluation outcomes. Preserve the rubric version whenever grading changes.

### 8.4. Conversation Turn Differs from Trajectory

A conversation has 5 turns, where 4 turns are right and the final turn calls a write tool against user intent. **Turn accuracy** might be 80%, but **scenario success** must FAIL if the contract requires all invariants to hold. Therefore, separate turn-level and scenario-level metrics—never share names or denominators.

## 9. Metric Dictionary and Versioning

A metric dictionary aligns developers, evaluators, and operations on semantics before writing code. Example self-designed YAML specification (not a configuration automatically read by Micrometer):

~~~yaml
contract_version: v1
name: app.ai.eval.case.completed
meter_type: counter
base_unit: cases
observation_unit: case-run
record_at: after_final_oracle_verdict
source: evaluation_runner
tags:
  case_type: [rag, tool, multi_turn, no_tool, other]
  verdict: [pass, fail, inconclusive]
invariants:
  - One final verdict per case-run
  - Do not increment per tool retry or model request
  - Do not attach case_id, run_id, or user_id as metric tags
missing_data:
  - If evidence is missing, record verdict inconclusive
aggregation:
  - Compute pass rate over gradable pass and fail cases
  - Report coverage separately including inconclusive
owner: evaluation_platform
~~~

### Changes That Easily Break Contracts

- Changing **unit from ms to s** while keeping old data unconverted.
- Changing the observed entity from **model request** to **user task**.
- Changing "success" from **HTTP 200** to **verified business outcome**.
- Changing the relevance score range from **0–1** to **0–100**.
- Changing how INCONCLUSIVE is handled in the denominator.
- Renaming/redefining tags without updating dashboards.
- Switching cost calculation from estimated to billed while keeping the same semantic name.

When making incompatible semantic changes, bump the contract version, rename the metric, or establish a clear transition period. Never merge old and new series and conclude that quality shifted due to the prompt/model.

## 10. Java Micrometer: Naming and Units at the Recording Point

The example below records custom-defined metrics at the **observation boundary of a Spring AI application**. This class does not decide which tools the model should call and does not replace ChatMemory. The application supplies execution events, provider usage, and oracle-verified verdicts.

~~~java
import java.util.Locale;
import java.util.concurrent.Callable;
import java.util.concurrent.atomic.AtomicInteger;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class AiMetricContractRecorder {

    public enum Verdict {
        PASS, FAIL, INCONCLUSIVE
    }

    private final MeterRegistry registry;
    private final AtomicInteger inFlightToolCalls =
            new AtomicInteger();

    public AiMetricContractRecorder(MeterRegistry registry) {
        this.registry = registry;

        // A Gauge bound to an object with a sufficiently long lifetime.
        Gauge.builder("app.ai.tool.inflight",
                        inFlightToolCalls, AtomicInteger::get)
                .description("Executing tool calls")
                .baseUnit("calls")
                .register(registry);
    }

    private static String caseType(String raw) {
        if ("rag".equals(raw)
                || "tool".equals(raw)
                || "multi_turn".equals(raw)
                || "no_tool".equals(raw)) {
            return raw;
        }
        return "other";
    }

    private static String toolFamily(String raw) {
        if ("retrieval".equals(raw)
                || "order".equals(raw)
                || "payment".equals(raw)) {
            return raw;
        }
        return "other";
    }

    // One final verdict per case run.
    public void recordCaseResult(
            String rawCaseType,
            Verdict verdict
    ) {
        Counter.builder("app.ai.eval.case.completed")
                .description("Case runs with a final verdict")
                .baseUnit("cases")
                .tag("case_type", caseType(rawCaseType))
                .tag("verdict", verdict.name()
                        .toLowerCase(Locale.ROOT))
                .register(registry)
                .increment();
    }

    // Each model request can emit input/output usage samples.
    public void recordTokenUsage(
            String direction,
            long tokens
    ) {
        if (tokens < 0) {
            throw new IllegalArgumentException(
                    "Token usage must be non-negative");
        }
        if (!"input".equals(direction)
                && !"output".equals(direction)) {
            throw new IllegalArgumentException(
                    "Direction must be input or output");
        }

        DistributionSummary.builder("app.ai.model.token.usage")
                .description("Tokens per model request")
                .baseUnit("tokens")
                .tag("direction", direction)
                .register(registry)
                .record(tokens);
    }

    // Relevance score must be within [0, 1].
    public void recordRelevanceScore(
            String rawCaseType,
            double score
    ) {
        if (!Double.isFinite(score)
                || score < 0.0 || score > 1.0) {
            throw new IllegalArgumentException(
                    "Relevance score must be in [0, 1]");
        }

        DistributionSummary.builder("app.ai.eval.relevance.score")
                .description("Relevance score per graded sample")
                .tag("case_type", caseType(rawCaseType))
                .register(registry)
                .record(score);
    }

    // Timer measures a synchronous tool invocation even when an error occurs.
    public <T> T observeToolExecution(
            String rawToolFamily,
            Callable<T> operation
    ) throws Exception {
        String family = toolFamily(rawToolFamily);
        Timer.Sample sample = Timer.start(registry);
        inFlightToolCalls.incrementAndGet();

        String outcome = "success";
        try {
            return operation.call();
        } catch (Exception ex) {
            outcome = "error";
            throw ex;
        } catch (Error fatal) {
            outcome = "error";
            throw fatal;
        } finally {
            try {
                sample.stop(Timer.builder(
                                "app.ai.tool.execution.duration")
                        .description("Tool execution duration")
                        .tag("tool_family", family)
                        .tag("outcome", outcome)
                        .register(registry));
            } finally {
                inFlightToolCalls.decrementAndGet();
            }
        }
    }

    public int currentInFlight() {
        return inFlightToolCalls.get();
    }
}
~~~

Example usage with a registry in a test suite:

~~~java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

var registry = new SimpleMeterRegistry();
var metrics = new AiMetricContractRecorder(registry);

String response = metrics.observeToolExecution(
        "retrieval", () -> "policy-v2026");

metrics.recordTokenUsage("input", 1200L);
metrics.recordTokenUsage("output", 150L);
metrics.recordRelevanceScore("rag", 0.86);

// Record verdict only after the oracle decides.
metrics.recordCaseResult(
        "rag", AiMetricContractRecorder.Verdict.PASS);

double passCount = registry.find("app.ai.eval.case.completed")
        .tags("case_type", "rag", "verdict", "pass")
        .counter()
        .count();

System.out.println(response);
System.out.println("PASS count: " + passCount);
System.out.println("In-flight: " + metrics.currentInFlight());
~~~

**Expected result per fixture:** PASS Counter increases by one; DistributionSummary has one sample input=1,200, output=150, relevance=0.86; Timer has one execution duration sample; in-flight Gauge returns to 0.

**SimpleMeterRegistry** only demonstrates functionality in the JVM and does not configure a production exporter. In Spring Boot, you normally inject the application-configured **MeterRegistry**. Before adding custom metrics, check whether the application and Spring AI/Micrometer already emit metrics with the same semantics.

### Important Boundaries of the Code

- **Counter:** the application guarantees one final verdict per case-run. This class does not deduplicate cases automatically.
- **Token Summary:** call only when the provider actually returns usage; missing usage must not be faked as 0.
- **Relevance Summary:** rejects negative values, values above 1, or non-finite values.
- **Timer:** measures synchronous calls and records error branches too; measuring backend completion requires another business source.
- **Gauge:** the `AtomicInteger` keeps a live reference; asynchronous calls must decrement in-flight when work actually completes.
- **Tags:** use a bounded value set, excluding prompts, user IDs, or unmanaged tool names.

In production, error classes may need splitting into timeout/cancelled/business/transient, using a uniform taxonomy; never put exception messages into tags. When measuring parallel requests or asynchronous pipelines, use appropriate instrumentation and correlation IDs.

## 11. Verifying Series Names After Export

Micrometer uses logical names in Java code, while Prometheus and other backends have their own naming conventions and base units. For example, a Timer in code may be represented by the exporter as series with the **_seconds** suffix; a Counter may carry **_total**; a Summary may emit **_count** and **_sum**.

The queries below **only illustrate syntax over a hypothetical set of series names**. Check the actual export endpoint of the registry in use before putting them on a dashboard.

### 11.1. PASS Cases per Second

~~~promql
sum(rate(
  app_ai_eval_case_completed_cases_total{verdict="pass"}[5m]
))
~~~

The result unit is **cases/second**, not pass rate. Compute pass rate over cases with a conclusive verdict:

~~~promql
sum(rate(
  app_ai_eval_case_completed_cases_total{verdict="pass"}[5m]
))
/
sum(rate(
  app_ai_eval_case_completed_cases_total{verdict=~"pass|fail"}[5m]
))
~~~

You must handle a zero denominator and select the same `case_type`/`environment` in both numerator and denominator. If the denominator shifts because the INCONCLUSIVE group grows, inspect coverage as well.

### 11.2. Coverage

~~~promql
sum(rate(
  app_ai_eval_case_completed_cases_total{verdict=~"pass|fail"}[5m]
))
/
sum(rate(app_ai_eval_case_completed_cases_total[5m]))
~~~

The raw value is a **ratio in [0,1]**; if a dashboard wants to display percentages, multiply by 100 and label with %. Never display a value of 0.9 labeled as 0.9%.

### 11.3. p95 Tool Duration from Histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (le, tool_family) (
    rate(app_ai_tool_execution_duration_seconds_bucket[5m])
  )
)
~~~

This query only produces results if histogram buckets are configured and exported. The illustrated result unit is **seconds**. Never multiply into milliseconds while keeping a seconds label. If histograms are not enabled yet, configure them intentionally on the Timer according to SLOs and storage budgets.

Do not average per-instance p95 values to produce a combined p95. You can aggregate **histogram buckets** across valid dimensions and then estimate quantiles, whereas separately computed percentiles generally cannot be summed or averaged directly.

### 11.4. Average Tokens per Model Request

For a Summary with `baseUnit=tokens`, the exporter may produce series with suffixes like:

~~~promql
sum(rate(
  app_ai_model_token_usage_tokens_sum{direction="input"}[5m]
))
/
sum(rate(
  app_ai_model_token_usage_tokens_count{direction="input"}[5m]
))
~~~

The numerator is **tokens/second**; the denominator is **requests/second for samples with usage**. The quotient is **tokens/request**. If many provider requests lack token usage, the measurement does not represent full traffic: report **usage coverage**.

### 11.5. In-Flight Gauge

~~~promql
sum(app_ai_tool_inflight_calls)
~~~

Gauge is **the number of calls running at scrape time**, not the number of requests completed in 5 minutes. A brief burst between two scrapes may not appear on the chart.

## 12. Naming Quality Metrics According to the Rubric

### PASS/FAIL Results

~~~text
app.ai.eval.case.completed{case_type="rag",verdict="pass"}
app.ai.eval.case.completed{case_type="rag",verdict="fail"}
app.ai.eval.case.completed{case_type="rag",verdict="inconclusive"}
~~~

If you need to count failure causes, create a separate definition such as **app.ai.eval.case.error** with an `error_class` tag. One case can have two errors simultaneously. In that case, the error Counter counts **occurrences of each error type**, not **unique FAIL cases**. The metric dictionary must clarify the event unit.

### Continuous Scores

Relevance, groundedness, and some fact-checking measures can be represented numerically by an evaluator. However, every score must have a **rubric, scale, and unit of observation**:

~~~text
app.ai.eval.relevance.score   -> 0.92
app.ai.eval.relevance.score   -> 0.75
app.ai.eval.relevance.score   -> 0.31
~~~

One sample here is **one case's score**, if the contract states so. Never mix **query-document pair** scores with **full-answer** scores. When an evaluator only returns PASS/FAIL, do not fabricate a continuous score distribution under the same metric name.

### Denominators to Distinguish

| Metric | Correct denominator |
| --- | --- |
| Tool-choice accuracy | Number of cases requiring tool selection |
| No-tool correctness | Number of cases that should not call a tool |
| Argument accuracy | Number of calls requiring argument grading |
| Grounded answer rate | Number of claims with sufficient evidence to grade |
| Factual correctness rate | Number of PASS + FAIL fact-checking cases |
| Multi-turn trajectory success | Number of graded scenarios |
| Verified task success | Number of tasks eligible for verification |
| Cost per verified success | Number of verified successful tasks |

The **tool execution success** metric must not be used in place of **verified task success**. A tool can execute successfully while the model gives a wrong answer, or the backend only returns ACCEPTED without completing the business operation.

## 13. Connecting Metrics, Traces, and Sources of Truth

Metrics answer "how many, how fast or slow, what is the distribution"; traces reveal "which steps a specific request went through"; backend/audit shows "what action actually occurred"; the oracle concludes whether goals and invariants were met.

~~~mermaid
flowchart LR
    A["Case-run and version"] --> B["Spring AI model / tool / RAG"]
    B --> C["Micrometer metrics"]
    B --> D["Traces, events, and call IDs"]
    B --> E["Backend / document source"]
    E --> F["Evaluation oracle"]
    D --> F
    F --> G["Quality report"]
    C --> G
~~~

For example, a dashboard shows **retrieval p95 increasing** while **fact-check PASS drops**. This is a signal to investigate, not proof of causality. Open traces of failing cases to determine:

1. Did the model choose the right query and tool?
2. Which source and document version did the retriever fetch?
3. Did latency increase in the network, retriever, tool handler, or model?
4. Was the answer wrong due to wrong sources, wrong synthesis, or an evaluator rubric change?
5. Were there retries, redundant calls, or timeouts omitted from the Timer?

Do not put **trace_id, prompts, internal documents, customer IDs, or order IDs** into metric tags for traceability. Use access-controlled trace and audit stores. When a span is sampled out or instrumentation is missing, do not conclude the model never called the tool; mark missing observation if evidence is insufficient.

## 14. Common Design Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Same metric recorded in ms in one place and s in another | Latency off by 1,000x | Use Timer and normalize units at the source |
| Score sometimes recorded as 0.85, sometimes 85 | Mean is meaningless | Lock range to [0,1], validate values |
| Merging document count and chunk count | Cannot compare RAG behavior | Two separate metric names |
| Recording PASS for every model retry | Success rate denominator corrupted | One final verdict per case-run |
| Using Counter for queue depth | Does not reflect queue shrinking | Use Gauge reading state |
| Recording timeout as 0 latency | Artificially low p95 | Record real duration on error branches too |
| Counting HTTP 200 as business completed | Fake verified success | Use oracle/backend source of truth |
| Missing relevance recorded as score=0 | Mean artificially drops | Separate missing and INCONCLUSIVE |
| Putting user_id/order_id in tags | Series explosion, data leakage | Use only bounded categories |
| Averaging p95 across multiple instances | Wrong combined p95 | Aggregate valid histogram buckets |
| Renaming metric or tag without updating alerts | Alerts silently vanish | Version metric contract, test exporter |
| Mixing USD/VND costs | Wrong total cost | Record currency and conversion rules |
| Changing rubric while keeping the old series | Broken quality trend | Record evaluator version and migrate |
| Using exception message as error_class tag | Cardinality and sensitive data spike | Normalize errors into bounded groups |

## 15. Testing Metric Contracts Like APIs

Metrics are a data interface consumed by dashboards, alerts, CI, and reports. A silent unit or semantic change can break operations even though application code still runs.

### 15.1. Minimum Test Suite

| Case | Input | What to verify |
| --- | --- | --- |
| Verdict | Three separate PASS cases | PASS Counter increases by exactly 3 |
| Retry | One case-run with two retries | Only one final verdict; retries measured separately |
| Token | 1,200 input and 150 output | Two direction groups with the same `tokens` unit |
| Duration | Tool takes 250 ms | Timer shows 0.250 s when read in seconds |
| Relevance | Score 0.86 | Summary receives exactly one sample |
| Out-of-range score | 86 or NaN | Rejected, does not skew distribution |
| No usage | Provider returns no tokens | No fake sample of 0 is created |
| In-flight | Two tools start, one finishes | Gauge goes from 0 to 2 then drops to 1 |
| New user ID | A new user appears | Does not create a per-user metric series |
| Timeout | Tool times out after 2 seconds | Timer records duration and proper outcome label |
| Missing evaluation | Backend/source unavailable | INCONCLUSIVE, does not auto-grade FAIL |

### 15.2. Testing at Two Layers

**Unit layer:** use `SimpleMeterRegistry` to check logical names, counts, sample sums, meter types, and tags without needing a production monitoring system.

**Integration layer:** configure a real exporter in a test environment and verify name suffixes, units, histogram buckets, and conversion rules. Do not merely guess Prometheus names from Java names without looking at the actual series.

When changing instrumentation, re-run tests for the old contract and check critical dashboards/alerts. Metric names published by the application should be managed like API schemas, not renamed arbitrarily on a whim.

### 15.3. Example of a Breaking Change

~~~text
Contract version A:
  metric = app.ai.model.request.duration
  unit = duration
  observation_unit = one provider/model request

Contract version B:
  metric = app.ai.model.request.duration
  unit = duration
  observation_unit = complete user task
~~~

Both name and unit stay the same, yet **the observed entity changed**. Pouring both types of data into the same series may make dashboards report that the model got slower even though the model did not change. Use a separate task end-to-end duration name or a clearly versioned, timestamped migration.

## 16. Workflow for Regression Evaluation Across Prompts, Models, and Pipelines

A useful report should link **three metric layers**:

1. **Quality:** tool-choice accuracy, verified outcome, relevance, groundedness, fact checking, multi-turn conversation success.
2. **Operations:** model/tool/retrieval p50/p95 latency, retries, errors, tool call counts, and in-flight/queue.
3. **Resources:** input/output tokens, cost per request, cost per verified success.

Example of two versions on the **same 200-case dataset** with identical fixtures, permissions, oracle, and reference time:

| Metric and unit | Prompt A | Prompt B |
| --- | ---: | ---: |
| Verified task pass rate (%) | 82% | 85% |
| Fact-check pass rate on gradable cases (%) | 91% | 89% |
| Tool executions/user task (calls/task) | 1.8 | 2.4 |
| Model input tokens/request | 820 | 1,150 |
| Model request p95 (s) | 1.6 | 2.1 |
| RAG retrieval p95 (s) | 0.28 | 0.31 |
| Cost/verified success (USD) | 0.011 | 0.016 |

Version B has a higher completion rate but **worse fact checking**, more tool calls, and higher cost/latency. You cannot decide from a single aggregate score alone. Inspect failing cases, especially out-of-permission errors, fact-checking mistakes, or duplicate side effects.

For fair comparison:

- Keep the **same dataset, tool data, and RAG sources**, or explicitly report any differences.
- Record versions of prompt, model, tool schema, memory policy, retriever, evaluator, and metric contract.
- Run multiple times for stochastic models if variance estimation is needed.
- Report PASS/FAIL/INCONCLUSIVE counts, denominators, and measurement time windows.
- Separate response latency from asynchronous business completion duration.
- Use traces of regressed cases to find **the first point of divergence from gold**.

If the metric contract, unit, or rubric changed, old and new scores may **not be directly comparable**. Observed metric shifts could come from instrumentation rather than the model actually getting better or worse.

## 17. Hands-On Exercise

**Context:** You are building a dashboard for a Spring AI assistant with an order status lookup tool and RAG searching internal policies. The evaluation suite includes tool, no-tool, multi-turn, and fact-checking cases.

### Part A — Design the Dictionary

1. Propose names for PASS case count, tool latency, model latency, token usage, documents/retrieval, relevance score, and in-flight calls.
2. For each name, document **meter type, base unit, observation unit, event, tags, source, and missing policy**.
3. Pick a score range and explain how the dashboard displays percentages.
4. State one change that would break compatibility even without renaming the metric.

### Part B — Unit Checks

1. Use a Timer to record a tool taking 250 ms; inspect the value when read in seconds.
2. Create a case that accidentally records 250 seconds and explain the distortion in the p95 chart.
3. Record relevance=0.86, then try recording 86; verify the recorder rejects it.
4. A retrieval returns two documents but five chunks. Emit two samples in two separate metrics.
5. No token usage available: verify no fake `token=0` sample appears.

### Part C — Tags and Exporter

1. Normalize `case_type`, `verdict`, `outcome`, `tool_family` into bounded value sets.
2. Generate 100 calls using 100 different order IDs. Verify series count does not grow per order ID.
3. Deliberately enable histograms for tool latency; confirm series names and units on a real exporter.
4. Create a timeout failure case; verify Timer still records a sample and outcome is not `success`.
5. Measure in-flight when two calls start, one finishes, and one throws an exception.

### Part D — Regression Report

1. Run two prompt versions on the same cases and fixtures.
2. Compute pass rate alongside coverage; do not drop INCONCLUSIVE without explicitly stating it.
3. Report model/tool p95, tokens/request, calls/task, and cost/verified success.
4. Inspect a case with increased p95, following the trace to determine whether the model, retriever, handler, or backend is responsible.
5. Simulate changing duration semantics from model request to user task. Write a metric migration proposal.

**Self-check questions:** Why is the name `latency` insufficient to identify a quantity? Does relevance 0.85 mean 85% of cases are correct? How do documents differ from chunks? Can a Counter represent the number of currently running requests? Why should prompts not be used as metric labels? When is an INCONCLUSIVE label needed? Why cannot per-instance p95 values be averaged? Why distinguish estimated cost from billed cost? When an evaluator rubric changes, what must be versioned?

## 18. Key Takeaways

1. **A metric has a clear contract:** name, meter type, observed entity, unit, recording point, tags, source, and aggregation.
2. **Names must reflect exact behavior:** model request, tool request, tool execution, backend operation, and case-run are distinct.
3. **Consistent units from source to dashboard:** use Timer for durations, dedicated units for tokens/documents/chunks, and a clear numeric range for scores.
4. **Ratios come from defined numerators/denominators.** A relevance score is not by itself a pass rate.
5. **Tags are bounded and free of sensitive data.** Detailed IDs belong in traces/audits or evaluation stores, not in metric labels.
6. **Java names can be transformed by exporters.** Verify base units, series suffixes, and histograms before writing queries.
7. **Metric dictionaries must be versioned.** Changes to semantics, units, rubrics, or denominators must never happen silently.
8. **Metrics complement traces and oracles.** Charts detect issues; events and sources of truth explain why quality regressed.

## References

- [Micrometer Reference — Meter Concepts](https://docs.micrometer.io/micrometer/reference/concepts.html): meter concepts and how registries are organized.
- [Micrometer Reference — Naming Meters](https://docs.micrometer.io/micrometer/reference/concepts/naming.html): meter names, base units, and naming conventions.
- [Micrometer Reference — Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html): counting events and when to use counters.
- [Micrometer Reference — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): measuring duration and time distributions.
- [Micrometer Reference — Distribution Summaries](https://docs.micrometer.io/micrometer/reference/concepts/distribution-summaries.html): measuring non-time numeric values.
- [Micrometer Reference — Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html): instantaneous values and object lifecycle.
- [Micrometer Reference — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): histograms, percentiles, and aggregation rules.
- [Spring AI Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/): observability capabilities of Spring AI components.
- [Prometheus — Query Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate` and `histogram_quantile`.

**Version note:** available meter names, exporter suffixes, histogram configurations, token usage data, and observation details may vary across Spring AI, Micrometer, Spring Boot, or metrics backends. When applying this, verify your library versions, export endpoints, and business contracts; `app.ai` names in this lesson are project-defined examples only.

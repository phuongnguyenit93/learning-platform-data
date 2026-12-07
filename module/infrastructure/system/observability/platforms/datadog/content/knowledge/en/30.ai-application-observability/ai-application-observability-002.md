# Distinguishing LLM Workflow Monitoring from AI Infrastructure Monitoring

An AI assistant can give a wrong answer while CPU, memory, network, and GPU all operate normally. Another system can produce a good answer yet force users to wait too long because the inference queue is congested. Both situations require different layers of data to explain.

LLM workflow monitoring focuses on the work the application performs: fetching context, calling models, choosing tools, processing results, and generating answers. AI infrastructure monitoring focuses on the resources and platform serving that work: hosts, containers, GPUs, network, storage, schedulers, and model servers.

In Datadog, these layers complement each other through traces, metrics, logs, and deployment context. This lesson establishes how to separate scopes, choose signals, and investigate an AI application without inferring answer quality from hardware health.

The applications, figures, and thresholds in this lesson are learning examples. They are not default thresholds, pricing tables, or quality guarantees of any model provider.

## 1. Clarifying Terminology Before Choosing Monitoring Views

Current Datadog documentation under the `llm_observability` path uses the name **Agent Observability** for the capability to observe LLM applications and AI agents. This lesson uses "LLM workflow monitoring" to emphasize the subject being observed, covering both fixed flows and dynamic agent flows. [Agent Observability overview](https://docs.datadoghq.com/llm_observability/).

Distinguish the meanings of "agent":

| Term | Meaning in this lesson |
| --- | --- |
| AI agent | A component that uses a model to decide actions or processing steps |
| Datadog Agent | The telemetry collection process running in the monitored environment |
| Agent Observability | The capability in Datadog to observe and evaluate LLM/AI agent applications |

An application that only calls a model once may still need LLM observability. Conversely, installing the Datadog Agent on the host running the application does not automatically provide semantic traces for retrieval, tool calls, or workflow outcomes.

Also distinguish four units:

- **Request**: a single interaction received by the application.
- **Workflow**: the work the application performs to handle that interaction.
- **LLM call**: a single model invocation within the workflow.
- **Infrastructure resource**: where part of the work is executed.

One request can generate multiple LLM calls and multiple tool calls. One GPU can serve multiple requests; one request can also traverse multiple services and resources. Therefore, counting one unit type and labeling it as another distorts ratios and costs.

## 2. Two Observability Layers Answer Different Questions

| Aspect | LLM workflow monitoring | AI infrastructure monitoring |
| --- | --- | --- |
| Primary subject | Interactions, workflows, processing steps, model calls | Hosts, Pods, GPUs, network, storage, model servers |
| Central question | What did the application do, and did it complete the job correctly? | Is the platform healthy with enough capacity to serve? |
| Observation units | Traces, spans, evaluations, feedback | Resource metrics, system logs, events, workload status |
| Latency examples | Retrieval, tools, LLM calls, end-to-end workflow | Queueing, scheduler, model serving, network, I/O |
| Failure examples | Wrong tool selected, missing context, answer fails criteria | OOM, restarts, GPU errors, throttling, disk/network pressure |
| Cost examples | Tokens, call counts, retries, cost per task | GPU/CPU hours, idle resources, provisioned capacity |
| Context to preserve | Prompt/model/data versions, task type, outcome | Cluster, node, Pod, device, deployment, team |
| Typical decisions | Adjust prompt, retrieval, tool contract, orchestration | Adjust capacity, scheduling, resource limits, hardware |

This boundary is not strictly determined by metric names. TTFT may be measured at the LLM client, gateway, or model server. Each measurement has its own start timestamp and scope. You need to know **where it is measured** rather than assuming values with the same name are equivalent.

A practical rule:

```text
To know which application step caused a problem:
    inspect workflow structure and step outcomes.

To know why the serving environment is congested or failing:
    inspect the service, model server, and related resources.

To know whether users received a useful result:
    use outcome criteria or appropriate evaluations.
```

A thorough investigation often crosses all three questions, but do not jump to conclusions about the third question solely from data belonging to the second.

## 3. Choosing Scope by Deployment Architecture

### 3.1. Application Calling an External Model API

```mermaid
flowchart LR
    U["User"]
    API["Assistant API"]
    R["Retrieval and document store"]
    T["Business tools"]
    P["Model provider API"]

    U --> API
    API --> R
    API --> T
    API --> P
```

The operations team controls the assistant API, data store, and tools. The provider's GPUs are outside the team's internal telemetry scope.

Data that can be collected:

| System part | Example signals |
| --- | --- |
| Assistant API | Request latency, errors, CPU/RAM, workflow trace |
| Retrieval | Duration, returned documents, timeouts, index version |
| Tool | Operation name, permitted arguments, status, duration |
| Model API | Transport errors, rate limits, latency, returned usage |
| Application outcome | Answer passing criteria, feedback, completed tasks |

If the provider responds slowly while application CPU is low, scaling up Pods may not improve latency. If the provider returns rate limits, sending more concurrent requests can make the situation worse.

Having no provider GPU metrics does not mean GPU utilization is zero. On a dashboard, that should be treated as **outside observation scope** and represented differently from a measured value.

### 3.2. Self-Hosted Model Server

```mermaid
flowchart LR
    U["User"]
    API["API and workflow"]
    R["Retrieval / tool"]
    S["Model server"]
    Q["Queue and scheduler"]
    G["GPU / host / storage"]

    U --> API
    API --> R
    API --> S
    S --> Q
    Q --> G
```

When self-hosting model serving, you gain data on queues, batching, processes, GPUs, memory, and the container platform. You can investigate deeper down to the resources serving model calls.

However, seeing a healthy GPU still does not tell you whether retrieval supplied the right document or whether the output obeys the contract. Seeing zero errors on the model server still does not tell you whether an agent is looping uselessly on tools.

### 3.3. Hybrid Architecture

An application may use an external model for answer generation, internal embeddings, a third-party vector database, and some self-hosted tools.

Map observability ownership per component:

```text
Which components:
  - are directly operated by the team with measurable resources;
  - can only be measured at the service interface;
  - have telemetry via cloud/provider integrations;
  - currently lack complete data?
```

This map helps select telemetry sources and remediation owners. Do not use a diagram claiming "all AI runs on our GPUs" when the real architecture does not look like that.

## 4. Using Three Layers: Outcome, Workflow, and Platform

To investigate effectively, organize evidence into three layers:

| Layer | Question | Example evidence |
| --- | --- | --- |
| Usage outcome | Did the user receive a result meeting the goal? | Task completion, evaluations, feedback |
| Application workflow | Which steps produced the result? | Retrieval, LLM, tool, retry, fallback |
| Execution platform | Under what conditions did those steps run? | APM, queue, model server, Pod, GPU |

An "I don't know" answer can be right when the system lacks sufficient documents. A long, fluent answer can be wrong if it fabricates a policy. Therefore, outcomes must be defined by the application's contract.

Example for a policy lookup assistant:

```text
Pass:
  accurately answers current policy and cites appropriate sources;
  or states insufficient data when there is no basis to answer.

Fail:
  asserts a nonexistent policy;
  uses an expired document without indicating it.
```

Here, "text output produced" is not enough to count as success. HTTP `200` likewise only describes an application API protocol outcome.

## 5. What Does an LLM Workflow Trace Contain?

Datadog categorizes spans for LLM, workflow, agent, tool, task, embedding, and retrieval. A fixed workflow groups operations in a deterministic sequence; an agent represents dynamic decision flows. A trace organizes spans by processing relationships. [Agent Observability terms and concepts](https://docs.datadoghq.com/llm_observability/quickstart/terms/).

A learning map:

| Span kind | What to see in the example |
| --- | --- |
| Workflow | The entire job of answering a policy question |
| Agent | Dynamic orchestration loop when the model chooses the next step |
| LLM | Each model call, usage, and errors if any |
| Embedding | Step transforming the query into a search representation |
| Retrieval | Fetching documents/context from an external source |
| Tool | Action executed by the application/agent via a tool |
| Task | Internal processing such as normalization, validation, or formatting |

You do not need to turn every tiny function into a span. Select steps that explain timing, data flow, decisions, and errors. An overly granular trace lacking clear names or semantics can be harder to use than a compact, well-structured trace.

A trace records the operations observed by instrumentation. It does not automatically provide the model's entire internal reasoning or definitively explain why the model generated each token.

### 5.1. Example of a Four-Second Workflow

Suppose `policy-assistant` handles a question with one retrieval, two LLM calls, and one tool:

```text
answer_policy_question                      4000 ms  [workflow]
├── prepare_input                             50 ms  [task]
├── retrieve_policy                          250 ms  [retrieval]
├── choose_next_action                      1500 ms  [llm]
├── check_policy_status                      400 ms  [tool]
├── compose_answer                          1500 ms  [llm]
└── format_answer                            100 ms  [task]

Remaining time inside root:                  200 ms
```

Steps in this example are treated as sequential to make the arithmetic easy to read. Real executions may include parallel or nested spans.

Workflow data helps answer:

- Which step takes the majority of the time?
- How many LLM calls occur per task?
- Which tools were used, and were there retries?
- Which documents did retrieval inject?
- Which prompt/model/index versions were involved?
- Did the final result pass defined criteria?

GPU metrics do not provide these relationships on their own. Conversely, this trace does not tell whether the GPU experienced thermal throttling or the node had memory pressure.

### 5.2. Avoid Summing Parent and Child Durations

The root workflow is four seconds and already includes the child steps' durations. Do not add the four-second root to all child durations and call that user latency.

If two retrieval calls run in parallel, their summed durations also do not equal the added time on the completion path. Inspect the timeline and actual execution path.

Similarly, do not add the p95 of each step to construct an end-to-end workflow p95. Those percentiles can come from completely different requests.

## 6. Choosing Signals for LLM Workflows

### 6.1. Work Performance

Monitor:

| Signal | What to understand |
| --- | --- |
| Total workflow duration | Time to complete work within the chosen root boundary |
| LLM call duration | Time of one model invocation as seen from the measurement point |
| Retrieval/tool duration | Contribution of context and action steps |
| TTFT | Time to first output at the measurement point |
| Streaming completion time | When the entire answer finishes streaming |
| Retry/backoff | Added time and work incurred after errors |
| Agent/tool call rounds | Indicator of loops, cost, and complexity |

TTFT of an internal LLM call is not necessarily when the user sees the first character. The application may run retrieval first, make a planning call, wait for a tool, and only then stream the answer to the UI.

Example:

```text
User sends request
  -> retrieval 300 ms
  -> LLM chooses tool 700 ms
  -> tool 400 ms
  -> LLM composes answer, TTFT of this call 350 ms
  -> UI receives data afterward
```

Do not use `350 ms` alone to claim the user saw a response in `350 ms`.

### 6.2. Operation Errors and Overall Task Failures

An LLM call can fail and then fall back successfully. A tool can return `200` yet return empty data that prevents task completion. Therefore, separate:

```text
Per-call error rate
Per-tool error rate
Incomplete workflow rate
Criteria-failing output rate
```

Do not divide failed span counts by HTTP request counts without establishing their relationship. One request can produce many spans and many attempts.

For example, 100 workflows with two LLM calls each generate about 200 calls before retries. If 10 calls need retries yet all workflows finish, call failure and task failure are two different numbers, both useful.

Certain outcomes should carry clear business labels, such as:

```text
answered_with_source
insufficient_evidence
tool_unavailable
workflow_timeout
output_contract_failed
```

These are application-designed labels, not a default Datadog status list. Define their meanings before using them to compute success rates.

### 6.3. Tokens and Usage

Track input/output tokens per call and aggregate per task. When appropriate data is available, distinguish cached input, reasoning, or token categories according to the provider/instrumentation.

Do not estimate token counts solely from character counts if the provider already returns accurate usage. When usage is missing, represent it as unknown or missing data rather than filling in zero.

Rising token figures can stem from:

- More documents injected into context.
- Longer conversation history.
- Larger prompts or tool schemas.
- More agent rounds or retries.
- Longer answers.
- Model switches or changed usage accounting rules.

Do not conclude "traffic increased" just because total tokens rose. Separate workflow count from tokens per workflow and calls per workflow.

## 7. Output Quality Requires Dedicated Evaluation Criteria

Datadog supports managed evaluators, LLM-as-a-judge, code evaluators, feedback, and external evaluations. Each approach provides a different kind of evidence about application outcomes. [Evaluations](https://docs.datadoghq.com/llm_observability/investigate/evaluations/).

For the policy assistant, you might design:

| Criterion | Suggested evaluation approach |
| --- | --- |
| Does output match required schema? | Code checking schema |
| Does the policy code exist? | Cross-check against permitted data sources |
| Is the answer grounded in retrieved documents? | Grounding evaluation via rubric |
| Did the user accomplish the task? | Business event or feedback |
| Are missing sources handled properly? | Test suite and contract evaluation |
| Were tools used within scope? | Verify observable operations, arguments, and results |

A high judge score reflects an evaluation under a specific rubric, model, and dataset. It is not absolute proof that every detail is correct.

Keep evaluator and reference dataset versions consistent when comparing. If you change both the answering model and the judge model simultaneously, score shifts become hard to explain.

### 7.1. Separating Retrieval Quality from Generation Quality

RAG poses at least two questions:

1. Were relevant and currently valid documents retrieved?
2. Were those documents used to generate an accurate answer?

A model can stay faithful to an outdated document. In that case, an evaluation asking only "is the answer grounded in context" may pass, yet the current policy goal still fails.

Conversely, retrieval may supply the right source while the prompt or orchestration causes the answer to omit an important condition.

Therefore, storing context on index version, sources, and document selection rules can be more informative than storing only the final answer.

### 7.2. Tracking Denominators and Coverage

Suppose an application receives 2,000 workflows, yet only 100 workflows in one subset are evaluated. If 10 fail, the rate is 10% **over the evaluated set**.

Do not extrapolate that 10% of all traffic is wrong. The evaluated slice may have been selected by question type, error status, language, or sampling target.

Record:

```text
Actual workflow count
Workflows with usable telemetry
Workflows eligible for evaluation
Workflows actually evaluated
Pass / fail / pending counts
```

User feedback also carries bias: users who submit ratings may differ from those who do not. Do not treat "no negative feedback" as proof that everyone is satisfied.

## 8. Which Signals Does AI Infrastructure Need?

### 8.1. Not Just GPUs

Even when self-hosting models, workflows still depend on other components:

| Component | Example issues |
| --- | --- |
| CPU | Bottlenecked tokenization, preprocessing, or serialization |
| Host/container memory | OOM, restarts, memory pressure |
| GPU memory | Insufficient room for the served workload/configuration |
| GPU compute and bandwidth | Constrained execution or data transfer capacity |
| Model server | Queueing, batching, request concurrency, serving errors |
| Network | Timeouts, DNS, connectivity between service and model server |
| Storage | Model loading, data reads, checkpoints, or I/O |
| Kubernetes/scheduler | Pending or evicted Pods, lack of matching resources |
| Vector database | Slow queries, missing results, unrefreshed index |
| Tool service | Failing or overloaded dependency |

If GPU utilization is low, the GPU may be waiting on data, CPU, or requests. Do not automatically conclude you should remove GPUs without reviewing throughput, queues, and serving targets.

If GPU memory is high, memory may simply be holding model weights or serving caches for the workload. Understand the model server and allocation trends before calling it a leak.

### 8.2. GPU Monitoring in Datadog

Datadog GPU Monitoring observes GPU fleets and workloads, including health, resources, and utilization efficiency. It provides the link tying workloads to hosts, Pods, or devices when the environment is collected accordingly. [GPU Monitoring](https://docs.datadoghq.com/gpu_monitoring/).

Types of evidence you can examine:

- GPU utilization and saturation.
- GPU memory.
- Power, temperature, clock.
- PCIe/NVLink throughput when available.
- Device/driver errors such as XID or ECC on supported sources.
- Associated workloads, processes, or Pods.

Metrics have specific measurement definitions and units; not every percentage has the same meaning. For example, active time ratio, occupancy, and memory used ratio are different measurements. [GPU Monitoring Explorer](https://docs.datadoghq.com/gpu_monitoring/explorer/).

Do not set a monitor saying "GPU > 80% is an error" for every workload. A well-utilized system can run at high GPU utilization while still meeting latency; a system with low GPU utilization can still serve poorly due to queueing at another step.

### 8.3. Training and Inference Have Different Operational Goals

In training, questions typically concern throughput, step time, data ingestion, inter-device communication, checkpoints, and job completion.

In inference, questions typically concern queues, TTFT, generation speed, request concurrency, latency, and sustaining service quality as load rises.

Training loss or validation score signals learning/model behavior, not hardware health. A model with strong validation scores can still sit inside a RAG workflow pointing to the wrong index.

This lesson focuses on LLM applications actively serving requests. Training telemetry provides model lifecycle context, but does not replace production behavior monitoring.

## 9. Connecting LLM Workflows with APM and Resources

APM observes application requests and dependencies. LLM workflow monitoring adds semantics for model calls and AI steps. Datadog supports linking Agent Observability spans and APM spans based on the corresponding instrumentation. [Correlating Agent Observability and APM](https://docs.datadoghq.com/llm_observability/instrument/agent_observability_and_apm/).

An investigation path:

```text
Unsatisfactory user outcome
  -> affected root workflow
  -> relevant retrieval/tool/LLM step
  -> corresponding APM request or dependency
  -> service / deployment / Pod / host / GPU if within managed scope
```

Correlation does not mean all data is automatically linked just by living in Datadog. Proper context propagation, identifiers, and tags matching the collection source are required.

### 9.1. Keeping Identifiers at the Right Level

Example identification map:

```text
ml_app:       policy-assistant
service:      assistant-api
env:          staging
version:      app-2026.11.29-01
team:         customer-platform

Application metadata:
  prompt_version: policy-answer-v7
  retrieval_index_version: policy-index-42
  workflow_version: answer-policy-v3
  evaluation_version: policy-rubric-v2
```

The metadata fields are application-designed examples. Do not assume they are reserved field names or built-in Datadog metric tags.

`ml_app` can represent a logical AI application spanning multiple services. `service` identifies the technical component. You do not need to force a one-to-one relationship between the two concepts.

Trace ID, request ID, or session ID help navigate to a specific execution. Place high-cardinality identifiers in appropriate trace/log contexts; avoid turning every request ID or raw prompt into a metric tag.

### 9.2. Coinciding in Time Is Not Enough to Prove Causation

A spike in GPU utilization and a spike in wrong answers occurring together might both stem from the same traffic shift. That alone is not enough to conclude the GPU caused wrong answers.

To strengthen a hypothesis, inspect:

- Did the affected requests traverse that workload?
- Did a model, prompt, index, or deployment change at the same time?
- At which step did the failure appear?
- How did unaffected requests differ?
- When the suspected condition changes, do symptoms shift accordingly?

You do not need absolute proof before taking operational action, but you must separate observations, hypotheses, and conclusions.

## 10. Reading Datadog Metrics by Type and Unit

`ml_obs.*` metrics can be used for dashboards and monitors. Examples:

| Metric | Scope to understand |
| --- | --- |
| `ml_obs.span` | Span count by kind/context, not user requests by default |
| `ml_obs.span.error` | Span errors; know whether workflow-level or call-level |
| `ml_obs.span.duration` | Duration per span, in seconds |
| `ml_obs.span.time_to_first_token` | Streaming timing when suitable data exists |
| `ml_obs.span.llm.input.tokens` | Input tokens per LLM span |
| `ml_obs.span.llm.output.tokens` | Output tokens per LLM span |

Tags on spans are not all carried into generated metrics by default; check supported tags. [Agent Observability Metrics](https://docs.datadoghq.com/llm_observability/investigate/metrics/).

If you count all spans in the earlier trace example, you get the root plus multiple child steps. Using that sum as the denominator for "errors per conversation" would be wrong.

When you need task counts, pick the proper root or emit a well-defined business signal. When you need LLM call counts, filter by the LLM kind and understand how attempts/retries are represented.

### Long-Term Metrics and Per-Request Evidence

Aggregated metrics track trends. Traces explain specific cases. The two types have different retention and query mechanisms.

A historical latency chart may still exist after detailed traces from that period have expired. Extending retention after data expires does not recreate old payloads.

Also monitor telemetry quality:

```text
Are there requests missing a root span?
Are there LLM spans missing model/usage?
Are there evaluations not joined to the right request?
Are there metrics without remaining detailed traces to investigate?
```

Do not turn missing data into a conclusion that the system has no problems.

## 11. Separating Three Cost Categories

### 11.1. Usage-Based Model Cost

This is cost tied to tokens or provider billing units. A workflow with many calls, retries, or long context can be more expensive even when application CPU stays unchanged.

Datadog estimates cost from usage and supported pricing/model information; estimated values must be checked against data scope and actual billing rules. [LLM cost monitoring](https://docs.datadoghq.com/llm_observability/investigate/cost/).

A learning calculation model for token-based calls:

```text
Call cost
    ≈ input_tokens × input unit price
      + output_tokens × output unit price

Workflow cost
    ≈ sum of costs of recorded related calls and operations
```

This simple model requires adjustment for cached tokens, reasoning, modalities, enterprise contracts, or other billing types. Do not treat total tokens as though every token has the same unit price.

### 11.2. Self-Hosted Resource Cost

Provisioned GPUs/hosts can continue generating costs even when zero requests arrive. That cost must be viewed by allocation time and infrastructure scope.

To allocate it to tasks, you need a clear method:

```text
Infrastructure cost in period
  / defined unit of work volume
```

The denominator may be workflows, completed tasks, or processed tokens, depending on the goal. Do not mix them and compare as if they were the same unit.

If you divide only by successful requests and drop the cost of failures, the result can hide a major source of waste. Conversely, using total requests without looking at quality can make a system producing lots of useless output look cheap.

### 11.3. Observability Cost

Traces, logs, metrics, evaluations, and retention also carry their own data volume, processing, and usage billing. A workflow making multiple LLM calls also produces multiple LLM spans to ingest.

Do not add model cost, GPU cost, and observability cost without checking for scope overlap. For instance, using a provider API alongside self-hosted embeddings creates two distinct resource groups.

Likewise, do not treat estimated model cost as the entire application bill. Retrieval, tools, storage, network, and operational platforms can still contribute significant costs.

### 11.4. Check Units Before Calculating

Datadog documentation specifies that estimated cost metrics at the metric level use nanodollars. Always check units instead of displaying raw numbers directly as USD. [Cost metrics and units](https://docs.datadoghq.com/llm_observability/investigate/cost/#metrics).

Mathematical conversion example:

```text
1 USD = 1,000,000,000 nanodollars

12,000,000 nanodollars = 0.012 USD
```

This is a unit conversion, not the price of a model. When comparing costs across sources, verify units, time windows, currency, and data scope.

## 12. Four Scenarios Showing Why Both Layers Are Needed

### Scenario A: Healthy Infrastructure, Answers Using Stale Policy

Observations:

```text
HTTP error rate:       normal
Workflow latency:      normal
GPU/CPU/RAM:           no anomalies
Business evaluation:   failure rate rising
```

Traces show retrieval pulling documents from an old index after a policy source update. The model stayed quite faithful to the provided context, but the context was no longer accurate.

Remediation focuses on the data source, index refresh pipeline, and retrieval criteria. Adding GPUs will not solve reading the wrong document version.

### Scenario B: Latency Spikes Due to Provider Rate Limits and Backoff

Observations:

```text
Application CPU:       low
Workflow p95:          increasing
LLM attempts:          increasing
Provider errors:       rate limits present
Backoff time:          accounts for significant share
```

In an external API architecture, there is no evidence the team's GPUs lack capacity. Inspect quotas, concurrency levels, retries, fallbacks, and traffic sources.

Scaling Pods can increase call volume further if concurrency is not controlled. Root workflows and attempts reveal the latency mechanism; host metrics alone cannot explain it.

### Scenario C: Model Server Queue Grows Alongside Resource Pressure

Observations:

```text
Self-hosted model server:
  waiting queue rising
  TTFT rising
  GPU activity high
  memory near configured limit
  throughput not scaling proportionally with incoming load
```

Connect slow LLM calls to the right model deployment and resources. Inspect batching, serving config, request concurrency, input/output lengths, and device state.

More capacity or serving config adjustments may be needed, yet you cannot pick the fix from "high GPU" alone. Longer inputs or a new deployment can also alter resource usage.

### Scenario D: Agent Loops on Tools While Every HTTP Call Succeeds

Observations:

```text
HTTP 200:             mostly
Tool calls/task:      rose from ~2 to ~10
LLM tokens/task:      increasing
Cost/task:            increasing
Completed tasks:      decreasing
```

Traces show the agent repeating the same tool with arguments that make no progress. Infrastructure may serve those calls cleanly, yet orchestration misses the goal.

Inspect tool schemas, returned payloads, stopping conditions, loop limits, and result handling. A dashboard counting only successful HTTP requests will miss the issue.

These metrics are investigative leads. They do not prove a root cause by themselves; verify evidence on specific cases.

## 13. Designing Dashboards Around Questions

Instead of placing every AI metric on one screen, divide them into related zones.

### Zone 1: Outcomes and Quality

```text
Task count by outcome
Completion rate by business definition
Evaluations by rubric and version
Evaluation coverage
Feedback by meaningful cohort
```

This zone answers whether the system is delivering expected value.

### Zone 2: Workflow

```text
Root and key step durations
LLM/tool calls per task
Retries/fallbacks
Input/output tokens
Estimated cost per task
Relevant model, prompt, and workflow versions
```

This zone explains how the application produces results.

### Zone 3: Service and Model Serving

```text
APM request/dependency latency
Rate limits and timeouts
Queueing, request concurrency, serving throughput
Pod restarts and resources
```

This zone links workflow semantics to the execution platform.

### Zone 4: AI Resources

```text
Relevant GPU/host/device metrics
Utilization, memory, and health indicators
Provisioned capacity and idle share
Infrastructure events near the impact window
```

Only display the resource zone for components with available data. For external provider APIs, substitute client-side dependency and quota metrics.

Keep shared filters such as environment, application, service, and time range. Prompt or index versions may need to live on traces/evaluations depending on the source; do not assume every filter exists on every metric.

## 14. Alerting by Symptom and Owner

| Alert type | Example conditions to consider | Initial investigation owner |
| --- | --- | --- |
| Incomplete tasks | Bad outcomes rising per contract | AI application team |
| Quality degradation | Rubric failures rising with enough samples | App/data/evaluation team |
| Slow workflow | Root latency or timeouts rising | App team; open traces to triage |
| Provider dependency | Rate limits, transport errors, backoff | Relevant app/platform team |
| Serving under-capacity | Queue/TTFT rising with serving signals | Model serving team |
| Infrastructure failure | OOM, restarts, device/driver errors | Platform/infrastructure team |
| Missing telemetry | Coverage or data freshness disrupted | Observability team |

This table suggests responsibility mapping, not default monitor thresholds.

For evaluations, ensure sufficient sample count and appropriate evaluation delay. A slow-arriving judge score should not be read as an instantaneous signal like a CPU metric.

Notifications should state scope and evidence:

```text
policy-assistant has an elevated rubric failure rate
in the policy questions slice, prompt v7, index 42.

Open sample workflows and compare retrieval sources.
Check recent index/prompt/deployment changes.
```

Avoid alerts claiming "GPU caused AI to answer wrongly" simply because two chart lines rose together.

Do not automatically rewrite prompts or trim context just because cost increased. Optimization changes must be evaluated for both quality and performance against usage goals.

## 15. Collecting Sufficient Data Within Reasonable Scope

### 15.1. Instrumentation Needs Workflow Semantics

Auto-instrumentation can capture supported provider/framework calls. For custom application logic, define the root, meaningful steps, and metadata to preserve according to your actual SDK/integration method.

A framework-agnostic plan:

```text
Task entry point
  -> create/propagate workflow context
  -> record key retrieval, LLM, and tool steps
  -> preserve correlation across services if applicable
  -> record outcome per contract
  -> link evaluations/feedback to the right execution
```

Do not instrument only the model client and call that the entire workflow when retrieval, tools, and post-processing remain missing.

Also avoid recording the same LLM call twice across multiple instrumentation layers without understanding how integrations interact. Duplicate spans can double-count usage or make traces hard to read.

### 15.2. Inputs/Outputs Aid Diagnosis but Require Selection

Prompt text, retrieved documents, and answers help explain quality failures. However, not every resource view needs permission to read all of that content.

Datadog supports application-level access controls and span processors to modify/redact data before sending, along with related data governance mechanisms. [Data Governance](https://docs.datadoghq.com/llm_observability/data_governance/).

Data design may include:

| Data | Intentional use |
| --- | --- |
| Duration, tokens, outcome | Operational analysis and trends |
| Model/prompt/index versions | Comparing changes |
| Document ID/version | Source investigation without always needing full text |
| Appropriately processed prompts/outputs | Explaining errors and evaluating when permitted |
| Request/session ID | Correlating an individual case |
| Credentials/tool secrets | Excluded from telemetry content |

Redaction can strip context needed by some evaluations. Design evaluators and evidence sources to fit the data actually retained, rather than assuming quality checks work identically after data removal.

### 15.3. Sampling Must Preserve Statistical Meaning

If you only retain errors or slow requests for investigation, the visible trace set no longer represents all requests. That may fit diagnostic goals, yet it cannot be used directly to compute system-wide rates from the retained trace list.

Separate goals:

```text
Operational metrics: track trends with clear definitions and scope.
Diagnostic traces: keep enough context for cases needing inspection.
Evaluations: use eligible sets, sampling, and clear rubrics.
```

Also verify that code paths are actually instrumented. Good sampling rules do not produce data for an uninstrumented execution path.

## 16. Classification and Investigation Exercise

### Step 1: Sketch a Concrete AI Application

Use the policy assistant from this lesson or an equivalent learning application. Draw requests flowing through retrieval, model, tools, and model serving.

Mark self-hosted components, provider-managed components, and components currently lacking telemetry.

### Step 2: Choose an Outcome Contract

Example:

```text
The answer must accurately state current policy,
cite appropriate sources, or state insufficient evidence when needed.
```

Write success criteria without relying solely on "HTTP 200" or "text returned".

### Step 3: Build a Telemetry Map

Prepare a table:

| Question | Required data source |
| --- | --- |
| Which document was used? | Retrieval span and source metadata |
| How many times was the model called? | LLM spans/attempts |
| Where was it slow? | Workflow timeline and APM |
| Why did serving stall? | Queue/model server and resources |
| Did the answer pass? | Evaluation/feedback per contract |
| Why did cost rise? | Tokens/calls/tasks, resources, and observed usage |

Deliverable: each question linked to appropriate data, while noting what cannot yet be known.

### Step 4: Analyze Three Control Cases

Prepare synthetic scenarios:

1. Normal latency, healthy infrastructure, retrieval using an old index version.
2. Accurate content, workflow slow due to provider retries.
3. Self-hosted serving with growing queue and Pod/GPU pressure.

For each case, answer:

```text
What are the existing observations?
What is the initial hypothesis?
Which layer needs additional evidence?
Who is the owner able to act?
What cannot yet be concluded?
```

Do not fix everything with the same reflex like "scale GPU" or "change prompt".

### Step 5: Design a Minimal Dashboard

Pick one signal for outcomes, one group for workflow, and one group for platform within available data scope. Give clear names and units.

Check one request containing two LLM calls to ensure request count, span count, and call count are not confused as the same quantity.

### Step 6: Write an Investigation Notification

Write a short notification containing application, environment, cohort, observed change, and links to the types of evidence to open. Keep the confidence level of conclusions explicit.

### Self-Check Questions

- Why does normal GPU utilization not prove an answer is correct?
- How many LLM calls and tool calls can a single workflow contain?
- How do Agent Observability and Datadog Agent differ in role?
- When using a provider API, which GPUs fall outside direct observation scope?
- Why is HTTP 200 not sufficient as a task success condition?
- Why should root duration not be summed with all child span durations?
- How does TTFT of an internal call differ from when the user sees output?
- How should retrieval quality and generation quality be distinguished?
- Why is the failure rate on an evaluated subset not necessarily the failure rate of all traffic?
- Where do model cost, resource cost, and observability cost differ in scope?
- Which identifiers help connect workflows with APM and deployments?
- When cost rises while infrastructure stays steady, which workflow changes should be inspected?
- What does a coincident correlation still lack before becoming a causal conclusion?
- When traces or usage are missing, how should the unknown portion be represented?

A practical way to separate concerns is to start from the question to answer, pick the right unit of observation, and connect evidence across layers. LLM workflow monitoring explains the work the application performed; infrastructure monitoring explains the conditions serving that work; evaluations and business outcomes show whether that work met usage goals.

# Agent Observability for LLM Applications and AI Agents

An AI application can return HTTP 200 while producing an answer that contradicts documentation, invokes unnecessary tools, or consumes more tokens than expected. An agent can also complete model calls yet repeat the same operation without achieving the user's goal. Monitoring such applications requires visibility into the execution path, cost, and output quality.

This lesson belongs to the **AI Application Observability** chapter and introduces Datadog Agent Observability for LLM applications, model-driven workflows, and AI agents. The content connects trace and span concepts with metrics, logs, APM, quality evaluations, and ingested data governance. The applications, models, scenarios, and figures in this lesson are self-constructed examples. This article does not invoke models, run SDKs, or send prompts or telemetry to external services.

## 1. What Agent Observability Is in Datadog

Current documentation uses the name **Agent Observability** for the capability to monitor, investigate, and evaluate LLM applications and agent workflows. Many documentation URLs and API/SDK identifiers still contain `llm_observability` or `LLMObs`. See [Agent Observability Overview](https://docs.datadoghq.com/llm_observability/).

"Agent" in the product name is not synonymous with the **Datadog Agent**, the telemetry collection component deployed on infrastructure. One refers to observing AI applications; the other is a component in the data ingestion architecture.

The AI application being observed may be a chatbot, a document search assistant, a RAG workflow, or an agent that decides when to call tools. The level of observable data depends on the instrumentation, framework, SDK, and configured ingestion path.

A trace is not a complete window into everything happening inside a model. It records the operations and data provided by the integration or application, such as model calls, tool calls, permitted input/output, and processing outcomes. Do not treat a span tree as a record of all internal reasoning inside an LLM.

## 2. Questions Traditional APM Cannot Fully Answer

APM, logs, and infrastructure metrics remain useful: did the request error, where is the database slow, are resources exhausted? Agent Observability adds context for AI operations to connect runtime behavior with outcomes.

| Operational question | Additional question for AI applications |
| --- | --- |
| How long did the request take? | How much time went to retrieval, model calls, tools, and loops? |
| Did the server return an error? | Was an answer returned that meets requirements and relies on the right sources? |
| How many requests were there? | How many model/tool calls does one user request generate? |
| How many resources were used? | How do tokens and estimated cost vary by model/workflow? |
| Did a deploy cause a regression? | Which prompt, model, retrieval data, or tool schema changed? |
| Were there access errors? | Did the agent invoke the right tools within its granted permissions? |

For example, HTTP 200 and low latency do not prove that an assistant cited the right policy. Conversely, a correct answer that requires many rounds of model calls can still exceed time or cost budgets.

Organize measurements around product goals: what outcome the user wants to receive, what the application is permitted to do, and what evidence operators need when those goals are not met.

## 3. Model of a Document Lookup Agent

The lab example is `lab-docs-assistant`, which only answers from a synthetic document set and does not send emails, modify systems, or act on real accounts.

```mermaid
flowchart LR
    U[Request from lab user] --> A[Orchestrating agent]
    A --> L1[LLM chooses execution path]
    L1 --> R[Retrieval of synthetic documents]
    R --> L2[LLM generates sourced answer]
    L2 --> V[Validate result against contract]
    V --> O[Return result]
    L1 -. when needed .-> T[Read-only tool in lab]
    T -. result .-> L2
```

A request may go through fewer or more steps. If the question already has sufficient data, the agent may skip calling a tool. If more information is needed, it may invoke retrieval or an authorized read API.

When investigating, you need to understand the actual path of that request: which tool was selected, how inputs were validated, whether retries or fallbacks occurred, and what was ultimately returned. Do not force a fixed diagram onto every trace of an agent with dynamic behavior.

The diagram illustrates the architecture and does not imply that every framework will automatically emit all corresponding spans. Application-specific steps may require manual instrumentation.

## 4. Traces and Span Kinds

Datadog uses a span to represent a unit of work and a trace to group the operations that process a request. Span kinds include LLM, Workflow, Agent, Tool, Task, Embedding, and Retrieval. See [Agent Observability Terms and Concepts](https://docs.datadoghq.com/llm_observability/quickstart/terms/).

| Span kind | Usage in the self-constructed example |
| --- | --- |
| Agent | The agent turn orchestrating the lookup request |
| Workflow | A predefined RAG chain within the processing turn |
| LLM | A model invocation to choose an action or generate an answer |
| Retrieval | Fetching relevant documents from the knowledge base |
| Embedding | Generating vectors for operations that require embeddings |
| Tool | A tool call selected by the agent under its contract |
| Task | An internal processing step such as data normalization |

Choose the kind based on semantics, not just function names. An internal database operation or preprocessing step does not become an LLM call on its own. Do not label every span as LLM just to make them appear in the same metric group.

An illustrative trace structure:

```text
agent: answer_document_question
  llm: choose_action
  workflow: retrieve_and_answer
    retrieval: fetch_lab_documents
    task: prepare_context
    llm: compose_answer
  task: validate_output_shape
```

The root must match the operation type and SDK capabilities; documentation distinguishes kinds that can act as roots from kinds used as child steps. Keep parent-child relationships aligned with actual execution, and avoid creating detached spans that make one workflow look like multiple unrelated requests.

## 5. Requests, Traces, and Sessions Are Different Scopes

A conversation may consist of multiple requests and multiple traces. Sessions group interactions when the application provides an appropriate session identifier; they do not replace the trace ID of each individual processing turn.

For example, a lab user asks three turns: searching for a document, asking for an explanation, and following up on an exception. Each turn follows a different model/tool path, yet evaluating consistency may require context across the entire session.

Define boundaries before instrumenting:

```text
One trace: One request processing turn as designed by the application
One span: One operation with a clear name and time boundary
One session: Group of multiple interactions under an application-defined session
One business task: A goal that may span one or more turns
```

When running asynchronously or calling other services, preserve context using the mechanism supported by the SDK/instrumentation. Do not pass a single static trace ID for all users or all sessions.

Use sanitized session identifiers with a clear lifecycle. Do not use email addresses or raw user prompts as session IDs, span names, or metric tags merely to make data easier to search.

## 6. Three Dimensions to Observe Together

| Dimension | Example signals | What cannot be inferred from it alone |
| --- | --- | --- |
| Operations | Latency, exception, timeout, tool failure | That the answer satisfies the user's goal |
| Quality | Factual accuracy, grounded in sources, task completion | That the system is always fast and cost-efficient |
| Cost and usage | Tokens, model calls, tool calls, estimated cost | That low cost means quality is good enough |

Data safety and execution permissions cut across all three dimensions. You need to know whether sensitive content or out-of-scope behavior occurred, but observability/evaluation does not replace authentication and permission boundaries in the application.

For instance, a tool returning an error while the agent falls back successfully is a different state from an agent claiming it performed work that the tool never executed. Similarly, an evaluator scoring an output well does not prove that a change in an external system actually took place.

Keep pass criteria concrete: the answer has valid sources, the tool only performs read operations within scope, loop counts are bounded, and latency stays within the lab budget. Then choose telemetry to verify each criterion.

## 7. Choosing the Right Instrumentation Path

Datadog provides automatic instrumentation for supported libraries/frameworks, SDKs for adding spans, OpenTelemetry following supported conventions, and an HTTP API for custom integrations. See [Agent Observability Instrumentation](https://docs.datadoghq.com/llm_observability/instrument/).

You do not need to apply every path at once. If the application already has a suitable SDK or pipeline, assess current coverage before adding another layer that could produce duplicate data.

An illustrative configuration snippet for direct agentless submission in the lab, intended only as an example to load into the server-side process via existing configuration/secret workflows:

```text
DD_LLMOBS_ENABLED=true
DD_LLMOBS_AGENTLESS_ENABLED=true
DD_LLMOBS_ML_APP=lab-docs-assistant
DD_SITE=<ORGANIZATION_DATADOG_SITE>
DD_API_KEY=<LOADED_FROM_SERVER_SIDE_SECRET_MECHANISM>
```

Documentation specifies that direct agentless submission and routing through the Datadog Agent are two different configurations. These variables do not install or initialize the SDK by themselves and do not prove data was successfully sent. Choose the right language, startup sequence, and version according to the guide.

The API key for sending telemetry is a server-side secret, distinct from model invocation credentials, and must not be exposed in the frontend. Select your organization's site and verify product support in that site; do not infer the site from user geographic location.

## 8. Automatic Instrumentation Does Not Cover All Custom Logic

Automatic instrumentation traces calls/frameworks supported by integrations; other operations may require manual spans. See [Automatic Instrumentation](https://docs.datadoghq.com/llm_observability/instrument/auto_instrumentation/).

Cross-check a lab request against the application architecture:

| Expected operation | Data to verify in the trace |
| --- | --- |
| Root agent/workflow | Has request boundaries and a meaningful name |
| Model invocation | Includes model/provider and actual reported figures |
| Custom retrieval | Includes retrieval step within the permitted data scope |
| Internal tool | Includes invocation, status, and necessary result |
| Retry/fallback | Shows attempts and coherent execution relationships |
| Result validation step | Includes evidence per the application contract if instrumented |

Do not assume the SDK automatically knows your knowledge base version, prompt policy, or success criteria. Those may be metadata and evaluations that the application must supply.

Also avoid creating a manual LLM span for the same model call that is already auto-instrumented unless there is a clear purpose. Duplicate data can make a single request appear to have more calls than it actually did and distort tokens, latency, or usage readings.

SDKs and languages differ in coverage; check the exact documentation section for the version you use. Do not copy a feature from the Python tab to every runtime and assume identical behavior.

## 9. Attaching Enough Identifiers to Compare Changes

A design metadata set for the lab might look like:

```text
ml_app: lab-docs-assistant
service: docs-assistant-api
env: lab
version: app-v2
prompt_version: prompt-v3
knowledge_version: docs-snapshot-v5
workflow_variant: retrieve_then_answer
model_provider/model_name: Actual values from the model call
```

Fields outside standard configuration are design labels in this example; not all of them are generated automatically. Keep application, prompt, model, and retrieval versions independent so you know which factor changed.

Span names should be stable, such as `retrieve_documents` or `compose_answer`. Do not name spans using the full question, document text, session ID, or a unique string per request.

Do not assume every span tag can be used as a tag on every metric. Metric tag lists are defined separately, with additional capabilities for certain data groups; see [Agent Observability Metrics](https://docs.datadoghq.com/llm_observability/investigate/metrics/).

When comparing rollouts, select cohorts using dimensions that actually exist. If a trace stores prompt version but a metric does not currently support that dimension, choose the right query or collection design instead of writing a metric query that looks right but returns no data.

## 10. Operational Metrics Need the Right Denominator

Some metrics provided by Datadog include:

| Metric | Primary meaning |
| --- | --- |
| `ml_obs.span` | Span count by kind and supported dimensions |
| `ml_obs.span.error` | Error count on spans |
| `ml_obs.span.duration` | Duration distribution, in seconds |
| `ml_obs.span.time_to_first_token` | Time to first output of a streaming LLM span when valid data is present |

Verify names, types, units, and tags in [Agent Observability Metrics](https://docs.datadoghq.com/llm_observability/investigate/metrics/), because per-span fields and aggregated metrics are two different data layers.

Define ratios before building dashboards. Example self-constructed logical formulas:

```text
Error rate of LLM calls
  = number of LLM spans with errors in cohort
    / number of LLM spans in the same cohort

Rate of requests failing the goal
  = number of requests evaluated as failing
    / number of requests evaluated under the same criteria
```

The two rates are not equivalent. One request can have multiple model calls; one failed call can be retried; and a request where all calls succeed can still produce a wrong output.

Keep `no data`, `not yet evaluated`, and `0 errors` distinct. On small cohorts, display sample counts alongside rates. When computing percentiles, use appropriate distributions rather than averaging p95 values across multiple groups and calling that the application-wide p95.

## 11. Latency: End-to-End Turn, Model Call, and Streaming

Users wait for the final answer or the first useful output, whereas a span only measures the operation within its boundary. Identify each interval:

- Total request duration from the application's perspective.
- Retrieval and individual tool call durations.
- Individual model invocation durations.
- Time to first output and streaming duration when measured.
- Time spent waiting on retries, backoff, or post-model processing.

TTFT on an LLM span does not automatically equal the time until the user sees the first character in the UI. Before the model call there may be auth, retrieval, or queueing; after the measurement point there may be buffering and network delivery to the frontend.

Streaming metrics require valid timing from the integration. If samples are missing, do not fill in 0 and conclude the model responded instantaneously. If the provider/runtime does not supply usage or final timing during a cancelled stream, note the observation limit rather than fabricating complete values.

When reading a waterfall, inspect the execution path and parallel branches. Two retrievals each lasting 300 ms may run concurrently; summing every span duration will make a request look slower than it actually is.

If total request duration is long while model spans are short, inspect everything outside the model. Do not upgrade the model simply because it is the most prominent AI component on the dashboard.

## 12. Tokens and Estimated Cost Require Accurate Data

Datadog calculates estimated cost based on token counts and public pricing for supported providers, or user-supplied cost values in supported ways. See [Agent Observability Cost](https://docs.datadoghq.com/llm_observability/investigate/cost/).

For an agent request, total model cost may include multiple calls: choosing an action, processing tool output, generating the answer, and retries. A short question does not guarantee small total input if conversation history and retrieved documents are resent multiple times.

Observe at least the actual model/provider, call count, input/output tokens, and usage completeness. Do not treat missing tokens as 0. Do not infer exact tokens from character counts if the provider defines its own usage reporting.

Cache and reasoning groups must follow the actual schema. For example, reasoning tokens may be a subset of output tokens rather than an item always added to the total a second time. Estimated cost may also differ from billing invoices due to contract pricing, missing data, or components not covered by the cost model.

Keep two types of cost separate:

```text
Cost of running the AI application
  -> model/provider, tools, retrieval, and actual infrastructure

Cost of observability on Datadog
  -> products, ingested/retained data, and relevant plan policies
```

Current documentation states that Agent Observability is billed based on LLM spans ingested; a single workflow can generate multiple LLM spans. See [Agent Observability Overview](https://docs.datadoghq.com/llm_observability/). This lesson does not quote specific prices or treat estimated model cost as the total observability bill.

## 13. Evaluations Measure Criteria, Not a Single Universal Truth

Datadog supports managed evaluators, code evaluators, LLM-as-a-judge, feedback, and external evaluations based on available capabilities. See [Evaluations](https://docs.datadoghq.com/llm_observability/investigate/evaluations/).

Choose criteria by purpose, for example:

| Self-constructed criterion | Appropriate check |
| --- | --- |
| Output matches schema | Structural check with deterministic pass/fail |
| Citations point to valid lab docs | Cross-check against permitted source IDs |
| Answer is grounded in retrieved content | Evaluation rubric with reference sources |
| Tool receives in-scope arguments | Contract check and invocation evidence |
| Request achieves user goal | Evaluation against required task outcome |

Code checks suit deterministic conditions; LLM judges are useful for semantic criteria, yet they have error margins and depend on the rubric, judge model, and visible data. A high score does not by itself prove every requirement was met.

Record the evaluator version, the selected evaluation set, and the span/trace/session scope. An evaluator that only sees the final answer may lack evidence of whether a tool actually executed an action; an evaluator that sees the whole trace still only knows the trace data provided to it.

User feedback is a supplementary signal and can be biased by who chooses to respond. Keep feedback, technical errors, and automated evaluation results as separate lines of evidence during analysis.

## 14. Offline Experiments and Production Observability Serve Two Moments

Offline experiments run a workflow over a dataset and use evaluators to compare configurations. Production observability monitors real interactions within the instrumented and collected scope. See [Agent Observability Offline Experiments](https://docs.datadoghq.com/llm_observability/guide/offline_experiments/).

"Offline" in the experiment name does not mean every model/tool call runs locally or incurs zero cost. If a task calls external services, it still needs appropriate permissions, data, and budget.

A lab dataset may include questions with clear sources, questions missing facts, questions with no answer in the knowledge base, and cases where tools return errors. Use the same versioned dataset to compare prompts or workflows while recording model and evaluator configurations.

Production reveals topics or execution paths absent from the lab dataset. Do not rely on good offline results to stop monitoring production; likewise, do not copy raw production conversations into shared datasets without addressing permissions and sensitive data.

When changing one factor, measure quality, latency, and cost together. A prompt that reduces tokens while breaking citations is a tradeoff you need to see, not an improvement just because one chart went down.

## 15. Scenario: Fast Answer Not Grounded in Sources

Suppose the lab assistant receives a question about a rule present in the synthetic documents. HTTP returns 200, the trace has no exceptions, and the model span completes quickly. However, the answer asserts something that does not appear in the sources.

Locate the exact trace for that turn, then check in order:

1. Did retrieval execute, or did the agent jump straight to generation?
2. Do the selected documents contain the necessary information?
3. Does the actual context passed to the model match what retrieval returned?
4. Does the answer cite sources and phrase claims based on the provided context?
5. Which source is the evaluator checking against, and does it have the right version/rubric?

A "successful" retrieval span may only indicate that the query operation finished. It does not prove the documents were relevant or that generation actually used them.

If data was redacted so the content needed for assessment is missing, record that limitation instead of concluding the model definitely ignored context. Use a lab dataset with sufficient observable synthetic data to verify the mechanism.

Proposed changes must follow evidence: fix the retrieval filter, context assembly, prompt, or missing-source handling. Pick one change, rerun the same versioned question set, and compare both quality and latency/cost before deciding on broader rollout.

## 16. Scenario: Agent Loops on Tool Calls and Cost Rises

A self-constructed lab trace shows the path:

```text
agent: find_document_answer
  llm: choose_action
  tool: search_docs
  llm: interpret_search
  tool: search_docs
  llm: interpret_search
  tool: search_docs
  llm: compose_answer
```

There are no exceptions, yet the tool is called repeatedly and the model continually receives growing context. You need to distinguish intentional retries from an agent looping because it cannot interpret tool output or stopping conditions.

Inspect tool arguments, the observable response shape, whether results are empty, whether error handling is consistent, and whether the agent knows when it has enough data to answer. With multiple agents, check whether handoffs or orchestration cycle back to the same task without progress.

Loop limits, timeouts, or tool permissions must be enforced in the application by design. A dashboard showing rising call counts does not automatically stop authorized tool calls.

When optimizing, measure task completion rather than just cutting call counts. Stopping an agent after one step might reduce tokens while causing every hard question to fail. Budgets are part of the contract and must be paired with quality criteria and rules for how to answer when information is insufficient.

Track loop counts, model/tool call counts, and task outcomes within the same cohort. A single trace explains an execution path, while distributions across many runs show whether the issue is widespread or an isolated case.

## 17. Connecting Agent Observability with APM, Logs, and Infrastructure

Agent Observability focuses on AI operations; APM adds surrounding HTTP, database, and service context. Datadog describes navigating between spans when both data pipelines are configured appropriately in [Correlating Agent Observability and APM](https://docs.datadoghq.com/llm_observability/instrument/agent_observability_and_apm/).

With the agentless example shown earlier, do not assume full APM correlation is automatically present. If your goal requires APM correlation, choose a supported architecture, service instrumentation, and APM ingestion via the Datadog Agent per the docs, then verify with a concrete lab request.

For example, suppose a tool calls a slow catalog API. From the tool span or linked request, check APM to see which database, downstream dependency, or resource the API is waiting on. When correlated logs exist, inspect the matching logs; when correlation is absent, document the cross-referencing method and its limits.

Do not require every signal to share the exact same name. `ml_app` groups the AI application, `service` describes the service, and model/provider describes the model call. These dimensions may relate, but they do not replace one another.

If using self-hosted models, GPU/CPU/memory metrics may be needed to test infrastructure hypotheses. If the model is an external service, application-side traces do not expose the provider's full internal infrastructure.

Preserve IDs and context via supported SDK/propagation mechanisms. Do not link events merely because their timestamps are close and treat that as a proven end-to-end trace.

## 18. Sampling, Coverage, and Retention Have Distinct Meanings

Not seeing a request in the explorer could mean it was uninstrumented, failed to send, was filtered out, or aged out of retained traces. These causes are different and each requires its own evidence.

Current SDK documentation describes `DD_LLMOBS_SAMPLE_RATE` for trace sampling; dropping unselected traces happens after ingestion, so operational metrics remain based on instrumented traffic under that mechanism. This sampling also differs from APM sampling. See [SDK Reference, Trace Sampling](https://docs.datadoghq.com/llm_observability/instrument/sdk/).

Therefore, lowering the trace retention/sample rate does not prove that ingested data billed for ingestion dropped by the same percentage. Verify the semantics of sampling, pricing, and usage in effect before treating a parameter as a way to cut all costs.

Aggregate metrics, raw traces, and evaluation results have different data scopes and retention periods. Consult [Data Governance](https://docs.datadoghq.com/llm_observability/data_governance/) when planning historical investigations; a chart still showing data does not mean every corresponding raw span can still be opened.

When reporting quality, record the number of evaluated interactions and how samples were selected. If an evaluator only runs on a subset of requests, that group's pass rate does not automatically represent all users.

When verifying telemetry, use lab requests with known paths and compare actual trace structure against expectations. Do not claim full coverage simply because the first trace showed up.

## 19. Prompt, Output, and Tool Data Need Source-Side Governance

Inputs and outputs can contain personal data, internal documents, secrets, or sensitive tool arguments. Decide which fields should be observed before sending data, rather than collecting everything and relying on a UI masking layer.

Datadog supports application-level data access control and span processors to modify/redact or drop spans depending on SDK capabilities. See [Data Governance](https://docs.datadoghq.com/llm_observability/data_governance/).

A lab policy might look like:

```text
Collected: Step names, timing, status, model/provider, actual usage
Conditionally collected: Synthetic prompts/outputs and docs to investigate behavior
Not collected: API keys, passwords, cookies, real customer docs or identifiers
Attached metadata: App/prompt/knowledge versions and stable lab labels
Permissions: Users assigned to observe the lab app and corresponding data
```

This is an illustrative policy, not a Datadog default. Test how redaction behaves with the data structures and span types of your SDK, including errors, nested fields, and tool responses.

Detecting prompt injection or flagging an inappropriate tool call is an observability/evaluation signal. Blocking an action before execution requires controls in the execution path and appropriate tool permissions; do not treat an evaluation label as proof that an action was prevented.

Reducing data also reduces some investigative or semantic evaluation capability. Document tradeoffs clearly and use synthetic data with enough context in the lab to learn trace reading without sensitive production content.

## 20. Actionable Cohort-Based Dashboards and Alerts

An initial dashboard should answer four questions:

| Observation group | Design contents |
| --- | --- |
| Traffic and coverage | Request/call counts by definition, sample counts, and missing data |
| Operations | Latency distribution, model/tool errors, timeouts, and retry paths |
| Usage | Tokens, calls per request, estimated cost, and usage completeness |
| Quality | Criterion outcomes, evaluated interaction count, and evaluator version |

Select cohorts by `ml_app`, env, service, version, and model/provider when those dimensions are supported by the metric/query type. Do not mix a long-form generation model with a short classification model and conclude that system-wide token rates regressed.

Ratios must share a same-scope denominator; request success differs from LLM call success. If you want to count root requests, choose data and root identification conditions according to instrumentation rather than using total spans as the number of users served.

Alerts need an owner and an investigation direction: rising model error rate, repeated tool failures, rising cost per turn, or quality drops on key cohorts. Configure sample-size and freshness conditions to avoid treating an evaluator that has not run as zero quality.

Track versions and timestamps of prompt, retrieval, or SDK changes alongside application deployments. When a chart shifts, the first question is whether the cohort and measurement remain comparable.

Do not automatically rewrite prompts, swap models, or expand tool permissions solely because an alert fired. Prepare a hypothesis, a controlled experiment, and the evidence needed for an owner-approved change.

## 21. Lab Practice Without Real User Data

The following steps are instructions for learners, not already-executed results. Use a lab application, synthetic documents, appropriate observability permissions, and a budget defined before calling real services.

1. **Choose a small journey.** For example, answer questions over three synthetic documents using retrieval and generation, with a read-only tool if needed. Record pass criteria and permitted data to collect.
2. **Sketch expected spans.** Define root, model, retrieval, tool, and internal steps. Choose an instrumentation path suited to your language/framework.
3. **Prepare configuration.** Define ml_app, service, env, version, site, and server-side secret mechanism. Without valid keys/export paths, do not mark telemetry collection as verified.
4. **Use a few identifiable requests.** If using mocks, label them clearly and do not present synthetic latency/tokens as real model metrics. If calling a real model, stay within lab data scope and budget.
5. **Read a complete trace.** Check ordering, parent-child links, step names, outcomes, and missing data. Verify there is no double instrumentation of the same model call.
6. **Create two controlled cases.** One where sources lack information to answer, and one where a lab tool returns an error or empty result. Compare technical errors, fallbacks, and output quality.
7. **Define one clear evaluation criterion.** For example, output includes a citation from the synthetic document set; record scope, version, and evaluated sample count. If using an LLM judge, note its limits and cross-check a sample manually.
8. **Compare one change.** Hold the rest of the dataset/configuration equivalent and measure quality alongside latency/cost. Do not optimize one metric by hiding errors or dropping necessary steps.
9. **Wrap up the experiment.** Revoke temporary telemetry configs, keys, or test schedules per lab agreement; keep notes and artifacts free of sensitive data.

Evidence of completion is being able to explain a request's execution path and point out which signals support each conclusion. A dashboard with numbers or a single passing evaluation does not prove the entire application is reliable in every situation.

## 22. AI Application Observability Handoff Template

```text
Application and goal:
  ml_app, service, env, version:
  Journey and completion criteria:
  Model/provider, prompt, and knowledge versions:

Instrumentation:
  SDK/framework/runtime and export path:
  Root/span kinds, auto/manual, and verified coverage:
  Context across async/services and APM links if present:

Signals:
  Latency, errors, retries, and tool calls:
  Tokens/cost, units, and missing data:
  Metrics/cohorts/denominators in use:

Evaluation:
  Criteria, scope, and evaluator version:
  Dataset or production slice evaluated:
  Results, sample counts, limits, and related feedback:

Data and operations:
  Permitted input/output collection, redaction, and view access:
  Sampling/retention, usage, and owner:
  Specific traces/requests with supporting logs/metrics:
  Hypotheses, next experiments, and teardown conditions:

Practice status:
  Actually executed parts, mocked parts, and design-only parts:
```

AI application observability starts from a verifiable contract: what goal the system must meet, along which execution path, and within what budget. Agent Observability provides the AI context to read alongside APM, logs, and metrics, while quality requires appropriate evaluation criteria. Keeping coverage, data lifecycle, and conclusion limits clear enables operations teams to improve applications based on evidence.

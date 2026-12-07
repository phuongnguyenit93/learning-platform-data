# Tracing Model Calls, Tools, Retrieval, and Processing Chains

A slow AI answer can originate from the model, vector search, a tool API, a queue, or a retry loop invisible to the user. Recording only total HTTP request duration leaves operations teams guessing which component to optimize. Tracing only the model call leaves the rest of the journey without evidence.

AI application tracing must represent related execution steps: incoming request, orchestration, retrieval, model calls, tool decisions, tool runs, and the final answer. Every span needs clear boundaries, an operation kind, and enough data to explain what occurred.

Datadog documentation currently uses the name Agent Observability for observing LLM applications; SDKs and documentation paths still use identifiers such as `llmobs`. A trace can represent standalone inference, a fixed workflow, or agent activity. [Agent Observability overview](https://docs.datadoghq.com/llm_observability/).

## 1. Start From a Processing Turn with Clear Start and End

Suppose an operations support app receives a lab question: "Is the demo service under maintenance?". The flow might:

1. Normalize permitted input.
2. Search policy documents in the knowledge base.
3. Call the model with the question and context.
4. Receive a request to use the demo service status tool.
5. Execute the tool with checked permissions and arguments.
6. Call the model again to synthesize the answer.
7. Return the result to the caller.

The trace for this turn should answer: which step was slow, did any step fail, which model was called how many times, and which retrieval/tool outputs shaped the result. These are observable system operations, not a transcript of every internal thought inside the model.

```text
answer_request                       workflow
├── normalize_question              task
├── search_knowledge                retrieval
├── request_tool_plan               llm
├── read_service_status             tool
└── compose_answer                  llm
```

The tree above is an illustrative design. In an agent application selecting steps dynamically, the root may be an agent span containing loops or child workflows. Span names should reflect stable operations rather than embedding the full question or user ID.

### Distinguishing Turn, Session, and Request ID

| Identifier | Role |
|---|---|
| Trace/span context | Links operations with execution relationships |
| Business request ID | Looks up the same request across app, logs, or business systems |
| Session ID | Groups multiple turns in a conversation when needed |
| Application/service/version | Identifies the app, service, and release producing data |

One session can contain multiple traces across multiple turns. Two spans sharing an attached request ID do not automatically become parent and child. Do not synthesize trace IDs by copying user/session IDs; use the tracing SDK's context mechanism.

## 2. Choose Span Kind Based on Actual Operation

Datadog provides kinds to describe workflows, agents, models, and supporting steps. [Span kinds](https://docs.datadoghq.com/llm_observability/quickstart/terms/).

| Kind | Used for | Information worth observing |
|---|---|---|
| `workflow` | A sequence of steps orchestrated in a deterministic structure | Overall input/output and flow outcome |
| `agent` | Sequence of actions dynamically decided by a model/agent | Decisions, execution loops, and observable child steps |
| `llm` | One inference call | Model/provider, permitted messages, usage, latency, error |
| `retrieval` | Fetching data from a knowledge source | Permitted query, documents/ranking, and data source |
| `embedding` | Generating vector representations | Embedding model and necessary input/output info |
| `tool` | Executing code or calling a service/tool | Tool name, validated arguments, outcome |
| `task` | Local processing step supporting the flow | Data normalization, formatting, or validation |

Do not create an `llm` span for every function merely because it sits in an AI application. Vector search and model generation are distinct activities. A local answer-formatting step should not be counted as an inference either.

### Model Requesting a Tool vs. Tool Execution Are Two Events

When the model returns a `tool_call`, it indicates a request to use a tool. The tool span should wrap the code that actually executes that request. A model may propose a tool that the dispatcher rejects, cancels, or never runs; a missing tool span in that case is not necessarily an instrumentation bug.

Example:

```text
LLM output: requests read_service_status for demo service
Dispatcher: verifies tool name and permissions/arguments
Tool execution: calls status API within permitted scope
Next LLM input: receives tool result for synthesis
```

Preserve the tool-call identifier if provided by the app/provider and allowed by policy so requests can be matched to results. That identifier aids correlation; parent context remains the mechanism representing the execution tree.

### Retrieval Is More Than an HTTP Call

At the APM layer, a vector database may appear as an HTTP/database request. At the AI layer, you need to know which retrieval it was, what policy-permitted context it returned, and which model turn used that context.

Distinguish query embedding, search, reranking, and prompt assembly when those steps exist and matter. Do not lump them all under `LLM request`, as that hides bottlenecks before inference.

## 3. Define Boundaries and Data Contracts for Each Span

Before adding decorators or wrappers, write a brief map:

| Operation | Start | End | Outcome |
|---|---|---|---|
| Root workflow | Receives valid turn input | Returns result or ends in error/cancel | Success, failure, or app-defined status |
| Retrieval | Before querying knowledge source | Receives results or retrieval error | Permitted context set |
| LLM inference | Before sending model request | Completes response/stream or errors/cancels | Model output and actual usage |
| Tool execution | After request is approved to run | Tool returns result or fails | Classified result and error |
| Local task | Before local processing | Produces output or exception | Corresponding transformation/check |

Record useful fields per scope:

```text
Application: ml_app, service, env, version
Flow: stable operation, journey type, prompt/index/tool versions if applicable
Model: actual model/provider name, permitted parameters, available usage
Retrieval: index/version, top-k, result count, permitted document IDs
Tool: name, attempt, status, error class, and duration
Correlation: trace context and properly governed request/session IDs
```

These are metadata design suggestions; not every key is an automatic field or built-in Datadog metric tag. Custom key names should be standardized and verified in ingested data.

### Avoid Unnecessary Payload Duplication

Raw prompts, documents, and tool arguments can contain sensitive data. Decide what to record before enabling auto-instrumentation; metadata and document IDs are sometimes enough for investigative questions.

Datadog supports span processors to modify, mask, or drop data before sending. Verify policies on both manual and automatic spans as well as error messages/tool results. [Agent Observability data governance](https://docs.datadoghq.com/llm_observability/data_governance/).

Redacting telemetry data does not alter the application payload sent to models/tools. Those are separate data flows and must be governed according to application design.

## 4. Combine Automatic and Manual Tracing Deliberately

Automatic instrumentation captures supported providers/frameworks; custom operations use the SDK or an appropriate OpenTelemetry/HTTP API path. Coverage depends on language, library, and version. [Instrumentation approaches](https://docs.datadoghq.com/llm_observability/instrument/).

A typical rollout plan:

1. Identify SDK, framework, provider client versions, and export path.
2. Initialize instrumentation early per language guidance, before imports requiring patching.
3. Check which inference/framework operations are already traced automatically.
4. Add missing root workflow/agent and custom retrieval/tool/task spans.
5. Emit test lab data to inspect the span tree and payload policy.

Do not wrap an already auto-instrumented provider call in an extra manual `llm` span and count both as two inferences. Conversely, a workflow containing an LLM span with an underlying HTTP span can represent three valid observability layers of one journey; not every nested span is duplicate data.

Check the integration list for your exact stack rather than assuming coverage because a library is "similar" to a supported framework. [Automatic instrumentation coverage](https://docs.datadoghq.com/llm_observability/instrument/auto_instrumentation/).

## 5. Manual Tracing Example for a Lab Flow

The Python example below illustrates placing spans with the Datadog SDK. These fragments must be integrated into a lab app with compatible dependencies/versions; they do not implement a full provider client, vector database, or status service.

### Initializing an Instrumentation Path

One lab option is manual instrumentation sent agentlessly from the backend. The API key is provided via environment secrets rather than hardcoded:

```python
import os
from ddtrace.llmobs import LLMObs

LLMObs.enable(
    ml_app="ops-assistant-lab",
    site=os.environ["DD_SITE"],
    api_key=os.environ["DD_API_KEY"],
    agentless_enabled=True,
    integrations_enabled=False,
)
```

This path intentionally disables automatic integrations to make the example's manual spans clear. Do not combine in-code enabling with `ddtrace-run` without following setup guidance. In applications already using auto-instrumentation, keep the appropriate config and only add missing operations. [SDK setup and manual spans](https://docs.datadoghq.com/llm_observability/instrument/sdk/).

Also configure environment/service/version per backend conventions, such as `env=lab`, `service=ops-assistant-api`, `version=lab-1`. These provide operational context while `ml_app` groups the AI application; include both when searching traces. Site, API key, Agent/agentless mode, and export reachability must match the real deployment path.

### Adapter Contract in the Lab Application

The orchestration snippet below assumes an application-supplied `adapters` object:

| Adapter | Example contract |
|---|---|
| `search(question)` | Returns permitted lab documents, each with `id`, `name`, `text`, `score` |
| `generate(messages, phase=...)` | Returns `text`, `usage` if available, and `requested_tool` during the plan phase |
| `read_demo_status(arguments)` | Only reads permitted demo service status, returning a safe result string |

`requested_tool` is an internal structure of the lab adapter, not a universal standard field across all model APIs. Provider-specific responses must be translated into this contract by the adapter. Data in `messages`, documents, and tool results in the lab must all be synthetic or approved for capture.

```python
from ddtrace.llmobs import LLMObs
from ddtrace.llmobs.decorators import workflow, retrieval, tool, llm

@retrieval(name="search_knowledge")
def fetch_context(question):
    documents = adapters.search(question)
    LLMObs.annotate(
        input_data=question,
        output_data=documents,
        metadata={"knowledge_index": "ops-lab-v1"},
    )
    return documents

@tool(name="read_service_status")
def read_status(arguments):
    result = adapters.read_demo_status(arguments)
    LLMObs.annotate(input_data=arguments, output_data=result)
    return result

@llm(
    name="invoke_model",
    model_name="lab-model-v1",
    model_provider="custom",
)
def infer(messages, phase):
    response = adapters.generate(messages, phase=phase)
    usage = response.get("usage", {})
    token_metrics = {
        key: usage[key]
        for key in ("input_tokens", "output_tokens", "total_tokens")
        if key in usage
    }
    LLMObs.annotate(
        input_data=messages,
        output_data=[{
            "role": "assistant",
            "content": response.get("text", ""),
        }],
        metadata={"phase": phase},
        metrics=token_metrics,
    )
    return response

@workflow(name="answer_request")
def answer_request(question):
    LLMObs.annotate(tags={"journey": "service-status-lab"})
    documents = fetch_context(question)
    context = "\n".join(doc["text"] for doc in documents)
    messages = [{
        "role": "user",
        "content": f"Lab question: {question}\nLab context: {context}",
    }]
    plan = infer(messages, phase="plan")
    requested = plan.get("requested_tool")
    if requested:
        if requested["name"] != "read_demo_status":
            raise ValueError("Tool is outside the lab allowlist")
        result = read_status(requested["arguments"])
        messages.append({"role": "assistant", "content": plan["text"]})
        messages.append({"role": "tool", "content": result})
    final = infer(messages, phase="answer")
    return final["text"]
```

`lab-model-v1` and `custom` simply identify the example's model adapter. With real providers, record the actual model/provider name; do not keep lab labels that later distort breakdowns or estimated costs. Token counts must come from valid response/adapter data. Do not fabricate usage when a provider omits it.

In the snippet, the model plan is translated into a tool request by the adapter before the dispatcher executes it. The application must validate both arguments and permissions inside the adapter prior to calling services; having a tool name in an allowlist is not enough to accept arbitrary targets or arguments.

The example annotates only output text to demonstrate call boundaries. If you need structured tool calls/results in LLM messages, map fields according to the corresponding SDK/provider format and preserve tool-call IDs when appropriate. Document formats for retrieval also differ from output messages for `llm`. [Span I/O formats](https://docs.datadoghq.com/llm_observability/instrument/api/#api-standards).

### Expected Tree

For turns requesting a tool, the root contains retrieval, plan inference, tool, and answer inference. If the adapter does not request a tool, do not create a dummy tool span just to keep the tree looking full.

Decorators create nesting when child operations run within the parent's active context. Calling a helper outside the workflow scope, or closing the root before background work finishes, can alter the tree from its intended design. Use a lab run to inspect parent IDs and timestamps rather than just checking "multiple spans exist".

## 6. Preserving Context Across Async and Multiple Services

A workflow often crosses HTTP APIs, queues, or other workers. Traces break if context is not propagated and activated properly on the receiving side.

Model to maintain:

```text
Service A has active span
  → inject context into request/message carrier
  → transport delivers carrier to B
  → B extracts/activates context before creating child spans
  → B executes and closes spans according to its lifecycle
```

Supported integrations can handle part of this automatically. For custom paths, use the propagation API of your exact SDK/language; do not copy a trace ID into a field and assume context is complete.

For example, the Python SDK provides header helpers. The receiver must activate context before starting spans to be linked. Other SDKs may use shared APM propagation mechanisms; do not apply Python API names across all languages. [Distributed tracing in Agent Observability](https://docs.datadoghq.com/llm_observability/instrument/sdk/#distributed-tracing).

Only propagate headers/context within trusted boundaries and per system policy. Do not forward all headers, auth tokens, or baggage to arbitrary third-party tools. Tracing carriers and business payloads serve different roles.

### Async Neither Automatically Loses Context Nor Guarantees Correct Context

Check your runtime/framework support for coroutines, threads, executors, callbacks, and queue workers. Two common issues are:

- Child work creates spans after the root has already finished or no longer has the right active context.
- A task for one request accidentally inherits another request's context due to faulty lifecycle management.

When running two retrievals in parallel, each operation needs its own span under the right orchestration scope. If independent work happens after returning a response, define its lifecycle clearly and use SDK-supported context/link relationships rather than artificially keeping a parent request open until all system work ends.

Session IDs help locate turns in a conversation but do not fix broken context propagation. Verify by inspecting parent-child relationships on a chosen turn, not just by searching for the same session.

## 7. Measuring Model, Tool, and End-to-End Latency

| Quantity | How to read |
|---|---|
| Root duration | Time within the defined orchestration boundary |
| LLM duration | Inference duration within the client/SDK measurement boundary |
| Retrieval duration | Time to retrieve context in that step |
| Tool duration | Tool execution time, including the operation's call path |
| TTFT when available | Time to first output at the instrumentation measurement point |
| Queue or app overhead | Time interval requiring corresponding instrumentation to explain |

Do not sum parent duration and all child durations to compute end-to-end latency. For parallel calls, summing branch durations can also exceed the time the user waited. Read the waterfall, overlapping intervals, and the path determining when results become ready.

For example, two retrievals run in parallel for 400 ms each, followed by a 900 ms model call. Adding the two retrievals to 800 ms plus the model would misread an ideal parallel path. Look at overhead, start times, and waiting on the slowest branch.

### Streaming Must Preserve the True Completion Point

An API returning an iterator/stream object does not mean the model finished generating the response. If the span closes as soon as the iterator is created, duration and errors may miss the actual streaming phase.

Identify first output, stream completion, cancellation, and trailing usage. If a stream is interrupted, do not record full success or estimate output tokens merely from a few received chunks. Preserve application status and only fields actually known.

Datadog provides TTFT and generation timing metrics when spans contain valid timing; units and measurement points must be interpreted based on the active instrumentation. Missing timing is not 0, and gateway/client TTFT does not equal time to token display on the user's screen. [Agent Observability timing metrics](https://docs.datadoghq.com/llm_observability/investigate/metrics/).

## 8. Preserving Evidence of Each Attempt, Fallback, and Error

A workflow can succeed after a model or tool failed on the first attempt. Coexisting root success and child failure is valid data when it accurately reflects lifecycle.

Example:

```text
answer_request                         succeeded with fallback
├── search_knowledge                   succeeded
├── invoke_model attempt 1             provider timeout
├── invoke_model attempt 2             succeeded
├── read_service_status                tool unavailable
└── compose_answer                     returns policy-limited answer
```

If the application performs explicit retries, the trace should show each actual call and its outcome. Record attempt/retry reasons per convention where needed. Do not create an extra "virtual" inference just to represent total retries and then add that summary span into token/cost totals like another call.

Errors returned via HTTP 200 or an object carrying a business error field still need proper interpretation by the application. If an adapter catches every exception and returns the string "no information", the span may look successful even though the tool failed. Preserve the actual error class and workflow fallback status using your SDK's error-recording mechanism.

Conversely, the root does not have to be marked error just because an optional tool failed and the app returned a valid contract result. What matters is that viewers can see which step failed, which fallback ran, and the limitations of the final result.

### Cancellation and Loop Limits

An agent may invoke the same tool or model repeatedly. Traces should help count rounds, identify timeout budgets, and pinpoint stopping conditions. Use stable operation names, add bounded metadata for steps/rounds if needed, and avoid generating a new span name from full outputs each iteration.

If a user cancels a request, distinguish cancellation from provider errors. If time or loop budgets are exceeded, record that outcome per the app contract. Do not let a truncated response be described as having completed every step.

Error messages and stack traces must also follow data policy. Do not log full request headers, connection strings, or tool arguments containing secrets just because they appear inside an exception.

## 9. Token Usage and Cost Must Attach to the Right Inference

For every model call, preserve the actual model/provider name and usage known with certainty by the provider or adapter. Common fields are `input_tokens`, `output_tokens`, and `total_tokens`; some providers also report cache/reasoning usage with distinct accounting rules.

Do not set missing fields to 0 just to avoid blank cells on dashboards. "Missing usage" and "usage equals 0" are two different conclusions. Also do not add cache/reasoning counters to totals unless you know how the provider already accounts for them.

A question making two model calls should record usage for both when provided. Retrieved context passed into multiple prompts can increase input tokens across calls; that is not automatically duplicate instrumentation.

To summarize a processing turn:

```text
Turn tokens/cost = sum of actual inferences belonging to the turn,
                   within observable usage/cost data
```

Keep these calculation conditions:

- Do not double-count the same call across both a framework wrapper and a provider wrapper.
- Do not add parent token metrics that already aggregate children as if they were a new call.
- Do not drop failed attempts when they report real usage/cost.
- Do not claim complete cost if some calls lack usage or matching pricing.

The SDK distinguishes numeric metrics annotated on spans from platform metrics generated from recognized keys. Estimated cost requires valid model/provider and appropriate data; custom models may require separate cost annotations. Consult your stack's cost guide and do not treat estimated trace cost as the provider invoice. [Token and cost annotations](https://docs.datadoghq.com/llm_observability/instrument/sdk/#cost-monitoring).

Custom tags on spans do not automatically become dimensions of every Agent Observability metric. Check supported metric tags and configure custom tags for tokens/cost when needed, while avoiding high-cardinality request IDs or raw queries. [Agent Observability metrics](https://docs.datadoghq.com/llm_observability/investigate/metrics/).

## 10. Technically Successful Retrieval Does Not Prove a Right Answer

A retrieval span with low duration and no errors only proves the operation ran as seen by instrumentation. Context may be off-topic, from a stale index, or missing proper permissions; the model can still generate a plausible-sounding answer ungrounded in documents.

When investigating RAG quality, follow the chain:

```text
Question/query
  → embedding/search/rerank if present
  → selected documents and source versions
  → context passed into prompt
  → model output and citations if supported by app
  → appropriate evaluation/feedback
```

A document score is an index/algorithm signal, not a probability that the answer is right by default. Do not directly compare a score from one system against another when definitions differ.

If recording documents, keep identifiers and output structure aligned with the retrieval schema. If policy only permits metadata, use controlled IDs/versions/counts and reference sources; document the limitation that investigators cannot see full context text in traces.

Quality evaluations are a complementary layer alongside operational tracing. Datadog can attach evaluation results to spans; technical errors, latency, and quality assessments are distinct kinds of evidence. [Managed evaluations](https://docs.datadoghq.com/llm_observability/investigate/evaluations/managed_evaluations/).

To compare prompt/index/model versions, keep versions clear and use an appropriate evaluation question set. Changing a prompt and seeing one faster trace is not enough to conclude the new version improves quality or cost across all traffic.

## 11. Verifying Traces After Instrumenting

Pick a lab turn with a known sequence. Compare the actual tree against steps executed by the app:

| Item to verify | Signs to investigate |
|---|---|
| One root matching the turn lifecycle | Multiple disconnected roots for the same sync sequence, or root ending prematurely |
| Actual inferences captured | Missing provider call or double-counting the same operation |
| Retrieval/tools match path taken | App step ran without a span, or dummy span emitted for unexecuted step |
| Context preserved across services/tasks | Orphan spans, wrong parent, or attached to a different request |
| Reasonable timing | Child exceeds parent boundary due to lifecycle/context bugs, or streaming ended early |
| Appropriate I/O and metadata | Raw secrets, oversized payloads, mis-mapped documents/messages |
| Accurate outcome | Tool failed yet all spans show success, or valid fallback misinterpreted |
| Sourced usage | Fabricated tokens, missing usage turned into 0, or duplicated cost |

When traces are missing or incomplete, check `ml_app`, site, SDK initialization, supported integrations, exporter/transport, and sampling policy. Having APM HTTP spans does not guarantee semantic spans for models/retrieval/tools exist in Agent Observability.

If using OpenTelemetry, Datadog-supported mappings/semantic conventions are required for that ingest path. A generic APM span named `llm` does not automatically supply structured AI data. [OpenTelemetry instrumentation](https://docs.datadoghq.com/llm_observability/instrument/otel_instrumentation/).

### A Sequence for Investigating Latency or Failures

1. Filter by the right application, environment, version, and time range.
2. Open the affected turn's root and confirm permitted input/context.
3. Read the waterfall to find the branch governing completion time.
4. Inspect relevant retrieval/tool/model spans, including attempts and fallbacks.
5. Pivot to dependency APM/logs/metrics where suitable instrumentation/correlation exists.
6. Compare against a turn under equivalent conditions before concluding a root cause.

A slow tool span may reflect a slow external API, queueing, or a local adapter; check supporting spans/timings. A slow model call may reflect long input, long output, provider latency, or retries. Traces are only reliable when measurement boundaries and usage data are properly understood.

## 12. Practicing on a Lab Workflow

Set up a small application following the example adapter contract using synthetic documents and service statuses. You may use a mock model adapter to inspect span trees before calling a real provider; synthetic latencies/usages must be labeled lab-only and never treated as real operational metrics or pricing.

### A. Baseline a Turn With Retrieval and Tool

Initialize instrumentation according to your chosen SDK version, selecting clear auto/manual paths and I/O policy before emitting data. Trigger a turn where the plan requests `read_demo_status`, the adapter reads only the demo service, and synthesis produces the final answer.

In Datadog, find the trace by `ml_app`, environment, and time range. Record the observed root and child spans, inference count, tool name, and lab data version. Compare order, parent relationships, and outcome against control logs stripped of sensitive data.

The tree must reflect what actually happened rather than adding nodes to match a diagram. If real normalization or embedding tasks exist in the lab, add matching span kinds; if not, do not pretend production always includes those steps.

### B. Slow Down a Single Step

If the lab adapter supports controlled slow-response modes, apply delay to retrieval and then to the tool in separate turns. Observe where durations and the critical path change and how the root increases. Do not generate load against an external service merely for a lab exercise.

If testing parallel branches, verify spans overlap sensibly and parent context never leaks to another request. Note the difference between summed child durations and actual wall-clock flow time.

### C. Trigger an Error and Contract Fallback

Configure the lab tool to return a controlled error. Check the error span, attempt if any, and root outcome when the app falls back. Next, test an unrecoverable failure to compare workflow termination.

Keep error messages safe and ensure handlers do not erase evidence. If every span still shows success when the tool actually failed, fix status recording before using dashboards to measure reliability.

### D. Verify Privacy and Missing Data

Use a synthetic sentinel string in lab input and tool results to confirm telemetry policy removes or masks it everywhere needed. Check automatic spans, manual spans, and error paths. Never use real secrets as test sentinels.

Create a mock response without token usage and verify it does not turn into 0 or fabricated totals. If the lab includes streaming, verify completion/cancellation and first-output measurement points for your instrumentation.

### E. Record Results and Limitations

```text
Application / service / environment / version:
SDK, framework, and export path:
Auto/manual operations:
Baseline turn trace/root:
Actual model calls, retrieval, and tools:
Parent context across async/services if verified:
Observed errors/retries/fallbacks:
Usage/cost sources and missing parts:
I/O policy and lab sentinel results:
Sampling policy:
Instrumentation gaps and next steps:
```

If a scenario was not executed or lacks supporting infrastructure, mark it as unverified. These steps form a practice plan; do not treat sample code as proof of telemetry in a Datadog account.

## 13. Scaling Up Under Control

After establishing a baseline, expand incrementally to additional providers/frameworks, parallel branches, or distributed workers. Keep operation names stable, prompt/index/tool versions explicit, and watch spans-per-turn counts to spot unexpected loops or instrumentation growth.

Choose sampling and I/O detail based on investigative needs, data sensitivity, and ingestion cost. Do not turn on full payloads for every request just to avoid designing metadata. Also document sampling clearly so readers do not mistake visible span counts for total system call volume.

This lab succeeds when you can build a meaningful trace for an AI turn, explain every model/retrieval/tool operation, and trace bottlenecks or failures without double-counting usage. With an accurate execution tree and governed data, metrics, logs, APM, and evaluations can then provide reliable perspectives for operating AI applications.

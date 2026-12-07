# Linking Prompts, Versions, and Execution Outcomes

After a prompt change, an AI application may generate longer answers, consume more tokens, or drop in quality on a subset of questions. If traces only capture the model name and output, operations teams struggle to tell which template, which revision, and which context produced that result.

The link to establish is: a specific model call uses a defined prompt template and version, populated with that turn's variables, executed under a model/application configuration, and produces outputs and associated metrics. Datadog Prompt Tracking supports attaching prompt information to LLM spans for investigation and comparison. [Prompt Tracking](https://docs.datadoghq.com/llm_observability/instrument/prompt_tracking/).

This lesson uses a lab policy Q&A assistant as an example. Both templates and data are synthetic; the code fragments only illustrate instrumentation and do not implicitly create prompts or alter traffic in a Datadog account.

## 1. Separate Identifiers Before Adding Tags

| Component | Role | Illustrative example |
|---|---|---|
| Application identity | Group of the AI application being observed | `ml_app=policy-assistant-lab` |
| Prompt ID | Stable logical name for a prompt task | `policy-answer` |
| Prompt version | Distinguishes template/revision contents in the workflow | `2.1.0` |
| Variables | Values populated for a single invocation | Question and context of the lab turn |
| Application release | Application code/config release | `version=release-42` |
| Model/config | Actual model and inference parameters | Model name, temperature, output limit |
| Execution identity | Turn and span that executed the call | Trace ID, span ID, request correlation |
| Evaluation identity | How the outcome was evaluated | Dataset/rubric/evaluator version when present |

Application release and prompt version can change independently. One release may serve two prompt versions during a rollout; the same prompt version may run across multiple releases.

Do not use one generic `version` tag and leave readers guessing whether it means code or prompt. Keep operational `version` following service conventions, while prompt metadata uses its own structure and explicit identifiers.

### Prompt ID Is the Task, Not the User Question

`policy-answer` can serve many questions. Using the full question as the prompt ID or span name causes lists to explode, hinders aggregation, and risks leaking sensitive information.

If a workflow has a planning prompt and a synthesis prompt, assign different IDs when their tasks differ. Keep ID scope consistent within the application; do not change the ID just because a new user or new request arrives.

### Deployment Labels Alone Do Not Describe Execution Versions

Names like `production`, `latest`, or a rollout label are version-selection targets that shift over time. The record of a model call needs the actual resolved version/content, not just the label requested by the caller.

For example, requests A and B both carry the production label yet run at different times using two different revisions. A local fallback should likewise never be tagged as though it successfully used a revision from the registry.

## 2. Templates, Variables, and Final Inputs Are Distinct Layers

Illustrative template:

```text
Based on the lab document below, answer briefly in Vietnamese.
If the document is insufficient, state clearly what is unknown.
Question: {{question}}
Document: {{context}}
```

Variables for one turn:

```json
{
  "question": "When is the demo service maintenance window?",
  "context": "Lab document: demo maintenance is scheduled for Saturday evening."
}
```

The input received by the model is the rendered result, potentially augmented with system messages, conversation history, tool schemas, or client-specific formatting. Those layers must be understood when reproducing a run.

```mermaid
flowchart LR
    P[Prompt ID and template revision] --> R[Render via application renderer]
    V[Turn variables] --> R
    H[History, context, and tool definitions if any] --> M[Actual model payload]
    R --> M
    C[Model and runtime config] --> L[LLM span]
    M --> L
    L --> O[Output, usage, latency, and errors]
    O --> E[Evaluation or feedback if any]
```

Changing the question or retrieval context does not mean changing the template. If a version were computed from the fully populated prompt, every request would become its own "version", losing the ability to compare templates.

Conversely, identical templates and variables paired with different history/tool schemas pass different payloads to the model. Therefore, prompt version is one part of the execution record and not enough on its own to explain every output difference.

### Keep a Single Source of Truth for Formatting and Tracking

The variables recorded as metadata must match the exact set used for rendering. Never render with new context and annotate with old context; metadata will look complete yet fail to explain the output.

If content goes through trimming, extra instructions, or conversion into chat messages, document the transformations involved. Instrumentation should observe the existing data flow rather than arbitrarily rewriting prompts just to make metadata easier to attach.

## 3. Content-Based Versions vs. Application-Assigned Versions

Datadog supports auto-generating versions from templates/chat-templates when no explicit version is provided; when a version label is provided, the system uses the supplied label. [Prompt version tracking](https://docs.datadoghq.com/llm_observability/instrument/sdk/#version-tracking).

| Management approach | Useful when | Responsibility to maintain |
|---|---|---|
| Template content-based version | You want to detect content edits without manual labeling | Send a stable template, keeping dynamic values separate |
| Application-assigned version label | You already have a release process for prompts | Never reuse the same label for different content in the same scope |
| Revision from prompt registry | The app already fetches prompts via a registry | Record the actually resolved revision and proper fallback/rollout status |

Do not assume a custom hash/algorithm you write matches Datadog's auto-generated version. If you add an internal content digest to verify consistency, give it a distinct name and definition; it supports investigation rather than replacing the product's version field.

### Keep Labels and Content Consistent

In application workflows, treat a published ID–version pair as an immutable revision whose content is preserved. When a template changes meaning or structure, create a new revision per convention. If an old label is reused for new content, per-version charts will mix two behaviors without alerting investigators.

Minor whitespace edits may register as content differences depending on version management. Decide normalization explicitly rather than normalizing inconsistently and expecting historical comparisons to stay clean.

Items to record separately to avoid ambiguity:

```text
prompt_id and prompt_revision
application_release
model_name/provider/config revision
retrieval_index/document snapshot if present
orchestration/tool schema revision
renderer/config revision if it affects the payload
```

These are system record suggestions. Not every field is a built-in facet or metric dimension in Datadog.

## 4. Attach Prompts to the Right LLM Span

A workflow can call the model three times: choosing a plan, checking tool results, and writing the answer. Having a single prompt version tag on the root is insufficient when each call uses a different template.

Attach structured prompt metadata at the scope of the corresponding inference call:

```text
workflow: answer_question
├── llm: plan          prompt=policy-plan@1.3.0
├── tool: read_policy
└── llm: answer        prompt=policy-answer@2.1.0
```

The prompt ID/version on the `answer` span must align with the output/usage/latency of that exact inference. You can add summary metadata on the root for lookup, but the root does not replace per-call attachment.

`annotation_context` binds metadata to LLM spans created within its scope; it does not create an LLM span by itself. Thus, you still need supported client auto-instrumentation or proper manual LLM instrumentation. [Tracking prompt usage](https://docs.datadoghq.com/llm_observability/configure/prompt_management/#track-prompt-usage).

Keep the scope tight around the call so prompt A does not leak onto call B. With multiple inferences across a conversation turn, inspect every provider call, not only the first. With async/parallel branches, verify each task's context and parent relationships on lab data.

## 5. Example of Tracking a Local Prompt

This Python example demonstrates a template with two variables. The Agent Observability SDK must already be initialized with the right site/application and export path. These snippets do not set up credentials or implement a model client.

`model_adapter` is the lab application's adapter: it accepts messages and config, returning `text` and `usage` if present. It is not a standard model API provided by Datadog. Passed data must be lab data permitted for capture.

### Rendering and Metadata Both Derive From the Template

```python
import re
from ddtrace.llmobs import LLMObs
from ddtrace.llmobs.decorators import llm

PROMPT_ID = "policy-answer"
PROMPT_VERSION = "2.1.0"
TEMPLATE = (
    "Dựa trên tài liệu lab dưới đây, trả lời ngắn bằng tiếng Việt.\n"
    "Nếu tài liệu không đủ, nêu rõ phần chưa biết.\n"
    "Câu hỏi: {{question}}\n"
    "Tài liệu: {{context}}"
)
PLACEHOLDER = re.compile(r"\{\{([A-Za-z_][A-Za-z0-9_]*)\}\}")

def render_lab(template, values):
    return PLACEHOLDER.sub(lambda match: values[match.group(1)], template)

@llm(
    name="policy_model_call",
    model_name="lab-model-v1",
    model_provider="custom",
)
def invoke_lab_model(messages):
    response = model_adapter.generate(
        messages,
        temperature=0,
        max_output_tokens=128,
    )
    usage = response.get("usage", {})
    LLMObs.annotate(
        input_data=messages,
        output_data=[{"role": "assistant", "content": response["text"]}],
        metadata={"temperature": 0, "max_output_tokens": 128},
        metrics={
            key: usage[key]
            for key in ("input_tokens", "output_tokens", "total_tokens")
            if key in usage
        },
    )
    return response

def answer_lab_question(question, context):
    values = {"question": question, "context": context}
    rendered = render_lab(TEMPLATE, values)
    prompt_metadata = {
        "id": PROMPT_ID,
        "version": PROMPT_VERSION,
        "template": TEMPLATE,
        "variables": dict(values),
    }
    with LLMObs.annotation_context(
        prompt=prompt_metadata,
        tags={"prompt_source": "local", "journey": "policy-lab"},
    ):
        return invoke_lab_model([{"role": "user", "content": rendered}])
```

The renderer in this fragment only handles the lab's simple placeholder syntax and performs a single pass over the template. Real applications should keep their existing renderer/templating library; instrumentation is not a reason to swap templating engines. Missing variables should be handled as errors per the app contract rather than silently inserting empty strings and masking bugs.

The decorator creates the LLM span; the annotation context attaches prompt metadata to the span created when calling `invoke_lab_model`. If the provider is already auto-instrumented, do not add a decorator around the same inference; wrap the auto-instrumented call in the annotation scope instead. [SDK prompt annotations](https://docs.datadoghq.com/llm_observability/instrument/sdk/#prompt-tracking).

`prompt_source` and `journey` are custom tags in this example. Model `lab-model-v1` is a placeholder for the lab adapter. With real providers, record the actual identity/config and only take grounded usage; never keep a fake model name in production analysis.

### Why Not Record Prompt Metadata After the Call Finishes?

When annotation happens outside an active span or in a different context, data may fail to attach to the target inference. Place metadata in a scope immediately surrounding the call and verify on the actual span.

Do not hold a global mutable dictionary storing variables for all requests. Concurrent requests can overwrite metadata so question A's variables attach to question B's output. Construct variables and metadata per turn, scoped to the call lifecycle.

### Cross-Checking Three Layers in One Run

```text
Template: still retains question/context placeholders
Variables: exact values of the lab turn
LLM input: exact rendered result and actual messages sent
```

If template metadata uses a new version while rendered input comes from an old cache, traces can carry the wrong version even though the model answers normally. This is why you verify data flow rather than merely checking that a version field is populated.

## 6. Prompt Management Is a Prompt Source, Not a Prerequisite

Prompt Tracking works for prompts stored in existing code/config. Prompt Management adds a registry to create, select, and fetch versions; the two capabilities serve different roles. Adding tracking alone does not force an application to migrate its prompt source to a registry. [Prompt retrieval and tracking](https://docs.datadoghq.com/llm_observability/configure/prompt_management/).

If the app already uses managed prompts, record the exact revision resolved via environment, targeting, or exact version selection. Do not log only the parameter requested by the caller and assume that was definitively the executed revision.

Operational questions to answer:

| Question | Reason |
|---|---|
| Did the caller select an environment/label or exact revision? | Both mechanisms can serve different versions |
| Which actual revision was resolved? | Match against the output of each inference |
| Is there caching or a local fallback? | The version used may differ from the intended selection |
| Is model configuration fetched alongside the prompt? | The template may match while inference config differs |
| Are transformations applied after formatting? | Automatic metadata may require explicit annotation |

### Transformations Can Break Automatic Linking

In supported Python paths, formatted managed prompts can be linked automatically when passed directly to an instrumented client. If you copy, concatenate strings, rebuild messages, or append conversation/tool messages, use an appropriate annotation scope with the same formatted variables. For Node.js, follow the SDK's corresponding annotation pattern. [Track managed prompt usage](https://docs.datadoghq.com/llm_observability/configure/prompt_management/#track-prompt-usage).

Especially in multi-turn conversations, subsequent provider calls still need the right prompt link. Knowing the first call had metadata does not prove later calls after appending tool results are also linked accurately.

### Record Fallbacks Accurately

If an app falls back to a local template because the registry is unavailable, the execution record must show the source/fallback and revision of the actual content. Never assign the requested registry revision to output produced by a different fallback template.

A metadata convention might be `prompt_source=local_fallback` paired with an internal fallback revision. This is an application convention; inspect actual fields supported by your SDK and pair metadata properly rather than assuming every SDK provides identical tags.

Also do not treat successful prompt retrieval as having created a trace. Retrieval may succeed independently, while linking to LLM spans requires Agent Observability and corresponding instrumentation to be enabled.

## 7. Link Outcomes at the Right Granularity

An LLM span should let you view the prompt revision alongside:

- Input/messages and variables within permitted observability scope.
- Output or completion type: completed, errored, cancelled, incomplete stream.
- Actual model/provider and configuration used.
- Grounded usage/timing/errors captured by instrumentation.
- Properly correlated evaluations or feedback when configured.

Do not substitute a quality score for technical errors, or treat an exception-free call as a correct answer. A response may be fast and use few tokens yet omit mandatory facts; a slow response may come from retrieval/tools rather than template generation.

### Turns With Retries or Fallback Models

If the first attempt fails and the next passes, prompt metadata must follow each call accurately. If a retry keeps the same template/variables, multiple inferences sharing the same revision make sense. If a fallback model uses a different template or config, record that difference instead of merging all attempts under the initial label.

Workflow total usage/cost must reflect actual calls and available data. Do not take only the final output's usage; likewise, do not double-count spans representing the same inference.

### Evaluations Have Their Own Versions

Changing an evaluator/rubric can alter pass rates even when prompts did not change. When comparing quality by prompt version, keep track of the evaluator, dataset/slice, and scoring method.

Datadog tracks versions for custom evaluators and attaches evaluator versions to corresponding results. Prompt version and evaluator version are distinct fields. [Evaluator versions](https://docs.datadoghq.com/llm_observability/investigate/evaluations/llm_as_a_judge_evaluations/evaluator_versions/).

User feedback should be tied to a specific turn/answer rather than only a broad session. A conversation may have used multiple prompts and revisions before the user submitted feedback.

## 8. Reproducing a Run Does Not Guarantee Identical Output

For useful reproduction, store or maintain authorized retrieval for:

```text
Prompt template/revision and variables
Necessary messages/history/tool definitions
Model/config and provider revision when available
Retrieval sources/document versions or appropriate snapshots
Code/orchestration/tool versions
Input/output/outcome and evaluation context
```

Models may not be strictly deterministic; provider/model serving can also change. Setting temperature to 0 does not guarantee identical output bytes across every run. Tracing identifies conditions and supports experiment reproduction without promising determinism that the runtime does not provide.

If only document IDs are kept yet sources changed or are no longer retrievable, context reproduction is limited. If policy redacts raw variables, note that an environment with source access or a lab substitute is needed; do not call a replay complete when facts are missing.

Datadog offers Playground to test prompts/inputs and run experiments with datasets/evaluators. Select permitted data and confirm config before running, since it triggers a new inference under its own conditions. [Agent Observability Playground](https://docs.datadoghq.com/llm_observability/improve/playground/).

## 9. Investigating an Outcome With Prompt Tracking

In the Agent Observability UI, use Prompts and Trace Explorer to find a prompt/revision and open related LLM spans. The prompt view lets you navigate from a template change directly to calls that used that revision. [Use Prompt Tracking](https://docs.datadoghq.com/llm_observability/instrument/prompt_tracking/#use-prompt-tracking-in-agent-observability).

A concrete investigation sequence:

1. Identify application, environment, time window, and the outcome to inspect.
2. Open the LLM span that generated that output; check the prompt ID/version.
3. Cross-check template, variables, actual input, and source/fallback if any.
4. Inspect model/config, usage, latency, and call outcome.
5. Open related workflow/retrieval/tool spans if context or latency needs explanation.
6. Compare with evaluations/feedback and a run under equivalent conditions.

If a workflow uses two prompts, start from the span that produced the output under investigation. A root tag showing `policy-plan@1.3.0` must not be used in place of `policy-answer@2.1.0` from the final answer span.

### Choosing the Unit of Analysis

| Unit | Example signals | Limitation to note |
|---|---|---|
| LLM call | Inference tokens, latency, errors | One request can have multiple calls |
| Workflow/request | Answer time, attempts, final outcome | Includes retrieval/tools and orchestration |
| Session | Multiple conversation turns | May span multiple prompt versions |
| Dataset record/experiment run | Quality score or format compliance | Depends on dataset and evaluator/config |

More model calls do not automatically mean more users or more requests. If a revision causes an agent to run extra tool/model rounds, inspect both per-call metrics and per-request totals.

## 10. Comparing Versions Within the Same Context

A chart grouped by prompt version helps spot differences, yet is not enough to attribute cause to the prompt. Check at least:

```text
Question types and difficulty distribution
Input/context/history length
Model/provider and inference configuration
Application/tool/retrieval versions
Time of day, regions, and dependency health
Sampling and retained data subset
Dataset/evaluator version and evaluated scope
```

### Example: Overall Averages Can Mislead

Suppose lab data looks like this:

| Prompt | Simple questions | Group latency | Complex questions | Group latency |
|---|---:|---:|---:|---:|
| v1 | 80 | 1.0 s | 20 | 4.0 s |
| v2 | 20 | 0.9 s | 80 | 3.6 s |

The v1 average is `(80 × 1.0 + 20 × 4.0) / 100 = 1.6` seconds. The v2 average is `(20 × 0.9 + 80 × 3.6) / 100 = 3.06` seconds.

Overall, v2 looks slower; within each group, v2 is faster in both. These synthetic figures show why traffic mix must be checked before blaming a prompt for a regression.

The same holds for quality: a revision evaluated on easy questions cannot be fairly compared to a revision facing many missing-context queries. Separate slices or use an equivalent lab set, documenting sample counts and limits.

### Multi-Dimensional Evaluation

You can maintain a comparison table:

| Outcome group | What to inspect |
|---|---|
| Operational | Errors, latency distributions, attempts/fallbacks |
| Resource/cost | Input/output usage, observable cost per call/request |
| Quality | Factual accuracy, context grounding, formatting, business criteria |
| Data coverage | Retained/evaluated samples, missing data, or spans missing metadata |

Missing evaluations do not mean pass. Missing token usage does not mean 0. If only part of traffic is evaluated or pricing is incomplete, state that gap rather than presenting a revision as fully validated.

With prompt experimentation or rollouts, separate assignment, actually used revision, and linked outcomes. Datadog provides experimentation/rollout capabilities, yet sparse or unmatched outcomes can limit conclusions; finishing a rollout does not prove the candidate is better. [Prompt Experimentation](https://docs.datadoghq.com/llm_observability/improve/online_experiments/prompt_experimentation/).

## 11. Common Linking Errors

| Symptom | Where to check |
|---|---|
| Every request becomes a different prompt/version | Is rendered input or user text used as template/ID? |
| Prompt appears without a linked output/call | Is there an actual LLM span inside the annotation scope? |
| Metadata from prompt A lands on inference B | Scope too broad, global mutable state, or broken async context |
| Same version holds different content | Reused label, stale cache, or different source/config |
| Right template/version but wrong variables | Formatting used one variable set and annotation used another |
| Expected registry revision mismatches run | Environment/targeting/exact version/cache/fallback behavior |
| First call has prompt, later conversation calls lack it | Messages rebuilt/extended outside annotation coverage |
| Replay produces different output | Different model/config/context/history or non-deterministic runtime |
| Prompt chart looks healthy yet requests are slow | Multiple calls, retrieval/tools, or non-inference orchestration |
| Queries/metrics lack expected custom fields | Distinguish span metadata, facets, and metric-supported dimensions |

When fixing issues, preserve links to old runs, test/app versions, and a sanitized expected/actual example. Only add or adjust necessary metadata; do not change business prompt text at the same time if your goal is verifying linking.

An instrumentation fix passes when the right inference receives the right prompt revision and values, unrelated calls remain untouched, and the I/O policy holds. Seeing a populated `version` field alone is not enough.

## 12. Data Governance for Prompt Tracking

Templates can contain internal instructions; variables, retrieved documents, and history can contain user information. Decide what to store, what to redact, and who may view it before expanding collection.

Datadog supports span processors to edit or filter data before sending and provides access controls at appropriate scopes. Verify availability and actual configuration for your application. [Data governance](https://docs.datadoghq.com/llm_observability/data_governance/), [Access control](https://docs.datadoghq.com/llm_observability/data_governance/access_control/).

Follow practical rules:

- Use synthetic data for examples, Playground, and lab datasets.
- Never put secrets into prompt IDs, version labels, span names, or tags.
- If variables are redacted, document replay limits and how authorized users can reference source data.
- Inspect auto/manual spans, error paths, and prompt metadata—not only output text.
- Avoid high-cardinality request/session IDs in metric dimensions when unnecessary.

A content hash or obfuscated label does not guarantee all raw data on a span is masked. Review policies at every location that could hold payloads and verify with a lab sentinel, never real secrets.

## 13. Practicing Linking Two Prompt Versions

This exercise uses a local template, a lab adapter, and synthetic data. You do not need to push prompts into a registry to practice tracking.

### A. Prepare Three Data Categories

| Lab record type | Question/context | What to verify |
|---|---|---|
| Clear answer | Context contains demo maintenance schedule | Answer stays faithful to given facts |
| Missing info | Asks about price when context has no price | Does not fabricate a number |
| Conflicting context | Two lab docs state different schedules | Notes inconsistency or follows defined contract |

Assign IDs to records and record data snapshot/version. These criteria form a lab rubric, not default built-in Datadog evaluators.

### B. Record One Version With Multiple Variable Sets

Use `policy-answer@2.1.0` across multiple records. Verify model calls share the same prompt ID/version while variables/inputs vary per record.

Save trace/span IDs of calls and compare outputs, model/config, and available usage. If each record creates a new version, fix how templates and variables are separated.

### C. Create a New Template Revision

For example, the new revision instructs listing used lab sources and stating explicitly when context conflicts. Assign a new version per workflow while keeping the logical ID if the policy-answering task stays the same.

Run the same records, model/config, and appropriate evaluator/rubric to form an initial comparison. With real models, note variability and test budget; you can use a mock adapter to verify metadata first, though synthetic output/usage does not prove real provider quality.

In the UI, find both revisions, inspect the diff, and open calls from each. Confirm new metadata reflects the newly rendered template rather than just relabeling the old payload.

### D. Verify Scope With Two Prompts in One Workflow

Add a planning call and an answer call if the lab supports it. Assign distinct metadata per call type and confirm they do not mix during sequential or parallel runs.

If the app supports multi-turn conversations, inspect a provider call after history/tool messages are appended. Record annotation scope and details for that call.

### E. Verify Source/Fallback If a Registry Exists

If the lab app already uses Prompt Management, observe both actual resolved revisions and an intentionally arranged fallback path. Do not mark registry behavior verified merely because local tracking works.

Cross-check templates, values, and revisions on spans from both paths. Record source/fallback via SDK-supported fields or app conventions; never attach a metadata revision that mismatches executed content.

### F. Hand Off Evidence

```text
Application/service/environment/release:
Prompt ID, revision, and template source:
Renderer and model/config:
Trial records/context snapshot:
Trace/span IDs for each inference:
Verified variables and inputs:
Associated output/usage/errors/evaluations:
Prompt/evaluator/dataset versions used in comparison:
Registry/cache/fallback if verified:
Data policy and replay limitations:
Remaining linking issues and owner:
```

This practice succeeds when you can trace from a specific output back to the exact template/revision, identify the variables and config involved, and compare revisions within evidence bounds. That link helps explain AI behavior changes using execution data while staying honest about what traces alone cannot prove.

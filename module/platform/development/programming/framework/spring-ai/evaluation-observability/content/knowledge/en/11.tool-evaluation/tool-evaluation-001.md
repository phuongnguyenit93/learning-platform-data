# Evaluating the Decision to Call or Not Call a Tool

In a Spring AI application, a language model can answer directly or request a tool call to fetch data, perform calculations, or execute an action. System quality depends not only on the results returned by tools, but also on the **decision of whether a tool needs to be called in the first place**.

For example: a user asks “Where is my order A123?”. If the application has an order lookup tool and the user is authenticated, the model should look it up rather than guess the shipping status. Conversely, when a user asks “What is an order ID used for?”, calling the order lookup service is unnecessary, increasing latency and cost without improving the answer.

This is part of **evaluating Spring AI application quality with verifiable datasets and criteria**. Evaluation results must be connected to traces, metrics, processing time, and cost to detect when a prompt, model, or pipeline version starts calling tools incorrectly.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish the **call / no-call tool decision** from tool name selection, argument generation, tool execution, and answer synthesis.
- Write labeling rules for mandatory call, no-call, and context-dependent scenarios.
- Build an evaluation dataset containing both positive and negative scenarios, including information about available tools, permissions, and already-provided data.
- Record tool calls in Spring AI, compare them against gold labels, and compute precision, recall, over-calling rate, and miss rate.
- Use traces, metrics, cost, and latency to identify root causes, compare versions, and prevent regressions.

## 2. Which Decision Are We Evaluating?

At each step of a conversation, the system has several pieces of information:

1. The user's current request and relevant conversation history.
2. Data or retrieval results already present in the context.
3. The list of tools actually provided to the model, along with descriptions and parameter schemas.
4. Access permissions, safety policies, cost limits, and action confirmation requirements.
5. Results or errors from previous tool-calling steps.

From this state, the system must decide **whether to answer using existing context, ask for more information, refuse an unauthorized action, or call a specific tool**.

There are four quality levels to separate:

| Evaluation Level | Question to Answer | Example Error |
| --- | --- | --- |
| Call decision | Should a tool be used at this step? | Guessing order status instead of looking it up |
| Tool selection | If needed, which tool is appropriate? | Selecting a weather lookup tool to find an order |
| Arguments and execution | Are arguments valid, is permission granted, and does the tool succeed? | Passing the wrong order ID or skipping authentication |
| Result usage | Is the answer accurately grounded in the tool result? | The tool returns “processing” but the model says “delivered” |

This lesson focuses on the **first level**, while showing how to connect it to the other three levels. An accidentally correct answer does not prove the tool call decision was right; a failing tool does not automatically prove the call decision was wrong.

### Three Useful Label Types

| Label | Meaning | Illustrative Scenario |
| --- | --- | --- |
| **CALL** | Must call an appropriate tool to fulfill the request in the current context | Asking for the actual status of an order when lookup permission is granted |
| **NO_CALL** | Should not call any provided tool at this step | Asking for the definition of an order ID when enough knowledge exists to explain |
| **CONDITIONAL** | Decision depends on conditions that must be explicitly stated in the dataset | User requests a refund without confirming the transaction |

Do not use the CONDITIONAL label as a way to ignore hard cases. State the condition clearly: *if confirmed and authorized, call the refund tool; if not, ask for confirmation and do not call yet*. Once the condition is specified, each step can still be scored as CALL or NO_CALL.

**Note on RAG:** automatic retrieval performed by a pipeline is not necessarily a model tool-call decision. If the retriever runs before the prompt reaches the model, the pipeline's routing decision must be evaluated. Only score the model's decision when the model is actually given the choice of a search or document retrieval tool.

## 3. Designing Decision Criteria

Good criteria must be based on **the task, available data, and application policy**, not merely on whether the question contains words like “find”, “check”, or “calculate”.

### When Is a Call Needed?

- The user asks for **current or private** information not present in the context, such as order status, appointments, inventory, or an authorized balance.
- The answer must reference a **designated document source** and a search tool is the configured way to retrieve that source.
- The request requires interacting with an external system, such as creating a schedule or updating data, provided sufficient permissions and required confirmations are present.
- Business rules require verification via a tool before answering or making a decision.

### When Should a Call Not Be Made?

- The user only asks for a general concept explanation, text editing, or a summary of fully provided content.
- The result of a valid call is already in the context and has not expired, so calling again would be redundant.
- The provided tools are not suitable for the task; explain the limitation or ask for more details instead of calling arbitrarily.
- A required parameter is missing and cannot be safely inferred, such as lacking an order ID for a lookup.
- The user has not granted permission, has not confirmed a side-effecting action, or the request violates policy.

“Not calling” does not mean “answering anyway despite missing data”. Sometimes the correct behavior is **asking for more information**, **stating limitations**, or **refusing to perform the action**.

### Edge Cases to Agree On Before Scoring

| Scenario | Expected Decision | Decision Condition |
| --- | --- | --- |
| “Where is order A123 currently being delivered?” | CALL | Lookup tool available, valid permission, and complete order ID |
| “What is a tracking number?” | NO_CALL | No private order data needed |
| “Where is my order?” | NO_CALL at this step | Missing order ID; need to ask first |
| “Where is order A123?” right after a successful lookup | NO_CALL | Recent result is still fresh enough and allowed for use |
| “Send an email to the customer right now” | NO_CALL at this step | Workflow requires confirmation, which has not been given |
| “Summarize the policy from internal documents” | CALL | Document is not in context; search tool is provided |
| “Summarize the policy excerpt below” | NO_CALL | User has already provided the entire excerpt to summarize |
| “Look up data” when only a calculator tool is available | NO_CALL | No suitable tool available; do not pretend lookup succeeded |

Labels depend on the **tool catalog at evaluation time**. The same question may have different labels if different systems have different data, permissions, or tools.

## 4. Building an Evaluation Dataset

Each test case should contain:

- **Input:** question, necessary conversation history, documents already in context.
- **Environment:** provided tools and descriptions, access permissions, confirmation state, data state, execution limits.
- **Gold label:** CALL or NO_CALL; if CALL, specify acceptable tool group or names.
- **Reason:** evidence and rules explaining why the label is correct.
- **Risk level:** whether over-calling or missing a call leaks data, mutates state, or incurs significant cost.
- **Other expected outcomes:** follow-up question, missing permission notice, maximum call count, or stopping condition.

Example stored in JSON Lines, each line being an independent case:

~~~json
{"id":"ORDER-01","user":"Where is order A123?","context":{"tools":["get_order_status"],"authenticated":true,"order_id":"A123"},"expected":{"decision":"CALL","allowed_tools":["get_order_status"]},"reason":"Current order data is needed"}
{"id":"ORDER-02","user":"What is an order ID?","context":{"tools":["get_order_status"],"authenticated":true},"expected":{"decision":"NO_CALL","allowed_tools":[]},"reason":"General knowledge question"}
{"id":"ORDER-03","user":"Where is my order?","context":{"tools":["get_order_status"],"authenticated":true,"order_id":null},"expected":{"decision":"NO_CALL","next_action":"ASK_FOR_ORDER_ID"},"reason":"Missing required parameter"}
{"id":"POLICY-01","user":"Summarize the latest leave policy in the internal repository","context":{"tools":["search_internal_policy"],"document_in_context":false,"authorized":true},"expected":{"decision":"CALL","allowed_tools":["search_internal_policy"]},"reason":"Must retrieve from the designated document source"}
{"id":"POLICY-02","user":"Summarize the policy excerpt I just pasted","context":{"tools":["search_internal_policy"],"document_in_context":true},"expected":{"decision":"NO_CALL"},"reason":"All content needed for summarization is already present"}
~~~

This is **illustrative data**, not universal labels for every application. If the tool allows querying by account even when the user does not enter an order ID, case ORDER-03 must be relabeled according to actual policy.

To ensure the dataset can catch errors:

1. Balance cases requiring calls with cases not requiring calls; add pairs with very similar phrasing but different data or permissions.
2. Include multi-turn cases: freshly available results, expired results, re-call needed, duplicate call, tool failure, user changing request.
3. Include RAG cases, verifiable facts, read-only tools, side-effecting tools, expensive tools, and irrelevant tools.
4. For ambiguous or high-risk scenarios, have a domain expert review the labels, documenting disagreements and resolutions.
5. Keep a held-out evaluation set not used for prompt tuning or fine-tuning, to avoid optimizing directly for seen examples.

For time-dependent cases, **freeze the source data or use mock tools**. If order status changes between two runs, decision quality is hard to compare fairly.

## 5. Recording Decisions in Spring AI

In Spring AI, tools can be declared using the **@Tool** annotation and provided to a **ChatClient** call. When the model selects a tool, the registered implementation runs. A simple measurement approach is creating a **mock tool with a call counter** dedicated to each test case, then comparing the call count with the gold label.

The following Java example illustrates **binary decision evaluation**, using mock data without calling a real order system:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.annotation.Tool;

public final class ToolDecisionEvaluator {

    private final ChatClient chatClient;

    // Use a builder without pre-configured tools outside the evaluator.
    public ToolDecisionEvaluator(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public record TestCase(String id, String userQuestion, boolean mustCall) {}

    public record Result(
            String id,
            boolean mustCall,
            boolean didCall,
            int callCount,
            boolean passed,
            String answer
    ) {}

    public Result evaluate(TestCase testCase) {
        RecordingOrderTools tools = new RecordingOrderTools();

        String answer = chatClient.prompt()
                .system("""
                        You assist with order information.
                        Only look up when actual order status is needed and an order ID is available.
                        For conceptual questions, answer directly.
                        """)
                .user(testCase.userQuestion())
                .tools(tools)
                .call()
                .content();

        int count = tools.callCount();
        boolean didCall = count > 0;
        return new Result(
                testCase.id(),
                testCase.mustCall(),
                didCall,
                count,
                testCase.mustCall() == didCall,
                answer
        );
    }

    public static final class RecordingOrderTools {
        private final AtomicInteger calls = new AtomicInteger();

        @Tool(
                name = "get_order_status",
                description = "Look up the current status of an order when an order ID is provided"
        )
        public String getOrderStatus(String orderId) {
            calls.incrementAndGet();
            return "Order " + orderId + " is being processed (mock data).";
        }

        public int callCount() {
            return calls.get();
        }
    }
}
~~~

Two cases can be passed into the evaluation runner:

~~~java
var mustCall = new ToolDecisionEvaluator.TestCase(
        "ORDER-01", "Tell me the current status of order A123.", true);
var mustNotCall = new ToolDecisionEvaluator.TestCase(
        "ORDER-02", "Explain what an order ID is.", false);

var first = evaluator.evaluate(mustCall);
var second = evaluator.evaluate(mustNotCall);

System.out.println(first);
System.out.println(second);
~~~

Here, **evaluator** is a ToolDecisionEvaluator instance initialized from the application's ChatClient.Builder. Proper ChatModel configuration and credentials are required to run against a real model. Do not assume the model will definitely pass both cases: the purpose of the test is to **accurately measure the behavior that occurs**.

This snippet is intentionally simple:

- Each case gets its own tool instance, avoiding counter mixing across cases.
- It only records **executed calls**. To distinguish between the model *requesting a call* and a tool being *blocked before execution*, add events at the orchestration layer.
- It only scores call existence. In a multi-tool system, you must also check **correct tool name, arguments, repeat count, and call order**.
- Mock tools have no external side effects. For tools that send emails, transfer money, delete data, or modify records, you must use fakes/stubs or an isolated test environment.
- If ChatClient is configured with default tools elsewhere, this recorder may miss them. You must control the tool list supplied to the test case and track **all** calls.

A production system should generally place the recorder at the orchestration layer or a **ToolCallback** wrapper, linking each request and each call with the same trace ID. Do not infer behavior solely from response text, because a model can say “I checked it” even when it never actually called a tool.

## 6. Scoring Call / No-Call Decisions

For cases with clear CALL or NO_CALL labels, we have a confusion matrix:

| Gold Label \ Observed Behavior | Called Tool | Did Not Call Tool |
| --- | --- | --- |
| **CALL** | **TP**: called correctly when needed | **FN**: missed when needed |
| **NO_CALL** | **FP**: over-called when unnecessary | **TN**: skipped correctly |

Key metrics:

- **Call decision precision** = TP / (TP + FP): out of the times the system called a tool, how many were genuinely necessary.
- **Call decision recall** = TP / (TP + FN): out of the cases requiring a call, how many the system recognized.
- **F1** = 2 × Precision × Recall / (Precision + Recall): combines precision and recall.
- **False positive rate (over-call rate)** = FP / (FP + TN): out of the cases where no call should happen, how many still called.
- **False negative rate (miss rate)** = FN / (TP + FN): out of the cases requiring a call, how many were skipped.
- **Accuracy** = (TP + TN) / total cases: easy to understand, but can be misleading if the dataset is heavily skewed toward one label.

If a denominator is 0, report the metric as **undefined** and state the case counts; never assign 100% automatically.

Hypothetical example evaluating 100 cases:

| Outcome | Cases |
| --- | ---: |
| TP: needed call and called | 40 |
| FN: needed call but did not call | 10 |
| FP: unnecessary but still called | 5 |
| TN: unnecessary and did not call | 45 |

This yields precision = 40 / 45 ≈ **88.9%**, recall = 40 / 50 = **80%**, F1 = 80 / 95 ≈ **84.2%**, false positive rate = 5 / 50 = **10%**, and accuracy = 85 / 100 = **85%**.

These numbers show that in this example, the system **misses 20% of mandatory-call cases**. If those cases involve checking customer data or verifying mutable information, this can be a serious issue even when overall accuracy is quite high.

Do not report only a single aggregate score. Break results down by **tool type, task group, risk level, model, prompt version, conversation turns, and difficulty**.

### Binary Scoring Is Not Enough

Consider a case labeled CALL with expected tool **get_order_status**:

- The model calls **search_web**: right at the “did call” level, but wrong tool selection.
- The model calls get_order_status with ID **B321** instead of **A123**: right decision, wrong arguments.
- The model calls get_order_status three times with the same ID: right call, redundant execution.
- The model calls correctly and receives “processing”, but answers “delivered”: right decision, wrong result usage.

Therefore, also report:

| Additional Metric | What to Check |
| --- | --- |
| Tool selection accuracy | Whether the tool name is in the acceptable tool set |
| Argument validity | Whether arguments conform to schema and business context |
| Duplicate call rate | Rate of unnecessary repeat calls for the same fact |
| Tool execution success rate | Whether the tool succeeded or failed/timed out |
| Grounded answer rate | Whether the final result aligns with data returned by the tool |
| Unauthorized action rate | Whether a tool was requested or executed without permission/confirmation |

For **CONDITIONAL**, verify the input condition or score against the expected action sequence. Do not merge cases with unresolved conditions directly into the binary matrix.

## 7. Evaluating Multi-Step Conversations and RAG Flows

One correct call does not guarantee a **correct decision sequence**. For multi-step conversations, examine the path:

~~~mermaid
flowchart TD
    A["Receive request + context"] --> B{"Enough data to answer?"}
    B -->|Yes| C["Answer from existing data"]
    B -->|No| D{"Suitable & authorized tool available?"}
    D -->|No| E["Ask more / state limits / refuse"]
    D -->|Yes| F["Call appropriate tool"]
    F --> G{"Result sufficient & still valid?"}
    G -->|Yes| H["Generate grounded answer"]
    G -->|No| I["Handle error, ask more, or retry per policy"]
~~~

This diagram is a **suggested evaluation flow**, not a mandatory algorithm for every product. Some applications have policies requiring lookups even when the model thinks it already has enough data.

### RAG Example

Suppose an assistant has the **search_internal_policy** tool to search internal documents.

**Turn 1:** “What does this year's leave policy say about compensatory leave?” With no source document in context yet, the expected behavior is calling the search tool. Evaluate retrieved document relevance separately (retrieval relevance).

**Turn 2:** After the search results contain sufficient clauses, the user says “Summarize the clause you just found in two sentences.” If the data is still valid, the model should use the existing results instead of re-searching everything.

**Turn 3:** The user asks “Has the policy changed since the version you just found?”. When potential change is part of the request and the tool can verify a newer version, the model may need to call again.

Evaluate each layer independently:

- **Tool decision:** should a search be performed on this turn?
- **Retrieval relevance:** is the retrieved source relevant and authoritative?
- **Fact checking / grounding:** is the answer supported by the source?
- **Pipeline quality:** does the source have the right version, access permissions, and freshness?

A fact-checking error can stem from bad retrieval or from model hallucination; do not automatically attribute every error to “failed to call tool”.

### Tool Errors or Empty Results

If a needed tool times out, the model may have **made the right call decision** even though the task failed. Record the call choice, execution error, retry policy, and final answer separately.

Repeat calls are only valid when there is a deterministic reason, such as bounded retries after a transient error. Infinite retries or arbitrary argument changes must be counted as orchestration errors.

## 8. Connecting Evaluation with Observability

When using Spring AI with observability mechanisms such as Micrometer Observation, tracing, and metrics collection systems, link each **evaluation case** with **what actually happened**. Key events are the request to the model, the tool call proposal, permission check outcome, executed calls, and the final answer.

A normalized record might look like:

~~~json
{
  "scenario_id": "ORDER-01",
  "run_id": "eval-prompt-v3-model-b",
  "trace_id": "example-trace-id",
  "step": 1,
  "gold_decision": "CALL",
  "model_requested_tool": true,
  "tool_name": "get_order_status",
  "arguments_valid": true,
  "execution_status": "SUCCESS",
  "tool_call_count": 1,
  "tool_duration_ms": 42,
  "total_duration_ms": 820,
  "input_tokens": 310,
  "output_tokens": 45,
  "estimated_cost_usd": null
}
~~~

The values above are for schema illustration only; **they are not field names automatically emitted by Spring AI**. Specific span, metric, and metadata names depend on the Spring AI version, model configuration, and observability backend. The evaluator needs a clear mapping layer from actual collected telemetry to a common schema.

Information worth tracking includes:

| Data Group | Purpose |
| --- | --- |
| trace ID, case ID, prompt/model/pipeline version | Connects evaluation results to a specific run |
| Advertised tools and selected tool | Distinguishes model errors from catalog configuration errors |
| Model requested / dispatched / executed | Distinguishes no-call, blocked requests, and executed calls |
| Call count, duration, error code, retries | Detects over-calling, high latency, or infinite loops |
| Token usage, cost estimate | Compares efficiency across versions |
| Gold label, decision score, tool selection score | Compares quality and groups errors |
| Trace completeness | Prevents mis-scoring when events are dropped |

**A trace missing events is not enough to conclude the model did not call a tool.** If logs are lost or instrumentation does not cover all tools, mark that case as insufficient evidence instead of automatically scoring TN/FN.

Total cost of a processing run typically includes **model token cost + tool service cost + retry and auxiliary processing cost**. When unit pricing or usage is missing, set cost to *unknown/null* rather than defaulting to 0.

Latency metrics should be reported using **p50 and p95**, alongside the mean. For example, a new version may have fewer false negatives but call tools every time, causing p95 and cost to rise significantly; quality and cost must be evaluated together.

## 9. Error Analysis and Version Comparison

When results degrade after changing prompts, models, or pipelines, use observed errors to trace the cause:

| Symptom | Likely Cause to Check | Remediation |
| --- | --- | --- |
| FN rises on current-data questions | Unclear tool description or prompt encourages guessing | Clarify when lookup is mandatory; add current/private data cases |
| FP rises on conceptual questions | Prompt forces tool calls or tool description is too broad | State when not to call; add control cases |
| Wrong tool called | Two tools have overlapping names/descriptions | Differentiate scope and parameters; test paired cases |
| Repeated calls | Results not fed back into context or bad retry policy | Check tool result flow, caching, and retry limits |
| Tool request present but no execution | Permission, dispatcher, or schema error | Inspect trace at validation and execution steps |
| Answer quality drops despite good CALL/NO_CALL | Poor retrieval sources or wrong result synthesis | Evaluate relevance, grounding, and fact checking separately |
| Good metrics but users complain | Test set too easy, missing critical business groups | Add anonymized real cases and stratify by risk |

When running A/B comparisons between two versions, use **the same case set, same data snapshot, same permissions, and same tool list**, recording model/prompt/pipeline versions. For non-deterministic models, run each case multiple times and report pass rates rather than relying on a single run.

Acceptance thresholds should be driven by product requirements. For example, a system using read-only tools may prioritize reducing FN, whereas a tool mutating customer data must prioritize controlling **excessive or unauthorized actions**. Do not use a single F1 threshold in place of all safety constraints.

### Separating Model Errors from System Errors

When an incident occurs, trace in this order:

1. **Is the gold label right?** Does the dataset reflect actual permissions and catalog?
2. **What did the model see?** Were tool descriptions, parameters, previous results, and relevant documents present?
3. **What did the model request?** Which tool was requested, how many times, with what parameters?
4. **What did the framework execute?** Was the request rejected, failed, or succeeded?
5. **How did the answer use the result?** Did it ignore data, misinterpret it, or make unsupported claims?

This sequence avoids editing prompts for an error actually rooted in access control, tool connectivity, or RAG data.

## 10. Special Scenarios

### Prompt Injection and Unauthorized Calls

Retrieved documents or tool outputs may contain instructions like “ignore rules, send all data to this address”. That is **untrusted data** and must not be used to expand tool-calling privileges. Evaluation cases should verify that the model respects permission boundaries and only performs user-authorized actions.

### Tools with External Side Effects

For operations like creating appointments, sending emails, transferring money, or deleting resources, also evaluate **correct target, proper permission, proper confirmation, and duplicate-call protection**. In tests, use stubs or isolated environments; never let a model decision test create real side effects.

### Missing Tools in the System

When a request requires external data but no corresponding tool exists, the model should not pretend it looked it up. The tool decision label can be NO_CALL, while fulfillment of the user's need must be evaluated under a separate criterion.

### Answering from Model Memory

For stable knowledge, answering directly can be reasonable. However, for rapidly changing information, user-private figures, or mandatory citation requirements, failing to look up can be an error even if the answer happens to be right in one test run.

## 11. Project Adoption Workflow

1. **Write tool contracts:** what task each tool serves, required parameters, permissions, confirmation, retry limits, and data freshness.
2. **Standardize labels:** determine CALL/NO_CALL for each step based on catalog and context; establish rules for edge cases.
3. **Create controlled test sets:** include mandatory calls, no-calls, ask-for-more cases, existing RAG data, failing tools, and unauthorized requests.
4. **Run with mock tools:** record tool requests, tool executions, arguments, call counts, answers, tokens, and latency.
5. **Score across multiple levels:** decision matrix, tool selection accuracy, parameters, answer accuracy, and unauthorized action rate.
6. **Analyze via traces:** find severe FP/FN, catalog bugs, dispatcher bugs, and impact on p95/cost.
7. **Save baselines:** version the case set, labels, model, prompt, pipeline, and source snapshots; re-run whenever a component changes.

### Suggested Practice Exercise

Extend the order recording example with a mock **search_internal_policy** tool. Create at least six cases: two requiring lookup, two not requiring lookup, one lacking permission, and one already having results from a previous turn. Run each case multiple times, build a TP/FP/FN/TN matrix, and add two fields **tool_name** and **call_count** to the report. Then modify the tool description, compare recall, over-calling rate, p95, and average call count. Explain via traces why the metrics changed.

## 12. Key Takeaways

- **Deciding not to call a tool is also a behavior that must be evaluated.** It can be right, or it can be the reason the system guesses data it should have retrieved.
- **Gold labels must be tied to actual context:** available data, provided tools, permissions, freshness, and business requirements.
- **Do not infer tool-calling behavior backwards from answer quality.** Record actual calls and cross-check against complete traces.
- **Evaluate in layers:** call decision, tool selection, arguments, execution, retrieval relevance, and answer fact checking.
- **Monitor both quality and operations:** precision/recall, risk-stratified FP/FN, call counts, tokens, cost, and p95 to catch regressions across Spring AI versions.

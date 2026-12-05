# Multi-Turn Loops and Termination Conditions

A tool-calling request usually does not end immediately after the model proposes a tool. The application must execute the tool, place the result back into the proper conversation context, and call the model again so the model can process the result. The model may answer the user on the next turn or request another tool. This exchange sequence forms a **multi-turn tool-calling loop**.

In Spring AI, this flow connects chat model responses with `ToolCallback` execution and tool results. Understanding the loop helps you design applications that know when to continue, when to answer, when to ask the user, and when to stop to protect the system. This is also where the application enforces iteration limits, timeouts, permission checks, error handling, and safeguards against runaway tool-calling chains.

## Distinguishing conversation turns from tool execution cycles

The words “turn” and “cycle” are often used interchangeably, yet they describe different units:

- **Model turn:** a single invocation where the model receives context and generates a response. The response may be final text, or one or more tool call requests.
- **Tool execution:** a single invocation where the application calls a specific tool with validated arguments.
- **Tool-calling cycle:** a cycle consisting of a response containing tool call requests, the application executing the requested tools, and sending the results back to the model.

A single model response can request multiple tools. Therefore, one model turn can trigger multiple tool executions within the same cycle. After receiving those results, the model can produce the next model turn and open another cycle.

For example, the user asks: “Check order DH-2048 and tell me the shipping fee if I change to the new address.” The application may need to look up the order first, then use the order details and address to calculate the fee. The model can proceed in two cycles:

1. Call `lookupOrder` to fetch the order's status and required details.
2. After receiving the result, call `calculateDeliveryFee` to compute the fee for the new address.
3. Receive the fee calculation result and compose the final answer.

If the model requests both tools at once and the two operations are independent, the application can handle them in the same cycle. If the second tool needs the output of the first tool, the application must wait for the first result before proceeding. Deciding between sequential and parallel execution belongs to the application's orchestration policy and the capabilities of the execution mechanism in use.

## How does the loop work?

A general loop follows these steps:

1. **Prepare context.** The application constructs the prompt from the user's request and conversation history while supplying the list of tools permitted for this request.
2. **Call the model.** The model returns text content, tool call requests, or a combination of both depending on protocol and provider.
3. **Inspect the response.** The application checks whether tool calls are present. If no tool call is requested and the response is valid, the flow can finish with the model's answer.
4. **Check continuation conditions.** Before executing, the application checks loop budget, call count, timeout, cancellation status, confirmation policies, and business limits.
5. **Execute tools.** For each request, the application validates tool name, schema, and parameter values, verifies permissions, and invokes the corresponding execution logic.
6. **Attach results to history.** The application saves the assistant response containing tool calls and the matching result for each tool. Each result must link to the exact tool call it answers.
7. **Call the model again.** The application sends the updated history to the model. The model may give a final answer or request another tool; if it continues, the loop returns to the check step.

```mermaid
flowchart TD
    A[Receive request and conversation history] --> B[Call model with tool list]
    B --> C{Response has tool calls?}
    C -->|No| D[Validate and return final answer]
    C -->|Yes| E{Budget remaining and allowed to continue?}
    E -->|No| F[Controlled stop and return appropriate status]
    E -->|Yes| G[Check tool name, schema, and permissions]
    G --> H[Execute tool]
    H --> I[Append assistant tool calls and tool results to history]
    I --> B
```

The loop is not simply calling the model again with a new prompt containing just the result text. History must preserve the protocol structure: the assistant response that requested tools and the tool result messages. For protocols with tool call identifiers, each result must reference that exact identifier. Dropping this link can cause the provider to reject the history or the model to misinterpret which request a result belongs to.

## Conversation history must remain consistent

Across multiple cycles, history is critical orchestration state. The application must preserve message ordering and roles:

| History entry | Meaning | How to handle |
|---|---|---|
| System/developer instruction | Assistant rules and operating scope | Keep stable throughout the request per application policy |
| User message | Question or information supplied by the user | Keep content needed for the model to understand the goal |
| Assistant tool call | Model response requesting tool calls | Keep tool name, arguments, and protocol identifier |
| Tool result | Execution output produced by the application | Link to the exact tool call; include only necessary data |
| Assistant final response | Answer intended for the user | Treat as final only when termination conditions are met |

Do not store only the text shown to the user and discard tool call and tool result messages. On subsequent cycles, the model needs to know which operations it requested and what results the application returned. Likewise, never insert a tool result into history as if it were a user statement or a system instruction.

In long conversations, history can grow rapidly. The application should retain history needed for the task, summarize older portions in a controlled way, and respect the model's context limit. Compaction must never drop pending tool calls without results, call-to-result relationships, safety constraints, or data needed for the next decision.

## Loop termination conditions

A well-designed loop must have clear termination points. Termination conditions fall into two groups: normal completion and controlled stops.

### Normal completion

- **The model answers without requesting tools:** the most common case. The application validates the response and returns the content to the user.
- **A tool completes the request directly:** some configurations allow a tool result to be returned directly instead of calling the model again. Apply this only when explicitly designed and when the tool output alone satisfies the request.
- **The business workflow reaches completion:** the application receives confirmation from a business service and no further steps are permitted or required. The model can articulate the outcome if the flow still calls for a final reply.

### Controlled stops

- **Iteration limit reached:** the number of model round-trips or tool-calling cycles has hit the configured threshold.
- **Execution budget exhausted:** total tool calls, elapsed time, tokens, or cost exceeds the request's budget.
- **Cancelled or timed out:** the user cancels the request, the request times out, or a dependency fails to respond within the allowed window.
- **Cannot continue safely:** tool does not exist, arguments are invalid, permission is denied, user confirmation is required, or business state disallows the operation.
- **Non-progressing loop detected:** the model repeatedly requests the exact same tool with the same arguments without producing useful new results.
- **Unrecoverable error:** configuration, protocol, or dependency failures prevent the application from continuing reliably.

When stopping, the application must clearly distinguish business outcomes from orchestration status. For example, “iteration limit reached” does not mean an order was updated; “permission denied” does not mean the data does not exist. The answer to the user must accurately reflect what happened.

## Loop limits and preventing infinite calls

Never let the model decide the maximum number of iterations on its own. A misinterpretation or an insufficiently informative tool result can cause the model to keep requesting tools. The application should enforce multiple independent limits:

| Limit | Purpose | Policy example |
|---|---|---|
| Model turn count | Blocks overly long exchange chains | At most a configured number of turns per request |
| Total tool calls | Blocks a response with too many tools or consecutive loops | Cap total executions within one request |
| Overall timeout | Ensures a request does not hold resources indefinitely | A single deadline across the entire flow |
| Per-tool timeout | Isolates slow or hanging services | Each tool has an appropriate timeout |
| Token/cost budget | Controls cost across model invocations | Set thresholds by task type or user |
| Repetition limit | Detects non-progressing requests | Track tool name and argument fingerprint over a recent cycle window |

Overall limits should be tracked across the entire request, not reset after each tool call. If each cycle only has its own timeout without a shared deadline, a multi-cycle chain can still run far too long.

To detect loops, the application can compare normalized tool names and argument sets. If an identical request has repeatedly failed or returned unchanged results, the application can stop, ask the user for clarification, or switch to an error-handling branch. Do not blindly block every repeated call to the same tool: re-querying can be valid if data or parameters have changed.

Pseudocode example of an orchestration policy:

```java
while (budget.hasTime()
        && budget.hasModelTurns()
        && budget.hasToolCalls()) {

    ChatResponse response = callModel(conversation, availableTools);

    if (!containsToolCalls(response)) {
        return validateFinalResponse(response);
    }

    List<ToolResult> results = executeValidatedToolCalls(
            response, currentUser, budget);

    conversation.add(response.getResult().getOutput());
    conversation.addAll(toToolMessages(results));
}

return controlledStopResponse();
```

This pseudocode illustrates orchestration responsibilities, not code intended to compile verbatim against a specific Spring AI version. In real code, message types, reading tool calls, and building tool results depend on the API and model provider in use. What must remain constant is that every path checks the budget and produces a deterministic termination outcome.

## Spring AI's role in the loop

Spring AI provides abstractions to describe tools and connect tool call requests to Java execution logic. Several components directly participate in the loop:

- **`ChatClient`:** high-level API for building conversation calls, sending prompts, and providing tools for a request. The application can configure tools at default scope or per prompt as needed.
- **`ToolCallback`:** represents an executable tool in the system. It connects name, description, and input schema to the corresponding handler.
- **`ToolCallingManager`:** abstraction managing the processing of tool calls in model responses, including mapping requests to tools and producing execution results. Spring AI's default mechanisms support tool execution following these abstractions.
- **`ToolExecutionResult`:** represents the outcome of a tool execution step and the conversation data needed to continue processing. When deeply customizing, preserve the messages and tool call/result relationships provided by the result.
- **`ToolContext`:** passes application-supplied contextual data to a tool during execution. This is supporting processing data; the application remains responsible for authentication and authorization.

With standard `ChatClient` usage, Spring AI can handle most of the tool-calling and follow-up model exchange flow. When specialized policies are needed—such as multi-tier limits, confirmation controls, budget tracking, or integrating a custom orchestrator—the application must identify the right extension point and verify the behavior of the version in use. Never let two independent orchestration layers execute the same tool call simultaneously, as that can cause duplicate invocations or double-recorded results.

A practical principle is to draw clear boundaries:

1. **Spring AI handles protocol and tool wiring:** converting definitions, receiving tool calls, invoking callbacks, and preparing results under the framework's abstractions.
2. **The application decides policy:** which tools are exposed, who may invoke them, how many iterations are allowed, which actions need confirmation, which errors are retried, and when to stop.
3. **Business services decide operation validity:** checking data state, domain rules, and executing transactions.

## Handling multiple tool calls in a single response

A single model response may contain multiple tool calls. The application must decide how to process them based on their dependencies:

- **Independent:** concurrent execution can be considered if the tools are safe to run in parallel, resource limits allow it, and the framework or orchestrator supports that mode.
- **Dependent:** execute sequentially. For example, order details must be read before calculating an address-change fee.
- **Write-capable:** evaluate risk and require appropriate confirmation. Never assume that multiple tool calls appearing in one response means they have been approved by the user.
- **One tool fails:** apply policy per error category. The application may return a structured error for the model to explain or halt the entire chain if continuing could cause inconsistency.

When executing concurrently, the application must still match each result to the exact tool call, cap concurrency, and handle cases where one task succeeds while another fails. Never let asynchronous completion order alter the meaning of conversation history.

## Errors, retries, and stop states

Not every tool error should terminate the entire loop. Categorize errors before deciding:

| Scenario type | Appropriate action | Continue calling the model? |
|---|---|---|
| Malformed arguments or missing data | Return a structured validation error or ask the user to supply missing details | Possibly, if a valid fix exists and budget remains |
| Unauthorized | Deny the operation, record the decision, and do not disclose data | Usually stop the denied action; continue only if another safe path exists |
| Resource not found | Return a not-found result according to business conventions | Possibly, so the model can explain the result |
| Business state conflict | Stop the operation and require refreshing or reconfirming | Continue only after the updated state is verified |
| Transient error from downstream service | Retry with limits if the operation is safe and deadline remains | Possibly, after obtaining the retry outcome |
| Unknown error or protocol error | Stop safely, log, and return an appropriate message | Should not continue blindly |

Retries must have strict limits, backoff, and an overall deadline. For write operations, check idempotency before retrying: a timeout does not prove the service failed to execute the transaction. Without duplicate protection, a retry could create an order, payment, or support ticket twice.

Error results sent to the model should be concise and structured—for instance, a business error code, safe message, and suggested next step. Never place stack traces, authentication credentials, internal queries, or another user's data into model context.

## User confirmation and approval-gated operations

A tool-call sequence can transition from read operations to write operations. For example, the model checks available slots and then proposes booking an appointment. A user asking “what slots are available?” does not automatically authorize the application to book a specific slot.

The application should pause the loop at the confirmation point, clearly present the intended action along with key details, and wait for user confirmation through a trustworthy interaction. Upon confirmation, the application creates a continuation request linked to the original session or transaction, re-checks permissions and current state, and only then executes. Never use text generated by the model in the same loop as proof that the user confirmed.

If the user declines or the confirmation expires, the application ends that action branch and reports the proper status. If an operation already executed before the system realized confirmation was needed, that is a flow-design bug that must be handled at the business layer.

## Observing and testing the loop

To understand where a request stopped, record the following keyed by request correlation ID:

- number of model turns and tool-calling cycles;
- tool name, execution duration, and success/failure outcome;
- number of tool calls per response;
- termination reason: final answer, budget limit, timeout, cancellation, authorization denial, or error;
- token count/cost if the provider supplies usage metadata;
- correlation ID to business services for tracing related transactions.

Logs must follow data policies: do not log full prompts, sensitive arguments, access tokens, or results containing personal data unless necessary. You can log normalized argument fingerprints to detect repeated loops without storing sensitive payloads verbatim.

Key test cases include:

1. Model answers immediately without calling tools: loop ends after one model turn.
2. Single successful tool call: result is returned and model generates the final answer.
3. Multiple independent tool calls in one response: every result is paired with its matching call.
4. Second tool call depends on the first result: application executes in proper order.
5. Model keeps requesting tools across multiple cycles: counters and budgets are enforced throughout.
6. Model repeats the exact same request: non-progress detection stops the chain according to policy.
7. Tool times out, errors, or fails authorization: no unintended executions occur and returned messages leak no data.
8. User cancels or withholds confirmation: approval-gated action does not proceed.
9. Request hits iteration, tool-call, or deadline limits: application returns a controlled stop status.
10. History sent back to model: assistant tool calls and tool results maintain correct roles, ordering, and link IDs.

Test both orchestration logic with mock tools and integration with real providers/models. Mock tests accurately reproduce multi-cycle chains and rare failure cases; integration tests confirm tool call formats, finish reasons, and provider behavior match the deployed Spring AI version.

## Combined example: lookup then update

Suppose the user asks: “Check the status of order DH-2048 and if it has not shipped yet, cancel it for me.” A controlled flow could proceed as follows:

1. The model requests `lookupOrder`.
2. The application checks whether the user is allowed to view the order, then invokes the lookup service.
3. If the result shows the order has already shipped, the application returns the result to the model; the model explains that it cannot be cancelled in its current state. The loop ends.
4. If the order has not shipped yet but policy requires confirmation, the application pauses at the approval step and asks the user to confirm cancellation.
5. After the user confirms, the application re-checks state and permissions. If still eligible, the application invokes `cancelOrder` with an appropriate duplicate-execution guard key.
6. The cancellation result is sent back to the model to compose the final message. If the service reports a state conflict, the application halts the cancellation branch and reports that the state changed.

This example shows that the model can coordinate intent across multiple turns, yet the application retains control over each execution and termination condition. A final answer should only state that the order was cancelled once the business service confirms the transaction succeeded.

## Conclusion

Multi-turn loops are the mechanism that lets a model combine multiple tools and use earlier results to decide next steps. To keep loops reliable, the application must maintain consistent tool call/result history, bound time and execution counts, detect repetitive states, categorize errors, and pause at confirmation points. Spring AI provides abstractions to connect models with `ToolCallback` and manage execution; continuation and stop policies must still be designed to fit the application's business domain.

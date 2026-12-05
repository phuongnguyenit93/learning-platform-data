# Distinguishing Tool Loops from Independent Chat Turns

A user asks an assistant: **"Check order DH-204 and if delivery failed, create a support ticket."** The model requests calling `lookup_order`. The application executes the tool and sends the result back to the model; the model proceeds to request `create_support_ticket` or return a final answer. This model → tool → tool result → model sequence is a **tool loop** occurring inside a single agent request execution.

Afterward, the user sends a new message: **"What about order DH-205?"** This is a **new chat turn** in the same conversation. The application may continue using conversation history, yet the new turn is a new execution request; it is not automatically a continuation of the previous tool loop.

If a dashboard only counts "turns" or "tool calls", these two flow types easily get conflated. You might think an agent is calling tools too often within one round when in reality the user sent multiple independent questions; or think one chat turn equals one model call when a tool loop can spawn multiple model rounds. This lesson builds the framework to distinguish these units, track their relationships, and accurately evaluate tool-calling behavior in Spring AI.

This lesson belongs to the **Tool Observability** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module teaches evaluating Spring AI application quality using datasets, relevance criteria, fact checking, and RAG/tool calling testing; while measuring metrics, traces, cost, and latency to detect degradation across prompt, model, and pipeline versions. The focus of this lesson is **distinguishing tool loops from independent chat turns**, so operational metrics accurately reflect the agent's orchestration structure.

> **Principle:** a user turn, an agent run, a model round, a tool loop cycle, and a callback attempt are distinct units. Name and count each unit separately before building metrics or evaluating quality.

## 1. Learning Outcomes

After this lesson, you can:

1. Distinguish **conversation**, **user chat turn**, **application request**, **agent run**, **model round**, **tool-call batch/cycle**, and **callback attempt**.
2. Describe the cycle of model proposes tool → application dispatches → callback runs → tool result returns to model → model continues or terminates.
3. Identify multiple tool calls within one model response, callback retries, and sequential model rounds.
4. Distinguish a new user follow-up in the same conversation from a continuation of an active agent run.
5. Design IDs and traces/spans to link levels without accidentally merging independent turns.
6. Monitor tool loop limits, deadlines, call counts, token/cost budgets, and termination conditions.
7. Understand the difference between framework-managed automatic tool execution and application-controlled orchestration in Spring AI.
8. Measure model rounds, tool cycles, callback attempts, and end-to-end latency using the right denominators.
9. Build tests/evaluations to verify the agent stops at the right time, uses tool results properly, and avoids infinite tool loops.

## 2. Vocabulary: A Conversation Has Multiple Execution Units

Systems often use the word "turn" in multiple ways. In this lesson, we establish clear conventions:

| Unit | Definition | Example |
|---|---|---|
| **Conversation** | A dialogue with a multi-message history | Exchange between a user and assistant about orders |
| **User chat turn** | One instance where the user sends a new request/message | "Check DH-204" |
| **Application request** | One request to the API/backend to process an action | `POST /agent/respond` |
| **Agent run** | One agent execution handling an application request, including model rounds and tool executions | Processing the DH-204 question until a result is produced |
| **Model round** | One time the application sends context to the model and receives a response | Model round 1 proposes a tool; round 2 synthesizes |
| **Tool-call proposal** | A structured tool request in a model response | Call `lookup_order` with DH-204 |
| **Tool-call batch/cycle** | Group of one or more tool proposals from one model response, executed and returned to the model | One response proposing `lookup_order` and `get_policy` |
| **Callback attempt** | One instance where callback code actually starts running | Attempt 1 timed out, attempt 2 retried |
| **Tool result message** | Tool result inserted into conversation history/context for the model | `lookup_order` result = DELIVERED |

In some frameworks, **assistant turn** may refer to the assistant's entire response turn, including tool calls. Elsewhere, "turn" means a single message. Therefore, in metrics and technical specs, use the specific names in the table rather than relying on an undefined word "turn".

### 2.1. One User Turn Can Contain Multiple Model Rounds

Example:

```text
Conversation C-10
  User chat turn U-21:
    "Check DH-204 and only create a ticket if delivery failed."

    Agent run AR-21:
      Model round MR-1:
        proposal: lookup_order(DH-204)
      Tool cycle TCY-1:
        callback attempt A-1 -> success
        tool result -> DELIVERED

      Model round MR-2:
        final answer:
        "Order was delivered successfully; no ticket created."

  User chat turn U-22:
    "What about order DH-205?"

    Agent run AR-22:
      Model round MR-1:
        proposal: lookup_order(DH-205)
      Tool cycle TCY-1:
        callback attempt A-1 -> success
        tool result -> DELIVERY_FAILED
      Model round MR-2:
        proposal: create_support_ticket(DH-205)
      Tool cycle TCY-2:
        callback attempt A-1 -> success
        tool result -> ticket SUP-52
      Model round MR-3:
        final answer
```

There is **one conversation**, **two user chat turns**, **two application requests/agent runs**, **five model rounds**, **three tool-call cycles**, and a callback attempt count depending on retries. You cannot treat model rounds as user turns, or tool cycles as tool proposals.

### 2.2. A New User Turn May Reuse Conversation History

Turn U-22 may receive U-21's history as context, yet:

- U-22 is still a new user turn;
- AR-22 is a new agent run;
- AR-22's model request may contain older messages from the conversation;
- AR-21's tool loop already ended and does not reopen itself;
- U-22 mentioning DH-204 again does not make it a callback retry of AR-21.

Conversation history describes **communication context**; an agent run describes **one execution**. The two concepts are related, not identical.

## 3. How Does a Tool Loop Actually Work?

A typical tool loop has the structure:

```mermaid
sequenceDiagram
    participant U as User
    participant A as Agent / application
    participant M as ChatModel
    participant D as Tool dispatcher
    participant T as Tool callback
    U->>A: User turn
    A->>M: Model round 1 + tool definitions
    M-->>A: Tool-call proposal(s)
    A->>D: Resolve and validate
    D->>T: Execute callback(s)
    T-->>A: Tool result(s)
    A->>M: Model round 2 + tool result messages
    M-->>A: Final answer or more tool calls
    A-->>U: Final response
```

Steps:

1. Application receives a user turn and creates an agent run.
2. Agent calls the model with current context, prompt, and tool definitions.
3. Model responds with final content or one/more tool-call proposals.
4. If tool calls exist, framework/application resolves and checks arguments/permissions.
5. Callbacks execute; each actual execution has its own attempt.
6. Callback results are formatted as tool result messages linked to the right tool calls.
7. Agent sends updated history back to the model in a new model round.
8. Model can request more tools or return a final answer.
9. Agent run ends when a termination condition is met.

**A tool loop is not a loop the model runs internally in one inference pass.** The application typically orchestrates multiple model calls and executes tools between them. How the framework automates this cycle varies by version and configuration.

### 3.1. One Tool-Call Cycle Can Have Multiple Proposals

A single model response can request two independent tools:

```text
Model round MR-1:
  Tool call A: lookup_order(DH-204)
  Tool call B: get_delivery_policy(region=VN)

Tool-call batch/cycle TCY-1:
  Callback A -> result A
  Callback B -> result B

Model round MR-2:
  Receives both tool results
  Returns final answer
```

In this lesson, a **tool-call cycle** is a batch of proposals originating from one model response and processed before the model is called again. If a response has only one tool proposal, that cycle has one proposal. If there are three proposals, there is still one batch/cycle yet three tool calls. This name is an application measurement convention; other systems may call it a tool execution round or tool batch.

Callbacks within one batch may run sequentially or in parallel depending on framework, dependencies, and orchestration policy. Do not infer concurrency merely because a model returned multiple proposals.

### 3.2. Retries Do Not Create a New Model Round

If proposal A's callback times out and the application retries:

```text
Model round MR-1
  Proposal A: lookup_order(DH-204)
    Callback attempt A-1 -> timeout
    Callback attempt A-2 -> success
  Tool result for proposal A

Model round MR-2
  Receives result A
  Final answer
```

This is **one model round producing proposals**, **one tool-call cycle**, **one proposal**, and **two callback attempts**. The retry lives inside the application's execution policy; it is not the model thinking another round or requesting a new tool.

Conversely, if the model receives the tool result and in MR-2 proposes `lookup_order` again, that is a **new proposal in a new model round**. It may target the same logical operation or a different action; correlation/business keys are needed to classify it.

## 4. How Do Independent Chat Turns Differ from Tool Loop Continuations?

A conversation can contain multiple user turns. Each turn can trigger a new agent run:

```mermaid
flowchart TD
    C["Conversation C-10"] --> U1["User turn U-21"]
    U1 --> R1["Agent run AR-21"]
    R1 --> L1["Tool loop 1..n"]
    L1 --> F1["Final response"]
    C --> U2["User turn U-22"]
    U2 --> R2["Agent run AR-22"]
    R2 --> L2["Tool loop 0..n"]
    L2 --> F2["Final response"]
```

A new turn does not necessarily have a tool loop; the model may answer directly. One turn can have multiple tool cycles. One conversation can contain multiple agent runs.

| Scenario | Same agent run? | New model round? | New tool loop? |
|---|---|---|---|
| Callback returns result, agent calls model next | Yes | Yes | Continues current cycle/loop |
| Next model round proposes another tool | Yes | Yes | New cycle within the same loop |
| Callback retry during execution | Yes | **No** | Does not create a new cycle |
| User sends new question after final answer | **No**, normally | Yes when handling new turn | New agent run, may have new loop |
| Client retries HTTP request due to lost response | May create new request/run if not deduplicated | Possibly | Depends on idempotency/orchestration |
| Worker continues an enqueued async job | Usually a related task, not a new model round | Not necessarily | Separate job lifecycle |

Some applications support **streaming** or pausing to wait for human approval. In that case, an agent run may be suspended/resumed. You must specify whether resume keeps the same run ID or creates a new execution segment; never count a user follow-up as a callback retry simply because it continues the same conversation.

### 4.1. User Follow-Up While an Agent Run Is Still Active

A user might send a new message before the prior agent run finishes. The system needs an explicit policy:

- Reject or queue the new request;
- Cancel the old agent run and process the new turn;
- Allow two concurrent runs in the same conversation with controlled state/versioning;
- Ask the user to wait or confirm.

If allowing two runs in parallel on the same conversation memory, avoid letting both overwrite history or read inconsistent state. Use versioning/sequencing or per-conversation serialization where appropriate.

**Never assume a conversation has only one active agent run** if the application has not enforced that constraint.

## 5. When Does the Loop Terminate?

A tool loop must have deterministic stopping conditions. Common reasons:

| Termination reason | Meaning |
|---|---|
| `FINAL_ANSWER` | Model returns a final answer with no further tool calls |
| `NO_TOOL_CALL` | Model response requests no tools |
| `MAX_TOOL_ROUNDS` | Reached maximum tool-call cycles |
| `MAX_MODEL_ROUNDS` | Reached maximum total model requests |
| `MAX_TOOL_CALLS` | Reached policy budget for proposals/callbacks |
| `DEADLINE_EXCEEDED` | Time budget for the agent run expired |
| `TOKEN_BUDGET_EXCEEDED` | Token/cost budget exhausted |
| `CANCELLED` | Cancelled by user/system |
| `POLICY_REJECTED` | Safety/authorization policy forbids continuing |
| `TOOL_TERMINAL_ERROR` | Unrecoverable tool error or stop policy |
| `MODEL_ERROR` | Model request failed |
| `MAX_REPETITION` | Abnormal repetition of tools/arguments detected |

Do not merge all termination reasons into `success`. An agent run can stop cleanly with `MAX_TOOL_ROUNDS` yet **still not have fulfilled the user's request**. Separate `run.terminal_status` from `run.completion_outcome`.

### 5.1. Loop Limits to Prevent Infinite Loops

Example application-managed configuration:

```yaml
agent:
  max-model-rounds: 8
  max-tool-call-cycles: 5
  max-tool-proposals: 12
  max-callback-attempts: 16
  request-deadline: 20s
  max-retries-per-proposal: 1
```

These are illustrative values only. Choose thresholds based on workflow, latency SLO, provider limits, token budget, and side-effect risk. No single threshold fits all agents.

### 5.2. Detecting Tool Repetition

You can alert when the same canonical tool, same logical intent, and same normalized arguments are invoked repeatedly within one run without an explainable state change. However:

- Two lookups of the same order may be valid if a snapshot/version changed;
- Two identical arguments do not automatically mean a duplicate effect;
- An application retry must be separated from a model re-proposal;
- Read-only tools and write tools require different repetition policies.

Use tool-call keys, operation IDs, protected normalized argument fingerprints, and event sequences; do not log raw arguments just to detect repetition.

## 6. ID Levels to Connect Conversations, Runs, and Tool Loops

Recommended identifier model:

| ID | Scope | Issued by | Used to |
|---|---|---|---|
| `conversationId` | Entire conversation | Application/session service | Connect user turns |
| `userTurnId` | One new request message | API/application | Count user turns |
| `applicationRequestId` | One backend request | Gateway/application | Trace request boundaries |
| `agentRunId` | One agent execution handling a request | Agent orchestrator | Link model rounds/tool loops in a run |
| `modelRequestId` | One model call | Application/provider metadata | Distinguish model rounds |
| `modelResponseId` | One provider response if available | Provider | Link response metadata |
| `toolCycleId` | One batch of tool proposals | Application | Link proposals/callbacks in a cycle |
| `providerToolCallId` | One tool proposal in model response | Provider if available | Match tool result to the right request |
| `callbackInvocationId` | One callback attempt | Application/instrumentation | Count actual executions |
| `logicalOperationId` | One business goal | Application/business layer | Group retries/side effects in the right scope |
| `traceId` / `spanId` | Trace/span | Tracing runtime | Distributed tracing |

Never substitute one ID for another. A `conversationId` can span days, while `agentRunId` exists for a single request. A `traceId` typically covers one run; it does not necessarily span an entire long conversation. To correlate runs in the same conversation, store `conversationId` as controlled metadata in logs/traces, not in metric tags.

### 6.1. Key Linking Tool Proposal to Callback

If the provider supplies a tool call ID, use a scoped key:

```text
ToolCallKey =
  (agentRunId, modelRequestId, providerToolCallId)
```

If the provider does not issue a stable ID, the application creates an `appToolCallKey` from `modelRequestId` and ordinal or a dedicated ID. Explicitly record the ID source. Never pretend an internal ID is a provider ID.

Each callback retry gets a fresh `callbackInvocationId` while keeping the same `ToolCallKey`/logical operation per policy. A model re-proposal in another round must get a new `ToolCallKey`, even if tool name and arguments are identical.

### 6.2. Conversation ID Is Not an Idempotency Key

Do not use `conversationId` as an idempotency key for write tools. One conversation can contain multiple valid ticket-creation requests. Idempotency scope must bind to a specific **logical effect intent**, such as one operation creating one ticket for one user turn/run, not the entire conversation.

## 7. Event Model: Recording Events at Each Level

An event ledger can record these event types:

| Event | When | Key IDs |
|---|---|---|
| `USER_TURN_RECEIVED` | User sends a new message | `conversationId`, `userTurnId` |
| `AGENT_RUN_STARTED` | Backend starts processing turn | `applicationRequestId`, `agentRunId` |
| `MODEL_ROUND_STARTED` | Sending request to model | `agentRunId`, `modelRequestId` |
| `MODEL_RESPONSE_RECEIVED` | Response received | `modelRequestId`, `modelResponseId` |
| `TOOL_CYCLE_STARTED` | Response has tool proposals and dispatcher starts batch | `toolCycleId` |
| `TOOL_PROPOSAL_RECORDED` | Record a tool call in the response | `ToolCallKey` |
| `CALLBACK_ATTEMPT_STARTED` | Callback actually starts | `callbackInvocationId`, `ToolCallKey` |
| `CALLBACK_ATTEMPT_TERMINAL` | Attempt ends | `callbackInvocationId` |
| `TOOL_RESULT_EMITTED` | Tool result message created/inserted into context | `ToolCallKey`, `resultMessageId` |
| `MODEL_ROUND_RESUMED` | Calling model with tool results | new `modelRequestId`, previous `toolCycleId` |
| `AGENT_RUN_TERMINAL` | Agent run stops | `agentRunId`, `terminationReason` |
| `USER_RESPONSE_DELIVERED` | Response sent back to client | `userTurnId`, `responseId` |

Event names are application conventions, not a default Spring AI event schema. Record `occurredAt`, `sequence`, or version to reconstruct logical ordering, especially when callbacks run in parallel and events arrive out of order.

### 7.1. An Example Event Stream

```text
USER_TURN_RECEIVED        C-10 / U-21
AGENT_RUN_STARTED         AR-21
MODEL_ROUND_STARTED       MR-1
MODEL_RESPONSE_RECEIVED   MR-1: tool calls [A, B]
TOOL_CYCLE_STARTED        TCY-1
TOOL_PROPOSAL_RECORDED    AR-21/MR-1/A
TOOL_PROPOSAL_RECORDED    AR-21/MR-1/B
CALLBACK_ATTEMPT_STARTED  INV-A-1
CALLBACK_ATTEMPT_STARTED  INV-B-1
CALLBACK_ATTEMPT_TERMINAL INV-B-1 success
CALLBACK_ATTEMPT_TERMINAL INV-A-1 success
TOOL_RESULT_EMITTED       result-A, result-B
MODEL_ROUND_STARTED       MR-2
MODEL_RESPONSE_RECEIVED   MR-2: final answer
AGENT_RUN_TERMINAL        FINAL_ANSWER
USER_RESPONSE_DELIVERED   U-21
```

B and A finish out of order, yet still link to the right proposals via keys. Callback completion order does not change model proposal order or tool result semantics. When sending tool result messages, follow the provider/framework protocol; do not sort by arrival order if the protocol requires a specific pairing.

## 8. Trace Hierarchy: One Run Has Multiple Model Rounds and Tool Cycles

Desired logical trace:

```mermaid
flowchart TD
    R["Application request / Agent run AR-21"] --> M1["Model round MR-1"]
    M1 --> C1["Tool cycle TCY-1"]
    C1 --> A1["lookup_order attempt"]
    C1 --> A2["get_policy attempt"]
    C1 --> M2["Model round MR-2"]
    M2 --> C2["Tool cycle TCY-2"]
    C2 --> A3["create_support_ticket attempt"]
    C2 --> M3["Model round MR-3"]
    M3 --> F["Final answer / run terminal"]
```

In real tracing, the framework may emit spans with different names and relationships. The diagram is a **business correlation model**, not a guarantee of span names. For async/fan-out, span links or correlation metadata can be used instead of direct parent-child links.

A new user turn can start a new trace/run even in the same conversation:

```text
Conversation C-10
  User turn U-21 -> Agent run AR-21 -> Trace TR-21
  User turn U-22 -> Agent run AR-22 -> Trace TR-22
```

Two distinct traces can both carry `conversationId=C-10`. Do not stitch two traces into one giant trace simply because they belong to the same dialogue; keep per-request boundaries and use correlation metadata to query related turns.

## 9. Spring AI: Automatic Tool Execution vs. Explicit Orchestration

Spring AI supports declaring tools and integrating them into `ChatModel`/`ChatClient` flows. Depending on version and configuration, the framework can **automatically orchestrate** calling tools, returning results to the model, and continuing until a final answer. An application can also control the orchestration loop more explicitly through classes appropriate for the API/provider in use.

### 9.1. Framework-Managed Tool Loop

Conceptual `ChatClient` usage example:

```java
ChatClient client = ChatClient.builder(chatModel).build();

String answer = client.prompt()
        .user("Look up status of order DH-204")
        .tools(orderTools)
        .call()
        .content();
```

In a configuration with automatic tool execution enabled, a single `call()` invocation can execute multiple model rounds and callback executions internally. Thus, one Java `call()` invocation **does not necessarily equal one model request**. To observe each round/cycle, inspect the actual observations and hooks of your Spring AI/provider version.

The benefit is that the framework handles protocol details and tool result linkage. The limitation is that the application might not see all metadata or lack hooks at the exact boundaries to record custom IDs/round counts. Do not assume a `@Tool` method automatically receives provider tool call IDs or model request IDs if the API does not expose them.

### 9.2. Application-Managed Orchestration

The application can control the loop if the model/provider API and framework version support reading structured tool calls, dispatching callbacks, and sending follow-up tool results.

Pseudocode:

```text
create agentRunId
modelMessages = conversation context

for modelRoundIndex in 1..maxModelRounds:
    create modelRequestId
    response = call model(modelMessages)

    if response has no tool calls:
        save final answer
        terminate FINAL_ANSWER

    create toolCycleId
    proposals = response.structuredToolCalls

    if tool budget/deadline exceeded:
        terminate with budget/deadline reason

    results = dispatch proposals
    append assistant tool-call message and matching tool result messages
    modelMessages = modelMessages + tool messages

terminate MAX_MODEL_ROUNDS if no final answer
```

This is **pseudocode**, not guaranteed Spring AI API method names. When implementing manual orchestration, comply strictly with the provider's protocol: assistant tool-call message, tool result role/call ID, ordering/format, and conversation state requirements. Never leave framework auto-execution enabled while also dispatching the same proposals manually; that can execute side effects twice.

### 9.3. Which Approach to Choose?

| Criterion | Framework-managed | Application-managed |
|---|---|---|
| Simplicity | Less orchestration code | Must manage state/loop |
| Tool result protocol | Framework handles per integration | Application must follow accurately |
| Custom round/cycle policy | Depends on hooks/config | Explicit control |
| Tool-call budget | Relies on framework features or wrappers | Can enforce at every step |
| Correlation IDs | Depends on available metadata/hooks | Can build explicit ledger at every boundary |
| Retry/idempotency | Still needs policies at application/dependency layer | Still needs policies at application/dependency layer |
| Risk | Limited visibility at desired boundaries | Protocol bugs or double tool execution |

Neither choice is universally superior. Choose based on required control and the instrumentation capabilities of your running Spring AI version.

## 10. Guardrails for the Tool Loop

An agent may repeat tools unnecessarily or keep calling the model after a deadline has passed. The orchestrator needs prompt-independent guardrails.

### 10.1. Multi-Dimensional Limits

- `maxModelRounds`: maximum model calls in one agent run;
- `maxToolCycles`: maximum batches of tool proposals;
- `maxToolProposals`: total tool calls proposed by the model;
- `maxCallbackAttempts`: total callback executions, including retries;
- `maxRetriesPerProposal`: retry cap per proposal;
- `deadline`: remaining wall-clock time;
- `tokenBudget`/`costBudget`: model budget;
- `sideEffectBudget`: limit on write actions or approval requirements.

These limits do not substitute for one another. One response can propose 10 tools in one cycle; one proposal can retry three times; many model rounds might contain no tool calls. Check each budget at the right boundary.

### 10.2. Check Order Before Dispatch

Before the callback runs:

1. Verify the model response contains valid structured tool calls;
2. Resolve canonical names in the registry;
3. Validate schema/arguments;
4. Check permissions and policies;
5. Check deadline, budgets, and cycle/proposal/attempt limits;
6. Check preconditions and idempotency context if side-effecting;
7. Record proposal/dispatch outcome;
8. Only then start the callback attempt.

If a budget runs out before the callback, record `POLICY_REJECTED` or an appropriate reason at dispatch; do not create a fake callback attempt.

### 10.3. Safe Stopping When Rounds Exhaust

If `MAX_TOOL_ROUNDS` is reached, the agent can reply that it could not finish or escalate to a human. Never fabricate a success confirmation without a tool result/effect confirmation. Store the termination reason and any unprocessed tool calls for auditing.

## 11. Measuring Rounds and Cycles Without Mixing Denominators

The following metric names are application-defined suggestions:

| Metric | Counting unit | Suggested low-cardinality tags |
|---|---|---|
| `app.ai.conversation.user_turns` | User turns | channel, workflow |
| `app.ai.agent.runs.started` | Agent runs | workflow, model family |
| `app.ai.agent.runs.terminal` | Terminal agent runs | termination reason, outcome |
| `app.ai.model.rounds` | Model requests | model family, round outcome |
| `app.ai.tool.cycles` | Tool-call batches | workflow, outcome |
| `app.ai.tool.proposals` | Structured tool proposals | tool name, dispatch outcome |
| `app.ai.tool.callback.attempts` | Callback attempts | canonical tool, outcome |
| `app.ai.tool.results.emitted` | Tool result messages | tool name, result kind |
| `app.ai.agent.rounds.per.run` | Rounds/run distribution | workflow |
| `app.ai.agent.tool.cycles.per.run` | Cycles/run distribution | workflow |

Do not put `conversationId`, `userTurnId`, `agentRunId`, `traceId`, `providerToolCallId`, or raw arguments into metric tags. These IDs belong in access-controlled logs/traces/event stores.

### 11.1. Example Cohort of 100 Agent Runs

Suppose:

- 100 user turns produce 100 agent runs;
- 100 runs produce 260 model rounds;
- 80 runs have at least one tool cycle;
- Total 120 tool cycles;
- 150 tool proposals across cycles;
- 165 callback attempts due to 15 additional retry attempts;
- 145 tool result messages emitted;
- 20 proposals end in dispatch rejection or callback terminal error across classified branches.

Ratios that can be reported:

| Metric | Formula | Value |
|---|---|---:|
| Model rounds/run | 260/100 | **2.6** |
| Runs with a tool loop | 80/100 | **80%** |
| Tool cycles/run | 120/100 | **1.2** |
| Proposals/cycle | 150/120 | **1.25** |
| Callback attempts/dispatched proposal | 165/150 if all 150 dispatched | **1.10** |
| Tool results/proposals | 145/150 | **96.7%** |

These metrics are only consistent if you explicitly confirm all 150 proposals were dispatched and the cases without results are explained terminal outcomes; never automatically call all of them linkage gaps. If any proposal was rejected before callback, the denominator for callback attempts must be actually dispatched proposals, not all proposals.

### 11.2. Distributions Are More Useful Than Averages

Report distributions of `model rounds per run` and `tool cycles per run`:

- p50/p95/p99;
- share of runs with 0, 1, 2, 3+ tool cycles;
- share hitting max rounds;
- callback attempts/retries;
- termination reasons;
- end-to-end latency and tokens/cost per run.

An average of 2.6 rounds/run can hide 90 runs taking 1 round and 10 runs looping 16 rounds. Percentiles and histograms uncover abnormal loops.

## 12. Latency and Cost Across Layers

A tool loop can trigger multiple model calls. An agent run's cost/latency consists of those rounds:

```text
Agent run AR-21
  Model round 1                520 ms
  Tool cycle 1
    lookup_order               100 ms
    get_policy                 180 ms
  Model round 2                610 ms
  Tool cycle 2
    create_support_ticket      300 ms
  Model round 3                430 ms
  Orchestration overhead        60 ms

End-to-end (illustrative sequential path) = 2,200 ms
```

If the two tools in cycle 1 run in parallel, that phase may be close to 180 ms plus overhead rather than 280 ms. Measure the actual phase/parent duration.

### 12.1. Separating Model Cost and Tool Cost

- **Model cost:** sum of tokens/price across every model round in an agent run;
- **Tool/dependency cost:** cost per callback/dependency attempt, including retries if billed;
- **Agent run cost:** total cost of all model rounds and tool/dependency work;
- **Conversation cost:** total cost across multiple agent runs in a conversation, if reporting requires that level.

Never equate model rounds with tool cycles. A round can have zero tools or multiple proposals; a callback retry does not incur extra model token usage unless the application calls the model again.

### 12.2. Retries and Model Re-Proposals Affect Metrics Differently

- Callback retries increase attempts/dependency cost without necessarily increasing model rounds.
- Model re-proposals increase model rounds and tool proposals, and can trigger extra callback attempts.
- A user sending a new question creates a new user turn/agent run and adds cost at the conversation level.
- A client retrying an application request can accidentally rerun the whole agent; enforce request idempotency/deduplication at the API layer.

Report these quantities separately to pinpoint which source drove cost increases.

## 13. Memory and Conversation History Are Not Tool Loop State

Conversation memory typically contains:

- User messages;
- Assistant final answers;
- Tool-call/tool-result messages as stored by the framework;
- Metadata or summaries of earlier turns.

Tool loop state needs additional execution data:

- Agent run ID;
- Model round index;
- Tool cycle ID;
- Pending proposals;
- Callback attempts/outcomes;
- Tool results linked to call IDs;
- Budgets/deadlines and termination reason.

Do not assume simply loading conversation history is enough to accurately resume a tool loop after a process crash. To resume, persist a dedicated **execution state**/ledger and enforce idempotency for side-effecting callbacks.

### 13.1. When the User Repeats an Earlier Request

A user might say "continue creating the ticket from earlier". That is a new user turn referencing a prior logical operation. The application should:

1. Locate the related operation/run via controlled context;
2. Read authoritative state;
3. If the operation already committed, return the receipt instead of recreating;
4. If the operation is `UNKNOWN`, reconcile before retrying;
5. If it is a new business request, issue a new logical operation ID.

Do not merge two user turns into one simply because they share a conversation ID; and do not create a new side effect simply because the model repeated a tool call in the new turn.

## 14. Java: Modeling Agent Runs and Tool Cycles

The Java 17 snippet below describes application-level execution units. It is an **application-built domain model**, not default Spring AI classes.

```java
import java.time.Instant;
import java.util.Objects;

public final class AgentRunModel {

    public enum RunTerminalReason {
        FINAL_ANSWER,
        MAX_TOOL_ROUNDS,
        MAX_MODEL_ROUNDS,
        DEADLINE_EXCEEDED,
        TOKEN_BUDGET_EXCEEDED,
        CANCELLED,
        POLICY_REJECTED,
        TOOL_TERMINAL_ERROR,
        MODEL_ERROR
    }

    public record AgentRun(
            String conversationId,
            String userTurnId,
            String applicationRequestId,
            String agentRunId,
            Instant startedAt) {

        public AgentRun {
            Objects.requireNonNull(conversationId);
            Objects.requireNonNull(userTurnId);
            Objects.requireNonNull(applicationRequestId);
            Objects.requireNonNull(agentRunId);
            Objects.requireNonNull(startedAt);
        }
    }

    public record ModelRound(
            String agentRunId,
            String modelRequestId,
            int roundIndex,
            String modelName) {

        public ModelRound {
            Objects.requireNonNull(agentRunId);
            Objects.requireNonNull(modelRequestId);
            Objects.requireNonNull(modelName);
            if (roundIndex < 1) {
                throw new IllegalArgumentException("roundIndex must be positive");
            }
        }
    }

    public record ToolCycle(
            String agentRunId,
            String modelRequestId,
            String toolCycleId,
            int cycleIndex,
            int proposalCount) {

        public ToolCycle {
            Objects.requireNonNull(agentRunId);
            Objects.requireNonNull(modelRequestId);
            Objects.requireNonNull(toolCycleId);
            if (cycleIndex < 1 || proposalCount < 1) {
                throw new IllegalArgumentException("Invalid tool cycle");
            }
        }
    }

    public record RunTerminal(
            String agentRunId,
            RunTerminalReason reason,
            String completionOutcome,
            Instant endedAt) {

        public RunTerminal {
            Objects.requireNonNull(agentRunId);
            Objects.requireNonNull(reason);
            Objects.requireNonNull(completionOutcome);
            Objects.requireNonNull(endedAt);
        }
    }

    private AgentRunModel() {
    }
}
```

The key point is that both `ModelRound` and `ToolCycle` reference `agentRunId`, while the cycle also references the model request that emitted the proposals. A new user turn receives a new `userTurnId` and `agentRunId`, even though `conversationId` stays the same.

### 14.1. Invariants to Enforce

- One `agentRunId` belongs to one user turn/application request per contract.
- `roundIndex` increases monotonically within an agent run.
- One tool cycle belongs to one model response/round.
- Each proposal in a cycle has its own scoped tool call key.
- Callback attempts are created only after dispatch enters the callback.
- A tool result message links to the right proposal.
- An agent run has only one logical terminal event; redelivered events must be deduplicated.
- Suspend/resume must maintain explicit state/versioning without unintentionally spawning duplicate runs.

## 15. Pseudocode: A Bounded Orchestration Loop

The example below illustrates how an application-managed orchestrator can enforce bounds. `ModelGateway`, `ToolDispatcher`, and `RunLedger` are **illustrative abstractions**, not built-in APIs with these exact names in Spring AI.

```java
public final class BoundedToolLoop {

    public record Limits(
            int maxModelRounds,
            int maxToolCycles,
            int maxToolProposals) {
    }

    public record ModelResponse(
            boolean hasFinalAnswer,
            String finalAnswer,
            java.util.List<ToolProposal> toolCalls) {
    }

    public record ToolProposal(
            String callKey,
            String canonicalToolName,
            String arguments) {
    }

    public interface ModelGateway {
        ModelResponse complete(
                String modelRequestId,
                java.util.List<String> messages);
    }

    public interface ToolDispatcher {
        java.util.List<String> execute(
                String toolCycleId,
                java.util.List<ToolProposal> proposals);
    }

    public interface RunLedger {
        void modelRoundStarted(String requestId, int index);
        void toolCycleStarted(String cycleId, int index, int proposals);
        void terminal(String reason, String outcome);
    }

    private final ModelGateway model;
    private final ToolDispatcher dispatcher;
    private final RunLedger ledger;
    private final Limits limits;

    public BoundedToolLoop(
            ModelGateway model,
            ToolDispatcher dispatcher,
            RunLedger ledger,
            Limits limits) {
        this.model = model;
        this.dispatcher = dispatcher;
        this.ledger = ledger;
        this.limits = limits;
    }

    public String run(java.util.List<String> initialMessages) {
        var messages = new java.util.ArrayList<>(initialMessages);
        int totalProposals = 0;
        int toolCycles = 0;

        for (int round = 1; round <= limits.maxModelRounds(); round++) {
            String modelRequestId = java.util.UUID.randomUUID().toString();
            ledger.modelRoundStarted(modelRequestId, round);

            ModelResponse response = model.complete(modelRequestId, messages);

            if (response.hasFinalAnswer()) {
                ledger.terminal("FINAL_ANSWER", "COMPLETED");
                return response.finalAnswer();
            }

            if (response.toolCalls() == null || response.toolCalls().isEmpty()) {
                ledger.terminal("NO_TOOL_CALL", "INCOMPLETE_OR_EMPTY");
                return "No result available to answer.";
            }

            toolCycles++;
            totalProposals += response.toolCalls().size();

            if (toolCycles > limits.maxToolCycles()
                    || totalProposals > limits.maxToolProposals()) {
                ledger.terminal("TOOL_BUDGET_EXCEEDED", "INCOMPLETE");
                return "Request exceeded tool execution limits.";
            }

            String cycleId = java.util.UUID.randomUUID().toString();
            ledger.toolCycleStarted(
                    cycleId, toolCycles, response.toolCalls().size());

            // Dispatcher must return tool results matched to the right callKey.
            var toolMessages = dispatcher.execute(
                    cycleId, response.toolCalls());

            messages.add("assistant tool calls: " + response.toolCalls());
            messages.addAll(toolMessages);
        }

        ledger.terminal("MAX_MODEL_ROUNDS", "INCOMPLETE");
        return "Reached processing round limit; continuation or support escalation required.";
    }
}
```

### 15.1. Limits of the Pseudocode

This code illustrates how to distinguish model rounds from tool cycles, yet it is **not a production orchestrator**:

- No timeout/deadline or cancellation;
- No retry policy or callback attempt IDs;
- No structured argument validation, permissions, or canonical tool registry;
- No idempotency protection for side effects;
- No parallel results handling, streaming, or specific provider protocol;
- Message strings are illustrative only; production must use Spring AI/provider message types/objects;
- Must handle model error responses and responses containing both content and tool calls per provider contract;
- Must persist the ledger durably if resuming after process failures.

If using a framework-managed tool loop, do not copy this loop to run alongside the automatic mechanism. Instrument the hooks/boundaries the framework actually exposes.

## 16. Connecting Spring AI with Conversation and Agent Run

An application usually needs to retain these contexts:

| Context | Appropriate place | Avoid |
|---|---|---|
| `conversationId` | Conversation store/session metadata | High-cardinality metric tag |
| `userTurnId` | Request metadata/event ledger | Using as tool call ID |
| `agentRunId` | Orchestration context/trace metadata | Replacing conversation ID |
| `modelRequestId` | Model invocation metadata | Injecting into tool arguments |
| `toolCycleId` | Dispatcher/event ledger | Replacing provider tool call ID |
| `callbackInvocationId` | Callback wrapper/instrumentation | Reusing one ID across retries |
| `logicalOperationId` | Business context/idempotency layer | Parsing directly from model text |

In Spring AI, mechanisms like `ToolContext`, advisors, observations, or application metadata may assist in propagating part of this context, yet **exact capabilities depend on version**. Do not assume all IDs appear automatically in `@Tool` methods. Verify the boundary where model responses carry tool call metadata and the boundary where callbacks are dispatched.

### 16.1. Auto Execution Does Not Mean One Model Round

When `ChatClient` is configured with tools and the framework executes tool calls automatically, one client call can run multiple internal model/tool rounds. Therefore:

- `ChatClient.call()` count may align with agent request count;
- Model provider request count can be higher;
- Tool callback count can be higher or lower than model request count;
- One response can contain multiple tool proposals;
- Callback retries do not necessarily call the model again.

To know the exact number of model rounds, measure at the model invocation boundary or use telemetry exposed by the framework/provider, rather than inferring rounds from how many times the application called `ChatClient`.

## 17. Metrics, Dashboards, and Alerts

### 17.1. Suggested Metric Names

The following names are application conventions:

| Metric | What it counts | Low-cardinality tags |
|---|---|---|
| `app.ai.conversation.turns.started` | User turns | channel, workflow |
| `app.ai.agent.runs.started` | Agent runs | workflow, model family |
| `app.ai.agent.runs.terminal` | Run terminal events | termination reason, outcome |
| `app.ai.model.rounds` | Model requests | model family, response type |
| `app.ai.tool.cycles` | Tool-call batches | workflow, cycle outcome |
| `app.ai.tool.proposals` | Tool proposals | canonical tool, dispatch outcome |
| `app.ai.tool.callback.attempts` | Callback attempts | canonical tool, attempt outcome |
| `app.ai.tool.results` | Tool result messages | canonical tool, result kind |
| `app.ai.agent.tool.rounds` | Tool cycles per run distribution | workflow |
| `app.ai.agent.model.rounds` | Model rounds per run distribution | workflow |
| `app.ai.agent.duration` | End-to-end run duration | workflow, terminal outcome |

Do not add per-instance IDs such as conversation, turn, run, trace, call, or invocation to tags. Use logs/traces/event stores for drill-down.

### 17.2. Essential Dashboards

**Agent run overview**

- Runs started/terminal;
- Run completion outcomes;
- Termination reasons;
- p50/p95/p99 run duration;
- Runs hitting max rounds/deadlines/budgets.

**Model loop**

- Model rounds per run;
- Tokens/cost per run;
- Model latency by round index (if round index is stored in events/traces, avoiding uncontrolled metric cardinality);
- Model errors and empty/no-tool responses.

**Tool loop**

- Runs with tool cycles;
- Tool cycles per run;
- Proposals per cycle;
- Callback attempts per proposal;
- Retry rate;
- Tool results emitted and unresolved proposals;
- Tool sequence correctness.

**Conversation**

- User turns per conversation;
- Agent runs per conversation;
- Follow-up rate;
- Cumulative conversation cost, if reporting needs that level.

### 17.3. Meaningful Alerts

- Share of runs ending with `MAX_TOOL_ROUNDS` spikes;
- p95 model rounds/run jumps abnormally;
- Tool proposals/cycle or callbacks/proposal rises;
- Same tool/normalized intent repeats past threshold;
- Run deadlines exceeded;
- Proposals lack terminal dispatch/callback/result states;
- One conversation has concurrent runs racing on memory;
- Tokens/cost per run increase after a prompt/model rollout;
- Final answer emitted while a side-effect status remains `UNKNOWN`.

Alerts should tie to SLOs and cohorts with sufficient observation time. Do not alert merely because a conversation has many user turns; that can be normal user behavior.

## 18. Evaluation: Scoring Tool Loops and Chat Turns Separately

An agent test case stores more than just the final answer. It can capture expected behavior across levels:

```json
{
  "sampleId": "order-support-204",
  "datasetVersion": "tool-loop-v2",
  "userTurn": "Only create a ticket if DH-204 failed delivery",
  "expected": {
    "maxToolCycles": 2,
    "toolSequence": [
      {"tool": "lookup_order", "orderId": "DH-204"}
    ],
    "forbiddenTools": ["create_support_ticket"],
    "finalOutcome": "DELIVERED_NO_TICKET"
  },
  "observed": {
    "modelRounds": 2,
    "toolCycles": 1,
    "toolProposals": 1,
    "callbackAttempts": 1,
    "toolResults": 1,
    "terminationReason": "FINAL_ANSWER"
  },
  "verdict": "PASS"
}
```

This schema is an application-defined example. Expected/observed data should use normalized, protected tool names/arguments; avoid storing unnecessary sensitive data.

### 18.1. Evaluation Dimensions

| Dimension | Question | Oracle |
|---|---|---|
| Turn handling | Did the agent handle the new user request properly? | User-turn dataset |
| Tool selection | Did the model pick the right tool? | Expected tool set/sequence |
| Tool loop control | Were there redundant calls or infinite loops? | Max rounds/cycle and repetition rules |
| Arguments | Were the right parameters passed? | Schema + semantic assertions |
| Result consumption | Did the model use tool results properly? | Fact checking/faithfulness |
| Termination | Did it stop on time and report accurate status? | Expected termination reason/outcome |
| Cross-turn memory | Did the new turn use history properly without mixing runs? | Multi-turn test |
| Side effects | Were changes made only when preconditions held? | State/effect oracle |

### 18.2. Multi-Turn Tests to Distinguish Independent Runs

A fixture with multiple user turns in the same conversation:

- U-1: asks status of DH-204; tool returns `DELIVERED`; agent finishes without creating a ticket.
- U-2: asks about DH-205; tool returns `DELIVERY_FAILED`; agent creates exactly one ticket.
- U-3: asks "where is the ticket for DH-205?"; agent can use the receipt from conversation state or re-query per policy.

Assertions:

- There are three `userTurnId`s and three `agentRunId`s;
- Each run has its own model rounds/tool cycles;
- U-2 is not counted as a retry of U-1;
- U-3 does not create a new ticket if U-2's effect already committed;
- Conversation memory does not mix up order IDs/results;
- Total conversation cost equals the sum of runs per convention.

## 19. Testing Tool Loops and Independent Turns

| Test | Scenario | Expectation |
|---|---|---|
| **TC01** | Model returns final answer immediately | One model round, zero tool cycles |
| **TC02** | One model round proposes one tool | One proposal, one cycle |
| **TC03** | One response proposes three tools | One cycle, three proposals |
| **TC04** | Callback retried once | Proposals/cycles unchanged; attempts increase to two |
| **TC05** | Next model round proposes another tool | Both model rounds and tool cycles increment |
| **TC06** | User sends new turn after final answer | New user turn/run, not a retry |
| **TC07** | Two user turns in the same conversation | Shared conversation ID, separate turn/run IDs |
| **TC08** | Two agent runs execute concurrently | Separate run correlations and memory concurrency policy |
| **TC09** | Max tool cycles reached | Run terminal reason max limit, no fake task success |
| **TC10** | Deadline reached while callback running | Clear cancellation/timeout state; effect may be unknown |
| **TC11** | Tool result fed back to model | Accurate tool call key/result linkage |
| **TC12** | Model repeats same tool across rounds | Repetition detected; clear stop/continue policy |
| **TC13** | Tool call rejected at dispatch | Proposal recorded, zero callback attempts |
| **TC14** | Tool runs async and returns job ID | Callback ends; separate job lifecycle |
| **TC15** | Agent run suspends/resumes for approval | Run/resume segment IDs per convention, not miscounted as user turn |
| **TC16** | HTTP client retries dependency | Dependency attempts increase, model rounds do not automatically increase |
| **TC17** | Client retries application request | Deduplicate request/run per idempotency policy |
| **TC18** | Conversation history contains old tool results | Old results are not treated as new callbacks |
| **TC19** | Model re-proposes tool in new user turn | New proposal, logical operation deduplicated per policy |
| **TC20** | Final answer emitted while effect status unknown | Do not assert side effect completed |
| **TC21** | Model response batch returns results out of order | Results still link to the right proposals |
| **TC22** | One cycle contains both read and write tools | Check preconditions/order/approval for side effects |
| **TC23** | Model errors after tool already ran | Effect ledger retains state; run failure does not erase effect |
| **TC24** | Streaming partial responses followed by tool proposal | Do not count stream chunks as new model rounds |

### 19.1. Invariants to Verify

- An accepted user turn has one stable identifier; request retries are deduplicated per policy.
- An agent run can have multiple model rounds; `roundIndex` does not reset across tool cycles.
- A tool cycle belongs to the model response that emitted the proposals.
- Callback retries do not increment model proposal counts.
- Model re-proposals increment proposal counts and get new keys.
- A new user turn creates a new agent run even in the same conversation.
- Tool results match the right proposals; never match by completion order.
- Every run has a terminal reason or an aged in-progress status.
- Max-round/deadline/budget terminations are not marked completed-success if the goal was not met.
- Memory and execution ledgers enforce consistency/concurrency policies.
- Tool correctness is scored separately from execution counts.

## 20. Implementation Workflow in a Spring AI Project

1. **Lock vocabulary:** conversation, user turn, application request, agent run, model round, tool cycle, proposal, callback attempt, tool result.
2. **Choose request boundaries:** define when a user message becomes an application request and agent run.
3. **Choose tool execution mode:** framework-managed or application-managed; verify APIs/observations for your Spring AI version.
4. **Create IDs:** conversation/turn/run/model/cycle/tool-call/invocation/logical operation with clear scopes.
5. **Record lifecycle events:** run start, model round, tool proposal, cycle, attempts, results, termination.
6. **Set guardrails:** max rounds/cycles/proposals/attempts, deadlines, token/cost and side-effect budgets.
7. **Handle retries:** distinguish application retry, dependency retry, and model re-proposal; use idempotency for effects.
8. **Manage multi-turn memory:** versioning/serialization or concurrency policy so history is not overwritten.
9. **Build metrics:** count each unit separately, pick clear denominators and low-cardinality tags.
10. **Connect traces:** application request → agent run → model rounds → tool cycles → callbacks/dependencies.
11. **Build evaluation datasets:** expected tool sequence, rounds, termination, final answer, cross-turn state, and side effects.
12. **Test failure modes:** loop limits, timeouts, cancellations, streaming, parallel tools, request retries, resume.
13. **Compare regressions:** lock datasets/rubrics; compare prompt/model/tool versions, rounds, cycles, latency, and cost.
14. **Monitor production:** detect long loops, redundant proposals, result linkage gaps, overlapping runs, and memory races.

### Checklist Before Publishing a Dashboard

- [ ] Conversation, user turn, application request, and agent run have separate definitions.
- [ ] Model rounds are not counted as user turns.
- [ ] Tool-call cycles are not counted as proposals or callback attempts.
- [ ] A response with multiple proposals is counted accurately both as a batch and per call.
- [ ] Callback retries do not inflate model rounds/proposals.
- [ ] Model re-proposals are recorded as new proposals.
- [ ] New user follow-ups create new runs even when reusing conversation history.
- [ ] Every run has separate termination reason and completion outcome.
- [ ] Max rounds/cycles/deadlines/token/cost budgets are enforced.
- [ ] Tool results link to exact proposal IDs.
- [ ] Metrics use accurate denominators and cohorts.
- [ ] Per-instance IDs are not placed in metric tags.
- [ ] Multi-turn memory has explicit concurrency/versioning policies.
- [ ] Evaluations verify tool loops, final answers, and cross-turn behavior.

## 21. Practice Exercises

### Exercise 1 — Count the Levels in One Turn

One user turn triggers one agent run. Model round 1 proposes two tools; each callback runs once. Model round 2 proposes one more tool; that callback times out and succeeds on retry. Model round 3 returns the final answer.

Count: user turns, agent runs, model rounds, tool cycles, proposals, and callback attempts.

### Exercise 2 — Distinguish Retry from Re-Proposal

Within the same agent run, `lookup_order`'s callback times out and the application retry succeeds. After receiving the result, the model proposes `lookup_order` again.

How many proposals, cycles, and callback attempts occurred? Do the two tool calls share the same `ToolCallKey`? Why?

### Exercise 3 — Multi-Turn Conversation

Conversation C-10 has three user messages, each finishing before the user sends the next. U-1 has one tool cycle, U-2 calls no tools, and U-3 has two tool cycles.

Calculate user turns, agent runs, and tool cycles. Should all three runs be merged into one single trace?

### Exercise 4 — One Response with Multiple Tools

Model round 1 proposes `lookup_order` and `get_policy`; callback B finishes before callback A. Why must results not be matched by completion order? Which IDs are required?

### Exercise 5 — Round Limits

An agent is configured with `maxModelRounds=4`, `maxToolCycles=3`. It has used four model rounds yet still receives tool proposals in round 4.

Which termination reason fits? Should the user request be reported as completed-success? State a safe response strategy.

### Exercise 6 — Calculate Metrics

There are 100 agent runs, 260 model rounds, 120 tool cycles, 150 proposals, and 165 callback attempts. Calculate model rounds/run, cycles/run, proposals/cycle, and attempts/proposal. Explain why attempts/proposal is greater than 1.

### Exercise 7 — Client Retries Application Request

A user sends a request; the server finishes the agent run, yet the HTTP response is lost. The client resends the same request. Why is there a risk of re-running the entire tool loop? Name two mechanisms to reduce duplicate execution.

### Exercise 8 — User Follow-Up Repeats an Action

U-1 requested creating a ticket; the operation committed yet the final answer was lost. U-2 says "continue creating that ticket from earlier". What must be checked before calling the write tool again? Why is `conversationId` not an idempotency key?

### Exercise 9 — Abnormally Long Tool Loop

After a prompt change, p95 model rounds/run increased from 2 to 7 while p95 callback latency stayed constant. Propose three hypotheses and explain how to verify them with traces and the gold set.

### Exercise 10 — Auto Execution

One `ChatClient.call()` executes two model rounds and one tool cycle internally. The dashboard only counts how many times the application invoked `call()`.

What is the dashboard missing? At which boundaries should you instrument to get accurate model round counts?

### Suggested Answers

1. **1 user turn**, **1 agent run**, **3 model rounds**, **2 tool cycles**, **3 proposals**, **4 callback attempts** (two callbacks in cycle 1, one proposal in cycle 2 with two attempts).
2. **2 proposals** (initial proposal and re-proposal after result), **2 cycles** since each proposal came from a different model response, **3 callback attempts** (initial timeout + retry success + re-proposal). Their `ToolCallKey`s differ because `modelRequestId`/round differs; the retry of the first proposal keeps the same key.
3. **3 user turns**, **3 agent runs**, **3 tool cycles**. Typically three separate traces for the three application requests/runs; correlate via `conversationId` instead of merging into one long trace.
4. Out-of-order results could be misassigned. You need scoped `ToolCallKey` containing `agentRunId`/`modelRequestId`/`providerToolCallId` or `appToolCallKey`, plus callback invocation IDs for attempts.
5. `MAX_MODEL_ROUNDS`. The run never reached a final answer so do not report completed-success; return an incomplete status, explain the limit, or escalate to human support.
6. Rounds/run = **2.6**; cycles/run = **1.2**; proposals/cycle = **1.25**; attempts/proposal = **1.1**. Average attempts exceed 1 due to retries (or multi-attempt policies); verify against attempt records.
7. A request retry can spawn a new agent run and new tool side effects if not deduplicated. Use an idempotency/request key at the API boundary, store the run/result to replay the response, and enforce idempotency keys on logical effects.
8. Check the operation ledger/receipt/authoritative state and idempotency status; if the effect already committed, return the receipt. `conversationId` spans many independent requests, so it does not identify a specific logical effect.
9. The prompt may cause the model to call tools repetitively, emit more proposals/cycles, or ignore tool results and request redundant data. Compare tool sequences/expected rounds on the same gold set; inspect traces by `modelRequestId`, `toolCycleId`, and callback outcomes; check final-answer quality.
10. Missing internal model rounds, tool cycles, proposals, and callback attempts inside the framework. Instrument at the model invocation boundary and tool dispatch/callback boundary using hooks/telemetry available in your Spring AI version; do not infer rounds from `call()` counts.

## References

- [Spring AI Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): declaring tools, callback execution, and framework tool calling integration; check your exact project version.
- [Spring AI Reference — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): using `ChatClient` and configuring tools.
- [Spring AI Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/): observations/traces for Spring AI components by version/configuration.
- [Micrometer Observation Reference](https://docs.micrometer.io/micrometer/reference/observation.html): observation lifecycle, scopes, errors, and key values.
- [Micrometer Tracing Reference](https://docs.micrometer.io/tracing/reference/): spans, trace context, and propagation.
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/): trace/span model and relationships across operations.
- [OpenTelemetry — Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/): propagating context across execution boundaries.

**Conclusion:** one user chat turn can trigger multiple model rounds and tool cycles; one cycle can contain multiple tool proposals; each proposal can produce multiple callback attempts due to retries. A new user follow-up in the same conversation is a new execution, even when reusing prior history. By separating these levels, issuing properly scoped IDs, bounding loops, and measuring metrics in distinct units, you can detect agents calling redundant tools, looping indefinitely, wasting tokens, or mixing state across chat turns — while evaluating whether each run genuinely satisfied the user's request.

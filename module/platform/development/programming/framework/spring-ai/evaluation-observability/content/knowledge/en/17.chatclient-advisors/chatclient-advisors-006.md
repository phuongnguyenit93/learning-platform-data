# Linking Conversation ID and Tool Set at Trace Scope

## 1. Why link conversation ID with the tool set?

A customer support assistant can handle multiple turns within the same conversation:

- Turn 1: the user asks about order status.
- Turn 2: the user asks about the return policy for that order.
- Turn 3: the user asks to create a support ticket.

Each turn can trigger one `ChatClient` invocation, one or more model operations, and several tool executions. Looking only at aggregate metrics makes it hard for operations teams to answer:

- Which traces belong to the same conversation?
- Which tool set was provided to each turn?
- Which tool definitions were sent to the model?
- Which tools actually ran, when, and with what call ID?
- Did a tool error affect the final answer of that turn?
- How did quality, latency, and cost change when switching tool sets or prompts?

Spring AI provides observation attributes to put **conversation ID** and **tool names** at trace scope. Combined with `ChatModel` and tool execution spans, operators can follow a single processing turn and compare multiple turns belonging to the same conversation.

This lesson belongs to the **ChatClient and Advisors** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module focuses on evaluating Spring AI applications using datasets, relevance, fact checking, RAG/tool calling tests, and tracking metrics, traces, cost, and latency across prompt, model, and pipeline versions.

After this lesson, you will be able to:

1. Distinguish conversation ID, trace ID, span ID, tool call ID, and evaluation run ID.
2. Correctly interpret **spring.ai.chat.client.conversation.id** and **spring.ai.chat.client.tool.names**.
3. Distinguish the tool set passed to `ChatClient`, tool definitions sent to the model, and tools actually executed.
4. Use Session Memory or `MemoryAdvisor` to supply a conversation ID on every request.
5. Correlate `ChatClient`, `ChatModel`, and tool observations without assuming every span is always linked seamlessly.
6. Prevent high-cardinality data or sensitive content from entering metrics and traces unintentionally.
7. Connect traces to datasets, prompt/model/tool-set versions, and quality evaluation verdicts.

> Observation and attribute names in this lesson follow Spring AI **2.1.0** documentation. Session Memory APIs, provider settings, tracing bridges, and tool-calling behavior should be verified against your project's actual release.

## 2. Distinguish ID types before designing traces

The following IDs have distinct scopes and cannot be substituted for one another:

| ID | Scope | Lifecycle | Used to answer |
|---|---|---|---|
| conversationId / sessionId | One logical conversation | Can span multiple `ChatClient` turns | Which turns belong to the same conversation? |
| traceId | One distributed trace | Usually tied to one execution or related chain of operations | Which spans belong to the same execution? |
| spanId | One specific operation in a trace | Starts and ends with the operation | Which step is being measured? |
| toolCallId | One tool call requested by the model | One specific tool invocation | Which tool result answers which call request? |
| runId | One application-defined pipeline/evaluation run | Per dataset run or experiment | Which evaluation results belong to which run? |
| caseId | One case in a dataset | Can appear across multiple runs | Which cases pass/fail across versions? |

One conversation can span multiple traces:

~~~text
conversationId = conv-7f31

  Trace T1: user turn 1
    ChatClient
    ChatModel
    Tool lookupOrder

  Trace T2: user turn 2
    ChatClient
    ChatModel
    Tool getReturnPolicy

  Trace T3: user turn 3
    ChatClient
    ChatModel
    Tool createSupportTicket
~~~

In this example:

- `conversationId` stays the same to group the three conversation turns.
- `traceId` differs so each execution can be investigated independently.
- Each operation has its own `spanId`.
- Each tool invocation can carry its own `toolCallId`.
- `runId` and `caseId` belong to the evaluation layer when the application runs a dataset.

**Never use conversation ID as trace ID.** Assigning a single trace ID to a long-running conversation causes traces to bloat, makes per-turn debugging difficult, and exceeds tracing backend lifecycle limits.

## 3. Cardinality rules in Spring AI

Spring AI builds on Micrometer Observation. Spring AI 2.1.0 documentation groups attributes into two categories:

- **Low-cardinality keys**: added to both metrics and traces.
- **High-cardinality keys**: added only to traces.

This is because metrics require finite label sets for stable aggregation. Giving every conversation ID its own metric label would grow time series counts alongside user and request volume.

### 3.1. ChatClient attributes

The **spring.ai.chat.client** observation is recorded when calling `ChatClient` **call()** or **stream()**.

| Attribute | Cardinality | Meaning |
|---|---|---|
| **gen_ai.operation.name** | Low | Always **framework** |
| **gen_ai.system** | Low | Always **spring_ai** |
| **spring.ai.chat.client.stream** | Low | **true** or **false** |
| **spring.ai.kind** | Low | **chat_client** |
| **spring.ai.chat.client.advisors** | High | Configured advisor list |
| **spring.ai.chat.client.conversation.id** | High | Conversation ID when using chat memory |
| **spring.ai.chat.client.tool.names** | High | Tool names passed to `ChatClient` |

Two attributes to remember for this lesson:

~~~text
spring.ai.chat.client.conversation.id
spring.ai.chat.client.tool.names
~~~

They let you see which conversation a `ChatClient` invocation belonged to and which tools were provided. By convention, they belong in **traces**, not metric labels.

### 3.2. ChatModel attributes

The **gen_ai.client.operation** observation is recorded when calling `ChatModel` **call()** or **stream()**.

An attribute related to the tool set is:

| Attribute | Cardinality | Meaning |
|---|---|---|
| **spring.ai.model.request.tool.names** | High | List of tool definitions supplied to the model in the request |

This attribute helps compare the tools passed into `ChatClient` with the definitions actually sent in a model request. The two lists can differ if advisors add tools dynamically, filters apply, or progressive tool disclosure is used.

### 3.3. Tool execution attributes

Spring AI records the **spring.ai.tool** observation when executing a tool in a chat model interaction.

| Attribute | Cardinality | Meaning |
|---|---|---|
| **gen_ai.operation.name** | Low | **execute_tool** |
| **gen_ai.system** | Low | **spring_ai** |
| **spring.ai.kind** | Low | **tool_call** |
| **spring.ai.tool.definition.name** | Low | Tool name |
| **spring.ai.tool.type** | Low | Tool type; defaults to **function** |
| **spring.ai.tool.definition.description** | High | Tool description |
| **spring.ai.tool.definition.schema** | High | Tool parameter schema |
| **spring.ai.tool.call.id** | High | Tool call ID provided by the model |
| **spring.ai.tool.call.arguments** | High, optional | Tool call arguments |
| **spring.ai.tool.call.result** | High, optional | Tool execution result |

**spring.ai.tool.definition.name** describes the **executed tool**. It differs from **spring.ai.chat.client.tool.names**, which describes the set of tools passed into `ChatClient`.

## 4. Three sets to distinguish when reading a trace

A tool-calling system has at least three perspectives:

1. **Tools passed to ChatClient**: the tools registered by the application for the invocation.
2. **Tool definitions sent to model**: the definitions the model actually receives in a model request.
3. **Tools executed**: the tools requested by the model and executed by the application.

Example:

~~~text
ChatClient span:
  spring.ai.chat.client.tool.names =
    [lookupOrder, getShipment, getReturnPolicy]

ChatModel span:
  spring.ai.model.request.tool.names =
    [lookupOrder, getShipment, getReturnPolicy]

Tool execution spans:
  spring.ai.tool.definition.name = lookupOrder
  spring.ai.tool.definition.name = getShipment
~~~

Interpretation:

- `ChatClient` was given three tools.
- The model request contained three tool definitions.
- The model requested execution of only two tools in this example.
- `getReturnPolicy` was in the available set but has no tool execution span.

**Seeing a tool name in `tool.names` does not prove that tool ran.** To confirm execution, inspect **spring.ai.tool** observations and tool callback results.

### 4.1. Tool sets can change between model rounds

A tool-calling loop can issue multiple model requests inside one `ChatClient` invocation. Advisors can add, remove, or discover tools between rounds. Thus, **spring.ai.model.request.tool.names** can reflect the definition set per model request, while **spring.ai.chat.client.tool.names** reflects the tools passed into the `ChatClient` invocation.

Never assume the two attributes are always identical when an application uses:

- Advisors adding tools dynamically.
- Tool Search or progressive tool disclosure.
- MCP providers and tool filters.
- Tool definitions filtered by permissions or context.
- A custom tool-calling loop.

When the two lists differ, inspect each model operation and any advisors mutating the request.

## 5. Attaching conversation ID via Session Memory in Spring AI 2.1

In Spring AI 2.1.0, Session Memory is the recommended replacement for the legacy **ChatMemory** and **MessageChatMemoryAdvisor** APIs, which were deprecated starting in 2.1.0 in favor of session advisors.

Session advisors comprise two components:

- **SessionTurnAdvisor**: runs once at `ChatClient` call scope, outside the tool-calling loop.
- **SessionMemoryAdvisor**: manages history on each model call, inside the tool-calling loop.

**SessionAdvisors.session(sessionId)** places the session ID into the request context. The key **SessionMemoryAdvisor.SESSION_ID_CONTEXT_KEY** has value **chat_memory_conversation_id**, matching **MemoryAdvisor.CONVERSATION_ID**. Spring AI reads this memory info to populate **spring.ai.chat.client.conversation.id** on the `ChatClient` observation.

### 5.1. Registering SessionAdvisors

Example configuration:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class AssistantConfiguration {

    @Bean
    ChatClient assistantChatClient(
            ChatClient.Builder builder,
            SessionService sessionService) {

        return builder
            .defaultAdvisors(
                SessionAdvisors.builder(sessionService).build()
            )
            .build();
    }
}
~~~

**SessionService** can be supplied by a matching session repository configuration. Spring AI provides an in-memory repository for tests/demos and a JDBC repository for persistent storage via the corresponding starter.

**SessionAdvisors** lives in artifact **spring-ai-session-advisor**; core session types and services belong to module **spring-ai-session**. If using Spring AI's JDBC session starter, verify that the starter/version pulls those modules into your dependency graph.

### 5.2. Passing the session ID on every call

~~~java
import org.springframework.ai.session.advisor.SessionAdvisors;

String answer = assistantChatClient.prompt()
    .user(question)
    .advisors(SessionAdvisors.session(conversationId))
    .call()
    .content();
~~~

Every call must supply a session ID. There is no default session ID. If omitted, the session advisor throws **IllegalStateException**; sharing one session across all users would mix different users' histories.

**The source of `conversationId` must be controlled by the application.** Normally, the backend resolves the current session after authenticating the user and verifying ownership and tenant scope. Never accept an arbitrary client-supplied ID to access a session without authorization checks.

### 5.3. Where does Conversation ID appear?

When a memory/session advisor is configured and the session ID is passed properly, the `ChatClient` observation can carry:

~~~text
spring.ai.chat.client.conversation.id = conv-7f31
~~~

Every `ChatClient` call in the same conversation can share the same conversation ID while having its own trace ID.

If the application does not use a chat memory/session advisor, never assume the conversation ID attribute will appear automatically. A `sessionId` field in prompt text or message metadata does not automatically replace the memory advisor's context key.

## 6. Compatibility with the legacy ChatMemory API

Some projects still use **MessageChatMemoryAdvisor**. With the legacy API, conversation ID must be passed via **MemoryAdvisor.CONVERSATION_ID** on every call:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;

ChatClient chatClient = builder
    .defaultAdvisors(
        MessageChatMemoryAdvisor.builder(chatMemory).build()
    )
    .build();

String answer = chatClient.prompt()
    .user(userText)
    .advisors(advisors -> advisors
        .param(MemoryAdvisor.CONVERSATION_ID, conversationId))
    .call()
    .content();
~~~

If the parameter is omitted, Spring AI throws **IllegalArgumentException**. There is no default conversation ID.

**Version note:** Spring AI 2.1.0 documentation marks **MessageChatMemoryAdvisor** and the **ChatMemory** API deprecated in favor of session memory. For new projects, prefer **SessionAdvisors**; for existing projects, keep the current API's ID mechanism and plan migration per release notes.

## 7. Passing the tool set to ChatClient

Tool names are taken from the tool definitions registered by the application. Tools can be passed at the `ChatClient` level or per invocation.

Example tool declaration:

~~~java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public class OrderTools {

    @Tool(description = "Look up order status by order ID")
    public String lookupOrder(
            @ToolParam(description = "Order ID") String orderId) {
        return "Order " + orderId + " is currently in transit.";
    }

    @Tool(description = "Look up return policy")
    public String getReturnPolicy(String productCategory) {
        return "Return policy for category " + productCategory;
    }
}
~~~

Passing tools per request:

~~~java
String answer = assistantChatClient.prompt()
    .user("Check order A123")
    .tools(orderTools)
    .advisors(SessionAdvisors.session(conversationId))
    .call()
    .content();
~~~

Or registering default tools when building `ChatClient`:

~~~java
ChatClient assistantChatClient = builder
    .defaultTools(orderTools)
    .defaultAdvisors(
        SessionAdvisors.builder(sessionService).build()
    )
    .build();
~~~

When tools are passed to `ChatClient`, the **spring.ai.chat.client** observation can record the name list in **spring.ai.chat.client.tool.names**.

Never stuff tool names into the prompt just to create a trace attribute. Tool definitions and tool observations have their own dedicated observability mechanism.

### 7.1. MCP tools and dynamic tool sets

Both local **@Tool** methods and remote MCP tools can be passed to `ChatClient` via **ToolCallback** or **ToolCallbackProvider**. If your app uses MCP, explicitly pass the provider to **.tools(...)** or **.defaultTools(...)** per your configuration.

Tool sets can vary per request because:

- Tool providers return different callback sets.
- MCP tool filters restrict tools by server or name.
- Advisors add tools based on context.
- Tool Search includes only discovered tools in the model request.
- Permissions or application policies determine which tools are exposed.

Traces let you inspect the name list at each boundary. However, a name list does not replace authorization checks or verifying the origin of a tool callback.

## 8. Reading a trace with conversation ID and tool names

The diagram below illustrates the **expected logical relationships** when instrumentation and context propagation produce a complete span tree:

~~~mermaid
flowchart TD
    HTTP["HTTP request / trace T1"]
    CHAT["ChatClient span<br/>conversation.id = conv-7f31<br/>tool.names = lookupOrder, getReturnPolicy"]
    MODEL1["ChatModel operation #1<br/>model.request.tool.names = lookupOrder, getReturnPolicy"]
    TOOL1["Tool span<br/>definition.name = lookupOrder<br/>tool.call.id = call-01"]
    MODEL2["ChatModel operation #2"]
    TOOL2["Tool span<br/>definition.name = getReturnPolicy<br/>tool.call.id = call-02"]
    FINAL["Final response"]

    HTTP --> CHAT
    CHAT --> MODEL1
    MODEL1 --> TOOL1
    TOOL1 --> MODEL2
    MODEL2 --> TOOL2
    TOOL2 --> FINAL
~~~

When opening a trace, read in order:

1. Open the `ChatClient` span and read **spring.ai.chat.client.conversation.id**.
2. Inspect **spring.ai.chat.client.tool.names** to see which tools were passed into the invocation.
3. Open each `ChatModel` operation and compare **spring.ai.model.request.tool.names**.
4. Open each **spring.ai.tool** span to see which tools actually ran.
5. Use **spring.ai.tool.call.id** to distinguish individual tool calls.
6. Cross-check tool results and the final response in an appropriately access-controlled logging/reporting system.

With multiple model rounds, multiple `ChatModel` spans and tool spans can appear within one `ChatClient` turn. Never assume one `ChatClient` invocation has only one model operation.

## 9. Important limitation: tool spans may not nest under the ChatClient span

Spring AI 2.1.0 documentation notes an implementation limitation: tool calling uses an imperative/blocking flow, while `ChatClient` combines imperative and reactive paths. This can produce **partial or interrupted Micrometer observations**; for instance, the `ChatClient` span and tool-calling spans may appear disconnected, and the initial span may remain in an incomplete state.

What this means:

- The span tree above is a logical model showing what data needs correlation.
- Not every provider/stack guarantees a trace viewer renders the exact parent-child tree shown.
- Absence of a tool span nested under the `ChatClient` span does not by itself prove the tool did not execute.
- An incomplete `ChatClient` span may reflect an observation limitation on the tool-calling path, not necessarily that the request is still running.
- Check trace ID, span status, tool observations, correlated logs, and the actual provider version's behavior.

Spring AI records tool observations and propagates tracing context when a **Tracer** is present, yet span linking still depends on execution paths and context propagation. If you need per-round tool auditing, also store an application-level **runId** or correlation ID and reconcile using controlled records.

## 10. Conversation ID does not automatically become ToolContext

A common design mistake is assuming that because the `ChatClient` span has `conversation.id`, every tool method automatically receives that ID.

These are two separate mechanisms:

| Mechanism | Purpose | Does the model receive the value? |
|---|---|---|
| Observation attribute | Operation tracing | Not prompt data |
| Session/memory context | Selecting conversation history | Does not automatically inject the ID as model content |
| **ToolContext** | Passing internal data to tools | No; `ToolContext` data is not sent to the model |
| Tool arguments | Parameters requested by the model | Yes; the model generates these arguments |

**ToolContext** passes internal data such as tenant ID, user ID, or request scope to tool methods. Example:

~~~java
String answer = chatClient.prompt()
    .user("Look up customer 42")
    .tools(customerTools)
    .toolContext(Map.of("tenantId", tenantId))
    .call()
    .content();
~~~

Tools can accept **ToolContext** to enforce data scoping. Values inside `ToolContext` go straight to tool execution without passing through the model.

### 10.1. Should session ID be passed to every tool?

With `SessionAdvisors`, **sessionIdInToolContext(true)** can inject the session ID into the `ToolContext` of every tool call. This option is off by default.

When enabled:

- Every tool in the invocation can see the session ID.
- MCP servers may receive the session ID as request metadata.
- Data scope shared with tools widens.

Enable it only when tools genuinely need the session ID and privacy policies permit it. Having conversation ID on traces does not mean every tool should receive it.

## 11. Tool arguments and results: enable export only with good reason

According to Spring AI 2.1.0 documentation, tool arguments and results are not exported as span attributes by default because they can contain sensitive information.

Property:

~~~yaml
spring:
  ai:
    tools:
      observations:
        include-content: false
~~~

**spring.ai.tools.observations.include-content** defaults to **false**. When enabled, tool call arguments and results can appear as high-cardinality span attributes.

Potentially sensitive data includes:

- Customer IDs, emails, phone numbers, or addresses.
- Tenant IDs, account IDs, and authorization details.
- Order, payment, or support ticket data.
- Database query results.
- Internal document contents returned by tools.
- Tokens, access keys, or configuration values accidentally passed in arguments.

Never enable full export of arguments/results just to debug one bug. Prefer redacted logs, restricted access, short retention, and proper auditing.

### 11.1. Prompts and completions are also not logged by default

`ChatClient` exposes these properties:

| Property | Default | Meaning |
|---|---|---|
| **spring.ai.chat.client.observations.log-prompt** | **false** | Whether to log `ChatClient` prompts |
| **spring.ai.chat.client.observations.log-completion** | **false** | Whether to log `ChatClient` completions |

Prompt and completion contents are often large and may hold private data. If enabled for debugging, define what data may be logged, where redaction occurs, who has read access, and how long it is retained.

## 12. High cardinality does not belong in metric dimensions

Suppose a system has 100,000 conversations and 20 turns per conversation. Attaching **conversation.id** to a metric label creates massive time series counts from this single dimension alone.

Avoid creating metrics like:

~~~text
chat_requests_total{conversation_id="conv-7f31"}
tool_calls_total{conversation_id="conv-7f31", tool="lookupOrder"}
~~~

Instead:

- Use **conversation.id** in traces to locate a conversation.
- Use **spring.ai.tool.definition.name** to aggregate tool executions by tool name if the catalog is finite.
- Use low-cardinality metrics for total calls, latency, and error rates.
- Store conversation/run/case identifiers in traces or an access-controlled evaluation store.
- Use a finite `toolSetVersion` if you need to compare configurations in metrics.

A single tool name may have a small value set, yet combinations of multiple tools per request can yield huge variation. That is why **spring.ai.chat.client.tool.names** is classified as high-cardinality.

### 12.1. Example storage selection table

| Data | Trace | Metrics | Evaluation store |
|---|---|---|---|
| Conversation ID | Yes, high-cardinality | No | Yes if needed |
| Trace ID / span ID | Per tracing system | Not as a label | Store for correlation |
| Tool names list | Yes, high-cardinality | Do not use list as label | Yes per run/version |
| Single stable tool name | Yes | Can be low-cardinality | Yes |
| Tool call ID | Yes, high-cardinality | No | Yes if needed for audit |
| Tool arguments/results | Off by default | No | Store only under policy |
| Prompt version | Can add custom attribute | Only if version set is finite | Yes |
| Dataset case ID | Trace when investigating | Not as a label | Yes |

## 13. Linking conversation ID with an evaluation run

When running an evaluation dataset, a single case may be executed multiple times across different prompts, models, or tool sets.

Store linking keys at the orchestration/reporting layer:

~~~json
{
  "runId": "run-2026-11-27-006",
  "caseId": "order-status-012",
  "conversationId": "conv-7f31",
  "traceId": "trace-91ab",
  "promptVersion": "prompt-v12",
  "modelVersion": "model-a",
  "toolSetVersion": "tools-v4",
  "judgeModel": "judge-b",
  "rubricVersion": "fact-v3",
  "executedTools": [
    {
      "name": "lookupOrder",
      "toolCallId": "call-01"
    }
  ],
  "quality": {
    "criterion": "factual-support",
    "status": "EVALUATED_PASS"
  }
}
~~~

This is an application-designed schema, not JSON emitted automatically by Spring AI.

How keys correlate:

- **conversationId**: groups multiple turns within one conversation.
- **traceId**: opens the exact distributed trace of the execution turn.
- **runId**: identifies the evaluation or experiment run.
- **caseId**: identifies the dataset case.
- **toolCallId**: identifies a specific tool request from the model.
- **toolSetVersion**: indicates which version of tool definitions was configured.

Do not put all these keys into metrics. Keep granular details in traces/reports and use metrics for aggregate statistics.

### 13.1. Comparing tool sets across versions

Example across two versions:

| Version | Provided tools | Executed tools | Factuality pass rate |
|---|---|---|---:|
| **tools-v3** | lookupOrder, getShipment | lookupOrder | 91% |
| **tools-v4** | lookupOrder, getShipment, getReturnPolicy | lookupOrder, getReturnPolicy | 95% |

Illustrative numbers. To explain why pass rate improved, open the corresponding traces, confirm which tool definitions the model actually received, and see which tool outputs served as evidence.

Comparing only registered tool lists tells you nothing about whether the model called them. Comparing only tool execution spans overlooks tools that were supplied but never chosen.

## 14. When custom trace attributes are needed

Built-in Spring AI attributes cover conversation ID, advisors, and tool names. Applications may also need metadata such as:

- `runId`
- `caseId`
- `promptVersion`
- `retrieverVersion`
- `toolSetVersion`
- `judgeVersion`

Never assume message metadata or an arbitrary Java variable automatically appears on spans. When custom attributes are required, use an appropriate observability extension point such as **ChatClientObservationConvention** or orchestration-layer instrumentation, then verify the actual attributes in your tracing backend.

Design rules:

1. Attributes with finite value sets useful for statistics can be considered for metrics.
2. Unique per-run or per-case IDs belong strictly in traces or the evaluation store.
3. Never add raw prompts, tool arguments, or user identities to custom attributes.
4. Use clear names/versions so model version is never confused with tool-set version.
5. Keep conventions consistent across test, staging, and production environments.

## 15. Configuring tracing and verifying observability

Spring AI relies on Spring Boot Actuator and Micrometer. To inspect metrics and traces, the application needs the registry, tracing bridge, and exporter matching your backend.

Example configuring metrics endpoints while keeping sensitive content off:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus

spring:
  ai:
    chat:
      client:
        observations:
          log-prompt: false
          log-completion: false
    tools:
      observations:
        include-content: false
~~~

This YAML snippet does not by itself install a tracing exporter or enable distributed tracing. Add the Micrometer Tracing dependencies and configuration matching your Spring Boot version and backend.

In Spring Boot, prefer the auto-configured **ChatClient.Builder**. Creating `ChatClient` via **ChatClient.create(chatModel)** or **ChatClient.builder(chatModel)** without reconfiguring observability can bypass Boot's customizers and observability wiring. With multiple `ChatModel` beans, use **ChatClientBuilderConfigurer** and the corresponding conventions to preserve configuration.

## 16. Workflow for investigating a specific tool call

Suppose a user reports: "I asked about order A123, but the system returned information for a different order".

Follow this sequence:

1. Locate the `ChatClient` trace using the stored conversation ID or trace ID.
2. Check **spring.ai.chat.client.tool.names** to see which tools were supplied.
3. Open each `ChatModel` operation and inspect **spring.ai.model.request.tool.names**.
4. Find tool execution spans and read **spring.ai.tool.definition.name**.
5. Use **spring.ai.tool.call.id** to isolate the specific tool call under investigation.
6. If arguments/results are not exported, check redacted audit logs or execution records.
7. Confirm the tool received the right arguments and tenant/user context and returned valid data.
8. Compare the final answer against the tool result and expected dataset answer.
9. Record findings in the evaluation report alongside `runId`, `caseId`, and versions.

If the `ChatClient` span and tool spans are disconnected due to imperative tool-calling observation limits, cross-reference trace ID, tool call ID, application correlation ID, and controlled logs. Never conclude a tool did not run merely because the trace viewer does not render it beneath the `ChatClient` span.

## 17. Testing conversation ID and tool sets

An integration test suite should verify both configured metadata and actual runtime behavior.

| Scenario | What to verify |
|---|---|
| Two turns using the same session ID | Same `spring.ai.chat.client.conversation.id`, two separately traced invocations |
| Two different session IDs | Conversation histories never mix |
| Missing session ID | Session advisor rejects request per contract |
| ChatClient receives two tools | `spring.ai.chat.client.tool.names` reflects the passed tools |
| Model receives tool definitions | `spring.ai.model.request.tool.names` reflects request definitions |
| Model calls only one tool | Only that tool execution appears; do not infer all tools ran |
| One tool called multiple times | Distinct `tool.call.id` values differentiate each call |
| Tool content export disabled | Arguments/results do not appear in span attributes |
| Tool execution error | Tool observation/log reflects error per instrumentation |
| Using MCP tools | Tool names, provider/filters, and tool execution match |

### 17.1. Testing two turns in the same conversation

Test scenario:

~~~text
Call 1:
  conversationId = conv-test-01
  traceId = trace-A
  tool.names = [lookupOrder]

Call 2:
  conversationId = conv-test-01
  traceId = trace-B
  tool.names = [lookupOrder, getReturnPolicy]

Expected:
  conversation.id is identical
  trace.id is different
  tool.names reflects each invocation's set
~~~

This test verifies conversation grouping and per-call trace separation. It does not require both turns to share the same tool set.

### 17.2. Testing conversation isolation

Create two distinct session IDs and call `ChatClient` interleaved:

~~~text
User A -> session-A -> trace-1
User B -> session-B -> trace-2
User A -> session-A -> trace-3
~~~

Verify:

- Trace 1 and Trace 3 share the same conversation ID.
- Trace 2 carries a different conversation ID.
- User A's memory contains no private messages from User B.
- Session/service-layer authorization verifies ownership before reading history.

This data-protection test matters even more than simply asserting span attributes.

## 18. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using conversation ID as trace ID | Merges many turns into one giant trace | One conversation ID, multiple trace IDs |
| Omitting ID when calling memory advisor | Missing conversation context or runtime exception | Pass session/conversation ID on every call |
| Sharing one default session across all users | Mixes histories across users | Distinct session IDs; enforce owner/tenant checks |
| Putting conversation ID in metric labels | Cardinality grows with conversation count | Use only in traces and evaluation stores |
| Treating `tool.names` as executed tools | Confuses available tools with executed tools | Inspect `spring.ai.tool` spans |
| Treating tool execution spans as the entire tool set | Misses tools supplied but not called | Compare `ChatClient` and `ChatModel` attributes |
| Treating `tool.call.id` as conversation ID | Confuses a single call with a conversation | Distinguish IDs by scope |
| Assuming every tool span nests under `ChatClient` | Misdiagnoses interrupted observations | Check trace limits and other correlation fields |
| Enabling arguments/results export globally | Can leak PII, secrets, and business data | Keep off by default; enforce redaction and access control |
| Assuming `ToolContext` appears in the prompt | Leaks internal data or breaks design | `ToolContext` is strictly internal tool data |
| Assuming message metadata becomes trace attributes | Attributes missing in backend | Use built-in attributes or custom conventions |
| Storing only trace ID without run/case ID | Hard to match evaluation datasets | Persist correlation in the report store |
| Debugging only from aggregate metrics | Cannot pinpoint a specific tool call | Drill down by trace and tool call ID |

## 19. Self-check exercises

### Exercise 1 — One conversation, three traces

A user asks three questions, invoking `ChatClient` once per turn. Should the conversation ID change on each turn?

**Answer:** No. Within the same session, the conversation ID stays constant; each turn gets its own trace ID for per-execution investigation.

### Exercise 2 — Tool names do not mean tools ran

The `ChatClient` span records `[lookupOrder, getShipment]`, yet only one `spring.ai.tool` span named `lookupOrder` appears. Is `getShipment` missing a trace?

**Answer:** Not necessarily. The `ChatClient` list shows available tools; tool spans show executed tools. The model may simply have chosen not to call `getShipment`.

### Exercise 3 — Why do model request tool names differ from ChatClient tool names?

`ChatClient` has three tool names, while the model request has only two definitions. What could cause this?

**Answer:** Check advisors modifying the tool set, tool filters, progressive tool disclosure, or dynamic tool provision. The two attributes sit at different boundaries.

### Exercise 4 — Should conversation ID be a metric tag?

A system serves millions of conversations. Should you create a counter labeled with conversation ID?

**Answer:** No. Conversation ID is high-cardinality and should appear only in traces per Spring AI conventions. Metrics should aggregate over finite dimensions.

### Exercise 5 — Tool arguments missing from trace

A tool span has tool name and call ID, but no arguments or result. Why?

**Answer:** `spring.ai.tools.observations.include-content` defaults to `false`. Arguments and results are omitted by default for sensitivity reasons.

### Exercise 6 — Does session ID reach tools automatically?

The `ChatClient` trace has a conversation ID, yet the tool method did not receive the session ID. Is this a tracing bug?

**Answer:** No. Trace attributes and `ToolContext` are separate mechanisms. To pass session ID to tools, supply context via the appropriate API/config; `sessionIdInToolContext(true)` is an explicit opt-in and off by default.

### Exercise 7 — Tool span is not nested under ChatClient span

The trace viewer shows a tool observation not nested beneath the `ChatClient` span. Can you conclude the tool never ran?

**Answer:** No. Spring AI 2.1.0 documents partial/interrupted observation limitations with imperative tool calling. Check tool observations, trace IDs, call IDs, and correlated logs.

### Exercise 8 — Linking an evaluation case

A dataset case runs with two prompt versions and two tool sets. Which keys should be saved for comparison?

**Answer:** At least `caseId`, `runId`, `conversationId` (if using sessions), `traceId`, prompt version, model version, tool-set version, and rubric/judge version. Store granular keys in the report store, never as unique metric labels.

## 20. Implementation checklist

- [ ] Distinguished conversation ID, trace ID, span ID, tool call ID, run ID, and case ID?
- [ ] Maintained stable session/conversation IDs per conversation?
- [ ] Verified session ownership and tenant scope in the backend before using IDs?
- [ ] Passed the ID to memory/session advisors on every `ChatClient` call?
- [ ] Verified `spring.ai.chat.client.conversation.id` in traces?
- [ ] Verified `spring.ai.chat.client.tool.names` reflects the passed tool set?
- [ ] Compared against `spring.ai.model.request.tool.names` per model request?
- [ ] Distinguished supplied tools from tools with actual `spring.ai.tool` execution spans?
- [ ] Used `spring.ai.tool.call.id` to differentiate individual tool invocations?
- [ ] Excluded conversation IDs and tool-name lists from metric labels?
- [ ] Kept `spring.ai.tools.observations.include-content` disabled unless explicitly approved?
- [ ] Kept prompt/completion logging off by default or paired with redaction and retention?
- [ ] Avoided assuming conversation ID automatically enters `ToolContext`?
- [ ] Accounted for trace nesting limitations of imperative tool calling?
- [ ] Captured `runId`/`caseId` to correlate traces with dataset evaluations?
- [ ] Added integration tests for multi-turn flows, multi-tool calls, and session isolation?

## 21. Summary and references

Spring AI provides two key attributes on `ChatClient` traces: **spring.ai.chat.client.conversation.id** and **spring.ai.chat.client.tool.names**. They reveal which conversation an invocation belonged to and which tool set was supplied. `ChatModel` traces provide **spring.ai.model.request.tool.names** to show tool definitions sent to the model; the tool execution observation **spring.ai.tool** records the tool name and call ID of each execution.

Use conversation ID to group multiple turns, trace ID to investigate one execution, and tool call ID to distinguish individual tool invocations. Keep high-cardinality identifiers in controlled traces/reports and keep metrics on finite dimensions. When tool-calling traces are interrupted, cross-check tool observations and correlation data rather than judging from an incomplete span tree.

**Official documentation:**

1. [Spring AI 2.1.0 — Observability](https://docs.spring.io/spring-ai/reference/observability/): `ChatClient` conversation ID, tool names, model request tool names, tool observation attributes, and `include-content` configuration.
2. [Spring AI 2.1.0 — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): passing advisors and tools, auto-configuration, memory IDs, and tool-calling implementation notes.
3. [Spring AI 2.1.0 — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): sessions, `SessionService`, repositories, and history persistence.
4. [Spring AI 2.1.0 — ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionAdvisors`, session ID context key, memory advisors, and tool context.
5. [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tool definitions, tool context, tool execution, arguments/results, and tracing.
6. [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) and [Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): registry, tracing bridge, exporters, and sampling.

*Trace diagrams, run records, and test scenarios in this lesson are teaching examples. Actual span structures depend on Spring AI, the provider, tracing bridges, and how tools execute. Inspect real traces on your running release and protect conversation IDs and tool data before drawing quality or cost conclusions.*

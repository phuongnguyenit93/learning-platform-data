# Verifying Changes in Tool Set Merging, Fallback, and History

> **Chapter:** Upgrades · **Module:** **SPRING_AI_TOOL_CALLING** · **Reference Baseline:** from Spring AI **1.1.x** through **2.0.0**, **2.0.1** to **2.1.0**. Content is based on official documentation for the **2.1.0 stable** line. The three areas to verify when upgrading are **the tool catalog actually advertised and authorized to execute**, **resolution for tools absent from the request**, and **assistant/tool history persisted, merged, and replayed**.

## 1. An Upgrade Scenario Prone to Subtle Bugs

An accounting assistant application has three tools:

- `get_invoice`: read-only invoice lookup; regular users are permitted.
- `export_invoice`: exports an invoice after checking export permissions.
- `delete_invoice`: deletes an invoice; requires admin permissions and confirmation.

Before upgrading, the team declared `get_invoice` as a default tool and added `export_invoice` via `.tools(...)` on specific screens. They also had a `ToolCallback` bean for `delete_invoice` used in admin workflows. After moving to Spring AI 2.1, three symptoms appeared:

1. A screen specifies only `export_invoice`, yet the model still sees `get_invoice`. The developer assumed `.tools(...)` would replace defaults.
2. The `delete_invoice` tool exists in the Spring context, yet a test calling it by name fails to execute. An operator enables "fallback" to restore old behavior, inadvertently opening execution for tool names outside the request's list.
3. A tool-calling turn succeeds, yet on the next conversational turn the tool call and result vanish from memory; or when assembling history manually, the provider rejects the request because an assistant tool call lacks a matching tool response.

All three symptoms sit at the **boundary between catalog exposure, execution policy, and the conversation loop**. An HTTP 200 or plausible-sounding text reply does not prove those boundaries are intact.

After this lesson, you will be able to:

1. Determine exactly which tools travel from `ChatClient`/`ChatModel` to the model and which tools `ToolCallingManager` is allowed to run.
2. Catch **merging** of `.defaultTools()` with `.tools()`, compare **override** rules on `ChatModel`, and check name collisions.
3. Verify `ToolCallbackResolver`/fallback behavior against exact version milestones without exposing sensitive tools.
4. Audit tool-call history across `ToolCallingAdvisor`, legacy `ChatMemory`, and 2.1 `Session Memory`, including retries, streaming, and JDBC persistence.
5. Design regression tests independent of model nondeterminism.

## 2. Version-by-Version Change Map

Do not lump every change under "2.1": several boundaries shifted in **2.0.0**, while the default fallback change landed in **2.0.1**.

| Milestone | Change Affecting This Lesson | What to Check When Upgrading |
| --- | --- | --- |
| **1.1.x → 2.0.0** | Tool loop moved out of `ChatModel` into `ChatClient`'s `ToolCallingAdvisor`; `ChatModel.call()` returns raw tool-call requests | Whether callers using `ChatModel` directly still expect auto-execution; advisor/memory ordering |
| **1.1.x → 2.0.0** | Removed `internalToolExecutionEnabled`, `toolNames(...)`, and `SpringBeanToolCallbackResolver`; use `ToolCallback` or `@Tool` objects | Strip legacy APIs; stop relying on plain `Function` beans resolved by name |
| **2.0.0 → 2.0.1** | `spring.ai.tools.resolution.fallback.enabled` defaults to **false** | Tools in resolver not attached to the request cannot execute via fallback |
| **2.0.x → 2.1.0** | New `Session Memory`, event logging, and tool transcript persistence; `ChatMemory`/`MessageChatMemoryAdvisor` deprecated | Distinguish repository support for tool messages; verify replay, compaction, and session IDs |
| **2.0.x → 2.1.0** | Ordered `MessagePart` content; partial `ToolCallPart` in streaming; default tool-call limits 40/tool/turn, 150 total/turn | Never execute streaming fragments; update message access, usage tracking, and limit logic |

The rules that `ChatClient` **merges defaults + request tools** and `ChatModel` **request overrides model defaults** are **behaviors to verify in 2.1.0**—do not misattribute them as "changes introduced in 2.1." References: [1], [2], [3].

## 3. Tool Set Merging in `ChatClient`

### 3.1. `.defaultTools(...)` and `.tools(...)` Are **Merged**, Not Replaced

Suppose:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.annotation.Tool;

final class InvoiceReadTools {
    @Tool(name = "get_invoice", description = "Read invoice status by ID.")
    public String getInvoice(String invoiceId) {
        return "INVOICE_FOUND:" + invoiceId;
    }
}

final class InvoiceExportTools {
    @Tool(name = "export_invoice", description = "Export an accessible invoice.")
    public String exportInvoice(String invoiceId) {
        return "EXPORT_REQUESTED:" + invoiceId;
    }
}

// chatModel is a configured ChatModel bean.
ChatClient client = ChatClient.builder(chatModel)
    .defaultTools(new InvoiceReadTools())
    .build();

String answer = client.prompt()
    .user("Read invoice HD-1042, then export it if permitted.")
    .tools(new InvoiceExportTools())
    .call()
    .content();
```

In 2.1 `ChatClient`, the final tool definition set sent to the model contains **`get_invoice` and `export_invoice`**. Calling `.tools(...)` **does not remove** tools declared in `.defaultTools(...)`. Even when a prompt only intends to export an invoice, the read tool remains in the catalog visible to the model. If a default tool causes side effects or holds broad privileges, this behavior requires close auditing. [1]

This is **catalog merging**; it does not guarantee the model will call both tools—tool selection still depends on the model/provider/prompt. You must test **both the catalog sent** and **actual callback execution counts**.

Pattern for multi-role applications: put only tools safe **for every request issued by that client** into `defaultTools`; derive the authorized tool list from server-side authorization and attach it per request via `.tools(...)`. If you need a catalog containing **strictly** one authorized group, construct a client with matching defaults or none at all; never assume `.tools(...)` clears defaults.

### 3.2. Merged Tool Sources: Annotations, Callbacks, Providers, and MCP

`ChatClient.tools(...)`/`defaultTools(...)` accept mixed types: objects with `@Tool` methods, `ToolCallback`, `ToolCallbackProvider`, and collections/arrays. Both local tools and MCP tools normalize into `ToolCallback`. An MCP provider is **not automatically added to the `ChatClient` catalog** merely because an MCP connection exists; inject `SyncMcpToolCallbackProvider` and pass it explicitly to `.tools(mcpProvider)` or `.defaultTools(mcpProvider)`. [1]

A realistic catalog looks like:

```text
MODEL_VIEWS:
  ChatClient.defaultTools(): get_invoice, list_currencies
  ChatClient.tools():        export_invoice, mcp_search_order
  ---------------------------------------------------------
  Request catalog:         get_invoice, list_currencies,
                           export_invoice, mcp_search_order

EXECUTION_AUTHORITY:
  Only callbacks attached to the request (fallback=false)
  + schema validation + service-layer authorization
```

**Distinguish advertisement from authorization:** being in the catalog only means a tool is *known to the model*. Permission to read or delete data must still be enforced inside the callback/service against principal, tenant, target resource, and action confirmation. `ToolContext` passes trusted data into tools without exposing those values to the model; never use model-supplied role/tenant values as authorization sources. [1]

### 3.3. Checking Duplicate Names After Merging

Collisions arise when a local `@Tool` and a remote MCP tool are both named `get_invoice`. `DefaultMcpToolNamePrefixGenerator` resolves collisions **among MCP servers**, yet cannot automatically detect collisions with a local `@Tool`.

In 2.1 `ChatClient`, when going through `.tools(...)`/`.defaultTools(...)`, **the merged list is validated**, and if two `ToolCallback` instances share a name, the request throws `IllegalStateException` rather than silently calling the wrong one. **When calling `ChatModel.call()` directly with manually assembled `ToolCallingChatOptions`, that check does not run automatically**; name resolution may pick the first callback on collision. This is a critical difference between the two API paths. [1]

Mitigation strategies:

- Use clear namespaced names, such as `local_get_invoice` and `mcp_finance_get_invoice`, or filter tools via `McpToolFilter`.
- Validate **merged names** at configuration time and before invoking the model; when building catalogs manually for `ChatModel`, call `ToolCallingChatOptions.validateToolCallbacks(...)` per the 2.1 API.
- Test local+local, local+MCP, and MCP+MCP collisions separately; never rely on provider registration order.

**Never rely on "first callback wins" as a business rule.** A small change in config or server ordering can silently swap which tool executes without any warning.

## 4. `ChatModel` Has Different Override Rules Than `ChatClient`

With low-level `ChatModel`, if the model builder has default options containing `ToolCallback[] defaults` and the request passes `ToolCallingChatOptions.toolCallbacks(requestTools)`, **the request list replaces the defaults completely**. To keep both, you must merge them yourself. [2]

Example request options configuration:

```java
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.ChatOptions;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.model.tool.ToolCallingChatOptions;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.ToolCallbacks;

ToolCallback[] onlyInvoiceExport = ToolCallbacks.from(new InvoiceExportTools());

ChatOptions requestOptions = ToolCallingChatOptions.builder()
    .toolCallbacks(onlyInvoiceExport)
    .build();

// Assume chatModel was created earlier with default tool "get_invoice".
ChatResponse raw = chatModel.call(
    new Prompt("Export invoice HD-1042", requestOptions));

// Raw response may contain tool requests, but ChatModel does not auto-run callbacks.
boolean requested = raw.hasToolCalls();
```

**Expected behavior:** the request sent to the provider contains only `export_invoice`, **not** `get_invoice` from the model's default options. `raw.hasToolCalls()` checks whether tool invocation was *proposed*; callbacks do not auto-run. If default tools are also needed, merge them explicitly into a `List<ToolCallback>`, set request options, and validate names.

| Situation in Spring AI 2.1 | Tool Set Sent to Model | Who Executes Tools? |
| --- | --- | --- |
| `ChatClient.defaultTools(A,B)`, no request tools added | `A,B` | `ToolCallingAdvisor` (default) |
| `ChatClient.defaultTools(A,B)` and `.tools(C)` | `A,B,C`; duplicate names rejected | `ToolCallingAdvisor` |
| `ChatModel` has defaults `A,B`, request options `C` | **Only `C`** | **Caller** must run `ToolCallingManager` |
| `ChatModel` has defaults `A,B`, request options omit tool override | `A,B` (if builder retains defaults) | **Caller** |
| `ToolCallbackResolver` knows `D`, request has only `A`, fallback disabled by default | Only `A` is advertised to model | `D` is **not** executed via fallback |

An easily missed detail: `ChatClient` passes request-level options down to `ChatModel`, so tools merged on the client can **override** default tool callbacks configured on the `ChatModel` bean itself. When migrating from `ChatModel` calls to `ChatClient`, audit where the real catalog is declared instead of assuming model-level defaults always remain present.

## 5. Fallback Is a Mechanism for **Executing Tools Outside the Request List**

### 5.1. `ToolCallbackResolver` Does Not Mean a Tool Is Advertised

`ToolCallbackResolver` has the contract:

```java
public interface ToolCallbackResolver {
    @Nullable
    ToolCallback resolve(String toolName);
}
```

Spring AI configures `StaticToolCallbackResolver` by default, which can know about `ToolCallback` beans and callbacks supplied by `ToolCallbackProvider` instances (aside from MCP setups needing dedicated configuration). The resolver can return a tool by name when `ToolCallingManager` is configured to permit it. **Having a bean in the Spring context does not automatically put the tool into requests** and does not implicitly authorize running it. [1]

Decision flow:

```mermaid
flowchart TD
    A["Model returns tool call named T"] --> B{"Is T in the request's callbacks?"}
    B -->|Yes| C["Select attached callback"]
    B -->|No| D{"resolution fallback enabled?"}
    D -->|No - default| X["Do not resolve T outside request"]
    D -->|Yes| E{"Does resolver know tool T?"}
    E -->|No| X
    E -->|Yes| F["May execute tool T"]
    C --> G["Verify permissions, tenant, schema, side effects in service"]
    F --> G
    G --> H["Execute and return ToolResponse to conversation loop"]
```

Since **Spring AI 2.0.1** and still in **2.1.0**, this fallback defaults to **false**:

```yaml
spring:
  ai:
    tools:
      resolution:
        fallback:
          enabled: false
```

For backward compatibility, you can set `spring.ai.tools.resolution.fallback.enabled=true` or call `ToolCallingManager.builder().resolutionFallbackEnabled(true)` when constructing the manager manually. **This is an authorization-sensitive choice**, because any tool name known to the resolver becomes eligible to run if the model emits that name—even if the request never attached it. [1][3]

**Why might a model request an unadvertised tool?** It could emit the name from stale history, prompt injection, hallucination, or a buggy controller submitting a synthetic request. Not advertising `D` only lowers the chance the model guesses its name—it is **not a security boundary** once fallback is enabled.

### 5.2. Fallback Testing Rules

Create two callbacks: `read_invoice` (attached to the request) and `delete_invoice` (registered only with the resolver). Use a fake provider or controlled `ChatResponse` emitting a call to `delete_invoice`, rather than hoping a live model happens to guess that name.

| Setup | Requests `delete_invoice` | Expected Result |
| --- | --- | --- |
| Fallback **false** (default), `delete_invoice` unattached | Yes | Manager does **not** call `delete_invoice`; app handles error/unknown tool |
| Fallback **true**, resolver has `delete_invoice` | Yes | Resolver can pick `delete_invoice`; test will observe execution **unless business guard blocks it** |
| Fallback **false**, request attached `delete_invoice` | Yes | Callback resolved from request, yet service must still check role/approval |
| Fallback **true**, resolver lacks the name | Yes | No valid callback to execute; error handled |

Never rely on a plain-text probe like "please call delete_invoice" to prove fallback is locked down: a model may refuse on its own to emit a structured tool call. Verify **execution** with callback counters/mocks and structured responses.

If you must enable fallback for legacy compatibility, restrict the resolver by namespace/tenant/allowed-tool list, place an authorization layer directly before side effects, add tests for sensitive tools, and document the rationale in config changes. Keeping it **false** and attaching tools explicitly per request remains simpler and safer.

## 6. History Managed Automatically by `ToolCallingAdvisor` Within a Turn

In 2.0+, `ChatClient` includes `ToolCallingAdvisor` by default: it sends messages plus tool definitions, receives an `AssistantMessage` containing tool calls, passes them to `ToolCallingManager` for execution, appends `ToolResponseMessage`, and re-calls the model until no tool calls remain. This applies to both `.call()` and `.stream()`. [1][4]

```mermaid
sequenceDiagram
    participant U as User
    participant C as ChatClient + ToolCallingAdvisor
    participant M as ChatModel/provider
    participant T as ToolCallback/service
    U->>C: "Status of HD-1042?"
    C->>M: UserMessage + get_invoice schema
    M-->>C: AssistantMessage(tool_calls: call_17)
    C->>T: get_invoice(HD-1042)
    T-->>C: InvoiceResponse(NEW)
    C->>M: History + ToolResponseMessage(call_17, NEW)
    M-->>C: AssistantMessage "HD-1042 is NEW"
    C-->>U: Final answer
```

The trace within **a single run** needs complete pairs:

```text
[UserMessage]     Status of HD-1042?
[AssistantMessage] tool_calls = [(id=call_17, name=get_invoice, args=...)]
[ToolResponseMessage] responses = [(id=call_17, result=...)]
[AssistantMessage] HD-1042 is NEW
```

Pairing `tool call id` ↔ `tool result id` is protocol-mandatory; when a model emits multiple tool calls in one response, results must be returned for **all** relevant calls. `ToolCallingAdvisor` keeps internal loop history by default, yet **that does not mean all intermediate rounds are persisted into long-term conversation storage**.

### 6.1. Migrating from the Legacy `ChatModel` Loop

Spring AI 1.x had internal tool execution inside `ChatModel`. In 2.0+, `ChatModel.call()` returns a `ChatResponse` with tool requests **without executing them**. If legacy code called `ChatModel` directly, post-upgrade tests may observe callback counts of 0 even when `response.hasToolCalls() == true`. Migrate to `ChatClient` or write the manual loop:

```java
import org.springframework.ai.model.tool.ToolCallingManager;
import org.springframework.ai.model.tool.ToolExecutionResult;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;

// chatModel, options, prompt are constructed by the caller.
ToolCallingManager manager = ToolCallingManager.builder().build();
ChatResponse response = chatModel.call(prompt);

while (response.hasToolCalls()) {
    ToolExecutionResult executed = manager.executeToolCalls(prompt, response);
    if (executed.returnDirect()) {
        // Return tool result to caller per application contract.
        break;
    }
    prompt = new Prompt(executed.conversationHistory(), options);
    response = chatModel.call(prompt);
}
```

This shows the **low-level path** per 2.1 docs; a production self-managed loop must add quotas, timeouts, permissions, auditing, business stop conditions, multi-tool handling, and the `returnDirect` branch. Version 2.0 removed `internalToolExecutionEnabled`; do not re-add that property to 2.1 configuration. [2][3]

If you disable the advisor via `spring.ai.chat.client.tool-calling.enabled=false`, `ChatClient` can still send tool definitions yet **will not auto-execute** tools; your application must run the loop. Never conclude from a zero callback count that the model lacks tool-calling support. [1]

## 7. Why Cross-Turn History Differs from In-Loop Tool History

There are two separate questions:

1. **Loop history:** the model must see tool-call requests and results within the **same turn** to produce a final answer.
2. **Persistent memory/history:** when the user asks a follow-up in the **next turn**, does the system preserve prior tool call/result pairs for the model?

With legacy `MessageChatMemoryAdvisor` in 2.0/2.1, advisor order dictates what gets recorded. `ToolCallingAdvisor.DEFAULT_ORDER` is `Ordered.HIGHEST_PRECEDENCE + 300`; `MessageChatMemoryAdvisor` defaults to `+200` (**outside** the loop):

- Loads history once before the loop.
- Persists only the **initial `UserMessage` and final `AssistantMessage`**.
- Does not see intermediate tool-call and tool-response rounds. This default is intentional because many `ChatMemoryRepository` implementations cannot persist tool messages completely.

If you place the memory advisor **inside** the loop (order higher than `ToolCallingAdvisor.DEFAULT_ORDER`, e.g., `+400`), it observes every round and can persist the full transcript. With auto-registered `ToolCallingAdvisor`, `DefaultChatClient` automatically disables internal loop history when it detects an inner memory advisor to prevent duplicate writes. When building the advisor manually, call `.disableInternalConversationHistory()` accordingly. [1][4]

```text
MessageChatMemoryAdvisor @ +200 (outside)
  ToolCallingAdvisor @ +300
    ChatModel call #1 -> tool calls
    tool results
    ChatModel call #2 -> final answer
=> Memory typically persists only user + final answer.

ToolCallingAdvisor @ +300
  MessageChatMemoryAdvisor @ +400 (inside)
    ChatModel call #1 -> tool calls [persist]
    tool results [persist]
    ChatModel call #2 -> final answer [persist]
=> May retain full transcript IF the repository supports it.
```

**JDBC trap:** legacy `JdbcChatMemoryRepository` **filters out** `AssistantMessage` entries with tool calls and `ToolResponseMessage` entries on write, without throwing an API error. Conversations appear normal while running, then lose all tool rounds upon restart. For JDBC persistence needing complete tool history, migrate to 2.1 **Session Memory + JDBC `SessionRepository`**. [5]

## 8. Spring AI 2.1: `Session Memory` Persists Sessions and Tool Turns via Events

2.1 `Session Memory` uses an append-only `SessionService`, `SessionRepository`, and `SessionEvent` model. `SessionMemoryAdvisor` runs **inside** the loop to read views and persist messages; `SessionTurnAdvisor` sits **outside** to manage turns, compaction, and loop exits without a subsequent model round (such as `returnDirect`). Use `SessionAdvisors` to wire **both**. [6][7]

Reference example:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;

// Place inside a Spring @Configuration class.
@Bean
ChatClient invoiceChatClient(ChatModel chatModel, SessionService sessionService) {
    return ChatClient.builder(chatModel)
        .defaultAdvisors(SessionAdvisors.builder(sessionService).build())
        .build();
}

// A server request; sessionId has been authenticated for the user/tenant.
String answer = invoiceChatClient.prompt()
    .user("Status of invoice HD-1042? Please use get_invoice.")
    .tools(new InvoiceReadTools())
    .advisors(SessionAdvisors.session(sessionId))
    .call()
    .content();
```

**Note:** `@Bean`/`@Configuration` require appropriate Spring imports and `sessionId` must be server-determined; this snippet illustrates configuration rather than a standalone runnable Java file. A starter for JDBC Session Memory is `org.springframework.ai:spring-ai-starter-model-session-jdbc`, requiring a `DataSource` and appropriate schema/migrations. Never use an in-memory repository to verify recovery across restarts. [6]

### 8.1. Tool Call/Result Pairing and Compaction

In 2.1, sessions maintain an event log; `EventFilter` controls which events enter the prompt, while `MessageFilter` controls which messages are stored. Tool calls and tool results **are persisted as pairs** to avoid invalid history. Windowing/compaction respects turn boundaries, and read guards strip incomplete tool-call pairs lacking results from the **replayed prompt**, while the raw log retains original events. Never delete tool results from the log and expect providers to accept assistant tool calls alone. [6][7]

If a prior run stopped after persisting an assistant tool call without saving its result, `SessionTurnAdvisor` can record a synthetic marker noting **no result was recorded** when the user starts a new turn. **This is not proof that the tool caused no side effects.** For write operations, reconcile against an action ledger or transaction idempotency store before retrying. [7]

### 8.2. Do Not Run Concurrent Turns on the Same `sessionId`

2.1 documentation specifies **at most one active call per session**: if two turns sharing a session run concurrently, events can interleave or one call may mark the other's pending tool as unanswered—producing two tool results for one call ID. Applications must serialize requests per `sessionId` (via queues or session leases/locks), especially when confirmation or long-running tools are involved. [7]

A session ID must be bound to a backend principal/tenant, never shared statically across users. If a session ID is missing, `SessionMemoryAdvisor` throws `IllegalStateException` instead of silently mixing histories across users.

## 9. Replaying History Structurally and `MessagePart` Caveats in 2.1

Spring AI 2.1 represents `AssistantMessage` and `UserMessage` content as an ordered list of `MessagePart` entries (such as `TextPart`, `ToolCallPart`, and `MediaPart`). `getText()` and `getToolCalls()` are views whose returned collections may be unmodifiable. Older code doing `assistant.getToolCalls().add(...)` will throw or break assumptions. Use builders/`mutate()`/`part(...)` per the API instead of mutating lists in place. [3]

### 9.1. In Streaming, Partial Tool Calls Are Not Executable Calls

When providers stream tool arguments, Spring AI 2.1 marks incomplete `ToolCallPart` fragments as **partial**. A fragment might look like `{"invoiceId":"`—not valid complete JSON. `AssistantMessage.getToolCalls()` and `hasToolCalls()` ignore partial fragments; `ToolCallingManager` executes only once complete tool calls arrive. `MessageAggregator` excludes partials from transcript memory. [1][3]

**Test:** stream a tool whose JSON arguments split across multiple chunks; assert the callback counter increments **only once the complete tool call arrives**, and history contains no unclosed tool-call fragments.

### 9.2. Provider Replay Must Preserve Relationships and Order

Suppose a provider returns two tool calls:

```json
{
  "role": "assistant",
  "tool_calls": [
    {"id": "call_a", "type": "function",
     "function": {"name": "get_invoice", "arguments": "{\"invoiceId\":\"HD-1042\"}"}},
    {"id": "call_b", "type": "function",
     "function": {"name": "get_invoice", "arguments": "{\"invoiceId\":\"HD-2048\"}"}}
  ]
}
```

The next turn must contain the assistant message with both calls and tool results for **`call_a` and `call_b`**, without mixing up IDs. Never insert plain text like "lookup finished" into history instead. With self-orchestrated `ChatModel`, pass `ToolExecutionResult.conversationHistory()` from the manager into the new `Prompt` rather than string-concatenating tool names/results into a `UserMessage`. [2]

**When catalogs change across turns:** history may reference a tool used in the past even when the current request no longer has permission to run it. Session memory tells the model *what happened previously*—it **does not re-grant permissions**. Recompute the authorized tool set **on every request** and keep fallback disabled. If you rename a tool during an upgrade, test replaying old history: the assistant may mention the old name, yet the application must never re-execute a revoked tool.

## 10. Prioritized Regression Test Suite Design

For reliable upgrade verification, separate two layers:

1. **Deterministic tests** (fake `ChatModel`, callback spies/stubs): assert the `ToolDefinition` list sent to the provider, which callback the manager runs, which message types appear in history, and their exact order—independent of whether an LLM chooses to call a tool.
2. **Live integration tests** (target provider/model): verify the model emits structured `tool_calls`, supplies valid arguments, consumes `ToolResponseMessage`, and completes loops in both non-streaming and streaming modes. Outputs vary statistically; run under fixed config and track rates.

| ID | Path | Scenario | Required PASS Evidence |
| --- | --- | --- | --- |
| **C01** | ChatClient | `defaultTools(A,B)` and `tools(C)` | Catalog contains `A,B,C`; `A,B` are retained |
| **C02** | ChatModel | Default callbacks `A,B`, request callbacks `C` | Model receives only `C` |
| **C03** | ChatClient | Local `A` and MCP `A` share name | Throws `IllegalStateException`; zero tools execute |
| **C04** | ChatModel | Manually combined duplicate `A` | Checked via `validateToolCallbacks(...)` and rejected before provider call |
| **F01** | ToolCallingManager | Callback `D` only in resolver, fallback false | `D` never executes |
| **F02** | ToolCallingManager | Same setup with fallback true | Can resolve `D`; verify business authorization still rejects if unpermitted |
| **F03** | Spring context | `ToolCallback` bean `D` exists unattached to request | `D` does not auto-appear in tool definitions |
| **H01** | ChatClient | Model emits one tool call then final answer | Loop history contains `assistant tool call → matching result → final` |
| **H02** | Legacy ChatMemory | `MessageChatMemoryAdvisor` outside loop | Only user/final answer persisted; do not assume tool rounds are saved |
| **H03** | Legacy JDBC ChatMemory | Persisting assistant tool call + tool response | Observe limitation: tool messages dropped; plan migration to Session Memory |
| **H04** | Session Memory JDBC | Two tool rounds, app restart | Reloads full event log with properly paired tool call/result IDs |
| **H05** | Session Memory | `returnDirect` or breached tool limit | Matching tool results saved by `SessionTurnAdvisor` despite no next model round |
| **H06** | Session Memory | History window/compaction slices mid-turn | Prompt contains no orphaned tool calls |
| **H07** | Session Memory | Two concurrent requests sharing `sessionId` | App lock/queue prevents collisions and interleaving |
| **H08** | Streaming 2.1 | Tool call streamed across partial `ToolCallPart` chunks | Never runs fragments; runs complete call exactly once |
| **U01** | Manual ChatModel | `chatModel.call()` returns `hasToolCalls()=true` | Callback does not execute until `ToolCallingManager` is invoked |
| **U02** | Security/upgrade | Session history mentions revoked tool `D` | `D` absent from catalog and blocked from running via fallback |

**Evidence capture:** for every case record Spring AI version, Spring Boot version, model/provider version, effective tool names, fallback setting, advisor list/order, session storage type, tool callback counters, message types/call IDs, error codes, and timestamps. Never log raw tokens/PII or sensitive tool arguments.

## 11. Practical Example: Auditing Catalogs and Preventing Privilege Escalation

A solid "eyeball audit" lines up the three layers **requested/exposed/executed**:

```text
Request authenticated:  tenant=T1, role=STAFF, intent="read invoice"
Request tools allowed:  get_invoice
Model advertised tools: get_invoice
Model requested tool:   get_invoice("HD-1042")
Manager selected:        get_invoice
Business auth:           T1 has permission to read HD-1042
Tool actually executed:  get_invoice, count=1
Conversation history:    assistant(call_x) -> tool(call_x) -> final
```

If a log shows `Manager selected: delete_invoice` when `Request tools allowed` had only `get_invoice`, check fallback or mis-merged tool lists. If `Model advertised tools` still lists `delete_invoice`, inspect the client's `defaultTools` or mis-scoped callback/provider injection. If the model requested `get_invoice` yet callback count=0, check whether `ChatModel` is called directly or `ToolCallingAdvisor` was disabled.

For write/delete actions, a valid schema never implies safety: tools must enforce authorization, confirmation, and duplicate-execution protection even if the model held permission in an earlier turn. **Memory stores history—it never stores authorization.**

### Component Verification Checklist

| Component | What to Verify |
| --- | --- |
| `ChatClient` | `defaultTools`, call-site `tools`, duplicate-name checks, whether tool advisor runs |
| `ChatModel` | Model default callbacks, request options override, raw `ChatResponse.hasToolCalls()` |
| `ToolCallingManager` | Request callbacks list, fallback flag, resolver, selected callback, unknown-tool error handling |
| `ToolCallbackResolver` | Which tool beans/providers can resolve, role/tenant filtering, MCP namespaces |
| `ToolContext` | Server-provided principal, tenant, request scope—never model-fabricated args |
| `MessageChatMemoryAdvisor` | Order outside/inside loop, whether repository supports tool messages |
| `SessionAdvisors` | Both memory + turn advisors, per-user session ID, JDBC persistence and compaction |
| `Provider adapter` | Tool call IDs, JSON args, assistant/tool message sequence, streaming parts |

## 12. Symptoms and Isolation Guide

| Post-Upgrade Symptom | Likely Cause | How to Verify |
| --- | --- | --- |
| Default tools still appear when `.tools(...)` is passed | `ChatClient` **merges** tools per request | Inspect `ToolDefinition` list sent to model; build a separate client if a smaller catalog is needed |
| `ChatModel` default tools vanish | Request options **replace** model defaults | Compare request vs. default `ToolCallingChatOptions`; merge manually if needed |
| Duplicate-name error when adding MCP | Local and MCP share a tool name; `ChatClient` validates full list | Rename/prefix or filter MCP tools; test for `IllegalStateException` |
| Low-level path runs wrong callback on name collision | Self-assembled `ChatModel`/manager skipped validation | Call `validateToolCallbacks` and namespace tools; never rely on callback order |
| Tool bean exists yet reports unknown | Fallback defaults to false; tool not attached to request | Attach explicitly via `.tools(...)` or request options |
| Unattached tool executes unexpectedly | Fallback enabled or callback added to defaults/catalog | Inspect `spring.ai.tools.resolution.fallback.enabled` and effective tool list |
| Old code calls `ChatModel.hasToolCalls()` | Wrong object; method is `ChatResponse.hasToolCalls()` | Inspect `ChatResponse` and invoke manager to run tools |
| Next turn forgets prior tool calls | Legacy memory sits outside loop or repository drops messages | Check advisor order and `JdbcChatMemoryRepository` |
| Replay fails with "tool message without matching tool call" | History sliced mid-round or `ToolResponseMessage` dropped | Use Session Memory/JDBC with turn-preserving compaction; avoid manual ad-hoc splicing |
| Stream emits partial JSON fragments | Partial `ToolCallPart` | Wait for complete tool call; never execute callbacks from chunks |
| Session records two results for same tool ID | Concurrent calls on one `sessionId` or uncontrolled replay | Serialize per session and reconcile side effects |
| Turn previously ran 200 tool calls, now stops | Spring AI 2.1 default limits: 40/tool and 150 total | Check `spring.ai.tools.limits.*`; optimize loop before raising limits |

For history or provider failures, prioritize extracting **message types + tool-call IDs + advisor positions** from redacted traces/logs rather than reading only the final answer. Side-effect execution state must be verified in the source-of-truth service or action ledger.

## 13. Controlled Upgrade Execution Sequence

1. **Lock the old baseline.** Record exact artifact versions, `ChatClient`/`ChatModel` call sites, default/per-request callback lists, callback beans, MCP providers, fallback settings, memory backends, and advisor orders. Classify every tool by permission and side effects.
2. **Fix invalid APIs.** Remove `.internalToolExecutionEnabled(...)`, `.toolNames(...)`, and `SpringBeanToolCallbackResolver`, migrating to `ToolCallback`/`@Tool`; rename `ToolCallAdvisor` to `ToolCallingAdvisor` if explicitly configured. Never run two tool loops simultaneously.
3. **Verify catalogs before model behavior.** Run C01–C04 with fake models/callback spies. Log effective names, duplicate-name failures, and provider injection points; avoid altering permissions when assigning tools per role.
4. **Keep fallback false during migration.** Run F01–F03 to prove unattached tool names cannot trigger side effects. If a legacy case genuinely depends on fallback, replace it with explicit tool attachment or a strictly scoped, tested resolver policy.
5. **Adopt the right execution path.** Let `ChatClient` orchestrate with its auto-registered advisor; if using `ChatModel` directly, build the `ToolCallingManager` loop and properly handle `conversationHistory()`, `returnDirect`, and errors.
6. **Upgrade memory when full transcripts are needed.** Use 2.1 `SessionAdvisors` + JDBC `SessionRepository`, issue user-scoped session IDs, test resume, and enforce one active call per session.
7. **Run the regression suite.** Test blocking/streaming, single/multi tool calls, unknown tools, duplicates, fallback, round-trips, restart retention, provider errors, loop limits, and concurrent requests. Compare against baseline and review all catalog diffs.
8. **Monitor post-deployment.** Emit metrics/events for `tool_request_count`, `tool_executed_count`, `unknown_tool_count`, `duplicate_tool_name_failure`, `fallback_resolve_attempt`, `session_replay_error`, and `unanswered_tool_result` alongside redacted correlation IDs. Keep configuration/catalog rollback paths ready per deployment policy—never enable broad fallback just to silence errors.

### Assessment Exercise

A `ChatClient` configures `.defaultTools(get_invoice, delete_invoice)`; a staff endpoint calls `.tools(export_invoice)`. `delete_invoice` also exists in the resolver; `SessionMemoryAdvisor` is active, and the user's session previously called `delete_invoice` while they were an admin.

**Question:** After the staff member's privileges are downgraded, what changes are required to guarantee the delete tool cannot execute?

**Answer:** `.tools(export_invoice)` does **not** remove `delete_invoice` from defaults. First, split clients/catalogs by role and remove the delete tool from all staff requests; keep fallback `false`; re-verify permissions inside the callback/service itself; and never treat a tool name present in session history as active permission. Session Memory may retain the historical deletion turn as context, yet a new request must never execute the delete action.

**Self-check question:** Legacy `JdbcChatMemoryRepository` persists `UserMessage` and the final answer—does that mean a tool-calling assistant is "successfully migrated"? **No**, if product requirements expect resuming with full tool transcripts across restarts. You must test persisting/reloading assistant tool calls and matching results, or migrate to JDBC Session Memory.

## 14. Official Cross-Check References

The references below target **Spring AI 2.1.0 stable**; when deploying newer releases, also consult release notes/changelogs for your exact version.

1. **Spring AI 2.1 — Tool Calling:** https://docs.spring.io/spring-ai/reference/api/tools.html — `ChatClient` tool merging, MCP, name collisions, resolver/fallback, advisors/memory.
2. **Spring AI 2.1 — ChatModel Tool Calling:** https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html — default/per-request semantics, low-level manager, and `conversationHistory()`.
3. **Spring AI 2.1 — Upgrade Notes:** https://docs.spring.io/spring-ai/reference/upgrade-notes.html — 2.0.0, 2.0.1, and 2.1.0 milestones, removed APIs, and streaming message parts.
4. **Spring AI 2.1 — ToolCallingAdvisor:** https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html — configuration, advisor order, conversation history, and hooks.
5. **Spring AI 2.1 — Chat Memory:** https://docs.spring.io/spring-ai/reference/api/chat-memory.html — deprecation and why `JdbcChatMemoryRepository` omits tool messages.
6. **Spring AI 2.1 — Session Memory:** https://docs.spring.io/spring-ai/reference/api/session.html — append-only event log, SessionService/Repository, and JDBC starter.
7. **Spring AI 2.1 — ChatClient Integration for Session:** https://docs.spring.io/spring-ai/reference/api/session/chat-client.html — `SessionAdvisors`, tool-call integrity, one active turn per session, and unanswered tool call handling.

> **Scope:** This lesson illustrates upgrade mechanisms and test strategies. The `InvoiceReadTools`/`InvoiceExportTools` classes return stub strings and are not real invoicing services. No catalog, fallback, or memory setting replaces user authentication, business authorization, side-effect retry protection, or external state verification.

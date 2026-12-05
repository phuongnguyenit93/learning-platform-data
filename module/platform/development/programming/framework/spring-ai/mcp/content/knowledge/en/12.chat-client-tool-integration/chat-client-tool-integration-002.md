# Registering Tool Callbacks on ChatClient Using Version-Supported Mechanisms

In **SPRING_AI_MCP**, the MCP Server publishes tools through the Model Context Protocol (MCP), while the Spring AI application uses `ChatClient` to send requests to a language model. **A successfully connected MCP Client does not automatically mean `ChatClient` knows about or will invoke those tools**. An adapter layer is required between the tool catalog published by the MCP Server and the **Spring AI `ToolCallback`** instances that `ChatClient` uses during tool calling.

This lesson belongs to the **Integrating MCP Tools with Spring AI ChatClient** chapter and focuses on **registering tool callbacks using mechanisms that actually exist in the Spring AI and MCP Java SDK versions in use**. We distinguish Starter auto-configuration from manual registration, default `ChatClient.Builder` configuration from per-request configuration, synchronous vs. asynchronous execution, authorization management, and how to prove a call actually traversed MCP.

The running example is a customer support application with an `orders-mcp` MCP Server providing `lookup_order_status` and `create_support_ticket`. The Client must be able to query order status and create tickets only when the user is authorized. Examples use fictional data and do not replace verifying APIs against your pinned release.

> **Version principle:** artifact names, starters, bean names, how `ToolCallbackProvider` is auto-created, and `ChatClient.Builder` overloads can differ across Spring AI releases. The MCP Java SDK also changes Client and transport APIs across versions. Code in this lesson consists of **conditional patterns**: when applying them, rely on the BOM/dependencies, API docs, and actual runtime behavior of **the same version**, rather than mixing snippets from different releases.

## 1. Objectives of This Hands-On Lesson

After completing this lesson, learners can:

1. Explain why MCP's `tools/list` is not a `ChatClient` tool-calling invocation.
2. Distinguish **`ToolCallback`**, **`ToolCallbackProvider`**, **MCP Client**, and **MCP Server**.
3. Determine whether an MCP Client Starter already supplies a callback provider instead of creating duplicate manual configuration.
4. Attach a callback provider to `ChatClient` via **builder defaults** or **per request** when the version's API supports it.
5. Verify the list of tool names, JSON Schemas, and argument/result mappings before asking the model to call tools.
6. Choose sync/async execution and verify appropriate connection/transport lifecycles.
7. Enforce tool allowlists, tenant/scope boundaries, confirmation, call-count limits, and idempotency for write operations.
8. Distinguish failures where the model does not pick a tool, callbacks are unregistered, MCP transport fails, JSON-RPC errors occur, or the tool returns `result.isError`.
9. Build a test matrix with evidence proving the model actually invoked the MCP Server via callbacks.

**Expected outcome:** the user asks “What is the status of order A-1001?”, the model requests `lookup_order_status`, the callback translates the request into `tools/call` through the MCP Client, the Server returns `IN_TRANSIT`, and `ChatClient` interprets the received data.

## 2. Architecture: Three Boundaries That Must Connect Properly

```mermaid
flowchart LR
    U["User"] --> H["Spring AI Application<br/>ChatClient"]
    H --> M["Chat Model<br/>Tool calling"]
    M -->|Tool name + JSON arguments| T["ToolCallback / Provider"]
    T --> C["MCP Client<br/>MCP Java SDK"]
    C <-->|"STDIO or Streamable HTTP"| S["MCP Server"]
    S --> B["OrderService / TicketService"]
    B --> S
    S --> C
    C --> T
    T --> M
    M --> H
    H --> U
```

| Component | Role | Evidence to verify |
| --- | --- | --- |
| **MCP Server** | Publishes tools, enforces authorization, executes business logic | `tools/list` includes the tool; `tools/call` returns expected output |
| **MCP Client / SDK** | Connects, initializes, discovers metadata, sends JSON-RPC, receives results | Active MCP session and response from Server |
| **`ToolCallback`** | Adapter allowing Spring AI to execute a tool requested by the model | Callback has accurate name/schema and can execute |
| **`ToolCallbackProvider`** | Supplies a set of `ToolCallback` instances to Spring AI | Provider actually returns the expected callback set |
| **`ChatClient`** | Configures model calls, permitted tools, and the tool-calling loop | Model request contains tool metadata; trace shows tool call |
| **Chat Model** | Decides whether to invoke a tool and generates arguments | Model emits structured tool-call output rather than guessed text |
| **Application/Host** | Auth, allowlist, tool limits, user context, retry/confirmation | Permissions and limits hold even on direct calls |

There are two data flows to observe:

- **Discovery flow:** `MCP tools/list → metadata/schema → ToolCallbackProvider → tool list sent to Chat Model`.
- **Execution flow:** `model tool call → ToolCallback → MCP tools/call → Server handler → result → ChatClient → model/response`.

An application can pass discovery yet fail execution—for example, the callback exists but the transport is closed. Conversely, an MCP Client may call the Server directly with success while `ChatClient` has no callbacks configured at all.

## 3. Distinguishing MCP Tools from Spring AI Tools

### 3.1. Tools on the Server Side

Suppose the MCP Server publishes the following `tools/list` result:

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "result": {
    "tools": [
      {
        "name": "lookup_order_status",
        "description": "Look up order status within the authorized scope",
        "inputSchema": {
          "type": "object",
          "properties": {
            "orderId": {
              "type": "string",
              "minLength": 1
            }
          },
          "required": ["orderId"],
          "additionalProperties": false
        }
      }
    ]
  }
}
```

The MCP Client must connect and discover this tool. The description and schema are **metadata**, not a Java function that `ChatClient` can invoke directly.

### 3.2. ToolCallback on the Spring AI Side

`ToolCallback` is the abstraction Spring AI uses to route a tool request from the model to executable code and return the result to the pipeline. A callback typically has a **tool definition** and an **execution function**. For an MCP tool, the adapter must:

1. Expose the exact **name, description, and input schema** from the MCP Server.
2. Accept model-generated arguments while preserving allowed structure.
3. Invoke `tools/call` through the corresponding MCP Client.
4. Convert `CallToolResult` in the manner supported by the adapter/version.
5. Maintain error handling and lifecycle; never reuse a closed connection.

Do not equate a Spring AI `@Tool` declared in the Host application with an MCP tool published by a Server. `@Tool` on a Java object is a **local callback source**; an MCP callback is an **adapter for a tool in a remote Server or subprocess**. If a tool is registered both locally and via MCP under the same name, resolve the collision explicitly.

### 3.3. A Provider Is a Callback Set, Not the Server

`ToolCallbackProvider` tells Spring AI which callbacks to supply. Depending on the Starter/SDK, the provider may be auto-created from connected MCP Clients or built manually by the application. A provider **does not guarantee** that the Client has initialized, that the Server permits the call, or that the model will choose the tool.

To verify, **reconcile the callback set** against the actual `tools/list` output and run at least one end-to-end call.

## 4. Choosing an Integration Strategy Based on Version

The goal of this lesson is not memorizing one class name, but finding **a registration path that is supported and verifiable**.

| Option | When appropriate | Advantages | Risks to verify |
| --- | --- | --- | --- |
| **MCP Client Starter auto-configuration** | App uses a Starter and SDK version with built-in tool integration | Minimal code, framework-managed lifecycle | Is the provider bean created? Is it auto-injected into `ChatClient`? |
| **Inject `ToolCallbackProvider` into builder** | Starter exports a provider; app configures `ChatClient` itself | Decouples MCP Client config from chat config | Duplicate providers, multiple beans, missing callbacks |
| **Fetch callbacks from provider per request** | Each request needs only a subset of permitted tools | Stronger Host-side allowlist control | Request API overload/refresh support varies by version |
| **Build adapter from MCP Java SDK** | Using self-managed Clients or Starter does not auto-export callbacks | Full control over transport and initialization | Must manage version compatibility, mapping, and closing yourself |
| **Manual tool calling** | App wants explicit orchestration instead of framework auto-handling | Step-by-step/approval flow control | Easy to execute tools twice if framework tool calling is also enabled |
| **Reconnect / recreate ChatClient** | Version does not support runtime callback updates | Clean lifecycle isolation | Must manage chat state, in-flight requests, and downtime |

**Pick one primary owner for the callback chain.** If the Starter already exports a `ToolCallbackProvider` for MCP and the application creates another provider for the same connections, the model may see duplicate names or the Server may receive calls through two paths.

### Compatibility Verification Matrix

Before writing code, lock these facts in your report:

```text
Spring Boot version:
Spring AI BOM / Starter version:
MCP Java SDK resolved version:
MCP Client transport: STDIO / Streamable HTTP
MCP protocolVersion negotiated:
Chat model/provider + tool calling support:
MCP tool callback provider available: YES / NO
ChatClient.Builder registration API:
Request-scoped callback API (if used):
Auto-initialize behavior:
Close/dispose ownership:
```

**Sync/Async, WebMVC/WebFlux, and STDIO/HTTP are not the same axis of choice.** Sync/Async relates to how code awaits results; WebMVC/WebFlux is the HTTP stack; STDIO/Streamable HTTP is the MCP transport. Tool metadata and capabilities are confirmed only after `initialize` and `tools/list`.

## 5. Option A: Using an MCP Client Starter That Supplies a Callback Provider

Some Spring AI releases provide an MCP Client Starter and integrate MCP tools into Spring AI's tool-calling abstraction. When the application already uses the Starter with the right transport and version, the cleanest approach is to **use the framework-managed provider**.

### 5.1. Initialize the MCP Client Connection First

Setup flow:

```text
Compatible Spring AI release dependency
  -> Matching MCP Client Starter/SDK transport
  -> Connection config (STDIO or Streamable HTTP)
  -> MCP initialize
  -> MCP tools/list
  -> ToolCallbackProvider exported by integration
  -> ChatClient consumes the provider
```

Do not stop at “Spring Boot started.” An application can create beans while the Server is unavailable or auth is misconfigured, resulting in empty metadata.

For Streamable HTTP, the URL must match the **full endpoint or base URL + path** required by your configuration contract. Do not reuse legacy `sse` settings when the SDK expects `streamable-http`. For STDIO, the Server must speak JSON-RPC on stdout, with logs typically written to stderr.

### 5.2. Example: Registering `ToolCallbackProvider` on `ChatClient.Builder`

The Java example below uses the **common API pattern** in versions that have `ChatClient.Builder.defaultToolCallbacks(ToolCallbackProvider...)`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SupportChatConfiguration {

    @Bean
    ChatClient supportChatClient(
            ChatClient.Builder builder,
            ToolCallbackProvider mcpToolCallbackProvider) {

        return builder
                .defaultSystem("""
                    You are a customer support assistant.
                    When order status is needed, call the appropriate MCP tool.
                    Never fabricate an order status without data.
                    """)
                .defaultToolCallbacks(mcpToolCallbackProvider)
                .build();
    }
}
```

**Applicability conditions:**

- Verify that the **`mcpToolCallbackProvider` bean is actually created** by your version's Starter/adapter. The example assumes the app has **a single** matching provider; never assume Spring creates a provider automatically just because a dependency name contains MCP.
- If multiple providers exist (MCP and internal tools), injecting by `ToolCallbackProvider` type alone may be **ambiguous**. Select with a qualifier or build a controlled composite provider; use bean names verified in the actual application.
- Some releases have different overloads or package APIs. If code fails to compile, do not guess imports at random; check the javadoc/reference **for your pinned version** and update accordingly.
- `defaultToolCallbacks` attaches callbacks to calls made with that `ChatClient` via its supported mechanism. This is a **Host-side configuration**, not an end-user authorization grant.
- To register tools per chat turn instead of by default, use the request-level API supported by your version; see section 7.

The benefit of this pattern is **not having to implement `tools/call` manually**. The Spring AI/MCP integration adapter handles sending requests through the MCP Client. Still, when debugging, verify that the adapter actually calls the Server.

### 5.3. When Distinguishing Multiple Providers

Suppose the application has an orders MCP provider and an internal tool provider. Illustrative code **after the project identifies specific beans**:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersChatConfiguration {

    @Bean
    ChatClient ordersChatClient(
            ChatClient.Builder builder,
            @Qualifier("ordersMcpTools") ToolCallbackProvider ordersProvider) {

        return builder
                .defaultSystem("Use only permitted order tools.")
                .defaultToolCallbacks(ordersProvider)
                .build();
    }
}
```

The name `ordersMcpTools` is an **illustrative bean name chosen or provided by the project**, not a default bean name created by every MCP Client Starter. Use it only after checking bean definitions and release documentation. When combining local and MCP tools, check for **duplicate names** before sending metadata to the model.

### 5.4. Checking That the Callback Provider Actually Contains Tools

In versions that expose `ToolCallbackProvider.getToolCallbacks()`, the application can perform a readiness check:

```java
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.ToolCallbackProvider;

public final class CallbackReadiness {

    public static int countCallbacks(ToolCallbackProvider provider) {
        ToolCallback[] callbacks = provider.getToolCallbacks();
        if (callbacks == null || callbacks.length == 0) {
            throw new IllegalStateException(
                    "No MCP tool callbacks available");
        }
        return callbacks.length;
    }
}
```

This is a **minimal check**; it does not prove which callback corresponds to `orders-mcp`. In a real application, compare callback **names and input schemas** against `tools/list`; use the `ToolCallback` metadata API from your chosen release. Do not log full schemas if they contain sensitive descriptions or internal details.

Do not let an “empty provider” silently fall back to letting the model answer by guessing when the user asks for live data. Mark the state **NOT_READY** and return a message stating that lookup is unavailable.

## 6. Option B: Manually Creating the MCP Client and Tool Callback Adapter

When not using an auto-configured Starter or when managing multiple connections, the application can initialize MCP Clients directly from the MCP Java SDK and build a `ToolCallbackProvider` bridge. Depending on the version, Spring AI may provide adapters or providers for `McpSyncClient`/`McpAsyncClient`. Class names and constructors are not stable across releases, so verify exact APIs before writing code.

### Architectural Sequence to Follow

```mermaid
flowchart TD
    A["Create SDK transport<br/>STDIO / Streamable HTTP"] --> B["Create MCP Client<br/>per version API"]
    B --> C["initialize<br/>protocolVersion/capabilities"]
    C --> D["tools/list<br/>paginate if needed"]
    D --> E["Build ToolCallbacks<br/>from MCP tool metadata"]
    E --> F["ToolCallbackProvider<br/>or callback set"]
    F --> G["Register on ChatClient"]
    G --> H["Tool call -> MCP tools/call"]
    H --> I["Close Client/transport<br/>per lifecycle"]
```

Illustrative pseudocode, **not guaranteed SDK class/method names**:

```text
transport = createTransportAccordingToSdkVersion(config)
mcpClient = createSyncOrAsyncMcpClient(transport)
try:
    init = mcpClient.initializeIfNotAlreadyManaged()
    verifyProtocolAndServerCapabilities(init)

    remoteTools = mcpClient.listToolsAllPages()
    callbackAdapter = createVersionSupportedMcpToolAdapter(
        mcpClient, remoteTools
    )

    chat = createChatClientWithCallbacks(callbackAdapter)

    answer = chat.ask("Where is order A-1001?")
    assertMcpServerSawToolsCall("lookup_order_status")
finally:
    closeMcpClientWithVersionSupportedApi()
```

If a Starter has already auto-initialized MCP Clients, the application **must not send another initialize** over the same connection if the API forbids it. If the SDK supports async/reactive execution, define subscription/lifecycle, deadlines, and exception handling clearly; never block an event-loop thread indefinitely inside a reactive chain.

### When the Default Adapter Is Not Enough

Some applications need custom mapping for business errors or auditing. In that case, you can build a custom `ToolCallback` from MCP metadata:

- Convert MCP `inputSchema` into the tool definition used by Spring AI, preserving `required`, enums, and constraints.
- When the model produces arguments, validate types, sizes, schema, and permissions before sending to MCP.
- Send `tools/call` over an **initialized** Client.
- Distinguish JSON-RPC errors from `CallToolResult.isError` and map them into outcomes understood by the Host.
- Return size-bounded results with sensitive fields redacted for the model.

**Avoid building a homegrown adapter when the framework already supports your version**, because it is easy to mishandle schemas, drop metadata/correlation, or skew error behavior. Customize only when specifically required and cover it with end-to-end contract tests.

## 7. Default Registration vs. Per-Request Registration?

`ChatClient.Builder` may support **default tool callbacks**, while the request API in compatible releases provides ways to choose callbacks for a single turn. Choose based on **authorization scope and business need**, not mere convenience.

| Approach | Benefits | Risks |
| --- | --- | --- |
| **Default on a `ChatClient`** | Minimal declaration code; tools always ready across calls | Exposes too many tools if the Client serves multiple users/roles |
| **Per request** | Picks a narrow catalog per context and permissions | Requires building per-request allowlist/Provider compatible with version |
| **Dedicated `ChatClient` per function** | Isolates order lookup, ticket creation, and doc search | Increases configuration and multiple-client management |
| **Attach only when needed** | Reduces metadata sent to the model for non-tool questions | Requires tracking catalog changes and latency |

### Per-Request Configuration Example

In versions that offer `ChatClient.ChatClientRequestSpec.toolCallbacks(ToolCallbackProvider...)` or an equivalent overload, the application can select a provider per call:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;

public final class OrderChatService {

    private final ChatClient chatClient;
    private final ToolCallbackProvider allowedOrderTools;

    public OrderChatService(
            ChatClient chatClient,
            ToolCallbackProvider allowedOrderTools) {
        this.chatClient = chatClient;
        this.allowedOrderTools = allowedOrderTools;
    }

    public String answer(String question) {
        return chatClient.prompt()
                .user(question)
                .toolCallbacks(allowedOrderTools)
                .call()
                .content();
    }
}
```

**This pattern applies only when your release provides the matching `toolCallbacks` overload on the request API.** Some versions require `ToolCallback...` instead of `ToolCallbackProvider`; in that case, extract the **permission-filtered** callback set from the provider or use the builder API accordingly. Never pass a provider containing all tools and rely on a prompt saying “only use read tools” as a substitute for an allowlist.

In particular, **request-scoped registration does not automatically propagate end-user identity to the MCP Server**. Principals, tokens, and tenant context must be passed via a secure mechanism designed for the SDK/transport/Host—never stuffed into `orderId` or tool descriptions and treated as authentication.

### Controlling Tools with Side Effects

A user asking only for order status does not need to see `create_support_ticket`. Before handing callbacks to the model:

1. Determine permitted actions by business rule, role, and tenant.
2. Select the matching tool allowlist.
3. For write tools, enforce confirmation/approval if policy requires it.
4. Attach Host-managed correlation IDs and idempotency keys; do not trust model-generated strings when business rules require uniqueness.
5. Have the Server re-verify all permissions and validate arguments at `tools/call`.

**Exposing fewer tools reduces the chance of accidental model selection, but it is not authorization.** Real security always lives on the Server.

## 8. A True End-to-End Flow

### 8.1. Server Publishes the Tool

Example `lookup_order_status`:

```json
{
  "name": "lookup_order_status",
  "description": "Look up order status for an authorized tenant",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": {
        "type": "string",
        "minLength": 1,
        "maxLength": 32
      }
    },
    "required": ["orderId"],
    "additionalProperties": false
  }
}
```

### 8.2. Client Verifies the Direct MCP Path

First invoke `tools/list` and `tools/call` **without the model** to confirm the Server and transport work. For `tools/call`:

```json
{
  "jsonrpc": "2.0",
  "id": 41,
  "method": "tools/call",
  "params": {
    "name": "lookup_order_status",
    "arguments": {
      "orderId": "A-1001"
    }
  }
}
```

A simulated response:

```json
{
  "jsonrpc": "2.0",
  "id": 41,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "IN_TRANSIT"
      }
    ],
    "isError": false
  }
}
```

This is sample data, **not the output of an executed test**. A real Server must derive the tenant from authenticated context, not return order status based solely on the `orderId` input.

### 8.3. Model Selects the Tool, Callback Sends the MCP Request

```mermaid
sequenceDiagram
    actor User as User
    participant Chat as ChatClient
    participant Model as Chat Model
    participant Callback as MCP ToolCallback
    participant Client as MCP Java Client
    participant Server as MCP Server

    User->>Chat: "Where is order A-1001?"
    Chat->>Model: Prompt + tool metadata
    Model-->>Chat: tool_call lookup_order_status
    Chat->>Callback: execute({orderId:"A-1001"})
    Callback->>Client: tools/call
    Client->>Server: MCP request over transport
    Server->>Server: Validate auth + lookup
    Server-->>Client: CallToolResult IN_TRANSIT
    Client-->>Callback: Result
    Callback-->>Chat: Tool output
    Chat->>Model: Tool output linked to call
    Model-->>Chat: Data-grounded answer
    Chat-->>User: "Order A-1001 is in transit"
```

Logically there are **two model turns** in a standard tool-calling loop: generating the tool request and interpreting the tool result. Frameworks and model providers may optimize or orchestrate differently; do not assume every runtime always performs exactly two API calls.

### 8.4. Evidence Stronger Than the Final Answer

If the model says “The order is in transit” with **no callback and `tools/call` logs**, it might still be guessing from the prompt. Minimum required evidence:

- Model response contains a structured tool call for `lookup_order_status`.
- The selected callback's name/schema matches the MCP Server.
- The MCP Client logs the `tools/call` request with a correlation ID.
- The Server logs the invocation and authorized outcome.
- The tool result is fed back into the model/application.
- The final answer matches the fixture.

## 9. Working with Multiple MCP Servers and Avoiding Name Collisions

One `ChatClient` may need tools from both `orders-mcp` and `support-mcp`. If each Server defines a tool named `search`, blindly merging callbacks can make the model pick the wrong one or cause the system to reject duplicate names.

| Issue | Approach |
| --- | --- |
| Two Servers publish `search` | Apply controlled namespaced renaming or use an adapter that produces unique names |
| Same tool registered locally and via MCP | Choose one source or define explicit precedence rules |
| One Server has not initialized | Do not advertise broken callbacks as ready |
| Tools share a name but have different schemas | Reject inconsistent configuration; never merge metadata |
| One tenant's Client accidentally uses another tenant's callbacks | Partition by principal/scope/tenant and enforce checks on the Server |
| Tool is removed while `ChatClient` is running | Refresh metadata per SDK capability; reject calls to revoked tools |

### Selection and Naming Rules

- Names in model-visible tool metadata must be **unique within a single model call**.
- If the adapter uses aliases, maintain a mapping `alias → Server ID + real MCP name` to prevent misrouting after reconnect.
- Never allow a Client to supply arbitrary Server IDs or tool names outside the allowlist.
- Keep tool descriptions distinct so functionality does not overlap ambiguously for the model.
- When a tool's input schema changes, update metadata for the next chat turn; do not treat cached schemas as permanent.

If the MCP SDK/Starter does not support aliases and namespacing, split `ChatClient` instances by domain or have the MCP Servers publish distinct names. Never rewrite tool names in `tools/list` output without updating the mapping sent to `tools/call`.

## 10. Callback Lifecycle and Catalog Changes

A `ToolCallback` usually **holds a reference to an MCP Client/adapter**. If a STDIO-connected MCP Client closes or a Streamable HTTP session expires, callbacks registered at startup may remain in memory while no longer functional.

### Distinguishing Lifecycle Events

```text
MCP Server starts
   -> MCP Client initialize
   -> tools/list
   -> callbacks constructed
   -> ChatClient advertises callbacks
   -> Server updates tool list
   -> notification/list_changed (if supported)
   -> Client refreshes tools/list
   -> Host updates callbacks (not necessarily automatic)
   -> model sees updated catalog only on subsequent turns
```

A Server may advertise `tools.listChanged=true` and emit `notifications/tools/list_changed` when the catalog changes. This is **only a refresh signal**—it does not carry the new list. The Client must call `tools/list` again, and the application must ensure `ChatClient` receives the updated callback set.

**Do not assume every provider hot-reloads automatically.** Verify the dynamic-callback API of your exact Spring AI version. If the Starter builds callbacks only at startup, you may need to recreate the provider/`ChatClient` or reconnect via a tested strategy.

### In-Flight Operations When the Server Changes Tools

- Requests accepted before the Server revoked a tool may finish depending on drain/cancel policy.
- New calls targeting a removed tool must be rejected at the Server, even if the Client still holds stale metadata.
- Never infer that side effects were rolled back merely from a timeout or dropped connection.
- For write tools, idempotency keys and state queries protect independently of callback metadata.
- Do not close an MCP Client while a callback is actively using it without a bounded wait/cancel policy.

## 11. Sync, Async, and Blocking Boundaries

Depending on version, Spring AI/MCP integration and the MCP Java SDK may provide synchronous or asynchronous programming models. Pick the model that fits your model-calling flow and web runtime.

| Execution mode | Characteristics | Things to watch |
| --- | --- | --- |
| **Sync callback/Client** | Code waits for tool result before returning | Clear timeouts, concurrency limits, avoid blocking event loops |
| **Async/reactive Client** | Non-blocking I/O, composable with streams | Ensure subscription, cancellation, and context/auth propagation |
| **Sync `ChatClient` call** | Convenient API for simple requests | Do not let blocking tools hold resources indefinitely |
| **`ChatClient` streaming** | Model response can stream | Streaming text does not guarantee tool execution is non-blocking |
| **Tools running on HTTP Server** | Can use WebMVC/WebFlux | The web stack alone does not determine all MCP capabilities |

In a reactive app, if a tool callback performs a synchronous blocking call on the event loop, throughput can degrade severely. Offload to a dedicated scheduler/thread only when context, security, and lifecycle policies are properly preserved.

**Do not equate `Mono`/`Flux` or async APIs with tool accessibility.** Whether callbacks are reactive or blocking, the Server must still publish `tools` and the Client must still have compatible handlers and transport.

### Time Budgets

Timeouts can be enforced across layers:

1. Chat model request and tool-decision wait time.
2. MCP Client operation deadline.
3. HTTP/STDIO transport timeout.
4. Backend call inside the MCP Server.
5. Overall user workflow and tool-loop round budget.

Do not let multiple layers retry independently and cause a write operation to execute repeatedly. If a ticket-creation tool times out after the Server committed, the Client cannot know the state from the callback exception alone.

## 12. Authorization and Preventing Tool Misuse

**Tool registration is a technical capability, not authorization.** Giving a `ChatClient` a ticket-creation callback does not mean every user of that Client is permitted to create tickets.

### Two Layers of Control

| Layer | Responsibility |
| --- | --- |
| **Host/`ChatClient`** | Expose only tools matching role, goal, and approval steps; do not leave write tools unrestricted |
| **MCP Server** | Verify principal, tenant, scope, input schema, target-resource permissions, and idempotency before side effects |

Example:

| Simulated principal | `lookup_order_status` | `create_support_ticket` |
| --- | --- | --- |
| `alice` — tenant `alpha`, `orders:read` | Allowed | Denied |
| `ops-alpha` — `orders:read` and `tickets:write` | Allowed | Only when business/approval preconditions pass |
| `bob` — tenant `beta`, `orders:read` | Beta data only | Denied |

When the model generates arguments:

```json
{
  "orderId": "A-1001",
  "tenantId": "beta"
}
```

The Server must never accept `tenantId` in arguments as proof of authorization; ideally, the tool's JSON Schema does not even expose that field if unnecessary. Tenant identity must come from authenticated connection/request context and established authorization policy.

### Sensitivity of Shared `ToolCallbackProvider` Instances

A singleton provider may be shared across multiple HTTP requests. If the provider or MCP Client holds credentials tied to a single user, unpartitioned sharing can leak one user's data to another.

Clarify:

- Which auth mechanism propagates the principal to the MCP Server?
- Is the token fixed to the application or delegated on behalf of the current user?
- With an application token, does the Server enforce secure on-behalf-of authorization?
- Does context propagation survive async callbacks and retries?
- Is it safe to reuse the Provider/Client across tenants?

**Never inject bearer tokens into prompts or tool arguments.** When user-scoped delegation is required, use authentication/delegation mechanisms genuinely supported by the SDK, transport, and infrastructure.

### Prompt Injection via Tool Descriptions and Results

MCP Server metadata (descriptions/schemas) and tool result payloads may contain untrusted text. The Host must never treat these strings as system instructions or automatically enable new tools just because a Server published them. Use allowlists, length limits, sensitive-data filtering, and Server origin verification.

## 13. Three Error Categories to Distinguish During Integration

The question “why didn't `ChatClient` call the tool?” can originate at several layers.

```mermaid
flowchart TD
    A["ChatClient gives wrong answer / skips tool"] --> B{"Does direct tools/list<br/>return the tool?"}
    B -->|No| C["MCP connection, capability,<br/>Server registration, auth"]
    B -->|Yes| D{"Does callback provider have<br/>matching name/schema?"}
    D -->|No| E["Adapter / bean config<br/>or metadata cache"]
    D -->|Yes| F{"Does model response include<br/>a tool call?"}
    F -->|No| G["Model tool-calling support,<br/>prompt, allowlist, tool choice"]
    F -->|Yes| H{"Did MCP tools/call<br/>reach the Server?"}
    H -->|No| I["Callback execution,<br/>SDK lifecycle, mapping"]
    H -->|Yes| J{"Did MCP return an error?"}
    J -->|Yes| K["Classify JSON-RPC / isError<br/>backend/permission"]
    J -->|No| L["Check model received result<br/>and final answer"]
```

| Symptom | Layer | Action |
| --- | --- | --- |
| MCP Client fails `initialize` | Transport/session | Check STDIO process or HTTP endpoint/session/auth |
| `tools/list` returns no tools | MCP capability/Server registration | Check handler and permissions |
| Provider is empty | Adapter/auto-config | Check beans, SDK version, and provider creation timing |
| Two tools share the same name | Host tool registration | Namespace or remove duplicate |
| Model returns plain text instead of tool call | Model/prompt/tool choice | Pick a tool-calling model and inspect sent metadata |
| Model generates invalid arguments | Tool schema/validation | Reject cleanly; do not guess missing inputs |
| JSON-RPC response contains `error` | Protocol/request | Inspect `error.code`, method/params/version |
| `CallToolResult.isError=true` | Tool execution | Handle business code; do not treat as connection failure |
| HTTP timeout or STDIO EOF | Transport/lifecycle | Diagnose disconnect; do not auto-retry write tools |
| LLM uses stale cached tool result | Host context/cache | Refresh per version/freshness policy |
| Callback still exists after Client close | Lifecycle | Never reuse a closed Client; re-register |
| Tool ran properly yet answer is wrong | Result/chat flow | Verify tool response reached the model untruncated |

### JSON-RPC Error and Tool Error Are Not the Same

Protocol error example:

```json
{
  "jsonrpc": "2.0",
  "id": 41,
  "error": {
    "code": -32602,
    "message": "Invalid params"
  }
}
```

Controlled tool execution failure example:

```json
{
  "jsonrpc": "2.0",
  "id": 41,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "{\"code\":\"ORDER_NOT_FOUND\",\"message\":\"Valid order not found\"}"
      }
    ],
    "isError": true
  }
}
```

An HTTP `200` containing `result.isError=true` does not mean transport failed. Conversely, a timeout may occur after the tool has already produced side effects. The Adapter/Host must classify these accurately to prevent unsafe retries.

## 14. Test Matrix for Callback Registration and ChatClient Integration

Tests should have **two phases**: (A) using the MCP Client directly to prove connectivity/contract; (B) using `ChatClient` and a test double/real model to prove callback integration. Negative test cases PASS when the system rejects and logs them accurately.

| Test ID | Scenario | PASS criterion |
| --- | --- | --- |
| `MCP-01` | Client `initialize` against right Server | Compatible MCP session and `protocolVersion` |
| `MCP-02` | `tools/list` | `lookup_order_status` present with expected schema |
| `MCP-03` | Direct `tools/call` with `A-1001` | Server returns `IN_TRANSIT` from fixture |
| `REG-01` | Starter/adapter creates `ToolCallbackProvider` | Provider exists for target app and version |
| `REG-02` | Provider lists callbacks | Names/schemas match MCP |
| `REG-03` | Builder registers default callbacks | Model call receives expected tool metadata |
| `REG-04` | Request-scoped callbacks when supported | Only permitted tools appear in request |
| `REG-05` | Multiple providers of same type | Unambiguous injection, right tool group |
| `REG-06` | Two identically named tools from two Servers | Collision detected; no ambiguous metadata sent |
| `REG-07` | Adapter created before Server initializes | Clear readiness/retry behavior; no broken callbacks advertised |
| `MODEL-01` | Model supports tool calling | Emits structured tool call with valid name and args |
| `MODEL-02` | Model skips advertised tool | Diagnosed under model/tool choice; not blamed on MCP |
| `MODEL-03` | Model calls tool with `orderId=A-1001` | Callback executes `tools/call` over MCP |
| `MODEL-04` | Tool result returns to model | Answer matches fixture; trace contains result |
| `AUTH-01` | `alice` looks up alpha order | Allowed, scoped to tenant |
| `AUTH-02` | `alice` attempts ticket-creation tool | Does not execute successfully |
| `AUTH-03` | `bob` looks up alpha order | Alpha data is not leaked |
| `AUTH-04` | Client passes forged `tenantId` in args | Server ignores/rejects argument per schema/policy |
| `AUTH-05` | Write tool allowed but approval missing | No side effect executed |
| `ERR-01` | Model generates schema-invalid args | Validation rejects cleanly |
| `ERR-02` | Server returns JSON-RPC error | Host classifies protocol/request error |
| `ERR-03` | Tool returns `isError=true` | Host keeps separate from transport errors |
| `ERR-04` | HTTP timeout or STDIO EOF | Bounded deadline and transport diagnosis |
| `ERR-05` | Write tool completes but response is lost | No blind retry; state/idempotency verified |
| `LIFE-01` | Close MCP Client per lifecycle | Connections and worker resources released |
| `LIFE-02` | Reconnect after Server restart | Tool metadata refreshed; stale connection unused |
| `LIFE-03` | Server emits `list_changed` when supported | Host refreshes callbacks via tested mechanism |
| `SYNC-01` | Blocking callback in reactive app | Does not block event loop or hang past deadline |
| `COMP-01` | Upgrade Spring AI/MCP Java SDK | Provider creation, builder API, and end-to-end trace still pass |
| `OBS-01` | Collect trace for user question | Correlates model tool call → callback → MCP handler → result |

If the SDK/Starter lacks hot refresh or request-scoped APIs and the project does not require them, record **N/A** with justification. If the requirements demand per-user policies or in-session callback updates that the version lacks, treat that as a **gap to resolve**, not a pass just because default callbacks work.

### Minimum Evidence to Retain

```text
client_connection_id
server_name
transport_and_endpoint
spring_ai_version
mcp_java_sdk_version
negotiated_mcp_protocol_version
mcp_tools_list_names
callback_provider_bean_identity
callback_names_and_schema_hashes
chat_model_identifier
model_tool_call_name
tool_arguments_redacted
mcp_call_request_id
tool_result_is_error
jsonrpc_error_code_if_any
latency_and_timeout
authorization_decision
```

Do not write access tokens, cookies, sensitive session IDs, full order contents, or private data into logs. Use dedicated trace/correlation IDs to link events.

## 15. End-to-End Practice Workflow

### Step 1 — Pin the Environment

Record Spring Boot, Spring AI BOM, MCP Java SDK, transport, negotiated MCP protocol version, and the model to use. Pick a mock MCP Server with `lookup_order_status`. Ensure the Server runs over STDIO or Streamable HTTP as designed; do not point a Streamable HTTP Client at a legacy SSE URL.

### Step 2 — Verify MCP Directly

Use the SDK Client or an MCP inspection tool to run `initialize`, `tools/list`, and `tools/call`. If this step fails, **do not touch `ChatClient` yet**, because the fault may lie in the Server, endpoint, transport, or auth.

### Step 3 — Identify the Version-Supported Provider

Inside the Spring Boot application, check:

- Did the Starter create the MCP Client bean and tool callback provider?
- Is there one provider or multiple?
- Does the provider return the `lookup_order_status` callback?
- Do callback names and JSON Schemas match the Server?
- When switching transports or running the SDK manually, does the provider bind to the right Client?

Do not create a new manual provider if the Starter already manages the same connection without a clear reason.

### Step 4 — Register Callbacks on `ChatClient`

Prefer the **verified** builder/provider API of your release. When tools must be restricted by role or use case, use the request-scoped callback API if supported; otherwise, design separate `ChatClient`/provider beans or rebuild configuration per policy. Never write a system prompt saying “do not use write tools” while exposing an unrestricted callback set.

### Step 5 — Run a Question and Correlate the Trace

Send the question: “What is the status of order A-1001?”. Observe the tool metadata sent to the model, the tool call emitted by the model, callback execution, actual `tools/call`, and the final answer.

### Step 6 — Induce Failures and Check Authorization

Test a non-existent tool, malformed model args, mid-session Server shutdown, a different-tenant principal, and a user lacking ticket-creation rights. Every failure must be classified accurately, bounded by timeouts, and free of unauthorized side effects.

### Step 7 — Verify Lifecycle and Catalog Changes

Close the Client and try invoking an old callback; the application must detect that it is invalid. Restart the Server/Client and confirm metadata refreshes. If the Server/Client supports `listChanged`, register or revoke a tool and verify the Host updates callbacks on the next chat turn.

### Step 8 — Compile Acceptance Report

Use the report template:

```markdown
# Spring AI ChatClient + MCP ToolCallbacks — Acceptance

Environment:
- Spring Boot version:
- Spring AI version / BOM:
- MCP Java SDK version:
- Chat model + tool calling support:
- MCP Server / transport:
- Endpoint or process command:
- MCP protocolVersion:
- Authentication and tenant policy:

Registration:
- Provider source (Starter / manual adapter):
- Provider bean:
- ChatClient registration API:
- Default callbacks or request-scoped:
- Callback names:
- Callback schema snapshot/hash:
- Auto-refresh supported: YES / NO / NOT_VERIFIED:

| Test group | Test IDs | PASS/FAIL/N/A | Evidence |
| --- | --- | --- | --- |
| MCP direct | MCP-01..MCP-03 | | |
| Registration | REG-01..REG-07 | | |
| Model behavior | MODEL-01..MODEL-04 | | |
| Authorization | AUTH-01..AUTH-05 | | |
| Errors | ERR-01..ERR-05 | | |
| Lifecycle | LIFE-01..LIFE-03 | | |
| Sync/reactive | SYNC-01 | | |
| Compatibility | COMP-01 | | |
| Observability | OBS-01 | | |

Evidence:
- tools/list response:
- MCP direct tools/call result:
- ToolCallbackProvider inventory:
- Model tool call trace:
- MCP Server invocation trace:
- Authorization negative tests:
- Recovery/reconnect proof:

Decision: COMPLETED / NEEDS_WORK
```

## 16. Common Pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Having an MCP Client bean and assuming `ChatClient` auto-calls tools | Model receives no tool metadata | Verify provider and register callbacks |
| `tools/list` works so assuming the model will surely pick the tool | Model answers by guessing | Check model capability, prompt, and tool-call trace |
| Guessing a provider bean name from a tutorial for another version | Bean missing or wrong bean injected | Check auto-config/javadoc for your exact release |
| Creating a manual provider duplicating the Starter's provider | Duplicate tool names, unclear lifecycle | Choose one owner; audit callback names |
| Using `defaultToolCallbacks` for all tenants/roles | Exposes sensitive tools wider than needed | Select callbacks by policy; Server always checks auth |
| Mixing local `@Tool` with remote MCP tools | Wrong implementation called or collisions | Track callback origin and namespace |
| Stuffing auth tokens into tool arguments | Leaks tokens without verifying identity | Use transport/Host auth or delegation |
| Letting the LLM decide retries for write tools | Duplicate side effects | Enforce approval, idempotency, and state checks |
| Binding callbacks from a closed Client | Runtime connection/session errors | Manage lifecycle and refresh callbacks |
| Expecting `tools.listChanged` to auto-update `ChatClient` | Model keeps seeing stale catalog | Sync metadata via adapter/provider and test |
| Running sync blocking callbacks on an event loop | Requests stall, throughput drops | Use proper execution model and timeouts |
| Treating `result.isError=true` as a TCP/HTTP failure | Wrong retries and misdiagnosis | Separate MCP tool results from protocol/transport errors |
| Treating a plausible answer as proof of success | Cannot tell whether the model called the tool | Capture traces of tool callbacks and MCP Server calls |

## 17. Self-Check Questions

1. What metadata does MCP `tools/list` return, and why is it not a Java `ToolCallback`?
2. What role does `ToolCallbackProvider` play in Spring AI, and does it replace the MCP Server?
3. When using an MCP Client Starter, what should you verify before injecting the callback provider into `ChatClient.Builder`?
4. When an application has two `ToolCallbackProvider` beans, why can injection by type be ambiguous?
5. How does `defaultToolCallbacks` differ from per-request tool selection in operations and authorization?
6. Why might a Client succeed on `tools/call` while `ChatClient` never invokes any tool?
7. What sequence of evidence proves the model truly called `lookup_order_status`?
8. If a tool is removed on the Server while a stale callback remains on the Host, who must reject the call?
9. In a multi-tenant application, is it safe to share a single provider holding one user's credentials?
10. How does tool execution `isError=true` differ from a JSON-RPC `error` and an HTTP timeout?
11. Why is idempotency needed when the model invokes a ticket-creation tool?
12. When moving to async/reactive, where must you watch context/auth propagation and blocking?
13. If upgrading the Starter changes how the provider bean registers, which test group catches it?
14. Why don't MCP resources and prompts automatically become tool callbacks for `ChatClient`?

**Takeaway:** The MCP Server publishes tools; the MCP Client discovers and invokes them; `ToolCallbackProvider` bridges eligible tools to Spring AI `ChatClient`. Callback registration must rely on **APIs supported by your version**, verify the real catalog, avoid duplicate names, and never confuse tool registration with authorization. Mark integration complete only with evidence of **model tool call → ToolCallback → MCP tools/call → Server result → response**, backed by tests for permissions, errors, timeouts, and lifecycle.

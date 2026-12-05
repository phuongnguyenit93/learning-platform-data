# Binding Client Handlers to the Exact Connection Name

> **Chapter:** Request Context and Optional MCP Features  
> **Module:** `SPRING_AI_MCP`  
> **Scope:** When a Spring AI application connects to **multiple MCP Servers**, client-side handlers receiving events/operations from a server must be bound to the **exact named connection**. This lesson focuses on the `clients` attribute of annotations such as `@McpElicitation`, `@McpProgress`, `@McpSampling`, `@McpLogging`, and catalog change handlers, while clarifying limits across protocol revisions, SYNC/ASYNC modes, request context, permissions, and testing.

## Learning Objectives

After this lesson, you can:

1. Identify the **connection name** in `spring.ai.mcp.client.*.connections` and distinguish it from `spring.ai.mcp.client.name`, the server name from the MCP handshake, URLs, Spring bean names, and tool names.
2. Use the **required** `clients` attribute on MCP Client annotations to bind a handler to one or more exact connections.
3. Understand how different handler types process **sampling, elicitation, progress, logging, and tool/resource/prompt list changes**.
4. Choose handlers matching the **legacy/modern protocol** and **SYNC/ASYNC** mode; avoid registering unsupported callbacks.
5. Explain why request context/`ToolContext` does not automatically follow a handler on a shared legacy session, and how the modern protocol binds context per tool call.
6. Distinguish annotation handlers from `McpClientCustomizer`, `ToolCallbackProvider`, and logic inside `ChatClient`.
7. Diagnose ignored handlers, misbound connections, wrong-identity connections, missing events, and data routed to the wrong tenant.
8. Design an integration test with two MCP connections and prove that **only the designated handler** receives the right event type.

## 1. Scenario: Two MCP Servers, Two Business Flows

An assistant application using Spring AI has two MCP connections:

- **`billing`**: an MCP Server for invoice lookups and payment reconciliation; may emit logging/progress over a **legacy** connection.
- **`tickets`**: an MCP Server managing support tickets; uses the **modern protocol** and may ask the user to confirm information via **elicitation**.

The user asks:

> "Check this month's invoice and create a support ticket if there are any unusual charges."

During execution, the two servers can trigger different interactions:

```mermaid
sequenceDiagram
    participant U as User
    participant H as ChatClient / Host
    participant B as MCP Client billing
    participant SB as Billing MCP Server
    participant T as MCP Client tickets
    participant ST as Tickets MCP Server
    H->>B: tools/call(check_invoice)
    B->>SB: MCP request
    SB-->>B: logging / progress
    B->>H: @McpLogging/@McpProgress(clients=billing)
    SB-->>B: CallToolResult
    B-->>H: Invoice result
    H->>T: tools/call(create_ticket)
    T->>ST: MCP request
    ST-->>T: input-required / confirmation needed
    T->>H: @McpElicitation(clients=tickets)
    H->>U: Prompt for confirmation
    U-->>H: Approve / decline
    H->>T: Elicitation result
    T->>ST: Continue call per modern protocol
    ST-->>T: Final result
    T-->>H: Tool result
```

If the billing log handler were bound to `tickets`, or the ticket confirmation form were mistakenly bound to `billing`, the application might miss events, display the wrong UI, or worse, transfer information from one workflow into another context.

**Core rule:** A connection's name is defined by its **configuration key** (e.g., `billing` and `tickets`). Spring AI uses this name to decide which handler serves which connection.

## 2. Five Easily Confused Names That Are Not Equivalent

Suppose the application has the configuration:

```yaml
spring:
  ai:
    mcp:
      client:
        name: support-console-client
        streamable-http:
          connections:
            billing:
              url: http://localhost:8091/mcp
            tickets:
              url: http://localhost:8092
              endpoint: /mcp
              protocol: MODERN
```

| Name/Identifier | Example Value | Meaning | Used for `@McpProgress(clients=...)`? |
|---|---|---|---|
| **Connection name** | `billing` | Key under `connections` | **Yes** |
| **Connection name** | `tickets` | Second key under `connections` | **Yes** |
| Global MCP client name | `support-console-client` | MCP Client application identifier | **No** |
| MCP Server advertised name | `billing-service` (self-reported by server) | Identity exchanged in protocol | **No** |
| HTTP URL/endpoint | `http://localhost:8091/mcp` | Transport address | **No** |
| Spring bean name | `billingHandlers` | Bean name in `ApplicationContext` | **No** |
| MCP tool name | `check_invoice` | Operation called via `tools/call` | **No** |

With `@McpElicitation(clients = "tickets")`, Spring AI looks up the **connection key `tickets`** in configuration—not the URL or tool name.

A change such as renaming the YAML key `tickets` to `helpdesk` is a **handler-binding change**, even if the server URL stays the same. You must update annotations, tests, and any other components referencing the connection name; do not rename it just to look "nicer" on a dashboard.

### 2.1. Treat Connection Names as Configuration Contracts

Use stable, domain-expressive names:

```text
billing
tickets
policy-docs
local-files
```

Avoid names that change dynamically per run, such as `server-1` or port numbers, if annotation source code is statically deployed. If you must rename a key, treat it as a change affecting dependency injection, handler matching, metrics, and permissions.

### 2.2. String Matching Must Be Exact

`"tickets"` is different from `"ticket"` or `"Tickets"`. Do not expect the framework to fix typos, infer from URLs, or auto-lowercase for a handler. Use integration/startup tests to verify mappings rather than merely glancing at annotations in the IDE.

## 3. Configuring Two Connections with Spring AI MCP Client Starter

The example below has one legacy connection and one modern connection, using HTTP transport.

### 3.1. Maven Dependency

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>org.springframework.ai</groupId>
      <artifactId>spring-ai-bom</artifactId>
      <version>${spring-ai.version}</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-client</artifactId>
  </dependency>
</dependencies>
```

This is a **Maven snippet**, not a complete `pom.xml`. Declare real Spring AI, Spring Boot, and Java versions appropriately. Spring AI MCP annotations are integrated through the starter per supported release; do not manually mix MCP Java SDK/annotation modules outside the BOM.

If using WebFlux transport, choose `spring-ai-starter-mcp-client-webflux` per your architecture; do not arbitrarily include both starters without verifying auto-configuration.

### 3.2. Illustrative YAML

```yaml
spring:
  application:
    name: support-console
  ai:
    mcp:
      client:
        enabled: true
        name: support-console-client
        version: 1.0.0
        type: SYNC
        request-timeout: 5s
        annotation-scanner:
          enabled: true
        streamable-http:
          connections:
            billing:
              url: http://localhost:8091/mcp
            tickets:
              url: http://localhost:8092
              endpoint: /mcp
              protocol: MODERN
              client-scope: PER_REQUEST
              listen: true
```

Key points to understand:

- `billing` and `tickets` are the **two connection names** that handler `clients` must reference.
- `billing` does not declare `protocol`, so it uses **LEGACY** in the referenced starter/version; the URL in the example specifies the legacy endpoint directly.
- `tickets` uses **MODERN** per MCP revision 2026-07-28 and configures a separate `endpoint`. With modern, `endpoint` is appended to base `url`, so do not set `url=http://localhost:8092/mcp` together with `endpoint=/mcp` unless you intend a duplicated path.
- `type: SYNC` applies to the MCP Client starter in this application; do not mix SYNC and ASYNC clients in the same starter configuration just because two connections differ.
- `client-scope: PER_REQUEST` is a **modern** mechanism; it does not create per-user sessions for legacy connections.
- `listen: true` enables receiving **modern list-changed events** over the appropriate stream; it does not make legacy sampling/logging appear on modern.
- `annotation-scanner.enabled` enables scanning Spring beans for MCP client handler annotations; current releases may enable it by default, but always verify auto-configuration at startup.
- `request-timeout` bounds **a single MCP exchange**, not the overall `ChatClient`/backend timeout or user confirmation wait time.

**Version check:** URL/endpoint concatenation and modern/legacy behavior differ across versions and transports. Pin your BOM and inspect startup logs/connection diagnostics before concluding an endpoint works.

### 3.3. Same Mechanism for stdio and SSE

If a server runs over stdio:

```yaml
spring:
  ai:
    mcp:
      client:
        stdio:
          connections:
            local-files:
              command: java
              args:
                - -jar
                - /opt/app/local-files-mcp.jar
```

Bind the handler to **`local-files`**:

```java
@McpProgress(clients = "local-files")
public void onLocalFileProgress(ProgressNotification notification) {
    // ...
}
```

For SSE or other starter-supported transports, the principle is identical: the **direct key under `connections`** is the identifier for annotations. Note that stdio typically runs under the same OS/process permissions in a trusted environment; do not assume end users are isolated by session.

## 4. What Is a Handler and What Is It Not?

A **client-side handler** is a method provided by the MCP Client application to handle **server-initiated interactions** or notifications: sampling, elicitation, progress, logging, and catalog change notifications.

It is not the same as:

- **`@Tool`**: a method exposing a **server-side tool**.
- **`@McpTool`** or server resource/prompt handlers: registering **MCP Server-side** capabilities.
- **`ToolCallbackProvider`**: exposes tools discovered by MCP Clients from servers to `ChatClient`.
- **`ChatClient` advisors**: orchestrate the model flow, tool loop, and context.
- **`McpClientCustomizer`**: customizes how each client/transport is constructed; can register handlers, but is not an annotation dispatcher.
- **HTTP controller**: inbound application endpoint, not a mechanism for receiving server notifications.

Responsibility model:

```mermaid
flowchart LR
    C["Spring AI ChatClient"] --> T["ToolCallbackProvider"]
    T --> M["MCP Client / connection: tickets"]
    M <-->|"tools/call"| S["Tickets MCP Server"]
    S -->|"elicitation / progress"| M
    M --> D["@McpElicitation(clients=tickets)<br/>@McpProgress(clients=tickets)"]
    D --> U["UI / Policy service / Audit"]
```

An MCP Server may **never** emit an elicitation request even if the client registered a handler. A handler's existence only represents a **capability**, not a call guaranteed to happen automatically.

## 5. Supported Client Handler Annotations

Spring AI MCP Client Annotations provide the following annotations in supported releases:

| Annotation | Event/Request Type | Direction | Implementation Guidance |
|---|---|---|---|
| `@McpLogging` | Structured logging from server | Server → Client | Sanitized logs, level filtering, no secrets |
| `@McpSampling` | Server asks client to perform model sampling | Server → Client → Server | Host controls model, quota, data, and permissions |
| `@McpElicitation` | Server needs user input/confirmation | Server ⇄ Client | Forms, permissions, confirmation, can decline/cancel |
| `@McpProgress` | Task progress notifications | Server → Client | Correlate by tool/request; never treat as success on its own |
| `@McpToolListChanged` | Tools catalog changed | Server → Client | Refresh tool catalog/callbacks per scope |
| `@McpResourceListChanged` | Resources catalog changed | Server → Client | Invalidate/re-read catalog appropriately |
| `@McpPromptListChanged` | Prompts catalog changed | Server → Client | Refresh UI/template cache per scope |

All client handler annotations in current Spring AI documentation **require `clients`**, for example:

```java
@McpLogging(clients = "billing")
@McpProgress(clients = "billing")
@McpElicitation(clients = "tickets")
@McpToolListChanged(clients = {"billing", "tickets"})
```

The four lines above only **illustrate attribute values**, not four annotations stacked on a single method. Each method must have a signature matching its event type.

### 5.1. One Handler, One Connection

```java
@McpLogging(clients = "billing")
public void onBillingLog(LoggingMessageNotification notification) {
    // Only receives logging from connection "billing".
}
```

### 5.2. One Handler, Multiple Connections

```java
@McpToolListChanged(clients = {"billing", "tickets"})
public void onSharedCatalogChange(List<McpSchema.Tool> tools) {
    // Logic that is genuinely safe and suitable for both connections.
}
```

Use multiple names when the handler applies the **same policy** and does not need to know which specific source emitted the event. If logic requires per-server auditing or tenant/permission scoping, use **two separate handler methods** bound individually to each connection to avoid misprocessing.

### 5.3. Never Treat `clients` as a Wildcard

Never assume `clients = "*"` or omitting `clients` will auto-register for all connections. Spring AI documentation requires specifying connection names explicitly. When adding a new connection, intentionally add its name to the annotation or configure handlers through a controlled customizer mechanism.

## 6. Sample Code: Binding Separate Handlers for `billing` and `tickets`

The following Spring beans demonstrate **routing by connection name**. Imports are omitted to focus on structure; use the MCP SDK/annotation types from your pinned BOM.

### 6.1. `billing`: Logging and Progress

```java
package com.example.support.mcp;

import org.springframework.stereotype.Component;
// Import @McpLogging, @McpProgress, and schema types from your SDK version.

@Component
public class BillingClientHandlers {

    private final BillingEventSink sink;

    public BillingClientHandlers(BillingEventSink sink) {
        this.sink = sink;
    }

    @McpLogging(clients = "billing")
    public void logBilling(LoggingMessageNotification notification) {
        // "data" is server-supplied content and may be sensitive.
        sink.recordLevelAndCode(
            notification.level(), notification.logger());
    }

    @McpProgress(clients = "billing")
    public void progressBilling(ProgressNotification notification) {
        sink.updateProgress(
            notification.progressToken(),
            notification.progress(),
            notification.total());
    }
}
```

`BillingEventSink` is an application abstraction, not a Spring AI built-in. `recordLevelAndCode` in this example intentionally avoids logging raw `notification.data()`. Additional safety checks must be enforced in the sink layer depending on the user/tenant and business sensitivity.

Do not assume `notification.progress()` is always a ratio from 0 to 1. Depending on the event, `progress` is a value relative to `total`; compute a percentage only if a valid `total` exists, avoiding displaying 200% due to unit confusion.

### 6.2. `tickets`: Elicitation and Progress

```java
package com.example.support.mcp;

import org.springframework.stereotype.Component;
// Import @McpElicitation, @McpProgress,
// ElicitRequest/ElicitResult, ProgressNotification.

@Component
public class TicketClientHandlers {

    private final TicketConsentService consent;

    public TicketClientHandlers(TicketConsentService consent) {
        this.consent = consent;
    }

    @McpElicitation(clients = "tickets")
    public ElicitResult askTicketConsent(ElicitRequest request) {
        // In production, verified identity and invocation context are required.
        // Conservative example: if the user cannot be verified, always decline.
        return new ElicitResult(ElicitResult.Action.DECLINE, null);
    }

    @McpProgress(clients = "tickets")
    public void onTicketProgress(ProgressNotification notification) {
        consent.recordNonSensitiveProgress(
            notification.progressToken(), notification.progress());
    }
}
```

This is a **minimal safe handler-registration example**, not a complete ticket-approval UI. To genuinely ask the user, you must identify who is interacting, timeouts, displayed content, the action being confirmed, and input validation; never hardcode `ACCEPT`.

**Distinction:** `@McpElicitation` handles a request for user input; `@McpProgress` receives a one-way notification and does not produce the final success of `tools/call`.

## 7. Why Use the Exact Connection Key Rather Than Server Name?

An MCP Server may advertise metadata:

```json
{
  "serverInfo": {
    "name": "ticket-service",
    "version": "2.0.0"
  }
}
```

Your application can still configure the connection key as `tickets`, or configure multiple connections pointing to the **same server product** with different authentication:

```yaml
spring:
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            tickets-staff:
              url: http://localhost:8092
              endpoint: /mcp
              protocol: MODERN
            tickets-customer:
              url: http://localhost:8092
              endpoint: /mcp
              protocol: MODERN
```

These two connections share the same host/endpoint but **must not default to the same policy**:

```java
@McpElicitation(clients = "tickets-staff")
public ElicitResult askStaff(ElicitRequest request) {
    // Staff workflow; always verify permissions.
    return new ElicitResult(ElicitResult.Action.DECLINE, null);
}

@McpElicitation(clients = "tickets-customer")
public ElicitResult askCustomer(ElicitRequest request) {
    // Dedicated customer workflow; never use staff permissions.
    return new ElicitResult(ElicitResult.Action.DECLINE, null);
}
```

Thus, **connection name is a configuration binding key**, not proof that permissions are isolated. You must verify that credentials, `client-scope`, request context, and server ACLs are genuinely separate. Sharing a transport, token, or cache can still cause cross-privilege leaks.

## 8. Comparing Legacy and Modern for Each Handler

Spring AI 2.1 and the corresponding MCP Java SDK support both **legacy** and **modern MCP 2026-07-28**, but **not every handler runs on both sides**.

| Handler | Legacy Connections | Modern Connections |
|---|---|---|
| `@McpLogging` | Can receive server logging when supported/negotiated | **Not invoked**; modern client does not support logging |
| `@McpSampling` | Can handle server-initiated sampling | **Not invoked**; modern client does not support sampling |
| `@McpElicitation` | Server-initiated request in legacy lifecycle | Used for per-tool-call input-required/multi-round-trip |
| `@McpProgress` | Receives progress notifications by request/progress token | Used for per-tool-call progress |
| `@McpToolListChanged` | Notifications per legacy capability/lifecycle | When connection enables `listen=true` and server notifies |
| `@McpResourceListChanged` | Same, per capability | When `listen=true` and server supports |
| `@McpPromptListChanged` | Same, per capability | When `listen=true` and server supports |

**Critical distinction:** Attaching `@McpSampling(clients = "tickets")` to a modern connection does not turn modern into legacy. Spring AI may warn at startup about a handler that cannot serve that connection; do not "fix" it by renaming it to the server name.

### 8.1. A Legacy Session Can Be Shared Across Multiple Users

In the Spring AI legacy client starter, a connection bean typically uses **a single MCP client/session** created at startup. Server-initiated interactions like sampling and elicitation can arrive over that shared stream **without end-user attribution**.

Therefore, doing this inside a handler is unsafe:

```java
// Anti-pattern: does not guarantee the right user in a shared legacy session.
String actor = SecurityContextHolder.getContext()
        .getAuthentication().getName();
approveFor(actor);
```

This snippet may run on a different thread, lack request context, or pick up an identity unrelated to the tool call that triggered the server request. If you must bind elicitation/sampling to the right user/tenant under legacy, you need **isolated per-user/per-tenant client/session lifecycles** or a designed and verified correlation mechanism; never treat a shared session as a per-user boundary.

### 8.2. Modern Stateless Has No `initialize` Session

In modern MCP, clients can be created per request/actor; the server returns `input-required` when more input is needed, and the client resumes the call with the elicitation result. `@McpElicitation`/`@McpProgress` handlers can be scoped **per tool call**, making it easier to attach `ToolContext`; this still requires passing and validating identity accurately.

## 9. Modern `@McpElicitation` and Per-Tool-Call `ToolContext`

Spring AI now supports modern handler methods accepting an additional `ToolContext` parameter. When `ChatClient` calls a tool via an MCP callback, the host can supply context:

```java
// Spring AI host: supply context for the tool call.
var response = chatClient.prompt()
    .user("Create a support ticket for order DH-42")
    .toolContext(java.util.Map.of(
        "user", authenticatedActorId,
        "tenant", tenantId
    ))
    .call()
    .content();
```

Inside the modern handler:

```java
@Component
public class TicketConsentHandlers {
    private final ConsentUi ui;

    public TicketConsentHandlers(ConsentUi ui) {
        this.ui = ui;
    }

    @McpElicitation(clients = "tickets")
    public ElicitResult confirm(
            ElicitFormRequest request,
            ToolContext toolContext
    ) {
        if (toolContext == null) {
            return ElicitResult.decline();
        }

        Object actor = toolContext.getContext().get("user");
        if (!(actor instanceof String user) || user.isBlank()) {
            return ElicitResult.decline();
        }

        boolean agreed = ui.askUser(user, request.message());
        return agreed
            ? ElicitResult.accept(
                java.util.Map.of("confirmed", true))
            : ElicitResult.decline();
    }
}
```

Pattern based on the modern/legacy interop API in Spring AI 2.1 documentation: `ElicitFormRequest` is the form request, and the handler accepts `ToolContext`. Imports, the `ConsentUi` helper, and actor validation must be implemented according to your release, auth infrastructure, and UI flow.

**Two crucial points:**

1. `ToolContext` can be **`null`** if the request is **not a tool call executed by Spring AI**, such as a modern client invoked directly via the SDK; legacy handlers also lack an equivalent per-tool-call mapping.
2. Entries in `ToolContext` may be converted into `tools/call` `_meta` sent to the MCP Server by the default converter. **Never put tokens, secrets, or private data** into `ToolContext` unless you have decided the server is allowed to see them. You can supply `ToolContextToMcpMetaConverter.noOp()` or a custom converter to minimize outgoing data, while verifying that features like progress correlation still work properly.

### 9.1. Do Not Trust `toolContext.get("user")` Alone as Authentication Proof

`ToolContext` is **orchestration data supplied by the host**, not inherently a principal verified by the security framework. In production:

- Build context from the **authenticated request principal**, not from model text.
- Attach a request/operation ID to verify the exact flow.
- Consider passing an internal key/session ID pointing to an authorized store instead of sending user/tenant info directly to the server.
- On the server, **authorization must still be enforced independently** using bearer credentials, actor, and resource.
- Handlers must never automatically `ACCEPT` a write operation merely because a user string is present.

### 9.2. Threading and Execution Duration

On modern SYNC, the elicitation handler may run on the thread executing the tool, while the progress handler may run on a different thread. Do not rely on unpropagated `ThreadLocal`s and do not block threads indefinitely waiting for users; enforce clear timeouts, cancellation, and state tracking.

## 10. Handler Signatures When `type=SYNC` vs `type=ASYNC`

Spring AI MCP Client starter requires choosing `type=SYNC` or `type=ASYNC` consistently. Handlers must match the execution model:

| Starter Type | Elicitation Handler | Progress/List-Change/Logging Handler | Notes |
|---|---|---|---|
| `SYNC` | Returns `ElicitResult`/equivalent type | Usually `void` | May block threads; requires deadlines |
| `ASYNC` | Returns `Mono<ElicitResult>` or `Mono<StructuredElicitResult<...>>` | `Mono<Void>` | Must complete the `Publisher`; never block the event loop |

Minimal async example with a modern server:

```java
@Component
public class AsyncTicketHandlers {

    @McpProgress(clients = "tickets")
    public reactor.core.publisher.Mono<Void> progress(
            ProgressNotification notification
    ) {
        return reactor.core.publisher.Mono.fromRunnable(
            () -> recordProgressSafely(notification));
    }

    @McpElicitation(clients = "tickets")
    public reactor.core.publisher.Mono<ElicitResult> confirm(
            ElicitRequest request,
            ToolContext toolContext
    ) {
        return askUserAsync(request, toolContext)
            .timeout(java.time.Duration.ofSeconds(30))
            .onErrorReturn(
                new ElicitResult(ElicitResult.Action.CANCEL, null));
    }
}
```

`recordProgressSafely` and `askUserAsync` are application-implemented helpers. In real code, use the **exact request/result types supported by your SDK version** (such as `StructuredElicitResult` for forms). Never define both `AsyncTicketHandlers` and a SYNC `TicketConsentHandlers` bound to `tickets` in the same app if duplicate registrations make handler selection ambiguous.

### 10.1. ASYNC Handlers Do Not Automatically Make Blocking I/O Non-Blocking

A `Mono.fromCallable(() -> blockingDatabaseCall())` running directly on the event loop can still block. If you must call a blocking library, offload it to an appropriate scheduler with timeouts and load limits. Verify identity/context propagation across the scheduler, especially with `ToolContext` and reactive security.

### 10.2. Distinguish Two Failure Modes

- **Handler signature/type mismatch:** may be skipped by the scanner or trigger a startup warning; the server receives no response.
- **Handler ran and failed:** exceptions/`Mono` errors cause failures in the MCP flow; classify them and return a safe fallback—never turn an error into a confirmation of success.

## 11. Precedence Between Annotation Handlers and Client Customizers

Spring AI supports configuration via **MCP client annotations** and via customizer beans for clients/transports. Both can coexist, provided you understand precedence:

1. For tool calls on a **modern connection**, an annotation handler whose `clients` matches the connection **takes precedence** over a handler configured via `McpClientCustomizer<McpClient.SyncBuilder>` for the same callback type.
2. Modern `SyncModernMcpToolCallCustomizer` can be applied **after** annotated handlers are set for a tool call; a per-tool-call customizer **can override** the handler as decided by the application.
3. With `type=ASYNC`, counterparts exist such as `McpClientCustomizer<McpClient.AsyncBuilder>` and `AsyncModernMcpToolCallCustomizer`.
4. Check customizer ordering, client scope, and source/docs for your exact BOM when multiple beans modify the same handler.

**This does not mean "annotations always beat every customizer in every version."** The rule above describes the modern tool-call path in Spring AI 2.1. For legacy, explicitly check the builders/specs and registration mechanics for your version.

### 11.1. Customizers Also Receive the Connection Name

Example from the modern API for per-connection timeouts:

```java
@Bean
McpClientCustomizer<HttpClientMcpTransport.Builder>
    connectionTimeouts() {

    return (connectionName, builder) -> {
        if ("billing".equals(connectionName)) {
            builder.connectTimeout(Duration.ofSeconds(2));
        } else if ("tickets".equals(connectionName)) {
            builder.connectTimeout(Duration.ofSeconds(5));
        }
    };
}
```

This is **transport customization**, not `@McpElicitation` registration. `connectionName` must also match the `billing`/`tickets` keys, illustrating why consistent naming helps across both annotations and customizers.

### 11.2. When Should You Use Annotations?

Use annotations for stable handlers managed as Spring beans:

- Feature-specific logging/progress updates.
- Elicitation for well-defined use cases.
- Per-connection list-change handlers.
- A shared handler across multiple connections with identical policy.

Use customizers when you need deeper control over the client/transport, per-request transport context, timeouts, or when handlers are chosen dynamically per tool/actor. Never use a customizer to bypass authentication and authorization checks.

## 12. List-Change Handlers: Receiving from the Right Source and Updating Caches Properly

These annotations are commonly used to listen for catalog changes:

```java
@McpToolListChanged(clients = "billing")
public void onBillingTools(List<McpSchema.Tool> tools) {
    billingCatalog.markDirtyOrRefresh(tools);
}

@McpResourceListChanged(clients = "policy-docs")
public void onPolicyResources(
        List<McpSchema.Resource> resources) {
    policyCache.invalidateCatalog();
}

@McpPromptListChanged(clients = "tickets")
public void onTicketPrompts(List<McpSchema.Prompt> prompts) {
    ticketPromptCache.markStale();
}
```

`billingCatalog`, `policyCache`, and `ticketPromptCache` are custom application abstractions, not Spring AI built-ins. `policy-docs` in the example must **actually be declared as a connection** to be valid; if your app only has `billing`/`tickets`, replace it with a real name or add the connection. These examples illustrate tasks and isolation, not a runnable class.

### 12.1. Do Not Confuse Notifications with New Content

A list-change notification **does not guarantee** the payload contains full contents or that permissions have been synchronized. You must:

- Verify the server/revision supports the corresponding event.
- Refresh `tools/list`, `resources/list`, or `prompts/list` when required by the contract.
- Key caches by **connection + actor/tenant + capability + version**.
- Never modify `tickets`'s catalog when an event arrives from `billing`.
- Guard against races when a delayed event arrives after a newer refresh.
- Set timeouts on reactive handlers; an uncompleted `Mono` can block processing subsequent events on the modern listen stream.

### 12.2. Modern Requires `listen=true`

Example:

```yaml
spring:
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            tickets:
              url: http://localhost:8092
              endpoint: /mcp
              protocol: MODERN
              listen: true
```

`listen=true` opens the channel for receiving list-change notifications when supported; if not enabled, do not expect `@McpToolListChanged(clients="tickets")` to fire automatically when the server updates tools. The server must also actually emit the protocol notification. Modern connections created through special custom mechanisms may follow different listen rules.

## 13. Logging Handler: Server Data May Be Untrusted

For legacy connections with logging support:

```java
@McpLogging(clients = "billing")
public void onBillingLog(LoggingMessageNotification notice) {
    audit.recordMcpEvent(
        "billing",
        notice.level(),
        sanitizeCode(notice.logger())
    );
}
```

Data from `notice.data()`, `notice.logger()`, or `notice.message` can contain PII, tokens, internal URLs, stack traces, or text produced when a tool processed untrusted data. Never dump raw content into shared dashboards, and never feed server logs into `ChatClient` as **system instructions**.

Never treat a "success" log message as a substitute for `CallToolResult` to confirm a transaction. Logging is observability data, not a business commitment.

**Modern note:** Spring AI modern clients **do not invoke** `@McpLogging`; to audit modern calls, instrument outbound/inbound requests and tool results through appropriate observability/transport controls rather than adding a logging annotation expecting it to fire.

## 14. Sampling Handler: The Client Controls the Model, Not the Server

With the legacy protocol, a server can ask the client to perform LLM sampling. A handler:

```java
@McpSampling(clients = "billing")
public CreateMessageResult onSampling(CreateMessageRequest request) {
    // Check: is the source server permitted to request sampling?
    // Check: content, model, token budget, user, and business policy.
    // Return an appropriate result or decline per the active API/contract.
    return generateOnlyAfterApproval(request);
}
```

`generateOnlyAfterApproval` is an application function, not a built-in Spring AI API. Never automatically call the model for every server request simply because the annotation is registered.

Checklist for sampling:

- Verify the `billing` connection is on the sampling allowlist.
- Bound allowed models, token counts, deadlines, and cost.
- Inspect content for sensitive data and prompt injection.
- Verify whether the user/tenant is authorized to delegate a model request.
- Never let the server arbitrarily alter policy or use client model credentials beyond quota.
- With shared legacy sessions, address the lack of **per-user attribution**; if unresolved, decline or disable sampling.

**Modern note:** Sampling via `@McpSampling` **is not supported** on modern connections per Spring AI 2.1 documentation. Never silently attach a legacy handler to `protocol: MODERN` and assume the server has been granted model access.

## 15. Elicitation Handler: Right Person, Right Action, and Confirmation

Elicitation asks the host/user for additional input when the server needs it to continue an operation. Two important cases exist:

1. **Form elicitation**: needs form fields or confirmation checkboxes.
2. **URL elicitation**: asks the user to visit a URL per protocol-supported flow; carefully check redirects, phishing, and server origin.

With modern, Spring AI can register one handler for forms and one for URLs using **distinct request types**. A handler accepting a general `ElicitRequest` covers both cases, so per modern documentation it must be the sole elicitation handler for the connections it targets.

### 15.1. Request Signatures Must Match the Schema Revision

Per Spring AI documentation:

- A handler using **legacy `McpSchema.ElicitRequest`** can serve modern **forms**, but has limitations with modern **URL elicitation** due to schema differences (`elicitationId`).
- To handle modern URL elicitation, accept the modern `ElicitUrlRequest` or corresponding modern `ElicitRequest` type.
- If a handler cannot serve a declared connection, Spring AI may log a startup warning.

Do not merely swap package imports to "make it compile." Identify which elicitation type the server actually requests and write tests with matching requests.

### 15.2. Never Auto-`ACCEPT` Without Verification

```java
@McpElicitation(clients = "tickets")
public ElicitResult confirm(ElicitFormRequest request,
                           ToolContext context) {
    if (context == null || !authorizedForPrompt(context, request)) {
        return ElicitResult.decline();
    }
    return askActualUserAndValidateReply(context, request);
}
```

This is **policy pseudocode**: `authorizedForPrompt` and `askActualUserAndValidateReply` must be implemented by the application. The model "wanting" to create a ticket or the server "requesting" confirmation **is not equivalent** to user approval.

### 15.3. Timeouts and Repeated Input

A modern tool call may loop through multiple requests for additional input before completing. The host must:

- Cap elicitation rounds, total deadline, and payload size.
- Avoid looping infinitely on the same form.
- Distinguish **ACCEPT**, **DECLINE**, and **CANCEL** semantics accurately.
- Enforce permissions on every tool continuation, not only the first turn.
- Track an operation ID; for write tools, handle idempotency to avoid duplicate side effects.

## 16. Progress Handler: Correlating the Right In-Flight Request

Progress is not just for displaying "80% done." A multi-user host must know **which operation** an event belongs to.

```text
Connection = billing
  progressToken = R-101 → invoice reconciliation request for user A
  progressToken = R-102 → invoice request for user B

Connection = tickets
  progressToken = R-201 → ticket creation request for user C
```

A correlation key should include **connection name + progress token + request/operation context**. Using `progressToken` alone can collide if different servers use identical strings or overlapping token lifecycles. Never maintain a global "last active user" and attribute all progress events to them.

Policy sink example:

```java
record ProgressKey(String connectionName, String token) {}

void acceptBillingProgress(ProgressNotification notification) {
    ProgressKey key = new ProgressKey(
        "billing", notification.progressToken());

    // Look up an operation verified/created by the host.
    // If absent or expired, ignore safely.
    operationProgressStore.recordIfAuthorized(
        key, notification.progress(), notification.total());
}
```

All `operationProgressStore` classes/methods are application design. Never inject raw progress messages into prompts as instructions. With modern, `ToolContext` can help correlate per call when supported by the handler, but only when the host has properly supplied and validated that context.

### 16.1. When `total` Is Missing

Never divide `progress / total` when `total` is null or 0. Display "processing" alongside completed step counts without computing percentages, or use normalized messages after filtering sensitive data.

## 17. Spring Request Context: Handlers Do Not Necessarily Run on the HTTP Request Thread

In Spring Boot, developers often rely on `SecurityContextHolder`, `RequestContextHolder`, or `ThreadLocal` to read the current user. That **is not guaranteed** when callbacks arrive from an MCP Server:

- Legacy server notifications may run on a shared connection thread/scheduler.
- Modern progress handlers may run on a different thread from the caller.
- ASYNC handlers may run on a Reactor scheduler after context switches.
- A legacy MCP session is not an end user's HTTP session.
- Modern `client-scope=PER_REQUEST` creates a client per request resolving tools, yet still requires passing valid identity/context during tool execution.

**Critical mistake:** using the identity of the "most recent HTTP request" to answer an elicitation waiting from an MCP Server. In multi-tenant systems, this can send user A's confirmation prompt to user B.

### 17.1. A Safer Design Approach

1. Authenticate the user at the host's inbound API.
2. Expose only the MCP tool catalog permitted for that request.
3. Attach minimal, secret-free metadata/context to the tool call via supported APIs.
4. When a handler fires, locate the exact operation/user via verified context or a correlation store.
5. If scope cannot be verified, **decline/hide** instead of guessing.
6. On the MCP Server, enforce real authorization on resources/operations.
7. Apply TTL/cleanup when a request completes or cancels; never hold user state in a singleton handler bean.

### 17.2. Identity and Modern `client-scope`

| Modern Scope | Behavior | Suitable Scenario |
|---|---|---|
| `PER_REQUEST` | Dedicated client whenever resolving tools for a request | Multiple users with distinct catalogs/identities |
| `SHARED` | One shared client | Stateless server with a single controlled service identity |
| `CUSTOM` | Application selects clients via custom logic | Per-user/per-tenant reuse with managed lifecycle policies |

For **legacy**, auto-configured MCP clients/sessions are typically shared across all users; if a server is stateful or emits per-user sampling/elicitation, you may need to manage **separate per-user/per-tenant client sessions** yourself. Spring AI does not turn a singleton `McpSyncClient` into a per-user client just because you add the `clients` attribute.

## 18. Distinguishing `@McpToolListChanged` from `ToolCallbackProvider`

Because `SERVICE_NAME=SPRING_AI_MCP` supports `ChatClient` integration, keep these two flows clear:

### 18.1. Tool Execution Flow

```text
MCP Server serves tools/list
 → MCP Client discovers tools
 → Spring AI ToolCallbackProvider
 → ChatClient sends tool definitions to LLM
 → LLM selects tool
 → MCP Client tools/call
 → MCP Server processes request
```

### 18.2. Catalog Change Notification Flow

```text
MCP Server updates tools list
 → list-changed notification (if server/client support it)
 → @McpToolListChanged(clients=connectionName)
 → host updates catalog/cache/UI
 → next ChatClient request resolves updated list
```

`@McpToolListChanged` is **not** a tool handler executing `tools/call`; `ToolCallbackProvider` is **not** a callback listening for progress/logging. Confusing the two produces bugs like "the model has the tool but the handler never runs" or "events arrive yet `ChatClient` never sees new tools."

With modern `PER_REQUEST`, pass the **provider** to `ChatClient` rather than calling `getToolCallbacks()` once at startup and reusing that static array forever. That array could be tied to a client/identity snapshot that becomes invalid after permission or catalog changes.

### 18.3. Tool Name and Connection Name Are Two Separate Namespaces

Suppose server `billing` accidentally exposes a tool named `create_ticket`; matching the tool name `create_ticket` does not mean its elicitation event belongs to connection `tickets`. Handler routing must follow the **originating client connection**, and the host must enforce tool allowlists by approved source.

## 19. Troubleshooting When a Handler Does Not Run

Common scenarios:

| Symptom | Possible Cause | Check / Fix |
|---|---|---|
| `@McpProgress(clients="ticket")` never runs | YAML connection is `tickets` | Fix to exact key |
| Handler declares `clients="support-console-client"` | Confused with global client name | Use the key under `connections` |
| Bean method not detected | `@Component` outside component scan or annotation scanner disabled | Inspect Spring bean definitions and startup logs |
| Elicitation handler not invoked | Server never emitted elicitation, or unsupported revision/type | Build a fixture sending a protocol-compliant request |
| `@McpSampling` never runs on `protocol: MODERN` | Modern does not support sampling | Do not expect callbacks; check startup warnings |
| `@McpLogging` never runs on modern | Modern does not support logging | Use observability mechanisms instead |
| Modern `listChanged` missing | `listen` disabled or server not emitting events | Enable `listen=true`, verify stream and capability |
| Legacy `listChanged` missing | Server does not advertise/send notification | Inspect initialization capabilities and transport |
| SYNC handler in an ASYNC client | Wrong return type/execution model | Use `Mono` and compatible types |
| Modern method only accepts legacy URL request | Schema difference (`elicitationId`) | Use modern request type for URL elicitation |
| Handler overridden by customizer | Tool-call customizer precedence | Check annotation precedence and final effective callback |
| Wrong tenant in progress | Shared session, global user lookup | Correlate by operation + connection + identity |
| UI misses events | Handler runs but sink/cache/UI not wired | Inspect event sink and subscribers separately |
| `ChatClient` tools stay stale | Callback snapshot captured at startup | Use a per-request resolved provider |
| URL changed yet handler still fires | `clients` matches key, not URL | Verify endpoint/identity; not a bug |
| YAML key renamed, handler goes silent | Annotation kept old key | Synchronize config, code, and tests |
| Elicitation hangs | Handler waits indefinitely for user | Add timeout/cancel + explicit decline path |
| Logs leak sensitive data | Dumping raw `notification.data()` | Redact and restrict log levels |

### 19.1. Actionable Diagnostic Sequence

```text
1. Verify key names under *.connections
2. Verify annotation clients match exact names
3. Verify the Spring bean is scanned
4. Verify type=SYNC/ASYNC and handler method signatures
5. Verify LEGACY/MODERN per connection
6. Verify the server emits that event type/capability
7. For modern listChanged: verify listen=true
8. Verify annotation mapping and client customizer precedence
9. Verify ToolContext/correlation/authorization
10. Use a fixture to emit events and measure the exact handler invoked
```

A working connection capable of `tools/call` **does not prove** sampling, progress, or list-change handlers are properly wired. You must test the exact event you expect to observe.

## 20. Testing Two Connections and Preventing Misattribution

Create one `billing` MCP Server fixture and one `tickets` fixture, and run isolated test cases:

| Test Case | Event / Condition | Expected Handler |
|---|---|---|
| 1 | `billing` sends logging | Only `@McpLogging(clients="billing")` |
| 2 | `billing` sends progress token B-17 | Only `billing` progress handler |
| 3 | `tickets` sends progress token T-21 | Only `tickets` progress handler |
| 4 | `tickets` requests form elicitation | Only `tickets` elicitation handler |
| 5 | `billing` attempts an unauthorized ticket-specific form | Never invokes `tickets` handler |
| 6 | Modern `tickets` sends tool-list change with `listen=true` | Tool-list handler bound to `tickets` |
| 7 | Modern `tickets` without `listen` enabled | Change notifications not expected automatically |
| 8 | Modern `tickets` attempts sampling | `@McpSampling` not invoked |
| 9 | Rename `tickets` → `helpdesk` while keeping old annotation | Test intentionally fails to catch mismatch |
| 10 | Two identical progress tokens from two servers | State never collides |
| 11 | Users A/B share host | `ToolContext`/identity never mixed |
| 12 | ASYNC handler fails or hangs in `Mono` | Timeout and safe error handling trigger |

### 20.1. Testing Startup Mapping

A Spring context test should:

1. Load test configuration with **keys `billing` and `tickets`**.
2. Verify annotated beans `BillingClientHandlers` and `TicketClientHandlers` are created.
3. Verify the client annotation scanner is enabled and servers connect with expected revision/type.
4. Check startup diagnostics when an annotation points to a non-existent connection.
5. Ensure strictly one effective handler per event type/connection/elicitation mode per policy.

Asserting only that a bean exists **is insufficient**; a bean can be instantiated while its handler attaches to no connection due to a misspelled name.

### 20.2. Mocking Event Sinks to Prove Isolation

```java
@Test
void billingProgressNeverUpdatesTicketSink() {
    BillingEventSink billingSink = mock(BillingEventSink.class);
    TicketConsentService ticketSink = mock(TicketConsentService.class);

    BillingClientHandlers billing =
        new BillingClientHandlers(billingSink);

    ProgressNotification progress =
        sampleProgress("B-17", 20.0, 100.0);

    billing.progressBilling(progress);

    verify(billingSink).updateProgress("B-17", 20.0, 100.0);
    verifyNoInteractions(ticketSink);
}
```

`sampleProgress` is a **custom test helper**. This test checks logic inside the Java method; **it does not prove `clients` annotation routing works**. You must add true integration tests over the MCP SDK/transport for both connections.

### 20.3. Integration Testing with MCP Server Fixtures

Configure each fixture:

- Legacy `billing` server emitting progress/logging with a known token.
- Modern `tickets` server returning `input-required` asking for confirmation, emitting progress if supported.
- Distinct tool catalogs on each server to tell sources apart.
- Test identities for two distinct users/tenants, without production tokens.
- For `listChanged`, fixture emits events after the host opens the listen stream.

Exact expectation: events from one connection **cause zero side effects on another connection's sink**, and elicitation prompts are shown strictly to the matching authenticated actor/operation. On failure, log request/operation IDs and event category without dumping secrets.

## 21. Hands-On Exercise: Connecting Billing and Customer Support

**Objective:** Use Spring AI MCP Client Starter to integrate two MCP Servers and bind client handlers by exact name, with isolation tests.

### Task A — Configure Connections

1. Configure `billing` using legacy HTTP/stdio matching the mock server.
2. Configure `tickets` using modern Streamable HTTP with `protocol: MODERN`, `client-scope: PER_REQUEST`, and `listen: true`.
3. Set `spring.ai.mcp.client.type: SYNC`.
4. Enable annotation scanning; keep real credentials out of source.
5. Create bean `BillingClientHandlers` for progress and logging on **`billing` only**.
6. Create bean `TicketClientHandlers` for form elicitation and progress on **`tickets` only**.

### Task B — Create a Shared Handler

Add:

```java
@McpToolListChanged(clients = {"billing", "tickets"})
public void markToolsDirty(List<McpSchema.Tool> tools) {
    // Example shared handler recording only a counter metric,
    // without overwriting the entire multi-tenant catalog.
}
```

Explain why **sharing** here makes sense only for non-sensitive metrics; if each server maintains a separate catalog/cache, split into two methods with dedicated routes.

### Task C — Prove Correlation and Safety

1. Use a test authenticated actor when calling `ChatClient`.
2. Pass minimal `ToolContext` to the modern call without putting bearer tokens inside it.
3. Have the `tickets` handler validate context and display confirmation to the exact actor.
4. Test `ToolContext=null` or an unauthorized actor; the handler must decline.
5. Use identical progress token names across both servers; verify UIs do not mix them.
6. Send a log containing a mock token string; verify the event sink redacts it.
7. If a legacy server is shared across users, explain why elicitation cannot yet target the right user without per-user session/correlation.

### Task D — Test Renaming and Protocols

1. Rename key `tickets` to `helpdesk` in the test environment.
2. Keep annotation `clients="tickets"` and confirm tests detect the mismatch.
3. Update the annotation to `helpdesk` and verify routing PASSES.
4. Turn off `listen` on the modern connection; verify the list-change handler is not expected to run.
5. Add `@McpSampling(clients="helpdesk")` and observe startup warning / no events on modern.
6. Switch to `type=ASYNC` in a separate test environment; use matching `Mono` handlers without mixing SYNC.

### Acceptance Criteria

| Item | PASS When |
|---|---|
| Connection naming | `clients` matches connection keys exactly |
| Isolation | Billing events never trigger Ticket handlers and vice versa |
| Elicitation | Modern ticket form binds to the exact actor and supports decline/cancel |
| Progress | Per-operation correlation; no user/token mix-up |
| Protocol compatibility | No expectation of sampling/logging on modern |
| List changed | Received only when supported by server/protocol/listen |
| Sync/async | Handler signatures match starter type |
| Security | No raw tokens in `ToolContext`/logs; server still checks ACLs |
| Tests | Bean-wiring tests and two-connection MCP integration tests exist |
| Operations | Diagnostics exist for name mismatches and unsupported handlers |

## 22. Production Readiness Checklist

- [ ] All handlers declare `clients` with values matching **exact keys** in `*.connections`.
- [ ] Neither global `spring.ai.mcp.client.name`, remote `serverInfo.name`, nor tool names are used instead of connection keys.
- [ ] Spring AI BOM/MCP Java SDK are pinned and legacy vs. modern is distinguished per connection.
- [ ] `@McpSampling`/`@McpLogging` are not expected to run on modern.
- [ ] Modern list-change handlers have `listen=true` and the server actually emits events.
- [ ] `type=SYNC`/`ASYNC` matches handler return types and execution model.
- [ ] No duplicate/ambiguous elicitation handlers exist between general and form/URL-specific signatures.
- [ ] Annotation scanner, Spring bean scope, and package/component scanning are verified.
- [ ] Renaming a connection updates annotations, customizers, metrics, tests, and docs together.
- [ ] Precedence among annotations, customizers, and tool-call customizers is verified if modifying the same callback.
- [ ] Legacy shared sessions are never used as per-user security boundaries.
- [ ] Modern `ToolContext` is populated from the authenticated actor and null-checked.
- [ ] `ToolContext` data forwarded to MCP `_meta` is inspected/redacted per policy.
- [ ] Elicitation never auto-ACCEPTs write operations; timeouts, authorization, and consent are enforced.
- [ ] Legacy sampling enforces model allowlists, token/cost budgets, and data controls.
- [ ] Progress uses a correlation key combining connection and request/operation ID.
- [ ] Logging never pushes raw server data, PII, or secrets into shared systems.
- [ ] List-change never mutates caches belonging to another connection or tenant.
- [ ] `ChatClient` uses a properly scoped `ToolCallbackProvider` without holding stale snapshots.
- [ ] Integration tests emit events from both servers and prove isolation.
- [ ] Tests cover connection mismatch/renaming, missing auth, null `ToolContext`, and unsupported events.
- [ ] Observability records connection name, event type, and reason without exposing sensitive payloads.

## 23. Conclusion

In `SPRING_AI_MCP`, configuring multiple MCP Client connections lets a single `ChatClient` leverage capabilities from multiple servers, but **client-side handlers** for sampling, elicitation, progress, logging, and catalog notifications **do not pick servers by business meaning automatically**. Spring AI relies on the **`clients` attribute matching the exact connection name under `*.connections`**.

A sound system combines three conditions: **(1)** exact connection names; **(2)** event handlers compatible with the protocol revision and SYNC/ASYNC mode; **(3)** request context, permissions, and correlation verified per tool call or session. Specifically, shared legacy sessions do not isolate users automatically, while modern `ToolContext` must be supplied properly and may propagate metadata to the server.

Do not conclude handlers are bound properly just because Spring beans initialize or `ChatClient` invokes tools successfully. Use **MCP Server fixtures** emitting each event type across both connections to verify real routing, timeouts, identity, and rejection paths.

### References

- [Spring AI — MCP Client Annotations](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-annotations-client.html): mandatory `clients` requirement, annotation handler examples, and routing by connection name.
- [Spring AI — MCP Client Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html): multiple named transports, annotation scanner, modern handlers, `ToolContext`, client scope, and customizers.
- [Spring AI — MCP Client Configuration](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html#_configuration_properties): `spring.ai.mcp.client.*` properties per release.
- [Spring AI — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `ToolCallbackProvider`, `toolContext`, and tool-calling lifecycle.
- [Spring AI — MCP Overview](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-overview.html): tools/resources/prompts and MCP client/server roles.
- [MCP Java SDK](https://java.sdk.modelcontextprotocol.io/): legacy/modern clients and event handlers by version.
- [MCP Specification 2025-11-25](https://modelcontextprotocol.io/specification/2025-11-25): legacy notifications and server-initiated requests.
- [MCP Specification 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28): modern stateless protocol, tool-call `input-required`, and change notifications.

**Version note:** This lesson is based on Spring AI 2.1 and the MCP Java SDK supporting modern MCP 2026-07-28. Builder APIs, `ElicitRequest`/`ElicitResult` types, handler registration, and transport rules may differ in Spring AI 1.x/2.0 or other protocol revisions. Illustrative code contains mocked interfaces/services and is not a complete compilable project. Before implementation, pin your BOM and test against the actual events emitted by your real servers.

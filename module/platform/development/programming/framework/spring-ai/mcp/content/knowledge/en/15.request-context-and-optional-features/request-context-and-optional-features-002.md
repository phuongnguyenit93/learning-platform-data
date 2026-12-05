# Handling Logging, Progress, and Catalog Change Notifications with Annotations

## Context and Objectives

In **Spring AI MCP** (`SPRING_AI_MCP`), an MCP Server does more than expose **tools**, **resources**, and **prompts** under unified discovery/call/read contracts. The server and client also exchange **notifications** so the application can observe job progress, receive structured logging messages, and know when the tools/resources/prompts catalog changes.

The **Request Context and Optional MCP Features** chapter focuses on what goes beyond an ordinary `tools/call` invocation: **which information belongs to the current request, which features must be negotiated, how an annotation-declared method can emit notifications, and how the client side must handle them**.

Example: An MCP Server provides the `build_inventory_report` tool. When an MCP Client invokes this tool, the server needs to:

1. Identify the exact request/client session and the authorized actor.
2. Write technical logs using SLF4J **without corrupting the transport**.
3. If the client requests progress updates, send `notifications/progress` with the corresponding **progress token**.
4. Return the final `tools/call` result, even after sending multiple progress notifications.
5. When **actually adding/removing/modifying the tools catalog**, emit `notifications/tools/list_changed` if support was advertised, so the client proactively calls `tools/list` again.

After this lesson, you can:

- Distinguish **Spring logging** from **MCP protocol logging**.
- Understand `logging/setLevel`, `notifications/message`, severity levels, and related capabilities.
- Pass/preserve **request context** and `_meta.progressToken`, and emit `notifications/progress` for the exact request.
- Distinguish **progress events**, **final responses**, and **cancellation**.
- Distinguish **tools/resources/prompts list changed** notifications from resource content updated notifications.
- Organize annotation-driven MCP handlers with Spring AI **without assuming annotations automatically trigger all notifications**.
- Test scenarios involving missing capabilities, concurrent clients, timeouts, reconnects, schema changes, and data leaks.

> **Version/API Note:** `@McpTool` and `@McpToolParam` belong to the **MCP Java SDK** annotation model in versions that support it; they differ from Spring AI Tool Calling's `@Tool`/`@ToolParam`. APIs for obtaining request context, annotation types for event listeners, notification emission method names, and registrars can vary across MCP Java SDK/Spring AI versions. The JSON examples below focus on the **protocol contract**; sections marked **pseudocode** are designs to be mapped to your pinned SDK version, **not directly compilable Java**. Do not assume `@McpProgress`, `@McpLogging`, or list-changed annotations exist without verifying the artifact/API of the version in use.

## 1. The Big Picture: Request, Response, and Notification

MCP uses JSON-RPC to exchange messages. Three common forms:

| Message Type | Has `id`? | Examples | Meaning |
| --- | --- | --- | --- |
| **Request** | Yes | `tools/call`, `logging/setLevel` | Requests processing and awaits a matching response |
| **Response** | Same `id` as the request | `result` or `error` | Completes a request, or returns its error |
| **Notification** | **No** request ID | `notifications/message`, `notifications/progress` | One-way event; does not await a JSON-RPC response |

**A notification does not complete a tool call.** If the server sends `notifications/progress` at 90%, the client must still wait for the **final response** of `tools/call`. Likewise, `notifications/tools/list_changed` does not include the full catalog; the client must re-fetch it with `tools/list`.

~~~mermaid
sequenceDiagram
    participant Client as MCP Client
    participant Server as MCP Server
    participant Tool as Annotated tool/service
    Client->>Server: initialize
    Server-->>Client: capabilities (tools, logging...)
    Client->>Server: tools/call + _meta.progressToken
    Server->>Tool: Bind arguments + request context
    Tool-->>Server: Step 1 completed
    Server-->>Client: notifications/progress
    Tool-->>Server: Step 2 completed
    Server-->>Client: notifications/message (when appropriate)
    Server-->>Client: notifications/progress
    Tool-->>Server: Final result
    Server-->>Client: tools/call result
~~~

In the diagram, events are sent from the server to the **matching client/session** over the MCP channel. Never emit a progress token belonging to tenant A's request onto tenant B's connection.

### 1.1. Why Are They Called "Optional Features"?

Not every MCP Server or Client supports the same feature set. A server may expose tools without supporting protocol logging or subscriptions; a client may not request progress; an SDK version might have emit APIs without an annotation registrar for that use case. **Check actual capabilities and contracts** rather than assuming an MCP session has every feature.

## 2. What Does Request Context Contain?

When a tool method is annotated with `@McpTool` and invoked via `tools/call`, the method receives more than just business arguments. Inside the handler/adapter, there is also the **context of the current invocation**.

| Context Component | Trusted Source | Purpose |
| --- | --- | --- |
| **MCP request ID** | SDK JSON-RPC/session layer | Correlates the request with its final response |
| **Progress token** | `params._meta.progressToken` proposed by caller | Correlates progress notifications with an operation |
| **Connection/session identity** | Transport/client manager | Selects the right channel to send notifications |
| **Authenticated principal/actor** | Trusted security layer | Authorization, tenant scoping, audit |
| **Correlation/trace ID** | Application/gateway generated or verified | Tracing across MCP Client/Server/downstream |
| **Deadline/cancellation state** | Request/SDK layer | Interrupts work when appropriate |
| **Business arguments** | `tools/call.params.arguments` | Input data requiring validation |

**Business arguments are not auth context.** Never pass model-generated `isAdmin=true` or `tenantId="vip"` and use them to determine permissions. Proper request context must obtain the principal from a trusted connection/HTTP authorization/host layer or context provided by the SDK per version.

### 2.1. Context Across Multiple Execution Threads

With a **WebMVC** server, requests may be processed on servlet threads. With **WebFlux/Reactor**, handlers may run on an event loop or scheduler. With **STDIO**, the server is a child process and typically carries the process's OS permissions. Never assume `ThreadLocal` or `SecurityContextHolder` propagates accurately across every async callback.

If an annotated handler runs asynchronously, use **request context propagation** supported by the SDK/framework and run integration tests over a real transport. **Do not store "current actor" or "current progressToken" in a mutable field of a singleton Spring bean**: concurrent requests will overwrite each other's data.

### 2.2. Progress Token Differs from Request ID

`progressToken` is a key supplied by the **request sender** to correlate progress. It is not a bearer token, login session, or business record ID. JSON-RPC `id` correlates responses. Do not substitute one for the other, and do not use `progressToken` as authorization proof.

## 3. Declaring Tools with Annotations and Boundaries of Responsibility

A handler can be declared with annotations inside a Spring bean class:

~~~java
import org.springframework.stereotype.Component;

// Import McpTool and McpToolParam from the appropriate MCP Java SDK.
@Component
public class ReportMcpTools {

    private final InventoryReportService reports;

    public ReportMcpTools(InventoryReportService reports) {
        this.reports = reports;
    }

    @McpTool(
        name = "build_inventory_report",
        description = "Generate an inventory report for a permitted period; may take time")
    public ReportSummary buildInventoryReport(
            @McpToolParam(description = "Reporting period in YYYY-MM format")
            String period) {

        if (period == null ||
                !period.matches("[0-9]{4}-(0[1-9]|1[0-2])")) {
            throw new IllegalArgumentException("Invalid reporting period");
        }

        // reports is a project business service, not an SDK class.
        return reports.buildForAuthorizedActor(period);
    }
}
~~~

`ReportSummary` and `InventoryReportService` are **project-defined types**. This snippet demonstrates **declaring an MCP tool**; it does not claim that progress, logging, or list-changed events will be emitted automatically. For the tool to actually appear in `tools/list`, an annotation scanner/registrar supported by the SDK/starter must be attached to the MCP Server.

### 3.1. What Annotations Do and Do Not Do

| Component | What It Can Do | What It Does Not Automatically Guarantee |
| --- | --- | --- |
| `@McpTool` | Supplies metadata for the registrar to build the tool definition and handler | Creating client sessions, sending progress, or emitting list-changed |
| `@McpToolParam` | Describes business arguments for the input schema | Enforcing all business constraints or authorization |
| `@Component` | Registers the class in the Spring context | Registering the tool with the MCP Server |
| SDK annotation scanner/registrar | Reads metadata and creates tool handlers | Automatically updating the runtime catalog when a bean changes |
| SDK request context | Provides invocation info / notification path per contract | Automatically propagating auth across every thread/transport |
| SLF4J `Logger` | Writes logs for application operations | Automatically emitting MCP `notifications/message` |

If an SDK version provides annotations to **receive** notifications or **mark** callbacks, distinguish them from APIs used to **emit** notifications. "Adding an annotation" must not be interpreted as being able to fire an arbitrary event without context, capabilities, and a target client/session.

## 4. Two Logging Channels: Application Logs and MCP Logs

In a Spring AI MCP Server, there are typically two kinds of logging:

**Operational logging:** SLF4J/Logback, stdout/stderr, or observability systems such as OpenTelemetry. It helps operators inspect errors, traces, and performance.

**MCP protocol logging:** the server sends a `notifications/message` notification to the MCP Client. The client can use `logging/setLevel` to request a desired logging level if the server supports it.

| Characteristic | SLF4J/Logback | MCP Logging |
| --- | --- | --- |
| Recipient | Operator/log collector | Connected MCP Client |
| Channel | App logging framework | JSON-RPC notification over transport |
| Level configuration | Spring logging config | `logging/setLevel` per contract |
| Content | System errors, traces, metrics | Events related to the MCP session/operation |
| Relation to annotations | Can log inside annotated methods | Requires an appropriate notification-emitting API/bridge |
| Security | Log collector access controls | Authorization/scoping of info sent to client |

**Never automatically forward all SLF4J logs as MCP notifications.** Logs such as SQL queries, tokens, internal exception messages, or stack traces could be leaked to the client. Only emit sanitized content that is safe and useful for the client.

### 4.1. The STDIO Case

With the **STDIO** transport, the server process's `stdout` is reserved for MCP messages. Writing console logs, the Spring Boot banner, or `System.out.println` to `stdout` can corrupt JSON-RPC. Route operational logs to **stderr** or another log sink. Conversely, **MCP `notifications/message` is sent via the SDK over the valid transport**, never by manually printing JSON to `stdout`.

## 5. Protocol Logging Contract: Capabilities and `setLevel`

If the server supports MCP logging, the `initialize` response can advertise the capability:

~~~json
{
  "capabilities": {
    "logging": {}
  }
}
~~~

This is a **capabilities snippet**, not the full `initialize` response. Once server support is confirmed, the client can send:

~~~json
{
  "jsonrpc": "2.0",
  "id": 7,
  "method": "logging/setLevel",
  "params": {
    "level": "warning"
  }
}
~~~

`logging/setLevel` is a **request**, so it has an `id` and the server returns a response per the protocol. A successful response may have an empty result:

~~~json
{
  "jsonrpc": "2.0",
  "id": 7,
  "result": {}
}
~~~

Do not blindly call `logging/setLevel` when the `logging` capability is not advertised. Typically, the configured level acts as a **severity threshold** for protocol logging notifications and must not be assumed to alter Spring Boot's `logging.level.root`.

### 5.1. Severity Levels

Standard log levels in MCP logging follow syslog-style severities:

| Level | Typical Interpretation |
| --- | --- |
| `debug` | Low-priority diagnostic details |
| `info` | Normal operational information |
| `notice` | Notable event that is not necessarily an error |
| `warning` | Signs of risk or unusual situations |
| `error` | Error in an operation or processing flow |
| `critical` | Severe error affecting functionality |
| `alert` | Issue requiring urgent attention |
| `emergency` | Exceptionally severe condition |

Verify the logging level enum against your actual `protocolVersion`/SDK. **Do not add `trace` just because SLF4J supports TRACE** if your MCP logging schema version does not include that value.

### 5.2. Server-Side Log Notification

The server can send a message:

~~~json
{
  "jsonrpc": "2.0",
  "method": "notifications/message",
  "params": {
    "level": "notice",
    "logger": "inventory-report",
    "data": {
      "operation": "build_inventory_report",
      "status": "started",
      "correlationId": "req-471"
    }
  }
}
~~~

Key points:

- A notification **has no `id`**; the client does not send a separate JSON-RPC response for the event.
- `level` is the severity level; `logger` can identify the emitting source.
- `data` can be an object containing just enough info—not the entire application context.
- Never include tokens, customer names, emails, sensitive order data, or internal stack traces in logs sent to the client.
- A client may ignore or not handle notifications; the server must not depend on log delivery to complete a tool call.

### 5.3. Application Logging Example Respecting Boundaries

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

@Service
public class ReportAuditLogger {
    private static final Logger log =
            LoggerFactory.getLogger(ReportAuditLogger.class);

    public void recordStart(String correlationId) {
        log.info("inventory report start correlationId={}", correlationId);
    }

    public void recordFailure(String correlationId, String errorCategory) {
        log.warn("inventory report failed correlationId={} category={}",
                correlationId, errorCategory);
    }
}
~~~

The code above is **SLF4J logging** and does not produce `notifications/message`. To send MCP protocol logs, use the MCP Java SDK's **notification-emitting API** with the proper request/session context and capability for your version. Do not mix the SLF4J logger with the notification API by writing serialized strings to `stdout`.

## 6. Progress: Who Creates the Token and Which Request Does the Notification Belong To?

Progress is useful for long-running tools such as generating reports, indexing data, or processing large record sets. MCP defines `notifications/progress` tied to the **progress token** supplied by the caller.

### 6.1. Client Sends a Request with `progressToken`

An illustrative tool call:

~~~json
{
  "jsonrpc": "2.0",
  "id": 10,
  "method": "tools/call",
  "params": {
    "name": "build_inventory_report",
    "arguments": {
      "period": "2026-11"
    },
    "_meta": {
      "progressToken": "report-471"
    }
  }
}
~~~

`_meta.progressToken` belongs to the **request** metadata. It can be a string or number per the corresponding MCP schema/version. Tokens must be kept distinct across active invocations; use **connection/session + token** to avoid cross-client mix-ups.

**Do not confuse `progressToken` with an authorization token**, do not turn it into a business parameter on the annotated tool, and do not use it to look up customer data.

### 6.2. Server Sends Progress Notifications

When a milestone completes:

~~~json
{
  "jsonrpc": "2.0",
  "method": "notifications/progress",
  "params": {
    "progressToken": "report-471",
    "progress": 25,
    "total": 100,
    "message": "Input data validated"
  }
}
~~~

Later:

~~~json
{
  "jsonrpc": "2.0",
  "method": "notifications/progress",
  "params": {
    "progressToken": "report-471",
    "progress": 80,
    "total": 100,
    "message": "Aggregating results"
  }
}
~~~

`progress` expresses the amount of work completed; `total` may be included if the server knows the total amount, and `message` helps the UI explain the status. When the total changes or is unknown upfront, **do not display fake percentages**. If `total` is omitted, the application can display indeterminate progress with status text.

### 6.3. The Final Response Is Still Required

Upon completion, the server returns a **response with the same JSON-RPC request ID `10`**:

~~~json
{
  "jsonrpc": "2.0",
  "id": 10,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Completed inventory report for period 2026-11"
      }
    ],
    "isError": false
  }
}
~~~

The client must not treat 100/100 progress as a successful business response. Work can still fail during commit, serialization, upload, or final authorization re-checks. The final result may also be a **tool-level error** (`isError: true`) or a protocol error, and must be classified properly.

## 7. Emitting Progress from an Annotated Handler: Implementation Principles

Putting `@McpTool` on `buildInventoryReport` **does not automatically emit progress**. A mechanism is needed for the handler to access **the context of the running MCP request** and invoke the SDK's send-progress API.

Proper flow:

~~~mermaid
flowchart TD
    Call["tools/call with _meta.progressToken"] --> Bind["Annotation registrar binds tool arguments"]
    Bind --> Context["SDK request context for the invocation"]
    Context --> Service["Multi-step business service"]
    Service --> Event["Progress callback (business layer)"]
    Event --> Test{"Request has token and client supports it?"}
    Test -->|Yes| Notify["SDK sends notifications/progress"]
    Test -->|No| Skip["Run business logic only, emit no progress"]
    Service --> Result["Return final tools/call response"]
~~~

### 7.1. An SDK-Independent Callback Interface

To avoid tightly coupling business logic to the MCP Java SDK, you can define a Java interface:

~~~java
@FunctionalInterface
public interface ProgressReporter {
    void report(long done, long total, String message);

    static ProgressReporter noop() {
        return (done, total, message) -> { };
    }
}
~~~

The service can execute business steps and report progress:

~~~java
public final class ReportJob {

    public String run(String period, ProgressReporter progress) {
        progress.report(0, 100, "Starting");

        // Execute real steps in service/repository.
        verifyPeriod(period);
        progress.report(20, 100, "Period validated");

        loadAuthorizedData(period);
        progress.report(60, 100, "Authorized data loaded");

        aggregate(period);
        progress.report(90, 100, "Aggregated");

        saveReport(period);
        progress.report(100, 100, "Completed");

        return "Report completed";
    }

    // verifyPeriod, loadAuthorizedData, aggregate, and saveReport are
    // methods your project must implement; they are not MCP SDK APIs.
}
~~~

The snippet above illustrates **business layer separation**, not a complete class with every method implemented. The MCP adapter supplies `ProgressReporter`:

- Token present → callback sends `notifications/progress` via the SDK request context.
- No token or progress unsupported → uses `ProgressReporter.noop()`.

Never store `progressToken` in a static field or singleton bean. Each invocation has its **own callback context**.

### 7.2. Pseudocode for an Annotated Handler with Request Context

Because context types/methods differ across MCP Java SDK versions, the following is **pseudocode**, not Java:

~~~text
@McpTool(name="build_inventory_report", description="...")
handler(period, SDK_INJECTED_REQUEST_CONTEXT):
    actor = trustedIdentity(SDK_INJECTED_REQUEST_CONTEXT)
    authorize(actor, period)
    progressToken = SDK_INJECTED_REQUEST_CONTEXT.request.progressToken

    reporter = NOOP
    if progressToken exists AND notification API is supported:
        reporter = (done, total, message) ->
            SDK_INJECTED_REQUEST_CONTEXT.sendProgress(
                token=progressToken,
                progress=done,
                total=total,
                message=message
            )

    result = reportJob.run(period, reporter)
    return result
~~~

The names `SDK_INJECTED_REQUEST_CONTEXT`, `sendProgress`, and `trustedIdentity` above are **conceptual labels**, not guaranteed Java API names. When using MCP-native annotations, verify whether the **scanner supports injecting context as a special parameter**, or whether an explicit handler/specification is required. If the scanner does not support context injection, **never add an arbitrary "context" parameter annotated with `@McpToolParam`**; the client would be asked to supply it in the JSON schema, which is both wrong for the contract and dangerous.

### 7.3. Rules for Keeping Progress Meaningful

1. Only send when a valid token and request context exist; never invent a new progress token and assume the client subscribed.
2. Within the same operation, `progress` values should be non-decreasing and must not exceed `total` when `total` is meaningful.
3. Do not emit too frequently: batch updates by milestones or reasonable intervals.
4. Keep each message short, with no PII, SQL, tokens, or full data dumps.
5. Send to the **matching session**; concurrent requests have distinct tokens.
6. If an error occurs after the 90% milestone, the final response must report the failure; never claim "completed" just because progress neared 100.
7. If the client cancels the request, check cancellation per the SDK; stop spamming progress on a closed session.
8. With async handlers, preserve context and token across schedulers using framework-supported mechanisms.

## 8. Distinguishing Progress, Cancellation, and Background Jobs

Progress reports the status of **an in-flight request**. It does not replace background job management or task queues.

| Mechanism | Meaning | What Must Not Be Inferred |
| --- | --- | --- |
| `notifications/progress` | Progress update for an operation with a token | Tool is complete, data is committed |
| Final `tools/call` response | Request result or error | Business changes cannot be rolled back afterward |
| `notifications/cancelled` (if supported) | Sender requests cancellation per contract | Server has completely rolled back side effects |
| Business Job ID | Task identifier in backend systems | MCP `progressToken` is a durable job ID |
| Reconnect | Re-establishing an MCP session | Old notifications are redelivered exactly once |

If a report runs for many minutes or hours and requires tracking after the application closes its connection, design an independent **job lifecycle**: an idempotent job-creation tool, a job-status tool, and a result-retrieval tool. MCP progress can enhance UX while the call remains open, **but does not provide a durable job queue on its own**.

### 8.1. HTTP Timeout and Side Effects

If the client times out after receiving 80% progress, the backend may still be saving the result. Never automatically retry a mutating tool solely because no response arrived. Check status by job/business ID and idempotency key before retrying.

## 9. Catalog Change Notifications: Three Distinct Groups

MCP has three main catalog groups:

| Catalog Group | Discovery Method | Server Notification |
| --- | --- | --- |
| Tools | `tools/list` | `notifications/tools/list_changed` |
| Resources | `resources/list` | `notifications/resources/list_changed` |
| Prompts | `prompts/list` | `notifications/prompts/list_changed` |

These notifications indicate that **the published list or definitions may have changed**, not a new tool result, not new resource content, and not a replacement for calling `list`.

### 9.1. Capabilities Must Match Behavior

The server may advertise in `initialize`:

~~~json
{
  "capabilities": {
    "tools": {
      "listChanged": true
    },
    "resources": {
      "listChanged": true,
      "subscribe": false
    },
    "prompts": {
      "listChanged": true
    }
  }
}
~~~

This is an abbreviated excerpt; actual capabilities depend on the server, transport, SDK, and `protocolVersion`. **Do not enable `listChanged: true` if the server/registrar cannot actually emit the corresponding notifications.**

A client should also never assume notifications are guaranteed to arrive: connections can drop, sessions can rotate, and SDKs may not have handlers wired. When high accuracy is required, clients should re-verify the catalog on initialize/reconnect or via a separate refresh policy.

### 9.2. Tools Changed Notification

After the server actually modifies the tool list or definitions:

~~~json
{
  "jsonrpc": "2.0",
  "method": "notifications/tools/list_changed"
}
~~~

The client receives the notification and calls:

~~~json
{
  "jsonrpc": "2.0",
  "id": 20,
  "method": "tools/list",
  "params": {}
}
~~~

The client should refresh **definitions** and schemas, not only tool names. If pagination is used, fetch all pages until `nextCursor` is exhausted so you have the complete catalog before updating the cache/`ToolCallbackProvider`.

### 9.3. Resources Changed Notification

~~~json
{
  "jsonrpc": "2.0",
  "method": "notifications/resources/list_changed"
}
~~~

The client re-calls `resources/list` and checks URIs/metadata. **This is not `notifications/resources/updated`**, which applies to **the contents of a subscribed URI** if the server supports subscriptions. Do not treat `list_changed` as proof that specific content changed or was already fetched into `ChatClient`.

### 9.4. Prompts Changed Notification

~~~json
{
  "jsonrpc": "2.0",
  "method": "notifications/prompts/list_changed"
}
~~~

The client re-calls `prompts/list` and refreshes names/descriptions/arguments; if `prompts/get` results or `completion/complete` suggestions are cached, consider invalidation per policy. Do not assume this notification delivers the full new `messages[]`.

## 10. Annotations and Dynamic Catalogs: Commonly Overlooked Limits

When developing an MCP Server with annotations:

~~~java
@Component
public class CatalogTools {

    @McpTool(name = "search_catalog",
            description = "Search products in the permitted catalog")
    public String searchCatalog(
            @McpToolParam(description = "Search keyword")
            String query) {
        // Business service must validate input and enforce permissions.
        return "Sample results for: " + query;
    }
}
~~~

Annotation registrars typically scan methods and register tool definitions **at application startup or during an SDK-defined lifecycle phase**. Invoking `searchCatalog` 100 times **does not alter `tools/list`**, so **there is no need to emit `notifications/tools/list_changed` after each invocation**.

A catalog only actually changes when:

- A new tool is registered or an old tool is removed from the published catalog.
- A name, `description`, `inputSchema`, or discovery-relevant metadata is changed at runtime.
- The server switches deployment/connection versions such that clients need to fetch the new catalog.
- Per-session tool visibility policy changes and the server has an appropriate catalog mechanism.

**Important note:** If the annotation scanner only scans at startup, adding a new Spring bean to source code **will not dynamically add a tool to a running server**. Usually a deploy/restart is required, at which point clients may need to re-initialize and fetch the catalog. If runtime updates are needed, the SDK/starter must support **dynamic registration/removal** or a refreshable registrar; do not assume annotations do that automatically.

### 10.1. Proper Catalog Update Sequence

~~~mermaid
sequenceDiagram
    participant Admin as Configuration/administrator
    participant Registry as Tool registry / registrar
    participant Server as MCP Server
    participant Client as MCP Client
    Admin->>Registry: Request tool definition update
    Registry->>Registry: Validate uniqueness/schema/permission
    Registry->>Registry: Update registry successfully
    Registry->>Server: Catalog changed event
    Server-->>Client: notifications/tools/list_changed
    Client->>Server: tools/list
    Server-->>Client: New catalog (+ cursor if any)
    Client->>Client: Validate schemas, rebuild callback snapshot
~~~

**Update the registry successfully first, then emit the notification.** If you emit before the definition is committed, a client calling `tools/list` may see stale data and miss the update. For consecutive updates, notifications can be coalesced to avoid storms; the client must still load the new catalog consistently.

### 10.2. Pseudocode for the Publisher After a Registrar Update

~~~text
onAuthorizedCatalogUpdate(change):
    validateChange(change)
    applyChangeAtomicallyToRegistry(change)
    for each activeAuthorizedSession:
        if session advertises/supports listChanged and transport is ready:
            sdkPublisher.sendToolsListChanged(session)

    // Client receiving:
    invalidateCatalogCache()
    refreshed = fetchAllToolsListPages()
    validateNamesSchemasAndPermissions(refreshed)
    publishNewToolCallbackSnapshotAtomically()
~~~

`sendToolsListChanged` is a **conceptual name**, not a guaranteed Java SDK API. How you enumerate active sessions, send to clients, attach listeners via annotations, or use feature specifications depends on the MCP Java SDK and transport. Do not put this pseudo-method name into production code without checking your version's documentation.

## 11. Client Receiving Notifications and Updating `ChatClient`

An MCP Client can be configured to receive protocol logs, progress, and list-changed notifications. However, **Spring AI `ChatClient` does not automatically guarantee swapping tool definitions mid-conversation** when an MCP catalog changes.

### 11.1. Responsibilities by Layer

| Layer | Responsibility |
| --- | --- |
| MCP transport/client | Receives and decodes notifications, bound to the exact connection |
| Notification handlers | Classifies logging/progress/catalog-change events per protocol |
| Application registry | Maintains snapshots of tools/resources/prompts and metadata per server |
| Tool callback bridge | Publishes the right tool definitions and routes to the matching MCP Client |
| `ChatClient` | Builds model requests using callbacks/current context supplied by the app |
| Security/policy | Decides which tools can be viewed/invoked per actor, tenant, and use case |

### 11.2. Swapping Snapshots Safely

If 10 model requests are currently using the alias `product_search` while the catalog changes schema:

1. Receive `notifications/tools/list_changed`.
2. Fetch the full new catalog for the corresponding connection.
3. Check for name/alias conflicts and policy compliance.
4. Build a new registry snapshot.
5. Publish the new snapshot **atomically** for new requests.
6. For in-flight requests, preserve a consistent mapping or fail clearly if the schema is no longer compatible.

Never silently remap the alias `product_search` to a same-named tool on a different server just because the original server stopped publishing it. That could constitute **cross-server privilege escalation**.

### 11.3. Each Connection Has Its Own Catalog

If client A and client B both expose a `search` tool, a list-changed notification from client A **only invalidates catalog A**, not every catalog entry named `search`. Keys should include **connection/server identity + original tool name**. For sensitive data, caches also need actor/tenant scoping when appropriate.

## 12. Synchronous/Asynchronous Support and Transports

| Model | Implementation Guidance |
| --- | --- |
| **STDIO + sync** | Client/Server communicate over pipes; keep `stdout` clean, notifications share the transport |
| **STDIO + async** | Preserve context and protocol ordering when responses and notifications interleave |
| **Streamable HTTP + WebMVC** | Request/session authentication, dispatcher threads, timeouts, proper synchronization |
| **Streamable HTTP + WebFlux** | Watch Reactor context, event loop, backpressure, and blocking code |
| **Multiple MCP clients** | Correlate notifications with the right connection and operation token; never mix sessions |

### 12.1. Do Not Send Ad-Hoc Notifications via Other HTTP Responses

MCP messages must follow the **transport and session semantics** supported by your MCP/SDK version. Do not use `System.out.println` to send JSON-RPC logging over STDIO, do not POST a notification payload to an arbitrary endpoint if the SDK does not support it, and do not assume the server can send progress after the request/session closes.

### 12.2. Context Propagation in WebFlux

An annotated handler may execute outside the thread that received the HTTP request. Preserve **principal**, **correlation ID**, **progress token**, and cancellation state using official context APIs rather than mutable singleton fields. If blocking JDBC calls are needed on a WebFlux event loop, choose WebMVC or isolate blocking work on an appropriate scheduler/executor.

## 13. Security and Privacy

Logging, progress, and catalog notifications can all inadvertently leak information:

- `notifications/message` can contain unfiltered business content.
- Progress messages can expose customer names, account numbers, or sensitive record counts.
- `tools/list`/`resources/list`/`prompts/list` can carry metadata revealing internal capabilities.
- A notification sent to the wrong session can disclose the existence of another tool or tenant.
- A server without identity verification can be overloaded by unauthorized client requests.

### 13.1. Safety Principles

1. **Least privilege:** only expose catalogs and tools appropriate for the actor/use case.
2. **Per-request authorization:** the server enforces permissions at `tools/call`/`resources/read`, not only at list time.
3. **Context trust:** derive the principal from the authentication channel, never from tool arguments or `progressToken`.
4. **Minimize data:** protocol logs and progress should contain only essential status info.
5. **Rate limiting:** prevent logging/progress storms from saturating the transport and client UI.
6. **Session isolation:** progress and sensitive notifications must go strictly to the right session.
7. **Secrets:** never write tokens, auth headers, SQL secrets, or raw payloads into logs.
8. **Audit:** permission events, catalog edits, and tool side effects must be audited separately; do not treat MCP logging as the sole durable audit log.

### 13.2. Never Let the Model or Catalog Metadata Dictate Permissions

Tool descriptions, resource text, and prompt templates are server-provided data/hints; they **must never override** system policy or grant permission for sensitive actions. Even if a client receives a progress message saying "refund issued," financial state must be verified from a trusted business source, not from a status string.

## 14. Common Pitfalls and Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `@McpTool` is present but `tools/list` is empty | Annotation scanner/registrar not enabled | Verify SDK/starter and bean registration |
| Client call to `logging/setLevel` fails | Server does not support logging capability or method | Check `initialize` capabilities |
| SLF4J logs do not appear in client | App logs differ from MCP protocol logs | Use the SDK notification API if needed |
| STDIO encounters JSON parser errors | Banner/logs written to `stdout` | Redirect logs to `stderr` |
| Progress is not displayed | Client did not send `progressToken` | Inspect request `params._meta` |
| Progress attaches to a different request | Shared static/current token across calls | Scope session + token per context |
| Progress hits 100% yet tool fails | Mistaking progress for the final response | Wait for `tools/call` result; classify `isError` |
| Notification arrives at the wrong tenant | Broadcast missing session/authorization scope | Route by context and policy |
| SDK lacks `@McpProgress` | Guessing a non-existent annotation name | Check API version; use supported handler/context |
| Annotated bean added but runtime catalog unchanged | Scanner only runs at startup | Restart or use a supported dynamic registrar |
| Catalog changed but client remains stale | `listChanged` unsupported or listener unregistered | Refresh/poll per policy, handle reconnect |
| Received `listChanged` but schema stays stale | Client did not re-call `tools/list` or stale cache | Fully invalidate/refresh all pages |
| Resource content changed unnoticed by client | Confusing `resources/list_changed` with `resources/updated` | Use proper subscription/refresh mechanism |
| Two servers share tool name `search` | Catalog merged without namespacing | Key registry by connection + tool |
| Client receives notification but `ChatClient` uses old schema | Tool callback snapshot not rebuilt | Synchronize bridge and snapshot atomically |
| Progress sent too frequently | Unthrottled milestones | Coalesce events; cap payload size and frequency |
| Server crashes mid-task | Reconnect/timeout leaves uncertain state | Check job status/idempotency before retrying |

### 14.1. Layer-by-Layer Diagnosis

**Transport:** STDIO EOF, broken HTTP session, polluted `stdout`.

**Protocol:** missing `initialize` capability, unsupported method, JSON-RPC error.

**Annotation registration:** method is annotated but the registrar did not register it.

**Request context:** token/principal fails to propagate across handlers/schedulers.

**Business:** task failure, unclear side effect, progress misaligned with real milestones.

**Client catalog:** notification received without re-calling `list`, stale schema/alias.

Separating layers keeps you from modifying Java annotations when the real issue lies in HTTP auth or client-side caching.

## 15. Testing Matrix for Logging, Progress, and List-Changed

| ID | Scenario | Expected Result |
| --- | --- | --- |
| N01 | Initialize server with logging | `logging` capability advertised if supported by server |
| N02 | Client calls `logging/setLevel(warning)` | Server handles/responds per contract |
| N03 | Server sends `notifications/message` | Client receives filtered severity/logger/data |
| N04 | STDIO server writes SLF4J logs | Does not corrupt `stdout`/JSON-RPC |
| N05 | `tools/call` with `progressToken` | Progress carries exact token, reasonable milestones |
| N06 | `tools/call` without `progressToken` | Tool still works; no fabricated token emitted |
| N07 | Two clients running concurrently | Progress tokens/sessions never mixed |
| N08 | Tool completes after 100% progress | Only the final response determines success |
| N09 | Tool fails after 80% progress | Tool-level error reported accurately |
| N10 | Client cancels mid-operation | No false rollback promise; cleanup/cancel per SDK |
| N11 | Add tool to runtime registry | If supported, emits `tools/list_changed` after update |
| N12 | Modify a tool's `inputSchema` | Client refreshes; new callback snapshot is accurate |
| N13 | Only invoke a tool without changing catalog | Does **not** emit `listChanged` unnecessarily |
| N14 | Add a resource descriptor | Emits `resources/list_changed` if supported |
| N15 | Edit content of a URI | Do not confuse catalog change with resource updated |
| N16 | Change prompt arguments | Emits `prompts/list_changed` if supported |
| N17 | Paginated `tools/list` | Client fetches all pages before swapping snapshot |
| N18 | Reconnect after lost session | Re-initialize/refresh; never blindly trust old cache |
| N19 | Client lacks notification handlers | Server still processes requests per contract |
| N20 | Different tenant authorizations | No cross-tenant leak of logs/progress/catalog |
| N21 | MDC/`ThreadLocal` across async | Context propagates cleanly without actor mix-ups |
| N22 | Tool description contains prompt injection | Does not grant permissions or act as policy |

### 15.1. Testing Annotation Registration and Event Wiring

A Java unit test calling `buildInventoryReport("2026-11")` directly **cannot verify** the scanner, JSON-RPC, context injection, or notification routing. You need an integration test running a real MCP Server or a test server fixture:

~~~text
Given:
  MCP Server registers @McpTool build_inventory_report
  Client has initialized, with a progress notification handler
  Client sends tools/call with _meta.progressToken = "test-17"

Expect:
  tools/list includes build_inventory_report with exact name/schema
  callback receives notifications/progress with token "test-17"
  progress increases in a reasonable order
  tools/call still returns final response with matching id
  no notification leaks PII
~~~

When the SDK annotation registrar does not support request context injection, the test must catch the **missing progress** and use an explicit adapter/context API rather than assuming tests pass just because the method has `@McpTool`.

### 15.2. Inspecting with MCP Inspector

MCP Inspector or a compatible test client helps verify:

1. `initialize` and capabilities.
2. `tools/list` to confirm annotated methods were registered.
3. `tools/call` with/without `_meta.progressToken` depending on UI/CLI capabilities of your version.
4. If supported, listening for `notifications/progress` and `notifications/message`.
5. Triggering a runtime catalog change in the way supported by the SDK and observing `listChanged`.
6. Re-calling `tools/list` to confirm the updated catalog.

Not every version of Inspector has UI support for all notifications or easy raw-event viewing. When unavailable, use an MCP Client test fixture with notification handlers and capture valid protocol evidence rather than assuming the server lacks the feature.

## 16. Hands-On Exercise: Reporting Tool with Progress and Catalog Updates

**Problem:** Build a Spring AI MCP Server with an annotated tool `build_inventory_report(period)`. The tool runs three steps: validate period, read authorized data, and aggregate/save results. The MCP Client can receive progress if it sends a token. The server supports bounded protocol logging and has a mechanism to register an additional `get_report_status(reportId)` tool when the feature is rolled out.

### Step 1. Write the Contract

~~~text
Tool: build_inventory_report
Arguments: period (string, format YYYY-MM, required)
Side effect: create/update report per policy
Authorization: actor permitted to generate reports in current tenant
Response: reportId, status, createdAt or error
Progress: 0/20/60/90/100 at real milestones
Protocol log: only operation category, correlationId, no PII
Catalog change: only when tool definition is actually added/removed/updated
~~~

### Step 2. Declare Annotations and Registration

Use `@McpTool` and `@McpToolParam` to expose the method as shown in Section 3; verify the annotation scanner/registrar of your chosen MCP Java SDK. If the registrar does not support context injection, use an **explicit handler/specification** per SDK API to obtain request context; never make context an ordinary parameter appearing in `inputSchema`.

### Step 3. Add the Progress Adapter

1. Write `ProgressReporter` decoupled from the SDK.
2. From the MCP request context, extract `progressToken` if present on the request.
3. When a valid token exists, wire an adapter calling the **SDK progress notification API** on the matching session.
4. When no token exists, use a no-op reporter.
5. Only record milestones actually reached; never log sensitive data.

### Step 4. Logging

Use SLF4J directed to `stderr`/collector and configure application log levels separately. If MCP logging is supported, advertise the capability and implement `logging/setLevel` using the SDK API, then emit only curated `notifications/message` events. Test `warning` and `info` and verify threshold filtering.

### Step 5. Catalog Changed

For registrars/runtime registries supporting dynamic tool updates:

1. Register or update the `get_report_status` tool.
2. Only after the registry update succeeds, emit `notifications/tools/list_changed`.
3. Have the MCP Client re-call `tools/list` and safely rebuild its callback catalog.
4. If the SDK does not support dynamic registration, simulate a version upgrade/restart/reconnect and verify the client loads the new catalog. **Never claim runtime notifications were sent without an actual API.**

### Step 6. Fault Testing

- Call the tool without a token: tool still returns the final result.
- Two requests with different tokens: neither progress nor permissions mix.
- Client cancels mid-operation: inspect job state, prevent duplicate side effects.
- Change tool schema: client detects stale callbacks.
- Emit `listChanged` before registry update: tests must catch the race and fix ordering.
- Server sends logs containing mock tokens: verify the filtering layer prevents leakage.
- HTTP/STDIO disconnection: enforce timeout, cleanup, and reconnect policies.

### Step 7. Record Results

| Criterion | Evidence to Collect |
| --- | --- |
| Annotation registration | `tools/list` shows accurate name/schema |
| Handshake/capabilities | Record `protocolVersion` and whether logging/`listChanged` are present |
| Protocol log | `notifications/message` at right level, no secrets leaked |
| Progress | Matching token, accurate milestones, independent final response |
| Catalog refresh | Receives `listChanged` if supported; client re-calls `tools/list` |
| Context isolation | No actor/tenant mixing across concurrent requests |
| Exception/timeout | Errors separated by transport/protocol/business |
| `ChatClient` | Tool callback catalog updated/routed accurately |
| Shutdown | No leaked sessions, child processes, or background tasks |

**Completion criteria:** Annotated tool is genuinely registered on the MCP Server; server/client exchange logging and progress via protocol and accurate context **without faking notifications via application logs**; `listChanged` is emitted only when the catalog changes; client refreshes definitions safely; security and tool side effects remain independently enforced.

## 17. Key Takeaways

- **Annotations create tool handlers/catalog entries, not every notification automatically.** `@McpTool`/`@McpToolParam` are distinct from SDK callbacks used to emit/receive events.
- **SLF4J/Logback differs from MCP logging.** `logging/setLevel` and `notifications/message` are protocol contracts; keep STDIO `stdout` clean.
- **Progress tokens are bound to requests** via `params._meta.progressToken`; `notifications/progress` does not replace the final `tools/call` response.
- **No token → never fabricate a progress token to emit arbitrarily.** Scope context per request/session and isolate concurrent requests.
- **100% progress does not prove business changes committed.** Read the final response and handle timeouts/retries/side effects per policy.
- **`notifications/tools/list_changed`, `notifications/resources/list_changed`, and `notifications/prompts/list_changed` are three distinct events**; they instruct clients to re-fetch their respective catalogs.
- **Resource list changed differs from resource content updated.** Modifying a URI's content does not mean adding/removing a URI in the catalog.
- Annotation scanners typically run at startup; **dynamic catalog updates require a genuinely supported registrar/registry API** and must notify only after updates succeed.
- **Capabilities dictate which calls are valid**; do not assume logging, subscriptions, progress event APIs, or annotation event listeners exist in every version.
- MCP clients and `ChatClient` must manage tool definition/alias snapshots consistently across catalog refreshes without switching routes mid-flight.
- **Authentication, authorization, privacy, and tenant isolation** are always handled in trusted layers; logging, progress, and tool descriptions never grant permissions.
- Test the entire path **initialize → annotated registration → tools/call → notifications → final response → catalog refresh**, especially missing tokens, mismatched contexts, reconnects, and server errors.

**Reference documentation for version verification:** MCP Specification (Logging, Utilities/Progress, Tools, Resources, Prompts, Lifecycle) — https://modelcontextprotocol.io/specification; MCP Java SDK — https://github.com/modelcontextprotocol/java-sdk; Spring AI MCP — https://docs.spring.io/spring-ai/reference/api/mcp.html; Spring AI MCP Server — https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html. Before copying code that uses request context or notification publishers, verify the annotations/modules, APIs, and transport of your specific Spring AI/MCP Java SDK version set.

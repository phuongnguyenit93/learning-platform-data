# Managing Dynamic Registration and Catalog Change Notifications When Supported

When building an **MCP Server** with Spring AI, the initial setup usually declares a few `@Tool` methods, wraps them in a `ToolCallbackProvider`, and starts the Spring Boot application. That works well when the tool catalog is static. In real-world systems, however, a tool may need to be enabled after a downstream service becomes ready, disabled during maintenance, updated to a new schema on release, or published only to Clients with matching permissions.

This lesson belongs to the **Server-Side Tool Implementation and Registration** chapter in the **SPRING_AI_MCP** module. We will design **dynamic tool registration**, examine catalog change notifications `notifications/tools/list_changed` when supported by the version and implementation, and inspect interactions with **MCP Java SDK**, **Spring Boot Starters**, MCP Clients, and Spring AI `ChatClient`. The goal is for AI applications to access the right tools through the MCP contract while updating catalogs without schema drift, permission leaks, or invoking revoked tools.

**Version boundary:** the tools concept and list-change notification capability belong to the MCP protocol; adding/removing tools while the Server runs, how notifications are emitted, and how Clients refresh callbacks depend on **your actual MCP Java SDK, Spring AI Starter, transport, and configuration**. Java examples below illustrate an application registry architecture; steps wiring the registry into the SDK are explicitly marked as pseudocode where no version-stable API exists. Never assume a static `ToolCallbackProvider` bean updates its tool list automatically after startup.

## 1. Understanding the Difference Between Static and Dynamic Tools

An MCP tool typically has a **name**, **description**, **JSON Schema for arguments**, optionally an output schema depending on version, and an **execution handler**. In MCP, Clients discover tools via `tools/list` and invoke a tool via `tools/call`.

| Registration Style | How It Works | Example | What to Verify |
| --- | --- | --- | --- |
| **Static** | Tool list is built at startup and stays fixed for the Server's lifetime | `lookup_order_status` is always present | Bean is registered and tool appears in `tools/list` |
| **Dynamic** | List can add, replace, or remove tools while the Server is running | Enable `create_support_ticket` only when ticket system is ready | Clients see changes promptly; removed tools can no longer be invoked |
| **Per-session / per-caller catalog** | List can be filtered by capabilities, permissions, or authenticated context | Order-read Clients see read tools; support staff also see ticket-creation tools | Each Client sees only valid published tools, and Server still checks permissions on call |

Registering a tool does not grant authorization. Even when `tools/list` hides a tool, the Server must still reject direct `tools/call` invocations if the caller lacks permissions. Conversely, updating the catalog on the Server does not automatically mean a running Client refreshed metadata or Spring AI `ChatClient` switched to the new callbacks.

### When Is Dynamic Registration Needed?

- **Feature rollout:** rolling out tools to specific user cohorts or Client groups.
- **Service dependencies:** disabling ticket-creation tools during ticket system maintenance while keeping order-lookup tools active.
- **Operational administration:** adding tools when installing a new business module.
- **Authorization:** exposing only tools accessible to a given Client/session, if the implementation supports per-session catalogs.
- **Schema upgrades:** introducing a new tool version without restarting the entire system in certain architectures.
- **Emergency revocation:** immediately halting calls to a malfunctioning or disallowed tool.

Not every scenario above should be solved by mutating catalogs in-process. When the starter or Client lacks refresh support, **deploying a new Server version and reconnecting Clients** can be much easier to verify.

## 2. The MCP Contract: Two Operations with Distinct Roles

The core of dynamic updates is separating **list discovery** from **notifying that the list may have changed**.

### 2.1. The Authoritative List Comes from `tools/list`

The Client sends a request:

```json
{
  "jsonrpc": "2.0",
  "id": 11,
  "method": "tools/list",
  "params": {}
}
```

The Server may respond:

```json
{
  "jsonrpc": "2.0",
  "id": 11,
  "result": {
    "tools": [
      {
        "name": "lookup_order_status",
        "description": "Look up order status within granted scope",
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

This is an illustrative response; some versions/contracts support cursor-based pagination for `tools/list`. If the response carries `nextCursor`, Clients must read all pages and never assume page one is the full catalog.

### 2.2. Capability `listChanged` Is Advertised Only When Truly Supported

During `initialize`, the Server may advertise:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-03-26",
    "capabilities": {
      "tools": {
        "listChanged": true
      }
    },
    "serverInfo": {
      "name": "orders-mcp",
      "version": "1.0.0"
    }
  }
}
```

`"tools": {"listChanged": true}` means the Server **declares it can emit tool-list change notifications**. It does **not** register any tools itself and does not guarantee Clients received any notification. A Server must never advertise `listChanged: true` unless a valid notification mechanism actually exists.

The `protocolVersion` above is **illustrative for a specific revision**, not a mandatory constant for every application.

### 2.3. `notifications/tools/list_changed` Is Only a Refresh Signal

When a session's tool catalog changes, a supporting Server may send:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/tools/list_changed"
}
```

This is a **JSON-RPC notification**:

- No `id`; Clients do not send a JSON-RPC response to a notification.
- Carries no full copy of the new tool list or schemas.
- Clients should invoke `tools/list` to fetch the current catalog, after checking session/capabilities and lifecycle state.
- Does not guarantee every Client receives the event, especially if connections closed or the transport has no active outbound message stream.
- Does not replace authorization checks when the Server receives `tools/call`.

**A registry change must be visible via `tools/list` before—or at latest when—Clients refresh after receiving the notification.** If the Server emits a notification and then returns a stale catalog, Clients will continue using outdated metadata.

## 3. Expected Catalog Update Flow

```mermaid
sequenceDiagram
    participant O as Admin / Configuration
    participant R as ToolRegistry
    participant S as MCP Server
    participant C as MCP Client
    participant H as Spring AI Host / ChatClient

    C->>S: initialize
    S-->>C: capabilities.tools.listChanged=true
    C->>S: tools/list
    S->>R: Read current snapshot
    R-->>S: revision 5, order-read tool
    S-->>C: tools=[lookup_order_status]
    C->>H: Build/update tool callbacks
    O->>R: Enable create_support_ticket
    R->>R: Validate -> commit revision 6
    R-->>S: Catalog changed
    S-->>C: notifications/tools/list_changed
    C->>S: tools/list
    S->>R: Read revision 6 snapshot
    R-->>S: Two tools
    S-->>C: tools=[lookup_order_status, create_support_ticket]
    C->>H: Sync catalog/callbacks per host mechanism
    H->>C: tools/call(create_support_ticket) if permitted
    C->>S: tools/call
    S->>S: Check current registration + permissions
    S-->>C: Valid result or error
```

**The diagram shows the desired flow**, not a guarantee that every Spring AI Client Starter updates `ToolCallbackProvider` automatically or that every existing `ChatClient` swaps tool callbacks live. Refreshing the list **in the MCP Client** and updating callbacks **in the model-calling configuration** are two separate steps that must both be tested.

### Invariants to Preserve

1. A tool becomes discoverable only after its handler is ready.
2. Once a tool is revoked, new requests must be rejected per Server policy.
3. `tools/list` returns a consistent point-in-time catalog; never mix schemas across updates.
4. Upon change notification, Clients refresh to fetch current state rather than inferring diffs from the notification.
5. Permissions and tenants are enforced **during publishing where needed** and **at execution time**, especially for write tools.
6. Every update, notification, and in-flight call has revision or correlation tracking for diagnostics.

## 4. Designing ToolRegistry: Single Source of Truth

An application can implement its own registry storing the state of published tools. Keep the registry on the **Server** and let an adapter layer translate it into MCP definitions/handlers per your SDK API.

```mermaid
flowchart TB
    F["Feature flag / admin action<br/>Service health / deployment"] --> M["RegistryManager<br/>Validate + authorize update"]
    M --> R["ToolRegistry<br/>Atomic snapshot + revision"]
    R --> L["MCP tools/list handler<br/>Permission-filtered catalog"]
    R --> I["MCP tools/call dispatcher<br/>Permission check + handler"]
    R --> N["Notification coordinator<br/>list_changed if supported"]
    N --> C["MCP Client<br/>refresh tools/list"]
    L --> C
    C --> A["Spring AI host<br/>ToolCallback / ChatClient"]
```

The registry layer should contain:

| Component | Responsibility |
| --- | --- |
| **ToolDefinition** | Stable name, description, schema, required scope, and handler |
| **Snapshot** | Immutable point-in-time catalog paired with a monotonically increasing revision |
| **Update API** | Register, replace, and revoke with validation and admin authorization |
| **Dispatcher** | Resolves handler from permitted state, validates arguments and principal |
| **Notification coordinator** | Notifies eligible sessions to refresh after updates commit |
| **Audit/metrics** | Records actor, revision, notified session count, and errors |
| **Lifecycle manager** | Halts updates on Server shutdown and releases corresponding handlers/resources |

An **immutable snapshot** lets `tools/list` run concurrently with registrations/removals without ever returning a half-updated catalog. A **monotonic revision** orders internal updates, even though standard MCP notifications do not carry that revision field.

### Tool Names and Contracts Must Be Controlled

- Tool names must be unique within the catalog published to a Client/session. Avoid two modules registering `search` with different schemas.
- Never generate random names per startup; Clients and LLMs require consistent metadata.
- Descriptions must be concise, accurate, and free of secrets or internal-only instructions.
- `inputSchema` must match the handler accurately; byte limits, lengths, quantities, enums, and permissions must still be enforced by the Server.
- For breaking input/output changes, consider introducing a new name like `lookup_order_status_v2` or a versioned transition window.

## 5. Java Example: Registry with Atomic Snapshots

The code below is **application-defined infrastructure**, not a specific MCP Java SDK dynamic registration API. It illustrates adding/removing tools using an atomic snapshot, tracking revisions, and returning update metadata for a notification layer.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

public final class DynamicToolRegistry {

    public record ToolDefinition(
            String name,
            String description,
            String inputSchemaJson,
            String requiredScope,
            ToolHandler handler) {

        public ToolDefinition {
            Objects.requireNonNull(name);
            Objects.requireNonNull(description);
            Objects.requireNonNull(inputSchemaJson);
            Objects.requireNonNull(requiredScope);
            Objects.requireNonNull(handler);
            if (name.isBlank()) {
                throw new IllegalArgumentException("Tool name is required");
            }
        }
    }

    @FunctionalInterface
    public interface ToolHandler {
        Object invoke(Map<String, Object> arguments, Caller caller);
    }

    public record Caller(String tenantId, java.util.Set<String> scopes) {
        public boolean hasScope(String scope) {
            return scopes != null && scopes.contains(scope);
        }
    }

    public record Update(long revision, boolean changed) {}

    private record Snapshot(long revision,
                            Map<String, ToolDefinition> tools) {}

    private final AtomicReference<Snapshot> current =
            new AtomicReference<>(new Snapshot(0, Map.of()));

    public Update upsert(ToolDefinition tool) {
        for (;;) {
            Snapshot before = current.get();
            Map<String, ToolDefinition> copy =
                    new LinkedHashMap<>(before.tools());
            ToolDefinition previous = copy.put(tool.name(), tool);

            // This exercise always treats a successful upsert as a change.
            // Schema/identity comparison can be added if you want to skip no-ops.
            Snapshot after = new Snapshot(
                    before.revision() + 1,
                    Collections.unmodifiableMap(copy));

            if (current.compareAndSet(before, after)) {
                return new Update(after.revision(), true);
            }
        }
    }

    public Update remove(String name) {
        for (;;) {
            Snapshot before = current.get();
            if (!before.tools().containsKey(name)) {
                return new Update(before.revision(), false);
            }

            Map<String, ToolDefinition> copy =
                    new LinkedHashMap<>(before.tools());
            copy.remove(name);

            Snapshot after = new Snapshot(
                    before.revision() + 1,
                    Collections.unmodifiableMap(copy));

            if (current.compareAndSet(before, after)) {
                return new Update(after.revision(), true);
            }
        }
    }

    public List<ToolDefinition> visibleTools(Caller caller) {
        Snapshot snapshot = current.get();
        List<ToolDefinition> result = new ArrayList<>();
        for (ToolDefinition tool : snapshot.tools().values()) {
            if (caller.hasScope(tool.requiredScope())) {
                result.add(tool);
            }
        }
        return List.copyOf(result);
    }

    public Object call(
            String name, Map<String, Object> args, Caller caller) {

        Snapshot snapshot = current.get();
        ToolDefinition tool = snapshot.tools().get(name);
        if (tool == null) {
            throw new IllegalArgumentException("Tool unavailable");
        }
        if (!caller.hasScope(tool.requiredScope())) {
            throw new SecurityException("Tool unavailable");
        }
        // Real implementation must validate args against inputSchema
        // and verify tenant/resource permissions inside the handler.
        return tool.handler().invoke(args, caller);
    }

    public long revision() {
        return current.get().revision();
    }
}
```

**Intentional limitations of the example:**

- `inputSchemaJson` is only a descriptive field. The registry **does not yet parse/validate JSON Schema**. In real apps, validate schemas at registration time and validate arguments before dispatch; never rely on the model getting inputs right.
- `Caller` is illustrative. Identity and scopes must originate from a **trusted authentication context**, never directly from a tool argument.
- `upsert` replaces tools of the same name; if a schema change breaks compatibility, Clients may hold stale metadata until refresh.
- The snippet does not yet emit MCP notifications or perform shutdown/cleanup of handler resources.
- `call` resolves the handler from a snapshot at invocation start. If a tool is revoked mid-execution, the accepted request may continue. For security-driven revocations, check authorization **immediately before side effects** and support cancellation where feasible.
- `Update.revision` aids internal coordination; never inject a custom revision field into standard MCP notifications without an agreed extension contract.

The code above solves **atomicity at the registry layer**. It does not by itself guarantee notification ordering across concurrent threads; that requires a dedicated coordinator.

## 6. Connecting the Registry to MCP Java SDK and Spring AI

Two layers must wire cleanly: **where the Server publishes tools** and **where Spring AI consumes tools via Clients**.

### 6.1. Static Catalog Case Using Spring AI `@Tool`

A Spring Boot Server can declare:

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public class OrderTools {

    @Tool(description = "Look up order status per caller permissions")
    public String lookupOrderStatus(
            @ToolParam(description = "Order ID") String orderId) {
        return "IN_TRANSIT"; // Sample data only.
    }
}
```

Then build `ToolCallbackProvider`:

```java
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ToolConfiguration {

    @Bean
    ToolCallbackProvider orderToolProvider() {
        return MethodToolCallbackProvider.builder()
                .toolObjects(new OrderTools())
                .build();
    }
}
```

This is a convenient registration approach for **tools known at startup**. Simply mutating a field on `OrderTools` or adding objects to an internal application list **does not guarantee** `MethodToolCallbackProvider` and the MCP Server republish schemas or automatically emit `list_changed`.

### 6.2. Dynamic Catalogs Need a Real Bridge

When implementing dynamically, check whether your locked MCP Java SDK/Starter version supports:

1. Adding, replacing, or removing tool specifications/handlers on the Server at runtime.
2. Advertising `tools.listChanged` only when the Server genuinely supports it.
3. Sending `notifications/tools/list_changed` to eligible Client sessions.
4. Handling `tools/list` from fresh snapshots, including permission-filtered catalogs.
5. Managing resources/transports cleanly across lifecycles and never sending notifications after a session closes.

Two sensible implementation approaches exist depending on version:

- **SDK provides dynamic registration APIs:** use the exact `add/remove/update` APIs, callbacks, and notification methods published by the SDK; avoid keeping a separate registry out of sync with the SDK's registry.
- **SDK only reads tools at startup:** use a custom Server adapter layer serving `tools/list`/`tools/call` from your app registry when allowed by the SDK/Starter, or opt for **Server restart / Client reconnect**. Never claim dynamic support after merely appending to an external Java `List`.

Pseudocode illustrating the design-level flow:

```text
onAdminRegisterTool(spec):
    requireAdminPermission()
    validateNameAndJsonSchema(spec)
    validateHandlerAndDependencies(spec)
    update = registry.upsert(spec)
    if update.changed:
        notificationQueue.enqueue(update.revision)

onNotificationWork(revision):
    for each activeEligibleMcpSession:
        if sessionSupportsToolListChanged(session):
            sendToolsListChangedNotificationUsingSdk(session)
        else:
            markRefreshRequiredForNextConnection(session)

onMcpToolsList(requestContext):
    principal = authenticateRequestOrSession(requestContext)
    return registry.visibleTools(principal)
           .map(toMcpToolMetadata)

onMcpToolsCall(name, args, requestContext):
    principal = authenticateRequestOrSession(requestContext)
    validateToolArgumentsAndAuthorization(name, args, principal)
    return registry.call(name, args, principal)
```

This is **pseudocode**; names like `notificationQueue.enqueue`, `sendToolsListChangedNotificationUsingSdk`, and `toMcpToolMetadata` **are not default MCP Java SDK APIs**. In real code, use the exact sync/async classes and lifecycles permitted by your SDK version.

### 6.3. Spring Boot Starters Are Not Automatic Hot-Reload Mechanisms

Starters typically perform auto-configuration: creating the MCP Server, transport, and wiring tool callback beans at startup. Mutating bean definitions at runtime or refreshing a Spring context **does not mean** the Server emitted notifications or Clients updated metadata.

Version-dependent capabilities include how the SDK loads tool specifications, how the Server sends notifications, and how Client adapters build callbacks. Document explicitly in your project:

| Question | How to Prove |
| --- | --- |
| Does Server support runtime add/remove? | After adding/removing, `tools/list` changes without restarting |
| Does Server emit notifications? | A real Client receives `notifications/tools/list_changed` |
| Does Client refresh tool metadata? | After notification, a fresh `tools/list` request is observed |
| Does Spring AI use the new tool? | `ChatClient` receives the new callback via its mechanism and executes real `tools/call` |
| Do revoked tools stop executing? | Direct `tools/call` after revocation is rejected |
| Does security stay intact? | Unauthorized Clients neither see nor execute the tool |

## 7. Emitting Notifications After Commit, Handling Ordering and Delivery Failures

Notifications **must never fire while the registry is mid-update**. The right sequence:

1. Authenticate the admin operation and validate the new tool/schema/handler.
2. Commit the new snapshot in the registry; revision increments.
3. Enqueue the change event onto an ordered internal dispatch queue.
4. Send `notifications/tools/list_changed` to connected, compatible sessions.
5. Clients receive the notification and refresh via `tools/list`.
6. Monitor timeouts, closed sessions, or lost events; provide periodic or proactive refresh convergence when needed.

A common concurrency issue:

```text
T0: revision = 10, tools = [lookup]
T1: Admin A adds create_ticket -> revision = 11
T2: Admin B removes create_ticket -> revision = 12
T3: Notification for revision 12 reaches Client before revision 11
T4: Client refreshes tools/list -> sees only [lookup]
T5: Late notification for revision 11 arrives -> Client refreshes redundantly
```

This is not necessarily data corruption, because the notification only signals **that the catalog changed**, carrying no payload or revision in standard format. Yet out-of-order events cause **redundant refreshes** and extra load. Prefer a sequential dispatcher or coalescing rapid updates into one notification over a short window.

**Do not treat notifications as a durable business event queue.** MCP notifications are not event sourcing; a disconnected Client can miss events. Clients must re-fetch the active catalog upon reconnecting, and hosts can trigger proactive refreshes when stale metadata is suspected.

### When Should Notifications NOT Be Sent?

- The change failed to commit.
- A "remove tool" action left the catalog unchanged.
- The session is closed or the Server is shutting down.
- The session lacks a message-delivery channel, or the implementation does not advertise `listChanged`.
- An internal change does not affect that session's catalog, schemas, or permissions; coalesce or skip notifying that session per design.

If catalogs differ by tenant, be cautious: broadcasting to all sessions can leak the **fact** that a new tool exists, even if `tools/list` filters it out. Depending on security requirements, notify only relevant sessions; all catalog responses and execution permissions must still be enforced on the Server.

## 8. What Must the Client Do When Receiving Changes?

The `notifications/tools/list_changed` notification does not deliver the new list to the Client. A proper refresh cycle includes:

```mermaid
flowchart TD
    A["Client receives list_changed"] --> B{"Session active and<br/>supports refresh?"}
    B -->|No| C["Mark stale / handle reconnect"]
    B -->|Yes| D["Debounce/coalesce events"]
    D --> E["Call tools/list<br/>fetch all pages if cursor present"]
    E --> F{"Valid response?"}
    F -->|No| G["Preserve safe state,<br/>log error and bounded retry"]
    F -->|Yes| H["Compare names, schemas,<br/>descriptions, and permissions"]
    H --> I["Update cache/adapter<br/>for next model turn"]
    I --> J["Invoke tools/call<br/>Server re-checks permissions"]
```

Key notes:

- **Never merge the new catalog blindly into the old catalog.** `tools/list` returns the current snapshot; tools absent from it must be removed from Client presentation.
- If `tools/list` uses pagination, collect all pages before treating the catalog as complete. Never delete a tool merely because it appears on a later page.
- If fetching the new catalog fails, define a **fail-closed** policy for sensitive tools or force Server verification before the next call.
- A tool proposed by the model may be deleted before `tools/call`. The Server must process requests against current state rather than trusting stale Client caches.
- When a tool's input schema changes, tool calls prepared by the model from old metadata may fail validation; the host must explain or refresh context per policy.

### Specific Impact on Spring AI `ChatClient`

`ChatClient` supplies tool callbacks to the model per application configuration. A `ChatClient` already built with a static set of callbacks does not automatically mutate simply because the MCP Client refreshed `tools/list`. Options to evaluate include:

1. **Version-supported dynamically updating provider:** verify that new callbacks appear in the next model turn.
2. **Rebuilding per-turn configuration:** pull fresh callbacks from the MCP Client/adapter and supply them per request via the appropriate API.
3. **Re-initializing MCP Client or ChatClient at checkpoints:** used when Starters lack runtime refresh; requires handling conversations and in-flight calls carefully.

Test both **an existing ongoing conversation** and **a brand-new session**. Some apps sync metadata only when creating a session; if so, document that limitation clearly for users.

## 9. Concurrency: Adding/Removing Tools While `tools/call` Is In Flight

A dynamic registry is a **state and side-effect management** challenge, not just toggling list items in UI.

Consider this timeline:

```text
T0: Client calls create_support_ticket(requestId="req-19").
T1: Server checks permissions and begins creating ticket.
T2: Admin disables create_support_ticket.
T3: Another Client attempts to call create_support_ticket.
T4: Call from T0 commits ticket and prepares to send result.
```

Desired design:

- Requests arriving **after revocation takes effect** such as T3 must be rejected.
- Already-started requests like T0 follow the Server's **drain** or **cancel** policy; never assume removing a handler rolled back work.
- Write tools must ensure **idempotency**, transactions, and permission checks at the proper side-effect boundary.
- If the response is lost, the Client does not know whether the ticket was created. Never retry with a fresh key.
- If revoked due to a **critical security incident**, block in-flight requests before side effects where possible; cancel and mark state as uncertain if the backend partially executed.

### Revocation Strategies

| Strategy | How It Works | Best Suited For |
| --- | --- | --- |
| **Graceful drain** | Stop accepting new calls, wait for in-flight count to reach 0, then release handler | Planned maintenance, normal version rollout |
| **Immediate reject + cooperative cancellation** | Reject new calls and signal cancellation to running calls | Urgent revocation, though rollback is not guaranteed |
| **Versioned coexistence** | Keep `tool_v1` and `tool_v2` during migration | Breaking schema updates |
| **Restart and reconnect** | Controlled Server stop and startup with new catalog | SDK/Starter lacks dynamic registry support |

To support draining, use a per-tool in-flight counter paired with an application-owned `ACTIVE`/`QUIESCING`/`REMOVED` state. Atomically coordinate **accepting calls and incrementing the counter** with transitioning to `QUIESCING`; checking a boolean and incrementing separately introduces a race condition.

**Avoid deadlocks:** never synchronously close the Spring ApplicationContext inside a tool handler while the framework waits for that handler to return. Use a proper lifecycle coordinator, deadlines, and shutdown initiated from an owning layer.

## 10. Security: Tool Lists and Execution Permissions

A tool list can expose names and descriptions revealing internal capabilities. If an MCP Server serves multiple tenants or roles, design both a **tool discovery policy** and an **execution policy**.

Example permissions:

| Mock Principal | `lookup_order_status` | `create_support_ticket` | `admin_disable_tool` |
| --- | --- | --- | --- |
| `alice` — tenant `alpha`, `orders:read` | Yes | No | No |
| `ops-alpha` — `orders:read`, `tickets:write` | Yes | Yes | No |
| `platform-admin` — catalog admin rights | Per separate business grant | Per separate business grant | Admin rights when authenticated |

**Never** treat catalog administration rights as automatic permission to read/modify business data. Tool enable/disable controls should go through an authenticated, audited admin channel—not sit exposed by default as an MCP tool any user can ask the model to call.

Principles:

1. Derive tenant and scopes from identities verified by the Server/gateway. Never trust a `tenantId` put into tool arguments by the model.
2. Filter `tools/list` if policy or implementation supports it; still check permissions on **every** `tools/call`.
3. Permissions can change without the shared registry changing; Clients need proper refresh or re-initialization rather than relying solely on registry notifications.
4. Never store secrets, tokens, sensitive internal URLs, or customer data inside schemas or descriptions.
5. Tool management updates require an audit trail: who, when, why, which revision, which policy.
6. Tools loaded from external plugins must have source, schema, behavior, and permissions audited before publishing; metadata returned to LLMs can be abused for instruction injection.

### Caution When a Server Serves Multiple Clients

Over STDIO, one Server typically runs as a child process bound to one host. Over Streamable HTTP, one Server can handle many sessions with varying permissions. Hence dynamic catalogs may need **per-session** filtering; never share a cached tool list from tenant `alpha` with tenant `beta`.

If changing the schema of a global tool, target change notifications to affected sessions. If only one principal's roles changed, invalidate stale metadata or rely on re-authentication on fresh requests. Never treat `listChanged` as a complete authorization system.

## 11. How STDIO and HTTP Affect Notifications

| Attribute | STDIO | Streamable HTTP | Legacy HTTP+SSE |
| --- | --- | --- | --- |
| Communication channel | Process `stdin/stdout` | HTTP POST; JSON or SSE responses; GET SSE if supported | Separate GET SSE + POST message endpoints |
| Server-to-Client notifications | Over transport while session lives and SDK supports | Depends on valid spec/SDK Server→Client stream and lifecycle | Follows legacy SSE and session mechanics |
| Typical session count | Usually one host per subprocess | Multiple concurrent sessions/clients possible | Depends on legacy implementation |
| Notification loss risks | Host closes stdin, process dies, EOF | Proxy/stream drops, session expires, reconnects | SSE drops, endpoint/session failures |
| Recovery approach | Re-initialize and call `tools/list` | Re-initialize/refresh per contract and version | Legacy reconnect per SDK and re-fetch catalog |
| Diagnostic logs | Route logs to `stderr`, never pollute `stdout` | Inspect HTTP status, headers, SSE, JSON-RPC | Inspect GET SSE and POST messages |
| Common misconception | Thinking mutating a Java List notifies Client immediately | Thinking HTTP delivers all notifications without a stream | Assuming any SSE event means `list_changed` |

**An MCP capability flag does not mean transport support is actually wired.** For instance, an HTTP Server advertising `tools.listChanged=true` without a working path to push notifications to Clients is a misconfiguration to fix—or stop advertising the capability until truly supported.

When a Client **does not** listen for or react to notifications, the practical pattern is refreshing the tool catalog at defined lifecycle checkpoints (reconnect, new session initialization, or user action), while the Server continues protecting calls against stale catalogs.

## 12. Distinguishing Notifications from Errors During Tool Changes

Several states are easily conflated:

| Observation | Meaning | How to Handle |
| --- | --- | --- |
| Server emits `notifications/tools/list_changed` | Catalog may have changed | Re-call `tools/list`; do not expect a JSON-RPC response to the notification |
| Client calls removed tool, Server returns JSON-RPC `error` | Request rejected at protocol/dispatch level per contract | Compare tool name against updated catalog |
| Tool still exists yet handler returns `result.isError=true` | Controlled tool execution failure | Apply business error code/retry policy |
| Client disconnects before receiving notification | Transport/lifecycle failure | Reconnect and re-discover |
| `tools/list` returns empty list | Either no tools exist, or permission/registration bug | Check capabilities, principal, and registry |
| Client holds stale metadata yet fails calling new tool | Cache/adapter not refreshed or Server denied access | Refresh schema, check permissions and revision |
| New tool registration fails due to invalid schema | Update was not committed | Emit no notification; return structured admin error |
| Registry changed yet notification delivery failed | Server state is accurate, Client may be stale | Log, monitor, converge via reconnect refresh; do not blindly roll back |

For missing-tool errors, do not assume one **specific JSON-RPC error code** across every Server without verifying your SDK version. Standard JSON-RPC defines codes like `-32601` for **method not found** and `-32602` for **invalid params**, yet an unknown tool name inside `tools/call` follows the actual MCP/SDK contract.

Change notifications do not serialize tool execution ordering. A Client may already have handed an old tool to the LLM before the notification arrived; the Server decides whether that call proceeds.

## 13. Observability and Testing Catalog Changes

Log these operational events in structured format:

```text
registry_update_requested
registry_update_rejected
registry_revision_committed
tool_catalog_notification_queued
tool_catalog_notification_sent
tool_catalog_notification_failed
client_catalog_refresh_started
client_catalog_refresh_succeeded
client_catalog_refresh_failed
tool_call_rejected_unavailable
tool_call_denied_unauthorized
tool_call_completed
```

Each event can carry `timestamp`, `serverInstance`, internal `revision`, masked `sessionId` if sensitive, tool name, correlation ID, and outcome. Never log tokens, passwords, full arguments containing PII, or sensitive resource contents.

### Test Matrix

| Test ID | Scenario | PASS Expectation |
| --- | --- | --- |
| `REG-01` | Start with one default tool | `tools/list` shows `lookup_order_status` with right schema |
| `REG-02` | Add tool while Server runs | `tools/list` includes new tool without restart |
| `REG-03` | Remove existing tool | `tools/list` drops the tool; new calls rejected |
| `REG-04` | Add tool with duplicate name/different schema | Blocked by policy or explicit update; no two conflicting definitions |
| `REG-05` | New tool has invalid JSON Schema | Registry not committed and no change notification emitted |
| `REG-06` | Two concurrent updates | Consistent snapshot; revision drops neither update |
| `REG-07` | Update same name across multiple revisions | Final catalog holds one deterministic schema |
| `NOTIF-01` | Server advertises `listChanged=true` | Client receives notification when catalog changes |
| `NOTIF-02` | Client receives notification | Client re-calls `tools/list` and syncs catalog |
| `NOTIF-03` | Rapid consecutive updates | Client converges on latest state without infinite refresh loops |
| `NOTIF-04` | Session drops mid-notification | Server does not hang; Client reconnects and refreshes |
| `NOTIF-05` | Server lacks `listChanged` support | Does not falsely advertise capability; refresh/reconnect plan exists |
| `NOTIF-06` | Tool metadata changes while handler keeps name | Client receives updated schema/description after refresh |
| `AUTH-01` | `alice` lacks `tickets:write` | Cannot see or invoke `create_support_ticket` per policy |
| `AUTH-02` | `ops-alpha` has `tickets:write` | Sees and calls tool inside tenant `alpha` |
| `AUTH-03` | Client spoofs hidden tool name | Server checks permissions and rejects |
| `AUTH-04` | Role revoked mid-session | Post-revocation call blocked despite stale Client metadata |
| `AUTH-05` | Two tenants share HTTP server | No cross-tenant metadata/permission leakage |
| `CALL-01` | Tool removed while read-only call runs | Accepted call completes per drain/cancel policy |
| `CALL-02` | Write tool revoked mid-commit | No duplicate side effects; state verified |
| `CALL-03` | Model proposes tool from stale metadata | Server rejects safely; host refreshes appropriately |
| `CHAT-01` | Add tool and prompt via `ChatClient` | Evidence proves new callback invoked by model |
| `CHAT-02` | Remove tool and prompt via `ChatClient` | Removed tool neither advertised by host nor executed |
| `TRANS-01` | STDIO process disconnect | Client re-initializes with accurate catalog |
| `TRANS-02` | HTTP stream/session drop | Client recovers per version and refreshes catalog |
| `COMP-01` | Upgrade SDK/Starter | Registration/notification/refresh tests keep passing |
| `SHUT-01` | Server shutdown with queued notifications | Never sends to closed sessions; no leaked threads/resources |

If your implementation **lacks** runtime add/remove support, never mark `REG-02`/`REG-03` as PASS by merely mutating a registry outside the SDK. Record **N/A — SDK/Starter does not expose runtime APIs in current design**, and verify the **restart/reconnect** fallback. If the requirement strictly mandates restart-free dynamic updates, N/A means **requirements not yet met**.

### Minimal Concurrency Stress Test

A valuable test spawns parallel workers:

```text
Worker A: call tools/list 100 times.
Worker B: add and remove a tool across 20 revisions.
Worker C: call tools/call on the recently removed tool.
Worker D: receive list_changed and refresh tools/list.
```

Observations to verify:

- Zero malformed JSON responses from `tools/list`.
- Zero duplicate tool names inside any single snapshot.
- Removed tools accept zero new requests once revocation takes effect.
- Clients eventually converge on the active catalog.
- Zero data races, deadlocks, or concurrent modification exceptions.
- In-flight calls follow the documented drain/cancel policy.
- Logs identify the revision causing the change and why calls were rejected.

The point "once revocation takes effect" must be precisely defined—for example, when the new snapshot commits; concurrent requests right at that boundary follow the dispatcher's admission policy.

## 14. Complete Hands-On Exercise: Toggling the Ticket Creation Tool

Suppose the Server initially publishes only `lookup_order_status` for users with `orders:read`. The ticketing system is now ready and operations wants to enable `create_support_ticket` for `ops-alpha` holding `tickets:write`.

**Step 1 — Establish baseline:** Client connects over MCP, calls `initialize` and `tools/list`, recording names, input schemas, and actual `listChanged` capability.

**Step 2 — Register tool:** Server authenticates the admin request, validates the new tool's schema, backend endpoint, and idempotency policy, and commits the new snapshot.

**Step 3 — Emit change when supported:** If Server and transport support it, coordinator pushes `notifications/tools/list_changed` to relevant sessions. Otherwise, follow the pre-designed refresh/reconnect mechanism.

**Step 4 — Refresh Client:** Client receives notification, queries `tools/list`, and rebuilds callbacks for `ChatClient` per your app version's mechanism. User `alice` still lacks permission to create tickets.

**Step 5 — Invoke tool:** `ops-alpha` requests ticket creation with a host-managed `requestId`, confirmed per policy. MCP Server verifies permissions, arguments, and idempotency before writing.

**Step 6 — Revoke:** Admin disables the tool. Server commits the new snapshot; new calls are blocked while in-flight calls drain/cancel per operation type. Clients receive refresh signals when supported.

**Step 7 — Verify:** `tools/list` no longer lists the tool for matching sessions; direct calls to the old tool are rejected. `ChatClient` must not continue executing the revoked tool merely from cached metadata.

### Acceptance Report

```markdown
# Dynamic MCP Tool Catalog — Acceptance Report

Environment:
Spring Boot version:
Spring AI version:
MCP Java SDK version:
Negotiated MCP protocol version:
Transport / endpoint:
Tool catalog implementation:
Supports dynamic add/remove: YES / NO
Advertised tools.listChanged: true / false
Client refresh strategy:
ChatClient callback refresh strategy:
Authorization policy:

| Group | Test IDs | PASS/FAIL/N/A | Evidence |
| --- | --- | --- | --- |
| Registry | REG-01..REG-07 | | |
| Notification | NOTIF-01..NOTIF-06 | | |
| Authorization | AUTH-01..AUTH-05 | | |
| In-flight calls | CALL-01..CALL-03 | | |
| Chat integration | CHAT-01..CHAT-02 | | |
| Transport | TRANS-01..TRANS-02 | | |
| Compatibility | COMP-01 | | |
| Shutdown | SHUT-01 | | |

Evidence:
- Before/after tools/list responses:
- Received list_changed notification:
- Client refresh trace:
- ToolCallback/ChatClient invocation trace:
- Registry revision and audit event:
- Unauthorized-call rejection:
- In-flight outcome and idempotency result:

Decision: COMPLETED / NEEDS_WORK
```

Tests incompatible with your SDK version must document why clearly; never use "unsupported" to hide a mandatory exercise requirement. When the goal is **dynamic registration with notifications**, supply evidence of runtime updates, notification arrival at the Client, and `ChatClient` using the new catalog.

## 15. Common Pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Appending to a Java `List<ToolCallback>` assuming MCP knows | `tools/list` still returns stale catalog | Wire into actual registry/SDK runtime API or restart |
| Advertising `listChanged=true` without emitting notifications | Clients retain stale metadata | Advertise only when notification delivery actually works |
| Sending `list_changed` before committing | Refreshing Clients read old catalog | Commit snapshot first, then emit |
| Stuffing the entire tool list into standard notifications | Clients ignore custom payload, causing protocol mismatch | Send signal only and re-query `tools/list` |
| Removing a tool yet leaving its handler accepting calls | Revoked tool keeps executing | Share one source of truth for discovery and dispatch |
| Hiding a tool only from the list | Callers sending raw `tools/call` still run it | Enforce authorization inside handlers |
| Changing input schemas without managing compatibility | Clients/LLMs send legacy arguments | Version tools, test, and refresh metadata |
| Deleting handler immediately while write calls run | Transactions left in uncertain state | Drain/cancel with deadlines, transactions, and idempotency |
| Sharing first tenant's cached metadata across all HTTP sessions | Leaks tools or tenant access | Filter per principal/session and re-check on call |
| Treating dropped SSE as permanent notification loss | Client stuck on stale catalog | Reconnect and call `tools/list` to converge |
| Assuming `ChatClient` auto-refreshes alongside MCP Client | Model still sees old tools or misses new ones | Verify callback provider and per-turn wiring |

## 16. Self-Check Questions

1. How do `tools/list` and `notifications/tools/list_changed` differ in responsibility?
2. Why should a standard notification never be treated as a complete updated tool catalog?
3. When a Server advertises `tools.listChanged=true`, what must you observe to prove the feature genuinely works?
4. Why do immutable snapshots keep `tools/list` consistent while another thread updates the registry?
5. If two admins update concurrently, how do you prevent lost updates and out-of-order notifications?
6. A Client with a cached stale schema invokes a recently removed tool. How should Server and host respond?
7. Why do `@Tool` and `MethodToolCallbackProvider` not guarantee runtime hot reload automatically?
8. When a tool is revoked while a write transaction is committing, why can't you assume automatic rollback succeeded?
9. Where must authorization be enforced when tool catalogs vary by tenant?
10. How does an EOF failure on STDIO differ from a tool's `result.isError=true`?
11. When an HTTP Client misses `list_changed` due to a stream drop, how does it obtain the current catalog?
12. What evidence proves `ChatClient` genuinely adopted new tools and stopped using revoked ones?

**Takeaways:** **Dynamic tool registration** updates the MCP Server's source of truth for names, schemas, and handlers; **`notifications/tools/list_changed`** signals Clients to re-fetch the list via **`tools/list`** when supported by the session and implementation. Spring AI `ChatClient` uses the new catalog only when the application updates tool callbacks appropriately across its lifecycle. Across all transports, the Server must still enforce permissions, concurrency safety, in-flight call handling, and error boundaries before a catalog update can be considered safe.

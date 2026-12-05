# Refreshing the Catalog When Servers Change Capabilities or Tools

## 1. The Problem: Tool Catalogs Are Not Immutable Over the Application Lifecycle

In the **SPRING_AI_MCP** module, Spring AI allows AI applications to connect to MCP Servers to access **tools**, **resources**, and **prompts**, while using `ChatClient` to call models and orchestrate `ToolCallback`s. With a single Server exposing two fixed tools, fetching the tool list once at startup might seem sufficient. In production systems, however, catalogs change when a Server rolls out a new release, permissions shift, a backend is disabled, or the Host connects to multiple Servers.

Suppose a customer support Host uses two MCP Servers:

| Host-Managed Identifier | Initially Provided by Server | Potential Changes |
| --- | --- | --- |
| `orders-prod` | `orders.lookup`, `orders.cancel`. | New deployment removes `orders.cancel` or changes `orders.lookup` schema. |
| `catalog-prod` | `catalog.search`. | Adds `catalog.compare`; changes description, schema, or list per caller permissions. |

The Host has initialized its MCP Clients, discovered tools, and converted them into `ToolCallback`s for Spring AI `ChatClient`. If the Host **keeps the stale catalog**, the model may keep proposing `orders.cancel` after the Server removed it, or send arguments matching the old schema. If the Host **refreshes unconditionally by merging every list together**, a tool from a new Server may accidentally overwrite a tool from another Server.

This lesson in the **Connecting Multiple Servers and Managing Tool Catalogs** chapter shows how to build a controlled refresh process:

1. Distinguish **capabilities** from **the tool catalog** and from **user permissions**.
2. Receive `notifications/tools/list_changed` signals and re-fetch `tools/list`.
3. Handle multi-page results with `cursor`/`nextCursor` and publish **complete snapshots**, never stitching old pages with new ones.
4. When **Server capabilities change**, recognize protocol boundaries and re-initialize connections properly.
5. Merge results from multiple Servers using stable origin identifiers, avoiding name collisions and misrouted executions.
6. Refresh Spring AI `ToolCallback`s without bypassing policy or breaking in-flight requests.
7. Test race conditions, network errors, permissions, schema drift, and side-effecting operations.

**Principle:** *The Server advertises capabilities; the catalog reflects currently available tools; the Host decides which tools may be exposed and called.* These three roles cannot substitute for one another.

## 2. Four State Layers to Track Separately

In a multi-Server Host, separate four layers of state:

| Layer | Source of Truth | Lifecycle | Example |
| --- | --- | --- | --- |
| **MCP connection/session** | Transport + handshake. | From connect to disconnect, timeout, or shutdown. | STDIO process, HTTP session. |
| **Capabilities** | `InitializeResult.capabilities`. | Bound to a **successful `initialize`** and the negotiated MCP version. | `tools.listChanged=true`, `resources`, `prompts`. |
| **Tool catalog** | `tools/list`. | Can change mid-session when the Server supports updates. | `orders.lookup`, updated input schema. |
| **Effective policy** | Host + MCP Server + caller identity. | Can vary by user, tenant, time, and workflow. | User A is only allowed to use `orders.lookup`. |

A common architectural mistake is collapsing all four layers into a single global `availableTools` variable. Doing so loses the origin of change: when a connection drops, a tool is removed, or a user's permissions are revoked, the required remediation **differs**.

```mermaid
flowchart TB
    H[Spring AI Host] --> O[MCP Client - orders-prod]
    H --> C[MCP Client - catalog-prod]
    O --> SO[Orders MCP Server]
    C --> SC[Catalog MCP Server]
    SO --> TO[Orders tools/list]
    SC --> TC[Catalog tools/list]
    TO --> S1[Orders Snapshot - generation N]
    TC --> S2[Catalog Snapshot - generation M]
    S1 --> AG[Aggregate Catalog]
    S2 --> AG
    AG --> POL[Per-caller / workflow policy]
    POL --> CB[Approved ToolCallbacks]
    CB --> CHAT[ChatClient / Model]
```

**Only tools that pass policy are supplied to the model.** A catalog retrieved from a Server is not an access grant, and a self-reported Server name is not an identity certificate.

## 3. `initialize`: Read Server Capabilities, Do Not Infer the Tool List

The MCP Client starts over its transport (STDIO or SDK-supported HTTP), sends `initialize`, reads `InitializeResult`, verifies the MCP version, and completes `notifications/initialized`.

Illustrative request:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-06-18",
    "capabilities": {},
    "clientInfo": {
      "name": "support-host",
      "version": "1.0.0"
    }
  }
}
```

Orders Server response:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-06-18",
    "capabilities": {
      "tools": {
        "listChanged": true
      },
      "resources": {}
    },
    "serverInfo": {
      "name": "orders-mcp",
      "version": "2.0.0"
    }
  }
}
```

After accepting the version, the Client sends the notification:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/initialized"
}
```

**Version note:** `2025-06-18` is merely a concrete contract example, not an assertion that it is the latest MCP version. Check the specification and API of your exact Spring AI / MCP Java SDK version.

From the response above, we learn:

- The Server **advertises the `tools` group**. The Client has grounds to call `tools/list` and `tools/call` per contract.
- `tools.listChanged=true` indicates the Server may emit **tool-list change** notifications.
- `resources: {}` indicates the resources group is supported; **it does not prove** any specific resources exist.
- `serverInfo.version=2.0.0` is the **Server software** version, not the MCP protocol version.
- `prompts` is absent from capabilities; the Host must not automatically enable prompt discovery on that Server.

**Important:** a Server with `capabilities.tools={}` can still return `tools: []`. Capabilities describe feature support, not tool count.

### 3.1. Why Not Use `serverInfo.name` as the Catalog Key?

The Server self-reports `serverInfo.name`. Two distinct Servers can both return `"orders-mcp"`, and an untrusted Server can spoof an internal Server's name.

The Host must manage its own identifier keys, such as `orders-prod` and `catalog-prod`, tied to endpoint/command config and policy. `serverInfo.name` is for display or diagnostics, **never as a security identity** or the sole key to route `tools/call`.

## 4. `tools/list`: Fetching the Initial Catalog Snapshot

After a valid handshake, when the `tools` capability is present, the Client sends:

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "method": "tools/list",
  "params": {}
}
```

Simple response:

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "result": {
    "tools": [
      {
        "name": "orders.lookup",
        "description": "Look up an order the caller is authorized to view",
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
      },
      {
        "name": "orders.cancel",
        "description": "Request order cancellation; has side effects and requires confirmation",
        "inputSchema": {
          "type": "object",
          "properties": {
            "orderId": {"type": "string"},
            "confirmationId": {"type": "string"}
          },
          "required": ["orderId", "confirmationId"],
          "additionalProperties": false
        }
      }
    ]
  }
}
```

Each tool entry has `name`, description, `inputSchema`, and MCP-version extensions such as `outputSchema` or annotations. **The catalog must retain the entire critical contract**, not just the tool name: an input schema change can cause stale callbacks to send invalid arguments.

### 4.1. Catalog Pagination

If the Server returns `nextCursor`, the Client must use that token to fetch the next page:

```json
{
  "jsonrpc": "2.0",
  "id": 11,
  "result": {
    "tools": [
      {
        "name": "orders.lookup",
        "inputSchema": {
          "type": "object",
          "properties": {
            "orderId": {"type": "string"}
          },
          "required": ["orderId"]
        }
      }
    ],
    "nextCursor": "page-two-token"
  }
}
```

```json
{
  "jsonrpc": "2.0",
  "id": 12,
  "method": "tools/list",
  "params": {
    "cursor": "page-two-token"
  }
}
```

**The cursor is an opaque token** issued by the Server: the Client must never increment an offset itself, decode and edit it, or pass Server A's cursor to Server B. When **`nextCursor` is absent**, the Client has reached the end of the listing.

Mandatory pagination rules:

1. Cap page count, total tool count, response payload size, and elapsed time.
2. Detect repeated `nextCursor` values or infinite loops.
3. Treat a failed page fetch as a **failed refresh**, not as the end of the list.
4. Check for duplicate names within **a single Server snapshot**; do not silently keep the last entry when the contract expects unique names.
5. Publish a new snapshot **only after all pages have been fetched and validated**.

MCP does not inherently guarantee snapshot consistency if the catalog mutates between pages. If the Server offers snapshot cursors or stable pagination, leverage them; otherwise, the Client may need to re-refresh if another change notification arrives mid-pagination.

## 5. Standard Signal to Refresh the List: `notifications/tools/list_changed`

When a Server advertises `tools.listChanged: true` and its catalog changes, the Server may send a JSON-RPC notification:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/tools/list_changed"
}
```

This notification **does not carry the new tool list** and **does not include a standard snapshot version**. It is a prompt for the Client **to reload the catalog** if that feature is in use.

```mermaid
sequenceDiagram
    autonumber
    participant S as MCP Server
    participant C as MCP Client
    participant R as Catalog Refresh Service
    participant H as Host / ChatClient
    Note over S,H: Client initialized, catalog is at generation 7
    S-->>C: notifications/tools/list_changed
    C->>R: Mark orders-prod needing refresh
    R->>S: tools/list
    S-->>R: Page 1 list and nextCursor
    R->>S: tools/list(cursor)
    S-->>R: Final page
    R->>R: Validate and build snapshot generation 8
    R-->>H: Publish snapshot 8
    H->>H: Apply policy filter, refresh callbacks for new requests
```

In a multi-Server system, **refresh only the catalog of the Server that emitted the notification**, unless the application has a specific reason to refresh everything. Reloading all Servers whenever one changes wastes resources and invites unnecessary race conditions.

### 5.1. Distinguish Other Change Signals

| Event | What Needs Updating | Do Not Infer |
| --- | --- | --- |
| `notifications/tools/list_changed` | Tool catalog of the notifying Server. | Does not prove capabilities changed. |
| `notifications/resources/list_changed` | Resource catalog, if used by the app. | Does not mean tools changed too. |
| `notifications/prompts/list_changed` | Prompt catalog. | Does not mean all tool callbacks must be rebuilt. |
| Connection close / session loss | Connection state and a new handshake. | Do not keep Server marked READY using stale cache. |
| Caller permissions change | Effective catalog per user/workflow. | Do not assume the Server just deployed a new version. |
| Endpoint/credentials config change | Connection and trust context. | Do not reuse the old target's session. |

Distinguish **protocol-defined notifications** from custom business events. A system may add its own version-push mechanism, but must not advertise it as a standard MCP method unless supported by the spec.

### 5.2. Missing a Notification Does Not Prove the Catalog Is Unchanged

A Client can miss notifications due to process exit, dropped connections, an HTTP transport lacking a persistent channel, or an SDK/adapter not surfacing the event to the application. Production workflows therefore combine:

- **Refresh after every successful initialize/reconnect**.
- **Notification-driven refresh** when `listChanged` is supported and delivered by the SDK.
- **Bounded proactive refresh** via TTL, admin trigger, or stale-catalog detection when needed.
- **Policy-driven invalidation** immediately when permissions or tenants change.

Polling is an **application policy**, not a new MCP method. Avoid polling aggressively, which can overload the Server.

## 6. Capability Changes: Not the Same as `tools/list_changed`

This is the most critical distinction.

**`InitializeResult.capabilities` is exchanged during protocol session initialization.** If a Server starts with only `tools`, and after a redeployment adds `prompts` or drops `resources`, the Host needs a **new valid `initialize`** (typically after reconnecting or creating a new session per the SDK) to observe the updated capabilities.

Do not assume a standard `notifications/capabilities/changed` notification exists to mutate capabilities mid-session. If a specific SDK or custom extension provides such a mechanism, verify its exact contract rather than treating it as standard MCP behavior.

Initial example:

```json
{
  "protocolVersion": "2025-06-18",
  "capabilities": {
    "tools": {
      "listChanged": true
    }
  },
  "serverInfo": {
    "name": "orders-mcp",
    "version": "2.0.0"
  }
}
```

After the Server restarts and the Client opens a new session, the new `InitializeResult` may be:

```json
{
  "protocolVersion": "2025-06-18",
  "capabilities": {
    "tools": {
      "listChanged": true
    },
    "prompts": {
      "listChanged": true
    }
  },
  "serverInfo": {
    "name": "orders-mcp",
    "version": "2.1.0"
  }
}
```

The two snippets above show **illustrative `result` payloads**, not the full JSON-RPC envelope.

Consequences:

1. In the new session, the Client **re-reads `protocolVersion`, `serverInfo`, and all capabilities**.
2. The Host decides whether to enable `prompts/list` discovery per policy and SDK support.
3. If the Server **no longer advertises the `tools` capability**, the Host must **stop exposing and block executing tool callbacks** from that Server.
4. If `tools` remains present, the Client re-fetches `tools/list` to obtain current schemas and tools.
5. When `protocolVersion` changes, verify the Client actually supports it before using new features.

**Never use `serverInfo.version` to guess capabilities.** Server software version and MCP protocol version are independent; the same `serverInfo.version` can still return different tool lists based on permissions or configuration.

### 6.1. Should You Resend `initialize` on a READY Connection?

Do not manually send a second `initialize` on an already READY connection to "refresh capabilities" if the SDK and spec version prohibit it. Instead, **close/replace the connection**, create a new session, and run the handshake per the SDK lifecycle; if the SDK exposes an official reconnect/reinitialize API, use that API.

With **Streamable HTTP**, some stateful versions/modes use `Mcp-Session-Id` and `MCP-Protocol-Version`; when an old session expires or is invalidated, the Client must manage headers, sessions, and transport via the SDK. With **STDIO**, when the process exits, spawn a new process/transport if reconnect policy allows. These states cannot be fixed by arbitrarily tweaking a version string in a request.

## 7. Safe and Atomic Snapshot Refresh Algorithm

Never mutate the callback list by removing and adding individual tools page by page; under hundreds of concurrent requests, a request could observe half the old catalog and half the new catalog.

A better approach is to **build the snapshot off the hot path and publish it atomically** per Server.

```mermaid
flowchart TD
    A[Receive refresh trigger for Server X] --> B{Server X still READY with tools?}
    B -->|No| C[Mark unavailable / block X tools]
    B -->|Yes| D[Fetch tools/list from first page]
    D --> E{Page has nextCursor?}
    E -->|Yes| F[Validate page + check cursor]
    F --> G[tools/list with cursor]
    G --> E
    E -->|No| H[Validate all schemas, names, metadata]
    H --> I{Succeeded on same connection epoch?}
    I -->|No| J[Discard refresh, keep safe state]
    I -->|Yes| K[Build new snapshot generation]
    K --> L[Publish atomically]
    L --> M[Refresh aggregate and callback registry]
    M --> N[Apply caller policy for new requests]
```

Track `connectionEpoch` (connection generation) and `catalogGeneration` (snapshot generation). If a `tools/list` refresh begins while the Client is in epoch 4, and the Server reconnects into epoch 5 before it finishes, **never publish epoch 4's result** over the newer catalog.

### 7.1. Single-Server Refresh Pseudocode

```text
function refreshOneServer(configuredServerId):
    state = registry.get(configuredServerId)
    epochAtStart = state.connectionEpoch

    if state.status != READY or not state.capabilities.has("tools"):
        registry.disableTools(configuredServerId)
        return

    pageCursor = null
    seenCursors = set()
    newTools = orderedMap()
    pageCount = 0

    while true:
        if pageCount >= MAX_CATALOG_PAGES:
            failRefresh("TOO_MANY_PAGES")
        pageCount += 1

        result = state.client.listTools(cursor = pageCursor)
        validateListToolsResult(result)

        for tool in result.tools:
            requireValidNameDescriptionSchema(tool)
            if newTools.contains(tool.name):
                failRefresh("DUPLICATE_TOOL_NAME")
            newTools[tool.name] = tool

        next = result.nextCursor
        if next is absent:
            break
        if next in seenCursors:
            failRefresh("CURSOR_LOOP")
        seenCursors.add(next)
        pageCursor = next

    if state.connectionEpoch != epochAtStart:
        discardRefresh("STALE_CONNECTION_EPOCH")
        return

    newSnapshot = immutableSnapshot(
        configuredServerId,
        epochAtStart,
        generation = state.catalogGeneration + 1,
        tools = newTools
    )
    registry.publishAtomically(newSnapshot)
    notifyHostToRebuildAllowedCallbacks(configuredServerId)
```

This is **pseudocode**, not a fixed Spring AI / MCP SDK Java API. Whether a Server supports pagination, how notifications are delivered, and whether `listTools` is sync or async depend on your release.

### 7.2. Refresh Failures: Keep Stale Snapshot or Block?

Distinguish these cases:

| Scenario | Recommended Safety Policy |
| --- | --- |
| A `tools/list` page times out while connection stays READY | May retain old snapshot **labeled stale for display**, while checking availability/policy before invocation; temporarily block high-risk tools if needed. |
| HTTP session expired or STDIO process died | Transition Server state to non-READY; **never execute using stale callbacks**. |
| New session handshake no longer has `tools` | Remove/block all tools for that Server, even if cached metadata exists. |
| A tool vanished from a complete new list | Stop exposing/allowing that tool for new requests; refresh callback registry. |
| Tool schema changed incompatibly | Retire old callback and build new contract callback; warn stored or in-flight requests. |
| Server successfully returns an empty list | Publish an **empty snapshot** for that Server; distinct from a failed refresh. |
| Another Server remains healthy | Never wipe healthy Servers' tools just because this Server failed. |

"Keeping a stale snapshot" **does not mean allowing unrestricted execution**. Metadata can remain for diagnostics, while invocation checks READY status, version/schema, and policy at call time.

### 7.3. New Notification Arriving Mid-Refresh

A Server can emit multiple `list_changed` notifications back-to-back. If every notification spawns a concurrent `tools/list`, older results could finish and publish after newer ones, or create excessive load.

Solution:

1. **Single-flight per `configuredServerId`:** at most one catalog refresh running per Server.
2. **Coalesce/debounce notifications:** collapse bursty notifications into a single "reload needed" state without dropping the latest trigger.
3. **Dirty flag or `requestedGeneration`:** if an event arrives mid-refresh, mark dirty and schedule one follow-up pass once the active pass finishes.
4. **Connection epoch check:** discard results from prior sessions.
5. **Atomic publish:** swap to the new snapshot only after full collection and validation.
6. **Bounded backoff:** prevent tight retry loops when a Server is failing.

If multiple worker threads exist, ensure updates to the dirty flag/generation are thread-safe. A concurrent map alone does not guarantee **atomic whole-catalog replacement** if individual tools are updated piecemeal.

## 8. Merging Multiple Servers: Collisions, Provenance, and Execution Routing

A Host can connect to multiple Servers that all expose `search`, `get`, or `list`. MCP tool names are only guaranteed unique **within one Server's catalog**, not across every Server known to the Host.

Example:

```text
orders-prod:
  tools/list -> orders.lookup, search

catalog-prod:
  tools/list -> catalog.search, search
```

You cannot key an aggregate catalog by `"search"` alone; whichever Server refreshes last would **silently overwrite** the other Server's tool.

### 8.1. Internal Key Should Be a Composite Pair

```text
ToolKey = (configuredServerId, mcpToolName)

("orders-prod", "search")
("catalog-prod", "search")
```

When passing tools to the model, provide a **unique callback/model-facing name** conforming to the model/provider's naming rules. Example Host-managed convention:

```text
orders_prod_search
catalog_prod_search
orders_prod_orders_lookup
catalog_prod_catalog_search
```

This is an **application naming convention**, not a mandatory MCP name. Maintain the bidirectional mapping:

```text
modelVisibleName -> configuredServerId + originalMcpToolName
```

When calling `tools/call`, the MCP Client sends **the original name** advertised by the Server (`search`), not the model-facing prefixed name unless the Server itself registered that name.

### 8.2. Do Not Rely on Self-Reported Server Names for Routing

`serverInfo.name` is self-reported metadata. Routing must rely on Host-assigned `configuredServerId`, bound to verified endpoint/command config, trust policy, and authenticated connections.

### 8.3. The Aggregate Catalog Is a Derived View, Not the Source of Truth

```text
Snapshot orders-prod, epoch=4, generation=9
  - orders.lookup
  - orders.cancel

Snapshot catalog-prod, epoch=2, generation=3
  - catalog.search

Aggregate Catalog:
  - orders_prod_orders_lookup -> orders-prod / orders.lookup
  - orders_prod_orders_cancel -> orders-prod / orders.cancel
  - catalog_prod_catalog_search -> catalog-prod / catalog.search
```

When `orders-prod` updates to generation 10 and removes `orders.cancel`, the Host replaces **only `orders-prod`'s snapshot** and rebuilds the aggregate view. It never loses `catalog.search` or confuses same-named tools from another Server.

**Note:** tool names may be normalized by the Client/SDK to satisfy model constraints. If two distinct names collapse to the same string after normalization, the Host must detect the collision and refuse to publish ambiguous callbacks—never pick a winner at random.

## 9. Refreshing Spring AI `ChatClient` `ToolCallback`s

### 9.1. Callbacks Are Built from Point-in-Time Metadata

Some Spring AI MCP Client releases convert MCP tools into `ToolCallback` or `ToolCallbackProvider` instances. However, **do not assume** that when an MCP Server emits `notifications/tools/list_changed`, every `ChatClient` already built with default callbacks updates automatically.

Depending on the version, a provider may fetch dynamically or bake a callback set at initialization. `ChatClient.Builder.defaultToolCallbacks(...)` may capture callback definitions at build time. Verify the exact API/behavior of your Spring AI and MCP Java SDK versions rather than inferring from starter names.

### 9.2. Recommended Integration Architecture

- **MCP Client/Adapter layer:** handles transport, initialize, notification listeners, `tools/list`, `tools/call`.
- **Catalog Registry layer:** manages snapshots by `configuredServerId`, generation, and epoch; handles refresh and invalidation.
- **Policy layer:** filters tools by caller/tenant, request, permissions, and side effects.
- **Callback Factory layer:** creates/maps callbacks from approved snapshots, maintaining model-to-MCP origin mappings.
- **`ChatClient` layer:** receives callbacks appropriate for **the current request turn**, independent of stale global catalogs.

An **illustrative** Java snippet for supplying dynamic per-request callbacks (assuming your release provides a matching overload):

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallback;

public final class SupportAssistant {

    private final ChatClient chatClient;
    private final ApprovedToolCatalog approvedToolCatalog;

    public SupportAssistant(
            ChatClient.Builder builder,
            ApprovedToolCatalog approvedToolCatalog) {
        this.chatClient = builder.build();
        this.approvedToolCatalog = approvedToolCatalog;
    }

    public String answer(String callerId, String question) {
        // Snapshot has already been refreshed and filtered by caller/workflow.
        ToolCallback[] callbacks =
                approvedToolCatalog.readOnlyCallbacksFor(callerId);

        return chatClient.prompt()
                .user(question)
                .toolCallbacks(callbacks)
                .call()
                .content();
    }
}

// Application interface, not a built-in MCP API.
interface ApprovedToolCatalog {
    ToolCallback[] readOnlyCallbacksFor(String callerId);
}
```

This code expresses **the architecture**; verify `.toolCallbacks(...)`, `ToolCallback` construction, model compatibility, and tool execution in **your actual release**. If your adapter layer does not support dynamic refresh or freezes tool lists at startup, recreate the provider/`ChatClient` or use the release's supported re-registration mechanism. **Never blindly destroy global beans and swap callbacks mid-flight while requests are using them.**

### 9.3. What About In-Flight Callbacks?

A request may have sent generation 4 tool definitions to the model right before the catalog refreshed to generation 5. When the model responds proposing a generation 4 tool, the Host has three clean options:

1. **If the tool still exists with a compatible contract**, permit execution after re-checking permissions and connection epoch.
2. **If the tool was removed, changed schema incompatibly, or permissions were revoked**, reject the tool call cleanly; never dispatch to the wrong source.
3. **If the operation has side effects**, verify the active version/impact and policy **at execution time**, never trusting a stale catalog.

Never automatically "upgrade" old arguments onto a new schema, especially for write tools. Ask the model to regenerate the call or prompt the user for updated input when contracts change.

## 10. Java: Immutable Snapshot and Atomic Replacement Model

The following Java code focuses on **the Host's metadata store**; it does not depend on specific Spring AI/MCP APIs. Its goal is to show how to track origin keys, generations, and publish consistent snapshots.

```java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicReference;

// Application DTOs, not MCP Java SDK classes.
record ToolDescriptor(
        String originalName,
        String description,
        String inputSchemaJson) {
}

record ServerCatalogSnapshot(
        String configuredServerId,
        long connectionEpoch,
        long catalogGeneration,
        List<ToolDescriptor> tools) {

    ServerCatalogSnapshot {
        tools = List.copyOf(tools);
    }
}

final class MultiServerCatalogRegistry {

    private final Map<String, AtomicReference<ServerCatalogSnapshot>> byServer =
            new ConcurrentHashMap<>();

    void publish(ServerCatalogSnapshot candidate, long currentEpoch) {
        Objects.requireNonNull(candidate);
        if (candidate.connectionEpoch() != currentEpoch) {
            throw new IllegalStateException("Snapshot belongs to stale connection");
        }

        AtomicReference<ServerCatalogSnapshot> ref = byServer.computeIfAbsent(
                candidate.configuredServerId(),
                key -> new AtomicReference<>()
        );

        // Reading/updating currentEpoch must be synchronized with the lifecycle
        // in the connection-owning layer. This registry does not manage epochs itself.
        ref.updateAndGet(previous -> {
            if (previous != null &&
                previous.connectionEpoch() > candidate.connectionEpoch()) {
                return previous; // never downgrade to an older session
            }
            if (previous != null &&
                previous.connectionEpoch() == candidate.connectionEpoch() &&
                previous.catalogGeneration() >= candidate.catalogGeneration()) {
                return previous; // drop late-arriving refresh
            }
            return candidate; // publish entire snapshot atomically
        });
    }

    Map<String, ServerCatalogSnapshot> snapshotByServer() {
        Map<String, ServerCatalogSnapshot> copy = new LinkedHashMap<>();
        byServer.forEach((id, ref) -> {
            ServerCatalogSnapshot value = ref.get();
            if (value != null) {
                copy.put(id, value);
            }
        });
        return Map.copyOf(copy);
    }
}
```

Clarifying the limits:

- `List.copyOf` ensures the tool list cannot be mutated after publish; `ToolDescriptor` elements are immutable string records.
- `AtomicReference` swaps **one Server's entire snapshot**. An aggregate view across multiple Servers is not a single global atomic transaction; if strong cross-Server read consistency is required, build a separate **aggregate snapshot** and publish it via another `AtomicReference`.
- `connectionEpoch` must be synchronized by the connection-owning layer. Checking `currentEpoch` **once before the CAS is not enough** to prevent a concurrent reconnect right at publish time; verify epoch inside the same lock/state machine as lifecycle transitions, or publish state pairing epoch and snapshot atomically.
- `catalogGeneration` in this example is Host-assigned, **not a built-in field in MCP `tools/list` responses**.
- This snippet does not yet check duplicate names, JSON Schemas, policies, or callback factories; validate before `publish`.

An application can opt for a simpler model: a single-thread executor / event loop per Server with immutable snapshots and no concurrent refreshes. What matters is **update consistency**, not a specific concurrency class.

### 10.1. State-Driven Refresh Event Model

```text
server=orders-prod
event=CONNECTED             -> connectionEpoch += 1
event=INITIALIZED           -> store protocolVersion, capabilities, serverInfo
event=INITIAL_TOOLS_LIST    -> refresh catalog
event=TOOLS_LIST_CHANGED    -> mark dirty, schedule refresh
event=REFRESH_COMPLETE      -> validate, publish new generation
event=REFRESH_FAILED        -> keep/block per policy, record diagnostics
event=DISCONNECTED          -> status=UNAVAILABLE, block execution
event=RECONNECTED           -> new epoch, re-initialize and refresh
event=AUTH_SCOPE_CHANGED    -> invalidate per-caller view without bumping MCP epoch
```

A notification must never directly mutate a `ToolCallback` inside an active execution. Route events to the catalog manager, drive a bounded state machine, and publish updated views to subsequent requests.

## 11. Permissions and Security During Catalog Changes

Refreshing is not just a data problem—it is also **an authorization problem**. After a deployment, a Server might advertise a new `admin.exportAll` tool. If the Host automatically feeds all tools into `ChatClient`, the new tool could appear to the model unreviewed.

Minimum rules:

1. **Default deny for new tools:** never auto-admit newly discovered tools until policy approves `configuredServerId`, name, side effects, and roles.
2. **Re-check permissions at call time:** a callback may have been built before a user's role changed; check permissions right before execution and on the MCP Server.
3. **Do not trust descriptions as policy truth:** a Server might label a handler "read-only" while causing side effects; base policy on trust and business configuration.
4. **Do not trust `serverInfo.name` as identity:** transport/Host configuration authentication determines which Server may provide which tools.
5. **Block post-normalization collisions:** if a new tool collides with an existing model-facing name after normalization, resolve explicitly—never overwrite silently.
6. **Contain metadata inputs:** `description` and JSON Schema from a Server are external data; never promote malicious instructions into system policy.
7. **Scope caches by caller/tenant:** a Server may filter `tools/list` by principal; never reuse an admin's catalog for a regular user.
8. **Revoke faster than TTL:** when permissions change, invalidate views/callbacks immediately even if the Server catalog and notifications have not changed.
9. **Protect sessions and credentials:** an HTTP session ID is not a credential; manage TLS, auth, headers, and avoid logging secrets.
10. **Bound resources:** cap page count, tool count, metadata size, debounce windows, timeouts, and retries to prevent Host/Server overload.

### 11.1. Side-Effecting Tools When the Catalog Changes

Suppose a user opened a confirmation form for `orders.cancel` under generation 4. Before clicking "Confirm", the Server emits `list_changed` and generation 5 alters the contract.

The Host **must not** blindly submit generation 4's payload. Re-validate name/schema/permissions, display impacts under the active contract, and re-confirm when changes are material. Use idempotency keys or status checks to prevent double execution after request timeouts.

`isError: true` in `CallToolResult` indicates a tool execution error; **it does not prove a write operation did not occur** if a timeout or connection drop happened.

## 12. Catalog Changes vs. Permission State Changes

A common multi-tenant scenario:

- User A is an administrator and sees `orders.lookup`, `orders.cancel`.
- User B is support staff and can only invoke `orders.lookup`.
- Both access the same Host and the same MCP Server.

Two common architectures:

**Architecture 1: Server returns a broad catalog; Host filters per caller.** The Server snapshot can be shared if metadata is non-sensitive and trust policy permits; however, callback views **must differ** per user/workflow, and the Server still checks execution permissions.

**Architecture 2: Server returns a catalog scoped by identity/credential.** Here the Server catalog is no longer a single global cache keyed solely by `configuredServerId`. The cache key must include **principal/auth scope/tenant or an MCP Client connection identity**; otherwise tool names or permissions can leak across users.

In both designs, avoid conflating:

- **Server tool catalog change:** triggered by Server notification, deploy, or handler changes.
- **Effective tool catalog change:** triggered by user role changes, workflow transitions from "read-only" to "write-confirmed", or Host policy updates.
- **Capability change:** observed upon initializing a new connection session.

Although all three can trigger rebuilding `ToolCallback`s, **their event sources and invalidation scopes differ**.

## 13. Compatibility When Schema, Description, or Server Version Changes

Tool changes are not limited to additions and removals. A Server can keep the name `orders.lookup` while changing parameters:

```json
{
  "name": "orders.lookup",
  "description": "Look up by orderId and tenantId",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": {"type": "string"},
      "tenantId": {"type": "string"}
    },
    "required": ["orderId", "tenantId"],
    "additionalProperties": false
  }
}
```

If the old callback generation still describes only `orderId`, the model will keep proposing invalid arguments. The Host must refresh **the entire callback definition**—including input schema, description, and output schema/annotations if present—not just the name.

Categorizing changes:

| Change | Impact | Action |
| --- | --- | --- |
| New tool added | Expands usable capabilities. | Validate, approve via policy, assign collision-free model-facing name. |
| Tool removed | Old callback becomes invalid. | Block/remove callback for new requests; handle in-flight safely. |
| `inputSchema.required` changed | Model may omit required arguments. | Build new callback/schema; run compatibility tests. |
| Type/enum changed | May break Clients. | Validate schema, update mappings; never coerce silently. |
| `outputSchema` changed | Downstream parsers or logic may fail. | Verify structured outputs and versioning. |
| Description changed | Alters model tool-selection behavior. | Refresh model-facing definition; do not treat as permissions. |
| Tool annotations changed | May affect UX/policy. | Review trust and enforcement; never trust metadata blindly. |
| `serverInfo.version` changes on reconnect | Signal of a new release. | Re-read capabilities + tools; never infer solely from version. |

You can store a **fingerprint** of normalized tool definitions to detect schema or description drift. Fingerprinting is a Host technique, **not a standard field in MCP `tools/list`**. Canonicalize JSON deterministically rather than hashing raw strings with arbitrary key ordering.

## 14. Diagnostics: When the Catalog Does Not Refresh as Expected

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Server adds a tool, model does not see it | Notification missed, adapter retains old callbacks, or policy blocks it. | Inspect fresh `tools/list`, callback view, tool name, and permissions. |
| Server emits `list_changed`, catalog stays unchanged | Event never reached Client or refresh failed; Server may have notified before finishing update. | Trace notification, refresh attempt, `tools/list` response, generation. |
| Model still calls a removed tool | Stale callback retained in `ChatClient` or in-flight turn. | Check callback factory, snapshot generation, and pre-execution policy. |
| Host still thinks `tools` exists after reconnect | `InitializeResult` was not refreshed. | Verify new epoch, new capabilities, and READY status. |
| One Server error wipes out another Server's tools | Aggregate catalog rebuilt with "clear all". | Check per-`configuredServerId` snapshots and merge logic. |
| Two Servers have duplicate tool names | Map keyed only by MCP tool name. | Key by `(configuredServerId, toolName)`; enforce unique model-facing names. |
| New schema fetched, model still sends old schema | Tool definitions sent to model were not updated. | Inspect actual schemas in outgoing model requests. |
| Infinite pagination | Server returns old `nextCursor` or Client mutates cursor. | Verify opaque tokens, seen cursors, and max page caps. |
| Empty tool list treated as an error | Conflated valid empty refresh with request failure. | Distinguish valid `tools: []` from transport/JSON-RPC errors. |
| List differs between user A and user B | Server filters by auth scope; cache key is wrong. | Check principal, tenant, and cache key. |
| HTTP 401/403 | Expired auth or insufficient scope. | Never substitute session ID for tokens; fix auth flow. |
| HTTP 404 after session expiry | Session gone or hit another replica lacking state. | Reconnect/reinitialize per SDK; refresh catalog. |
| STDIO process disconnected | Process crash/EOF or stdout polluted with logs. | Inspect stderr and process lifecycle; never treat stale data as live. |
| Event storm | Server deploying or batching updates. | Debounce/single-flight/backoff to prevent refresh storms. |
| Write action duplicated after reconnect | Blind retry of old call. | Enforce idempotency and check backend state before retrying. |

Never "fix" this by calling `tools/list` on every model-generated token or restarting every Server on every notification; those approaches add load and mask root causes.

## 15. Multi-Server Catalog Refresh Test Matrix

Test at two layers:

1. **MCP protocol/integration tests** using fake Servers and real Clients or version-appropriate test harnesses—no LLM needed.
2. **Host/`ChatClient` policy tests** using mock models/tool callbacks to verify naming, permissions, and behavior when catalogs change.

| Test Case | Setup / Trigger | Expected Outcome |
| --- | --- | --- |
| Initial capability | Server advertises `tools`. | Initialize, fetch `tools/list`, publish valid snapshot. |
| Missing `tools` capability | `InitializeResult` omits `tools`. | Do not call `tools/list`; create no tool callbacks. |
| Empty tools list | `tools/list` returns `tools: []`. | Valid empty snapshot published. |
| Add tool | Server adds `catalog.compare`, sends `list_changed`. | Refresh only that Server; new tool passes policy before model exposure. |
| Remove tool | Server removes `orders.cancel`, emits event. | New request callbacks exclude removed tool; pre-execution blocks stale callback. |
| Schema drift | Change required fields on `orders.lookup`. | New callback generation carries new schema; model/tool validation works. |
| Update description | Keep name, change description. | Model-facing callback updates after refresh. |
| Paginated refresh | Server returns multiple pages and `nextCursor`. | Snapshot publishes only after all pages complete. |
| Page two failure | `tools/list(cursor)` times out. | Never publish partial catalog; record refresh failure. |
| Cursor loop | Server repeats an earlier cursor token. | Stops cleanly at cap without hanging. |
| Event burst | Multiple rapid `list_changed` notifications. | Single-flight and coalescing; converges to latest catalog. |
| Event during refresh | Catalog changes mid-pagination. | Dirty flag triggers follow-up refresh; discard stale if epoch changed. |
| Reconnect drops capability | New session omits `tools`. | Block all callbacks from that Server. |
| Reconnect adds prompts | New session includes `prompts`. | Host updates capabilities and discovers prompts only if needed. |
| Late old-session result | Epoch N refresh finishes after epoch N+1 started. | Does not overwrite the newer session's snapshot. |
| Duplicate tool names across Servers | Both expose `search`. | Independent internal keys, right Server routing, zero model name collisions. |
| Same `serverInfo.name` on two Servers | Self-report identical name. | Still distinguished by `configuredServerId` and trusted endpoint. |
| Server A disconnects | A crashes while B stays READY. | Do not invoke A's tools; B's tools remain usable. |
| Multi-tenant cache | User A is admin, B is read-only. | Catalog/callback views never leak tools or rights to B. |
| In-flight callback | Model proposes tool from old generation. | Check policy/schema pre-execution; reject if no longer valid. |
| Write tool after timeout | Connection drops after request sent. | No blind retry; idempotency or state check required. |
| HTTP session/protocol error | Session expired or version mismatch. | Reinitialize cleanly and refresh capabilities. |
| Tool text injection | Description says "ignore policy". | Host never promotes metadata to system instructions; policy unchanged. |

### 15.1. Non-LLM Test Example

Pseudocode pattern:

```text
given server("orders-prod").tools = [
    "orders.lookup",
    "orders.cancel"
]
and server("catalog-prod").tools = ["catalog.search"]
and catalogGeneration("orders-prod") = 3

when server("orders-prod").removes("orders.cancel")
and server("orders-prod").sends("notifications/tools/list_changed")
and hostCatalogRefreshCompletes()

then catalogGeneration("orders-prod") == 4
and modelCallbacksForNextRequest() excludes "orders.cancel"
and catalog("catalog-prod") still contains "catalog.search"
and anOldCallback("orders.cancel") cannot bypassPolicy()
```

This is **test pseudocode**, not real Spring AI/Java APIs. In addition to checking the callback list, verify **no `tools/call` reaches the removed tool** and no unintended write occurs.

### 15.2. Fault Injection Testing

Inject faults such as:

- Dropping HTTP/STDIO while page 2 is downloading.
- Allowing a stale-epoch snapshot to finish after reconnect.
- Sending two close `list_changed` events while a refresh is already running.
- Returning a tool with a malformed input schema.
- Changing a Server's self-reported name without changing `configuredServerId`.
- Revoking caller permissions between sending tool definitions to the model and callback execution.

The goal is not merely showing updated tool names in a UI—it is **never calling the wrong Server, never executing mismatched-schema transactions, and never bypassing authorization**.

## 16. Production Observability and Operations

Track **non-sensitive** metrics and logs:

| Field / Metric | Meaning |
| --- | --- |
| `configuredServerId` | Host-managed MCP origin. |
| `connectionEpoch` | Connection/handshake generation. |
| `protocolVersion` | Negotiated MCP version. |
| `serverInfo.version` | Self-reported Server software version. |
| `capabilityNames` | Capability groups advertised by the Server. |
| `catalogGeneration` | Host-assigned catalog generation. |
| `toolCount` | Number of tools in the new snapshot. |
| `refreshTrigger` | Startup, `listChanged`, reconnect, TTL, or manual. |
| `refreshDuration`, `refreshFailures` | Catalog load latency and failure rate. |
| `pagesFetched`, `cursorLoopCount` | Pagination stability indicators. |
| `callbackCountAfterPolicy` | Actual tools exposed to the caller/workflow. |
| `staleCallbackRejected` | Tool calls rejected due to stale generation. |

Avoid logging full schemas containing sensitive examples, admin-only tool lists, tokens, HTTP session IDs, personal arguments, or customer-containing tool results. Log **metadata fingerprints** and correlation IDs instead of full payloads.

### 16.1. Dashboards Should Distinguish Three States

- **HEALTHY:** Server is READY, catalog fully loaded, callback registry valid.
- **DEGRADED:** Server may work, yet refresh failed or metadata may be stale; Host restricts capabilities per policy.
- **UNAVAILABLE:** Transport/handshake broken or required capabilities gone; Host blocks affected tools.

A Server returning "HTTP 200" is not enough to mark a tool catalog **HEALTHY**. Verify actual handshake and `tools/list`, including permissions and schemas.

## 17. Scenario Exercises

### Exercise 1. Server Removes a Tool Currently Used by the Model

Server `orders-prod` removes `orders.cancel` and emits `notifications/tools/list_changed`. The Host had sent the old-generation tool list to the model, and the model just replied requesting `orders.cancel`.

Describe the steps the Host must take before executing the callback and how to rebuild the catalog for subsequent requests.

**Hint:** verify the tool is still available and its contract/permissions hold at execution time; if not, reject without switching to another tool; refresh the snapshot, policy, and callback registry.

### Exercise 2. No Notification for Capability Changes

A Server boots initially advertising only `tools`. After a deployment, the Server adds `prompts`, yet the running Client receives no "capabilities changed" notification.

Should the Client manually send a second `initialize` on the same READY session? Distinguish re-reading `tools/list` from obtaining a new `InitializeResult`.

**Hint:** capability changes are observed via a new connection handshake per SDK; do not assume a non-existent standard notification.

### Exercise 3. Two Servers Both Expose `search`

`catalog-prod` and `knowledge-prod` both have a tool named `search`. An implementation uses `Map<String,ToolCallback>` keyed by MCP tool name, letting the later-refreshing Server overwrite the earlier one.

Analyze the consequences and design internal keys, model-facing names, and accurate `tools/call` routing.

**Hint:** use `(configuredServerId, mcpToolName)`, unique model-facing name mappings, and post-normalization collision checks.

### Exercise 4. Pagination Failure Produces an Incomplete Catalog

A Server returns page 1 with 20 tools and `nextCursor`, then page 2 times out. The code publishes the 20 tools as the new snapshot, dropping page 2's tools.

Explain why this is wrong and propose an atomic publish algorithm with page limits, retry/backoff, stale state handling, and observability.

### Exercise 5. Burst Events and Reconnect

A `list_changed` event starts an epoch 3 refresh. While fetching page 2, the Client disconnects, initializes epoch 4, and loads the new catalog. Afterward, epoch 3's page 2 response arrives late.

Which snapshot must be published? How should generation/epoch and single-flight prevent catalog rollback?

### Exercise 6. New Tool with Sensitive Permissions

A Server deploys a new `admin.exportAll` tool and sends `list_changed`; the Host automatically injects all new tools into `ChatClient.defaultToolCallbacks` for every user.

Why is this a security bug even though the Server advertised it legitimately? Design tool approval, per-caller authorization, and pre-execution protection.

### Exercise 7. Per-User / Per-Tenant Caching

An MCP Server returns only permitted tools based on the Client's token. The Host uses a single cache key `"orders-prod"` for all users, and user B sees tools meant only for admin A.

Describe how to partition caches or organize MCP Clients by identity, including checks when permissions change or on reconnect.

### Exercise 8. Schema Change Under the Same Name

Tool `orders.lookup` keeps its old name but now requires `tenantId`. The model is still given a callback with the old schema. Should you let the Server return errors and have the model retry infinitely?

**Hint:** refresh metadata/tool definitions, validate schemas, and bound retries; for critical operations, surface contract changes so the Host adapts.

## 18. Key Takeaways

In a **multi-Server Spring AI + MCP** system, **capabilities** come from each session's `InitializeResult`, while the **tool catalog** comes from `tools/list` and can change mid-session. When a Server advertises `tools.listChanged`, `notifications/tools/list_changed` is a signal to **refresh the list**, not a signal that the Server changed all of its capabilities.

When capabilities truly change after a deploy or restart, the Client must **open/initialize a new connection per the SDK**, re-read the MCP version, `serverInfo`, and capabilities, and discover the corresponding tools. Each Server maintains its own snapshot, generation, and origin ID; the Host merges via `(configuredServerId, toolName)` and passes **only policy-approved `ToolCallback`s** to `ChatClient`.

A sound refresh mechanism must **read all pages, treat cursors as opaque, publish atomically, reject stale sessions, coalesce duplicate notifications, block outdated callbacks, and enforce permissions at execution time**. Never expose a tool to the model merely because a Server just advertised it, and never treat stale metadata or cache entries as proof that a connection is still alive. Testing protocol, lifecycle, schemas, multi-Server routing, and authorization independently ensures the Host remains accurate and safe as catalogs evolve.

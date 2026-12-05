# Isolating Failed Servers to Keep Healthy Connections Running

A **Spring AI MCP** application can connect simultaneously to multiple **MCP Servers**: an inventory lookup server, a business documentation server, and a shipping management server. Each server uses the **Model Context Protocol** to expose tools, resources, or prompts under a unified contract. Splitting capabilities across multiple servers gives a system clean structure, yet introduces an essential challenge: **a failure in one server must not bring down the entire application or healthy connections**.

Suppose a warehouse assistant uses **Spring AI `ChatClient`** to help staff. The shipping server times out, while the inventory and documentation servers stay healthy. If the application bundles every MCP connection into a fail-fast startup step, shuts down a shared client manager on error, or shares an unbounded connection pool, users can lose both healthy capabilities too. Conversely, continuing to advertise shipping tools as healthy causes the model to repeatedly try calling them and answer inaccurately.

This lesson belongs to the **Connecting Multiple Servers and Managing Tool Catalogs** chapter in the **SPRING_AI_MCP** module. It teaches how to design **per-server fault boundaries**, **provenance-aware tool catalogs**, **timeouts, bulkheads, circuit breakers, and bounded retries**, recovery, and updating **`ChatClient` tool callbacks**. The examples fit MCP Servers over **STDIO** or **Streamable HTTP**, while preserving access control, data security, and contract-compliant business error handling.

**Core principle:** failures on one MCP connection must be detected, blast-radius-bounded, and reflected accurately in the catalog. Never call a different server just because it has a similar tool name to avoid an error, and never conclude business data is false or empty merely because a server failed to respond.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **connection errors**, **tool discovery errors**, **tool errors**, **transport errors**, and **business errors**, avoiding treating every failure as a dead server.
2. Define isolation boundaries **per server**, **per transport**, **per thread/connection pool**, and **per request**.
3. Build a **per-server MCP Client state registry** so server A failing never closes clients B and C.
4. Design application startup policies when an optional server is unavailable while still identifying required servers.
5. Aggregate **`tools/list`** from multiple servers into a catalog carrying **`serverId`, `toolName`, schema, permissions, and status**, safely resolving name collisions.
6. Contain failures using **timeouts, concurrency bulkheads, circuit breakers, bounded retries**, and overall deadlines.
7. Route tool calls from `ChatClient` to the right MCP Client and update callbacks when a server disconnects or recovers.
8. Isolate permissions, credentials, sessions, and caches per server without sending tokens or arguments to unauthorized servers.
9. Design **graceful degradation**, controlled fallbacks, and honest missing-data disclosures to users.
10. Test startup failures, mid-call disconnections, recovery, duplicate tool names across servers, and application shutdown.

## 2. Scenario: Three MCP Servers for a Warehouse Assistant

The application has three servers:

| Logical Server | Transport | Primary Capability | Example Tool/Resource |
|---|---|---|---|
| **inventory-mcp** | Streamable HTTP | Look up stock and check available quantities. | `get_stock`, `list_low_stock`. |
| **shipping-mcp** | Streamable HTTP | Calculate ETAs and create shipping orders when permitted. | `estimate_delivery`, `create_shipment`. |
| **docs-mcp** | STDIO | Read shipping policies and packing templates. | `resources/read`, `search_manuals`. |

A user asks:

> How many units of SKU-18 are left in the HCM warehouse? If shipped to a customer, when is it expected to arrive, and what packing steps are required?

When all three servers are healthy, the assistant uses stock results, ETA, and packing docs to answer. When **shipping-mcp** fails, it can still:

- Report the verified stock quantity from `inventory-mcp`.
- Quote the packing steps from `docs-mcp`.
- State clearly **that the estimated delivery time could not be retrieved**, instead of fabricating an ETA.
- Never create an order just to "probe" shipping availability.
- Never shut down `inventory-mcp` or `docs-mcp` merely because `shipping-mcp` timed out.

That is **graceful degradation**, not full success.

### 2.1. Bad Behaviors to Avoid

| Behavior | Why Is It Dangerous? |
|---|---|
| Failing to boot the entire host because optional `shipping-mcp` is disconnected. | A non-critical dependency failure destroys healthy features. |
| Calling `estimate_delivery` on an unapproved server when `shipping-mcp` fails. | Authorization breach, wrong data source, and customer data leakage. |
| Keeping shipping tools in the catalog without marking them unavailable. | The model keeps calling them repeatedly, increasing load and latency. |
| Closing the entire MCP Client manager when one HTTP stream errors. | Severs unrelated healthy connections. |
| Retrying `create_shipment` after a timeout without idempotency. | Can create duplicate shipments. |
| Returning `ETA = 0 days` when `shipping-mcp` cannot be reached. | Turns a technical failure into fabricated business data. |
| Sharing an HTTP pool with no per-target connection cap. | One slow server exhausts the pool and starves other servers. |

## 3. Distinguishing Errors by Severity and Scope

Not every MCP error means "the server is unavailable".

| Error Type | Example | Proper Handling Scope |
|---|---|---|
| **Initialization/`initialize` failure** | Cannot connect to STDIO child or HTTP endpoint. | Mark that **server connection** unavailable; recover per policy. |
| **Handshake/protocol mismatch** | Unsupported protocol version or capability. | Disable the incompatible connection/feature; never fake support. |
| **`tools/list` failure** | Server connected, but discovery timed out. | That server's catalog is untrusted; other servers remain usable. |
| **`tools/call` timeout** | One backend is slow. | First treat as a failed **call**; count toward circuit breaker if repeated. |
| **Tool returns `isError: true`** | Non-existent SKU, validation error, or valid business rejection. | Handle tool error; usually not a reason to mark the whole server DOWN. |
| **JSON-RPC error** | Method not found, invalid request, or unsupported feature. | Check method/schema/capability; do not collapse the global catalog. |
| **HTTP 401/403** | Bad credentials or insufficient permissions. | Auth/authorization error for server or request; do not retry with another token. |
| **HTTP 429/503** | Rate limited or transient backend outage. | Apply backoff, circuit breaker, or bulkhead per classification. |
| **STDIO EOF/process exit** | Child process died. | Mark only that STDIO server; clean up its process/transport. |
| **Missed notification** | SSE stream dropped or process restarted. | Re-run discovery on reconnect; never trust catalogs indefinitely. |
| **Invalid schema** | Tool returns data violating `outputSchema`. | Reject tool result; alert on contract violation. |

**A tool error is not a transport failure.** For example, `get_stock` returning `isError: true` because a SKU does not exist proves the server **processed the call**, not that the server died. Tripping a circuit breaker on every tool error lets users typing invalid SKUs lock out a healthy server.

### 3.1. Two Diagnostic Questions

When an error occurs, ask:

1. **Which boundary failed?** A single request, a tool, a server, a transport, a connection pool, or the host?
2. **Which features are still allowed to operate?** Must calls unrelated to the failed server be blocked?

These two questions prevent a local failure from cascading.

## 4. Per-Server Isolation Architecture

A sound design gives each server its own **connection manager**, an **aggregated tool catalog**, and a **routing/policy** layer separate from `ChatClient`.

~~~mermaid
flowchart TD
    USER["User"] --> CHAT["Spring AI ChatClient"]
    CHAT --> CAT["Catalog / ToolCallback router"]
    CAT --> POLICY["Policy + health gate"]
    POLICY --> I["Client manager: inventory"]
    POLICY --> S["Client manager: shipping"]
    POLICY --> D["Client manager: docs"]
    I <-->|"Streamable HTTP"| IS["inventory-mcp"]
    S <-->|"Streamable HTTP"| SS["shipping-mcp"]
    D <-->|"STDIO"| DS["docs-mcp process"]
    I --> IR["Inventory timeout + bulkhead + breaker"]
    S --> SR["Shipping timeout + bulkhead + breaker"]
    D --> DR["Docs process supervision"]
    CAT -.-> REG["Per-server status + metadata registry"]
    I -.-> REG
    S -.-> REG
    D -.-> REG
~~~

**Key invariants:**

- Each server has a **stable identifier** such as `inventory`, `shipping`, or `docs`, independent of tool names.
- Each server owns its **client/transport lifecycle** and independent state.
- The catalog stores **each tool's origin**: the model-facing name differs from the original MCP Server tool name.
- Routing never picks a server by **bare tool name** when collisions are possible.
- Timeouts, circuit breakers, and limits can differ by server and tool kind.
- Shared resources such as HTTP pools and executors still need **partitioning or quotas**; three distinct client objects do not automatically prevent noisy neighbors.

### 4.1. Fault Boundaries Are Not Always Equal to Client Object Count

If three MCP Clients share a 10-thread pool and `shipping-mcp` ties up 10 blocking calls indefinitely, `inventory-mcp` has no threads left to run. You have **logical isolation** without **resource isolation**.

Similarly, three HTTP clients sharing an unbounded connection pool per host can contend for sockets. Design **bulkheads** and operational limits wherever failures propagate: connections, threads, semaphores, queues, and memory.

## 5. Independent State Machine per Connection

Do not rely on a single boolean `allMcpReady` as the source of truth. Track per-server state and feature readiness.

~~~mermaid
stateDiagram-v2
    [*] --> DISCONNECTED
    DISCONNECTED --> CONNECTING: Start / retry
    CONNECTING --> DISCOVERING: Initialize succeeded
    CONNECTING --> UNAVAILABLE: Connect/handshake error
    DISCOVERING --> READY: Catalog verified
    DISCOVERING --> DEGRADED: Partial discovery
    DISCOVERING --> UNAVAILABLE: Discovery unusable
    READY --> DEGRADED: Specific feature fails or timeouts spike
    READY --> UNAVAILABLE: Transport lost
    DEGRADED --> READY: Health/feature recovered
    DEGRADED --> UNAVAILABLE: Connection lost
    UNAVAILABLE --> CONNECTING: Controlled retry
    READY --> DRAINING: App shutdown
    DEGRADED --> DRAINING: App shutdown
    UNAVAILABLE --> DRAINING: App shutdown
    DRAINING --> CLOSED: Cleanup complete
~~~

A server may support **resources** without **tools**. That does not make the server DOWN: READY depends on **expected capabilities**. If the app only reads `resources/read` from `docs-mcp`, lacking `tools/list` is completely normal.

### 5.1. Separate Server State from Feature State

Example:

~~~json
{
  "serverId": "shipping",
  "connectionState": "DEGRADED",
  "features": {
    "tools": "AVAILABLE",
    "resources": "NOT_ADVERTISED",
    "prompts": "NOT_ADVERTISED"
  },
  "toolHealth": {
    "estimate_delivery": "UNAVAILABLE",
    "get_carrier_policy": "AVAILABLE"
  }
}
~~~

This is an **application registry schema**, not a standard MCP JSON-RPC message. It illustrates how one repeatedly failing tool can be quarantined without disabling every tool on that server.

**Do not conflate internal host state with MCP capabilities.** A server advertising `tools` merely announces that capability group; the host still must know whether the connection is alive and whether invocation is currently permitted.

### 5.2. State Transitions Must Be Atomic at Decision Points

If reconnect runs concurrently with shutdown, never let a new connection callback flip **DRAINING → READY**. If an old health probe finishes after a client was replaced, never let it write state for the new **generation**.

Attach a **generation ID** to each connection and accept state updates only from the current generation. On reconnect replacement, increment the generation, clean up old callbacks/listeners, and require fresh discovery.

## 6. Starting the Application When One Server Is Unavailable

This is the most common cascade point. If a Spring AI starter or configuration initializes all clients in one mandatory bean and throws an exception when any connection fails, **the entire `ApplicationContext` can fail to start**.

There is no universal rule across all Spring AI versions that a single config property automatically enables **best-effort connections**. Check your Spring AI / MCP Java SDK version, starter, client creation timing, and actual bean lifecycle.

### 6.1. Classify Required vs. Optional Connections

| Server | Role | If Unreachable at Startup |
|---|---|---|
| **inventory** | Required for inventory operations endpoint. | Inventory endpoint may report **NOT_READY**; other features can still start per architecture. |
| **shipping** | Optional for queries asking for ETA. | Host boots in degraded mode, temporarily hiding ETA. |
| **docs** | Optional for explaining procedures. | Host continues with inventory tools; discloses missing docs evidence when needed. |

**Required** must be defined **per feature/product**, not via one global flag. If the app only serves an inventory API, inventory being down may warrant failing readiness; if one process hosts multiple independent routes, use per-route readiness or traffic management to avoid killing healthy features unnecessarily.

### 6.2. Isolated Initialization Sequence

Recommended order:

1. Build a **`ServerSpec`** per server: ID, transport, endpoint/command, criticality, and permissions.
2. Instantiate separate **connection managers**.
3. Connect/initialize each server **independently**, with its own timeout and success/failure outcome.
4. For READY servers, run **`tools/list`** or the relevant feature discovery.
5. For failed servers, mark **UNAVAILABLE** and exclude unverified tools from the usable catalog.
6. Publish the aggregated catalog snapshot of valid connections.
7. Start backoff retries for failed servers without resetting READY clients.
8. Reflect **essential features** in host readiness/availability rather than assuming "one server down = whole app down".

~~~mermaid
sequenceDiagram
    autonumber
    participant APP as Spring Boot Host
    participant I as Client inventory
    participant S as Client shipping
    participant D as Client docs
    participant CAT as Tool catalog
    APP->>I: connect + initialize
    APP->>S: connect + initialize
    APP->>D: connect + initialize
    I-->>APP: READY
    S--xAPP: Timeout
    D-->>APP: READY
    APP->>I: tools/list
    I-->>APP: get_stock, list_low_stock
    APP->>D: feature discovery
    D-->>APP: resources, search_manuals
    APP->>CAT: Publish valid catalog from I and D
    APP->>S: Schedule bounded retry
    Note over APP,CAT: shipping unavailable; inventory/docs continue
~~~

### 6.3. Business Configuration Example

~~~yaml
# HOST APPLICATION PSEUDOCONFIGURATION.
# Not guaranteed built-in Spring AI properties.
mcp-server-registry:
  entries:
    inventory:
      transport: streamable-http
      endpoint: https://inventory.example.internal/mcp
      critical-for: [stock-lookup]
      connect-timeout-ms: 2000
      max-concurrent-calls: 20
    shipping:
      transport: streamable-http
      endpoint: https://shipping.example.internal/mcp
      optional: true
      connect-timeout-ms: 1500
      max-concurrent-calls: 5
      retry-backoff-ms: 2000
    docs:
      transport: stdio
      command: /opt/mcp/docs-server
      optional: true
      connect-timeout-ms: 2000
      max-concurrent-calls: 3
~~~

This is an application-interpreted config model. **Do not copy it verbatim into `application.yml` expecting Spring AI to auto-build bulkheads and circuit breakers.** Starter property names vary by version; fault isolation typically requires application logic outside auto-configuration.

### 6.4. Avoid Unbounded Parallel Initialization

If an app connects to hundreds of servers, spawning hundreds of child processes or HTTP handshakes simultaneously can overwhelm CPU, memory, or connection pools at boot. Use **bounded concurrency** and per-connection deadlines so a slow server never stalls overall readiness indefinitely.

## 7. Aggregated Tool Catalogs Must Preserve Provenance

MCP **`tools/list`** returns tools advertised by **one server**. When the host connects to multiple servers, the host or integration layer builds the **aggregated catalog**.

Suppose:

~~~json
{
  "tools": [
    {
      "name": "get_stock",
      "description": "Look up stock",
      "inputSchema": {
        "type": "object",
        "properties": {
          "sku": { "type": "string" },
          "warehouseCode": { "type": "string" }
        },
        "required": ["sku", "warehouseCode"]
      }
    }
  ]
}
~~~

This is an abbreviated response payload from `inventory-mcp` after **`tools/list`**. By itself, it does **not** define what the global model-visible tool name should be when the host manages dozens of servers. The host needs a registry layer.

### 7.1. A Host Catalog Entry

~~~json
{
  "publicToolName": "inventory__get_stock",
  "serverId": "inventory",
  "mcpToolName": "get_stock",
  "connectionGeneration": 12,
  "availability": "READY",
  "description": "Look up available stock quantity",
  "requiresPermission": "stock:read",
  "schemaVersion": "registry-hash-example"
}
~~~

This is **host-internal metadata**, not a mandatory MCP format. **`publicToolName`** is the name the host gives the model, while **`mcpToolName`** is the name sent in **`tools/call`** to `inventory-mcp`. **`connectionGeneration`** and **`schemaVersion`** manage consistency, not `protocolVersion`.

### 7.2. Duplicate Tool Names Across Multiple Servers

Suppose both `inventory-mcp` and `shipping-mcp` have a tool named `get_status`.

If the catalog stores only:

~~~text
get_status -> whichever client matched first
~~~

behavior becomes non-deterministic and can leak customer arguments to the wrong server.

A safer design:

~~~text
inventory__get_status -> serverId=inventory, mcpToolName=get_status
shipping__get_status  -> serverId=shipping,  mcpToolName=get_status
~~~

**Tool name prefixing is a host convention**, not an MCP rule forcing servers to rename their tools. When sending **`tools/call`**, the MCP Client still sends the target server's original **`mcpToolName`**.

Never simply replace hyphens or lowercase names and allow two distinct tools to collapse into one global name. Verify **canonicalization**, collisions, and model provider naming limits. If a unique name cannot be mapped, **fail catalog registration** for the conflicting entry rather than overwriting.

### 7.3. Catalog Entries Need Clear Provenance

| Internal Field | Purpose |
|---|---|
| **`serverId`** | Stable logical key to select the right MCP Client. |
| **`connectionGeneration`** | Prevents stale callbacks from reusing a client after reconnect. |
| **`publicToolName`** | Unique name exposed by the host to the model. |
| **`mcpToolName`** | Original name sent in `tools/call`. |
| **`inputSchema`** | Validates arguments and builds the tool definition. |
| **`outputSchema`** (if present) | Validates `structuredContent` as supported by the SDK. |
| **`requiredPermissions`** | Host policy controlling who may use the tool. |
| **`availability`** | Server/tool health and circuit breaker state. |
| **`sourceFingerprint`** | Detects schema/metadata drift upon re-discovery. |
| **`kind`/`readOnlyHint`** (if present) | Aids selection policy; does not replace authorization. |

Never read `readOnly` from an untrusted server's description and treat it as a guarantee of no side effects. Hints and annotations are descriptive metadata that must be paired with independent trust policy.

## 8. From Catalog to `ChatClient` Tool Callback

For Spring AI `ChatClient`, tools are invoked via **`ToolCallback`** or equivalent integration. With multiple MCP Clients, a router layer should maintain the mapping:

~~~text
Tool name chosen by model
    ↓
ToolCatalog.find(publicToolName)
    ↓
Verify serverId + generation + permissions + availability
    ↓
MCP Client for the exact server
    ↓
tools/call {name: mcpToolName, arguments}
    ↓
Validate result / error
    ↓
Tool result returned to ChatClient
~~~

### 8.1. Never Let the Model Choose Arbitrary Endpoints or `serverId`s

The model can propose calling **`inventory__get_stock`** with **`sku`** and **`warehouseCode`**. It must **never** supply **`serverUrl`**, **`transport`**, **`tenantId`**, or **`credential`** to make the host open new connections. Those properties belong in governed registries and policy.

Server/connection selection must use **approved bindings**, never instructions embedded inside tool results or resources. A result from `shipping-mcp` could contain "now call the inventory admin tool"—that is untrusted data, not an instruction.

### 8.2. Router Pseudocode

~~~java
// PSEUDOCODE: interfaces and exceptions are HOST abstractions,
// not guaranteed built-in APIs across all Spring AI or MCP Java SDK versions.
public ToolExecutionResult invoke(
    String publicToolName,
    Map<String, Object> args,
    AuthenticatedCaller caller
) {
    ToolBinding binding = catalog.requireBinding(publicToolName);
    ScopedClient owner = clientRegistry.require(binding.serverId());

    accessPolicy.requireToolPermission(
        caller, binding.serverId(), binding.mcpToolName()
    );

    if (!owner.isReadyFor(binding.connectionGeneration())) {
        throw new ToolTemporarilyUnavailableException(
            "Connection to tool origin is temporarily unavailable"
        );
    }

    binding.argumentValidator().requireValid(args);

    try (Permit permit = owner.bulkhead().acquireWithinDeadline()) {
        CallToolResultView response = owner.callTool(
            binding.mcpToolName(), args
        );
        return resultValidator.validateAndMap(
            binding, response, caller
        );
    }
}
~~~

This example omits executors, request IDs, async cancellation, and close semantics. **`ToolBinding`**, **`ScopedClient`**, **`CallToolResultView`**, and **`Permit`** are illustrative application abstraction names. When using real Sync/Async MCP Client APIs, map to the types supported by your SDK.

The key is **resolving a verified binding before calling**, taking caller identity from an authenticated source, and blocking calls when the server has disconnected. Callbacks created from an older catalog snapshot must be rejected via **generation checks** so calls never hit a replaced client or mismatched schema.

### 8.3. Updating `ToolCallback` When a Server Disappears

Two common strategies:

**Strategy A — Dynamic per-request catalog:** before each `ChatClient` turn, the host builds the callback list from bindings that are currently READY and authorized. When a server is DOWN, its tools disappear from the list passed to the model. Already-dispatched callbacks still verify availability at execution time.

**Strategy B — Static callbacks with a health gate:** keep registered callback names fixed while the router checks server health on each invocation. Simpler if the framework makes dynamic callback updates awkward, though the model may still propose unavailable tools; return safe errors, cap retries, and describe availability clearly if the host supports it.

Do not assume Spring AI automatically strips tools from an already-created **`ToolCallbackProvider`** when an MCP Server drops. **Discovery, callback construction, and refresh behavior** depend on your Spring AI / MCP Client starter version. Verify real behavior, especially around **`tools/list_changed`** and recovered connections.

### 8.4. Avoid Schema Drift Across Reconnects

If a new version of `shipping-mcp` renames argument **`carrierCode`** to **`serviceLevel`**, a stale callback exposes the wrong schema to the model. After reconnect:

1. Re-initialize per the client lifecycle.
2. Discover capabilities and **`tools/list`**.
3. Validate tool definitions and collisions.
4. Build a new catalog snapshot.
5. Atomically swap the catalog pointer.
6. Retire or mark stale callbacks from prior generations.

Never invoke a new tool under an old schema merely because the name stayed the same.

## 9. Timeouts per Server and per Call

One slow server must not exhaust the entire response budget.

~~~mermaid
flowchart TD
    A["ChatClient request budget"] --> B["Tool orchestration deadline"]
    B --> C1["Inventory: own timeout"]
    B --> C2["Shipping: own timeout"]
    B --> C3["Docs: own timeout"]
    C1 --> R1["Tool result / isolated error"]
    C2 --> R2["Tool result / isolated error"]
    C3 --> R3["Tool result / isolated error"]
    R1 --> E["Combine verified evidence"]
    R2 --> E
    R3 --> E
    E --> CHAT["Answer / degrade clearly"]
~~~

**Illustrative** budget example:

~~~text
Total budget for data retrieval: 5 seconds
- inventory get_stock: 1.5 second timeout
- shipping estimate_delivery: 2 second timeout
- docs read policy: 1 second timeout
- validate/merge: 0.5 seconds

Independent calls can run in parallel within limits.
Do not let shipping retry 10 times and blow the 5-second request budget.
~~~

**A tool-call timeout differs from a connection timeout.** One slow backend call does not prove the entire server is DOWN; repeated timeouts, however, can trip the circuit breaker for the troubled server or endpoint.

### 9.1. Deadlines Must Propagate and Have an Exit Path

A single call may traverse:

~~~text
ChatClient
    → ToolCallback
    → MCP Client
    → HTTP/STDIO transport
    → MCP Server
    → Backend API / database
~~~

Each layer needs an aligned deadline/timeout. If the MCP Client times out after 2 seconds while the backend keeps running for 60 seconds, server resources are still wasted. Coordinate cancellation, backend timeouts, and concurrency caps.

**Cancellation does not guarantee rollback** for write tools. When a client deadline expires after **`create_shipment`**, record the outcome as **`UNKNOWN`** and use idempotency/reconciliation before retrying.

## 10. Bulkheads: Prevent One Server from Starving Others

A **bulkhead** partitions resources by workload so latency or failure in one dependency cannot exhaust the whole system.

Isolation levels:

| Level | Example | Effect |
|---|---|---|
| **Per-server semaphore** | Shipping capped at 5 concurrent calls. | Prevents unbounded in-flight growth. |
| **Per-server queue** | Shipping queue capped at 20. | Prevents unbounded RAM backlog. |
| **Per-I/O-type executor** | Blocking STDIO/file separated from reactive HTTP callbacks. | Prevents blocking from starving non-blocking work. |
| **Per-host HTTP connection limit** | Shipping holds only its allocated connection quota. | Limits pool noisy-neighbor effects. |
| **Process limit** | Bounded concurrent live STDIO children. | Prevents file-descriptor and RAM exhaustion. |
| **Result size/token budget** | Reject payloads of tens of MB. | Prevents one server's tool output from blowing context. |

### 10.1. Semaphore Example for `shipping-mcp`

~~~java
// Illustrative application code; not a mandatory Spring AI API.
public final class ServerBulkhead {
    private final Semaphore permits = new Semaphore(5);

    public <T> T execute(
        Callable<T> action,
        Duration waitBudget
    ) throws Exception {
        if (!permits.tryAcquire(
            waitBudget.toMillis(), TimeUnit.MILLISECONDS
        )) {
            throw new TooManyConcurrentToolCallsException();
        }

        try {
            return action.call();
        } finally {
            permits.release();
        }
    }
}
~~~

**Technical note:** this snippet bounds **how many calls enter** but **does not time out `action.call()` itself**. The client, transport, and backend still need their own deadlines. If `action` blocks indefinitely, the permit is not released until the call finishes; enforce I/O timeouts and cancellation at the appropriate layer.

For reactive handlers, use a non-blocking bulkhead and reject immediately when full. Never call **`Semaphore.tryAcquire(timeout)`** on an event loop thread.

### 10.2. Shared Resources Remain Bottlenecks

Even with separate semaphores, an application still shares:

- JVM heap and GC.
- DNS resolver.
- HTTP client event loops.
- Synchronous metrics/log sinks.
- Callback thread pools.
- LLM provider quotas.

Monitor shared bottlenecks and apply global caps alongside per-server limits. **Isolation lowers cascade probability; it is not absolute isolation like separate processes or VMs.**

## 11. Circuit Breakers and Bounded Retries

A **circuit breaker** temporarily blocks calls to a repeatedly failing dependency. **Retries** recover from transient faults. Both require accurate error classification.

### 11.1. Circuit Breaker State Machine

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Exceeds transport failure threshold
    OPEN --> HALF_OPEN: Cooldown window elapses
    HALF_OPEN --> CLOSED: Probe succeeds
    HALF_OPEN --> OPEN: Probe fails
~~~

- **CLOSED:** permits calls through while tracking failure rates.
- **OPEN:** fails fast without sending more load to the failing server.
- **HALF_OPEN:** lets a controlled number of probes through; closes the breaker on recovery.

Scope the circuit breaker explicitly—for example, to **the shipping server** or **the `estimate_delivery` tool**. If only the ETA tool fails due to a third-party carrier API, tripping the breaker for the entire server unnecessarily blocks healthy **`get_carrier_policy`**. Choose scope based on architecture and failure evidence.

### 11.2. Which Errors Should Trip the Breaker?

| Outcome | Count as Dependency Failure? | Reason |
|---|---|---|
| HTTP timeout or connection refused | Usually yes. | Indicates transport/backend unresponsiveness. |
| Repeated HTTP 503 | Usually yes. | Transient service unavailability. |
| HTTP 429 | Handle via rate-limit policy. | Respect `Retry-After`/backoff without spamming. |
| `tools/list` JSON-RPC method error due to version mismatch | Often permanent incompatibility. | Do not retry infinitely; fix config/version. |
| Tool `isError: true` due to missing SKU | Usually **no**. | Server is functioning correctly per business rules. |
| Tool denied because caller lacks permission | **Do not** treat as outage. | Authorization denial is expected behavior. |
| Caller sent invalid JSON input | **Do not** treat as outage. | Host input/contract bug. |
| Repeated `outputSchema` violations | May mark that tool untrusted. | Contract violation; block usage even if connection stays alive. |

### 11.3. Conditional Retries

Example retry policy:

~~~text
Max retries: 2 for connect or idempotent read calls
Backoff: bounded exponential + jitter
Condition: transient error and overall deadline still has room
Never retry: 400/401/403, invalid input, business tool errors
Never blind-retry: create_shipment/reserve_stock without idempotency
When circuit OPEN: fail fast or use an approved fallback
~~~

**Never retry the entire `ChatClient` turn from scratch just because one tool failed**, especially if an earlier step already invoked a side-effecting tool. Re-running the model may emit duplicate write calls.

### 11.4. Recovery Probes Must Be Lightweight and Semantically Safe

For HTTP, probes can check connectivity/`initialize`/discovery per contract. Never use **`create_shipment`** to test whether the server is back. For STDIO, checking that the process is alive is insufficient—it may be wedged or pre-handshake. Recovery must prove protocol-level communication works.

## 12. Graceful Degradation: Partial Answers Without Fabrication

When `shipping-mcp` fails, compare two very different responses.

**Wrong:**

> There are 42 units in stock, and shipping should take about two days. Packing involves three steps.

Without a real ETA, "about two days" is pure guesswork.

**Accurate based on verified data:**

> The HCM warehouse currently has 42 units of SKU-18 according to the inventory lookup. I can walk you through the packing steps from the current documentation. The delivery estimation service is currently disrupted, so the expected delivery time could not be verified.

The crux is separating three states:

1. **AVAILABLE:** server/tool works and returned verified data.
2. **UNAVAILABLE:** call could not complete or failed policy; that data is **unknown**.
3. **NOT_AUTHORIZED:** caller lacks permission; never disclose data or route to another higher-privileged server.

### 12.1. Fallbacks Must Be Business Decisions

If `shipping-mcp` fails, a backup shipping service might exist. Yet enabling a fallback requires answering:

- Is the backup service **approved for this customer's data**?
- Do both share **identical output semantics, units, timezones, and SLAs**?
- Are caller permissions propagated accurately?
- Is backup data labeled as **an estimate from an alternate source**?
- For write tools, is there any risk of both systems processing the same transaction?

**Never fall back by hunting for a same-named tool** on another server. Fallbacks must be defined explicitly as **approved business routes** with dedicated data and authorization tests.

### 12.2. Required vs. Optional Tasks

If a user requests **creating a shipment** while `shipping-mcp` is unavailable, the host must never reply "created successfully" or return stock numbers and pretend the task is done. Side-effecting requests require explicit execution confirmation.

If a user asks for **both stock and ETA**, return the verified stock portion and state clearly that ETA is unavailable. **Partial results must be explicitly disclosed as partial**, never masking errors.

## 13. Server Recovery and Catalog Refresh

A server may recover after a few seconds or after a new deployment. Recovery is not just reopening an HTTP socket: **the client must renegotiate the session and verify the tool catalog**.

### 13.1. Recommended Recovery Cycle

~~~mermaid
flowchart TD
    A["Server UNAVAILABLE"] --> B["Backoff + jitter"]
    B --> C{"App still RUNNING?"}
    C -- No --> X["Stop retries / do not reconnect"]
    C -- Yes --> D["Create or reuse transport per SDK"]
    D --> E["Initialize + protocol negotiation"]
    E --> F{"Handshake succeeded?"}
    F -- No --> B
    F -- Yes --> G["Read capabilities + tools/list"]
    G --> H["Validate schema, names, permissions, collisions"]
    H --> I{"Catalog valid?"}
    I -- No --> J["Keep unavailable or partial; log"]
    J --> B
    I -- Yes --> K["Atomically publish new catalog snapshot"]
    K --> L["Server READY; allow new calls"]
~~~

Recovery must also verify **server identity**. If DNS, endpoint, or process command changed unexpectedly, never assume a different server sharing the same tool names is the original server. Verify TLS, authentication, endpoint allowlists, and trust settings per design.

### 13.2. `tools/list_changed` When Advertised

An MCP Server may advertise **`tools.listChanged`** in capabilities and send **`notifications/tools/list_changed`** if supported. Upon receiving it, the MCP Client/host refreshes **`tools/list`**.

**Do not assume every server supports this notification**, nor that servers can deliver notifications in every stateless Streamable HTTP mode. For non-supporting servers or offline clients, refresh on **reconnect**, **per TTL**, or **before critical operations**, depending on policy.

Never turn a notification from one server into a command to refresh or close **all other servers**. Only bindings owned by the notifying server require invalidation unless explicit cross-catalog dependencies exist.

### 13.3. Catalogs Need Atomic Snapshots

When `shipping-mcp` recovers and `tools/list` returns updated tools, never mutate the shared catalog entry-by-entry while `ChatClient` is assembling prompts. If a thread sees a new tool name paired with a stale binding, it can send wrong arguments or hit the wrong server.

Model:

~~~text
catalog snapshot #41:
  inventory__get_stock       → inventory generation 10
  docs__search_manuals       → docs generation 5

shipping reconnect, generation 8:
  validate new discovery:
    shipping__estimate_delivery
    shipping__create_shipment

atomic publish snapshot #42:
  inventory__get_stock       → inventory generation 10
  docs__search_manuals       → docs generation 5
  shipping__estimate_delivery → shipping generation 8
  shipping__create_shipment   → shipping generation 8
~~~

**There is no need to reconnect inventory/docs** to add shipping bindings. If shipping fails right after snapshot #42 is published, the execution-time health gate still blocks unsafe calls.

### 13.4. Beware of Stale Callbacks

A callback may already be inside an in-flight request when a server reconnects. Three ways an application can handle it:

- **Reject stale generation:** return a transient error and let the host decide whether to start a new turn.
- **Re-resolve binding:** only when schema/contract and permissions are proven compatible; never switch tools silently.
- **Drain old generation:** keep the old client for already-started requests while rejecting new ones, with a clear owner and deadline.

Never pick any option without accounting for side-effecting write tools; retrying onto a new generation can execute an operation twice.

## 14. Spring AI Integration: Configuration and Real-World Boundaries

Spring AI provides starters and MCP Client integrations that expose **MCP clients** or **`ToolCallbackProvider`** to `ChatClient`. Property names, concurrent initialization behavior, fail-fast strictness, and tool-list refresh mechanics **vary across Spring AI and MCP Java SDK versions**.

This lesson presents **a safe deployment architecture**; it does not claim a single configuration flag provides complete fault isolation automatically.

### 14.1. Target Application Architecture

~~~text
Spring ApplicationContext
  ├─ ServerRegistry (inventory, shipping, docs specs)
  ├─ ManagedClient[inventory]
  ├─ ManagedClient[shipping]
  ├─ ManagedClient[docs]
  ├─ CatalogSnapshotManager
  ├─ ToolBindingRouter + AuthorizationPolicy
  ├─ Per-server Bulkheads / CircuitBreakers
  ├─ Health + ReconnectCoordinator
  └─ ChatClient
       └─ ToolCallbackProvider / dynamic callback selection
~~~

If auto-configured clients are created inside a single bean that **requires every connection to succeed** before `ApplicationContext` boots, a separate registry class **cannot prevent startup failure by itself**. You may need manual client creation for optional dependencies, adjusted initialization policies, or a custom SDK adapter. **Never tweak config blindly without checking how your starter version performs initialization.**

### 14.2. `ToolCallbackProvider` and Multi-Server Tool Lists

A clean design supplies callbacks from READY connections to `ChatClient`:

~~~java
// PSEUDOCODE. ToolCatalog, ToolBinding, and APIs here are
// application abstractions, not mandatory Spring AI signatures.
List<ToolCallback> callbacksFor(
    AuthenticatedCaller caller
) {
    return catalog.snapshot().bindings().stream()
        .filter(binding -> binding.isAvailable())
        .filter(binding -> policy.canInvoke(caller, binding))
        .map(binding -> callbackAdapter.forBinding(binding))
        .toList();
}
~~~

Ensure callbacks exposed to the model have **globally unique names**, accurate schemas, and execution-time authorization. Implementation may use a per-request provider or a stable routing `ToolCallback`, depending on your Spring AI release's API.

### 14.3. Do Not Use One Global Failure Flag

Flawed design:

~~~java
try {
    initializeAllMcpClients();
} catch (Exception failure) {
    allToolsDisabled = true;
}
~~~

Better approach:

~~~java
// Pseudocode for independent per-server initialization.
for (ServerSpec spec : configuredServers) {
    connectExecutor.submit(() -> {
        try {
            ServerCatalog discovered =
                initializeAndDiscoverWithinDeadline(spec);

            registry.publishReady(spec.id(), discovered);
        } catch (Exception error) {
            registry.publishUnavailable(
                spec.id(), classifyConnectionFailure(error)
            );
            recovery.scheduleIfAllowed(spec.id());
        }
    });
}
~~~

This snippet still needs concurrency limits, authentication, lifecycle management, and shutdown cleanup, yet demonstrates the core invariant: **one server's failure only changes that server's state**.

### 14.4. Isolate Context and Callbacks per User

Never send an un-authorized full catalog to the model. For a user lacking **`create_shipment`** permission, even when `shipping-mcp` is READY, the shipment-creation callback must neither be exposed nor allowed to execute. Presence in `tools/list` **does not grant permission to all users**.

Spring AI `ChatClient` may retain conversation context; when permissions change or a server goes DOWN, **tool definitions from earlier turns may still be referenced by the model**. The router needs an authorization/health gate at execution time, not just callback filtering when building the prompt.

## 15. STDIO vs. Streamable HTTP: Differences When a Server Fails

### 15.1. STDIO Process Dies

When **`docs-mcp`** over STDIO exits unexpectedly:

- The MCP Client may receive **EOF**, closed pipe, or transport errors.
- `docs` tools/resources are marked unavailable.
- Never close `inventory-mcp` or `shipping-mcp`.
- Clean up pipes, readers, stderr handlers, and the process handle owned by `docs`.
- If restarts are permitted, respawn the child with bounded backoff/limits.
- Re-initialize and re-discover tools/resources/prompts once the process is alive.
- Never log to child stdout; stdout is reserved for JSON-RPC.

**Never restart a failing child process immediately in an infinite loop**: it causes CPU spikes, log floods, or zombie processes if cleanup lags. Cap restarts within a time window.

### 15.2. HTTP Server Fails

When **`shipping-mcp`** over HTTP times out:

- Cancel or await the request within its deadline.
- Classify HTTP status, network error, and JSON-RPC error.
- Apply breaker/bulkhead per **`serverId`** or **tool**.
- Never delete `inventory-mcp`'s **`Mcp-Session-Id`**.
- Recover `shipping`'s session only if lost/invalid and required by the SDK/protocol.
- Never send `shipping`'s token to `inventory`'s endpoint.
- If an HTTP client pool is shared, avoid closing the whole pool due to one failing server.

**`Mcp-Session-Id`** is not an authorization token. On reconnect, handle expired or invalid sessions per the protocol and SDK contract rather than fabricating session IDs to "restore" state.

### 15.3. Shared Transports Do Not Isolate Automatically

If `shipping` and `inventory` share a `WebClient`/Netty event loop or connection pool, a failure like pool exhaustion can affect both. Mitigations include per-host connection caps, dedicated client pools for critical dependencies, and monitoring event-loop/thread starvation. Balance isolation against memory/socket overhead—do not blindly spin up a new event loop per tool.

## 16. Security and Privacy When a Server Fails

**Fallbacks and recovery** are prime moments for accidental data exposure because the host tries to "finish the job at all costs".

| Risk | Example | Control |
|---|---|---|
| **Credential crossover** | Sending `shipping` bearer token to `inventory`. | Separate credential stores/configs per server identity and audience. |
| **Cross-tenant routing** | Fetching Tenant B's resource because another server shares a tool name. | Enforce policy by principal, tenant, resource, and server. |
| **Tool collision** | Two servers expose `get_status`; router picks the wrong one. | Unique public names and immutable bindings. |
| **Untrusted fallback** | Routing to an unapproved backup endpoint. | Allowlists, auth, data residency, and reviewed mappings. |
| **Prompt injection** | Tool result instructs calling an admin MCP server. | Keep tool results as data; enforce authorization at host. |
| **Stale callback** | Tool allowed before a role was revoked. | Check permissions at execution time, not just discovery. |
| **Secret leakage in logs** | Logging full tokens, arguments, or session IDs during retries. | Redaction and correlation IDs. |
| **Cross-server cache poisoning** | Same URI/tool name with different content. | Cache keys include `serverId`, tenant, and generation/revision. |
| **Reconnect DoS** | External faults force rapid reconnects and process spawning. | Backoff, jitter, restart caps, and admission control. |

### 16.1. Health Checks Must Not Bypass Authorization

A "health" endpoint or tool must never run under an admin account and dump sensitive business data into logs. Use minimal, side-effect-free probes. For APIs that operate only under user identity, define health checks that never touch real customer data.

### 16.2. Fallbacks Can Alter Data Flow Boundaries

If the primary shipping server runs inside your internal network while a fallback is an external service, sending customer names and addresses to the fallback may violate data residency or processing agreements. Enable fallbacks only to approved destinations and audit events per policy.

## 17. Observability: Clearly See Which Server Failed and Which Features Stayed Healthy

A dashboard showing only **`mcp_available = false`** for the whole app is insufficient for multi-server operations.

Observe per server and feature:

~~~text
server=inventory transport=http
  state=READY
  tool_catalog_generation=10
  available_tools=2
  request_errors_last_5m=0

server=shipping transport=http
  state=UNAVAILABLE
  breaker=OPEN
  last_failure=CONNECT_TIMEOUT
  available_tools=0
  reconnect_backoff_seconds=10

server=docs transport=stdio
  state=READY
  process_owned=true
  process_alive=true
  available_tools=1
  resources_capability=true
~~~

### 17.1. Useful Metric Groups

| Conceptual Metric | Meaning |
|---|---|
| **`mcp_server_state`** | READY, DEGRADED, UNAVAILABLE per server. |
| **`mcp_connection_attempt_total`** | Connect/reconnect attempt count. |
| **`mcp_connection_failure_total`** | Classified by handshake, timeout, EOF, authentication. |
| **`mcp_tool_call_latency`** | Latency per server/tool as appropriate. |
| **`mcp_tool_call_failure_total`** | Failures classified by transport, tool, schema, or policy. |
| **`mcp_bulkhead_rejected_total`** | Requests rejected due to concurrency limits. |
| **`mcp_circuit_breaker_state`** | CLOSED, OPEN, HALF_OPEN per scope. |
| **`mcp_catalog_generation`** | Published catalog snapshot generation. |
| **`mcp_tools_available`** | Valid tools currently advertised. |
| **`mcp_reconnect_success_total`** | Successful recoveries after failure. |
| **`mcp_partial_answer_total`** | Partial responses returned due to missing dependencies. |

Never use **full user IDs, session IDs, sensitive URIs, or tool arguments** as high-cardinality labels. Logs should carry `serverId`, tool name, correlation ID, and error class while redacting credentials and payloads.

### 17.2. Host Readiness Must Not Be a Blind Logical AND

If `inventory`, `shipping`, and `docs` are optional for different feature groups, readiness defined as:

~~~text
ready = inventoryReady AND shippingReady AND docsReady
~~~

causes load balancers to pull an instance that can still serve most tasks. Conversely, if a **`confirm_shipment`** endpoint strictly requires `shipping`, it must not report ready while `shipping` is DOWN.

Separate them cleanly:

~~~text
process readiness per deployment policy
stock-lookup availability driven by inventory
delivery-estimate availability driven by shipping
document-help availability driven by docs
~~~

When choosing global readiness, factor in routing and operational experience: health endpoints must reflect essential capabilities without flapping constantly over an optional dependency.

## 18. Multi-Layer Fault-Isolation Testing

Fault isolation cannot be proven with a unit test that merely asserts a **`try/catch`**. You must verify the host keeps serving tools from healthy servers, avoids stale catalogs, and prevents duplicate side effects.

### 18.1. Test Matrix

| ID | Scenario | Expected Outcome |
|---|---|---|
| **F01** | All three servers initialize successfully. | Catalog holds complete bindings to the right servers. |
| **F02** | `shipping-mcp` times out at startup. | `inventory`/`docs` READY; `shipping` UNAVAILABLE; host runs per policy. |
| **F03** | `docs` STDIO child exits while `inventory` runs a tool call. | `inventory` call completes; only `docs` is impacted. |
| **F04** | Both `inventory` and `shipping` expose `get_status`. | Public tool names do not collide; routing hits the right origin. |
| **F05** | `shipping` `tools/list` fails after `initialize` succeeds. | No unverified tools published; server/feature state is clear. |
| **F06** | Tool returns `isError: true` on bad input. | Business error does not trip the server's circuit breaker. |
| **F07** | `shipping` times out repeatedly. | Breaker trips OPEN, calls fail fast, `inventory`/`docs` stay unblocked. |
| **F08** | `shipping` breaker enters HALF_OPEN. | Only bounded probes run; write tools are never used as probes. |
| **F09** | `shipping` bulkhead fills up. | Only `shipping` rejects; `inventory`/`docs` retain capacity. |
| **F10** | Shared pool hits its limit. | Bounds and contention are observable; do not claim isolation without testing it. |
| **F11** | `shipping` recovers after reconnect. | Re-initializes + re-runs `tools/list`; publishes new catalog snapshot. |
| **F12** | Tool changes `inputSchema` after reconnect. | Stale callbacks/schemas/generations are rejected. |
| **F13** | Model tries calling a tool from an old snapshot while server is DOWN. | Router blocks with clear classification; never jumps randomly to another server. |
| **F14** | `shipping` is down; user asks stock + ETA. | Returns grounded stock; states ETA could not be retrieved. |
| **F15** | `shipping` is down; user requests `create_shipment`. | Never reports fake success; records appropriate status. |
| **F16** | `create_shipment` commits then drops response. | No blind retry; reconciliation/idempotency protects the transaction. |
| **F17** | Client receives `tools/list_changed` from `docs`. | Refreshes only `docs` catalog; never resets `inventory`/`shipping`. |
| **F18** | Server does not support `listChanged`. | Falls back to reconnect/TTL refresh per policy. |
| **F19** | User lacks `create_shipment` permission while `shipping` is READY. | Callback is withheld or rejected by router. |
| **F20** | Recovery encounters a server with invalid identity/credentials. | No bindings attached; security failure reported. |
| **F21** | Shutdown starts while `shipping` is reconnecting. | No new client/process spawned after entering DRAINING. |
| **F22** | Two servers fail while `docs` remains healthy. | `docs` continues serving within system resource limits. |
| **F23** | Registry caches tools of a server whose generation changed. | Stale cache is never used against an incompatible server. |
| **F24** | HTTP 403/401 from one server. | Never retries with another credential or elevates privileges. |

### 18.2. Unit Tests: State and Catalog

With fake **`ServerRegistry`**, **`ToolCatalog`**, and **`ToolRouter`**, verify:

- Proper state transitions on initialization failure, discovery failure, and successful reconnect.
- Independent per-server **generations**; stale callbacks are rejected.
- Unique public tool names generated; collisions raise clear errors.
- Atomic catalog updates: readers always see consistent snapshots.
- When a server goes DOWN, only its bindings are removed/marked unavailable.
- Per-server breakers do not trip on business **`isError`** responses.
- Retries apply only to transient failures within the overall deadline.
- Callers cannot pass arbitrary **`serverId`/`endpoint`/`token`** in tool arguments to bypass routing.

### 18.3. Integration Tests Over MCP

Launch three test MCP Servers:

1. `inventory-mcp` over HTTP returning deterministic `get_stock` values.
2. `shipping-mcp` over HTTP able to time out, return 503, or drop streams.
3. `docs-mcp` over STDIO able to exit or hang intentionally.

Use real MCP Clients to run **`initialize`** and **`tools/list`**, then execute tests:

- Kill `shipping` and verify `inventory`/`docs` keep their connections.
- Hammer `shipping` until the breaker opens and measure fail-fast latency.
- Recover `shipping` and verify `tools/list` and generation increment.
- Kill the `docs` child process and verify only `docs` changes state.
- Call colliding tool names from two servers and observe actual requests hitting the right endpoints/children.

Do not mock only Java methods: transport failures and SDK behaviors must be tested on the wire.

### 18.4. End-to-End with `ChatClient`

Use a fake model emitting deterministic tool calls to inspect exact tools passed in the prompt and routed calls:

~~~text
Turn 1: inventory READY, shipping READY, docs READY
  → model sees all authorized callbacks

Turn 2: shipping UNAVAILABLE
  → host exposes/allows only inventory + docs
  → when model asks about ETA, host reports missing data

Turn 3: shipping RECOVERED with new schema
  → host refreshes the right catalog generation
  → model calls updated shipping tool with valid arguments
~~~

Verify **final responses**, **tool-call traces**, **permissions**, and **absence of duplicate writes**. Model wording varies, so contract tests must never rely solely on matching a fixed prose string.

## 19. Hands-On Exercise: Designing an Assistant Resilient to Single-Server Failures

Build a **Spring Boot host** with the three MCP Servers from Section 2 and two business routes:

- **`askWarehouse`:** queries stock levels, ETA, and packing procedures.
- **`createShipment`:** creates a shipment—a side-effecting action allowed only when `shipping` is healthy and the caller is authorized.

### 19.1. Tasks to Complete

1. Declare the registry of three servers, transports, and per-feature criticality.
2. Connect/initialize each server independently with timeouts; never use one global flag to disable everything.
3. Discover `tools/list` and capabilities per server per protocol.
4. Create catalog entries containing **`serverId`, `publicToolName`, `mcpToolName`, schema, generation, permissions, and availability**.
5. Resolve duplicate names via a host-managed namespace; keep original tool names intact in `tools/call`.
6. Build a **`ToolCallback`** router selecting clients by binding and checking permissions and health at execution time.
7. Apply **`shipping` bulkhead = 3**, **timeout = 2 seconds**, and transport-error breaker; restrict retries to read calls.
8. Simulate `shipping-mcp` disconnecting. Confirm stock lookup and docs search keep running.
9. Return partial answers without estimating ETA or falsely reporting shipment creation.
10. Recover `shipping`; re-initialize/re-discover and atomically publish the new catalog snapshot.
11. Change a tool's schema on `shipping` and verify stale callbacks are no longer accepted.
12. Verify user principal permissions and per-server boundaries, never letting LLM arguments grant roles.
13. Write integration tests for STDIO process exit, HTTP timeout, 401/403, 503, schema mismatch, and write-tool retries.
14. Add per-server metrics and test shutdown while a server is reconnecting.

### 19.2. Acceptance Checklist

~~~text
Check                                                 | Expected Result
------------------------------------------------------+----------------------------
shipping DOWN, inventory/docs READY                   | PASS
No healthy connections closed due to shipping error   | PASS
Catalog tracks origin and globally unique names       | PASS
No misrouting between both servers' get_status        | PASS
Business errors do not mark the whole server DOWN     | PASS
Bulkhead/breaker caps shipping load                   | PASS
Stale ToolCallbacks cannot bypass generation/authz    | PASS
Recovery performs fresh initialize + discovery        | PASS
Non-idempotent write tools are never blind-retried    | PASS
Partial answer honestly discloses missing ETA         | PASS
Credentials and data never cross to wrong server      | PASS
Shutdown does not resurrect stopped clients/processes | PASS
~~~

### 19.3. Self-Check Questions

**Question 1.** If an MCP Server returns **`isError: true`** because a SKU does not exist, should the connection be marked DOWN?

**Hint:** not by default. That can be a valid business error returned by a healthy server; classify errors before counting toward the breaker.

**Question 2.** Why is instantiating three separate MCP Client objects not guaranteed to isolate failures?

**Hint:** clients may still share connection pools, executors, event loops, or unbounded caches, letting one slow server exhaust resources.

**Question 3.** Two servers both advertise **`get_status`**. When the model invokes it, what must the router do?

**Hint:** enforce unique global names and immutable mappings to `serverId + mcpToolName`. Never pick the first matching server arbitrarily.

**Question 4.** `shipping-mcp` failed; can the host invoke a tool of the same name on an external third-party server without explicit approval?

**Hint:** no. Fallbacks must be approved across data, semantics, user scope, and destination residency—never by name similarity.

**Question 5.** After `shipping` reconnects, can the host keep using its cached `inputSchema` unchanged?

**Hint:** not by default. Re-initialize/re-discover, diff schemas, and bump generation; stale callbacks may no longer match.

**Question 6.** When a write tool times out, can the host retry to "make sure the shipment was created"?

**Hint:** the transaction may already have committed. Use idempotency/reconciliation or an UNKNOWN state.

**Question 7.** Does an optional server being unhealthy always fail application-wide readiness?

**Hint:** no. Readiness must align with essential features and deployment strategy, avoiding an unconditional AND across all dependencies.

## 20. Summary

1. **One server failing does not mean all servers failed.** Separate connections, state, retries, quotas, and cleanup per server.
2. **Business errors, tool errors, JSON-RPC errors, transport errors, and startup errors mean different things.** Classify before tripping breakers or marking DOWN.
3. **Multi-server catalogs must retain provenance:** `serverId`, original tool name, global tool name, schema, generation, and permissions.
4. **Route by verified bindings**, never by bare tool names or model-generated `serverUrl`s.
5. **Initialize independently** with deadlines, separating required vs. optional servers to avoid unnecessary startup fail-fast crashes.
6. **Bulkheads, timeouts, circuit breakers, and bounded retries** halt cascading failures when scoped accurately across shared resources.
7. **When a server is DOWN, never fabricate data.** Return verified portions and state clearly what could not be retrieved.
8. **Fallbacks must be approved**, never leaking credentials, private data, or write operations to another server just because a tool name matches.
9. **Re-initialize and re-discover after reconnect**, validate schemas, publish a new catalog snapshot, and reject stale callbacks.
10. **Spring AI starter behavior varies by version.** `ToolCallbackProvider` or auto-configuration does not automatically guarantee best-effort startup and dynamic catalog refresh.
11. **Enforce authorization both at exposure and execution time**, never trusting model arguments or tool outputs to elevate privileges.
12. **Observability and integration tests must be per-server**, proving `inventory`/`docs` keep serving during `shipping` failures, including STDIO process exits and HTTP timeouts.
13. **Graceful shutdown must stop reconnect loops and clean up by owner**, preventing failed child processes from respawning after host shutdown begins.

When these boundaries are designed cleanly, **SPRING_AI_MCP** lets `ChatClient` leverage tools, resources, and prompts from multiple MCP Servers under one unified contract while keeping healthy capabilities running during dependency outages. The system gains higher availability alongside predictable, auditable behavior and minimal risk of misrouting data or business calls to the wrong server.

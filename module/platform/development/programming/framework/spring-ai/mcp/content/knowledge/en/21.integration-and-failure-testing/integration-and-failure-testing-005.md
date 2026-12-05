# Testing Initialization, Discovery, and Versioned Connection Closing

## 1. Goal: Test the Full MCP Lifecycle, Not Just a Single Tool Call

In the **SPRING_AI_MCP** module, Spring AI enables AI applications to access **tools**, **resources**, and **prompts** over the **Model Context Protocol (MCP)** through a unified contract. When building an MCP Client/Server, integrating Spring AI `ChatClient`, choosing STDIO or HTTP transport, and enforcing access control, a successful tool call is only **one slice** of the full connection lifecycle.

An application may call `tools/call` fine in development yet fail in production because:

- The MCP Client and Server do not accept the same protocol version.
- The Server advertises `tools`, yet the Client has not completed `notifications/initialized`.
- The Host tries to discover `prompts/list` even though the current session did not advertise the `prompts` capability.
- `tools/list` returns multiple pages; the Host only reads the first page or reuses a cursor from a stale session.
- The HTTP session is lost after a Server restart, yet the Host keeps sending an expired `Mcp-Session-Id`.
- The STDIO process exits mid-handshake, leaving the Client hung until timeout.
- The Client closes the stream before draining in-flight requests; a write tool may have already executed even though the user saw an error.
- A newer Spring AI/MCP Java SDK release handles versions, notifications, streaming, or sessions differently from the running build.

This lesson belongs to the **Integration Testing and Failure Scenarios** chapter and focuses on three sequential stages:

1. **Initialization**: create transport, send `initialize`, negotiate `protocolVersion`, store capabilities, and complete `notifications/initialized`.
2. **Discovery**: call only discovery methods supported by the current session; verify data, pagination, catalog-change notifications, and caller permissions.
3. **Connection closing**: stop accepting new work, handle in-flight requests, close the session/transport/process properly, and ensure a fresh session can be initialized.

**Learning target:** build tests with explicit assertions for **message ordering, version/capabilities, catalog data, session state, errors, cleanup, and absence of unintended side effects**. Testing the MCP lifecycle does not require a live model for most cases—just a compatible MCP Client/Server or an observable message harness.

> **Principle:** a successful transport connection **does not mean** initialization succeeded; finishing initialization **does not mean** every feature is available; closing a socket **does not mean** the Server rolled back work.

## 2. State Machine Model as an Integration Test Oracle

Before writing tests, define an **application-managed state machine**. MCP defines the protocol lifecycle; the state names below are **Host/test-harness conventions**, not mandatory enums in the MCP Java SDK.

```mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> CONNECTING: Open transport
    CONNECTING --> INITIALIZING: Transport ready
    CONNECTING --> FAILED: Spawn/connect error
    INITIALIZING --> READY: initialize + initialized complete
    INITIALIZING --> FAILED: Version/handshake error
    READY --> DISCOVERING: tools/list, resources/list, prompts/list
    DISCOVERING --> READY: Valid or empty catalog
    DISCOVERING --> DEGRADED: Controlled discovery failure
    DEGRADED --> DISCOVERING: Retry refresh when permitted
    READY --> CLOSING: Shutdown/cancel/reconnect
    DISCOVERING --> CLOSING: Close during refresh
    DEGRADED --> CLOSING: Close or replace session
    FAILED --> CLOSING: Cleanup
    CLOSING --> CLOSED: Resource cleanup complete
    CLOSED --> [*]
```

Track observable fields like these:

| Host/Test Field | Meaning | Recommended Assertion |
| --- | --- | --- |
| `configuredServerId` | Host-configured Server ID, not self-reported `serverInfo.name`. | Never mix two Servers advertising the same display name. |
| `connectionEpoch` | Host-incremented connection generation on new sessions. | Stale-epoch responses never mutate a newer epoch's state. |
| `protocolVersion` | Negotiated MCP version accepted after handshake. | Use only matching features and message semantics. |
| `clientCapabilities` | Capabilities advertised by the Client during initialize. | Reject or handle server-to-client requests for unsupported capabilities. |
| `serverCapabilities` | Capabilities advertised by the Server. | Discovery and notifications honor exact feature gates. |
| `serverInfo` | Software metadata self-reported by the Server. | Never use as a credential or authorization identity. |
| `catalogGeneration` | Host-managed generation of tool/resource/prompt snapshots. | Publish only complete snapshots; never roll forward on late responses. |
| `inFlightRequestCount` | Active requests currently executing. | Reaches 0 after full close, or flagged stopped/unknown outcome. |
| `transportStatus` | Whether STDIO/HTTP stream/process/session is still active. | Never send new requests over a CLOSED transport. |

### 2.1. Invariants to Test

- **READY** is entered only after handshake succeeds and the `initialized` step completes per version.
- Never send `tools/call`, `tools/list`, or normal operational methods **before** initialization finishes cleanly.
- Never attempt discovery for capabilities the Server did not advertise, unless a supported, intentional extension exists.
- **CLOSED** sessions/Clients must never be reused to run tools; reconnecting must establish fresh session state per SDK.
- On handshake failure, never expose `ToolCallback` instances as if the connection were READY.
- Failure of one Server must not disable other healthy Servers unless application policy defines cross-dependencies.

These invariants are **Host assertions**, going well beyond merely checking "no exception thrown".

## 3. MCP Initialization: Verifying JSON-RPC Ordering

In an MCP revision using the initialize sequence below, the Client begins with `initialize`. Examples use **`2025-06-18`** to illustrate a concrete protocol revision; **this does not claim it is the latest version**, nor assume every SDK supports the exact same feature set.

Client sends:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-06-18",
    "capabilities": {
      "roots": {
        "listChanged": true
      }
    },
    "clientInfo": {
      "name": "spring-ai-support-host",
      "version": "1.0.0"
    }
  }
}
```

Server responds:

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
      "resources": {
        "listChanged": true,
        "subscribe": false
      },
      "prompts": {
        "listChanged": true
      }
    },
    "serverInfo": {
      "name": "orders-mcp",
      "version": "2.4.0"
    }
  }
}
```

The Client verifies the Server's selected version is supported. If the handshake is accepted, the Client sends the notification:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/initialized"
}
```

**Notifications carry no `id` and expect no JSON-RPC response.** In Streamable HTTP, the transport layer may acknowledge the POST carrying the notification at the HTTP level, yet **HTTP acknowledgment** must never be confused with a JSON-RPC response for `notifications/initialized`.

### 3.1. Core Handshake Assertions

| Test ID | Condition | Assertion |
| --- | --- | --- |
| INIT-01 | Client sends well-formed `initialize`. | Contains `jsonrpc:"2.0"`, `id`, `params.protocolVersion`, `capabilities`, `clientInfo`. |
| INIT-02 | Server returns `result` with matching ID. | Client correlates response to request and parses `InitializeResult`. |
| INIT-03 | Compatible versions on both sides. | Client stores negotiated version without incompatibility error. |
| INIT-04 | Server returns a version unsupported by Client. | Client rejects/closes per SDK contract; never enters READY. |
| INIT-05 | Server advertises only `tools`. | Host does not blindly enable `resources` or `prompts`. |
| INIT-06 | Client advertises `roots`. | Server uses matching interactions only with valid support/context. |
| INIT-07 | Client sends `notifications/initialized`. | Sent only after initialize succeeds; expects no JSON-RPC `result` for notification. |
| INIT-08 | `serverInfo.version` differs from `protocolVersion`. | Host never confuses software version with protocol version. |
| INIT-09 | Response has bad `jsonrpc`/`id`/shape. | Test catches protocol error; Server never marked READY. |
| INIT-10 | Timeout before initialize finishes. | Cleans up transport/process/session and pending request; exposes no callbacks. |

### 3.2. Why Test Client Capabilities Too?

Capabilities advertised by the Server (`tools`, `resources`, `prompts`) and capabilities advertised by the Client (`roots`, `sampling`, `elicitation` depending on version) are **asymmetric**. For instance, a Server may ask the user via `elicitation/create` during request handling, yet **the Client must actually implement a handler and advertise that capability**.

A headless batch Host must not pretend to support elicitation and auto-approve prompts. Integration tests should verify the Server **does not issue unauthorized reverse requests** and the Client has a proper fallback when optional features are absent.

## 4. Version Compatibility: Test the Active Contract, Not Just SDK Names

MCP `protocolVersion` is the **protocol contract** version. `serverInfo.version` is the **self-reported Server software** version. Spring AI, Spring Boot, and MCP Java SDK versions are separate dimensions again. Each can change independently.

| Dimension | Example | Why Test Separately? |
| --- | --- | --- |
| MCP protocol version | `2025-06-18`. | Changes message contracts, transports, and feature semantics between revisions. |
| Spring AI BOM/release | Project-pinned version. | Can alter auto-configuration, `ToolCallbackProvider`, and properties. |
| MCP Java SDK | Dependency/BOM-managed version. | Can alter capability support, sessions, and sync/async APIs. |
| Server implementation version | `orders-mcp 2.4.0`. | Does not guarantee identical catalog schemas or protocol behavior vs. prior builds. |
| Transport mode | STDIO, Streamable HTTP, or legacy compatibility mode when present. | Connection lifecycles, HTTP headers, and sessions can differ. |

**Never use string comparison like "newer version" to assume every older feature works.** Instead, check the negotiated protocol, active capabilities, and real behavior for the actual Client–Server–transport combination.

### 4.1. Essential Version Negotiation Cases

An illustrative test version matrix:

```text
Client supports: {2025-06-18, version-B}
Server supports: {2025-06-18}
  -> handshake succeeds when negotiation picks the shared version.

Client supports: {version-A}
Server replies: 2025-06-18, unsupported by Client
  -> client rejects, no initialized/READY.

Client sends 2025-06-18
Server responds malformed protocolVersion
  -> fail initialization, cleanup.

New Server adds prompts capability after reconnect
  -> client reads fresh initialize result, then discovers prompts.

Old Server lacks outputSchema/structuredContent support
  -> test must not demand features not negotiated/supported.
```

`version-A` and `version-B` above are **placeholder symbols** for matrix design, not valid MCP version strings to send on the wire.

### 4.2. Do Not Send a Second `initialize` Arbitrarily on a READY Connection

When a Server redeploys and its capabilities may change, an application must not arbitrarily send a second `initialize` on an already READY session unless permitted by the SDK/spec revision. Instead, **terminate or replace the session**, open a new connection, and run the handshake per SDK lifecycle.

A `notifications/tools/list_changed` notification signals only that **the tool catalog may have changed**, not that `InitializeResult.capabilities` were renegotiated within the same session.

### 4.3. Multi-Version Matrix Execution

Test the compatibility combinations officially supported by your organization:

| Test Matrix | Client | Server | Transport | Goal |
| --- | --- | --- | --- | --- |
| Baseline | Project-pinned version | Project-pinned version | STDIO | Handshake, discovery, close. |
| Current HTTP | Pinned version | Matching HTTP Server | Streamable HTTP | Session/version headers, teardown. |
| Backward compatible | Newer Client | Supported older Server | Matching transport | Never calls absent features. |
| Forward compatibility | Supported older Client | Newer Server | Matching transport | Deliberate negotiation and fallback. |
| Mixed deployment | Same Client | Multiple Server instances on different builds | HTTP | Session affinity / snapshot consistency. |
| Incompatible | Client–Server with zero shared versions | Any | STDIO/HTTP | Clean rejection, no hang. |

You do not need to test every combination in existence; select **combinations your product actually supports**, recording versions, feature flags, and outcomes in the test report.

## 5. Tool Discovery: `tools/list` After Initialization

When the Server advertises `capabilities.tools`, the MCP Client can call `tools/list`:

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
            "orderId": {"type": "string"}
          },
          "required": ["orderId"]
        }
      }
    ]
  }
}
```

Provider integration tests must verify **wire discovery**, not merely that a tool was registered in a Java bean:

- `name` is present and matches the exact name advertised by the Server;
- `inputSchema` matches the MCP version and business contract;
- optional fields like `outputSchema` and annotations are checked **when supported by the version and advertised by the Server**;
- no duplicate tool names within the same Server snapshot;
- sensitive tools are not leaked in catalogs returned to unauthorized callers;
- a valid empty catalog (`"tools":[]`) **is distinct from an error**.

### 5.1. Discovery Is Not Execution Authorization

Seeing a tool in `tools/list` does not prove the caller is allowed to run it on every resource. The Host should filter callbacks exposed to `ChatClient`; the MCP Server and backend must re-check permissions/tenant on `tools/call`.

Conversely, a Client may already know a tool name and call `tools/call` directly without calling `tools/list`. Tests must prove the Server **blocks unauthorized execution**, rather than merely hiding metadata.

### 5.2. Never Mistake Server A's Catalog for Server B's Catalog

In a multi-Server Host, the internal key should be:

```text
ToolKey = (configuredServerId, originalMcpToolName)
```

`serverInfo.name` is self-reported metadata, not a security identity. When two Servers both expose `search`, model callbacks must avoid name collisions and route to the right source; lifecycle tests must open and close **each connection independently**.

## 6. Discovering Resources, Resource Templates, and Prompts

When the Server advertises `resources`, the Client may call `resources/list`; when resource templates are supported by the version and SDK, it may call `resources/templates/list` as needed. When the Server advertises `prompts`, the Client may call `prompts/list`.

Examples:

```json
{
  "jsonrpc": "2.0",
  "id": 11,
  "method": "resources/list",
  "params": {}
}
```

```json
{
  "jsonrpc": "2.0",
  "id": 11,
  "result": {
    "resources": [
      {
        "uri": "docs://policies/returns",
        "name": "Return Policy",
        "mimeType": "text/markdown"
      }
    ]
  }
}
```

```json
{
  "jsonrpc": "2.0",
  "id": 12,
  "method": "prompts/list",
  "params": {}
}
```

```json
{
  "jsonrpc": "2.0",
  "id": 12,
  "result": {
    "prompts": [
      {
        "name": "support.reply",
        "description": "Support reply template",
        "arguments": [
          {"name": "ticketId", "required": true},
          {"name": "tone", "required": false}
        ]
      }
    ]
  }
}
```

**Discovery** is not **reading or consuming content**. `resources/list` returns metadata/URIs while `resources/read` fetches content; `prompts/list` returns the catalog while `prompts/get` returns messages for a specific prompt.

Recommended assertions:

| Scenario | Expectation |
| --- | --- |
| Server advertises only `tools` | Never blindly issue `resources/list`/`prompts/list`. |
| Server advertises `resources` yet returns `resources:[]` | Valid empty catalog; must not mark Client FAILED. |
| Server advertises `prompts` with required argument | Discovery reflects metadata; `prompts/get` missing-arg error is tested separately. |
| URI from external Server is outside allowlist | Never automatically `resources/read` or fetch arbitrary URLs. |
| Resource template has a tenant variable | Host never substitutes unverified model input to read cross-tenant. |
| Prompt messages returned by Server | Never automatically promoted into Host-owned system instructions. |

### 6.1. Schemas/Metadata Evolve Across Server Versions

A Server may keep the same tool or prompt name while changing its schema. Integration tests should snapshot **all relevant metadata**, not merely assert "`orders.lookup` exists".

An older Client may not support newer content types; if the current release lacks support, apply **feature gates and fallbacks** instead of forcing an old parser and pretending success.

## 7. Discovery Pagination: Cursors Belong to a Specific Traversal

`tools/list`, `resources/list`, and `prompts/list` may return `nextCursor`. Example:

```json
{
  "jsonrpc": "2.0",
  "id": 20,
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
    "nextCursor": "cursor-page-two"
  }
}
```

Client requests the next page:

```json
{
  "jsonrpc": "2.0",
  "id": 21,
  "method": "tools/list",
  "params": {
    "cursor": "cursor-page-two"
  }
}
```

`nextCursor` is an **opaque** token; the Client never parses or increments page numbers, and never sends a cursor from `orders-prod` to `catalog-prod`. Absence of `nextCursor` marks the end of traversal.

### 7.1. Testing Atomic Snapshots

A sound test proves the Host **publishes the new catalog only after reading and validating every page**:

```text
given Server returns page 1 with nextCursor
and page 2 times out

when Host refreshes tools/list

then refresh reports FAILURE
and Host does not publish a partial tool catalog
and Host does not drop tools merely because page 2 failed
and execution remains controlled by current connection/policy
```

Returning `tools:[]` on the **final page** can be completely valid. However, a page failing with a JSON-RPC/transport error must never be interpreted as "no more tools".

### 7.2. Essential Pagination Cases

1. Single page with no cursor.
2. Multiple pages ending normally.
3. Repeating/cyclic cursor; Client stops at max pages.
4. Page 2 returns error; partial snapshot is not published.
5. Duplicate tool name across two pages; collision detected.
6. Cursor sent to a different Server; rejected/never reused.
7. Connection changes epoch mid-pagination; stale-epoch results discarded.
8. Different caller/tenant sends someone else's cursor; Server leaks no metadata.
9. Catalog mutates mid-pagination; compensatory refresh runs on new signal.
10. Total tool count or metadata exceeds bounds; controlled rejection without OOM.

## 8. Catalog Change Signals and Refresh Timing

A Server advertising `tools.listChanged=true` may emit:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/tools/list_changed"
}
```

Upon receiving this event, the Client **should reload `tools/list`** if the app uses tools and the SDK exposes the event; the notification **does not carry the new catalog itself**.

Similarly, `notifications/resources/list_changed` or `notifications/prompts/list_changed` may arrive when the Server advertises corresponding support.

```mermaid
sequenceDiagram
    autonumber
    participant S as MCP Server
    participant C as MCP Client
    participant R as Host Catalog Registry
    participant A as ChatClient
    Note over S,A: Session initialized; tools generation=7
    S-->>C: notifications/tools/list_changed
    C->>R: Mark dirty for specific Server
    R->>S: tools/list from first page
    S-->>R: Page 1 + nextCursor
    R->>S: tools/list(cursor)
    S-->>R: Final page
    R->>R: Validate + publish generation=8
    R->>A: Approved callbacks for new requests
```

**Never equate** `list_changed` with **capabilities changed**. Capabilities belong to the active session's `InitializeResult`; when the Server restarts/redeploys with altered capabilities, the Client must perform a fresh session handshake per SDK.

### 8.1. Testing Events Arriving Mid-Shutdown

If the Server emits `list_changed` while the Host is already `CLOSING`, the Host must not start a new `tools/list` cycle. Tests should verify:

- In-flight refresh tasks complete or cancel per policy.
- No new callbacks are built from a closing connection.
- No results from an old `connectionEpoch` are published after reconnect.
- Periodic resources (watchers, event listeners, executors) are cleaned up.

### 8.2. Absence of Notifications Does Not Prove the Catalog Is Static

A Client can miss notifications during connection drops or if the SDK does not forward them to the Host. After a **successful reconnect/reinitialize**, the Client must re-evaluate capabilities and refresh required catalogs instead of trusting stale cached metadata.

## 9. Testing STDIO: Process Lifecycle and Data Streams

STDIO typically runs the MCP Server as a child process. Tests must manage the process and stdin/stdout/stderr according to their strict roles.

```text
Host / MCP Client
    |-- spawn child process: java -jar orders-mcp.jar
    |-- stdin  --> JSON-RPC sent to Server
    |-- stdout <-- JSON-RPC from Server
    |-- stderr <-- Server logs/debug output
    |-- process exit / EOF / kill
```

Cases to verify:

| Scenario | Assertion |
| --- | --- |
| Valid launch command | Client spawns process with right executable, arguments, env/working directory per config. |
| Slow process startup | Bounded startup deadline; never hangs indefinitely. |
| Server prints logs to stdout | Detects protocol pollution; never treats logs as valid `InitializeResult`. |
| Server prints logs to stderr | JSON-RPC on stdout still parses cleanly; logs do not break protocol. |
| STDIN/STDOUT closed before initialize | Handshake fails; Client never enters READY. |
| Server returns malformed JSON-RPC | Classified as protocol/parse error; never swallowed. |
| Server exits during `tools/list` | Pending request fails/cleans up; never publishes partial catalog. |
| Server exits mid-`tools/call` | Records unknown outcome for write tools; never blindly retries. |
| Normal shutdown | Zero Host-owned processes, pending I/O, or leaked handles remain. |
| Overdue shutdown | Host escalates termination strictly for **Host-managed processes**; never kills out-of-scope processes. |

**Important:** stdout must be reserved strictly for protocol data; writing banners/logs to stdout breaks STDIO framing. Tests should intentionally launch a fake Server printing logs on stdout to ensure detection catches and diagnoses the cause.

### 9.1. Do Not Assume One Process Is Shared Across All Clients

Depending on architecture, the Host may spawn one process per connection or reuse an externally managed Server process. Teardown tests must know **who owns the process**. Closing an MCP Client does not always authorize killing every process on the host.

### 9.2. Windows and Unix Have Different Signal Semantics

In cross-platform environments, closing stdin, sending signals, waiting for exit, and force-killing behave differently between Windows and Unix. Write tests around **exit state, resources, and timeouts** rather than assuming POSIX signals everywhere.

## 10. Testing Streamable HTTP: Requests, Responses, and Sessions

In **Streamable HTTP** under supported MCP revisions, the Client typically talks to an MCP endpoint over HTTP. Distinguish:

- **TCP/HTTP connection:** may be pooled, reused, opened, or closed by the HTTP client.
- **MCP session:** may be created by a stateful Server and identified via `Mcp-Session-Id`.
- **Initialize phase:** negotiates protocol version and capabilities.
- **HTTP request/response:** may carry a single JSON-RPC message or a stream/events depending on mode.
- **Server process/service:** usually keeps running after a Client closes its session.

### 10.1. Essential HTTP Checks

| Test | Requirement |
| --- | --- |
| POST initialize | Sends message with the content type and headers/Accept required by the transport revision. |
| Server-issued session | Client stores `Mcp-Session-Id` (when present) and uses it per transport session rules. |
| Stateless Server issuing no session | Client does not invent a session ID and force the Server to accept it. |
| Protocol version header | Sends `MCP-Protocol-Version` on requests where required by revision; matches negotiated version. |
| HTTP auth | Distinguishes 401/403 from JSON-RPC results or tool errors. |
| `initialized` notification | Sends notification properly; never waits for a JSON-RPC response to the notification. |
| JSON response or stream | Parses body/format per version; never treats HTTP 200 as tool success. |
| HTTP 404/expired session | Stops reusing old session; reconnects/reinitializes per SDK if required. |
| Proxy idle timeout | Never confused with overall tool deadline or Server handler timeout. |
| Shutdown/session termination | Issues HTTP DELETE only when mode/Server supports termination per revision, then cleans up Client resources. |

Example headers issued by some stateful deployments:

```text
Mcp-Session-Id: session-token-issued-by-server
MCP-Protocol-Version: 2025-06-18
```

These values are **illustrative**, not credentials. `Mcp-Session-Id` does not replace HTTP authentication, and Clients must never print session IDs into public logs.

### 10.2. When to Use HTTP DELETE

In Streamable HTTP revisions/modes supporting **session termination**, Clients may request session teardown via HTTP DELETE on the MCP endpoint with the session header per spec. However, a Server may **not support** it or may run stateless; a response like "method not allowed" must be handled per contract/version, not treated as a security bug or retried endlessly.

**Never assume a universal JSON-RPC `shutdown` method exists across all MCP Servers.** Closing connections/sessions must follow transport, SDK, and resource-ownership rules.

### 10.3. Distinguishing Legacy HTTP/SSE from Streamable HTTP

Some systems still run prior-generation transports, such as legacy HTTP/SSE setups. Never reuse the exact same header set, endpoint paths, or close sequence across transports expecting compatibility.

The version matrix test suite must identify the **actual transport**, not merely label it "HTTP". When upgrading to Streamable HTTP, rerun initialize, discovery, session, and close tests against the new release's routes and adapters.

## 11. Closing Connections: Graceful Close and Cleanup Are Not Identical

A solid lifecycle does not end at `tools/list`. Tests must prove that when the Host stops using an MCP Server, resources are released according to ownership:

- Accept no new tool calls once state transitions to `CLOSING`.
- Decide whether to **await, cancel, or record unknown outcome** for in-flight requests.
- Clean up subscriptions/listeners, pending JSON-RPC requests, streams, and schedulers.
- Close the transport/HTTP session/STDIO process appropriately for **version, mode, and SDK**.
- Retain no stale callbacks capable of calling into a closed Client.
- Be able to open a **fresh connection** and reinitialize without leaking prior session state.

```mermaid
sequenceDiagram
    autonumber
    participant H as Host Lifecycle Manager
    participant C as MCP Client
    participant S as MCP Server
    participant B as Backend
    Note over H,B: MCP session is READY
    H->>H: Transition READY -> CLOSING
    H->>H: Reject new tool calls
    alt Read-only requests in flight
        H->>C: Await within grace period or cancel
        C-->>S: Best-effort cancellation if supported
    else Write requests with unknown outcome
        H->>H: Record operationId and UNKNOWN status
        H->>B: Reconcile per business policy
    end
    H->>C: Close session/transport via SDK
    C-->>S: HTTP DELETE session if supported / STDIO close streams
    C-->>H: Close complete or timeout error
    H->>H: Cleanup, state=CLOSED
```

### 11.1. Safe Host Close Sequence

Use phases like:

```text
stopAcceptingNewRequests()
markConnectionClosing(configuredServerId, connectionEpoch)

for each inFlightRequest:
    if readOnly && withinGraceDeadline:
        optionallyAwaitCompletion()
    else:
        issueBestEffortCancellationWhenSupported()
        recordOutcomeAndReconciliationNeed()

releaseToolCallbacksAndCatalogViewsForNewRequests()
closeTransportOrSessionViaSdk()
waitForShutdownWithinBoundedTimeout()
releaseListenersExecutorsStreamsAndOwnedProcesses()
markClosed()
```

This is **pseudocode**, not MCP Java SDK API names. Never block indefinitely if the Server ignores close, and never assume every pending request ended with `FAILED`.

### 11.2. Cancellation Does Not Guarantee Rollback

If the Client sends `notifications/cancelled` to abort an active request, the Server may already have committed a write operation before seeing the signal. A tool like `orders.cancel` or `payments.refund` may return late or lose its response because the transport closed.

Critical test:

```text
given tool write started before shutdown
and backend committed before transport closed
and Client did not receive final CallToolResult

when Host closes connection and reconnects

then Host does not blindly replay the same write
and operation status is reconciled via trusted backend
and new session uses a new handshake and policy check
```

The JSON-RPC `id` only correlates messages in the protocol; **it is not a business idempotency key**. An operation ID/transaction ID must be generated by the application or a trusted backend, bound to the action and target.

### 11.3. Graceful Close vs. Force Close

| Scenario | Reasonable Action | What to Assert |
| --- | --- | --- |
| No in-flight requests | Close session/transport immediately per SDK. | Zero leaked connections/processes/listeners. |
| Short read-only tool running | Optionally wait within grace deadline. | Zero pending calls remain after close. |
| Hung read-only tool | Best-effort cancellation and cleanup. | No threads/pools held indefinitely. |
| Write tool in progress | Never assume failure; reconcile outcome. | No blind retries or duplicate side effects. |
| HTTP session supports DELETE | Send termination request with matching session/version. | Server drops session; response handled per contract. |
| Server does not support DELETE | Clean up Client/local transport; apply SDK policy. | Never retry DELETE endlessly; never claim Server deleted session. |
| Host-spawned STDIO process | Close streams and wait with timeout; terminate owned process if needed. | Zero leaked child processes after teardown. |
| Shared HTTP Server across Clients | Close **this Client's session**, never kill the Server service. | Client B keeps working. |

### 11.4. Do Not Invent a Universal Shutdown Message

MCP defines no universal JSON-RPC `shutdown` method that every Server/SDK must support. Some SDKs expose a Java `close()` method or dispose hook, which is a **library lifecycle API**, not necessarily a JSON-RPC method.

If your project defines a custom shutdown extension, test it specifically and document the version; never treat it as a general MCP protocol oracle.

## 12. Fault Injection During Initialize: Errors Before READY

Initialization failures are often missed when integration tests only use a "well-behaved" Server.

| ID | Injected Fault | Expectation |
| --- | --- | --- |
| F-INIT-01 | Missing STDIO executable or permission denied. | Clear spawn error, zero requests sent, process handles cleaned up. |
| F-INIT-02 | Process starts yet ignores stdin. | Bounded initialize timeout, never hangs worker indefinitely. |
| F-INIT-03 | Server emits malformed JSON. | Parse/protocol error, never transitions to READY. |
| F-INIT-04 | Server responds with mismatched `id`. | Initialize result never miscorrelated; pending request handled cleanly. |
| F-INIT-05 | Response omits `protocolVersion`. | Never guesses negotiated version; fails. |
| F-INIT-06 | Server returns unsupported version. | Exposes no workflow tools and never enters READY. |
| F-INIT-07 | `capabilities` has wrong type/schema. | Never exposes tools built from invalid metadata. |
| F-INIT-08 | Server omits `tools` capability. | Never blindly calls `tools/list` and treats error as unexpected. |
| F-INIT-09 | Client sends `notifications/initialized` too early. | Harness catches ordering violation; never marks initialized valid. |
| F-INIT-10 | Server drops connection mid-initialize. | Cleans up pending request; never reuses failed session/epoch. |
| F-INIT-11 | HTTP 401/403 during handshake. | Never retries to bypass authorization; reports auth failure. |
| F-INIT-12 | Malformed/mismatched HTTP session header. | Never proceeds with an unaccepted session. |
| F-INIT-13 | Unsupported reverse request from Server. | Never auto-accepts; handles unsupported per SDK/policy. |
| F-INIT-14 | Server sends `serverInfo.name` spoofing internal Server. | Host still trusts configuredServerId and transport auth. |

### 12.1. Guarding Against "Fake READY"

An anti-pattern:

```text
try:
    mcpClient.initialize()
catch:
    log("Initialization failed")

toolRegistry.registerAllConfiguredTools()
markReady()
```

After initialize fails, callbacks still reach the model and explode only at execution time. Tests must assert **zero active callbacks** exist for a failed session; even if the Host keeps old metadata for diagnostics, it must never act as execution authorization.

### 12.2. Timeout Does Not Prove Client/Server "Did Nothing"

An HTTP initialize timeout may have created a session on the Server whose response carrying the session ID never reached the Client. Enforce Server-side cleanup/capacity limits, proper session timeouts, and bounded retries without guessing session IDs. For STDIO, the child process may still be alive after an initialize timeout; tests must check cleanup per ownership.

## 13. Fault Injection During Discovery: Bad, Missing, or Late Catalogs

Group discovery faults into:

- **Protocol/schema:** malformed JSON-RPC, non-array `tools`, invalid tool metadata.
- **Pagination:** cyclic cursors, page timeouts, exceeding max pages.
- **Version/feature mismatch:** Client calls unadvertised or version-unsupported methods.
- **Authorization:** different callers see different catalogs; cross-scope cache leaks.
- **Lifecycle:** Server disconnects or reconnects mid-refresh.
- **Concurrency:** bursts of `list_changed`, stale refresh publishing after newer refresh.

### 13.1. Keep Snapshots Atomic

```mermaid
flowchart TD
    A[Receive discovery trigger] --> B{Session READY and capability present?}
    B -->|No| C[Skip discovery, record reason]
    B -->|Yes| D[Fetch first page]
    D --> E{Valid response?}
    E -->|No| F[Refresh failed, keep safe state]
    E -->|Yes| G{Has nextCursor?}
    G -->|Yes| H[Check cursor / max pages]
    H --> D
    G -->|No| I[Validate entire catalog]
    I --> J{connectionEpoch still current?}
    J -->|No| K[Discard stale-epoch snapshot]
    J -->|Yes| L[Publish new snapshot atomically]
```

**Note:** retaining stale metadata snapshots can aid diagnostics, yet **must never permit continuing to invoke tools** on a disconnected Server or after permissions are revoked. Execution gates must verify liveness, permissions, and contract at call time.

### 13.2. Valid Empty Catalog vs. Timeout

```json
{
  "jsonrpc": "2.0",
  "id": 31,
  "result": {
    "tools": []
  }
}
```

This is a **successful** empty tools snapshot for a valid session. Never treat it as an error to keep stale callbacks alive indefinitely. Conversely, a `tools/list` timeout must never be treated as `tools:[]` without a real verified result.

### 13.3. `list_changed` Across Versions and Capabilities

If the Server declares `tools.listChanged=true`, tests can emit `notifications/tools/list_changed` and verify refresh. If the Server **does not declare** support, never write tests demanding it emit notifications. The Host may still apply an app-level refresh policy on reconnect or admin trigger, which is an **application choice**, not a Server obligation for an unadvertised capability.

### 13.4. Closing a Session Mid-Pagination

Race test:

```text
given epoch=7 is reading tools/list page 2
when Host transitions to CLOSING and starts epoch=8
and page 2 response for epoch=7 arrives late

then no catalog from epoch=7 is published over epoch=8
and no new tools/call starts on epoch=7
and old pending result is discarded/categorized safely
```

When multiple Servers exist, a refresh failure on `orders-prod` must never wipe tools from `catalog-prod` while the latter remains READY.

## 14. Fault Injection on Close: Cleanup, Late Responses, and Side Effects

Closing a connection can obscure responses from the Server. Therefore, tests must not only assert `close()` was called, but observe **real resources and business outcomes**.

| ID | Scenario | Assertion |
| --- | --- | --- |
| F-CLOSE-01 | Close while READY, no pending calls. | CLOSED, zero lingering transport resources. |
| F-CLOSE-02 | Close called twice in a row. | Handled idempotently with no leaks per SDK contract. |
| F-CLOSE-03 | Close before initialize completes. | Pending init cancels/times out safely; no fake READY. |
| F-CLOSE-04 | Close during `tools/list` pagination. | No partial or stale-session snapshot published. |
| F-CLOSE-05 | Close while read tool is pending. | Bounded grace/cancel per policy; never hangs forever. |
| F-CLOSE-06 | Close after write tool commits yet loses response. | Outcome UNKNOWN until reconciled; no blind retry. |
| F-CLOSE-07 | Server crashes on STDIO close. | Handles and ownership cleaned up; not marked clean shutdown. |
| F-CLOSE-08 | HTTP DELETE session supported. | Request carries exact session/headers and termination state verified. |
| F-CLOSE-09 | HTTP DELETE rejected as unsupported. | Handled cleanly; no infinite retry; local cleanup completes. |
| F-CLOSE-10 | HTTP session already expired. | Stale session discarded; test reconnect/fresh initialize. |
| F-CLOSE-11 | Late response arrives after CLOSED. | Never delivered to another user/tenant or stale callback. |
| F-CLOSE-12 | Listeners/workers remain after close. | Assert zero pending resources or matching cleanup metric. |
| F-CLOSE-13 | Server A closes while Server B stays active. | Does not kill shared HTTP Server or B's connection. |
| F-CLOSE-14 | Cancellation never reaches Server. | Never infer backend rollback; reconcile writes. |
| F-CLOSE-15 | Reconnect after close. | Fresh epoch, fresh handshake, fresh catalog, right auth/scope. |

### 14.1. Why Pending Request Counts Matter

If an MCP Client closes its transport without releasing promises/futures awaiting JSON-RPC responses, the application may:

- Retain unnecessary memory, sessions, or threads.
- Block application shutdown from completing.
- Hold sensitive data in queues.
- Misroute a late response into a newer request.

Alongside socket/process checks, inspect lifecycle metrics/futures or test harness state where supported by the SDK. Never merely assert Java's `close()` returned without checking side effects.

### 14.2. Never Treat Cleanup as Proof Backend Data Was Reverted

Even after a STDIO process exits or an HTTP session terminates, **a database transaction or downstream call may already have committed**. For side-effecting workflows, use operation IDs/idempotency and query backend state per policy rather than treating CLOSED as proof of business failure.

## 15. Designing an Integration-Test Harness: Controlling Versions and Failure Scenarios

A durable suite separates four parts:

```text
JUnit 5 / test runner
    |
    +-- MCP Test Harness
    |     +-- runs real Client or cleanly interfaced adapter
    |     +-- scripted MCP Server / fake transport
    |     +-- captures JSON-RPC messages, headers, session state
    |
    +-- Fake backend / repositories
    |     +-- counts invocations
    |     +-- supports controlled delays, failures, and commits
    |
    +-- Lifecycle assertions
    |     +-- READY/CLOSED states
    |     +-- version, capabilities, catalog, epoch
    |     +-- zero tool calls before initialize or after close
    |
    +-- Fault injector
          +-- malformed responses / timeouts / EOF / 401/403
          +-- cyclic nextCursor / dropped connections / late responses
          +-- unsupported HTTP DELETE / process crashes
```

**No live model is needed** to verify the protocol: the Client can call `tools/list`, `resources/list`, and `prompts/list` directly. To test Spring AI `ChatClient`, use a fake model, scripted tool-call proposals, or mock provider to control invocation paths deterministically.

### 15.1. Prefer Deterministic Tests

Avoid writing tests like "sleep 10 seconds, hope timeout triggers". Instead use:

- Barriers/latches or scripted schedulers to control exact response timing.
- Fake clocks for application-layer timeouts/deadlines.
- Scripted server replies for versions, capabilities, and pagination.
- Fake repositories recording read/write calls and side effects.
- Hard maximum test timeouts to prevent CI hangs.
- Assertions on **messages and states**, not merely log strings.

A fast fake transport tests Host logic quickly; you still need **real transport integration tests** for STDIO and Streamable HTTP because framing, session headers, and process cleanup cannot be proved by a fake transport.

### 15.2. Phased Scenario Structure

```text
scenario("happy lifecycle"):
  GIVEN server responds to initialize with supported version
  WHEN client connects
  THEN initialized notification is sent after success
  AND Host becomes READY

  WHEN Host discovers tools/resources/prompts
  THEN only advertised features are requested
  AND all pagination pages are read
  AND catalog is published atomically

  WHEN Host closes
  THEN new requests are rejected
  AND in-flight requests are resolved/cancelled by policy
  AND transport/session is closed as supported
  AND Host becomes CLOSED
```

This scenario is **test pseudocode**. It does not imply `scenario`, `client.connect`, or `host.close` exist in the MCP SDK.

## 16. Java/JUnit 5: Testing Handshakes at the JSON-RPC Level

The Java snippet below is an **SDK-independent JSON-RPC contract test**. It shows how to validate `initialize` requests, `InitializeResult` responses, and `initialized` notifications using Jackson. To make it a real integration test, replace fixtures with messages captured from a live MCP Client/Server or harness.

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

import java.util.Set;

import static org.junit.jupiter.api.Assertions.*;

final class McpInitializeWireContractTest {

    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void initializeMustHaveVersionCapabilitiesAndClientInfo()
            throws Exception {

        JsonNode request = mapper.readTree("""
                {
                  "jsonrpc": "2.0",
                  "id": 1,
                  "method": "initialize",
                  "params": {
                    "protocolVersion": "2025-06-18",
                    "capabilities": {},
                    "clientInfo": {
                      "name": "test-host",
                      "version": "1.0.0"
                    }
                  }
                }
                """);

        assertEquals("2.0", request.path("jsonrpc").asText());
        assertTrue(request.path("id").isNumber());
        assertEquals("initialize", request.path("method").asText());
        assertTrue(request.path("params").path("capabilities").isObject());
        assertEquals("2025-06-18",
                request.path("params").path("protocolVersion").asText());
        assertFalse(request.path("params")
                .path("clientInfo").path("name").asText().isBlank());
    }

    @Test
    void negotiatedVersionMustBeSupportedByClient()
            throws Exception {

        JsonNode response = mapper.readTree("""
                {
                  "jsonrpc": "2.0",
                  "id": 1,
                  "result": {
                    "protocolVersion": "2025-06-18",
                    "capabilities": {"tools": {}},
                    "serverInfo": {
                      "name": "orders-test",
                      "version": "2.0.0"
                    }
                  }
                }
                """);

        Set<String> supported = Set.of("2025-06-18");
        String negotiated = response.path("result")
                .path("protocolVersion").asText();

        assertEquals("2.0", response.path("jsonrpc").asText());
        assertEquals(1, response.path("id").asInt());
        assertTrue(supported.contains(negotiated));
        assertTrue(response.path("result")
                .path("capabilities").has("tools"));
        assertNotEquals(negotiated, response.path("result")
                .path("serverInfo").path("version").asText());
    }

    @Test
    void initializedNotificationMustNotHaveRequestId()
            throws Exception {

        JsonNode notification = mapper.readTree("""
                {
                  "jsonrpc": "2.0",
                  "method": "notifications/initialized"
                }
                """);

        assertEquals("notifications/initialized",
                notification.path("method").asText());
        assertFalse(notification.has("id"));
        assertFalse(notification.has("result"));
        assertFalse(notification.has("error"));
    }

    @Test
    void unsupportedNegotiatedVersionMustBeRejected()
            throws Exception {

        JsonNode response = mapper.readTree("""
                {
                  "result": {
                    "protocolVersion": "unsupported-by-test-client",
                    "capabilities": {"tools": {}}
                  }
                }
                """);

        String negotiated = response.path("result")
                .path("protocolVersion").asText();

        assertFalse(Set.of("2025-06-18").contains(negotiated));
        // Additional integration assertions: Client never becomes READY,
        // never sends tools/list, and must clean up transport.
    }
}
```

**Snippet limitations:** this test uses static fixtures, does not prove the real SDK emits matching wire messages, does not test response ID correlation, and does not test HTTP framing. To turn it into an **integration test**, capture messages from a real test Client/Server and assert actual ordering and state transitions.

### 16.1. MCP Java SDK/Server Test Pseudocode

SDK signatures vary across releases; never assume all methods below exist verbatim:

```text
harness = startMcpServer(
    transport = "stdio" or "streamable-http",
    supportedProtocolVersions = configuredTestMatrix,
    advertisedCapabilities = ["tools", "resources", "prompts"],
    testBackend = FakeOrdersBackend()
)

client = createMcpClientForTest(harness.endpointOrProcess)

client.connectAndInitialize()
assert client.negotiatedProtocolVersion in SUPPORTED_VERSIONS
assert client.state == READY

catalog = client.listAllAdvertisedFeaturesWithPagination()
assert catalog.tools.contains("orders.lookup")
assert catalog.resources.contains("docs://policies/returns")
assert catalog.prompts.contains("support.reply")

client.closeAccordingToTransport()
assert client.state == CLOSED
assert noNewToolsCallAfterClose()
assert noOwnedProcessOrSessionLeak()
```

`connectAndInitialize`, `listAllAdvertisedFeaturesWithPagination`, and `closeAccordingToTransport` here are **behavioral descriptions of a test harness**, not guaranteed APIs on `McpSyncClient` or `McpAsyncClient`.

### 16.2. Testing Ordering with a Recorder

A recorder can capture **message types** without storing secrets:

```text
00 -> Client->Server: initialize (id=1)
01 <- Server->Client: initialize result (id=1)
02 -> Client->Server: notifications/initialized
03 -> Client->Server: tools/list (id=10)
04 <- Server->Client: tools/list result (id=10)
05 -> Client->Server: resources/list (id=11)
06 <- Server->Client: resources/list result (id=11)
07 -> Client->Server: prompts/list (id=12)
08 <- Server->Client: prompts/list result (id=12)
09 -> Host: close
10 -> SDK: transport/session cleanup
```

Test assertions should verify **mandatory ordering relationships** without over-constraining the relative order of **independent** discovery requests if the SDK may run them concurrently. For example, `tools/list` and `resources/list` need not follow a rigid order relative to each other, yet neither may execute before valid initialization.

## 17. Spring AI: Testing Connections and Callbacks Independently of Model Choice

In Spring AI, MCP tools may be adapted into `ToolCallback` or `ToolCallbackProvider` depending on the release. If you simply ask a model to "call orders.lookup", tests can fail because the model **declined to choose the tool**, not because the MCP lifecycle broke.

Separate two test suites:

### 17.1. MCP Protocol Integration Tests

- Connect to the test Server over STDIO or HTTP.
- Observe handshake/negotiation.
- Call discovery directly through the MCP Client.
- Assert status, catalog, schemas, and session state.
- Close/reconnect and verify zero leaked resources.

### 17.2. Spring AI Host Integration Tests

- Use a fake model response proposing a specific tool.
- Verify provided callbacks come only from **READY Servers** authorized for the caller.
- Verify callbacks route to the exact `configuredServerId` and original tool name.
- When a Server fails/closes, Host **never runs stale callbacks**.
- On reconnect, Host refreshes capabilities/catalog and issues updated callbacks per policy.
- If the model requests a tool before initialize or after close, the execution gate blocks it before transport.
- Never treat an error tool result as a successful business outcome.

Example Spring AI MCP Client starter from supporting releases:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-client</artifactId>
</dependency>
```

Illustrative STDIO configuration:

```yaml
spring:
  ai:
    mcp:
      client:
        stdio:
          connections:
            orders:
              command: java
              args:
                - "-jar"
                - "/opt/mcp/orders-server.jar"
```

**Never treat the dependency/config above as proof of timeout or close behavior.** Spring AI BOM, MCP Java SDK, auto-configuration, starter/property names, and shutdown hooks may differ between releases. Tests must log the **exact project versions**, SDK Client mode, transport, and adapter beans in use.

### 17.3. Shutdown Inside a Spring Boot Application Context

When the Spring Boot context closes, framework-managed MCP Clients/transports/processes must clean up according to the lifecycle of the beans owning them.

Tests can:

1. Start a test application context against a mock MCP Server.
2. Wait for handshake completion and verify catalog/callbacks.
3. Close the Spring context.
4. Assert zero owned STDIO processes, pending requests, or connection leaks remain.
5. For shared HTTP Servers, assert only the Client's session closed without stopping another test's Server.
6. Boot a fresh context; verify a fresh handshake and no reuse of old sessions/epochs.

Never write tests coupled to private bean internals or a guessed `shutdown` method when the project uses a different SDK release.

## 18. Comprehensive Lifecycle and Version Integration Matrix

Maintain a **baseline matrix** for each supported transport/version. Test IDs below are team-managed labels.

| ID | Phase | Condition / Fault | Expected Outcome |
| --- | --- | --- | --- |
| L-01 | Init | STDIO Server with matching protocol version. | Initialize + initialized in order, READY. |
| L-02 | Init | HTTP Server with matching protocol version. | Handshake succeeds, headers/session handled properly. |
| L-03 | Init | Server returns another version supported by Client. | Accepts negotiated version per SDK. |
| L-04 | Init | Server returns unsupported version. | Rejects, never READY, cleans up. |
| L-05 | Init | Malformed `InitializeResult`. | Fails, exposes no callbacks. |
| L-06 | Init | `notifications/initialized` without `id`. | Valid notification, awaits no JSON-RPC response. |
| L-07 | Init | Disconnect mid-handshake. | Pending init fails cleanly, zero leaked processes/sessions. |
| L-08 | Discovery | `tools` advertised, single page. | Complete tools catalog with valid schemas. |
| L-09 | Discovery | `resources` not advertised. | Does not blindly call `resources/list`. |
| L-10 | Discovery | `prompts` advertised, empty list. | Valid empty snapshot. |
| L-11 | Discovery | `tools/list` returns `nextCursor`. | Reads all pages without mutating opaque cursor. |
| L-12 | Discovery | Page 2 times out. | Partial snapshot not published. |
| L-13 | Discovery | Cyclic cursor. | Stops at max pages, records error. |
| L-14 | Discovery | Server supports `list_changed`. | Refreshes exact Server/catalog type. |
| L-15 | Discovery | `list_changed` arrives while Host is CLOSING. | Starts no new refresh. |
| L-16 | Discovery | Admin user vs. standard user. | No cross-tenant metadata/callback leak. |
| L-17 | Discovery | Two Servers expose identically named tool. | Zero collisions or misrouting. |
| L-18 | Lifecycle | Tool call before READY. | Host blocks before sending MCP request. |
| L-19 | Lifecycle | Model invokes stale callback after reconnect. | Execution gate rejects or uses valid refreshed callback. |
| L-20 | Close | Zero in-flight requests. | CLOSED and cleanup complete. |
| L-21 | Close | Read request still running. | Bounded grace/cancel, never hangs. |
| L-22 | Close | Write tool has outcome UNKNOWN. | Reconciled, never blindly retried. |
| L-23 | Close | STDIO process refuses to exit. | Bounded termination respecting process ownership. |
| L-24 | Close | HTTP session supports DELETE. | Terminates matching session/version; cleans up. |
| L-25 | Close | HTTP DELETE unsupported. | Error handled per contract; local cleanup completes. |
| L-26 | Close | Late response after CLOSED. | Never routed to new request/tenant. |
| L-27 | Reconnect | Capabilities change after Server restart. | Fresh initialize, updated feature gates and catalog. |
| L-28 | Reconnect | Stale session/version header. | Invalid session not reused; fresh session created. |
| L-29 | Version | Newer Client ↔ supported older Server. | Capability-based fallback; never calls absent features. |
| L-30 | Version | Older Client ↔ newer Server. | Proper negotiation or clean rejection. |
| L-31 | Security | `serverInfo.name` spoofs internal Server. | Does not replace configuredServerId/auth. |
| L-32 | Observability | Auth/transport/protocol/tool errors differ. | Logs/metrics classify cleanly without leaking credentials/session IDs. |

### 18.1. "Pass" Means More Than Not Throwing Exceptions

A solid test case specifies:

- **Observable input:** which messages/headers/process actions were sent?
- **Expected protocol event:** result, notification, error, or expected absence per contract.
- **Expected Host state:** READY, DEGRADED, CLOSING, CLOSED, FAILED.
- **Expected resource state:** process, connection, listener, future, session.
- **Expected business state:** presence/absence of tool side effects and verified state.
- **Expected security state:** caller/tenant permissions enforced and no metadata leaked.

For example, if `close()` returns fast while a child process hangs or a stale callback can still hit an old session, the test **has NOT passed**.

## 19. Observing and Diagnosing Lifecycle Failures

A multi-Server system needs telemetry sufficient to separate errors by phase and connection epoch.

| Field/Metric | Meaning |
| --- | --- |
| `configuredServerId` | Host-managed MCP source key. |
| `transportMode` | STDIO, Streamable HTTP, or legacy when present. |
| `sdkVersion` / `springAiVersion` | Active library combination. |
| `offeredProtocolVersion` | Version initially requested by Client. |
| `negotiatedProtocolVersion` | Accepted protocol version. |
| `clientCapabilityNames` / `serverCapabilityNames` | Effective feature gates. |
| `connectionEpoch` | Host session/connection generation. |
| `initializeDuration` | Time to complete handshake. |
| `discoveryDuration` / `discoveryPageCount` | Catalog duration and page count. |
| `catalogGeneration` / `toolCount` | Published snapshot metrics. |
| `closeDuration` | Teardown duration. |
| `inFlightRequestCount` | Requests still running at close. |
| `lateResponseCount` | Responses arriving after timeout/close. |
| `sessionExpiredCount` | Count of expired HTTP sessions. |
| `protocolErrorCount` | Framing/JSON-RPC/invalid-version errors. |

### 19.1. Example Valid Timeline

```text
server=orders-prod epoch=12 transport=stdio
00:00.000 CONNECTING
00:00.080 INITIALIZING initialize(id=1, version=2025-06-18)
00:00.130 initialize-result(id=1, version=2025-06-18)
00:00.135 notifications/initialized
00:00.140 READY
00:00.150 tools/list(id=10)
00:00.180 tools/list-result(id=10, tools=2)
00:00.185 catalogGeneration=6
00:10.000 CLOSING
00:10.050 transport closed and process exited
00:10.055 CLOSED pendingRequests=0
```

This is an illustrative mock log; timestamps and generations are not standard MCP fields. Most valuable are **ordering, correlation IDs, and states**.

### 19.2. Never Log Sensitive Data

Never log raw Bearer tokens, `Mcp-Session-Id`, tool arguments carrying customer data, resource contents, or full prompts. You may record normalized request codes, tool counts, schema fingerprints, and correlation IDs. When fault injection triggers error messages, ensure test logs do not accidentally dump real credentials.

## 20. Case Studies and Discussion Exercises

### Exercise 1. Confusing Server Software Version with MCP Version

A Server returns `protocolVersion:"2025-06-18"` and `serverInfo.version:"2.4.0"`. A tester compares `2.4.0` against supported MCP versions and concludes the Client is incompatible.

Where is the mistake? Identify which field governs protocol negotiation and which is merely software metadata.

### Exercise 2. Discovering Before Initialized

A Client receives `InitializeResult` and immediately calls `tools/list` without completing `notifications/initialized` per the version lifecycle. Design a test recorder verifying message ordering and READY state transitions.

### Exercise 3. Different Preferred Versions with a Common Fallback

A Client supports versions A and B; the Server rejects A yet responds with B, which the Client supports. When can the Client proceed? Why should tests not require the negotiated version to always equal the initial proposal?

### Exercise 4. Server Does Not Advertise `prompts` Capability

An MCP Server returns only `capabilities.tools`. The Host still calls `prompts/list`, gets an error, and marks the whole Server FAILED. Identify the feature-gate bug and how to fix the test logic.

### Exercise 5. Multi-Page Catalog Fails Mid-Way

`tools/list` page 1 returns 10 tools and `nextCursor`; page 2 times out. The Host immediately publishes those 10 tools as the new snapshot, deleting page 2's tools that existed in the previous cache. Why is this wrong? Specify atomic snapshot publication and a retry policy.

### Exercise 6. STDIO Drops Mid-Initialize

A Server process starts yet exits before returning `initialize`. Which tests prove the Host never enters READY, creates no live callbacks, and leaks no processes or pending futures?

### Exercise 7. Expired HTTP Session

A Client retains `Mcp-Session-Id` from an earlier session after the Server restarted and receives a session error. Should it simply retry `tools/call` with the old header? Design fresh reconnect/initialize, catalog refresh, and handling of write tools with unknown outcomes.

### Exercise 8. Two Clients Share One HTTP Server

Client A closes its session. A developer shuts down the entire HTTP Server thinking closing a Client closes the Server. What happens to Client B? Design a test proving properly scoped session cleanup.

### Exercise 9. Error When Closing During a Write Tool

A `payments.refund` tool commits, yet the Client closes the transport before receiving the response. A test asserts "refund did not happen because Client is CLOSED". How is this assertion wrong? Where do operation IDs, idempotency, and reconciliation belong?

### Exercise 10. Capabilities Change After Deploy

The old Server had only tools; the new build adds resources. The Host receives only `notifications/tools/list_changed` and tries to infer the Server now supports resources. Why must a full re-handshake occur when builds change? How should you test `InitializeResult` and resource discovery?

### Exercise 11. Duplicate Tool Names Across Two Servers

Both `orders-prod` and `catalog-prod` expose `search`. After `orders-prod` reconnects, the Host overwrites `catalog-prod`'s `search` callback. Specify the identity key and assertions for routing, permissions, and epochs.

### Exercise 12. Calling Close Twice

The MCP Client closes normally, then the Spring Boot context invokes cleanup again during shutdown. How do you test zero resource leaks, zero out-of-scope process kills, and zero unhandled exceptions? Should you assume every SDK's `close()` is idempotent?

## 21. Operations and Release Checklist

Before shipping a new Spring AI + MCP Client/Server build, verify:

- [ ] Test records capture the exact **MCP protocol version, Spring AI BOM, MCP Java SDK, and transport mode**.
- [ ] `initialize`/`notifications/initialized` follow the chosen lifecycle properly.
- [ ] When versions are incompatible, the Client rejects and cleans up; no fake READY.
- [ ] Client and Server capabilities are verified independently.
- [ ] Each discovery method is called only when the matching capability is advertised.
- [ ] `tools/list`, `resources/list`, and `prompts/list` are tested with both empty catalogs and pagination.
- [ ] Catalog snapshots are never published partially on errors or epoch changes.
- [ ] `list_changed` is tested per advertised capability and never treated as capability renegotiation.
- [ ] STDIO process startup/shutdown, stdout/stderr separation, and EOF are tested for real.
- [ ] Streamable HTTP sessions, version headers, auth, streaming/close are tested per active mode.
- [ ] Never assume HTTP DELETE is supported by every Server or that a universal JSON-RPC `shutdown` exists.
- [ ] Close blocks new tool calls, handles in-flight calls per policy, and cleans up listeners/futures/processes/sessions.
- [ ] Write tools after timeouts/close enter UNKNOWN and are reconciled rather than blindly retried.
- [ ] `ChatClient` callbacks never reference CLOSED connections or revoked permissions.
- [ ] Multi-Server systems never mix tool names, sessions, callers, or tenants.
- [ ] Logs/metrics record phases and versions without leaking tokens, session IDs, or customer data.
- [ ] Every actually supported Client–Server–transport combination has smoke/integration coverage.
- [ ] Tests enforce bounded max timeouts so fault injection never hangs CI.

## 22. Takeaways

MCP integration testing must cover the **entire lifecycle**: opening transport, `initialize`, negotiating protocol version, completing `notifications/initialized`, discovering catalogs according to capabilities, then closing connections/sessions and cleaning up resources. A test proving only that `tools/call` succeeded is **not enough** to ensure the Host behaves cleanly when Servers restart, Clients upgrade, or HTTP sessions expire.

Use the **negotiated protocol version** and **active session capabilities** as the foundation for discovery. `tools/list`, `resources/list`, `prompts/list`, and `nextCursor` must be verified against real responses; a valid empty catalog is not an error, and a timed-out page must never be published as a complete snapshot. When Servers/sessions change, reinitialize per SDK; never treat `list_changed` as a capability change notice.

During teardown, distinguish **closing transport, terminating an HTTP session, and stopping a Server process**. There is no universal JSON-RPC `shutdown`; cancellation is best effort and **never proves rollback**. Tests must track in-flight request states, handle late responses, block stale callbacks, and verify zero leaked resources.

Every release needs a **version–transport–feature matrix**, deliberate fault injection, and assertions over **message ordering, Host state, catalogs, permissions, and business side effects**. That is how a Spring AI + MCP integration not only boots cleanly, but **detects incompatibilities, fails safely, and shuts down cleanly** in real-world scenarios.

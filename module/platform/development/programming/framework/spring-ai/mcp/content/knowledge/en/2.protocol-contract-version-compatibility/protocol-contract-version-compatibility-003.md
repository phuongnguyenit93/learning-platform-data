# The `initialize` and `initialized` Lifecycle in Sessioned Versions

> **Lesson Objective:** Explain why MCP requires an initialization step, the order and meaning of `initialize`/`notifications/initialized`, how both sides decide whether versions are compatible, and how to inspect a Spring AI MCP Client/Server when a connection is not yet ready.

**Chapter Context:** *Protocol Contract and Version Compatibility* of module **SPRING_AI_MCP**. Throughout this module, Spring AI enables AI applications to use tools, resources, and prompts through the Model Context Protocol (MCP) contract. This lesson dives into **when that contract takes effect**, before a `ChatClient` can invoke a tool from an MCP Server.

## 1. A Connection to a Server Does Not Mean It Is Ready to Call Tools

Suppose a Spring Boot application uses Spring AI to build a customer support assistant. The application might connect to an MCP Server exposing the following capabilities:

- Tool `get_order_status` to look up order status.
- Resource containing the return policy.
- Prompt template to summarize a support request.

An open TCP/HTTP connection, or a newly launched MCP Server process over STDIO, only proves that **the transport channel exists**. The Client does not yet know which protocol version the Server uses, which capability groups it advertises, or whether it has agreed to begin business exchanges.

In MCP versions that organize interactions around an initialization lifecycle, the Client and Server perform a **protocol-level handshake**:

1. The MCP Client sends an `initialize` request containing its proposed protocol version, Client capabilities, and software identification info.
2. The MCP Server returns an `initialize` response with the selected version, Server capabilities, and Server info.
3. The Client evaluates the result and proceeds only if the version is usable.
4. The Client emits a `notifications/initialized` notification to signal that initialization is complete.
5. Both sides begin exchanging business messages according to the negotiated capability set.

Two very similar names with different natures:

| Component | JSON-RPC Message Type | Sender | Meaning |
| --- | --- | --- | --- |
| `initialize` | **Request**, with `id` | Client → Server | Proposes starting a session; sends version, capabilities, `clientInfo`. |
| `initialize` response | **Response**, same `id` | Server → Client | Reports `protocolVersion`, `capabilities`, `serverInfo`, or an error. |
| `notifications/initialized` | **Notification**, **no `id`** | Client → Server | Client has processed the initialization result and is ready to proceed. |

`initialized` **is not** the response to `initialize`. It is a separate notification sent after a successful response. A notification has no corresponding response, and the Client must not treat waiting for an "initialized reply" as part of the normal flow.

## 2. Lifecycle at the Message Level

MCP uses **JSON-RPC 2.0** for requests, responses, and notifications. Depending on the transport, these messages are transmitted over STDIO or HTTP; the JSON payloads below show the **protocol payload**, excluding HTTP headers, endpoints, or stream framing.

### 2.1. Step A — Client Sends `initialize`

An illustrative request:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-06-18",
    "capabilities": {},
    "clientInfo": {
      "name": "spring-ai-support-assistant",
      "version": "1.0.0"
    }
  }
}
```

In this example, `2025-06-18` is an **illustrative protocol version milestone**, not a claim that it is the latest version at the time of reading. Which milestone to use in a real project depends on the capabilities of the deployed SDK, Spring AI, and MCP Server.

Key fields:

| Field | Purpose | Notes |
| --- | --- | --- |
| `jsonrpc` | Identifies a JSON-RPC 2.0 message. | Value `"2.0"` in the example. |
| `id` | Correlates the response with the request. | This is a request so it has an `id`; do not confuse with an HTTP session ID. |
| `method` | Identifies the initialization operation. | Value `"initialize"`. |
| `protocolVersion` | MCP version proposed by the Client. | Not synonymous with the Spring AI library version or model version. |
| `capabilities` | Capability groups the Client can support. | For example, capabilities related to roots, sampling, or extension groups depending on version. |
| `clientInfo` | Name and version of the Client software. | Used for identification/compatibility; not identity authentication. |

`capabilities: {}` is used to keep the example simple. It does not mean real-world MCP Clients support no features; the Client should advertise the exact capabilities it implements for the selected version.

### 2.2. Step B — Server Responds to `initialize`

If the Server agrees to the proposed version and supports tools, the response might look like:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-06-18",
    "capabilities": {
      "tools": {
        "listChanged": true
      }
    },
    "serverInfo": {
      "name": "order-mcp-server",
      "version": "2.3.0"
    }
  }
}
```

**Distinguish three version layers:**

- `protocolVersion: "2025-06-18"` is the milestone of the **MCP contract** being exchanged.
- `serverInfo.version: "2.3.0"` is the **Server application** version chosen by its developer.
- Spring AI and the MCP SDK have **their own library versions**, which determine the protocol set and features the running code actually supports.

You cannot use `serverInfo.version` to conclude that both sides are MCP-compatible. Likewise, do not compare library versions as if they were `protocolVersion` strings.

In the example above, the Server advertises the `tools` group and the ability to emit notifications when the tool list changes. That **does not yet mean** the Server also supports `resources` or `prompts`. The Host must check capabilities before using the corresponding operations.

### 2.3. Step C — Client Sends `notifications/initialized`

After confirming the `initialize` response is valid and the version is usable, the Client emits the notification:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/initialized"
}
```

This notification **has no `id`**, and therefore expects no response. It is the signal transitioning from initialization to normal operation.

Some SDKs may generate the notification with a `params` object appropriate to the implemented version. What matters for this lesson is the **ordering**, **method name**, and request–notification distinction.

### 2.4. Step D — Business Exchange

After initialization, the Client can discover tools according to the capabilities declared by the Server:

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/list",
  "params": {}
}
```

The Server can return a list of tools; the Host selects which tools are permitted to be exposed to the LLM, and only then can a tool-calling request from `ChatClient` be translated into `tools/call`. If the Server does not declare `tools`, do not assume `tools/list` will always work.

### 2.5. Sequence Diagram

```mermaid
sequenceDiagram
    participant H as Spring AI Host
    participant C as MCP Client
    participant S as MCP Server
    participant B as Business API
    H->>C: Create/configure Client
    C->>S: initialize (request, id=1)
    S-->>C: initialize response (version + capabilities)
    C->>C: Check version and capabilities
    alt Compatible
        C->>S: notifications/initialized (no id)
        C->>S: tools/list (request, id=2)
        S-->>C: Tool list
        H->>C: Invoke allowed tool
        C->>S: tools/call
        S->>B: Check permissions and execute
        B-->>S: Result
        S-->>C: Tool result
        C-->>H: Data to return to LLM
    else Incompatible
        C->>C: Mark initialization error
        Note over C,S: Do not call tools/list or tools/call
    end
```

## 3. Version Negotiation: The Server Cannot "Upgrade" the Client

The `protocolVersion` field in the request is a proposal from the Client. If the Server supports that version, it typically selects that exact version. When the Server does not support the proposed version, it can return a version that it does support according to the rules of the relevant protocol version.

The Client must verify the **version returned by the Server**. The fact that the Server picked some version does not prove the Client understands that version.

Example:

| Client Proposes | Server Returns | Client Actually Supports | Outcome |
| --- | --- | --- | --- |
| `2025-06-18` | `2025-06-18` | `2025-06-18` | Can proceed after confirming capabilities. |
| `2025-06-18` | `2025-03-26` | Both milestones | Can proceed **if** the SDK genuinely implements the milestone chosen by the Server. |
| `2025-06-18` | `2025-03-26` | Only `2025-06-18` | Must stop the initialization flow and treat as incompatible. |
| `2025-06-18` | Invalid or missing value | Any | Report handshake failure; do not open the tool flow. |

The milestones in the table only simulate compatibility scenarios; each MCP SDK release must be checked against the documentation and tests of the version in use.

**There is no built-in mechanism guaranteeing a common version will be found** if Client and Server do not support the same contract. The `initialize` request is not a complete list of every version the Client supports for the Server to pick freely; the Client side must determine whether the returned result belongs to the set it implements.

Example of a Server response choosing another version:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-03-26",
    "capabilities": {
      "tools": {}
    },
    "serverInfo": {
      "name": "legacy-order-server",
      "version": "1.8.0"
    }
  }
}
```

An application tested only with MCP `2025-06-18` must treat the above result as incompatible. Accepting a version string merely because it looks "older" does not prove the messages and transport will be compatible.

**Two questions must be kept separate:**

1. **Do both sides share the same protocol contract?** Check `protocolVersion` along with the behavior implemented by the SDK.
2. **Is the desired operation supported?** Check `capabilities` and the actual list of tools/resources/prompts after initialization.

Even when both sides match on `protocolVersion`, a Server that only advertises `tools` still does not automatically provide `resources` or `prompts` APIs.

## 4. State Machine of the MCP Client

Think of the lifecycle as a state machine rather than a single `connect()` call:

```mermaid
stateDiagram-v2
    [*] --> TransportReady: Open transport
    TransportReady --> InitializePending: Send initialize
    InitializePending --> Negotiated: Valid response + supported version
    InitializePending --> Failed: Error / timeout / unsupported version
    Negotiated --> Ready: Send notifications/initialized
    Negotiated --> Failed: Unable to complete initialization
    Ready --> Ready: tools/list, tools/call, resources, prompts...
    Ready --> Closed: Close session / Server shuts down
    Ready --> Failed: Session invalidated / critical error
    Failed --> TransportReady: Initialize new session when appropriate
    Closed --> [*]
```

The state names `TransportReady`, `InitializePending`, `Negotiated`, and `Ready` are **custom names for reasoning**, not mandatory enums from the MCP SDK.

From this follow key design invariants:

- Do not allow business logic to use tools/resources/prompts while the Client is awaiting the `initialize` response.
- Do not emit `notifications/initialized` before processing a successful `initialize` response.
- Do not treat a notification as a request expecting a reply keyed by `id`.
- Do not expose a tool list to `ChatClient` when initialization fails or the Server does not declare the relevant capability.
- When a session becomes invalid, mark the connection as not ready and run the transport-appropriate recovery procedure; do not blindly reuse the old `Ready` state.

The protocol may define exceptions for specific control messages during initialization (such as ping depending on version). Those exceptions do not make `tools/call` a valid operation before initialization completes.

## 5. How Is an MCP Session Different from a Network Connection?

The word "session" is often conflated across three distinct concepts:

| Concept | Scope | Example |
| --- | --- | --- |
| **Transport connection** | Message delivery channel. | An STDIO process; an HTTP request/response. |
| **MCP session** | Logical interaction context after initialization, potentially spanning multiple messages. | Server tracks a Client session that completed `initialize`. |
| **Application user session** | End-user identity, tenant, and permissions. | Signed-in user allowed to view a specific set of orders. |

These three concepts **do not substitute for one another**. An "initialized" MCP Client does not mean the assistant's user has permission to access every tool; application policies and source systems must still check authorization.

### 5.1. With STDIO

The Host typically launches the MCP Server as a child process and exchanges JSON-RPC over stdin/stdout. In stateful implementations, the protocol lifecycle is usually tied to that Server process.

- Launching the process successfully is not enough; the Client must complete the handshake.
- When the process stops, the corresponding session cannot continue over the old pipe.
- Starting a new Server process typically requires performing `initialize` and `notifications/initialized` again.
- Never write arbitrary logs to **stdout** when that channel is reserved for MCP messages; non-protocol logs can corrupt message parsing. Use a dedicated log stream, typically stderr.

### 5.2. With Streamable HTTP

Each HTTP request or response stream is **not necessarily** a new MCP session. In transport versions that support sessions, the Server **may** issue a session identifier, commonly via the `Mcp-Session-Id` header in the initialization response. The Client must retain and send back that identifier according to the rules of that transport version.

In versions that require a version header in HTTP, the Client must also send `MCP-Protocol-Version` with the negotiated protocol value on relevant requests. Do not assume header names or detailed requirements are identical across every transport version: cross-reference the specification/SDK for the exact version deployed.

A dropped HTTP connection does not necessarily expire the MCP session. Conversely, a response reporting that the session is no longer valid means the Client must not assume the Server remembers the old capability list or initialization state.

**Illustrative** example of an HTTP session with a session ID:

```text
POST /mcp HTTP/1.1
Content-Type: application/json
Accept: application/json, text/event-stream
... initialize payload ...

HTTP/1.1 200 OK
Mcp-Session-Id: <opaque-session-id>
... initialize response payload ...

POST /mcp HTTP/1.1
Mcp-Session-Id: <opaque-session-id>
MCP-Protocol-Version: 2025-06-18
... subsequent message payloads ...
```

This is a **header flow sketch**. It does not exhaustively describe content types, authentication, POST/GET rules, streams, or session termination for every Streamable HTTP version. Do not copy it into production requests without checking your current transport contract.

A Session ID is session data that can carry security value; do not leak it casually into prompts, public URLs, or logs. Above all, a session ID **is not** proof that the end user is authorized to perform a business operation.

### 5.3. Stateless Servers vs. Stateful Session Servers

Not all HTTP Servers maintain state the same way. Some Servers preserve sessions across multiple requests; stateless implementations or proxies operate within the bounds of the protocol and transport version. Therefore, ask:

1. Does the Server issue or require a session ID?
2. Within what scope is a single `initialize` valid?
3. When a session expires, which error tells the Client it must re-initialize?
4. After a network disconnect, is there a session-resumption mechanism or must a new session start?
5. Where are authenticated state and tenant identity carried?

Do not take the existence of a TCP connection or a successful HTTP request as evidence answering the questions above.

## 6. Spring AI's Responsibilities in This Lifecycle

In an application using Spring AI, responsibilities can be divided as follows:

```mermaid
flowchart TB
    U["User"] --> H["Spring Boot Host"]
    H --> CH["ChatClient / Tool Calling"]
    CH --> CP["Allowed tool callbacks"]
    CP --> MC["Spring AI MCP Client integration"]
    MC --> SDK["MCP SDK: initialize, initialized, capabilities, transport"]
    SDK <-->|"STDIO or HTTP"| SV["MCP Server"]
    SV --> P["Permission check + business logic"]
```

Applications typically use Spring AI's MCP Client starter/integration to manage connection creation and tool registration. **The protocol initialization step is normally handled by the SDK/integration**, rather than the developer manually sending two JSON-RPC messages every time `ChatClient` builds a prompt.

In practice, application code should care about four concerns:

1. **Connectivity:** Choose the right transport and endpoint/process, bound timeouts, and configure appropriate authentication.
2. **Compatibility:** Ensure Spring AI, the MCP SDK, and the Server have compatible protocol/transport versions; record the negotiated version in controlled technical logs.
3. **Readiness:** Only register tools from an initialized and capability-verified MCP Server into the tool callback configuration for `ChatClient`.
4. **Failure handling:** Define behavior when a Server disconnects, times out, or fails protocol compatibility: do not route calls to an unready connection and do not let the LLM fabricate business data.

### 6.1. Pseudocode for a Readiness Gate

This is **pseudocode** illustrating application policy; the API names are not a commitment to a specific Spring AI / MCP SDK release:

```java
McpConnection connection = connect(configuredTransport);

InitializeResult result = connection.initialize(
    supportedProtocolVersion,
    clientCapabilities,
    clientInfo
);

if (!supportedVersions.contains(result.protocolVersion())) {
    connection.close();
    throw new IncompatibleMcpVersionException(result.protocolVersion());
}

connection.sendInitializedNotification();

if (result.capabilities().supportsTools()) {
    ToolCallbacks callbacks = connection.discoverAllowedTools();
    chatClient.registerTools(callbacks);
}
```

The pseudocode illustrates the logical ordering. In modern SDKs, an `initialize()` method may **already include** sending the notification and setting up the ready state; in that case, **do not send a duplicate notification**. Inspect the concrete API and let the integration handle the handshake exactly once per Client lifecycle.

For example, if `ChatClient` is constructed at application startup while an MCP Server is not yet ready, the Host can:

- Omit that Server's callbacks from the model for now.
- Block calls to the Server and return a "service currently unavailable" message.
- Wait for the integration's recovery mechanism before re-registering valid callbacks.

The exact solution depends on the tool registration mode and bean lifecycle of the Spring AI version you are running.

## 7. Common Errors During `initialize` or `initialized`

| Scenario | Observable Symptom | Possible Cause | Recommended Behavior |
| --- | --- | --- | --- |
| No `initialize` response received | Timeout, no matching response `id`. | Server not running, wrong endpoint, mismatched transport, crashed process. | Enforce bounded timeout, close broken connection, and report technical cause. |
| Response returns unsupported version | `protocolVersion` differs from Client's supported set. | Version mismatch or misconfiguration. | Abort handshake; do not execute `tools/list`. |
| Malformed response structure | Missing required fields, JSON-RPC error, or wrong `id`. | Implementation bug or proxy interference. | Validate contract; do not mark `Ready`. |
| Forgot `notifications/initialized` | Server may not have transitioned to operational state. | Incorrect lifecycle management or incomplete SDK integration. | Check traces and SDK API; do not double-send if SDK handles it automatically. |
| Notification sent before response | Out-of-order messages. | Uncontrolled concurrent Client execution. | Enforce state machine ordering. |
| Calling `tools/list` before ready | Protocol error or unstable results. | Race condition while initializing tool callbacks. | Block business commands until handshake completes. |
| HTTP session no longer valid | HTTP reports session error or Server rejects session ID. | Session expired, Server restarted, missing/invalid session. | Establish a new session and re-initialize per transport rules. |
| Infinite re-initialization loop | Rising CPU/logs, app continuously reconnecting. | Unbounded retries or failure to distinguish permanent errors. | Use bounded backoff; version incompatibility usually should not be retried blindly. |

**Note on error handling:** a JSON-RPC error for a request, an HTTP transport error, and a business error from `tools/call` are different levels. Accurate classification determines whether to re-initialize the session, retry the request, or surface a business error.

## 8. Observing and Testing the Handshake

A good initialization test should verify **both message ordering and readiness conditions**, not merely check that a port is open.

### 8.1. Minimum Test Matrix

| Case | Setup | Expected Outcome |
| --- | --- | --- |
| **Happy path** | Client and Server both support the proposed version. | One `initialize` request, response matching `id`, `initialized` notification after response, and only then `tools/list`. |
| **Valid version fallback** | Server returns a different milestone that the Client implements. | Client proceeds with the chosen milestone, then emits `initialized`. |
| **Version mismatch** | Server returns a milestone the Client does not support. | Client does not send `initialized` or business calls; reports incompatibility. |
| **Invalid response** | Missing `protocolVersion` or response with mismatched `id`. | Handshake fails, no tools registered. |
| **Slow Server** | `initialize` response delayed past timeout. | Client does not hang indefinitely; closes or recovers per policy. |
| **Out-of-order message** | Client attempts `tools/call` before initialization. | Blocked on Client or rejected per Server contract; no business side effects occur. |
| **Lost HTTP session** | Previously issued session is treated as expired by Server. | Client stops using the old session and runs the transport-compliant new-session flow. |
| **Tools-only Server** | Server advertises `tools` but not `resources`/`prompts`. | Does not automatically invoke operations from absent capability groups. |

You can use a **mock MCP Server** returning controlled `initialize` payloads, errors, and latencies to test Client states. In Spring AI, integration tests should verify when tool callbacks become visible to `ChatClient` and how the system behaves when an MCP Server temporarily drops.

### 8.2. What to Log

Log milestones and correlation IDs for traceability:

```text
client=order-mcp
transport=streamable-http
event=initialize_sent
request_id=1
proposed_protocol_version=2025-06-18

client=order-mcp
event=initialize_accepted
negotiated_protocol_version=2025-06-18
server_capabilities=tools

client=order-mcp
event=initialized_sent
state=ready
```

This is illustrative logging, not standard log output automatically emitted by an SDK. You should also record processing duration, failure outcomes, appropriate endpoint names, and correlation IDs. **Never place access tokens, sensitive session IDs, order contents, or full prompts into logs.**

### 8.3. A Verbal Verification Check

Demonstrate that in a session with the order:

```text
initialize -> initialize response -> notifications/initialized -> tools/list
```

the software only exposes `get_order_status` to the model's tool list after learning that the Server advertises `tools` and completes initialization. If you change the response to:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "unsupported-by-client",
    "capabilities": {
      "tools": {}
    },
    "serverInfo": {
      "name": "order-mcp-server",
      "version": "2.3.0"
    }
  }
}
```

then the correct observation must be: the Client **rejects** it, does not send `notifications/initialized`, and does not call `tools/list` or `tools/call`. The value `unsupported-by-client` is error-testing data, not a real MCP version.

## 9. Hands-On Scenario for a Spring AI System

**Context:** A team has a `support-assistant` written in Spring Boot/Spring AI and two MCP Servers:

- `catalog-mcp` provides `tools` to check products.
- `policy-mcp` provides `resources` for return policies.

In development, both Servers connect. When deployed to staging, `catalog-mcp` returns an MCP version that the current MCP Client does not support; `policy-mcp` still initializes successfully.

**Practice Tasks:**

1. Draw the sequence diagram for `initialize`, response, `notifications/initialized`, and then `tools/list` or `resources/list` respectively.
2. Identify where `protocolVersion` is checked and where `capabilities` are checked; explain why both checks are necessary.
3. Design `ChatClient` behavior when `catalog-mcp` fails: do not use product tools from the broken session, while still allowing policy resources if the Host permits and the remaining connection is healthy.
4. Draft how to inform the user when they ask about inventory without an available lookup tool: state clearly that latest stock data cannot be verified, and do not fabricate inventory numbers.
5. Write a test table covering mismatch, timeout, successful initialization, and lost HTTP session.

**Completion Criteria:** You accurately describe the order of the three initialization messages; distinguish protocol/transport/application session; understand the condition to proceed after a Server returns a different version; and prevent unready or unauthorized tool callbacks from being used in conversation.

## 10. Self-Check Questions

**1. Why is `initialize` still needed after an HTTP connection is already open?**

Because HTTP only provides the transport channel. `initialize` lets both sides exchange protocol versions and capabilities before processing MCP operations.

**2. Should you wait for a JSON-RPC response to `notifications/initialized`?**

No. It is a notification, so it has no `id` and expects no response.

**3. Is it always an error if the Server returns a `protocolVersion` different from the request?**

Not necessarily. The Client may proceed only if it **actually supports** the returned version and related contract requirements; otherwise, it must abort initialization.

**4. Does a Server with `tools` in capabilities also automatically provide `prompts`?**

There is no guarantee. You must check each declared capability group and actual behavior.

**5. When Streamable HTTP uses multiple HTTP requests, must `initialize` be sent on every request?**

Not by default. The MCP session unit and how sessions are maintained depend on the transport version and implementation; follow the Server's session management rules.

**6. Does `initialized` prove the user has permission to call `create_refund`?**

No. A protocol-level handshake does not replace authentication, authorization, and business action confirmation.

---

**Key Takeaways:** In MCP versions with a session initialization lifecycle, `initialize` is the **protocol/capability negotiation request**, its response determines compatibility conditions, and `notifications/initialized` is the **notification transitioning to the ready state**. A Spring AI application must respect this ordering through the SDK/integration, control which capabilities enter `ChatClient`, and re-initialize at the right time when a session is truly no longer valid.

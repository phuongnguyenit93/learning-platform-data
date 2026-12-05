# Checking Optional Features Before Calling or Registering Handlers

In **Spring AI MCP** (Spring AI integrating the **Model Context Protocol**), an application can communicate with multiple MCP Servers or MCP Clients running different versions, configurations, and policies. Not every peer supports every capability of the protocol. Therefore, **before calling an optional method or registering a handler for that method, you must verify the actual capabilities of the active session and determine which side is responsible for providing the feature**.

This lesson belongs to the **Protocol Contract and Version Compatibility** chapter. Its content connects MCP Server, MCP Client, and ChatClient architecture with how to read **capabilities**, verify tools/resources/prompts, choose fallback strategies, and test scenarios where a peer lacks a feature. This skill is also essential when switching transports, upgrading Spring AI / the MCP SDK, or enforcing access-control policies on AI operations.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **protocol version**, **declared capability**, **concrete listed objects**, **granted permissions**, and **APIs provided by the SDK**.
2. Read capability metadata from both sides during **initialize**, especially **tools**, **resources**, **prompts**, **logging**, **completions**, **roots**, **sampling**, and **elicitation**.
3. Verify capabilities on the right side before sending an MCP request or using a subfeature such as **resources/subscribe**.
4. Register handlers consistently with the capabilities the application actively advertises; never advertise a feature that cannot yet be handled.
5. Attach MCP tools to Spring AI ChatClient without assuming every server exposes the same toolset.
6. Design fallbacks and test missing-capability, version-change, disconnection, permission-revocation, and tool-list-mutation scenarios.

## 2. Practical Scenario: One Host, Multiple MCP Servers

An operations assistant application has a **ChatClient** connected to two MCP Servers:

- **Server A – Warehouse MCP**: supports **tools** for checking inventory; supports **resources** but **does not** allow subscribing to resource update notifications.
- **Server B – Docs MCP**: supports **resources** and **resources/subscribe** to receive notifications when documents change; provides **no** business tools.

A user asks: "How many units of SKU-18 are in stock and when was the inbound receiving process document updated?"

The application must decide:

1. Can **tools/list** be sent to Warehouse MCP?
2. Does the **get_stock** tool exist in the current list?
3. Can **resources/subscribe** be sent to Warehouse MCP to watch documents?
4. Can document update subscriptions be registered on Docs MCP?
5. If the user lacks permission to read SKU-18 or the document, do capabilities allow bypassing authentication?

The core answer: **capabilities must be checked per session and per feature**. Warehouse MCP having **tools** only satisfies the precondition to inspect the tool list; only when **get_stock** is found and access permissions allow it may the application invoke that tool. Docs MCP having **resources.subscribe** provides the basis for sending a subscribe call. A server having **resources** does not guarantee it supports **resources/subscribe**.

## 3. Five Layers to Distinguish Before Enabling a Feature

| Check Layer | Question to Answer | Why Checking Only This Layer Is Insufficient |
|---|---|---|
| **Protocol version** | Have both sides chosen an MCP version understood by client and server? | A protocol version defining a feature does not mean a specific session enabled it. |
| **Negotiated/advertised capabilities** | Did the receiver declare the relevant capability during **initialize**? | A group capability like **tools** does not prove a concrete tool exists. |
| **Object list and metadata** | Are the tool, resource URI, or prompt listed or reachable through a valid mechanism? | An object existing does not prove the current user has permission to execute the operation. |
| **Policy and runtime state** | Do access permissions, server config, resource limits, and the current connection permit it? | A previously valid action may lose permissions or suffer a dropped session. |
| **Support in SDK/application** | Do the Spring AI version, MCP Java SDK, transport, and local handlers implement that method? | Even if the protocol supports it, if the SDK or app lacks implementation, it still cannot be called safely. |

**Never check only the version number** and conclude "the server definitely supports sampling" or "the client definitely receives notifications". Decisions must rest on **capabilities actually advertised by the peer**, combined with subfeature preconditions, current state, and security policies.

Also distinguish two senses of the word **support**:

- **Contract support**: one side advertises and has an appropriate handler for the method/notification.
- **Permitted to use**: the specific action and identity have passed authentication, authorization, and business constraints.

A capability is a signal of **technical ability**, not a pass to bypass authorization.

## 4. Where Do Capabilities Appear in the MCP Lifecycle?

### 4.1. The initialize Handshake and Session Confirmation

On a new connection, the MCP Client sends **initialize**, containing its proposed protocol version, client info, and capabilities provided **by the client side**. The MCP Server responds with the selected protocol version, server info, and capabilities provided **by the server side**. Only after completing the initialization sequence (including the **notifications/initialized** notification per protocol) may normal operations proceed.

Diagram:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as MCP Client / Host
    participant S as MCP Server
    C->>S: initialize {protocolVersion, clientInfo, clientCapabilities}
    S-->>C: {protocolVersion, serverInfo, serverCapabilities}
    Note over C,S: Check version and supported capabilities
    C->>S: notifications/initialized
    C->>C: Build session capability snapshot
    alt Has serverCapabilities.tools
        C->>S: tools/list
        S-->>C: Tools list
    else No tools
        C->>C: Hide tool calling for this server
    end
~~~

Abbreviated **initialize** message example (the value **2025-06-18** is an **illustrative version**, not a claim of being the latest release):

~~~json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-06-18",
    "clientInfo": {
      "name": "spring-ai-operations-host",
      "version": "1.0.0"
    },
    "capabilities": {
      "roots": { "listChanged": true },
      "sampling": {}
    }
  }
}
~~~

Example response from the MCP Server:

~~~json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-06-18",
    "serverInfo": {
      "name": "warehouse-mcp",
      "version": "1.0.0"
    },
    "capabilities": {
      "tools": { "listChanged": true },
      "resources": { "listChanged": true },
      "logging": {}
    }
  }
}
~~~

From this **illustrative** response, you can deduce:

- The server advertises **tools**, so the client may use **tools/list** and, after identifying a specific tool, send **tools/call**.
- **tools.listChanged: true** indicates the server can emit notifications when the tool list changes.
- The server advertises **resources** but **does not** advertise **resources.subscribe: true**, so the client must not assume **resources/subscribe** can be used.
- The server advertises **logging**, so it may provide related features such as accepting log-level requests if supported by the SDK/version and policies.
- The server **does not** advertise **prompts** or **completions**; the client must treat those capabilities as unavailable in this session.

**Do not flip capability directions:** **sampling** appears in **client.capabilities** in the example because it is a capability the client provides so the server can request model generation through the host. Conversely, **tools** is in **server.capabilities** because the MCP Server exposes tools for the host to use.

### 4.2. Protocol Version and Capabilities Are Two Separate Conditions

A client may understand **resources.subscribe** thanks to a newer SDK, while the remote server has not enabled or implemented that operation. Conversely, a server may advertise a new capability while the host application runs an SDK version lacking the corresponding API.

Therefore, the acceptance rule for executing an operation should evaluate:

~~~text
CAN_USE_FEATURE =
    protocolVersionIsSupported
    AND localImplementationSupportsFeature
    AND remoteCapabilityAllowsFeature
    AND resourceOrToolIsAvailableIfApplicable
    AND policyAuthorizesRequest
    AND sessionIsReady
~~~

This expression is a mental model; actual implementation depends on the specific MCP method. For features that do not require listed objects, **resourceOrToolIsAvailableIfApplicable** does not need a catalog check. For some resource mechanisms, URIs may be constructed via URI templates or other valid sources; **absence from a single list page** is insufficient to conclude a URI is invalid.

When a server returns a version unsupported by the client, the client must **stop using the session as if compatible**, handle errors/negotiation per protocol and SDK, or connect with a supported compatible configuration. Never force new feature calls merely because the server replied to initialize.

## 5. Who Advertises What, and Which Side Must Be Checked?

| Feature / Method | Side Advertising Capability | Side Typically Initiating Call | Minimum Check Before Use |
|---|---|---|---|
| **tools/list**, **tools/call** | **Server: tools** | Client → Server | Server has **tools**; when calling, specific tool name is valid and authorized. |
| **notifications/tools/list_changed** | **Server: tools.listChanged** | Server → Client | Server declared **listChanged**; client implements list refresh handling. |
| **resources/list**, **resources/read** | **Server: resources** | Client → Server | Server has **resources**; valid URI, user is authorized to read. |
| **resources/subscribe**, **resources/unsubscribe** | **Server: resources.subscribe** | Client → Server | Server has **resources** and **subscribe: true**; URI is subscribable. |
| **notifications/resources/list_changed** | **Server: resources.listChanged** | Server → Client | Server declared ability to emit resource list changes; client handles notifications. |
| **notifications/resources/updated** | Tied to resource subscription support | Server → Client | Client subscribed successfully; map URI/session accurately and update cache appropriately. |
| **prompts/list**, **prompts/get** | **Server: prompts** | Client → Server | Server has **prompts**; prompt name/arguments are valid. |
| **notifications/prompts/list_changed** | **Server: prompts.listChanged** | Server → Client | Server advertises and client handles prompt refresh. |
| **completion/complete** | **Server: completions** | Client → Server | Server has **completions**, request matches valid completion type. |
| **logging/setLevel** | **Server: logging** | Client → Server | Server has **logging**, valid log level and policy. |
| **roots/list** | **Client: roots** | Server → Client | Client declared **roots**; expose only permitted scopes. |
| **sampling/createMessage** | **Client: sampling** | Server → Client | Client declared **sampling**; host enforces approval policy and content limits. |
| **elicitation/create** (if version supports) | **Client: elicitation** | Server → Client | Client declared **elicitation**; host provides appropriate user interaction/handler. |

This table describes common groups across MCP versions that support those features. A specific SDK or protocol version may add, alter, or omit certain features. **Never send a method based solely on this table**: verify the version, your SDK's documentation, and actual session capabilities.

Sub-properties such as **listChanged** and **subscribe** are **separate** commitments. Having **resources** does not imply having **subscribe**; having **tools** does not imply having **listChanged**. When a sub-property is absent, the application must treat that optional commitment as **not advertised**.

## 6. Verification Flow Before Sending an MCP Call

A reliable operation passes through these steps:

1. **Select the connection session** to the target MCP Server; verify the session initialized successfully and is active.
2. **Read the receiver's capabilities** from session state; never use Server A's capabilities to decide calls to Server B.
3. **Check subfeatures**: if subscribing, also check **resources.subscribe**; if relying on list-change notices, check **listChanged**.
4. **Look up the concrete object** if the operation requires a tool name, prompt name, or URI; handle paginated lists and dynamic changes per SDK.
5. **Enforce policies** before calling: identity, tenant, role, parameters, rate limits, timeouts, and confirmation for side-effecting operations.
6. **Send the request** and receive a classified result or error; if the session drops or the server reports unsupported, discard stale assumptions and update state.

### Example: Pre-flight Checks Before tools/call

~~~mermaid
flowchart TD
    A["Want to call get_stock"] --> B{"Is MCP session ready?"}
    B -- No --> X["Report unavailable / reconnect per policy"]
    B -- Yes --> C{"Does Server advertise tools?"}
    C -- No --> Y["Hide tool-call path; choose another option"]
    C -- Yes --> D["Fetch or refresh tool list"]
    D --> E{"Has get_stock and matching schema?"}
    E -- No --> Y
    E -- Yes --> F{"Is user allowed to query this SKU?"}
    F -- No --> Z["Deny access"]
    F -- Yes --> G["tools/call with validated arguments"]
    G --> H{"Valid result?"}
    H -- Yes --> I["Pass controlled data to ChatClient"]
    H -- No --> J["Classify error; safe fallback"]
~~~

Even if a server advertises **tools**, it may still lack **get_stock** at check time. Moreover, because tool lists can mutate, **discovery results do not guarantee the subsequent call will succeed**. This is a classic state-change window between check time and use time (time-of-check/time-of-use). Always catch and handle errors on the actual call.

### Example: Reading Resources and Watching Updates

~~~text
if server.capabilities.resources is absent:
    disable_resource_feature()
else:
    content = resources/read(uri)  # still must check permissions and URI
    if server.capabilities.resources.subscribe is true:
        resources/subscribe(uri)
        register_local_update_handling_for_this_subscription()
    else:
        show_static_content()
        # May refresh with resources/read when needed if policy permits
~~~

**resources/subscribe** is a client-initiated operation sent to the server. A **notifications/resources/updated handler** on the client side is only useful if the application genuinely runs a subscription flow and the transport/SDK can receive notifications. Never register a handler and assume the server automatically enables subscriptions.

## 7. Checking Before Registering Handlers: Two Different Directions

In MCP, a **handler** is code that receives requests or notifications for a method. Two situations are often confused:

- **Application implementing an MCP Server**: registers handlers for methods the server actively provides, such as tools, resources, prompts, or completions; must advertise the corresponding server capabilities.
- **Application implementing an MCP Client/Host**: registers handlers for methods the client actively provides so the server can call back, such as roots, sampling, or elicitation; must advertise the corresponding client capabilities.

### 7.1. When Acting as a Server: Register Handlers First, Then Advertise Truthfully

Suppose a team plans to support **resources/subscribe**, yet the backend does not yet emit resource update events. If the server still advertises **resources.subscribe: true**, peers will send **resources/subscribe** and receive errors. The right sequence is:

1. Confirm whether the backend can emit change events and whether the transport/SDK can handle the notification stream.
2. Register **resources/subscribe** and **resources/unsubscribe** handlers, managing subscription lifecycles and update notifications **if** the capability truly exists.
3. Only when all preconditions hold, advertise **resources.subscribe: true** in the capabilities returned on initialize.
4. If unsupported, you can still advertise **resources** to allow reading resources while **omitting** **subscribe**.

This **Java pseudocode** expresses the principle; **FeatureFlags**, **Handlers**, and **ServerAdvertisement** are abstractions invented for the example, **not Spring AI / MCP Java SDK API names**:

~~~java
boolean canReadResources = resourceStore.supportsRead();
boolean canSubscribe =
    canReadResources
    && resourceStore.supportsChangeEvents()
    && localSdk.supportsResourceSubscriptions();

if (canReadResources) {
    handlers.register("resources/read", resourceReadHandler);
    advertisement.resourcesEnabled(true);
}

if (canSubscribe) {
    handlers.register("resources/subscribe", subscriptionHandler);
    handlers.register("resources/unsubscribe", unsubscribeHandler);
    advertisement.resourceSubscribeEnabled(true);
}

// Finalize handlers and capabilities before the initialize session
// is returned to the peer; actual config depends on the SDK.
~~~

The same holds for **listChanged**: only advertise **tools.listChanged: true** when the server has a mechanism to emit **notifications/tools/list_changed** promptly when the tool list changes. If the tool list is static, there is no need to enable this capability.

### 7.2. When Acting as a Client: Register Handlers for Reverse Capabilities

Suppose an MCP Server wants to use **sampling/createMessage** to ask the host to invoke a model inside a workflow. This request travels **server → client**, not along the usual **tools/call** flow.

The client should advertise **sampling** only when it truly has:

- A handler for **sampling/createMessage**.
- A mechanism to approve or deny the server's model usage per host policy.
- Caps on cost, tokens, data sent to the model, and evaluation of untrusted content.
- Logging/auditing for sampling requests.

Pseudocode:

~~~java
boolean samplingReady =
    hostPolicy.allowSampling()
    && modelGateway.isAvailable()
    && localSdk.supportsSamplingHandler();

if (samplingReady) {
    clientHandlers.register("sampling/createMessage", approvedSamplingHandler);
    clientAdvertisement.samplingEnabled(true);
}

// Do not advertise sampling without the corresponding handler and controls.
// The remote MCP Server must inspect clientCapabilities before calling back.
~~~

If the client does not advertise **sampling**, the MCP Server must not blindly send **sampling/createMessage**. Instead, the server workflow needs an alternate path or must return a feature-unavailable error per the application contract.

Similarly, a server may request **roots/list** only when the client advertises **roots**; each root must be scoped by the host to actually accessible data areas. For **elicitation**, check the client capability and design user-conscious interactions, especially when requesting sensitive data.

### 7.3. Check Local First, Remote Second

Two operations have different checking times:

| Timing | Objective | Example |
|---|---|---|
| **Before initialize / session creation** | Verify **local** handlers are ready and **advertise only capabilities you genuinely provide**. | Server registers resource subscription handlers before advertising **resources.subscribe**. |
| **After initialize, before remote call** | Verify the **peer** declared the capability, the target object exists, and policy permits. | Client checks **server.resources.subscribe** before **resources/subscribe**. |
| **During request processing** | Re-verify permissions/state and catch errors since capabilities or resources may change. | Server re-checks document read permission before returning content. |
| **After reconnect / session change** | Discard caches tied to the old session and update handlers/subscriptions accordingly. | Client re-reads **serverCapabilities** and tool lists. |

Do not decide local handler registration merely by looking at an arbitrary peer's capabilities. Local handlers reflect **what your own side can serve**, whereas peer capabilities answer **what the other side can serve**.

## 8. Connection to Spring AI MCP and ChatClient

In the Spring AI ecosystem:

- **MCP Server** can expose tools wrapped from Java methods or **ToolCallbackProvider**; resource/prompt handlers depend on starter and SDK version.
- **MCP Client** uses an appropriate transport to connect to the server, discover capabilities, and construct **ToolCallback** instances from server tools when integrated with Spring AI.
- **ChatClient** supplies the tool callback list to the model so the model can request appropriate tools; the application orchestrates and executes them.

Typical path:

~~~mermaid
flowchart LR
    A["User"] --> B["Spring AI ChatClient"]
    B <--> L["LLM"]
    B --> C["MCP ToolCallbackProvider"]
    C --> D["MCP Client"]
    D <-->|"initialize / tools/list / tools/call"| E["MCP Server"]
    E --> F["Business Service"]
    D -.-> G["Capability snapshot"]
    G -.-> C
~~~

**Practical control point:** The host only supplies ChatClient with tools discovered from the right server and permitted in the current context. Even if the model emits a tool request, the callback must still handle errors if the server disconnects, the tool is removed, or permissions change.

### 8.1. Pseudocode for a Host-Side Capability Filter

The snippet below depicts **application design** and does not promise compilation against a specific library version. Names like **McpConnectionView**, **DiscoveredTool**, and **AuthorizedToolCallbackAdapter** are illustrative types clarifying the conditions. When implementing, map them to the MCP Java SDK and Spring AI APIs used by your project.

~~~java
List<ToolCallback> callbacksForUser(
    McpConnectionView session,
    UserIdentity user
) {
    if (!session.isInitialized() || !session.isConnected()) {
        return List.of();
    }
    if (!session.serverCapabilities().supportsTools()) {
        return List.of();
    }

    List<DiscoveredTool> remoteTools = session.listToolsAllPages();
    return remoteTools.stream()
        .filter(tool -> policy.mayExposeTool(user, tool.name()))
        .map(tool -> new AuthorizedToolCallbackAdapter(
            tool,
            arguments -> {
                policy.checkArguments(user, tool.name(), arguments);
                return session.callTool(tool.name(), arguments);
            }
        ))
        .map(adapter -> (ToolCallback) adapter)
        .toList();
}
~~~

Key considerations:

1. **Check capabilities before discovery**: if the server does not advertise **tools**, do not call **tools/list** just to "try and see".
2. **Read all data when paginated**: never treat page 1 as the entire list.
3. **Filter by user/task**: never stuff every administrative tool into every user's prompt.
4. **Re-check at execution time**: if the user held permission at discovery time but lost it later, the callback must deny.
5. **Never trust model-generated arguments**: obtain userId, tenantId, role, or sensitive-action approvals from trusted auth sources.

In real code, Spring AI typically provides an integration mechanism for MCP client tool callbacks; you can use that provider and **wrap/filter callbacks per policy**, rather than rewriting the entire MCP client or altering protocol serialization.

### 8.2. Tool Discovery Is Not Capability Negotiation

Even when the server advertises:

~~~json
{
  "capabilities": {
    "tools": { "listChanged": true }
  }
}
~~~

there is still no guarantee that **get_stock** exists. You must inspect the **tools/list** result. Example mock list:

~~~json
{
  "tools": [
    {
      "name": "get_stock",
      "description": "Look up inventory by SKU",
      "inputSchema": {
        "type": "object",
        "properties": {
          "sku": { "type": "string" }
        },
        "required": ["sku"]
      }
    }
  ]
}
~~~

The host's tool filter permits **get_stock** only when user policy is satisfied. If the server sends **notifications/tools/list_changed**, the host invalidates its tool cache, re-fetches the list, and updates callbacks used for subsequent chat turns per the application's lifecycle mechanism.

Do not hold onto a stale **ToolCallback** indefinitely assuming the tool name remains valid. Also never assume a callback provider automatically refreshes on every notification: verify actual support and refresh behavior in the starter/SDK you use.

## 9. Fallback Behavior When Features Are Missing

Fallbacks must preserve business intent and minimize operational risk. Suitable strategies include:

| Desired Feature | Actual Capability | Suggested Fallback |
|---|---|---|
| Near-real-time resource changes | Has **resources**, lacks **subscribe** | Read via **resources/read** on user demand, or bounded refresh if app permits. |
| Automatic tool list updates | Has **tools**, lacks **tools.listChanged** | Re-discover on reconnect or reliable config-change signals; do not wait for unpromised notifications. |
| Fetch prompt template from server | Lacks **prompts** | Use internally managed prompts, or report that the feature is unavailable. |
| Automatic completion suggestions | Lacks **completions** | Omit autocomplete, or use a local input helper. |
| Server requests sampling from host | Client lacks **sampling** | Server skips model-suggestion step, takes an alternate flow, or returns an explanatory error; do not force callbacks. |
| Server needs host roots | Client lacks **roots** | Use only resources the server can access independently; do not guess paths or read host directories. |
| Calling tool from ChatClient | Server has **tools**, lacks desired tool | Hide capability or give a transparent answer about limitations; never fabricate data. |

Fallback does not mean automatically switching to a different data source with similar data. Switching from Server A to Server B requires re-applying authorization, data security, and source accuracy checks.

### Refusing Instead of Guessing

Some situations call for stopping immediately: **tools executing payments/cancellations**, **sampling requests carrying cost or data risk**, **accessing roots containing internal files**, **peers on incompatible versions**, or **undetermined permissions**. Probing "to see if it works" can trigger side effects or leak data.

Even for read-only operations, the client should still respect capabilities; attempting unadvertised methods increases confusing failures and makes behavior depend on unguaranteed exceptions.

## 10. Dynamic Capabilities, Caching, and Session Changes

### 10.1. Scope Capability Snapshots to the Session

**Capabilities returned during initialize belong to the context of the initialized connection/session.** Never copy that snapshot into a global config across all servers or users. When a connection drops and reconnects, read fresh capabilities rather than reusing old state indefinitely.

Example change:

~~~text
Session #1 to Warehouse MCP:
    server.tools = true
    server.tools.listChanged = true
    tools/list = [get_stock, reserve_stock]

Server upgrades/updates policy, client reconnects.

Session #2:
    server.tools = true
    server.tools.listChanged = false
    tools/list = [get_stock]

Host must:
    - Update capability snapshot.
    - Not wait for tools/list_changed if not advertised.
    - Exclude reserve_stock from tool callbacks of the new session.
    - Handle in-flight old requests properly if the user has pending work.
~~~

If the tool list changes during operation, **tools.listChanged** indicates the server can announce list mutations. Upon receiving the notification, the client **re-queries the source of truth** rather than deducing which tools were added/removed from the notification itself. For **resources.listChanged** and **prompts.listChanged**, the same list-refresh principle applies.

### 10.2. Do Not Confuse Capabilities with Permission Changes

A server may advertise **tools** to an entire organization while allowing only the accounting group to call certain tools. A server can also vary tool lists by identity or configuration. When a user logs out, switches tenants, or loses permissions, the host must refresh or re-filter the active toolset even if the server's technical **capabilities** did not change.

The **listChanged** notification does not replace authorization enforcement. The server must still verify permissions right before reading/writing business data.

### 10.3. Managing Notification Subscriptions Across Lifecycle

When an application wants **resources/subscribe**:

1. Ensure the session is ready and has **resources.subscribe**.
2. Send subscribe for the URI; mark the subscription active only after the server confirms.
3. Map incoming notifications to the associated URI, session, and permissions.
4. When updates are no longer needed, **unsubscribe** per protocol.
5. On reconnect, do not assume subscriptions from the previous session remain alive; re-establish them when appropriate and permitted.

When running multiple instances, ensure each instance manages its sessions/subscriptions consistently with the transport mechanism and connection architecture. Never reuse the wrong session ID or turn connection-scoped callbacks into unanchored global state.

## 11. Version and Transport Compatibility Issues

**Capability negotiation** is part of the protocol contract, yet real-world availability also depends on libraries and transports.

| Point of Change | Impact on Feature Gating | How to Control |
|---|---|---|
| Upgrading **MCP Java SDK** | May add new APIs/handlers/capabilities or change registration style. | Read release notes and APIs for the exact version; test handshake and optional features. |
| Upgrading **Spring AI starter** | How MCP Clients, ToolCallbackProvider, or tool/resource/prompt registration are built may change. | Verify wiring, tool discovery, and ChatClient integration. |
| Switching **stdio** to **Streamable HTTP** | Changes how connections open/persist, auth, sessions, and notification delivery. | Test initialize, reconnect, notification routing, and timeouts on the new transport. |
| Connecting to a **legacy server** | May lack newer capabilities/subfeatures. | Use only actually advertised features, with safe fallbacks or refusals. |
| Using a **server with custom extensions** | Extensions are not necessarily compatible with standard clients. | Negotiate via **experimental** mechanisms where appropriate, check extension namespaces, isolate vendor-specific logic. |

**stdio** is commonly used when the host manages a local MCP Server process; **Streamable HTTP** suits networked server deployments. For historical HTTP/SSE mechanisms, check the protocol type and APIs on both sides. Switching transports **must never be assumed** to turn tools/resources/prompts or subfeatures from off to on.

Do not write:

~~~java
// Conceptual error: "server uses HTTP so it must support subscription"
if (transport.equals("HTTP")) {
    callResourceSubscribe(uri);
}
~~~

The right mindset is:

~~~text
if session.isReady
   AND serverCapabilities.resources.subscribe == true
   AND localSdk.canSendSubscriptionRequest
   AND resourcePolicy.allowsSubscribe(user, uri):
       resources/subscribe(uri)
else:
       useSafeFallbackOrReportUnavailable()
~~~

This is a conditional model; actual checks must use the classes of your active SDK.

## 12. Distinguishing Capability Errors, Protocol Errors, and Business Errors

Skipping pre-call feature checks makes resulting failures harder to classify. Separating errors by layer keeps handling accurate:

| Symptom | Possible Cause | Resolution |
|---|---|---|
| **tools/list** unavailable | Server did not advertise **tools**, session not ready, or client version mismatch. | Stop calling; check initialize/capabilities and compatibility. |
| **get_stock** not found | Tool unlisted, name mismatch, permissions hid the tool, or stale list. | Refresh list if valid; never invent a substitute name. |
| Server returns method-not-found error | Client called unsupported method or handler misconfigured. | Compare capabilities, handler registration path, SDK version, and method name. |
| Subscription failed | Missing **resources.subscribe**, invalid URI, missing permission, or lost session. | Fall back to on-demand reads if permitted; classify error. |
| Notification received but cache not updated | Client lacks handler, wrong session/URI, or list refresh skipped. | Check notification handler and invalidation logic. |
| **Permission denied** error | Identity lacks permission for the tool or resource. | Deny; capability **true** is not an authorization grant. |
| Model generates schema-invalid tool args | Model reasoned poorly or description/schema is unclear. | Validate arguments, return safe error, refine tool description if needed. |
| After reconnect, feature "disappears" | Capabilities or lists changed from the prior session. | Clear old snapshot and re-discover for the new session. |

At the MCP layer, **protocol/JSON-RPC errors** (such as invalid method) differ from **tool results reporting business errors** (such as a lookup tool reporting order not found). When designing logging, separate both groups, attach trace IDs, and strictly avoid leaking sensitive error content into ChatClient's natural-language responses.

Do not retry an operation merely because the error message contains "unsupported" or "method not found". If a capability is missing, retrying the same call simply repeats the error. If a server unexpectedly fails to implement a handler it advertised, that signals a configuration or implementation inconsistency that must be reported and fixed.

## 13. Testing Capability Contracts and Handler Registration

Test both the **positive path** (feature supported) and **negative path** (feature unsupported). Below is a scenario matrix for an MCP Server/Client integrated with a Spring AI ChatClient application:

| ID | Simulated Condition | Expected Correct Behavior |
|---|---|---|
| **C01** | Server advertises **tools** and lists **get_stock**. | Host may create a callback for **get_stock** if user has permission; **tools/call** runs cleanly. |
| **C02** | Server does not advertise **tools**. | Host does not send **tools/list/tools/call** and supplies no tools from this server to the model. |
| **C03** | Server has **tools** but lacks **get_stock**. | Host hides/omits that tool and does not call guessed names. |
| **C04** | Server has **resources** but lacks **subscribe**. | **resources/read** still works if permitted; client does not send **resources/subscribe**. |
| **C05** | Server advertises **resources.subscribe: true** and valid URI. | Subscribe succeeds; notifications map to exact URI/session; unsubscribes when done. |
| **C06** | Server has **tools.listChanged: true** and tool list mutates. | Client receives notification, refreshes list, and updates callbacks afterward. |
| **C07** | Server lacks **tools.listChanged**. | Client does not depend on notifications; has a valid refresh plan when needed. |
| **C08** | Client does not advertise **sampling**. | Server does not send **sampling/createMessage**; takes controlled alternate path. |
| **C09** | Client advertises **sampling** yet model is unavailable at runtime. | Handler declines/returns controlled error; does not hang indefinitely or leak data. |
| **C10** | User lacks permission despite server having the tool. | Call blocked at policy/server/service; no data leaked. |
| **C11** | Reconnect to server with altered capabilities. | Host discards old snapshot and adapts tool/resource behavior to the new session. |
| **C12** | Server advertises capability yet forgot to register handler. | Contract test detects method-unsupported error and flags server contract violation. |
| **C13** | Mixed SDK versions with differing API support. | Only compatible methods are enabled; nonexistent APIs are not invoked. |
| **C14** | Config switched from stdio to HTTP with notifications. | Notifications route cleanly per session, timeouts/reconnects handled without transport assumptions. |

### Organizing Tests Across Three Levels

**Unit tests**: test capability-decision functions against mock snapshots covering all present/absent combinations of **tools**, **resources.subscribe**, **sampling**, and **listChanged**. Verify local handler registration and capability advertisement consistency.

**Integration tests**: run test MCP Client/Server pairs over the configured transport, execute the initialize handshake, send real requests, and verify whether handlers are invoked or skipped. Maintain both a baseline-capability server and a subfeature-enabled server.

**End-to-end tests**: prompt Spring AI ChatClient to trigger tool use, then verify tools are filtered properly by identity, results are received, and errors are handled safely. Feature-decision tests should not depend solely on model non-determinism; at lower layers, send MCP requests directly or use a deterministic fake model response.

### Example Decision Table for Testing

~~~text
Session ready? | Server tools? | Tool exists? | Authorized? | Expected
---------------+---------------+--------------+-------------+----------------
No             | Any           | Any          | Any         | No tools/call
Yes            | No            | Any          | Any         | No tools/list
Yes            | Yes           | No           | Any         | No tools/call
Yes            | Yes           | Yes          | No          | Access denied
Yes            | Yes           | Yes          | Yes         | tools/call allowed
~~~

This table describes **pre-call decisions**. It does not guarantee **tools/call** will succeed: the server may disconnect, mutate data, or deny based on runtime state at execution time.

## 14. Hands-On Exercise

Build a Spring AI host named **Operations Assistant** using two MCP Servers:

- **inventory-mcp** returns capability **tools** and exposes **get_stock**.
- **manual-mcp** returns capability **resources** but **lacks** **resources.subscribe**.

Requirements:

1. Diagram the flow from both sessions initializing through to ChatClient receiving the appropriate tool list.
2. Write **canCallGetStock(session, user, sku)** based on connection state, capabilities, tool list, and permissions.
3. Write **canSubscribeManualUpdates(session, user, uri)**; return **true** only if the server advertises subscribe and the user is authorized.
4. Implement a fallback when the server lacks **resources.subscribe**: read documents only on demand without waiting for notifications.
5. Simulate a server restart where **get_stock** is removed; demonstrate the host does not supply the stale tool to new chat turns.
6. Extend to **sampling/createMessage**: explain why the host needs a protected handler and must advertise the client capability before the server can send this request.

### Solution Design Hints

~~~java
// Java pseudocode; type names are abstractions to illustrate logic.
boolean canCallGetStock(SessionView s, User user, String sku) {
    return s.isReady()
        && s.serverCapabilities().supportsTools()
        && s.availableToolNames().contains("get_stock")
        && policy.mayReadStock(user, sku);
}

boolean canSubscribeManualUpdates(
    SessionView s,
    User user,
    String uri
) {
    return s.isReady()
        && s.serverCapabilities().supportsResources()
        && s.serverCapabilities().supportsResourceSubscribe()
        && policy.mayReadResource(user, uri);
}
~~~

For **get_stock**, access permissions must continue to be enforced inside the MCP Server / business service, even after the host filters tools. For **resources/subscribe**, returning **true** at the decision step only permits the client **to send the request**; an active subscription exists only after server confirmation and remains bound to the session lifecycle.

Evaluate your design with three questions: **Did the peer promise support? Can my application handle it? Is the user authorized?** If any of the three answers is **no**, do not execute that optional feature.

## 15. Principles to Remember

1. **MCP version is only the compatibility baseline**; capabilities declared in **initialize** reveal which features a peer enables in that session.
2. **Check the right side and right direction**: client checks **serverCapabilities** before calling tools/resources/prompts; server checks **clientCapabilities** before requesting sampling, roots, or elicitation.
3. **Group capability does not imply subfeatures**: **resources** does not automatically enable **resources.subscribe**; **tools** does not automatically enable **tools.listChanged**.
4. **Advertised capabilities must match real handlers**: register local handlers and configure policies before advertising features; handle runtime failures even when advertised.
5. **Verify existence and authorization** for each specific tool, prompt, and resource; capabilities never replace authorization, JSON Schema, or business checks.
6. **Refresh with session lifecycle**: reconnects, server swaps, user changes, or list-change notifications can invalidate stale snapshots and callbacks.
7. **Transparent fallbacks**: when a feature is missing, fall back to simpler reads or report unavailability; never probe side-effecting operations and never let the model guess data.

When an application enforces all of these checks, **Spring AI MCP** can integrate MCP Servers/Clients across multiple versions, connect tools and resources via ChatClient, and minimize errors caused by false assumptions about optional features. This lays the groundwork for adding new handlers, choosing appropriate transports, and maintaining systems as the MCP contract continues to evolve.

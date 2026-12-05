# Comparing server/discover and Per-Request Capabilities in Newer Specifications

## Context and Objectives

The Model Context Protocol (MCP) allows an AI application to communicate with servers that provide **tools**, **resources**, and **prompts** under a shared contract. When integrating with Spring AI, a critical question arises as soon as a server or client upgrades its version: **the application discovers what the server has, but is the current user's specific call allowed to use that feature?**

This lesson focuses on comparing the concept of **server/discover** with **per-request capabilities**, grounded in the MCP lifecycle and how Spring AI integrates MCP Server, MCP Client, and ChatClient. After this lesson, you will be able to:

1. Distinguish endpoint/server discovery, protocol negotiation, capability declarations, and tool listing.
2. Accurately read initialization and catalog messages while identifying parts that must be checked against the specification version.
3. Design capabilities/authorization based on *per-request context* without confusing them with session-level advertised capabilities.
4. Integrate Spring AI MCP Server and Client, choose a transport, and handle tool-list changes and compatibility errors.
5. Verify that a visible tool does not automatically imply permission to execute that tool.

> **Version contract note:** The term **server/discover** may refer to finding servers in a registry, a platform discovery mechanism, or a method/extension proposed in a specification version. Never infer from the name alone that every MCP Server supports a JSON-RPC method named **server/discover**. The baseline contract examples below use **initialize**, **tools/list**, **resources/list**, **prompts/list**, and **tools/call**. If your system defines **server/discover** or a custom **per-request capabilities** structure, verify the exact version and schema both sides actually agreed on before using it. This document does not treat an unverified request structure as an MCP standard.

## 1. Four Layers Commonly Mistaken for One

Suppose a sales assistant application needs to find the order-management server and then call a tool to check an order's status. There are at least four separate questions:

| Layer | Question to Answer | Where Information Lives | Scope |
| --- | --- | --- | --- |
| **Server discovery** | Which servers can be connected to? At which URL or process? | Application config, service registry, server catalog, or discovery extension | Before connecting or when config changes |
| **MCP session negotiation** | Do client and server speak the same version and support which feature groups? | **initialize** and response containing **protocolVersion**, **capabilities** | Connection/initialization session |
| **Object discovery** | Which concrete tools, resources, and prompts are currently exposed? | **tools/list**, **resources/list**, **prompts/list**; may be paginated | Time of catalog query; may change |
| **Per-request evaluation** | Is user A allowed to invoke tool X with parameters Y on data Z? | Authentication, authorization, business policy, and invocation context | **Every invocation**, even within the same session |

A server can declare support for **tools** during **initialize** yet return an empty catalog for a specific role. Even when the catalog includes **approveRefund**, the server still needs to check permissions when handling **tools/call**. This is the core difference between *declared capability* and *permitted execution*.

### 1.1. Where server/discover Fits

When encountering the name **server/discover**, ask three questions first:

- Is it an **MCP method defined in the specification/version in use**, or an organization-specific server discovery API?
- Does it return **server addresses and metadata**, a **set of capabilities**, or a **list of tools/resources/prompts**? These three data types have different lifecycles and meanings.
- Is it governed by **a specific authenticated request** or does it only expose public information? If results vary by user, caching must be partitioned by permission context.

For instance, a system may have a **catalog service** returning MCP endpoints appropriate for a tenant; the client then initializes an MCP session with the chosen endpoint. The catalog service using a path or action named "server/discover" **does not replace** the **initialize** flow and official listing methods of the target MCP server.

### 1.2. Flow Diagram

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as Spring AI Application
    participant R as Registry / Discovery
    participant S as MCP Server
    participant P as Policy and Business Logic

    U->>A: Request order status lookup
    A->>R: Find allowed endpoint (if registry exists)
    R-->>A: Endpoint + metadata
    A->>S: initialize (version, client capabilities)
    S-->>A: protocolVersion + server capabilities
    A->>S: notifications/initialized
    A->>S: tools/list
    S-->>A: Available tools list at listing time
    A->>S: tools/call (tool name, arguments)
    S->>P: Authenticate and authorize request + target data
    P-->>S: Allow or deny
    S-->>A: Result or controlled error
    A-->>U: Answer / appropriate permission prompt
~~~

Discovery can be skipped if the client is configured directly with an endpoint. Calling **initialize** also does not repeat before *every* tool call; however, business authorization checks must run for *every* call affecting resources.

## 2. Reading the MCP Contract at the Session Level

### 2.1. Initialization and Version Negotiation

A client starts with a JSON-RPC **initialize** request. The following example illustrates a *specific version*; the actual version number must be within the set supported by the client/server you deploy:

~~~json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-11-25",
    "capabilities": {
      "roots": { "listChanged": true },
      "sampling": {}
    },
    "clientInfo": {
      "name": "sales-assistant",
      "version": "1.0.0"
    }
  }
}
~~~

The server returns its selected version along with the feature groups the server actually supports:

~~~json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-11-25",
    "capabilities": {
      "tools": { "listChanged": true },
      "resources": { "subscribe": true, "listChanged": true },
      "prompts": { "listChanged": true }
    },
    "serverInfo": {
      "name": "orders-mcp",
      "version": "1.0.0"
    }
  }
}
~~~

The client completes the initialization step with a notification:

~~~json
{
  "jsonrpc": "2.0",
  "method": "notifications/initialized"
}
~~~

A few important observations:

- **protocolVersion** is the *protocol contract* version, not **serverInfo.version** (the server application's release version).
- Client and server **capabilities** are **directional**: for example, the client may support **roots/sampling**, while the server supports **tools/resources/prompts**. Never swap the two sides.
- **tools: {}** in the initialization response indicates support for the tools feature group; it does not describe individual tool names, user permissions, or input structures.
- **listChanged: true** indicates the sender supports emitting catalog-change notifications for that group; the client needs to handle the notification and reload the list rather than treating stale data as valid forever.
- If the returned version is not supported by the client, the client must stop or negotiate per the corresponding specification mechanism, rather than firing calls from a newer version hoping the server understands.

**Compatibility rule:** Simultaneously verify **protocolVersion**, **capability groups**, and **SDK/transport support**. Having the same property name in two specification versions does not guarantee identical syntax or semantics.

### 2.2. Discovering Tools, Resources, and Prompts

After initialization, the client queries the catalogs supported by the server. For example:

~~~json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/list",
  "params": {}
}
~~~

~~~json
{
  "jsonrpc": "2.0",
  "id": 2,
  "result": {
    "tools": [
      {
        "name": "get_order_status",
        "description": "View order status with authorized access",
        "inputSchema": {
          "type": "object",
          "properties": {
            "orderId": {
              "type": "string",
              "description": "Order ID"
            }
          },
          "required": ["orderId"]
        }
      }
    ]
  }
}
~~~

Other common corresponding methods are **resources/list**, **resources/read**, **resources/templates/list**, **prompts/list**, **prompts/get**, and **tools/call**, depending on declared capability groups. Catalogs may support **cursor/nextCursor**; the client must paginate when the server indicates more data exists. A listing result must not be treated as proof of future usage permission.

In real applications, the tool list can change due to new deployments, feature flags, or user permissions. Upon receiving **notifications/tools/list_changed**, the client should refresh **tools/list** and reconcile tool definitions before constructing subsequent calls. Refreshing the catalog does not remove the server's responsibility to check permissions.

## 3. Comparing server/discover with Per-Request Capabilities

### 3.1. Contract Comparison Table

| Criterion | Server discovery / server/discover | Capabilities declared in initialize | Capabilities and permissions applied per request |
| --- | --- | --- | --- |
| Subject | Server/endpoint/connection metadata; may be an extension | Behavior groups supported by both sides | Functions and data valid for a given principal and invocation |
| Timing | Before connecting; can be re-called when registry changes | MCP session initialization | Every business call or sensitive listing request |
| Typical output | Endpoint, transport, server identity, metadata | **protocolVersion**, **capabilities**, **serverInfo** | Allow/deny, data filtering, extra approval conditions |
| Guarantee | Finds a candidate server | Server states it supports a method group | Server actually verifies the operation and target data object |
| Cacheable? | Yes, by TTL and discovery permissions | For the session lifetime | Very carefully; must account for actor, tenant, scope, resource, expiry, and permission changes |
| Common mistake | Treating a registry method name as a standard MCP method | Reading **tools** as every user can call every tool | Filtering only the UI/catalog while skipping checks in **tools/call** |

**Example:** The system discovers server **finance-mcp**. The server returns **tools** in **initialize**. User Alice calls **tools/list** and sees **get_invoice**. This only means the application found the right server, the server supports tools, and Alice was permitted to see the tool at that moment. To read invoice **INV-2001**, the server must still verify that Alice has permission for *that specific invoice*.

### 3.2. Per-Request Capabilities Are Not Identical to the initialize Capabilities Object

Keep two layers distinct:

**Protocol contract layer:** Properties in **initialize.capabilities** and the **initialize** response are defined by the negotiated MCP version. They answer "what kind of behaviors does this side know how to perform?".

**Per-request decision layer:** The application inspects context on each access: identity, scope, tenant, role, resource, parameters, policy, and business state. This layer answers "what is this specific request permitted to do?".

A newer specification or extension may provide a way to **declare/filter capabilities per request**. Only use such fields on the wire when the corresponding version actually defines them and both sides' SDKs support them. In all cases, the presence of permission metadata in a request **cannot replace** server-side authorization checks, because neither the client nor the AI model is a trusted authority on access rights.

The application-side decision model can be expressed as follows (this is an illustrative internal structure, **not a standard MCP schema**):

~~~text
RequestContext
  actorId      = alice
  tenantId     = shop-7
  scopes       = [orders:read]
  tool         = get_order_status
  arguments    = { orderId: ORD-1009 }
  resource     = order ORD-1009, tenant shop-7

Policy:
  authenticated(actor)
  AND hasScope(actor, orders:read)
  AND sameTenant(actor, resource)
  AND permittedByBusinessRules(actor, resource)

Result: ALLOW or DENY
~~~

If Alice logs out, her scope is revoked, or the order moves to another tenant between listing and invocation, the new decision must take effect **immediately on the current request**.

### 3.3. Testing the Correctness of a server/discover Method

For an implementation advertising a **server/discover** method, do not guess the schema. Proceed in order:

1. Identify the specification document, version, standard/experimental status, and server support scope.
2. Check whether the method belongs to the **MCP protocol**, an **extension**, or a **custom registry API**; choose the right call channel.
3. Verify field names, data types, authentication method, errors, and caching rules against the **published** contract.
4. Test against servers that **do** and **do not** support the method. A JSON-RPC **-32601 Method not found** response for an unsupported method is the signal to take the designed compatibility path; do not improvise an alternative payload.
5. After finding the endpoint, still run **initialize** and the target server's listing steps. Do not treat registry metadata as authorization to call a tool.

If the system only implements baseline MCP without **server/discover** defined for that version, use application-layer endpoint config or a registry alongside existing MCP tool discovery. This preserves clear boundaries and avoids depending on a method name lacking a compatible contract.

## 4. From tools/list to tools/call: Where Permissions Are Enforced

The client calls a tool via JSON-RPC using the listed tool name and parameters:

~~~json
{
  "jsonrpc": "2.0",
  "id": 3,
  "method": "tools/call",
  "params": {
    "name": "get_order_status",
    "arguments": {
      "orderId": "ORD-1009"
    }
  }
}
~~~

A successful result might look like:

~~~json
{
  "jsonrpc": "2.0",
  "id": 3,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Order ORD-1009 is in transit."
      }
    ],
    "isError": false
  }
}
~~~

When processing **tools/call**, the server must:

1. **Authenticate the request source** according to the active transport and authorization mechanism; avoid using a single shared system token that misrepresents multiple users.
2. **Authorize tool execution**, and then **authorize the target resource** from the request parameters themselves; check tenant/scope/business constraints.
3. **Validate input** against the schema, enforce length/count bounds, validate real data, and prevent calls to out-of-scope systems.
4. **Execute, enforce timeouts, and write audit logs** with correlation IDs and minimal sensitive data.
5. **Return controlled errors** on denial without leaking data about resources the user is not allowed to access.

Hiding a tool in **tools/list** reduces confusion for the model and user, but **is not sufficient protection**: a client can craft a **tools/call** directly with a guessed tool name. The server must reject unauthorized requests itself.

### Example with Two Users on the Same Server

| Scenario | User with scope **orders:read** | Admin with scopes **orders:read** and **refund:approve** |
| --- | --- | --- |
| Sees **tools** capability in initialize | Yes | Yes |
| Lists **get_order_status** | Yes | Yes |
| Lists **approve_refund** | May be hidden | May be visible |
| Calls **get_order_status** on same-tenant order | Allowed if data permissions match | Allowed if data permissions match |
| Calls **approve_refund** with guessed name | **Rejected on server** | Additionally checks refund status, value threshold, approval workflow |
| Permission revoked after tools/list | New request rejected | New request rejected if conditions no longer met |

Do not merge discovery data from multiple users into a cache keyed solely by server URL. On long-lived HTTP sessions, always validate principal/tenant boundaries per request; do not rely on permissions from when the session was created.

## 5. Hands-On with Spring AI

### 5.1. Sample Architecture

The **orders-mcp** application exposes a tool to read order status. The assistant application uses Spring AI MCP Client to fetch the tool and supply it to **ChatClient**. Authorization lives inside the server's business service.

~~~mermaid
flowchart LR
    User["User"] --> Chat["ChatClient Application"]
    Chat --> Client["Spring AI MCP Client"]
    Client --> Transport["STDIO or Streamable HTTP"]
    Transport --> Server["Spring AI MCP Server"]
    Server --> Tool["get_order_status"]
    Tool --> Policy["Per-request authorization"]
    Policy --> DB[("Orders DB")]
~~~

Depending on the Spring AI release, starters, property names, and interfaces in the example may change. Pin versions with a Spring AI BOM compatible with Spring Boot and check the documentation for the exact release you run. The code below illustrates the integration structure; the business services are components you must build yourself.

### 5.2. Creating the MCP Server

For an HTTP-capable Spring Boot application, use the appropriate MCP Server starter for Spring WebMVC:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-server-webmvc</artifactId>
</dependency>
~~~

A common way to declare tools in Spring AI is **@Tool** and **MethodToolCallbackProvider**:

~~~java
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.stereotype.Component;

@Component
class OrderTools {

    private final OrderPolicy policy;
    private final OrderRepository orders;
    private final RequestActorProvider actors;

    OrderTools(OrderPolicy policy,
               OrderRepository orders,
               RequestActorProvider actors) {
        this.policy = policy;
        this.orders = orders;
        this.actors = actors;
    }

    @Tool(description = "Look up status of an order permitted to view")
    public String getOrderStatus(
            @ToolParam(description = "Order ID") String orderId) {

        RequestActor actor = actors.currentRequired();
        policy.requireCanReadOrder(actor, orderId);
        return orders.findStatusForActor(orderId, actor);
    }
}

@Configuration
class McpToolConfiguration {

    @Bean
    ToolCallbackProvider orderToolCallbacks(OrderTools orderTools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(orderTools)
                .build();
    }
}
~~~

**OrderPolicy**, **OrderRepository**, **RequestActorProvider**, and **RequestActor** are illustrative abstractions, not built-in Spring AI classes. You must implement them against your actual security/business system. In particular, **RequestActorProvider** must obtain the true principal of *the request currently being handled* via a trusted authentication/authorization mechanism, never from a model-generated parameter. Under asynchronous execution, propagate the security context safely across execution boundaries.

An illustrative configuration for HTTP transport:

~~~yaml
spring:
  ai:
    mcp:
      server:
        name: orders-mcp
        version: 1.0.0
        type: SYNC
        protocol: STREAMABLE
~~~

Verify the actual config keys and endpoints for your starter version. In production, pair this with HTTP authentication/authorization, TLS, request limits, and appropriate logging.

### 5.3. MCP Client Integrated with ChatClient

On the assistant side, use the MCP Client starter for the matching Spring AI version:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-client</artifactId>
</dependency>
~~~

The client can connect to one or more configured MCP Servers; for Streamable HTTP, a common form is:

~~~yaml
spring:
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            orders:
              url: https://orders.example.com
~~~

Add security configuration, MCP paths, and session options according to the exact starter/transport chosen by your system. The URL above is illustrative only.

Spring AI can supply tool callbacks obtained from the MCP Client to **ChatClient**. Wiring concept:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ChatConfiguration {

    @Bean
    ChatClient ordersChatClient(
            ChatClient.Builder builder,
            ToolCallbackProvider mcpToolCallbacks) {
        return builder
                .defaultToolCallbacks(mcpToolCallbacks)
                .build();
    }
}
~~~

If the application has multiple **ToolCallbackProvider** beans, explicitly select the one backed by MCP instead of injecting ambiguously. When multiple servers exist, define which servers are exposed per user context and how callbacks refresh when the catalog changes.

**ChatClient is not an authorization mechanism.** Prompts can guide the model on when to pick tools, yet the model may still propose calls outside policy. The server or a trusted execution layer must make the final decision.

### 5.4. Choosing the Right Transport for the Context

| Transport | Suitable When | What to Check |
| --- | --- | --- |
| **STDIO** | Launching the MCP Server as a local child process | Process lifecycle management, OS user permissions, stdin/stdout streams; never print arbitrary logs to protocol stdout |
| **Streamable HTTP** | MCP Server runs remotely, accessed by multiple apps/clients | TLS, token authentication, headers/sessions, timeouts, scalability, and how principals are propagated |
| **Legacy HTTP+SSE** | Compatibility with older clients/servers is required | Actual support in your SDK version; migration plan to newer transport |

Do not equate transport with capability. A group of tools can be exposed over multiple transports, while identity and session management differ. Also never use a single system-wide bearer token for all users if permissions must be checked per request.

## 6. Compatibility Mechanisms When the Specification Changes

### 6.1. Feature Detection Rules

Every MCP upgrade should be split into three decisions:

1. **Protocol version:** read the negotiated **protocolVersion**, confirming client and server agree on syntax and lifecycle.
2. **Advertised capabilities:** only call valid method groups matching actual capabilities and those methods' preconditions.
3. **Current request permissions:** before executing a tool or reading a resource, re-verify the principal and policies; never reuse decisions from another session.

If a newer implementation adds **server/discover** or new capability metadata, build a **versioned adapter**:

~~~text
if discoveryContractSupportedByBothSides:
    discoverWithDeclaredSchema()
else:
    discoverFromConfiguredRegistryOrEndpoints()

initializeWithNegotiatedProtocol()
catalog = listSupportedObjects()

for each requested tool invocation:
    authorizeCurrentRequest()
    validateArguments()
    executeOrDeny()
~~~

This is an explanatory algorithm, not MCP library source code. Never attach an arbitrary **capabilities** field onto **tools/call** expecting the server to understand it; use extensions only if the active specification's wire contract defines them.

### 6.2. Changes to Manage When Upgrading Versions

- **Method names and schemas:** new methods, new required fields, changed field semantics, result payloads, and pagination.
- **Lifecycle and transport:** where initialization happens, session details, connection teardown, HTTP endpoints, and resumption support.
- **Dynamic tool lists:** support for **list_changed** notifications, catalog caching, and when the client refreshes.
- **Security policies:** how identity is passed from client to server, tenant boundaries, OAuth token scopes, auditing, and rate/access limits.
- **Spring AI dependencies:** BOM version, underlying MCP Java SDK, starters, and callback APIs can change independently of business tool logic.

Do not assume a version with a newer date is automatically backward compatible with older versions. If both sides lack a confirmed common protocol, failing fast at connection time is better than sending calls with mismatched semantics.

## 7. Failure Scenarios and Testing Methodology

| Scenario | Signal or Observation | Recommended Handling |
| --- | --- | --- |
| Client and server cannot agree on version | Returned version unsupported or initialization fails | Stop session/negotiate per spec; clearly report both sides' versions |
| Client calls **server/discover** but server lacks that method | JSON-RPC **-32601 Method not found** | Fall back to configured discovery path; mark extension unsupported |
| Server does not advertise **tools** group | Missing appropriate capability group | Do not assume **tools/list** or **tools/call** are available |
| Tool was just deleted or schema changed | Received **list_changed**, stale catalog, or invocation error | Reload catalog, reconcile schema; retry only safe operations |
| Client passes invalid argument | Does not match **inputSchema**; may receive **-32602 Invalid params** at RPC layer depending on validation point | Fix input; distinguish protocol errors from tool execution errors |
| User unauthenticated over HTTP | HTTP **401** when auth is enforced | Require login/valid token; never substitute a system token for the user |
| User has token but lacks permission | HTTP **403** or controlled error result, depending on enforcement layer | Deny execution; do not leak resource data |
| Tool encounters business error | Tool result has **isError: true** when errors are modeled at tool level | Do not treat as success; surface an appropriate error |
| Two users share a catalog cache | User A sees/can invoke tools meant for B | Partition cache by principal/tenant/policy or avoid caching sensitive parts |
| Token revoked after listing | Stale **tools/list** still shows tool | Current **tools/call** must be blocked; refresh catalog when appropriate |
| Server discovery points to untrusted URL | Fake server or endpoint outside allowlist | Verify endpoint/registry source; block SSRF and never leak tokens |
| Timeout or disconnect mid-execution | Unclear whether business action completed | Use request IDs/idempotency where appropriate; do not auto-retry side-effecting operations |

Distinguish **JSON-RPC errors**, **HTTP/transport errors**, and **tool business errors** for proper handling and metrics. For example, **-32601** means a *method* does not exist; it does not necessarily mean a *tool name* is missing inside a valid method. Similarly, a tool returning **isError: true** differs from an HTTP connection being rejected upfront.

### 7.1. Minimum Integration Test Suite

Prepare two accounts: **reader** with only **orders:read** and **approver** with **refund:approve** as well. Order data belongs to two different tenants. Then verify:

1. **Handshake:** client and server agree on **protocolVersion**; verify exact **capabilities** groups in response.
2. **Discovery:** client finds the right endpoint; if **server/discover** is unsupported, fallback does not break MCP initialization.
3. **Catalog:** **tools/list** returns valid schemas and does not leak sensitive tools if the system filters catalogs.
4. **Valid request:** reader reads an order in their own tenant and receives the expected result.
5. **Privilege escalation:** reader calls **approve_refund** directly via raw **tools/call**, even when hidden from the catalog; server must deny.
6. **Cross-tenant access:** reader alters **orderId** to point to another tenant; server must deny even though tool and scope are valid.
7. **Permission change:** revoke scope after **tools/list**, then attempt **tools/call** in the same session; result must be denied.
8. **Catalog change:** server emits **notifications/tools/list_changed** if supported; client refreshes list and stops using stale schemas.
9. **Wrong version/field:** test a client lacking a new method, malformed body, or missing parameter to verify errors are diagnosable.
10. **Disruption and retry:** simulate timeout on a side-effecting operation; ensure it does not execute twice merely due to client retries.

Example of the two highest-value service-layer tests (pseudocode, test-framework agnostic):

~~~text
given actor = reader(tenant=A, scopes=[orders:read])
when  call("get_order_status", orderId belonging to tenant=B)
then  result = DENIED
and   repository does not return order data for tenant=B

given actor = reader(tenant=A, scopes=[orders:read])
when  call("approve_refund", orderId belonging to tenant=A)
then  result = DENIED
and   no refund record is created
~~~

Running this suite over the actual chosen MCP transport catches principal propagation, caching, or lifecycle bugs that isolated unit tests of a single business class can miss.

## 8. Extended Practice Exercise

**Problem:** A customer care assistant has two MCP Servers: **orders-mcp** providing **get_order_status**, and **refunds-mcp** providing **approve_refund**. The Spring AI application must choose the right endpoints, let the model discover tools, and enforce authorization on every request.

Implement in sequence:

1. Use endpoint configuration or a small registry to locate both servers. If experimenting with a **server/discover** extension, document its contract and support conditions clearly; test the unsupported case.
2. Initialize an MCP Client to each server. Record the agreed **protocolVersion** and **capabilities** groups.
3. Fetch tool lists and supply appropriate callbacks to **ChatClient**. Partition catalogs by permission context if needed.
4. On the server, require **orders:read** and check tenant when reading orders; require **refund:approve** and business preconditions when approving refunds.
5. Run the entire test matrix from Section 7.1, especially directly calling a hidden tool and revoking a scope mid-session.
6. Simulate a server upgrade, catalog change, or extension contract change; observe where the client must refresh or halt due to incompatibility.

**Completion criteria:** Two users can use the same MCP system yet only receive data and execute actions authorized at **request time**; adding or removing capabilities does not cause the client to call the wrong method; when facing an incompatible version or **server/discover**, the application surfaces a clear error and follows a pre-designed fallback path.

## 9. Contract Design Takeaways

- **Server discovery** answers "where to connect"; **initialize.capabilities** answers "what both sides know how to do"; **tools/list** answers "which tools are currently exposed"; **per-request authorization** answers "is the current call allowed".
- **server/discover** should only be treated as an MCP method when the exact specification/extension and deployed version define it; a generic discovery name is not enough to confirm the wire contract.
- **Having a capability does not mean having permission**. Permissions must be checked on the server when handling each concrete call and resource.
- Spring AI helps wire MCP tools into **ChatClient**, but authentication, authorization, transport, version negotiation, and error-handling policies remain the system's responsibility.
- When changing versions, verify the actual contract, notifications, and failure cases rather than relying solely on method names or library versions.

**Implementation references:** Official MCP specification at https://modelcontextprotocol.io/specification (especially lifecycle, tools, resources, authorization, and version changelogs); Spring AI MCP documentation at https://docs.spring.io/spring-ai/reference/api/mcp.html. Verify configuration snippets and APIs against the exact dependency version pinned in your project.

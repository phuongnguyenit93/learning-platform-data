# Declaring Tools with @McpTool and Parameters with @McpToolParam

## Context and Objectives

In the **SPRING_AI_MCP** module, an **MCP Server** provides capabilities for MCP Clients and AI applications to discover and invoke according to the **Model Context Protocol**. After choosing the business boundary of a tool, the key implementation step is turning a Java method into a **tool with a clear name, description, and input contract**, then registering it with the MCP Server so it appears in `tools/list` and can be invoked via `tools/call`.

The chapter **Server-Side Tool Implementation and Registration** focuses on two purpose-built annotations:

- **`@McpTool`** declares a method as an MCP tool, describing its capability and the exposed tool name.
- **`@McpToolParam`** describes a parameter that the client must send in `arguments`, helping generate or clarify the input JSON Schema.

By the end of this lesson, you will be able to explain how annotations turn into a wire contract, write testable Java tools, register them properly with Spring AI/MCP Java SDK, inspect tools using Inspector, and handle input/authorization errors in practice.

> **Version and API Name Note:** `@McpTool`/`@McpToolParam` is the declaration style based on **MCP Java SDK annotation support** in versions that provide this feature. They are **different from** `@Tool`/`@ToolParam` in the Spring AI Tool Calling system. Imports, annotation scanners/registrars, result types, special parameter support, and Spring Boot auto-configuration wiring can differ across versions. The examples in this lesson illustrate method-level contracts; before building, select **a compatible Spring AI + MCP Java SDK version set** and replace imports/registrars according to the actual API of that set. **Adding annotations alone does not guarantee that the Spring AI starter automatically registers the tool.**

## 1. From a Java Method to an MCP Tool

An MCP Client does not invoke `OrderService.getStatus()` directly via Java reflection. The client only sees an **MCP contract** published by the server: `name`, `description`, `inputSchema`, possibly accompanied by other metadata depending on the version. When the client requests `tools/call`, the server routes the tool name and arguments to the corresponding handler.

~~~mermaid
sequenceDiagram
    participant Dev as Developer
    participant Scan as Annotation scanner / registrar
    participant Server as MCP Server
    participant Client as MCP Client / Inspector
    participant Tool as Business Service

    Dev->>Scan: Declare @McpTool + @McpToolParam
    Scan->>Server: Register tool definition + invoker
    Client->>Server: initialize
    Server-->>Client: serverInfo + capabilities
    Client->>Server: tools/list
    Server-->>Client: name + description + inputSchema
    Client->>Server: tools/call(name, arguments)
    Server->>Tool: Validate input/permissions then execute
    Tool-->>Server: Result or error
    Server-->>Client: MCP tool result
~~~

The process consists of **three independent stages**:

1. **Declaration:** Annotations place metadata alongside Java methods and parameters.
2. **Registration:** An annotation scanner or explicit registrar converts the method into a tool definition/handler attached to an MCP Server.
3. **Execution:** The MCP Server reads `tools/call`, binds `arguments`, validates, checks permissions, and then executes the method.

An application can have annotated methods that do not appear in `tools/list` if the scanner does not run, the bean is not discovered, or the registrar is not connected to the server. Conversely, declaring the `tools` capability in the handshake does not automatically register any method.

### 1.1. Distinguishing Related Annotations

| Concept | Role | What to Verify |
| --- | --- | --- |
| `@McpTool` | Marks an MCP method and provides name/description metadata | Annotation belongs to the exact MCP Java SDK version |
| `@McpToolParam` | Describes tool input on method parameters | How name/type/required/default are translated by the scanner |
| `@Tool` | Annotation belonging to Spring AI Tool Calling | How it is processed by Spring AI `ToolCallbackProvider` |
| `@ToolParam` | Describes a Spring AI tool parameter | Not interchangeable with `@McpToolParam` by default |
| `ToolCallbackProvider` | Common way to feed Spring AI tools into tool calling | Whether the MCP starter has a corresponding bridge |
| MCP annotation scanner/registrar | Registers `@McpTool` methods with the MCP Server | Included in the chosen SDK/starter, how to enable/declare it |

**Do not assume** that placing both `@Tool` and `@McpTool` on the same method will publish the tool "twice properly." Two separate registration paths can lead to duplicate names, duplicate handlers, or differing schema outputs. Choose one mechanism per tool group and inspect the catalog after startup.

## 2. Choosing the Right Method Scope Before Annotating

A good tool performs **one easily describable business capability**, rather than directly exposing a series of repository methods. For example, an order system has internal methods:

~~~text
OrderRepository.findById(orderId)
ShipmentGateway.getDeliveryState(orderId)
OrderPolicy.canView(actor, order)
OrderAudit.logRead(actor, orderId)
~~~

Instead of exposing four tools that force the model to call them in order, we expose **`get_order_status`**. The server retains responsibility for calling the repository, shipping gateway, and permission checks. The tool contract does not force the MCP Client to know internal architecture.

| Criterion | What a Method Should Do | What a Method Should Not Do |
| --- | --- | --- |
| Purpose | One clear business action | `execute(action, payload)` for dozens of operations |
| Input | A few meaningful, strongly typed parameters | Arbitrary `Map<String, Object>` object |
| Permissions | One policy checkable on the server | Both reading orders and approving refunds in one tool |
| Output | Return data scoped strictly to what is needed | Return raw JPA entities and sensitive attributes |
| Errors | Well-defined, describable error categories | Expose stack traces or internal state |

This helps `@McpTool` have a concise description and `@McpToolParam` have parameters that the model rarely misuses.

## 3. Declaring a Pure Calculation @McpTool

To verify the annotation pipeline before adding security or a database, let us start with the `calculate_boxes` tool: calculating the number of boxes needed to hold a number of items given each box's capacity.

The following Java example focuses on annotations and business code. **The `McpTool`/`McpToolParam` imports must come from the MCP SDK package of your actual version**; the Spring classes in the example only handle bean management.

~~~java
import org.springframework.stereotype.Component;

// Add imports for McpTool and McpToolParam according to your MCP Java SDK version.
@Component
public class PackingMcpTools {

    @McpTool(
        name = "calculate_boxes",
        description = "Calculate the minimum number of boxes to pack items; does not modify data")
    public String calculateBoxes(
            @McpToolParam(description = "Number of items to pack")
            int itemCount,
            @McpToolParam(description = "Maximum number of items per box")
            int itemsPerBox) {

        if (itemCount < 1 || itemCount > 10_000) {
            throw new IllegalArgumentException(
                "itemCount must be in range 1..10000");
        }
        if (itemsPerBox < 1 || itemsPerBox > 10_000) {
            throw new IllegalArgumentException(
                "itemsPerBox must be in range 1..10000");
        }

        int boxCount = (itemCount + itemsPerBox - 1) / itemsPerBox;
        return "Need " + boxCount + " boxes.";
    }
}
~~~

With `itemCount=23` and `itemsPerBox=10`, the expected output is **`Need 3 boxes.`** The calculation `(itemCount + itemsPerBox - 1) / itemsPerBox` rounds up for two positive integers; here the upper bound ensures the addition does not overflow `int`.

In some versions `@McpToolParam` has a `required` attribute or equivalent attributes to explicitly mark mandatory parameters. **Do not guess default values**: check the Java annotation definition of your SDK version and the actual `inputSchema` from `tools/list`. For this example, both parameters must be treated by the server as required, regardless of how metadata is generated.

### 3.1. Meaning of Each Component

**`@McpTool`** is metadata for the registration layer to create the tool name `calculate_boxes` and description. **`@McpToolParam`** is argument metadata: the caller supplies two numbers, not a snippet of Java code or a service name.

**`@Component`** only places the class into the Spring context. It **does not replace** the scanner/registrar step that creates the MCP tool specification. A Spring bean does not become an MCP tool merely by existing in the ApplicationContext.

### 3.2. Expose Only Well-Scoped Methods

If the class also contains internal methods like `validateLimits()` or `roundUp()`, leave them as regular Java methods. Do not put `@McpTool` on those helpers. A tool appearing in the catalog is a capability that clients can attempt to call directly.

## 4. @McpToolParam and the Input JSON Schema

An MCP Client discovers the schema via `tools/list`. For `calculate_boxes`, the **target contract** is:

~~~json
{
  "name": "calculate_boxes",
  "description": "Calculate the minimum number of boxes to pack items; does not modify data",
  "inputSchema": {
    "type": "object",
    "properties": {
      "itemCount": {
        "type": "integer",
        "description": "Number of items to pack",
        "minimum": 1,
        "maximum": 10000
      },
      "itemsPerBox": {
        "type": "integer",
        "description": "Maximum number of items per box",
        "minimum": 1,
        "maximum": 10000
      }
    },
    "required": ["itemCount", "itemsPerBox"],
    "additionalProperties": false
  }
}
~~~

**This is the desired schema, not a claim that every version's scanner generates all these fields automatically.** An implementation may only generate `type`/`description`/`required`. Constraints such as `minimum`, `maximum`, and `additionalProperties` must be checked in the actual response; if the adapter cannot express them yet, use the custom schema mechanism supported by that version and still validate values on the server.

### 4.1. Java Types and JSON Types

| Java parameter | Common JSON type | Notes |
| --- | --- | --- |
| `String` | `string` | Add `pattern`, `minLength`, `maxLength` when needed |
| `int`, `Integer`, `long` | `integer` | Set valid ranges; primitives do not replace missing-field checks |
| `boolean`, `Boolean` | `boolean` | Distinguish absent vs `false` if business logic requires it |
| `double`, `BigDecimal` | `number` or string representation per contract | Currency should use exact formatting, avoiding arbitrary rounding |
| `enum` | `string` with `enum` if supported by scanner | Check unknown values and extensibility |
| `List<T>` | `array` | Bound `minItems`, `maxItems`, element type |
| Record/DTO | nested `object` | Specify required fields, depth, maximum size |
| `Optional<T>` | Depends on adapter binding | Test missing field and null thoroughly; do not guess |

For optional parameters, distinguish between:

- **Omitting the property**: the field is absent from the `arguments` object.
- **Sending null**: the property exists with value `null`.
- **Default value**: applied by schema annotation or code/server binder according to the contract.

A JSON Schema having `default` only communicates metadata; it does not mean every MCP Client fills in the default automatically. Tool design should handle omission explicitly and be tested.

### 4.2. Java Parameter Names Can Be Lost at Compile Time

Some tool schema generation mechanisms use **reflection** to read method parameter names. If bytecode does not retain parameter names, you may see `arg0`/`arg1` instead of `itemCount`/`itemsPerBox`, or the SDK may require supplying names via separate metadata. With the Maven Compiler Plugin, check the compiler option to retain parameter names per framework requirements:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <configuration>
        <parameters>true</parameters>
    </configuration>
</plugin>
~~~

This configuration can be helpful for frameworks using Java reflection, **but it does not replace checking the schema**. If your SDK's `@McpToolParam` supports a `name` field, use it according to your version's documentation; do not assume annotation names always override Java names.

### 4.3. Do Not Put Security Info Decided by the Model

For example, an order lookup tool needs `orderId`, but normally **should not take `actorId`, `tenantId`, or `isAdmin` parameters** supplied by the model to decide authorization. That information must come from a trusted authenticated request context bound to the connection/session or caller identity by the transport.

## 5. Example of a Business Query Tool with Authorization

Once `calculate_boxes` works, we create the `get_order_status` tool. It returns the status of an order that the requesting actor **is permitted to view**.

~~~java
import org.springframework.stereotype.Component;
import java.time.Instant;

// Use the McpTool/McpToolParam imports from your chosen MCP SDK.
@Component
public class OrderMcpTools {

    private final OrderQueryService orderQueries;

    public OrderMcpTools(OrderQueryService orderQueries) {
        this.orderQueries = orderQueries;
    }

    @McpTool(
        name = "get_order_status",
        description = "Look up the caller's order status; does not modify data")
    public OrderStatusResult getOrderStatus(
            @McpToolParam(description = "Order ID, for example ORD-1024")
            String orderId) {

        if (orderId == null || !orderId.matches("ORD-[0-9]{4,12}")) {
            throw new IllegalArgumentException("Invalid orderId format");
        }

        // The service must retrieve the trusted request identity and check permissions.
        return orderQueries.getVisibleStatusForCurrentRequest(orderId);
    }
}

record OrderStatusResult(
        String orderId,
        String status,
        Instant updatedAt) {
}
~~~

`OrderQueryService` and `getVisibleStatusForCurrentRequest` are **business classes and methods you must implement yourself**, not built-in Spring AI APIs. They need to:

1. Retrieve the authenticated actor matching the MCP request being processed.
2. Check permission to use the tool and the `orders:read` scope if the system enforces it.
3. Check permission on the **specific order** and the order's tenant.
4. Read the data and return only the fields needed by the user.
5. Return a controlled error if permissions are insufficient, without leaking another tenant's data.

**Warning about security context:** Depending on the SDK's transport and execution model, tool callbacks may run on a different executor or thread than the HTTP authentication layer. Do not assume `SecurityContextHolder` or a `ThreadLocal` always holds the right actor. When passing request context/transport identity is supported, use the trusted mechanism of your SDK version and verify with an integration test over the real transport.

With **STDIO**, the child server typically runs under the caller's OS identity; there is not automatically a separate principal per tool invocation. With **Streamable HTTP**, appropriate authentication/authorization must be configured and per-request identity propagated across the right boundary.

### 5.1. Avoid Returning Raw Data Entities

Instead of returning `OrderEntity` containing addresses, payment methods, internal notes, and JPA relationships, the example returns `OrderStatusResult` with three fields. This reduces the risk of putting sensitive data into the model's context and keeps the contract decoupled from database structure.

Record/object return types are handled by serializers/adapters according to version support. Some APIs only accept strings or content blocks directly; if so, convert the result via the documented adapter and inspect the actual `tools/call`. Do not assume every MCP annotation scanner automatically turns a record into `structuredContent` or `outputSchema`.

## 6. Registering an Annotated Tool with the MCP Server

Declaring a method is only half the work. For a client to see `get_order_status` in `tools/list`, **there must be an actual tool registration path**. Two common approaches exist across SDKs:

| Approach | Idea | What to Verify |
| --- | --- | --- |
| Annotation scanner/registrar | Scans beans with `@McpTool`, reads `@McpToolParam`, creates tool definitions and invokers | Has the Spring AI starter enabled the scanner or provided a registrar bean? |
| Explicit tool specification registration | Creates tool schema and handler and registers them into MCP Server via SDK API | Are annotations still used, or must schema be described manually? Sync or async? |

**Do not guess a bean name or configuration flag for the scanner.** The MCP Java SDK version determines the registrar class, scanning API, and Spring Boot wiring mechanism. The most reliable way to verify is checking:

~~~text
1. Are packingMcpTools and orderMcpTools Spring beans?
2. Is the MCP annotation registrar/scanner activated properly?
3. Does the server's tool specification list contain calculate_boxes and get_order_status?
4. Does initialize return the tools capability?
5. Does tools/list return the right tool names and schemas?
6. Does tools/call actually invoke the right Java method?
~~~

Component wiring diagram:

~~~mermaid
flowchart TD
    Beans["Spring beans PackingMcpTools / OrderMcpTools"] --> Scanner["MCP annotation registrar"]
    Scanner --> Definitions["Tool definitions: name, schema, invoker"]
    Definitions --> Server["MCP Server sync/async"]
    Server --> Stdio["STDIO transport"]
    Server --> Http["Streamable HTTP transport"]
    Client["Inspector or MCP Client"] --> Stdio
    Client --> Http
~~~

### 6.1. Using the Appropriate Spring AI Starter

Depending on the Spring AI version, the MCP Server starter for STDIO or HTTP may be named:

~~~xml
<!-- STDIO option in Spring AI versions supporting this starter -->
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-server</artifactId>
</dependency>
~~~

For HTTP MVC, the common artifact is `spring-ai-starter-mcp-server-webmvc`; WebFlux correspondingly has `spring-ai-starter-mcp-server-webflux`. Choose an actual compatible starter/BOM set.

A STDIO application configuration is often illustrated as follows, **checking property names for your version**:

~~~yaml
spring:
  application:
    name: order-mcp-server
  main:
    web-application-type: none
    banner-mode: off
  ai:
    mcp:
      server:
        enabled: true
        name: order-tools
        version: 1.0.0
        type: SYNC
        stdio: true
~~~

When using **STDIO**, the server communicates over MCP via `stdin`/`stdout`. Do not let the Spring Boot banner or arbitrary logs write to stdout and corrupt JSON-RPC; redirect application logs to stderr. When using **Streamable HTTP**, configure endpoints, TLS, authentication, sessions, and timeouts according to the stack.

### 6.2. A Reminder About @Tool and @McpTool in the Same Project

If your starter version exposes tools using **Spring AI `@Tool` + `MethodToolCallbackProvider`**, that is *a different integration path*. The focus of this lesson is the **MCP-native `@McpTool` annotation**. Do not put `@McpTool` on a class and only register Spring AI's `MethodToolCallbackProvider` assuming the scanner understands MCP-native annotations by default. Confirm which adapter mechanism is supported by the documentation of the version you are using.

When forced to support both styles in one server, use distinct tool names, check for name collisions, and unify a single source of schema truth so there are no two conflicting contracts for the same business capability.

## 7. Verifying the Contract with Inspector

MCP Inspector lets you test the server independently of any model or ChatClient. For STDIO, Inspector needs to know the command to launch the Java JAR or corresponding command. A common launch example (check your Inspector version's CLI):

~~~bash
npx @modelcontextprotocol/inspector java -jar ./target/order-mcp-server.jar
~~~

The JAR name is illustrative; use your actual build path. Inspector UI may ask you to choose STDIO, enter command/arguments, or use CLI configuration already passed. For HTTP, select the matching transport—do not enter an HTTP URL in STDIO mode.

### 7.1. Verification Step 1: initialize

A successful `initialize` response looks like:

~~~json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-06-18",
    "capabilities": {
      "tools": {}
    },
    "serverInfo": {
      "name": "order-tools",
      "version": "1.0.0"
    }
  }
}
~~~

This is an **illustrative format**; the actual `protocolVersion` depends on the version supported by both sides. `serverInfo.version` is the server application version, not the protocol version.

### 7.2. Verification Step 2: tools/list

Inspector sends the equivalent of:

~~~json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/list",
  "params": {}
}
~~~

You should see at least:

~~~json
{
  "tools": [
    {
      "name": "calculate_boxes",
      "description": "Calculate the minimum number of boxes to pack items; does not modify data",
      "inputSchema": {
        "type": "object",
        "properties": {
          "itemCount": {"type": "integer"},
          "itemsPerBox": {"type": "integer"}
        },
        "required": ["itemCount", "itemsPerBox"]
      }
    },
    {
      "name": "get_order_status",
      "description": "Look up the caller's order status; does not modify data",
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
~~~

The snippet above illustrates the **abbreviated `result` part**, not the full JSON-RPC envelope. If Inspector does not show both tools, inspect the registrar/scanner and beans before modifying the Java methods.

### 7.3. Verification Step 3: tools/call

Call:

~~~json
{
  "jsonrpc": "2.0",
  "id": 3,
  "method": "tools/call",
  "params": {
    "name": "calculate_boxes",
    "arguments": {
      "itemCount": 23,
      "itemsPerBox": 10
    }
  }
}
~~~

A successful result may look like this:

~~~json
{
  "jsonrpc": "2.0",
  "id": 3,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Need 3 boxes."
      }
    ],
    "isError": false
  }
}
~~~

The adapter may return additional metadata or different content types, and `isError` may be omitted on success. If the method returns 3 properly but Inspector cannot parse the response, check serialization errors, stdout pollution, and transport compatibility.

## 8. Designing Error Handling Inside the Tool

A tool definitely needs to define input errors, permission errors, and downstream errors. **`@McpToolParam` helps describe/validate structural aspects, not resolve all business rules automatically.**

| Error | Example | Expected Outcome |
| --- | --- | --- |
| Wrong JSON type | `itemCount="twenty"` | Schema/binding error; calculation does not run |
| Missing required field | `itemsPerBox` omitted | Input rejected per contract |
| Out-of-range value | `itemsPerBox=0` | Controlled business validation error |
| Invalid format | `orderId="abc"` | Validation error, no DB query |
| Insufficient permissions | Actor from tenant A accesses tenant B order | Denied, no tenant B info leaked |
| Downstream server failure | DB timeout or service unreachable | Clear transient error, bounded retries |
| Non-existent tool | `tools/call` with unknown name | Controlled error, no other method executed |
| Unsupported MCP method | Client calls an unsupported JSON-RPC method | `-32601 Method not found` at protocol layer |

A tool execution error can be represented by the server via `isError: true`:

~~~json
{
  "jsonrpc": "2.0",
  "id": 4,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "itemsPerBox must be in range 1..10000"
      }
    ],
    "isError": true
  }
}
~~~

This is an **illustrative response**, not a guarantee that `IllegalArgumentException` is always automatically converted by the adapter into this exact shape. The mapper/exception handler mechanism depends on the MCP Java SDK. Distinguish between:

- **JSON-RPC/transport errors:** parser, method, connection, or protocolVersion.
- **Binding/input schema errors:** missing or mistyped JSON arguments.
- **Tool execution errors:** the method was called, but business rules raised an error.

Specifically, `-32601` is only for a non-existent **JSON-RPC method**; it does not mean every missing tool name returns that code.

### 8.1. Do Not Let Exceptions Leak Data

Do not return raw SQL, stack traces, server paths, tokens, or another user's data in `content`. Log internal errors to protected logs and return a message sufficient for the user to fix the request. For "order not found" vs "not permitted to view order", consider equivalent messages per security policy to avoid revealing resource existence.

## 9. Side Effects and Transactions

The `calculate_boxes` and `get_order_status` tools are read or calculation tools. However, `create_return_request`, `cancel_order`, or `approve_refund` mutate state and require stronger safeguards.

**If declaring a write tool**, determine beforehand:

1. Required permissions, tenant scope, and business preconditions.
2. When user confirmation is required for the action.
3. Transaction boundary or outbox/saga pattern if calling multiple services.
4. Idempotency key when clients may retry after a timeout.
5. Audit actor/request ID and before/after state, without exposing secrets.
6. Timeouts, concurrent call limits, and handling for operations with uncertain completion.

Simply adding `@McpTool` to an `approveRefund()` method does not guarantee transactional safety. A model can choose the wrong tool, a client can send a raw `tools/call`, or a request can repeat after a disconnect. The server must enforce authorization and deduplication inside business logic.

### 9.1. Example of Splitting Two Capabilities

~~~text
@McpTool get_refund_eligibility(orderId)
  -> Read-only: eligible or not, reason

@McpTool create_refund_request(orderId, idempotencyKey)
  -> Has side effect: runs only after proper authorization/confirmation
  -> Rejects if a request with the same intent was already created
~~~

The snippet above illustrates the design, not compilable Java syntax. Splitting tools makes descriptions and permissions clear; do not use a single `manage_refund(action, payload)` tool for both querying info and creating sensitive transactions.

## 10. Synchronous, Asynchronous, and Transport

Annotations describe the *tool contract*; the transport is merely how MCP messages travel between client and server. A tool can serve over **STDIO** or **Streamable HTTP** depending on starter and server configuration, but **identity/security context, lifecycle, and timeouts** differ.

| Option | When Suitable | What to Watch Out For |
| --- | --- | --- |
| STDIO + sync tool | Running local child server, testing with Inspector | Clean stdout; process OS privileges; child process lifecycle |
| Streamable HTTP + WebMVC | HTTP server alongside Spring MVC/JPA/JDBC | Servlet threads, HTTP auth, connection pools |
| Streamable HTTP + WebFlux | Service using non-blocking APIs end-to-end | Event loop, Reactor context, avoid blocking |
| MCP SDK async tool handler | Tool can return results asynchronously via supported API | Scanner/registrar must support return types and context propagation |

**Do not assume** `@McpTool` automatically turns a blocking method into async when the server uses WebFlux. If a handler uses JDBC on the event loop, offload blocking execution appropriately or choose WebMVC. Similarly, setting the starter type to async does not turn every Java return type into a publisher accepted by the MCP SDK.

When an async tool carries user context, preserve the trusted principal across thread/scheduler boundaries; do not store the actor in a mutable field of a singleton tool bean.

## 11. Connecting to Spring AI MCP Client and ChatClient

Once the tool works in Inspector, you can use an MCP Client to access the server and attach tool callbacks to **Spring AI ChatClient**. Roles of the components:

~~~mermaid
flowchart LR
    U["User"] --> Chat["ChatClient"]
    Chat --> Model["Model selects tool"]
    Model --> MCPClient["Spring AI MCP Client"]
    MCPClient --> MCPServer["Spring AI MCP Server"]
    MCPServer --> Annot["Tool registered from @McpTool"]
    Annot --> Policy["Service, validation, authorization"]
    Policy --> Data[("Business data")]
~~~

The model chooses a tool based on its name, description, and `inputSchema`. However, **the model is not an authorization mechanism**. A custom MCP Client can send a tool call that the model never chose; the server must still verify.

A common ChatClient configuration concept in Spring AI (how the provider is obtained from MCP Client depends on the starter version):

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class AssistantConfiguration {

    @Bean
    ChatClient assistantChatClient(
            ChatClient.Builder builder,
            ToolCallbackProvider mcpCallbacks) {
        return builder
                .defaultToolCallbacks(mcpCallbacks)
                .build();
    }
}
~~~

The example assumes **an appropriate MCP callback provider** already created by the Spring AI MCP Client. If multiple providers exist, select/aggregate them using the corresponding qualifier/adapter. Do not take a `ToolCallbackProvider` meant for the **server** and assume it is the **client's** callback provider.

### 11.1. Two Levels of Testing

- **MCP conformance:** Inspector or a direct MCP Client calls `initialize`, `tools/list`, `tools/call`; verify names, JSON schemas, results, and errors.
- **Model/tool selection:** send natural-language queries through ChatClient; verify the model chooses the right tool, passes valid arguments, and respects user intent.

If Inspector calls the tool successfully but ChatClient does not invoke it, check model tool-calling configuration, provider callbacks, and descriptions. If neither Inspector nor ChatClient sees the tool, revisit annotation registration.

## 12. @McpTool/@McpToolParam Test Matrix

| Test | Input / Scenario | Expected Result |
| --- | --- | --- |
| T01 | Start server with proper scanner | Both tools appear in `tools/list` |
| T02 | `tools/list` schema check | Argument names `itemCount`, `itemsPerBox`, `orderId` are accurate |
| T03 | `calculate_boxes(23,10)` | `Need 3 boxes.` |
| T04 | `calculate_boxes(20,10)` | `Need 2 boxes.` |
| T05 | `itemsPerBox=0` | Validation/logic error, no division by zero |
| T06 | Missing `itemCount` | Rejected per required contract |
| T07 | `itemCount="many"` | Binding/schema error |
| T08 | `get_order_status("abc")` | Format rejected before querying |
| T09 | Actor tenant A, order tenant B | Rejected on server; no data leaked |
| T10 | Scope revoked after `tools/list` | Subsequent `tools/call` still denied |
| T11 | Bean excluded from component scan | Tool does not appear; registration check indicates why |
| T12 | Scanner does not run | Bean exists, but `tools/list` shows no tool |
| T13 | Duplicate `@McpTool(name)` across two beans | Detected or conflict handled explicitly; no arbitrary handler picked |
| T14 | STDIO polluted by logs | Inspector reports error, fixed by routing logs to stderr |
| T15 | Server upgrades SDK/schema | Legacy client contract tested; versioning strategy in place |

In tests, do not only invoke the Java method `calculateBoxes(23,10)` directly. Such unit tests verify the formula but **do not verify the annotation scanner, schema, JSON binding, and MCP serialization**. At least one integration test or Inspector run over a real transport is required.

### 12.1. Three Layers of Evidence to Record

1. **Initialization:** `initialize` succeeds, serverInfo is accurate, protocolVersion is negotiable.
2. **Catalog:** `tools/list` returns the right tool definitions, no duplicate names, accurate argument types.
3. **Invocation:** `tools/call` returns correct results or properly classified errors while enforcing per-request permissions.

When upgrading Spring AI/MCP SDK versions, re-run this three-part check. A change in `serverInfo.version` does not mean `@McpTool`/`@McpToolParam` preserved the schema: compare the actual catalog contents.

## 13. Troubleshooting by Symptom Origin

| Symptom | Where to Check | How to Resolve |
| --- | --- | --- |
| Cannot initialize MCP Server | Starter, transport, runtime, stdout | Verify matching starter and protocol |
| Spring bean exists but tool is missing | Annotation scanner/registrar | Activate scanner using exact API; verify bean/class scanning |
| Tool name is Java method name unexpectedly | `@McpTool` metadata or name override behavior | Inspect `tools/list`, set explicit name per SDK API |
| Parameters show `arg0`, `arg1` | Parameter names/reflection/annotation metadata | Compile with `-parameters` if needed, check scanner |
| `inputSchema` missing required field | How `required`/nullable is inferred | Verify `@McpToolParam` for your version, test schema |
| Schema has `minimum` yet server accepts bad values | Adapter does not fully enforce JSON Schema | Validate at server/service layer |
| `tools/call` reports tool name does not exist | Registrar did not register or wrong name | Match exact name from `tools/list` |
| Tool invoked twice | Duplicate registrar or client retry | Ensure single registration; add idempotency for write tools |
| Tool receives missing principal | Thread/context not propagated properly | Use reliable identity propagation, integration test |
| Record result serialized incorrectly | Serializer/return-type support | Use version-appropriate result adapter, inspect raw response |
| Client does not see tool after server changes | Catalog cache/notifications unhandled | Refresh `tools/list` per `listChanged` capability |
| Model picks wrong tool | Too generic name/description or too many tools | Refine contract and test model selection |

When logging errors, record tool name, correlation ID, duration, and error type; avoid logging tokens, sensitive full `arguments`, or personal data. For STDIO, keep stdout dedicated exclusively to JSON-RPC.

## 14. Hands-On Exercise: Registering and Calling Two Tools

**Task:** Build a Spring AI MCP Server with two tools declared with `@McpTool` and parameters with `@McpToolParam`:

- `calculate_boxes(itemCount, itemsPerBox)` — pure calculation tool.
- `get_order_status(orderId)` — read tool with format validation and per-actor authorization.

### Implementation Steps

1. Choose a compatible Spring Boot/Spring AI BOM/MCP Java SDK supporting `@McpTool` and `@McpToolParam`; confirm import packages and annotation scanner/registrar.
2. Create `PackingMcpTools` and `OrderMcpTools`, writing Java methods with clear names, descriptions, and parameter descriptions.
3. Create business service `OrderQueryService` reading test data and enforcing permissions on each `orderId`.
4. Register both classes via the annotation registrar mechanism of **the chosen SDK**; do not rely on `@Component` alone.
5. Run the MCP Server over STDIO or Streamable HTTP; ensure the transport selection matches MCP Inspector/Client.
6. Verify `initialize` and `tools/list`; record the actual schema, comparing names, types, required fields, and constraints.
7. Call `calculate_boxes(23,10)` and verify `Need 3 boxes.`; test invalid inputs.
8. Call `get_order_status` with a same-tenant order, a cross-tenant order, and a user lacking the scope; the server must reject unauthorized requests.
9. Try disabling the annotation registrar or changing a tool name in a test environment, verifying the error is detectable and recoverable.
10. Connect an MCP Client/ChatClient if needed and observe the model selecting the right tool for natural-language prompts.

### Result Verification Sheet

| Item | Pass Condition | Data to Record |
| --- | --- | --- |
| Protocol | `initialize` succeeds | protocolVersion, serverInfo |
| Registration | 2 tools with exact names present | `tools/list` and metadata |
| JSON Schema | Parameters have accurate types and required flags | Actual returned schema |
| Valid call | 23,10 → 3 boxes | `tools/call` response |
| Invalid calls | 0, missing field, wrong type rejected | Error category and response |
| Authorization | Cannot read cross-tenant order | Policy decision and audit |
| Compatibility | Client/Inspector calls work on current version set | Java, Spring AI, MCP SDK, Inspector |
| ChatClient | Model selects right tool when provided | Tool-calling trace with secrets masked |

**Completion Criteria:** Annotations are actually published as MCP tools by the scanner/registrar; `tools/list` has a clear schema; `tools/call` returns accurate results and sensible errors; business authorization does not depend on tool names or prompts; switching to ChatClient does not alter the server-side contract.

## 15. Takeaways

- **`@McpTool` declares a method as an MCP tool; `@McpToolParam` describes arguments.** A scanner or registrar is required to turn annotations into real tool definitions/handlers.
- **`@McpTool` is different from Spring AI's `@Tool`.** Check the registration path and avoid publishing duplicate names from two mechanisms.
- `inputSchema` is the contract letting clients know argument structure; business constraints and authorization must still run on the server.
- Use clear names/descriptions and limit tool scope so the model selects accurately; avoid exposing repository methods or generic tools taking arbitrary payloads.
- **`tools/list` checks registration/schema, `tools/call` checks execution.** Java unit tests do not replace MCP integration tests.
- Read tools need data authorization; write tools must also handle transactions, idempotency, retries, and auditing.
- STDIO or Streamable HTTP transport determines message exchange and identity; annotations do not solve security or blocking/async automatically.
- Before upgrading versions, verify actual packages/registrars and re-run handshake, catalog, and invocation tests.

**Reference documentation for version checking:** MCP Specification — https://modelcontextprotocol.io/specification (tools and lifecycle sections); MCP Java SDK — https://github.com/modelcontextprotocol/java-sdk; Spring AI MCP — https://docs.spring.io/spring-ai/reference/api/mcp.html; Spring AI Tool Calling — https://docs.spring.io/spring-ai/reference/api/tools.html. Choose docs matching your locked dependencies and verify method/annotation registration with an actual `tools/list`.

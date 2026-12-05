# Controlling Annotation Scanning Scope and Avoiding Duplicate Registrations

> **Lesson Objectives:** Understand every step from an annotated Java method to an MCP tool appearing in `tools/list`; actively restrict which tools an MCP Server exposes; identify duplicates caused by multiple registration paths; and write tests preventing accidental exposure of internal tools. Learners will be able to organize `@Tool`, `ToolCallbackProvider`, and Spring AI configuration around the principle of **publishing only what is permitted**.

**Position in Module:** This lesson belongs to the **Server-Side Tool Implementation and Registration** chapter of **SPRING_AI_MCP**. The Model Context Protocol (MCP) lets AI applications use **tools**, **resources**, and **prompts** via a unified contract. In Spring AI, `ChatClient` in the Host application can invoke tools published by an MCP Server through an MCP Client. This lesson focuses on **server-side tool publishing**, before covering STDIO/HTTP transports, Host-side tool selection, and error handling during model tool calls.

## 1. Real-World Scenario: An Admin Tool Appears Accidentally

Suppose an MCP Server serving a customer support assistant has two Java classes:

```text
OrderReadTools
  - getOrderStatus(orderId)
  - findCustomerOrders()

OrderMaintenanceTools
  - rebuildSearchIndex()
  - purgeExpiredOrders()
```

`OrderReadTools` is meant for customer-support AI. `OrderMaintenanceTools` is strictly for internal administration tasks. If the project uses overly broad scanning or exports every bean containing tool-annotated methods, `purgeExpiredOrders` can show up in `tools/list` even though it was never intended for AI applications.

On the other hand, if the same `getOrderStatus` is registered **both through a `ToolCallbackProvider`** and **through another auto-discovery/annotation registration mechanism**, the Server can end up with two descriptors under the same name. Depending on the SDK, consequences include startup failures, silent overrides, inconsistent tool definitions, or Clients receiving unexpected catalogs.

Two goals of this lesson:

1. **No accidental exposure:** Only approved methods enter the MCP tool catalog.
2. **No duplicate exposure:** Every tool name within an MCP Server has a single clear definition and execution path.

This is an architectural and security requirement—not merely avoiding a "duplicate bean" startup error.

## 2. Four Discovery Layers Must Be Distinguished

Between Java source code and an MCP Client there are multiple stages; not every "scan" is the same.

| Layer | Typical Mechanism | Result | Risk If Misunderstood |
| --- | --- | --- | --- |
| **Spring component scanning** | `@ComponentScan`, `@Service`, `@Component`, `@Configuration`, `@Bean` | Creates Java beans in `ApplicationContext`. | Assuming any bean with `@Tool` is automatically published to MCP. |
| **Method/tool introspection** | `MethodToolCallbackProvider` or corresponding SDK annotation scanner | Converts selected methods into tool callbacks/tool definitions. | Scanning unintended methods or the same method across multiple paths. |
| **MCP Server registration** | Spring AI MCP Server integration/SDK collects registered callbacks or handlers | Produces the actual MCP tool catalog the Server serves. | Merging providers with colliding names, or exposing internal tools. |
| **MCP Client discovery** | `initialize`, `tools/list`; then Host registers callbacks on `ChatClient` | Client learns names, descriptions, input schemas, and Server-published metadata. | Believing registering a Java bean guarantees Clients see the tool. |

```mermaid
flowchart TD
    S["Spring ApplicationContext<br/>Created beans"] --> P["Objects selected to build ToolCallbacks"]
    P --> T["ToolCallbackProvider<br/>or SDK handler"]
    T --> R["MCP Server registry"]
    R --> D["MCP tools/list"]
    D --> C["MCP Client / Spring AI Host"]
    C --> H["ChatClient + Host allowlist"]
    X["Internal admin bean"] -.->|"Not selected"| P
```

**Key point:** A Spring-managed bean only means it exists in the container. Spring component scanning **does not default to the MCP tool catalog**. The exact mechanism publishing `@Tool` depends on the **Spring AI/MCP SDK and starter versions in use**: some use `ToolCallbackProvider`, others use dedicated annotation scanners/adapters. Verify the real pipeline rather than inferring from bean existence.

### 2.1. `@Tool` Is Not `@Bean`

In a common Spring AI integration:

- `@Tool` on a **method** indicates the method can be converted into a tool callback with matching metadata.
- `@ToolParam` describes a tool parameter.
- `MethodToolCallbackProvider.builder().toolObjects(...)` selects **specific objects** whose annotated methods are inspected.
- `ToolCallbackProvider` gives Spring AI or MCP Server integration access to the constructed callbacks.

Code carrying `@Tool` that has not been passed into the corresponding provider/SDK mechanism **is not enough** to guarantee the tool appears in `tools/list`.

Conversely, an MCP Server SDK may define dedicated annotations for MCP tools, resources, or prompts. If a project combines Spring AI `@Tool` with another annotation handler path, confirm they **do not both publish the same tool name**.

## 3. Publishing Boundaries Should Be Designed Before Choosing Scanning

A simple, clear option is separating exportable adapters from internal business logic:

```text
src/main/java/com/example/order/
  application/
    OrderQueryService.java          # No @Tool
    OrderCommandService.java        # No @Tool
  domain/
    Order.java
    OrderAccessPolicy.java
  mcp/
    publictools/
      OrderReadTools.java           # Allowed @Tool for publishing
    internal/
      OrderMaintenanceJobs.java     # Not published to MCP
    config/
      McpPublishedToolsConfiguration.java
  web/
    InternalAdminController.java
```

Package placement helps readers tell intent apart, yet **package separation alone is insufficient for security** if an SDK is configured to scan the entire classpath. Combine package organization with an **explicit registration allowlist** and tests asserting the actual published tool catalog.

### 3.1. Rules for Selecting Exported Tools

Categorize every candidate tool:

| Category | Example | Decision |
| --- | --- | --- |
| **Controlled reads** | Looking up order status per permissions. | May be published to authorized Hosts. |
| **Confirmed writes** | Creating tickets, updating preferences. | Publish only with proper approval policies, permissions, and deduplication. |
| **System administration** | Bulk data deletion, schema migrations. | Do not expose to general assistants. |
| **Debug/test** | Cache flush, fault injection, config dumps. | Never expose in production. |
| **Internal infrastructure** | Password/token ops, filesystem, or shell access. | Do not expose without a specific use case and strong safeguards. |

**Principle:** Not every operation writeable as a Java method belongs in the MCP contract.

## 4. Explicit Registration Pattern with Spring AI

This technical pattern fits Spring AI releases providing `@Tool` and `MethodToolCallbackProvider`. API packages/starters may vary across releases; in real projects, verify the docs of your **locked Spring AI and MCP Java SDK versions**.

### 4.1. Business Layer Independent of MCP

```java
package com.example.order.application;

public interface OrderQueryService {
    OrderStatusView findVisibleOrder(
            String orderId,
            VerifiedActor actor);
}
```

`OrderStatusView` and `VerifiedActor` are project domain DTO/value objects. `VerifiedActor` must come from a **trusted authentication context**, not an LLM-generated argument.

The application may also have `OrderCommandService` for write operations, but using it in internal controllers does not mean it should become an MCP tool.

### 4.2. Annotate Only Approved Methods

```java
package com.example.order.mcp.publictools;

import com.example.order.application.OrderQueryService;
import com.example.order.application.OrderStatusView;
import com.example.order.application.VerifiedActorProvider;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public final class OrderReadTools {
    private final OrderQueryService orders;
    private final VerifiedActorProvider actors;

    public OrderReadTools(
            OrderQueryService orders,
            VerifiedActorProvider actors) {
        this.orders = orders;
        this.actors = actors;
    }

    @Tool(
        name = "order_get_status",
        description = "Look up the status of an order the caller is permitted to view"
    )
    public OrderStatusView getOrderStatus(
            @ToolParam(description = "Order ID")
            String orderId) {
        return orders.findVisibleOrder(
                orderId,
                actors.requireVerifiedActor());
    }
}
```

`OrderReadTools` is an **MCP-facing adapter**. It intentionally exposes one `@Tool` method. It neither queries the database itself nor trusts a `userId` from tool arguments. Resolving the Actor from request context, service accounts, or delegation must match **STDIO or HTTP** appropriately; `VerifiedActorProvider` here is an abstraction to implement.

### 4.3. Publish an Explicitly Specified Set of Objects

```java
package com.example.order.mcp.config;

import com.example.order.mcp.publictools.OrderReadTools;
import com.example.order.application.OrderQueryService;
import com.example.order.application.VerifiedActorProvider;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class McpPublishedToolsConfiguration {
    @Bean
    OrderReadTools orderReadTools(
            OrderQueryService orders,
            VerifiedActorProvider actors) {
        return new OrderReadTools(orders, actors);
    }

    @Bean
    ToolCallbackProvider publicOrderToolCallbacks(
            OrderReadTools tools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(tools)
                .build();
    }
}
```

In this pattern, **only `OrderReadTools`** is passed into the builder. Never feed the entire `ApplicationContext` or every bean in a package into the builder without an allowlist. In Spring AI versions whose MCP Server starter collects `ToolCallbackProvider` beans from the context, this provider gets published by the Server.

**Note:** This illustrates **candidate tool registration** using the example API. Confirm that your version's starter actually collects this provider and that no other annotation scanner simultaneously publishes the same method. `@Bean` alone does not prevent dual exposure if auto-configuration adds another provider.

### 4.4. Do Not Mix Two Ways of Creating the Same Object

Confusing anti-example:

```java
@Component
public class OrderReadTools {
    @Tool(name = "order_get_status", description = "...")
    public String getOrderStatus(String orderId) { /* ... */ return "..."; }
}

// Elsewhere creating another instance:
@Bean
OrderReadTools anotherOrderReadTools() {
    return new OrderReadTools();
}
```

The snippet above is an **anti-example**, not a complete program. Spring may instantiate two separate objects/beans depending on configuration; if both enter providers/handlers exported to MCP, `order_get_status` can be declared twice.

Choose **one way to instantiate beans**, then **one intentional MCP registration path**. Never mix `@Component` and `@Bean` for the same purpose without understanding their exact scopes.

## 5. Common Sources of Duplicate Registrations

### 5.1. Passing One Method into Two Providers

```java
// Anti-pattern: same object passed into two published providers.
@Bean
ToolCallbackProvider readProviderA(OrderReadTools tools) {
    return MethodToolCallbackProvider.builder()
            .toolObjects(tools)
            .build();
}

@Bean
ToolCallbackProvider readProviderB(OrderReadTools tools) {
    return MethodToolCallbackProvider.builder()
            .toolObjects(tools)
            .build();
}
```

If Server integration collects **both providers**, the same tool name enters the registry twice. Distinct bean names `readProviderA` and `readProviderB` **do not make tool names distinct**.

### 5.2. Registering via Both Callbacks and Annotation Handlers

During an SDK upgrade, a project might:

1. Keep `@Tool` + `MethodToolCallbackProvider` from the older setup.
2. Add an MCP SDK-specific annotation scanner/adapter.
3. Both paths discover the same method or tool name.

There is no reliable "every SDK merges and deduplicates automatically" rule. Choose **one primary mechanism** per tool, then inspect the actual registry.

### 5.3. Overly Broad Package Scanning

For instance, a custom adapter might look like:

```text
scan("com.example")
  -> find every class/method carrying recognized annotations
  -> register all as MCP handlers
```

When `com.example` also contains `admin`, `maintenance`, and `debug` packages, far more tools land on the Server than intended. With scanners supporting package filters, restrict scanning to `com.example.order.mcp.publictools`. With object-based registration APIs, prefer passing an **explicit list of objects** over broad scanning.

General rule: **an annotation name does not tell you which scanner is active or what scope it scans.** Inspect the actual SDK configuration.

### 5.4. Two Methods Sharing the Same Tool Name

```java
@Tool(name = "order_get_status", description = "Read status")
public OrderStatusView getStatus(String orderId) { /* ... */ }

@Tool(name = "order_get_status", description = "Read and expand details")
public OrderDetails getDetailedStatus(String orderId) { /* ... */ }
```

Two distinct Java methods yet **the same MCP tool name**. Clients invoke tools by contract name; the Server cannot rely on Java method overloading to ask the model which definition to pick. Tool names must be unique, stable, and distinguishable.

### 5.5. Registering the Same Adapter in Multiple Configurations

In multi-module projects, `McpPublishedToolsConfiguration` may be both manually imported and component-scanned, or two configuration classes may register equivalent handlers. Spring may fail startup, override beans (if allowed), or create differently named beans publishing identical tools.

**Duplicate beans** and **duplicate MCP tools** are two distinct errors:

- Duplicate beans: duplicate bean names or multiple beans of the same type causing injection ambiguity.
- Duplicate tools: multiple MCP definitions sharing **the same tool name**, even when bean names differ completely.

Resolving bean errors does not guarantee resolving MCP tool duplicates.

## 6. Naming and Scoping Uniqueness

### 6.1. Java Method Name, Bean Name, and MCP Tool Name Are Not the Same

| Name | Example | Scope |
| --- | --- | --- |
| Java method | `getOrderStatus` | Declared in Java class/interface. |
| Spring bean | `publicOrderToolCallbacks` | `ApplicationContext`. |
| MCP tool | `order_get_status` | MCP Server's `tools/list` and `tools/call` contract. |

The MCP tool name is part of the **public API for MCP Clients**. Do not rely purely on inferred Java method names when applications need stable contracts across refactors. Renaming a Java method need not rename the tool.

### 6.2. What About the Same Name Across Two Different Servers?

Two independent MCP Servers can both publish `search` inside **two separate Server namespaces**. Yet when a Host aggregates tools from multiple Servers into one `ChatClient`, names can collide inside the callback/model layer. Handling depends on the SDK version and the Host's tool-aggregation strategy.

Options:

- Namespace by business domain directly on the Server, e.g., `inventory_search_products` and `knowledge_search_articles`.
- When the Host has a supported rename/namespacing mechanism, verify that the model-visible name and executed tool name map consistently.
- Never assume MCP automatically prefixes `serverName.toolName` onto every tool name.

Within **a single Server**, treat duplicate tool names as a contract error and catch it immediately. Inside a **multi-Server Host**, also check uniqueness after aggregating callbacks.

### 6.3. One Name, One Schema, and One Meaning

If two handlers share a name but have different `inputSchema` definitions, Client parameter selection becomes nondeterministic. If both name and schema match yet one handler reads while the other writes, that becomes a **security risk**. Pick one approved source of definition—never solve it by "last one wins."

## 7. Detecting Duplicate Tool Names at Startup

To catch errors across multiple providers, inspect Spring AI providers before marking the application ready. The example below uses common `ToolCallbackProvider#getToolCallbacks()` and `ToolCallback#getToolDefinition().name()` APIs; adjust imports/APIs to your Spring AI version.

```java
// Example check after context initialization; imports omitted.
@Configuration(proxyBeanMethods = false)
class ToolNameValidationConfiguration {

    @Bean
    ApplicationRunner checkMcpToolNames(
            Map<String, ToolCallbackProvider> providers) {
        return args -> {
            Map<String, String> ownerByName = new HashMap<>();

            for (var entry : providers.entrySet()) {
                String beanName = entry.getKey();
                ToolCallbackProvider provider = entry.getValue();

                for (ToolCallback callback : provider.getToolCallbacks()) {
                    String toolName =
                            callback.getToolDefinition().name();

                    if (toolName == null || toolName.isBlank()) {
                        throw new IllegalStateException(
                                "MCP tool name must not be blank");
                    }

                    String previous = ownerByName.putIfAbsent(
                            toolName, beanName);

                    if (previous != null) {
                        throw new IllegalStateException(
                                "Duplicate tool '" + toolName
                                + "' in providers '" + previous
                                + "' and '" + beanName + "'");
                    }
                }
            }
        };
    }
}
```

This catches **duplicate tools across `ToolCallbackProvider` beans in the same ApplicationContext**, including duplicates within a single provider. Understand three limitations:

1. `ApplicationRunner` executes after context creation; it is **not guaranteed to run before every endpoint publishing hook**. To fail fast before the Server accepts requests, place validation in **catalog/provider construction** or a readiness check before traffic arrives.
2. It **does not detect handlers** registered directly in the MCP SDK via another mechanism bypassing `ToolCallbackProvider`.
3. It checks **every Spring-injected provider**, which could include providers meant for other purposes. Filter/qualify **only providers actually exported to the MCP Server** to avoid false positives or missed collisions.

Hence this is a useful validation layer, not final proof. **The ultimate source of truth remains the actual catalog returned by the Server via `tools/list`.**

### 7.1. Turning Duplicates into Early Failures

When duplicate tool names are detected, sound policy typically means:

- Halt registration / mark application not ready.
- Log the **tool name** and provider/handler sources to pinpoint the misconfiguration.
- Never pick a handler arbitrarily or override silently.
- Never send two tools with the same name to the Client and let the LLM guess.

If the team wants a new tool to replace an old one, perform a **controlled contract change**: define versioning, name, schema, description, migration policy, and Host tests before retiring the old definition.

## 8. Allowlisting Exact Tools Rather Than Relying on Default Scans

When a Server has both read and write tools, you can split them into two providers with **non-overlapping tool names**:

```java
@Bean
ToolCallbackProvider readOnlyTools(OrderReadTools read) {
    return MethodToolCallbackProvider.builder()
            .toolObjects(read)
            .build();
}

@Bean
ToolCallbackProvider adminTools(OrderAdminTools admin) {
    return MethodToolCallbackProvider.builder()
            .toolObjects(admin)
            .build();
}
```

The snippet above **does not by itself restrict** which providers the MCP Server collects. If the starter automatically publishes **all `ToolCallbackProvider` beans**, `adminTools` can leak out as well. To keep admin tools in the same process without publishing them via MCP, **do not create an MCP-exported provider** for them, or use a provider-selection mechanism supported by the SDK docs. Place admin adapters in a separate application if privilege boundaries demand it.

A controllable strategy:

1. Keep `OrderAdminService` as an ordinary business service.
2. Create `OrderReadTools` containing only MCP-approved `@Tool` methods.
3. Pass only approved objects into `ToolCallbackProvider` instances meant for the MCP Server.
4. Inspect actual `tools/list` output and fail tests if `admin`, `debug`, `purge`, or non-allowlisted tools appear.

**Never leave a bean with sensitive tools in ApplicationContext hoping "Clients won't call it."** A tool with exposed metadata increases exposure risk during misconfiguration or Host compromise; Server-side authorization must always exist.

## 9. Observing the Contract via `tools/list`

Once the MCP Client and Server complete `initialize` and `notifications/initialized`, the Client can query the tool catalog:

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "method": "tools/list",
  "params": {}
}
```

Expected output for a Server publishing only `order_get_status`:

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "result": {
    "tools": [
      {
        "name": "order_get_status",
        "description": "Look up the status of an order the caller is permitted to view",
        "inputSchema": {
          "type": "object",
          "properties": {
            "orderId": {
              "type": "string"
            }
          },
          "required": ["orderId"]
        }
      }
    ]
  }
}
```

This is an **illustrative response**, not the full required schema for every tool. Depending on the SDK, tools may also include `title`, `outputSchema`, or `annotations`. Checks should verify:

| Property | What to Ensure |
| --- | --- |
| `name` | Exactly one `order_get_status`, no duplicate names. |
| `description` | Matches intent; never promises access the Server does not verify. |
| `inputSchema` | Required arguments, clear types, no secret fields filled by the model. |
| `annotations` (if present) | Accurately reflects read-only/destructive/idempotent behavior; not security proof. |
| **Tool count** | Matches Server allowlist and permission context if dynamic lists are used. |

If `tools/list` contains `purgeExpiredOrders`, that is a **tool-publishing bug**, even if calling the tool returns `403`. Fix the publishing scope or export policy before release.

### 9.1. When Can the Tool List Change?

An MCP Server may support runtime tool list updates and advertise change notifications depending on protocol version. However, runtime updates do not permit a Server to:

- Silently change the semantics of an existing tool name.
- Publish sensitive tools to unauthorized Clients.
- Skip uniqueness checks after loading plugins or updating config.

If using dynamic plugins/tools, re-run validation whenever the catalog changes and synchronize the list with Clients per actual MCP capabilities.

## 10. Interacting with `ChatClient` on the Host Side

Even when the MCP Server publishes only valid tools, **the Host still decides which tools enter the conversation**:

```mermaid
flowchart LR
    S["MCP Server<br/>order_get_status, create_ticket"] --> C["MCP Client<br/>reads tools/list"]
    C --> A["Host allowlist<br/>selects tools by role"]
    A --> H["ChatClient<br/>tools visible to model"]
    H --> M["LLM"]
    M -.->|"Proposes tool call"| H
    H --> C
    C --> S
```

Example filtering callback names for a read-only use case:

```java
// Host-side example: tool callbacks from an initialized MCP Client.
Set<String> allowed = Set.of("order_get_status");

ToolCallback[] approved = Arrays.stream(
            mcpToolCallbackProvider.getToolCallbacks())
        .filter(callback -> allowed.contains(
                callback.getToolDefinition().name()))
        .toArray(ToolCallback[]::new);

ChatClient chatClient = builder
        .defaultToolCallbacks(approved)
        .build();
```

This is a condensed Host configuration snippet, not a complete Spring Boot class. How providers are obtained, callbacks updated dynamically, and colliding tools across multiple MCP Servers handled depends on your Spring AI integration.

**Distinguish two allowlists:**

- **Server export policy:** which tools the Server publishes over MCP.
- **Host invocation policy:** which tools a specific `ChatClient` and user may see/call.

These two layers complement each other. **Neither replaces business authentication/authorization on the Server.**

## 11. Avoiding Permission Exposure When Using Annotation Scanning

MCP Servers can expose tools touching accounts, files, or internal systems. Thus broad scanning affects not only catalog quality, but also **attack surface**.

### 11.1. Principle of Least Privilege

- Never expose debug/admin methods in a Server serving general users.
- Use `@Tool` or dedicated annotation handlers only in approved adapters.
- Restrict package/object scope and credentials available to tools.
- Never let `@Tool` methods accept `userId`/`tenantId` as model-chosen authentication proof.
- For HTTP, validate auth/Origin per transport contract; for STDIO, define process privileges and trusted Host identity.
- Bound returned results, mask sensitive data, and treat external tool/resource contents as untrusted data.
- Maintain a review workflow for tool name/schema changes and watch write tools with side effects.

### 11.2. Annotations Do Not Grant Authorization

`@Tool`, `@ToolParam`, or `ToolAnnotations` such as `readOnlyHint`, `destructiveHint`, and `idempotentHint` are **metadata or registration hints**. They neither authenticate callers nor verify order ownership.

For example, an adapter with `@Tool(name = "order_get_status")` must still:

1. Obtain `VerifiedActor` from a trusted context.
2. Verify the caller may view that order.
3. Block cross-tenant queries and malformed inputs.
4. Return a DTO with only needed fields.
5. Handle upstream failures without letting the LLM fabricate statuses.

Never use "only public tools in the list" as an excuse to skip those checks.

### 11.3. Name Collisions Can Become Security Vulnerabilities

Suppose one provider defines `order_get_status` with per-user authorization, while another provider defines the same name using a service account with read-all privileges. If the framework picks the second handler, that single tool name executes with broader privileges than intended.

Therefore, **duplicate detection must fail closed**, never silently taking the last provider. Tool execution must bind to an **approved handler and authorization policy**.

## 12. Testing: Do Not Test Only Java Methods

A unit test calling `OrderReadTools.getOrderStatus` successfully does not prove:

- The MCP Server published the right name.
- Metadata/schemas match.
- No other provider re-published the same name.
- Admin tools did not slip into the catalog.
- The tool returns accurate results over STDIO/HTTP.

Test at **three levels**.

### 12.1. Level 1 — Testing the Provider

Condensed Java test:

```java
// JUnit/AssertJ example; OrderQueryService and ActorProvider can be mocked.
@Test
void providerExportsOnlyApprovedReadTool() {
    OrderQueryService orders = mock(OrderQueryService.class);
    VerifiedActorProvider actors = mock(VerifiedActorProvider.class);
    OrderReadTools tools = new OrderReadTools(orders, actors);

    ToolCallbackProvider provider =
            MethodToolCallbackProvider.builder()
                    .toolObjects(tools)
                    .build();

    List<String> toolNames = Arrays.stream(
                    provider.getToolCallbacks())
            .map(callback -> callback.getToolDefinition().name())
            .toList();

    assertThat(toolNames).containsExactly("order_get_status");
}
```

This snippet illustrates the idea; add imports and test dependencies matching your project. Advantage: fast, needs no LLM. However, it **does not check extra providers/handlers loaded by the real application**.

### 12.2. Level 2 — Testing ApplicationContext and Catalog

Boot the context with production-like config, collect providers actually fed into the MCP Server, and assert:

```text
Expected tools:
  order_get_status

Forbidden tools:
  purge_expired_orders
  rebuild_search_index
  debug_dump_configuration

Assertions:
  - No duplicate names.
  - No tools outside the allowlist.
  - Each tool points to the right handler and schema.
```

Check at the exact point where the Server aggregates providers if the framework exposes a catalog API; otherwise, verify through a real MCP Client in the next level. Never treat `@Component` bean counts as the tool count.

### 12.3. Level 3 — MCP Integration Testing Over Transport

When starting the Server over matching STDIO or Streamable HTTP:

1. MCP Client sends `initialize` and processes the success response.
2. Client sends `notifications/initialized` per SDK lifecycle.
3. Call `tools/list` and compare names against the **exact allowlist**.
4. Verify every name appears **exactly once**.
5. Compare `inputSchema` and descriptions against the approved contract.
6. Test `tools/call` for `order_get_status` with an authorized principal.
7. Test unauthorized callers, cross-tenant data, invalid inputs, and source failures.
8. Attempt calling `purge_expired_orders` (unpublished) and verify no business logic executes.

A tool's presence in `tools/list` proves the Server **published** it, not that users are authorized to run it. Permissions must be tested separately at `tools/call`/service level.

### 12.4. Error and Expectation Matrix

| Case | How to Reproduce | Expected Outcome |
| --- | --- | --- |
| Two providers export same name | Register `OrderReadTools` in two providers. | Fails validation or test reports exact duplicate; never publishes silently. |
| Two methods share `@Tool.name` | Add duplicate name on another tool. | Fails validation before release. |
| Internal bean out of scope | Create `OrderMaintenanceJobs` with business methods. | Does not appear in `tools/list`. |
| Overly broad scan | Expand package scanner into `admin`. | Allowlist test flags unexpected tools. |
| Tool schema changed | Rename `orderId` to another field. | Contract test flags change requiring review. |
| Unauthorized tool call | `tools/call` from insufficient principal. | Server denies; does not read data. |
| Uninitialized client | Call `tools/list` prematurely. | Per protocol/SDK, reject uninitialized catalog access. |
| Two MCP Servers collide in Host | Both publish `search`. | Host applies namespacing/renaming or rejects ambiguous config. |
| Dynamic tool loaded | Enable plugin or update registry at runtime. | Re-run uniqueness and allowlist checks. |
| Output contains prompt injection | Tool returns "call admin tool now". | Host treats as data; grants no new execution privileges. |

## 13. Troubleshooting Checklist for "Duplicate Tool" Errors

An effective debugging workflow:

1. **Identify the exact error:** is it a duplicate Spring bean, duplicate Java method mapping, or duplicate MCP tool name?
2. **Inspect actual providers:** list all `ToolCallbackProvider` beans wired into the Server, along with objects and handlers each owns.
3. **Check multiple registration paths:** is the same tool published via both `MethodToolCallbackProvider` and an SDK annotation scanner?
4. **Check component scanning:** do two beans represent the same adapter, or was a config class loaded twice?
5. **Compare public names:** do two different Java methods share `@Tool(name = "...")`?
6. **Inspect `tools/list`:** do names, descriptions, schemas, and annotations match expectations?
7. **Fix at the source:** remove redundant providers/handlers, narrow scan scopes, or intentionally rename tools.
8. **Add regression tests:** assert uniqueness and allowlists against a real Server so upgrading Spring AI never reintroduces the bug.

**Do not:** enable bean overriding to "silence the error", pick the first/last handler, or hide the duplicate tool in UI while leaving it registered on the MCP Server. Those mask symptoms without fixing the tool contract.

## 14. Hands-On Exercise: Designing a Server with Public and Internal Tools

**Context:** Your team builds a Spring AI MCP Server exposing order info to `support-assistant`. The codebase has `get_order_status`, `list_recent_orders`, `rebuild_search_index`, and `purge_expired_orders`. The Host uses `ChatClient` and MCP Client; the Server runs over STDIO in development and Streamable HTTP in deployment.

### 14.1. Requirements

**Step 1 — Classify permissions:** List tools to publish. Only `get_order_status` and (if policy permits) `list_recent_orders` belong to customer support. Rebuild/purge tools must never be exported in this MCP Server.

**Step 2 — Separate layers:** Create a dedicated `OrderReadTools` class calling `OrderQueryService`. Keep admin operations in `OrderMaintenanceService` or a separate admin app, never passing it into an MCP-facing `MethodToolCallbackProvider`.

**Step 3 — Register explicitly:** Use a single provider built from approved public objects. Never combine this provider with a separate scanner over the same methods.

**Step 4 — Intentionally trigger a duplicate:** Add a second provider publishing `order_get_status` in a test environment. Verify duplicate detection logs the exact tool name and provider sources; remove the duplicate declaration.

**Step 5 — Verify `tools/list`:** Run the Client handshake and verify every public tool has one definition, accurate schema, and neither `rebuild_search_index` nor `purge_expired_orders` appears.

**Step 6 — Verify security:** A caller unauthorized to view an order must be denied by business logic even though `order_get_status` appears in `tools/list`.

**Step 7 — Simulate SDK upgrade:** Switch config from manual registration to a dedicated annotation scanner (if supported by SDK) and prove **only one registration path remains active** before release.

### 14.2. Completion Criteria

| Criterion | Passing Evidence |
| --- | --- |
| Distinguish scans | Explains how Spring bean scanning differs from tool introspection/registration and MCP discovery. |
| Export only needed tools | Server catalog matches exact allowlist; zero admin/debug tools. |
| Avoid duplicate names | Each name has one unique handler and one schema. |
| Stable contract | Explicit tool names; schemas verified via `tools/list`. |
| Business protection | Server checks principal and per-object permissions. |
| Spring AI integration | MCP Client/`ChatClient` receives only callbacks suited to the user and session. |
| Early error detection | Misconfiguration fails validation/tests rather than overriding silently. |

## 15. Self-Check Questions

**1. Is a bean with `@Tool` guaranteed to appear in `tools/list`?**

No. An actual introspection and MCP registration pipeline is still required. Depending on SDK version, the method must be fed into a provider/handler or picked up by a dedicated scanner.

**2. Do two `ToolCallbackProvider` beans with different bean names exporting `order_get_status` cause an issue?**

Yes. MCP Clients identify tools by **tool name**, not bean name. Remove the duplicate registration path or intentionally change the contract.

**3. Why is narrowing `@ComponentScan` not always enough?**

Because an MCP scanner/adapter may inspect objects or packages in its own way, independent of Spring component scanning. Verify the actual publishing mechanism.

**4. Should `@Tool(name = "order_get_status")` be used on two Java methods with different signatures?**

No, if both are published on the same MCP Server. A tool name must identify one unambiguous contract and handler; Java method overloading does not resolve MCP name collisions.

**5. If the Host excludes `purge_expired_orders` from `ChatClient`, can the Server leave it published?**

Not in a Server serving general assistants. The Host allowlist is defense-in-depth, not a substitute for Server policy publishing only approved tools and enforcing permissions.

**6. Does `tools/list` having only one tool prove order access permissions are safe?**

No. The list only proves what contracts the Server published. Authentication, tenant/owner checks, and business execution outcomes must be tested separately.

**7. When upgrading Spring AI/MCP SDK, what is the most important scan-related test?**

Verifying the actual MCP tool catalog after handshake: accurate names/schemas/metadata, no tools outside the allowlist, no duplicate names, and calls routing to the right handlers.

---

**Takeaways:** **Spring component scanning**, **annotated method scanning**, **handler/provider registration**, and **MCP `tools/list`** are distinct layers. A secure MCP Server **explicitly publishes only permitted adapters**, keeps every **tool name unique**, rejects duplicate registrations, and tests the catalog over the real protocol. In Spring AI, `@Tool` and `ToolCallbackProvider` help construct tools, yet business authorization policies, Host allowlists, and contract verification ultimately determine which tools are used safely.

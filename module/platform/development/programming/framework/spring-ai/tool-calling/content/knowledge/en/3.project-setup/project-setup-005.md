# Organizing ChatClient, Tool Classes, and Business Services

When introducing tool calling into a Spring AI application, how you organize your code determines how controllable the system remains. `ChatClient` orchestrates conversations with the model; tool classes expose the operations the model can request; business services enforce rules and access system data. These three parts should maintain clear boundaries so authorization, transactions, testing, and business changes can still be managed just as in a standard Spring application.

In the `SPRING_AI_TOOL_CALLING` module, the goal is to allow the model to request tool invocations via `@Tool`, `ToolCallback`, input schemas, and `ToolContext`. The model only proposes a tool name and arguments. The application decides which tools are registered for each request, validates data and identity, and only then allows execution code to invoke business services.

A maintainable organization keeps conversation orchestration in the application layer, places `@Tool` methods inside thin adapters grouped by business capability, and lets services/domain logic handle the actual rules. Tool classes should not become dumping grounds for all order, payment, or customer logic; nor should `ChatClient` be called back from the very callback it is orchestrating.

## 1. Dividing responsibilities across layers

An order-lookup assistant application can divide responsibilities as follows:

| Component | Primary responsibility | Example |
|---|---|---|
| API / Controller | Receives HTTP requests, authenticates the caller, and delegates to the application service | `OrderAssistantController` |
| Application service | Orchestrates the use case, prepares prompts, trusted context, and the list of permitted tools | `OrderAssistantService` |
| ChatClient configuration | Creates and configures `ChatClient` and shared conversation defaults | `ChatClientConfiguration` |
| Tool adapter | Exposes operations via `@Tool`, describes inputs, receives `ToolContext`, and forwards requests to the service | `OrderTools` |
| Business application service | Enforces business rules, authorizes resource access, and manages transactions | `OrderQueryService` |
| Domain / Repository | Models domain rules and persists/queries data | `Order`, `OrderRepository` |

Dependencies should flow from the AI integration layer toward business services:

```mermaid
flowchart TD
    U[User] --> C[Controller]
    C --> A[Application service]
    A --> CC[ChatClient]
    CC --> M[Language model]
    M -->|Tool call| CC
    CC --> T[Tool adapter]
    T --> B[Business service]
    B --> D[Domain and repository]
    D --> DB[(Database)]
    B --> T
    T --> CC
    CC --> A
    A --> C
    C --> U
```

The diagram shows the path of a request involving a tool call. In practice, `ChatClient` sends tool definitions to the model provider; upon receiving a tool call, Spring AI's orchestration maps the tool name to a callback. The callback invokes the service, receives the result, and places it into conversation history so the model can continue generating the final answer.

AI classes should not own domain rules. If you later need to call `OrderQueryService` from a REST API, a batch job, or a message consumer, the service still works independently without initializing `ChatClient`.

## 2. Suggested package structure

For a moderately sized Spring Boot application, you can start with a structure organized by business capability:

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── api/
│   └── order/
│       ├── OrderAssistantController.java
│       └── AskOrderRequest.java
├── application/
│   └── order/
│       └── OrderAssistantService.java
├── ai/
│   ├── config/
│   │   └── ChatClientConfiguration.java
│   └── tool/
│       └── order/
│           └── OrderTools.java
└── order/
    ├── application/
    │   └── OrderQueryService.java
    ├── domain/
    │   ├── Order.java
    │   └── OrderStatus.java
    └── infrastructure/
        └── OrderRepository.java
```

This is an organizational example, not a mandatory Spring structure. Large projects can group components by feature such as `order`, `customer`, and `inventory`, with each feature having its own application, domain, and infrastructure packages. The key rule to preserve is that tool adapters belong to the AI integration layer, while services and domain classes have no dependency on Spring AI APIs.

Name tools after specific business actions, such as `getOrderStatus`, `findCustomerProfile`, or `checkProductAvailability`. Avoid creating a generic tool like `executeBusinessAction` that accepts a service name and method name from the model. The more specific the tool, the clearer its schema and the easier it is for the application to enforce permissions.

## 3. Configuring a shared ChatClient

Spring Boot auto-configuration can provide a `ChatClient.Builder` once the application declares a model provider starter. From this builder, create a `ChatClient` for application services to use:

```java
package com.example.shop.ai.config;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChatClientConfiguration {

    @Bean
    ChatClient shopChatClient(ChatClient.Builder builder) {
        return builder
                .defaultSystem("""
                        You are a store customer support assistant.
                        Only use the provided tools to look up business data.
                        Do not guess order statuses or customer data.
                        If information is missing, ask the user for clarification.
                        """)
                .build();
    }
}
```

The system prompt guides how the model communicates and uses tools. It is not a security mechanism. Even if the prompt instructs the model to only look up authorized data, the application must still verify permissions inside the service before returning data.

Keep a shared `ChatClient` for uniform conversation settings. Available tools should be registered per request in the application service. This lets an order-lookup use case expose only `OrderTools`, while an inventory-lookup use case exposes only `InventoryTools`. If a tool is registered globally by default, every flow sharing that client could unintentionally see unnecessary tool capabilities.

If the application has multiple assistant roles with different system prompts, model options, or policies, create multiple clearly named `ChatClient` beans. Do not put user data, tenant identifiers, or permissions into `defaultSystem`; those are per-request values and must be passed through trusted context.

## 4. Application service orchestrating conversation requests

The application service receives the question along with the authenticated identity from the API layer. It selects tools for the use case and supplies server-determined contextual data:

```java
package com.example.shop.application.order;

import java.util.Map;

import com.example.shop.ai.tool.order.OrderTools;
import com.example.shop.security.AuthenticatedUser;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class OrderAssistantService {

    private final ChatClient chatClient;
    private final OrderTools orderTools;

    public OrderAssistantService(
            ChatClient shopChatClient,
            OrderTools orderTools) {
        this.chatClient = shopChatClient;
        this.orderTools = orderTools;
    }

    public String ask(String question, AuthenticatedUser user) {
        Map<String, Object> trustedContext = Map.of(
                "userId", user.userId(),
                "tenantId", user.tenantId());

        return chatClient.prompt()
                .user(question)
                .toolContext(trustedContext)
                .tools(orderTools)
                .call()
                .content();
    }
}
```

`AuthenticatedUser` in the example is an application object constructed from the authenticated security principal, such as a record containing `userId` and `tenantId`. Do not extract these values from the question text or from DTOs submitted by the user. If the application is not multi-tenant, you can pass only `userId` or identifiers matching your system's policy.

`toolContext(...)` passes context to tool methods during the execution cycle. `.tools(orderTools)` registers the `@Tool` methods on that object for the current prompt. Both are scoped to the active request, avoiding storing user state in fields of singleton beans.

The application service is also the right place to apply overall timeouts, select per-use-case model options, attach correlation IDs, and handle conversation-level error states. Do not place repository query logic or order status validation directly here; that belongs in the business service.

## 5. Tool adapters acting solely as controlled forwarders

A tool adapter exposes a small operation, describes its meaning clearly, and forwards received data to a business service. Example:

```java
package com.example.shop.ai.tool.order;

import com.example.shop.order.application.OrderQueryService;
import com.example.shop.order.application.OrderStatusView;
import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.stereotype.Component;

@Component
public class OrderTools {

    private final OrderQueryService orderQueryService;

    public OrderTools(OrderQueryService orderQueryService) {
        this.orderQueryService = orderQueryService;
    }

    @Tool(description = "Look up the status of an order that the current user is permitted to view.")
    public OrderStatusView getOrderStatus(
            @ToolParam(description = "Order ID to look up") String orderId,
            ToolContext toolContext) {

        String userId = requiredContextValue(toolContext, "userId");
        String tenantId = requiredContextValue(toolContext, "tenantId");

        return orderQueryService.findVisibleStatus(orderId, userId, tenantId);
    }

    private String requiredContextValue(ToolContext toolContext, String key) {
        Object value = toolContext.getContext().get(key);
        if (!(value instanceof String text) || text.isBlank()) {
            throw new AccessDeniedException("Missing required authentication context.");
        }
        return text;
    }
}
```

Key points in the example:

- `@Tool` describes the tool so Spring AI can generate the tool definition.
- `@ToolParam` helps the model understand the meaning of `orderId`.
- `ToolContext` receives `userId` and `tenantId` supplied by the application service. This is not a parameter the model is allowed to specify on its own.
- The tool adapter does not access the repository and does not decide on its own whether an order belongs to a user. It delegates the request to the service responsible for business logic.
- Values in `ToolContext` still must be validated before use. If context is missing, the callback must refuse execution.

Tool adapters should generally be stateless beans. Do not store `currentUserId`, `currentTenantId`, the current question, or tool arguments in component fields, because Spring beans are typically shared concurrently across many requests. Pass data via method parameters or per-call context.

## 6. Business services holding rules and access control

A business service does not need to know whether a request comes from REST, a batch job, or tool calling. It accepts explicit inputs, checks permissions on the resource, and returns a data type the caller is permitted to use:

```java
package com.example.shop.order.application;

import com.example.shop.order.infrastructure.OrderRepository;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderQueryService {

    private final OrderRepository orderRepository;

    public OrderQueryService(OrderRepository orderRepository) {
        this.orderRepository = orderRepository;
    }

    @Transactional(readOnly = true)
    public OrderStatusView findVisibleStatus(
            String orderId,
            String userId,
            String tenantId) {

        return orderRepository
                .findStatusVisibleTo(orderId, userId, tenantId)
                .orElseThrow(() -> new OrderNotFoundException(orderId));
    }
}
```

`findStatusVisibleTo` is an illustrative repository method: queries should be scoped by order ID, user, and tenant within the same access boundary. Do not query an order solely by `orderId` and then assume that because the model picked the ID, the user is authorized to view it.

The return value should be a DTO restricting data to what is needed:

```java
package com.example.shop.order.application;

public record OrderStatusView(
        String orderId,
        String status,
        String carrier,
        String estimatedDelivery) {
}
```

Do not return JPA entities or large internal objects directly to the model. A narrow DTO controls which fields enter the prompt, reduces the risk of leaking sensitive information, and avoids coupling to persistence structure.

For write operations, the business service must still verify current state, execution permissions, state-transition preconditions, and transactions. A tool adapter may request an order cancellation, but the service decides whether that order is eligible for cancellation. If an operation has major side effects, the application needs a dedicated confirmation flow and server-managed idempotency keys.

## 7. Controller handling only HTTP communication

The controller extracts the authenticated principal, performs basic request validation, and invokes the application service. The example below illustrates the boundary; `AuthenticatedUser` types and principal conversion depend on your project's security setup:

```java
@RestController
@RequestMapping("/api/order-assistant")
public class OrderAssistantController {

    private final OrderAssistantService assistantService;

    public OrderAssistantController(OrderAssistantService assistantService) {
        this.assistantService = assistantService;
    }

    @PostMapping
    public AskOrderResponse ask(
            @RequestBody AskOrderRequest request,
            @AuthenticationPrincipal AuthenticatedUser user) {

        String answer = assistantService.ask(request.question(), user);
        return new AskOrderResponse(answer);
    }
}

public record AskOrderRequest(String question) {}

public record AskOrderResponse(String answer) {}
```

In a real application, validate that `question` is non-empty, enforce length limits, apply rate limiting, and handle errors at the HTTP layer. The controller should not build tool schemas, parse tool call JSON, or call `OrderRepository` directly.

## 8. Choosing the right tool registration approach

Spring AI supports declaring tools with `@Tool` and creating callbacks programmatically. For a stable set of tools, objects with `@Tool` methods are usually clean and easy to maintain:

```java
return chatClient.prompt()
        .user(question)
        .tools(orderTools)
        .call()
        .content();
```

When dynamic callback configuration is needed, the application can construct `ToolCallback` instances from functions or methods and register the matching callbacks for the request. `ToolCallbackProvider` is useful when packaging and providing a group of callbacks by feature or configuration. Whichever approach you use, the application service must still decide which callbacks are allowed in each prompt.

Do not create one giant tool list and send it with every request. Split tools by capability: `OrderTools`, `CustomerTools`, `InventoryTools`, `ShippingTools`. If a use case needs multiple groups, the application service can register just those groups. Tool descriptions should avoid duplicate names and overlapping functionality that make it hard for the model to choose.

For sensitive tools, separate read and write privileges. For example, `getOrderStatus` only reads data; `requestOrderCancellation` requires the service to check state and cancellation eligibility. Do not combine lookups, updates, and deletes into a single generic callback.

## 9. Keeping data request-scoped and protecting security boundaries

A solid design distinguishes data proposed by the model from data determined by the server:

| Data | Source | Where handled |
|---|---|---|
| `orderId` | Tool call argument generated by the model | Tool adapter checks format; business service verifies resource and permissions |
| `userId` | Authenticated principal | Application service puts it in `ToolContext`; business service uses it to scope queries |
| `tenantId` | Server-side session or security context | Application service puts it in `ToolContext`; service enforces tenant scope |
| Roles / permissions | Authentication and authorization system | Security layer and business service verify per action |
| Conversation question | User | Application service bounds size and places into the prompt |

Several principles to maintain:

1. Only pass necessary tools into the current prompt. The list of tool callbacks is part of the permission surface the model can request.
2. Never accept `userId`, `tenantId`, `role`, or `isAdmin` from model-generated tool arguments.
3. Enforce authorization inside the service on the specific resource. Hiding a tool from the prompt does not replace authorization.
4. Do not return secrets, access tokens, internal entities, or unnecessary personal data in tool results.
5. Keep callbacks stateless; context must belong strictly to the active request.
6. Set timeouts, result size limits, and budgets for the entire conversation loop.

The content of a tool result is fed back into the prompt on the next turn. Therefore, data from databases, external systems, and error messages must also be treated as untrusted input to the model. Never allow a stored data field to turn into an instruction controlling tools.

## 10. Avoiding hard-to-maintain organizational patterns

| Unsuitable pattern | Problem | Recommended pattern |
|---|---|---|
| Controller calls `ChatModel` directly, parses tool call JSON, and accesses repositories | HTTP, model protocol, and business logic are mixed in one class | Controller → application service → ChatClient / tool adapter → business service |
| Tool class contains all queries and business rules | Logic is hard to reuse and hard to test outside AI | Tool adapter calls business service |
| Business service depends on `ChatClient` | Business logic becomes coupled to AI technology and risks circular dependencies | Let application service orchestrate ChatClient; keep domain services independent |
| Tool bean stores the current user in a field | Concurrent requests can mix up identities | Pass `ToolContext` per invocation |
| Every prompt receives all callbacks | Model can request operations outside the use case | Register tools per request and role |
| Returning JPA entities as tool results | Exposes unnecessary fields and couples to persistence | Return narrow, structured DTOs |
| Checking permissions only in prompts or tool descriptions | Prompts are not a security boundary | Check permissions inside business services |
| Using a single `executeAnything` callback | Broad schema, hard to allowlist, and hard to audit | Small tools scoped to specific business actions |

## 11. Testing across each boundary

Do not test solely by sending questions to a live model. Each layer has its own responsibility and should be tested at the appropriate level.

| Scope | What to verify |
|---|---|
| `OrderQueryService` | Returns accurate data; blocks access to orders of other users or tenants; enforces state rules |
| `OrderTools` | Tool name and description are accurate; accepts `orderId`; reads user/tenant from `ToolContext`; delegates to the right service |
| `OrderAssistantService` | Registers the right tool group; passes context from the principal; builds prompts and handles conversation results |
| `ChatClientConfiguration` | Bean initializes with the expected model provider and system prompt |
| Controller | Authentication, request validation, status codes, and response format |
| Integration flow | Mock model emits tool call; callback executes; result returns to the model; final answer is returned |

Important security test cases:

- User A requests an order ID belonging to User B: the service denies access or returns a result without leaking the resource's existence.
- The model injects a fake `tenantId` or `userId` in arguments: the schema does not declare those fields and the service never uses them as identity.
- `ToolContext` is missing `userId` or `tenantId`: the tool refuses execution.
- The callback encounters a business error: the application does not fabricate a successful answer.
- Two concurrent requests from two users: context does not bleed across calls.
- A write tool is retried after a timeout: idempotency prevents duplicate side effects.

In integration tests, you can replace the live model with a fake or mock model compatible with your Spring AI version. What needs verification is the message and callback loop, not the linguistic quality of a particular model. Live-model tests should be used separately to evaluate whether the model selects the right tools and produces arguments matching the descriptions.

## 12. Checklist before putting the structure into production

Before finalizing the integration, check:

- `ChatClient` is configured as a Spring bean and contains no per-request user data.
- The application service is where tool groups are selected and `ToolContext` from the authenticated identity is passed.
- Tool adapters have narrow names, descriptions, and schemas; they contain no persistence logic or complex domain rules.
- Business services are independent of Spring AI and enforce authorization and transactions at the proper boundary.
- Tool results are minimal DTOs, returning no entities or sensitive data.
- Tool beans hold no request state in fields.
- Read and write tools are separated; critical actions have confirmation and idempotency.
- Tests cover permissions, tenants, errors, concurrent requests, and the tool calling loop.

When `ChatClient`, tool adapters, and business services are organized around these responsibilities, Spring AI becomes the conversational interface to your system. The model can choose an action and supply input arguments; the application retains control over execution, while business services protect system data and consistency.

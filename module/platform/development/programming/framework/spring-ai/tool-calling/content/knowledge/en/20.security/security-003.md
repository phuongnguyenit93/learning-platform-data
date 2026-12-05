# Building Per-Request and Role-Based Tool Allowlists

In Spring AI, the language model is allowed to **propose** a tool call, while the application decides which tools are exposed, executed, and authorized to access which resources. If an application always passes every `@Tool`, `ToolCallback`, and MCP tool into `ChatClient`, a user only has to ask a question for the model to request a capability that does not match their role. A prompt saying "do not call administrative tools" is not an authorization control.

The solution is to build a **per-request tool allowlist**: after authenticating the user, the application evaluates roles, authorities, tenant, task type, and risk conditions to select the minimal set of `ToolCallback` instances needed. Only this set is passed to `ChatClient`. When a callback runs, the service still enforces authorization on the **specific resource**, because permission to see a tool name does not mean permission to read every record that tool can query.

This lesson focuses on Spring AI 2.0.1+ and the 2.1 API, while noting differences from 1.x. Examples use Spring Security, `@Tool`, `ToolCallbacks`, `ToolContext`, and `ToolCallingChatOptions`, suited to integrating AI safely with business services.

## Two Irreplaceable Control Layers

A sound architecture separates two questions:

1. **Tool exposure:** For this user, in this request, **which tools** may the model see and propose?
2. **Tool execution authorization:** Once a tool is selected, is this user allowed to perform **that action on that specific resource, state, and tenant**?

| Layer | Timing | What to check | Example |
| --- | --- | --- | --- |
| Request authentication | Before building the prompt | Identity, login session/token, verified tenant | Principal belongs to Tenant A. |
| Allowlist selection | Before sending tool definitions to the model | Roles, authorities, feature flags, policies, strong authentication conditions | Expose only `local_orders_find`; do not expose `payments_refund`. |
| Tool invocation control | When the model returns a tool call | Whether tool name is in the allowed set, approval if required | Do not resolve unknown tools from the application-wide registry. |
| Service authorization | Immediately before side effects or data reads | Runtime permissions, owner/resource ACL, tenant filter, business invariants | Read order A-100 only if the subject has permission on A-100. |
| Result handling | Before sending back to the model | Allowed data disclosure, PII, result size | Return shipping status, omit internal notes. |

**Hiding tools** reduces the attack surface and selection noise, but it is not the sole security layer. If callbacks are invoked directly from other code, background workers, or an MCP endpoint, the service must still reject unauthorized operations.

## Per-Request Tool Selection Flow

```mermaid
flowchart TD
    A[HTTP request] --> B[Spring Security authentication]
    B --> C[Verified principal and tenant]
    C --> D[Policy: role + authority + context]
    D --> E[Select allowed capabilities]
    E --> F[ToolCatalog: map capabilities to ToolCallback]
    F --> G[Check duplicate names and empty list]
    G --> H[ChatClient.prompt.tools allowlist]
    H --> I[Model requests tool call]
    I --> J[ToolCallingManager finds callback in request]
    J --> K[Service checks resource-level permission]
    K --> L[Read/write tenant-scoped repository]
    L --> M[Minimal DTO returned to model]
```

The model only sees the names, descriptions, and input schemas of the selected tools. It **must never** pick a user's role, fill in `tenantId` to switch tenants, or ask the application to escalate privileges. Model-generated tool arguments are always untrusted data, even when schema-valid.

## Roles, Authorities, and Capabilities Serve Different Purposes

In Spring Security, a role typically represents a responsibility group (`ROLE_SUPPORT`, `ROLE_FINANCE`), whereas an authority represents a specific permission (`ORDER_READ`, `REFUND_REQUEST`). A capability is an AI feature group the application wants to expose; one capability may be backed by one or more `ToolCallback` instances.

Example order-support system:

| Role / condition | Allowed capabilities to expose | Not exposed automatically |
| --- | --- | --- |
| `ROLE_VIEWER` + `ORDER_READ` | `ORDER_READ` | Order cancellation, refunds, admin tools. |
| `ROLE_SUPPORT` + `ORDER_READ` | `ORDER_READ`, `INVENTORY_READ` if matching authority is held | Direct refunds. |
| `ROLE_OPERATIONS` + `ORDER_CANCEL_REQUEST` | Create cancellation requests | Cancelling shipped orders, invalid-state operations. |
| `ROLE_FINANCE` + `REFUND_REQUEST` + strong authentication | Create refund requests if feature is enabled | Unapproved refunds or refunds for another tenant. |
| Incompletely authenticated user | Expose no tools accessing private data | Any tool reading/writing protected resources. |

In this matrix, **roles and authorities are combined**, never treating a role alone as sufficient proof for every action. Authority names carry business meaning; for example, `ORDER_CANCEL_REQUEST` only grants permission to **create a request**. Actually executing a cancellation still depends on order permissions, shipping status, approval, and workflow rules.

In Spring Security, `hasRole("SUPPORT")` typically maps to authority `ROLE_SUPPORT`, whereas `hasAuthority("ORDER_READ")` matches the exact authority string. This convention must stay consistent across JWT mapping, policy services, method security, and tests; never inject roles self-declared by the model or request body into the authorities list.

## Designing a Capability Registry Independent of Model Output

Rather than looking up tools by names guessed by the model, the application should define a catalog with an explicit source of truth. Capability names are code-controlled enums, while each actual `ToolCallback` has a stable, unique `ToolDefinition.name()`.

```java
public enum ToolCapability {
    ORDER_READ,
    INVENTORY_READ,
    ORDER_CANCEL_REQUEST,
    REFUND_REQUEST
}
```

A request context type can hold verified identity information:

```java
import java.util.Objects;
import java.util.Set;

public record ActorScope(
        String subjectId,
        String tenantId,
        Set<String> authorities,
        boolean strongAuthentication) {

    public ActorScope {
        Objects.requireNonNull(subjectId);
        Objects.requireNonNull(tenantId);
        authorities = Set.copyOf(Objects.requireNonNull(authorities));
        if (subjectId.isBlank() || tenantId.isBlank()) {
            throw new IllegalArgumentException("Missing verified identity or tenant");
        }
    }

    public boolean has(String authority) {
        return this.authorities.contains(authority);
    }
}
```

`ActorScope` must never be deserialized from user-submitted JSON or extracted from prompt text. The controller/authentication layer creates it after verifying the token, session state, tenant membership, and strong authentication method. `strongAuthentication` is a server-side conclusion, not a client-declared `mfa=true` flag.

### Policy from Authorities and Business Conditions

```java
import java.util.EnumSet;
import java.util.Set;
import org.springframework.stereotype.Service;

@Service
public class ToolExposurePolicy {

    private final TenantFeatureFlags featureFlags;

    public ToolExposurePolicy(TenantFeatureFlags featureFlags) {
        this.featureFlags = featureFlags;
    }

    public Set<ToolCapability> allowedCapabilities(ActorScope actor) {
        EnumSet<ToolCapability> allowed = EnumSet.noneOf(ToolCapability.class);

        if (actor.has("ORDER_READ")) {
            allowed.add(ToolCapability.ORDER_READ);
        }

        if (actor.has("INVENTORY_READ")) {
            allowed.add(ToolCapability.INVENTORY_READ);
        }

        if (actor.has("ROLE_OPERATIONS") && actor.has("ORDER_CANCEL_REQUEST")) {
            allowed.add(ToolCapability.ORDER_CANCEL_REQUEST);
        }

        if (actor.has("ROLE_FINANCE")
                && actor.has("REFUND_REQUEST")
                && actor.strongAuthentication()
                && this.featureFlags.isEnabled(actor.tenantId(), "refund-workflow")) {
            allowed.add(ToolCapability.REFUND_REQUEST);
        }

        return Set.copyOf(allowed);
    }
}
```

`TenantFeatureFlags` is an application-implemented service checking whether a feature is enabled for a tenant. Policy should default to returning an **empty set** if permissions are missing, membership is invalid, or policy evaluation fails. Never fall back to exposing all tools when the feature-flag or policy service times out.

Roles are only one input. Additional ABAC conditions may include the active tenant, request type, highly sensitive data flags, operating region, risk score, time window, authentication state, and quotas. However, do not push per-resource checks into exposure and assume that suffices; `orderId` may only appear after the model generates arguments.

## ToolCatalog: Mapping Capabilities to Controlled Callbacks

To avoid mutating the tool list per request, maintain a shared **immutable** catalog. Only the **selected subset** differs across requests.

```java
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.springframework.ai.model.tool.ToolCallingChatOptions;
import org.springframework.ai.tool.ToolCallback;

public final class ToolCatalog {

    private final Map<ToolCapability, List<ToolCallback>> byCapability;

    public ToolCatalog(Map<ToolCapability, List<ToolCallback>> definitions) {
        EnumMap<ToolCapability, List<ToolCallback>> copy =
                new EnumMap<>(ToolCapability.class);

        definitions.forEach((capability, callbacks) ->
                copy.put(capability, List.copyOf(callbacks)));

        this.byCapability = Map.copyOf(copy);

        // Validate every tool in the catalog at construction time.
        ToolCallingChatOptions.validateToolCallbacks(
                this.byCapability.values().stream().flatMap(List::stream).toList());
    }

    public List<ToolCallback> select(Set<ToolCapability> capabilities) {
        List<ToolCallback> result = new ArrayList<>();

        // Fixed enum order keeps tool names/schemas stable across requests.
        for (ToolCapability capability : ToolCapability.values()) {
            if (capabilities.contains(capability)) {
                result.addAll(this.byCapability.getOrDefault(capability, List.of()));
            }
        }

        ToolCallingChatOptions.validateToolCallbacks(result);
        return List.copyOf(result);
    }
}
```

Validation rejects cases where two callbacks from different capabilities share the same `ToolDefinition.name()`. This must be caught at startup before real requests can pick the wrong tool. Never resolve collisions by silently keeping the first callback encountered.

Register the catalog using POJOs containing `@Tool` methods:

```java
import java.util.Arrays;
import java.util.Map;

import org.springframework.ai.support.ToolCallbacks;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ToolCatalogConfiguration {

    @Bean
    ToolCatalog toolCatalog(
            OrderReadTools orderReadTools,
            InventoryReadTools inventoryReadTools,
            CancelRequestTools cancelRequestTools,
            RefundRequestTools refundRequestTools) {

        return new ToolCatalog(Map.of(
                ToolCapability.ORDER_READ,
                Arrays.asList(ToolCallbacks.from(orderReadTools)),
                ToolCapability.INVENTORY_READ,
                Arrays.asList(ToolCallbacks.from(inventoryReadTools)),
                ToolCapability.ORDER_CANCEL_REQUEST,
                Arrays.asList(ToolCallbacks.from(cancelRequestTools)),
                ToolCapability.REFUND_REQUEST,
                Arrays.asList(ToolCallbacks.from(refundRequestTools))));
    }
}
```

In this example, each bean (`OrderReadTools`, `InventoryReadTools`, `CancelRequestTools`, and `RefundRequestTools`) contains only methods belonging to **a single capability**. If a single bean contains methods at different privilege levels, do not put all callbacks from that bean into the same capability; split the bean or register individual `ToolCallback`s explicitly. `ToolCallbacks.from(...)` scans `@Tool`-annotated methods and does not infer required roles.

`ToolCatalog` holds only metadata and callback objects. Never store a user's `ActorScope`, `Authentication`, or `ToolContext` in a field of the singleton catalog; doing so would let concurrent requests mix up identities.

## Passing the Allowlist Only at ChatClient Call Time

Create a shared `ChatClient` **without configuring privileged default tools**:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class AssistantChatConfiguration {

    @Bean
    ChatClient authorizedChatClient(ChatClient.Builder builder) {
        return builder.build();
    }
}
```

On each request, policy selects capabilities and the catalog returns the matching callbacks:

```java
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.stereotype.Service;

@Service
public class AuthorizedAssistantService {

    private final ChatClient chatClient;
    private final ToolExposurePolicy exposurePolicy;
    private final ToolCatalog toolCatalog;

    public AuthorizedAssistantService(
            ChatClient chatClient,
            ToolExposurePolicy exposurePolicy,
            ToolCatalog toolCatalog) {
        this.chatClient = chatClient;
        this.exposurePolicy = exposurePolicy;
        this.toolCatalog = toolCatalog;
    }

    public String answer(ActorScope actor, String question) {
        Set<ToolCapability> capabilities =
                this.exposurePolicy.allowedCapabilities(actor);
        List<ToolCallback> allowedTools = this.toolCatalog.select(capabilities);

        return this.chatClient.prompt()
                .user(question)
                .tools(allowedTools)
                .toolContext(Map.of(
                        "subjectId", actor.subjectId(),
                        "tenantId", actor.tenantId()))
                .call()
                .content();
    }
}
```

`.tools(allowedTools)` supplies tools **for a single request**, without mutating the singleton `ChatClient`. Two concurrent requests with different roles receive separate callback lists. If `allowedTools` is empty, the request can still receive a text response, with zero business tools available to execute.

In Spring AI 2.x, `ChatClient` automatically registers `ToolCallingAdvisor` for the tool calling loop. `ToolCallingManager` executes callbacks from the list supplied for the request; granular authorization in services remains mandatory. When constructing a custom `ToolCallingManager`, keep resolver fallback disabled as described later.

### Deriving ActorScope from Spring Security, Never from the Question

An HTTP endpoint may receive a user-selected tenant in the URL, yet it must **verify membership** before using it:

```java
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/tenants/{tenantId}/assistant")
public class AssistantController {

    private final TenantMembershipService membershipService;
    private final ActorScopeFactory actorScopeFactory;
    private final AuthorizedAssistantService assistantService;

    public AssistantController(
            TenantMembershipService membershipService,
            ActorScopeFactory actorScopeFactory,
            AuthorizedAssistantService assistantService) {
        this.membershipService = membershipService;
        this.actorScopeFactory = actorScopeFactory;
        this.assistantService = assistantService;
    }

    @PostMapping
    public String ask(
            Authentication authentication,
            @PathVariable String tenantId,
            @RequestBody AssistantRequest request) {

        this.membershipService.requireMember(authentication, tenantId);
        ActorScope actor = this.actorScopeFactory.fromVerifiedAuthentication(
                authentication, tenantId);

        return this.assistantService.answer(actor, request.message());
    }
}
```

This code uses application-defined business interfaces `TenantMembershipService`, `ActorScopeFactory`, and the `AssistantRequest` record. `ActorScopeFactory` reads authorities from `Authentication.getAuthorities()`, reads strong authentication status from a verified mechanism, and may check whether the account is disabled. Never trust `roles`, `authorities`, `tenantId`, or `mfa` sent by the user in the JSON body.

If the request carries a tenant ID in the path, the path is only a **selection**; deciding whether the user is permitted to access that tenant belongs to the server. In a multi-tenant system, even a user holding `ROLE_FINANCE` in Tenant A does not automatically gain refund rights in Tenant B.

## Reauthorizing Again When Callbacks Execute

Suppose a user is allowed to see the `local_orders_find` tool. That does not mean they are allowed to read every `orderId` passed by the model. The callback must pull `tenantId` and `subjectId` from trusted context and call a service enforcing real authorization.

```java
import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class OrderReadTools {

    private final OrderService orderService;

    public OrderReadTools(OrderService orderService) {
        this.orderService = orderService;
    }

    @Tool(name = "local_orders_find",
          description = "Look up the status of an order within permitted scope")
    public OrderSummary findOrder(
            @ToolParam(description = "Order ID") String orderId,
            ToolContext toolContext) {

        String subjectId = requireString(toolContext, "subjectId");
        String tenantId = requireString(toolContext, "tenantId");

        return this.orderService.findAuthorized(subjectId, tenantId, orderId);
    }

    private static String requireString(ToolContext context, String key) {
        if (context == null || context.getContext() == null) {
            throw new IllegalStateException("Missing verified ToolContext");
        }
        Object value = context.getContext().get(key);
        if (!(value instanceof String text) || text.isBlank()) {
            throw new IllegalStateException("Missing required context: " + key);
        }
        return text;
    }
}
```

`ToolContext` **is not included in the JSON Schema seen by the model**. Still, it is only trustworthy when built by the application from a verified principal; if an internal caller injects a fake `subjectId`/`tenantId`, the context itself does not stop impersonation. Public APIs and workers must enforce authentication/authorization at their own boundaries, and services should verify identity/membership using a trusted mechanism.

The service checks permissions and a tenant-scoped repository right before returning data:

```java
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final OrderAuthorizationService authorizationService;
    private final OrderRepository orderRepository;

    public OrderService(
            OrderAuthorizationService authorizationService,
            OrderRepository orderRepository) {
        this.authorizationService = authorizationService;
        this.orderRepository = orderRepository;
    }

    public OrderSummary findAuthorized(
            String subjectId,
            String tenantId,
            String orderId) {

        this.authorizationService.requireCanRead(subjectId, tenantId, orderId);

        return this.orderRepository.findSummaryByTenantIdAndOrderId(tenantId, orderId)
                .orElseThrow(() -> new OrderNotFoundException(orderId));
    }
}
```

`OrderAuthorizationService` and `OrderRepository` are application-defined components. The check must evaluate current permissions, owner/order ACL, and tenant; repository queries must still **filter by tenant inside the query**, rather than filtering results after reading. When unauthorized, deny or return not-found according to a policy that avoids leaking resource existence.

If using Spring Security Method Security, you can enable `@EnableMethodSecurity` and place `@PreAuthorize` on the **service bean**:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.stereotype.Service;

@EnableMethodSecurity
@Configuration
class MethodSecurityConfiguration {
}

@Service
class SecuredOrderLookupService {

    private final OrderRepository orderRepository;

    SecuredOrderLookupService(OrderRepository orderRepository) {
        this.orderRepository = orderRepository;
    }

    @PreAuthorize("hasAuthority('ORDER_READ') and "
            + "@tenantAuthorization.canRead(authentication, #tenantId, #orderId)")
    public OrderSummary findOrderForTenant(String tenantId, String orderId) {
        return this.orderRepository.findSummaryByTenantIdAndOrderId(tenantId, orderId)
                .orElseThrow(() -> new OrderNotFoundException(orderId));
    }
}
```

This is an alternative to the explicit `OrderAuthorizationService` check in the previous example; both are not required on the same class. `tenantAuthorization` is an application-defined Spring bean. The method must be invoked through a Spring proxy; when running off HTTP threads, propagate/restore `SecurityContext` properly. SpEL parameter names require Java parameter metadata (`-parameters`) or positional `#p0`, `#p1`. For asynchronous workers, it is often cleaner for the service to take an explicitly re-verified security principal/authorization context rather than relying on thread-locals.

### Roles Can Change Between Selection and Execution

The model may spend time reasoning or invoke multiple tools. Meanwhile, the user's permissions may be revoked, the tenant may be locked, or the order state may change. This is a **time-of-check/time-of-use (TOCTOU)** issue:

- Tool selection uses permissions at request creation time to restrict the list visible to the model.
- Execution must **recheck** resource permissions and invariants right before side effects.
- For actions requiring confirmation, approval must bind to the exact operation/arguments and remain valid at execution time.
- If a workflow executes via a queue minutes later, the worker must re-read the subject's permissions/delegation state or rely on a bounded, scoped, revocable capability token.

Never cache `isAdmin=true` from one chat turn and reuse it indefinitely across future tool calls.

## Preventing `defaultTools` from Defeating the Allowlist

In Spring AI 2.x, request-level `.tools(...)` **adds to** `ChatClient`'s `.defaultTools(...)` instead of replacing them. Therefore, the following configuration is **unsafe** if multiple roles share the client:

```java
// DO NOT use for a multi-role client:
ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultTools(refundTools, adminTools)
        .build();

chatClient.prompt()
        .user(question)
        .tools(orderReadTools) // Does not remove refundTools and adminTools!
        .call();
```

This is an easy mistake when developers assume `tools(orderReadTools)` replaces defaults. The model can still see `refundTools` and `adminTools` from the defaults. For a shared multi-role client, keep the **default tool set empty** or include only truly public capabilities safe for every principal. Sensitive tools must be selected per request.

Other sources can quietly expand the tool list:

| Source | Risk | Control |
| --- | --- | --- |
| `ChatClient.defaultTools(...)` | Tools appear on every request | Never put privileged tools in defaults. |
| `ChatClient.prompt().tools(...)` | Caller accidentally passes an entire bean/provider | Pass only callbacks after policy filtering. |
| `ToolCallingChatOptions.toolCallbacks(...)` | Tool set may be configured separately at the `ChatModel` layer | Verify runtime vs. request options precedence; validate final list. |
| Application-wide `ToolCallback` beans | Resolver may look them up by name | Keep fallback resolution off or restrict the resolver. |
| `ToolCallbackProvider` / MCP provider | May expose more tools than intended | Filter globally with an MCP filter, then filter per request. |
| Dynamic tool-search advisors | May alter the tool set on later iterations | Allow searching only within the request/session's authorized catalog. |

Even if the application maintains a separate `ChatClient` per workflow/role, re-evaluate tool exposure when roles change across calls. Bean names or client names are not authorization checks.

## Controlling ToolCallbackResolver and Fallback

`ToolCallbackResolver` resolves callbacks by name. In Spring AI 2.x, `ToolCallback` beans may be registered with an application-wide resolver. When enabled, if the model calls a tool name **not present in the request's attached callbacks**, fallback resolution can find and run that tool anyway.

Starting with **Spring AI 2.0.1**, this fallback mode is **disabled by default**. Keep the configuration explicit:

```yaml
spring:
  ai:
    tools:
      resolution:
        fallback:
          enabled: false
```

For a custom `ToolCallingManager` in 2.0.1+, also keep `.resolutionFallbackEnabled(false)` if that version's builder provides the corresponding API:

```java
ToolCallingManager manager = ToolCallingManager.builder()
        .resolutionFallbackEnabled(false)
        .build();
```

When fallback is disabled, a tool omitted from the request that the model requests will not be executed by the application-wide resolver. `ToolCallingManager` typically reports a missing callback, e.g. `IllegalStateException: No ToolCallback found for tool name`.

**Never enable fallback just to fix an improperly registered tool.** Setting `enabled: true` allows any resolver-known tool to run even if it was withheld from the request's tool list. That breaks the allowlist guarantee and is especially dangerous for deletion, payment, or administrative tools.

In Spring AI 1.x and 2.0.0, resolution mechanics and defaults differ; do not blindly apply 2.0.1 assumptions to older projects. Inspect the actual manager/resolver behavior and either upgrade or add a pre-execution tool check.

### Direct `ChatModel` Usage Requires Explicit Validation

When calling `ChatModel.call()` directly or managing your own tool loop, `ChatClient` does not merge or validate the list. Validate uniqueness and keep the callback set properly scoped:

```java
List<ToolCallback> allowed = toolCatalog.select(
        exposurePolicy.allowedCapabilities(actor));

ToolCallingChatOptions.validateToolCallbacks(allowed);

ToolCallingChatOptions options = ToolCallingChatOptions.builder()
        .toolCallbacks(allowed)
        .toolContext(Map.of("subjectId", actor.subjectId(), "tenantId", actor.tenantId()))
        .build();

ChatResponse response = chatModel.call(new Prompt(question, options));
```

This snippet illustrates the Spring AI 2.x low-level API, requiring the corresponding imports for `ToolCallingChatOptions`, `ChatResponse`, `Prompt`, `Map`, and `List`. From 2.0 onward, `ChatModel` returns raw tool call responses; the application orchestrates inspecting the response and invoking `ToolCallingManager`. Keep the same allowlist and fallback disabled across every iteration—never swap in the full catalog if the model asks for an unfamiliar name.

## Integrating MCP Tools: Filter by Role While Still Enforcing on the Server

Remote MCP tools also surface as `ToolCallback` instances. You can build an allowlist using prefixed callback names and user permissions:

```java
import java.util.Arrays;
import java.util.List;
import org.springframework.ai.mcp.SyncMcpToolCallbackProvider;
import org.springframework.ai.tool.ToolCallback;

public List<ToolCallback> allowedMcpTools(
        ActorScope actor, SyncMcpToolCallbackProvider mcpProvider) {

    return Arrays.stream(mcpProvider.getToolCallbacks())
            .filter(callback -> {
                String name = callback.getToolDefinition().name();
                return switch (name) {
                    case "mcp_crm_customer_search" -> actor.has("CUSTOMER_READ");
                    case "mcp_inventory_stock_check" -> actor.has("INVENTORY_READ");
                    default -> false;
                };
            })
            .toList();
}
```

This example exposes only two read-only capabilities with stably namespaced names. Never enable `mcp_payments_refund`, `mcp_admin_execute`, or newly added MCP tools via an "allow all" policy. After combining local and remote callbacks, call `ToolCallingChatOptions.validateToolCallbacks(...)` to prevent name collisions.

Distinguish two types of filters:

- `McpToolFilter` (and `McpModernToolFilter` for matching modern connections) is used by Spring AI to filter tools **by connection/tool metadata**, typically as an application-wide policy. It does not automatically carry per-request principals.
- The `ActorScope`-based filter above runs **per request** to pick which callbacks the user may see. Never store the current user's permissions in a mutable field on a singleton MCP provider.

### Identity Caveats in Shared MCP Sessions

According to the MCP Client Starter documentation, client beans may maintain a **shared MCP session** across callers. `tools/list` may run when the connection is established, whereas subsequent tool calls execute on behalf of different principals. If the MCP server authorizes solely by session or privileged connection credentials, client-side name filtering will not prevent cross-user data reads.

For multi-tenant MCP:

1. Connect only to trusted MCP servers with proper transport authentication and TLS.
2. Propagate user/tenant identity via verified transport-level delegation or an appropriate delegation token, never from model arguments.
3. The MCP server must authorize each `tools/call` and resource directly, rather than trusting client-filtered tool names.
4. If `tools/list` varies per user, design client/transport scoping properly; never cache one user's listing for another user.
5. Avoid using a shared full-privilege credential on behalf of users unless the target service independently enforces per-user permissions.

**Important note on `ToolContext`:** even though `ToolContext` is not sent to the model as JSON arguments, by default Spring AI MCP Client can **convert non-null context entries into `_meta` sent to the MCP server** via `ToolContextToMcpMetaConverter`. Therefore, never place API keys, cookies, raw tokens, or private data into `ToolContext` assuming it stays strictly inside the JVM.

If the MCP server must not receive any context metadata, configure:

```java
import org.springframework.ai.mcp.ToolContextToMcpMetaConverter;
import org.springframework.context.annotation.Bean;

@Bean
ToolContextToMcpMetaConverter toolContextToMcpMetaConverter() {
    return ToolContextToMcpMetaConverter.noOp();
}
```

If an MCP server requires specific fields, use a custom converter that **allowlists only the required keys** instead of forwarding the entire map. Because disabling it applies application-wide to the MCP callback converter, verify that other integrations expecting metadata still meet policy.

## Approval for Tools with Side Effects

Letting a user **see** the `orders_cancel_request` tool does not mean letting the model cancel orders autonomously. For sensitive actions, separate:

| Stage | Outcome |
| --- | --- |
| Allowlist selection | Role/authority allows exposing the request-creation tool. |
| Argument validation | Order ID, amount, and action type satisfy schema and business rules. |
| Service authorization | User has permission on the order/transaction and tenant; state allows it. |
| Approval/confirmation | An authorized person confirms the exact operation and parameters. |
| Durable execution | Generate operation ID, idempotency key, audit entry, and persist outcome. |

From Spring AI **2.1.0**, `@Tool` supports `requiresConfirmation = true` for calls needing confirmation, and `ToolCallingManager` supports `ToolCallConfirmationPolicy`. Example:

```java
@Tool(
        name = "local_orders_cancel_request",
        description = "Create an authorized order cancellation request",
        requiresConfirmation = true)
public CancelRequestResult requestCancel(
        @ToolParam(description = "Order ID") String orderId,
        ToolContext context) {
    // Runs only after authorization/approval per the application contract.
    return cancelWorkflowService.submitAuthorized(context, orderId);
}
```

Confirmation pauses the tool loop so the application can collect a decision and resume; it **does not** replace service-level authorization checks. If you are on Spring AI 1.x/2.0 or need approvals to survive restarts, build the approval workflow in the application layer rather than relying on an unsupported attribute.

If the user changes their mind, the order state changes, or permissions are revoked while waiting for approval, recheck right before execution. Never reuse an old confirmation for an action with different arguments.

## Dynamic Tool Discovery Must Scope the Catalog Up Front

If an application has dozens or hundreds of tools, Spring AI 2.1 offers `ToolSearchToolCallingAdvisor` so the model discovers tools by capability instead of receiving all descriptions upfront. This saves tokens, but **does not create a security boundary on its own**.

Rules for tool search:

- Index only from the callback set **already authorized** for that request/session.
- Never allow an out-of-allowlist search tool to return descriptions of admin tools or another tenant's tools.
- If the index is cached per session/conversation, ensure sessions are never shared across differently scoped users and invalidate when the tool list changes.
- If roles change, recompute the allowlist and block execution under current policy. Never treat a prior turn's tool search result as a permanent grant.
- Services still check permissions on arguments/resources after the model picks a tool.

The same rule applies to advisors that inject `ToolCallback`s on individual model iterations, dynamic plugin registries, or database-backed tool resolvers: **every added source must go through the same policy**, never expanding permissions merely because a new tool was discovered.

## Allowed Tool Sets Should Be Explainable and Auditable

A policy that returns a tool list without recording why it was selected is hard to operate when users ask "why could I cancel yesterday but not today?". Record a minimal decision with filtered metadata:

```java
public record ToolExposureDecision(
        String requestId,
        String tenantReference,
        String policyVersion,
        Set<ToolCapability> grantedCapabilities,
        String outcome) {
}
```

`requestId`, `tenantReference`, and `policyVersion` must be generated/derived from trusted systems. Never store raw tokens, prompts, raw arguments, or PII in audit records. To trace a tool invocation, combine `requestId`, `traceId`, tool name, decision (`granted`, `denied`, `requires_approval`), and service outcome. Logging an exposure allow decision is not equivalent to logging that a business action executed.

Recommended metrics to track:

| Metric | Purpose | Avoid |
| --- | --- | --- |
| Tools exposed per request | Verify capability minimization | Binding to millions of user IDs as metric tags. |
| Policy denial counts | Spot over-privileged requests or overly strict rules | Logging verbatim prompts that triggered denials. |
| Service denial counts | Catch TOCTOU, ACL/tenant violations | Treating every 403 as a model bug. |
| Model calls to tools absent from request | Catch misconfigurations or malformed calls | Enabling resolver fallback as a quick fix. |
| Approval rejection rate | Monitor sensitive actions | Auto-executing after repeated attempts. |
| Tool name collisions | Two capabilities/sources share a name | Picking callbacks by list order. |

Failures in policy or feature-flag services must surface with clear error codes; never bypass policy when observability fails. The system may still allow public text-only answers with an **empty tool set** if the product contract permits, without self-granting extra capabilities.

## Testing Policy Without a Real Model

Test with policy and fake callbacks first, then run integration tests with a model stub. The most important test proves that **unauthorized tools do not appear in the list** and **cannot execute** even if a tool call is forged manually.

### Testing Capability Selection by Role

```java
import static org.assertj.core.api.Assertions.assertThat;
import java.util.Set;
import org.junit.jupiter.api.Test;

@Test
void supportWithoutFinanceRoleCannotSeeRefundTool() {
    ActorScope support = new ActorScope(
            "user-123", "tenant-a",
            Set.of("ROLE_SUPPORT", "ORDER_READ", "INVENTORY_READ"),
            false);

    Set<ToolCapability> allowed = exposurePolicy.allowedCapabilities(support);

    assertThat(allowed)
            .contains(ToolCapability.ORDER_READ, ToolCapability.INVENTORY_READ)
            .doesNotContain(ToolCapability.REFUND_REQUEST,
                    ToolCapability.ORDER_CANCEL_REQUEST);
}
```

Here `exposurePolicy` is the policy service injected into the test with a fake `TenantFeatureFlags`. This standalone unit test needs no `ChatModel`. For a `ROLE_FINANCE` user, add cases missing the `REFUND_REQUEST` authority, lacking strong authentication, and with the tenant feature flag off to confirm **missing any single condition denies the capability**.

### Testing the Actual Callback List Sent to ChatClient

```java
@Test
void selectedToolsContainNoPrivilegedCallback() {
    ActorScope viewer = new ActorScope(
            "viewer-1", "tenant-a", Set.of("ROLE_VIEWER", "ORDER_READ"), false);

    List<ToolCallback> allowed = toolCatalog.select(
            exposurePolicy.allowedCapabilities(viewer));

    List<String> names = allowed.stream()
            .map(callback -> callback.getToolDefinition().name())
            .toList();

    assertThat(names).contains("local_orders_find");
    assertThat(names).doesNotContain("local_orders_cancel_request",
            "local_payments_refund_request");
}
```

Beyond asserting the list, use a model stub that captures the tool definitions in the request to confirm `ChatClient` did not inject unexpected default tools. Also spy on target services to verify excluded callbacks never run. Never inspect only the model's final text answer, because the model might say "not allowed" even after the backend executed the operation.

### Testing Resource and Tenant Authorization

```java
@Test
void cannotReadAnotherTenantOrderEvenWithOrderReadCapability() {
    doThrow(new AccessDeniedException("Denied"))
            .when(authorizationService)
            .requireCanRead("viewer-1", "tenant-a", "B-900");

    assertThatThrownBy(() ->
            orderReadTools.findOrder("B-900", trustedToolContext("viewer-1", "tenant-a")))
            .isInstanceOf(AccessDeniedException.class);

    verify(orderRepository, never())
            .findSummaryByTenantIdAndOrderId("tenant-a", "B-900");
}
```

This snippet stubs `authorizationService.requireCanRead(...)` to throw `AccessDeniedException` when unauthorized. `trustedToolContext(...)` is a test helper building a `ToolContext` from valid test fixtures. In a real system, add integration tests spanning Spring Security and the repository to verify proxies, permissions, tenant queries, and caches together.

### End-to-End Test Matrix

| Scenario | Required outcome |
| --- | --- |
| Viewer role with only `ORDER_READ` | Request sees only read tools; no cancel/refund tools. |
| Support role missing inventory authority | Does not receive `INVENTORY_READ` merely from support role name. |
| Finance missing MFA or feature flag | Refund request tool is not exposed. |
| Tenant outside user's membership | Request blocked before creating `ChatClient` prompt. |
| Model supplies different `tenantId` in JSON arguments | Tool schema excludes tenant from model; callback/service uses verified tenant. |
| Viewer sees `orders_find` but requests another tenant's ID | Service denies; repository returns no data. |
| Role revoked after model received definitions | Service rechecks and denies at execution time. |
| Two concurrent requests across two tenants | Each request's allowlist and `ToolContext` stay isolated, with no shared mutable state. |
| `.defaultTools(adminTools)` accidentally configured | Integration test catches admin tool appearing outside allowlist. |
| Resolver fallback enabled | Test flags/blocks config; registry-only tools cannot execute against policy. |
| Model requests tool name absent from request | Manager rejects it; does not run a matching callback elsewhere. |
| Local and MCP tool name collision | Validator throws error before sending to model. |
| MCP tool list changes after reconnect | Only updated allowlisted names appear; unfamiliar tools are not added by default. |
| MCP context contains secret | Converter/noOp blocks secret from being sent in `_meta`. |
| Tool requires approval but is unconfirmed | Zero side effects; when confirmed, permissions are still verified at execution time. |
| Tool execution processor turns error into text | No stack trace/PII/authorization details leaked in tool result. |
| Streaming or worker runs on another thread | Authorization context is not lost and is propagated via a trusted mechanism. |

For side effects, use a fake payment/cancellation service with an invocation counter to verify actual operations equal **0** on denial cases. Tests running real models only measure tool-selection quality; they do not replace deterministic backend enforcement tests.

## Common Anti-Patterns That Cause Vulnerabilities

| Anti-pattern | Why it fails | Replacement |
| --- | --- | --- |
| Putting all tools in defaults and telling the model not to call sensitive ones | Prompts are not a security boundary; `.tools(...)` does not remove defaults | Select callbacks before each request and keep default tools safe/empty. |
| Extracting `role` from user messages to filter tools | Model/user can self-assert permissions | Read authorities from verified `Authentication`. |
| Trusting `tenantId` in JSON arguments | Model may hallucinate or be prompt-injected to supply another tenant | Pass verified tenant via server-side context; filter resources in service. |
| Selecting tools by role and skipping service checks | Permissions can be revoked; resources have their own ACLs | Check authorization on every invocation. |
| Storing selected tools in a singleton field | Concurrent requests overwrite each other's permissions | Keep catalog immutable; build lists and context per request. |
| Only renaming colliding tools | Prefixes are not authorization; callbacks can still be exposed | Use a catalog, allowlist, and post-merge validator. |
| Enabling fallback resolver for convenience | Tools omitted from request can still be resolved and executed | Keep fallback off (Spring AI 2.0.1+) and verify wiring. |
| Sharing one admin-credential MCP session across all users | Users inherit broad service rights or shared session state | Isolate identity/permissions at transport and server; check every call. |
| Treating `ToolContext` as strictly private when using MCP | Default MCP converter can forward context as metadata | Use `noOp()` or an allowlist converter and keep secrets out of context. |
| Using `requiresConfirmation` instead of authorization | A single confirmation does not grant resource permissions | Enforce both approval and pre-side-effect authorization. |
| Using a shared tool-search policy across multiple roles | Search may expose restricted tools | Filter the catalog before indexing and recheck when permissions change. |
| Policy service timeout returns full catalog | Fails open when permission data is missing | Fail closed: deny or answer without tools. |

## Notes on Spring AI Version Differences

| Version | What to watch when applying allowlists |
| --- | --- |
| **1.0.x / 1.1.x** | Tool execution loop usually runs inside `ChatModel`; bean/function resolvers and tool naming differ from 2.x. Inspect internal managers/options to prevent resolving names outside the allowlist. |
| **2.0.0** | `ToolCallingAdvisor` begins managing the tool loop in `ChatClient`; inspect the exact version's resolver fallback behavior. |
| **2.0.1 onward** | Resolver fallback is disabled by default; tools attached to the request define the execution scope unless customized. |
| **2.1.0 onward** | Adds tool call confirmation (`requiresConfirmation`/confirmation policy) and tool search; both complement allowlists without replacing authorization. |

If the application customizes `ToolCallingAdvisor`, `ToolCallingManager`, resolvers, `ChatModel` options, or MCP providers, inspect **actual runtime behavior** instead of relying solely on default documentation. A custom manager might enable fallback even when application properties set it to false; a custom advisor might inject callbacks outside the initial list.

## Project Implementation Workflow

1. Inventory all existing tools, including `@Tool`, function/method callbacks, MCP, and plugin providers; record owner, capability, risk tier, and final name.
2. Design role -> authority -> capability mappings; define additional conditions such as tenant membership, MFA, feature flags, and approvals.
3. Maintain an immutable `ToolCatalog` with clear, uniquely named callbacks; never store principal/request state in singletons.
4. Build `ActorScope` from verified `Authentication` and membership-checked tenant.
5. Compute the allowlist **per request** and pass exact callbacks to `.tools(...)`; avoid privileged default tools.
6. Keep resolution fallback disabled, validate names after merging, and audit any advisors/providers adding tools dynamically.
7. Pass required server-side context via `ToolContext`; exclude tokens, API keys, and model-declared privileges.
8. Inside callbacks/services, recheck authority, tenant, and resource permissions before querying or causing side effects.
9. For remote tools, ensure MCP transport and servers enforce permissions themselves; restrict forwarded context metadata and isolate user identities.
10. Apply approvals and durable workflows for high-risk actions; use idempotency and audits for side effects.
11. Write unit tests for policies, integration tests for the tool list sent to the model, denied-callback tests, concurrency tests, role-revocation tests, and prompt-injection tests.
12. Monitor allow/deny decisions, missing-tool errors, and name collisions without logging sensitive data.

**Conclusion:** building an allowed tool list is a design step performed before the model chooses an action, not a post-hoc response filter. Spring AI lets you choose callbacks per request; Spring Security supplies verified identity and authorities; the application defines capability policies and services enforce permissions on real data. Only by preserving both layers—**minimal exposure** and **execution-time enforcement**—is tool calling safe against prompt injection, cross-tenant access, and mid-workflow permission changes.

## References

- [Spring AI — Tool Calling, Passing Tools to ChatClient, Tool Resolution](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI — Tool Context](https://docs.spring.io/spring-ai/reference/api/tools.html#_tool_context)
- [Spring AI — Upgrading to 2.0, Tool Resolution Fallback Disabled by Default](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)
- [Spring AI — MCP Client Boot Starter, Tool Filtering and Context Meta Converter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html)
- [Spring AI — Tool Call Confirmation (from 2.1.0)](https://docs.spring.io/spring-ai/reference/api/tools/tool-call-confirmation.html)
- [Spring AI — Tool Search Tool](https://docs.spring.io/spring-ai/reference/api/tools/tool-search-tool.html)
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
- [OWASP — LLM Prompt Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html)

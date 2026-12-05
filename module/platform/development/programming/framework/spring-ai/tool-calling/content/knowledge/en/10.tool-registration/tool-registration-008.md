# Selecting the Tool Set by Capability and User Permissions

A Spring AI application typically has many tools serving different business groups: looking up orders, checking inventory, viewing customer profiles, or executing payment operations. Each user should receive only the tools needed for the current workflow and permitted by the authorizations verified by the application.

Selecting the tool set should rely on two factors. **Capability** determines which business domain the conversation is supporting. **User permissions** determine which actions within that domain the user is allowed to perform. The application filters callbacks before sending tool definitions to the model; the business service continues enforcing authorization when the callback executes.

The model sees only the list of tools provided by the application and can propose calling a tool from that list. The model does not decide whether the user is authorized, nor can it expand the tool set it was given.

## Why select the tool set per request?

Suppose a system has the following tools:

| Tool | Capability | Minimum Authority |
| --- | --- | --- |
| `orders_search` | Search and view orders | `ORDER_READ` |
| `orders_cancel` | Cancel an order | `ORDER_CANCEL` |
| `inventory_lookup` | Check inventory | `INVENTORY_READ` |
| `payments_refund` | Issue a refund | `PAYMENT_REFUND` |
| `customers_update` | Update customer details | `CUSTOMER_UPDATE` |

A customer support user may only need `orders_search`. A warehouse staff member may need `inventory_lookup`. A finance officer may be granted `payments_refund` following an approval workflow. If every tool is always attached to every prompt, the model sees unrelated operations and may propose out-of-scope actions.

Selecting tools per request provides several benefits:

- Reduces the number of tool definitions the model must distinguish among.
- Lowers the risk of the model choosing the wrong tool when names or descriptions are similar.
- Limits the operational surface that prompt injection can affect.
- Separates read, write, and administrative permissions.
- Simplifies auditing because you know which tool group was supplied to each request.

Hiding a tool from the model is a risk-mitigation layer. It does not replace authorization checks in the service, because callbacks can still be reached through other paths or misconfigurations.

## Distinguishing capability, permission, and resource scope

Three concepts must be kept separate:

| Concept | Question to Answer | Example |
| --- | --- | --- |
| Capability | Which business area is this request supporting? | Order support, inventory support, billing support. |
| Authority / permission | Which actions is the user allowed to perform? | `ORDER_READ`, `ORDER_CANCEL`, `PAYMENT_REFUND`. |
| Resource scope | Which specific records is the user authorized to access? | View only orders belonging to the assigned tenant or store. |

Capability should be determined by the application flow, endpoint, screen, or selected workflow. Permissions come from `Authentication` or the server-side authorization system. Resource scope is checked when the service processes a specific order ID, customer ID, or resource.

Do not rely solely on the natural-language prompt content to decide permissions. The model can help classify business intent, but classification output is not proof that the user is authorized to act. If a user sends "please refund me," the application must still determine the active capability and check `PAYMENT_REFUND` before the refund tool appears in the request.

## Tool selection flow

A typical flow consists of these steps:

1. The application authenticates the user and constructs `Authentication`.
2. The orchestration layer determines the conversation's capability, e.g., `ORDER_SUPPORT`.
3. `ToolCatalog` retrieves the callbacks belonging to that capability.
4. `ToolAccessPolicy` filters callbacks by the user's authorities; tools without an explicit rule are denied by default.
5. The application checks that callback names do not collide and attaches the filtered set to the specific `ChatClient` request.
6. When the model requests a tool call, the callback invokes the business service.
7. The service re-verifies permissions and resource scope before reading or modifying data.
8. The application records the provided tools, invoked tool, and execution result per audit policy.

```mermaid
flowchart TD
    A[HTTP request] --> B[Authenticate user]
    B --> C[Determine workflow capability]
    C --> D[ToolCatalog retrieves callbacks by capability]
    D --> E[ToolAccessPolicy filters by authority]
    E --> F{Matching tools available?}
    F -- No --> G[Reply no tools granted]
    F -- Yes --> H[Check unique names]
    H --> I[Send prompt and selected callbacks]
    I --> J[Model proposes tool call]
    J --> K[ToolCallback]
    K --> L[Service checks permissions and resource]
    L --> M[Execute business logic]
    M --> N[Return result to conversation]
```

## Organizing tools by capability

Group callbacks by business purpose before applying permissions. One capability does not necessarily map one-to-one to a single role. For example, both support agents and managers may use the order capability, yet receive different tool sets.

Example capability definition:

```java
public enum ToolCapability {
    ORDER_SUPPORT,
    INVENTORY_SUPPORT,
    BILLING_SUPPORT
}
```

`ToolCatalog` holds callbacks already initialized by Spring. Each callback has a unique name and is placed into the matching capability:

```java
import java.util.List;
import java.util.Map;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.stereotype.Component;

@Component
public class ToolCatalog {

    private final Map<ToolCapability, List<ToolCallback>> toolsByCapability;

    public ToolCatalog(
            @Qualifier("ordersSearch") ToolCallback ordersSearch,
            @Qualifier("ordersCancel") ToolCallback ordersCancel,
            @Qualifier("inventoryLookup") ToolCallback inventoryLookup,
            @Qualifier("paymentsRefund") ToolCallback paymentsRefund) {
        this.toolsByCapability = Map.of(
                ToolCapability.ORDER_SUPPORT,
                List.of(ordersSearch, ordersCancel),
                ToolCapability.INVENTORY_SUPPORT,
                List.of(inventoryLookup),
                ToolCapability.BILLING_SUPPORT,
                List.of(paymentsRefund));
    }

    public List<ToolCallback> forCapability(ToolCapability capability) {
        return this.toolsByCapability.getOrDefault(capability, List.of());
    }
}
```

The constructor parameters are `ToolCallback` beans registered by the application, such as `FunctionToolCallback` or custom callbacks. In a real project, you can build these beans from `@Tool` methods with `ToolCallbacks.from(...)` and place the created callbacks into the catalog. The key organizational rule is that the catalog returns an explicit list per capability, rather than automatically placing every callback in the ApplicationContext into every request.

Verify unique tool names across the entire catalog at application startup. If you only check after filtering, two colliding callbacks might co-occur for one user group and not for another, making the bug harder to reproduce.

## Filtering callbacks by user permissions

Spring Security represents a user's identity and authorities in `Authentication`. You can build a policy mapping tool names to required authorities:

```java
import java.util.Collection;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

import org.springframework.ai.tool.ToolCallback;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.stereotype.Component;

@Component
public class ToolAccessPolicy {

    private final Map<String, String> requiredAuthorityByTool = Map.of(
            "orders_search", "ORDER_READ",
            "orders_cancel", "ORDER_CANCEL",
            "inventory_lookup", "INVENTORY_READ",
            "payments_refund", "PAYMENT_REFUND");

    public List<ToolCallback> selectAllowed(
            Authentication authentication,
            Collection<ToolCallback> candidates) {

        if (authentication == null || !authentication.isAuthenticated()) {
            return List.of();
        }

        Set<String> authorities = authentication.getAuthorities().stream()
                .map(GrantedAuthority::getAuthority)
                .collect(Collectors.toUnmodifiableSet());

        return candidates.stream()
                .filter(callback -> {
                    String toolName = callback.getToolDefinition().name();
                    String required = this.requiredAuthorityByTool.get(toolName);

                    // Missing rule means not permitted.
                    return required != null && authorities.contains(required);
                })
                .toList();
    }
}
```

The example uses authority names like `ORDER_READ` for illustration; an application can standardize on `ROLE_SUPPORT_AGENT` or custom permissions per its existing policy. Keep authority naming consistent between where `Authentication` is built and the policy.

The policy in this example requires a single authority per tool. If business rules require multiple conditions—such as requiring all authorities, any of several authorities, or an approval state—model that explicitly. Do not scatter complex authorization logic as string comparisons across controllers.

A crucial safety property is default-deny. Any callback missing from the policy map is excluded from the tool set, even if it is registered as a Spring bean. Never use a role name or username supplied by the model as input to the policy.

## Attaching the filtered tool set to ChatClient

The orchestration layer receives the capability from the workflow and the `Authentication` provided by the security layer. It then filters callbacks and passes only the allowed callbacks to the current request:

```java
import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Service;

@Service
public class AssistantService {

    private final ChatClient chatClient;
    private final ToolCatalog toolCatalog;
    private final ToolAccessPolicy toolAccessPolicy;

    public AssistantService(
            ChatClient chatClient,
            ToolCatalog toolCatalog,
            ToolAccessPolicy toolAccessPolicy) {
        this.chatClient = chatClient;
        this.toolCatalog = toolCatalog;
        this.toolAccessPolicy = toolAccessPolicy;
    }

    public String answer(
            ToolCapability capability,
            String userMessage,
            Authentication authentication) {

        List<ToolCallback> candidates = this.toolCatalog.forCapability(capability);
        List<ToolCallback> allowed = this.toolAccessPolicy
                .selectAllowed(authentication, candidates);

        if (allowed.isEmpty()) {
            return "No matching tools are granted for this request.";
        }

        return this.chatClient.prompt()
                .user(userMessage)
                .toolCallbacks(allowed.toArray(ToolCallback[]::new))
                .call()
                .content();
    }
}
```

`Authentication` must come from an authenticated request—for example, a controller accepting Spring Security's `Authentication` parameter and passing it to the service. `capability` must also come from a route or workflow controlled by the application. If the application lets a model classify intent to suggest a capability, treat that classification strictly as a suggestion; the orchestration layer must still verify which capabilities the user is authorized to access.

In this example, `ChatClient` is not configured with a broader default tool set than the runtime set. For per-user selection, pass the filtered callback list explicitly on each request and verify the default/runtime semantics of the Spring AI version you use. Avoid registering privileged tools as default tools and expecting prompts to constrain the model.

If no matching callbacks remain, the application can return a message stating no tools are granted or switch to a tool-free flow. Do not silently fall back to another `ChatClient` carrying a broader tool set.

## Re-checking permissions when the callback executes

Filtering tools before sending a prompt reduces the chance the model will propose an unauthorized action. However, it is not the final security boundary. Permissions can change between prompt creation and execution, and callbacks can also be invoked through other code paths.

Place authorization checks inside the business service. For example:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    @PreAuthorize("hasAuthority('ORDER_READ')")
    public OrderSummary findOrder(String orderId) {
        // Verify permissions on the specific order and tenant before returning data.
        return loadAuthorizedOrder(orderId);
    }

    @PreAuthorize("hasAuthority('ORDER_CANCEL')")
    public void cancelOrder(String orderId) {
        // Verify status, ownership, and cancellation preconditions.
        cancelAuthorizedOrder(orderId);
    }
}
```

Enable method security in your Spring Security configuration:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {
}
```

Protected methods must be invoked through a Spring bean proxy for `@PreAuthorize` to take effect; avoid self-invocation within the same class. If a tool callback runs asynchronously or switches to another executor, configure `SecurityContext` propagation properly or pass the verified authentication context through a secure mechanism. Never read identity from model-generated arguments.

### Resource-specific permissions

An authority like `ORDER_READ` typically describes only functional permission. A user may be allowed to read orders in general, yet only see orders belonging to their branch or tenant. The service must also check resource-level permissions:

```java
@PreAuthorize("hasAuthority('ORDER_READ') and @orderAccess.canRead(authentication, #orderId)")
public OrderSummary findOrder(String orderId) {
    return orderRepository.findSummaryById(orderId)
            .orElseThrow(() -> new OrderNotFoundException(orderId));
}
```

`orderAccess.canRead(...)` is an application policy bean that checks the relationship between the current principal and the order. Never trust a `tenantId`, `ownerId`, or `branchId` supplied by the model to decide access scope. If the callback needs those values, obtain them from `Authentication`, the authenticated session, or application-created `ToolContext`.

## Separating read, write, and sensitive operations

Do not bundle every action in a business domain under a single permission. For instance, permission to view orders must not automatically grant permission to cancel orders; permission to view transactions must not include issuing refunds.

| Operation Level | Examples | Control Mechanism |
| --- | --- | --- |
| Read | Search orders, check inventory | Read authority plus tenant/resource scope checks. |
| Routine write | Update shipping address | Update authority, state validation, and input validation. |
| Sensitive action | Cancel order, issue refund, change permissions | Dedicated authority, business precondition checks, confirmation or approval when needed, audit logging, and idempotency. |
| Administrative | Modify configuration or access permissions | Grant only to dedicated admin workflows; exclude from general assistants. |

For actions with financial impact or hard-to-reverse consequences, require an explicit confirmation step before executing. Use an application-controlled workflow to display the details, amount, and target record; only after the user confirms should the application issue a controlled execution command. The model requesting `payments_refund` does not count as user confirmation.

## Combining ToolContext with per-user selection

`ToolContext` can carry internal data needed by a callback, such as user ID, tenant ID, request ID, or locale. This data must be populated by the application from trusted sources. It is not an automatic authorization mechanism.

Example passing the authenticated tenant into a request:

```java
String answer = chatClient.prompt()
        .user(userMessage)
        .toolCallbacks(allowedCallbacks.toArray(ToolCallback[]::new))
        .toolContext(Map.of(
                "tenantId", authenticatedTenantId,
                "requestId", requestId))
        .call()
        .content();
```

The callback can read `ToolContext` to forward the tenant to the service, while the service still verifies resource-level permissions. Do not expose context in the model's input schema, and never allow the model to overwrite keys like `tenantId` via arguments.

If context is stored at request or conversation scope, ensure it is never reused across two different users. With asynchronous processing, verify context propagation so principal and tenant data are never lost or mixed.

## Logging and auditing tool selection

To explain why a user saw or did not see a given tool, log key events:

- Request ID or correlation ID.
- Selected capability/workflow.
- Authenticated principal or subject ID per your logging policy.
- Names of the tools supplied to the model.
- Tool name requested by the model and the allow/deny decision.
- Execution outcome, duration, error code, and business transaction ID if applicable.

Never log access tokens, API keys, passwords, full sensitive `ToolContext` payloads, or unnecessary customer data. For write actions, audit logs should record who performed what action, on which resource, when, and with what outcome according to system requirements.

Logging the provided tool list also helps catch misconfigurations: for example, `payments_refund` appearing in a request for a user who holds only `ORDER_READ`. That signals a bug in the policy or default-tool attachment.

## Testing selection and authorization

Tests must cover both the pre-model filtering step and the execution-time authorization step.

| Test Case | Expected Result |
| --- | --- |
| Unauthenticated user | Receives no privileged callbacks. |
| User with `ORDER_READ` | Receives `orders_search`; does not receive `orders_cancel`. |
| User with `ORDER_CANCEL` but lacking `ORDER_READ` | Receives only tools granted per authority by the policy; read permission is not inferred. |
| User has inventory permission, but workflow is order support | `inventory_lookup` is excluded if the active capability does not include it. |
| Callback has no rule in the policy | Denied by default. |
| User requests an order ID from another tenant | Service denies even though the tool appeared in the prompt. |
| Permission revoked after prompt construction | Service re-checks and denies when the callback executes. |
| Two concurrent requests from two different users | No leakage of callbacks or `ToolContext` between requests. |
| User requests a refund without permission | `payments_refund` is absent, and the service still rejects if called directly. |

Example policy test:

```java
@Test
void onlyToolsAllowedByAuthoritiesAreSelected() {
    Authentication authentication = UsernamePasswordAuthenticationToken.authenticated(
            "agent-01",
            "N/A",
            List.of(new SimpleGrantedAuthority("ORDER_READ")));

    List<ToolCallback> allowed = policy.selectAllowed(authentication, List.of(
            ordersSearchCallback,
            ordersCancelCallback,
            inventoryLookupCallback));

    assertThat(allowed)
            .extracting(callback -> callback.getToolDefinition().name())
            .containsExactly("orders_search");
}
```

Beyond unit tests for the policy, add integration tests confirming `ChatClient` receives the exact filtered callback set. Mock or test services to verify `@PreAuthorize` and resource policies still block unauthorized access even if the callback is invoked directly.

## Common errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Model still sees administrative tools | All callbacks were registered as default tools, or filtering ran after sending the prompt | Select callbacks per request before calling `ChatClient`; audit default tools and providers. |
| User has the role but sees no tools | Policy checks a different authority name than the actual `GrantedAuthority` | Inspect authorities inside `Authentication` and standardize naming conventions. |
| Tool is hidden, yet another endpoint can call it | Only filtered the tool set without enforcing service-level permissions | Protect services with method security and check resource scope. |
| User reads resources from another tenant | Only checked general role without verifying record relationship | Enforce tenant/owner/branch checks in the service using the trusted principal. |
| Permissions changed, yet callback still executes | Permissions were checked only at prompt creation time | Re-verify permissions when the callback executes. |
| Unrelated tools appear in the prompt | Selected solely by role without scoping by capability | Filter by workflow capability first, then filter by authority. |
| Concurrent requests use the wrong permissions | Stored user callbacks or context in mutable singleton state | Keep the catalog immutable; build a separate filtered list for each request. |

## Recommended implementation workflow

1. List tools by business action, distinguishing read, write, and administrative operations.
2. Assign unique, stable names and clear descriptions to every callback.
3. Group callbacks into the capabilities/workflows supported by the application.
4. Define the minimum required authority per tool; deny by default when no policy rule exists.
5. Authenticate the user and obtain `Authentication` from Spring Security.
6. Filter callbacks by capability first, then by the user's authorities.
7. Pass only the filtered callback set into the `ChatClient` request.
8. Re-verify permissions and resource scope in the service when the callback executes.
9. Require confirmation/approval and write audit logs for sensitive operations.
10. Test unauthenticated users, missing authorities, cross-tenant access, revoked permissions, and concurrent requests.

This design ensures each conversation receives only the tools required for the active business flow and permitted for the user. `ToolCatalog` organizes tools, `ToolAccessPolicy` selects callbacks, `ChatClient` supplies that set to the model, and the business service holds final responsibility for authorization and operation validity.

## References

- [Spring AI 1.0 Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/1.0/api/tools.html)
- [Spring AI 1.0 Reference — ChatClient](https://docs.spring.io/spring-ai/reference/1.0/api/chatclient.html)
- [Spring Security Reference — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
- [Spring Security Reference — Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html)

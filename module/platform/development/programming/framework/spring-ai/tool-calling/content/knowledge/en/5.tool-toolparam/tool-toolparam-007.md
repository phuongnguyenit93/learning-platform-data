# Relationship Between Bean Calls, Spring Proxies, and Business Processing

A method annotated with `@Tool` can become an entry point for the model to request that the application perform an operation. When that operation needs to read a database, verify permissions, or open a transaction, it is essential that the call passes through the proper Spring-managed beans. If you instantiate objects with `new`, hold references to an unproxied target, or make internal calls via `this`, mechanisms such as dependency injection, `@Transactional`, and method security may fail to work as expected.

In Spring AI, `@Tool` describes a method that the model can request to invoke; `@ToolParam` describes the parameters in the input schema. Spring AI converts the method into a `ToolCallback` to process requests and invoke Java code. The annotations themselves do not create transactions, authenticate users, or enforce business rules. Those responsibilities belong to service beans and the application's protective layers.

## Seeing the Full Path of a Tool Call

A well-controlled design typically has the following layers:

1. **ChatClient and Spring AI:** send the prompt and tool definitions to the model, receive tool call requests, and coordinate execution.
2. **Tool adapter:** a bean containing `@Tool` methods that translates model arguments into an appropriate service call.
3. **Spring service proxy:** receives the call from the tool adapter and applies interceptors such as permission checks, transactions, caching, or auditing.
4. **Business service and repository:** enforce domain rules, access data, and return structured results.
5. **ToolCallback:** converts the execution result into content that Spring AI can send back to the model.

```mermaid
sequenceDiagram
    actor U as User
    participant C as ChatClient / Spring AI
    participant CB as ToolCallback
    participant T as InventoryTools bean
    participant P as InventoryService proxy
    participant A as AOP advisors
    participant S as Business service
    participant R as Repository
    U->>C: Ask for stock quantity
    C-->>CB: Request execution of lookupStock(sku)
    CB->>T: Call lookupStock(sku) method
    T->>P: inventoryService.findStock(sku)
    P->>A: Intercept call via proxy
    A->>A: Check permissions and open transaction
    A->>S: Execute business method
    S->>R: Query data
    R-->>S: Inventory record
    S-->>A: StockSummary
    A-->>P: Result and complete transaction
    P-->>T: StockSummary
    T-->>CB: StockSummary
    CB-->>C: Tool result
    C-->>U: Answer after model processes result
```

In this example, the tool adapter acts as a thin entry gate. Business rules and AOP annotations live on a separate service bean. When `InventoryTools` calls `inventoryService.findStock(...)`, the `inventoryService` variable is a Spring-injected reference; if the bean is proxied, the call passes through the proxy before reaching the actual method.

## `@Tool` and `@ToolParam` Describe the Contract with the Model

`@Tool` tells Spring AI which methods can be exposed to the model. Commonly used attributes include:

- `name`: tool name in the tool definition. If left empty, Spring AI uses the method name. The name must be unique within the tool set provided for a request.
- `description`: describes what the tool does and when it should be used. This is key information helping the model pick the right tool.
- `returnDirect`: allows returning the tool result directly to the caller instead of sending it back to the model.
- `requiresConfirmation`: declares that the tool requires confirmation before execution in flows that support confirmation.

`@ToolParam` describes each parameter, such as its meaning, format, and whether it is required. By default, parameters are required; you can set `required = false` or use `@Nullable` for optional parameters.

The schema generated from the method declaration tells the model which arguments to provide. However, the schema is only a communication contract with the model. It does not replace server-side input validation. The model can still send blank strings, nonexistent IDs, out-of-range values, or parameters incompatible with current business state. The tool adapter or service must revalidate before acting.

## Placing the Tool Adapter in the Spring Context

When a method needs Spring-managed dependencies, declare the class containing `@Tool` as a bean—typically using `@Component`—and inject that bean where chat calls are constructed. For example:

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class InventoryTools {

    private final InventoryService inventoryService;

    public InventoryTools(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    @Tool(
            name = "lookupStock",
            description = "Look up current inventory stock quantity by SKU code. Use when the user asks about actual available stock.")
    public StockSummary lookupStock(
            @ToolParam(description = "SKU code of the product to look up") String sku) {

        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU code must not be blank.");
        }

        return inventoryService.findStock(sku.trim());
    }
}
```

Spring creates `InventoryTools` and injects `InventoryService` into its constructor. When configuring the call, pass the injected bean:

```java
@Service
public class InventoryAssistant {

    private final ChatClient chatClient;
    private final InventoryTools inventoryTools;

    public InventoryAssistant(ChatClient chatClient, InventoryTools inventoryTools) {
        this.chatClient = chatClient;
        this.inventoryTools = inventoryTools;
    }

    public String answer(String question) {
        return chatClient.prompt()
                .user(question)
                .tools(inventoryTools)
                .call()
                .content();
    }
}
```

`ChatClient` accepts objects containing `@Tool` methods as well as `ToolCallback`/`ToolCallbackProvider` instances. Spring AI creates callbacks from the passed object and uses them to execute methods when requested by the model. Never do `new InventoryTools(...)` at the chat call site: doing so bypasses the bean lifecycle, dependency injection, and any proxy Spring might apply to that object itself.

## Why Put Business Rules in a Separate Service?

The tool adapter is an interface layer between the model and the application. It should perform concise tasks:

- Receive and perform preliminary validation on arguments.
- Translate arguments into a clear service call.
- Convert results into a DTO suitable for sending back to the model.

The business service is responsible for checking data state, access permissions, domain rules, transactions, and write operations. This design allows the same service to be called from REST controllers, batch jobs, message listeners, or tools while sharing the same rules.

Example inventory lookup service:

```java
public interface InventoryService {

    StockSummary findStock(String sku);
}
```

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class DefaultInventoryService implements InventoryService {

    private final InventoryRepository inventoryRepository;

    public DefaultInventoryService(InventoryRepository inventoryRepository) {
        this.inventoryRepository = inventoryRepository;
    }

    @Override
    @PreAuthorize("hasAuthority('inventory:read')")
    @Transactional(readOnly = true)
    public StockSummary findStock(String sku) {
        InventoryItem item = inventoryRepository.findBySku(sku)
                .orElseThrow(() -> new InventoryNotFoundException(sku));

        return new StockSummary(item.getSku(), item.getAvailableQuantity());
    }
}
```

`InventoryRepository`, `InventoryItem`, `InventoryNotFoundException`, and `StockSummary` are domain types in this example. `StockSummary` should be a DTO holding only the necessary fields, such as SKU code and available quantity. Avoid returning JPA entities directly, as they may contain lazy associations, internal data, or fields that should not enter model context.

The returned DTO example can be a simple record:

```java
public record StockSummary(String sku, int availableQuantity) {
}
```

For `@PreAuthorize` to take effect, the application must enable method security:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
public class MethodSecurityConfiguration {
}
```

Spring Boot Starter Security does not enable method-level authorization automatically. `@EnableMethodSecurity` registers the interceptor mechanism so calls through bean proxies are checked against `@PreAuthorize`, `@PostAuthorize`, and related annotations. Transaction annotations likewise require transaction infrastructure along with a `PlatformTransactionManager`; Spring Boot usually auto-configures this when the application has the right dependencies and datasource. In plain Spring setups, enable transaction management explicitly.

## What Does a Spring Proxy Do When a Service Is Called?

Spring AOP usually creates a proxy wrapping the bean. When another bean invokes a method through the proxy reference, matching advisors/interceptors can run before and after the target method. For example:

- Method security reads the current `Authentication` and evaluates the `@PreAuthorize` expression.
- The transaction interceptor opens or joins a transaction before the business method runs, then commits or rolls back based on the outcome.
- Cache or audit advisors can inspect parameters and results and record activity according to configuration.

Proxies only participate when the call actually passes through the proxy. If the application holds the target object and invokes it directly, interceptors are bypassed. That is why injecting service beans via constructor is more important than merely placing annotations on a method.

Spring AOP has two common proxy types:

| Proxy Type | How It Works | Things to Note |
|---|---|---|
| JDK dynamic proxy | Creates a proxy implementing the bean's interfaces | Clients should call through the interface exposed by the proxy; methods not on the interface cannot be called via the proxy interface reference |
| CGLIB class proxy | Creates a runtime subclass of the target class | Cannot proxy `final` classes; cannot advise `final` or `private` methods; non-visible methods also have limitations |

Therefore, for services requiring transactions or method security, use non-final public methods called through an injected bean. If the service has an interface, you can inject and call via the interface. Do not force a proxy mode just to make an unclear design work; verify the actual proxy type and method signatures first.

## Do Not Confuse Annotation Discovery with AOP Execution

Spring AI can detect `@Tool` on a method and build a `MethodToolCallback` to invoke that method. Spring AI documentation allows `@Tool` methods with multiple visibility levels, including private or package-private. That is Spring AI's ability to discover and invoke methods via reflection.

Spring AOP follows different rules: proxies rely on method calls going through the proxy and on the method being overridable/exposed. A private method can be discovered by Spring AI, yet cannot be advised by CGLIB the way a public method can. Similarly, a final method cannot be overridden by CGLIB to attach advice.

To avoid ambiguity, use a thin public `@Tool` method as an adapter and place `@Transactional` and `@PreAuthorize` on a separate service bean. Then Spring AI invokes the tool method; the tool method calls the service via a Spring-injected reference; the service call goes through the proxy and interceptors execute at the right business boundary.

## Self-Invocation Can Bypass the Proxy

A common mistake is one method inside the same class calling another method via `this`:

```java
@Service
public class InventoryServiceImpl {

    private final InventoryRepository inventoryRepository;

    public InventoryServiceImpl(InventoryRepository inventoryRepository) {
        this.inventoryRepository = inventoryRepository;
    }

    public StockSummary refreshAndRead(String sku) {
        // This call is this.findStock(...), bypassing the proxy.
        return this.findStock(sku);
    }

    @Transactional(readOnly = true)
    public StockSummary findStock(String sku) {
        InventoryItem item = inventoryRepository.findBySku(sku)
                .orElseThrow(() -> new InventoryNotFoundException(sku));
        return new StockSummary(item.getSku(), item.getAvailableQuantity());
    }
}
```

If `refreshAndRead` is invoked through the proxy, the outer call can be intercepted. However, the internal call `this.findStock(...)` runs directly on the target object, so advice attached to `findStock` is not triggered in proxy mode. This applies to transactions and proxy-based Spring AOP mechanisms, including method security.

The maintainable solution is to extract the advised operation into another bean and inject that bean. Self-injection or `AopContext.currentProxy()` can address certain special cases, but they tightly couple code to AOP and make testing harder. Use them only after carefully weighing the trade-offs.

## Registering Callbacks Programmatically

When you need explicit control over name, schema, or invocation behavior, you can create a `FunctionToolCallback` from a service method reference. The key is that the method reference must be taken from a Spring-injected bean, because it retains that exact reference:

```java
public record StockLookupRequest(String sku) {
}
```

```java
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.function.FunctionToolCallback;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class InventoryToolConfiguration {

    @Bean
    ToolCallback lookupStockTool(InventoryService inventoryService) {
        return FunctionToolCallback.builder(
                        "lookupStock",
                        (StockLookupRequest request) -> inventoryService.findStock(request.sku()))
                .description("Look up current stock quantity by SKU code.")
                .inputType(StockLookupRequest.class)
                .build();
    }
}
```

Then inject the callback and pass it to `ChatClient` using `.tools(lookupStockTool)`. `FunctionToolCallback` fits well when you want to use lambdas, functions, or method references. If the lambda calls a method on the injected `inventoryService`, the call still passes through the service proxy. If the lambda closes over a target created with `new`, transactions and method security may not be applied.

With Spring AI 2.x, register `ToolCallback` explicitly when choosing the function-based approach. The older approach using bare `Function` beans and `toolNames(...)` has been removed. For existing Java methods, `@Tool` is usually more concise; `MethodToolCallback` fits when you need to configure callbacks explicitly from a `Method` and `toolObject`.

## Access Control and User Context

The model only generates tool names and arguments. The model is not a trusted source for identity or permissions. Never let the model declare `userId`, `tenantId`, roles, or authorities and use those values to make access decisions.

For an incoming HTTP request, the application authenticates the user in the security filter chain. When the tool executes synchronously within that same request, the service can use the current `SecurityContext` to enforce method security. The service must also check permissions on the specific resource being accessed—for instance, whether the user is allowed to view SKUs belonging to their tenant.

If the tool flow runs asynchronously, via an executor, or is resumed by a background job, do not assume `SecurityContext` propagates automatically to another thread. Explicitly design context and authenticated identity propagation, or create a service principal with scoped permissions for that job. Never take identity from model-generated content.

Spring AI provides `ToolContext` to carry application-supplied data to tool execution; this data is not sent to the model as part of the tool schema. It can be used for correlation IDs, application-authenticated tenant context, or request metadata. However, `ToolContext` does not authenticate identity on its own and does not replace `SecurityContext`, method security, or permission checks inside the service.

## Transactions Should Scope Business Operations

A tool-calling loop can involve multiple model calls and multiple tool executions. Do not open a database transaction and hold it across the entire conversation loop, because model or network wait times can be long and hold connections/locks unnecessarily.

Place transactions on the service method that executes a cohesive unit of work:

- Read-only lookups can use `@Transactional(readOnly = true)` when a transaction is needed.
- Updating an aggregate or writing multiple tables within one business operation should live in a single service method with an explicit transaction.
- Never let the model decide commit, rollback, or pass transaction objects.
- If a service throws an exception, let the transaction interceptor apply rollback policy; remember that default rollback typically applies to unchecked exceptions and `Error`, whereas checked exceptions require configuring `rollbackFor` when needed.

If an operation has external side effects such as sending emails or calling payment gateways, a database transaction cannot automatically roll back those side effects. Use outbox patterns, idempotency keys, workflows, or domain-appropriate compensation mechanisms rather than assuming a single transaction spans every system.

## Handling Errors from Tools and Services

Services should throw meaningful business exceptions for the application, such as `InventoryNotFoundException` or `AccessDeniedException`. The tool layer and Spring AI then handle them according to the chosen policy.

Spring AI provides `ToolExecutionExceptionProcessor`. Under the default configuration in Spring AI 2.x, the message of a `RuntimeException` can be sent back to the model so the model can explain or adjust; checked exceptions and `Error` are rethrown. You can set `spring.ai.tools.throw-exception-on-error=true` to propagate errors to the caller, or supply a custom processor.

Do not include SQL, stack traces, table names, tokens, credentials, or other users' data in exception messages that might be sent to the model. Use error codes and sanitized messages, such as "No product found for the provided SKU code." For authorization errors, avoid revealing whether a resource exists if policy requires hiding that information.

When method security denies a call, the service body must not execute. Ensure exceptions are handled at the chat/application layer so the user receives an appropriate response. A failed tool call must never be interpreted as a successful business action.

## Testing the Path Through Beans and Proxies

Tests that only call `new InventoryTools(...)` directly do not verify the Spring context, proxies, or transactions. You should have integration tests that boot a real `ApplicationContext` and verify execution paths through managed beans.

Recommended test groups:

| Test | What to Verify |
|---|---|
| Tool registration | `ChatClient` receives the expected bean or `ToolCallback` and the model sees the expected names/schemas |
| Dependency injection | Tool adapter uses the Spring-injected service bean rather than instantiating a target with `new` |
| Proxy invocation | Service bean is proxied when transaction/method security is active; calls from the tool pass through the proxy |
| Authorization allow | Users with matching authorities can invoke the service and receive valid DTOs |
| Authorization deny | Users lacking authorities are rejected before the repository executes queries or writes |
| Transaction rollback | When a business operation fails, changes within the transaction roll back per configuration |
| Self-invocation | Tests catch internal calls that fail to trigger advice; service structure is split into separate beans if needed |
| Input validation | Blank, malformed, or invalid SKUs are rejected on the server even when the model produces valid JSON |
| Error conversion | Tool errors are converted into safe messages or rethrown to the caller as configured |

Example checking a proxy in an integration test:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.springframework.aop.support.AopUtils;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.junit.jupiter.api.Test;

@SpringBootTest
class InventoryToolIntegrationTest {

    @Autowired
    InventoryService inventoryService;

    @Autowired
    InventoryTools inventoryTools;

    @Test
    void serviceIsManagedBySpringAndCanBeProxied() {
        assertThat(AopUtils.isAopProxy(inventoryService)).isTrue();
        assertThat(inventoryTools).isNotNull();
    }
}
```

This test only confirms that the service bean is a proxy under the test configuration. Additional behavioral tests are needed to verify denied permissions, transaction rollbacks, and repository calls. A test asserting only `isAopProxy` does not prove all annotations were applied properly.

## Checklist When Designing a Business Tool

Before exposing a tool to the model, verify:

1. Does `@Tool` clearly describe its purpose and when it should be used?
2. Does `@ToolParam` describe the name, type, and requiredness of each parameter?
3. Is the tool adapter an injected Spring bean, and does it avoid holding per-user state in a singleton?
4. Is the business service invoked through a Spring-managed bean/proxy reference?
5. Are access permissions checked in the service or policy layer based on an authenticated identity?
6. Does each transaction scope a single business unit of work with appropriate rollback semantics?
7. Are inputs validated on the server, and are outputs restricted to safe DTOs?
8. Are exceptions sent to the model or caller sanitized so no internal details leak?
9. Are there integration tests verifying the path through proxies, authorization, and transactions?

## Conclusion

`@Tool` and `@ToolParam` establish the contract for the model to request a Java capability with structured arguments. Spring AI turns calls into `ToolCallback` instances and executes the methods. For transactions, method security, and AOP mechanisms to work properly, tools must use Spring-managed beans and call business services through injected proxy references. Place business rules in separate services, avoid manual target instantiation or self-invocation, revalidate every argument, and test proxy behavior in a real `ApplicationContext`. This organization keeps the AI integration thin while preserving business guarantees at the proper application layer.

## References

- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/2.1/api/tools.html) — `@Tool`, `@ToolParam`, `MethodToolCallback`, `FunctionToolCallback`, `ToolCallback`, `ToolContext`, and exception processing.
- [Spring Framework — Proxying Mechanisms](https://docs.spring.io/spring-framework/reference/core/aop/proxying.html) — JDK/CGLIB proxies, final/private method limitations, and self-invocation.
- [Spring Framework — Using `@Transactional`](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html) — transaction annotations and proxy mode.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html) — enabling `@EnableMethodSecurity` and applying `@PreAuthorize` on service beans.

# Dependency Injection for Tool Classes

A method annotated with **@Tool** can call business services just like any other Java method. When a tool needs to query a data store, call an internal API, or invoke a business processing component, the class containing the tool needs to receive those dependencies from Spring. This is the role of dependency injection (DI).

In Spring AI, you can register a class containing **@Tool** methods as a Spring bean and pass that bean into a **ChatClient** request. Spring manages object creation and dependency wiring; Spring AI uses the provided object to expose tool definitions and dispatch calls. As a result, the tool class stays focused on translating model inputs into business calls, while business services remain managed according to the application's Spring architecture.

## 1. Objectives and Architecture

After this lesson, you will be able to:

- Explain why a tool class should be managed by Spring.
- Use constructor injection to pass services or repositories into a tool class.
- Register a tool class using **@Component** or a **@Bean** method.
- Inject a tool class into a conversation orchestration service and supply it via **ChatClient.tools(...)**.
- Design tool beans that do not hold per-user or per-request state.
- Unit test the tool class independently and verify Spring dependency wiring.

We will use an example tool that looks up inventory by SKU. The tool only reads sellable quantity and stock availability. The tool class calls a business interface; the implementation of that interface uses a repository to read data.

~~~mermaid
flowchart TD
    U[User] --> A[InventoryAssistant]
    A --> C[ChatClient]
    C --> M[Model]
    M -->|Tool call: sku| C
    C --> T[InventoryTools]
    T --> S[InventoryQueryService]
    S --> R[ProductRepository]
    R --> D[(Database)]
    S --> T
    T --> C
    C --> M
    M --> A
    A --> U
~~~

Spring is responsible for creating and wiring beans such as **InventoryTools**, **InventoryQueryService**, and **ProductRepository**. Spring AI uses the tool object when processing chat requests. The model only selects tools and generates arguments; it does not instantiate beans, invoke constructors, or access repositories directly.

## 2. Why Use Dependency Injection?

Suppose the tool class instantiates the service itself with the **new** keyword:

~~~java
public class InventoryTools {

    private final InventoryQueryService inventoryQueryService;

    public InventoryTools(ProductRepository productRepository) {
        this.inventoryQueryService =
            new DefaultInventoryQueryService(productRepository);
    }
}
~~~

This style forces the tool class to decide which implementation to use and assemble one of its dependencies manually. When the service later needs configuration, caching, transactions, or another dependency, the tool class has to construct the entire object graph itself. Testing also becomes harder because you cannot easily swap the service with a mock or fake.

With DI, the tool class declares its dependency explicitly via its constructor:

~~~java
public class InventoryTools {

    private final InventoryQueryService inventoryQueryService;

    public InventoryTools(InventoryQueryService inventoryQueryService) {
        this.inventoryQueryService = inventoryQueryService;
    }
}
~~~

Spring locates a bean matching **InventoryQueryService**, creates or retrieves an instance according to its configured scope, and passes it to the constructor. The tool class does not need to know how the implementation is constructed.

DI provides several concrete benefits:

- **Separation of concerns:** the tool class coordinates inputs and outputs; the service enforces business rules; the repository handles data access.
- **Easy implementation swapping:** you can use the real implementation in production and a fake or mock in tests.
- **Lifecycle management:** Spring manages bean creation, configuration, injection, and destruction according to its lifecycle.
- **Easy configuration:** dependencies can vary by environment or profile without modifying the tool class.
- **Clarity:** the constructor clearly shows which components the tool class needs in order to operate.

## 3. Declaring the Business Contract

First, define the result type and interface that the tool class will use. The following example is a minimal contract; in a real project, reuse existing models and services if they already provide the same capability:

~~~java
public record InventorySnapshot(
    String sku,
    int availableQuantity,
    boolean available
) {}

public interface InventoryQueryService {
    InventorySnapshot findBySku(String sku);
    // Used when the application needs to scope queries by authenticated tenant.
    InventorySnapshot findBySkuAndTenant(String sku, String tenantId);
}
~~~

The implementation can use a repository:

~~~java
import org.springframework.stereotype.Service;

@Service
public class DefaultInventoryQueryService implements InventoryQueryService {

    private final ProductRepository productRepository;

    public DefaultInventoryQueryService(ProductRepository productRepository) {
        this.productRepository = productRepository;
    }

    @Override
    public InventorySnapshot findBySku(String sku) {
        Product product = productRepository.findBySku(sku)
            .orElseThrow(() -> new ProductNotFoundException(sku));

        int quantity = product.getAvailableQuantity();
        return new InventorySnapshot(
            product.getSku(),
            quantity,
            quantity > 0
        );
    }

    @Override
    public InventorySnapshot findBySkuAndTenant(String sku, String tenantId) {
        Product product = productRepository.findBySkuAndTenant(sku, tenantId)
            .orElseThrow(() -> new ProductNotFoundException(sku));

        int quantity = product.getAvailableQuantity();
        return new InventorySnapshot(
            product.getSku(),
            quantity,
            quantity > 0
        );
    }
}
~~~

In this example, **@Service** registers the implementation as a Spring bean. Spring continues by injecting **ProductRepository** into the service's constructor. At runtime, the dependency chain is wired as:

**InventoryTools → InventoryQueryService → ProductRepository**

The interface makes the tool class depend on a business capability rather than directly on a storage layer. If the data source later moves from a database to a warehouse API, you can supply a different implementation of **InventoryQueryService** without changing the tool contract.

## 4. Registering the @Tool Class as a Spring Bean

The tool class must be managed by Spring for dependency injection to work. With component scanning, the simplest approach is annotating the class with **@Component**:

~~~java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class InventoryTools {

    private final InventoryQueryService inventoryQueryService;

    public InventoryTools(InventoryQueryService inventoryQueryService) {
        this.inventoryQueryService = inventoryQueryService;
    }

    @Tool(
        name = "lookup_inventory",
        description = """
            Look up sellable inventory quantity by SKU code.
            Use when the user asks whether a product is in stock or how many units remain.
            This tool only reads inventory data.
            """
    )
    public String lookupInventory(
            @ToolParam(
                description = "SKU code of the product to look up, e.g., SKU-100"
            ) String sku) {

        InventorySnapshot snapshot =
            inventoryQueryService.findBySku(sku);

        return "SKU: " + snapshot.sku()
            + "\nAvailable quantity: " + snapshot.availableQuantity()
            + "\nIn stock: " + (snapshot.available() ? "Yes" : "No");
    }
}
~~~

Here there are two annotations with distinct purposes:

- **@Component** tells Spring that this is a bean to be discovered and managed.
- **@Tool** tells Spring AI that this method can be exposed as a tool to the model.

Having only **@Tool** does not automatically make a class a Spring bean. Conversely, a class with **@Component** does not automatically turn all of its methods into tools. Both bean registration and tool declaration are needed.

Because the constructor has only a single dependency, the **@Autowired** annotation on the constructor is not needed. Spring automatically uses the single constructor to inject the matching bean. If the class has multiple constructors, clearly indicate which constructor Spring should use or provide an explicit bean configuration.

### Using @Bean Instead of @Component

If you cannot modify the tool class, or want to control bean creation inside a configuration class, you can declare it with **@Bean**:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ToolConfiguration {

    @Bean
    InventoryTools inventoryTools(
            InventoryQueryService inventoryQueryService) {
        return new InventoryTools(inventoryQueryService);
    }
}
~~~

The parameters of the **@Bean** method are also injected by Spring. Spring registers the returned instance as a bean named **inventoryTools**. Choose one registration mechanism for a given class. Do not annotate a class with **@Component** while also declaring a **@Bean** that creates the same class, as that can create two beans and cause injection ambiguity.

## 5. Injecting the Tool Class into a Component Using ChatClient

The tool class is a dependency of the conversation orchestration component. This component receives **ChatClient.Builder** and **InventoryTools** through its constructor:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class InventoryAssistant {

    private final ChatClient chatClient;
    private final InventoryTools inventoryTools;

    public InventoryAssistant(
            ChatClient.Builder chatClientBuilder,
            InventoryTools inventoryTools) {
        this.chatClient = chatClientBuilder.build();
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
~~~

In Spring Boot with proper Spring AI configuration, **ChatClient.Builder** is provided via auto-configuration. The application injects the builder to construct a **ChatClient** using shared configuration. If the project configures `ChatClient` manually, provide the corresponding builder or bean in a configuration class.

When calling **answer(...)**, the **inventoryTools** instance is attached to the current request via **tools(...)**. Spring AI inspects the methods annotated with **@Tool**, creates definitions, and links them to execution callbacks. When the model requests **lookup_inventory**, the callback invokes the method on that exact supplied object.

The dependency injection and tool registration flow can be summarized as:

~~~mermaid
flowchart LR
    B[Spring Container] -->|inject| A[InventoryAssistant]
    B -->|inject| T[InventoryTools]
    B -->|inject| S[InventoryQueryService]
    B -->|inject| R[ProductRepository]
    A -->|tools| T
    T --> S
    S --> R
~~~

Injecting **InventoryTools** into **InventoryAssistant** does not grant the model direct access to the bean. The application actively chooses which tools appear in the chat request, and callbacks execute inside the application's own process.

## 6. Constructor Injection, Setter Injection, and Field Injection

Spring supports several ways to inject dependencies, but constructor injection is usually best suited for services and tool classes.

| Injection Style | Characteristics | Recommendation |
| --- | --- | --- |
| Constructor injection | Dependencies are declared explicitly; supports final fields; easy to instantiate in unit tests | Preferred |
| Setter injection | Dependencies are assigned after object creation; useful for truly optional or reconfigurable dependencies | Use only with a specific reason |
| Field injection | Spring assigns fields directly; dependencies are hidden from the constructor and hard to instantiate standalone | Avoid in business classes |

Setter injection example:

~~~java
import org.springframework.beans.factory.annotation.Autowired;

@Component
public class InventoryTools {

    private InventoryQueryService inventoryQueryService;

    @Autowired
    public void setInventoryQueryService(
            InventoryQueryService inventoryQueryService) {
        this.inventoryQueryService = inventoryQueryService;
    }
}
~~~

The snippet above is valid in certain cases, but the dependency is no longer immutable after object creation. For a tool that always needs a service to operate, constructor injection expresses that requirement much better.

Field injection can make a class look shorter, but reading the constructor no longer reveals what dependencies the class requires. It also makes instantiating the class in unit tests rely on reflection or a Spring test context. Therefore, use constructor injection as the default choice.

## 7. Bean Scope and Concurrency Safety

Spring beans default to **singleton** scope per application context. This means a single instance of a tool class is typically shared across many chat requests. This design works well if the tool class only holds immutable dependencies and stores no state for a conversation.

A tool class should:

- Use **final** fields for injected dependencies.
- Keep tool methods stateless: each invocation processes input arguments and returns a result.
- Never store prompts, conversation history, user IDs, or results of previous requests in mutable fields.
- Never mutate a shared variable while handling a tool call.
- Let business services manage transactions, caching, and data synchronization.

Unsafe example:

~~~java
@Component
public class UnsafeInventoryTools {

    private String currentUserId;

    @Tool(description = "Look up inventory.")
    public String lookup(String sku) {
        // Assign currentUserId for the current request and query.
        // A concurrent request could overwrite this value.
        return "Inventory result";
    }
}
~~~

Because a singleton bean is shared, two concurrent requests can overwrite each other's **currentUserId**. That can lead to querying the wrong data scope. Obtain identity and permissions from the security context or execution context, and pass them explicitly to the business service.

Do not switch the scope to prototype merely to hide the fact that a tool class holds per-request state. Design the tool class to be stateless first. Choose a different scope only when lifecycle requirements genuinely demand it and you understand how Spring AI retains references to callbacks.

## 8. Distinguishing Dependency Injection from ToolContext

DI and **ToolContext** solve two different problems:

- **Dependency injection** provides the components a tool class needs to operate, such as **InventoryQueryService**, repositories, internal clients, or business validators.
- **ToolContext** carries contextual data for a single invocation, such as a tenant ID or user ID authenticated by the application.

Do not inject a per-request value into a field of a singleton tool. Instead, the application supplies contextual data for the call and the method receives **ToolContext**:

~~~java
import org.springframework.ai.chat.model.ToolContext;

@Tool(description = "Look up product inventory within the current tenant scope.")
public String lookupInventory(
        @ToolParam(description = "SKU code to look up") String sku,
        ToolContext toolContext) {

    String tenantId =
        (String) toolContext.getContext().get("tenantId");

    InventorySnapshot snapshot =
        inventoryQueryService.findBySkuAndTenant(sku, tenantId);

    return "SKU: " + snapshot.sku()
        + "\nAvailable quantity: " + snapshot.availableQuantity();
}
~~~

The application can pass context into the chat request:

~~~java
import java.util.Map;

return chatClient.prompt()
    .user(question)
    .tools(inventoryTools)
    .toolContext(Map.of("tenantId", authenticatedTenantId))
    .call()
    .content();
~~~

**authenticatedTenantId** in this example must come from the login session or a server-controlled authentication mechanism. Do not take a tenant ID from user-provided text and treat it as an authenticated identity. The **sku** parameter is business data the model may propose; the tenant ID is trusted context passed in by the application. The service still needs to verify that the user has permission to view that SKU within that tenant.

The **ToolContext** parameter is execution context supplied by Spring AI; it is not a business parameter the model must generate in the JSON input. Consequently, the tool schema still asks only for the SKU.

## 9. Testing the Tool Class and DI Configuration

Constructor injection lets you unit test the tool class without starting the full Spring context. You can mock the service, pass it to the constructor, and invoke the method directly:

~~~java
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.mockito.Mockito;

class InventoryToolsTest {

    private final InventoryQueryService inventoryQueryService =
        Mockito.mock(InventoryQueryService.class);

    private final InventoryTools inventoryTools =
        new InventoryTools(inventoryQueryService);

    @Test
    void returnsInventoryForSku() {
        when(inventoryQueryService.findBySku("SKU-100"))
            .thenReturn(new InventorySnapshot("SKU-100", 5, true));

        String result = inventoryTools.lookupInventory("SKU-100");

        assertTrue(result.contains("SKU-100"));
        assertTrue(result.contains("5"));
        verify(inventoryQueryService).findBySku("SKU-100");
    }
}
~~~

This unit test verifies that the tool class forwards input and formats results from the service as expected. It does not test component scanning or Spring bean creation. For the DI wiring, write a small Spring context test to confirm:

- **InventoryTools** is registered as a bean.
- **InventoryQueryService** has exactly one injectable implementation.
- **ProductRepository** is wired into the service implementation.
- **InventoryAssistant** receives **ChatClient.Builder** and **InventoryTools**.

When multiple implementations of the same interface exist, Spring may not know which bean to inject. You can disambiguate using **@Primary**, **@Qualifier**, or appropriate bean configuration. Do not resolve ambiguity by injecting a concrete implementation class into the tool class if the architectural goal is to depend on the interface.

## 10. Common Errors When Configuring Dependency Injection

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| No bean found for constructor | Implementation is not registered or lies outside component scan | Check **@Service**, **@Repository**, **@Component**, and package scanning |
| Multiple beans of the same type | Multiple implementations implement the interface | Select with **@Primary** or **@Qualifier** |
| Tool class not found | Not registered as a Spring bean | Add **@Component** or declare **@Bean** |
| Method missing from tool list | Missing **@Tool** or object was not passed to the request | Check annotations and **ChatClient.tools(...)** |
| Dependency is null | Instantiated via **new** outside Spring or misused field injection | Let Spring manage the bean and use constructor injection |
| User data leaks across requests | Singleton bean stores mutable state | Remove per-request state from fields; use invocation context |
| Wrong implementation injected | Multiple beans of the same type without a selection rule | Check qualifiers or primary configuration |

When startup fails because a dependency cannot be found, read the top of the bean creation error to identify the missing constructor parameter and bean type. Do not add annotations blindly; trace the dependency chain from the tool class down to services and repositories.

## 11. Design Principles

1. **A tool class should depend on business services.** Avoid calling repositories directly from the tool class if queries require business rules or are reused elsewhere.
2. **Prefer interfaces at business boundaries.** This makes swapping implementations and testing easier.
3. **Use constructor injection.** Declare dependencies as final fields and never instantiate services with `new`.
4. **Register a bean once.** Choose either component scanning or `@Bean` configuration for a single instance in that role.
5. **Keep tool beans stateless.** Do not store per-user or per-conversation data in singleton fields.
6. **Separate dependencies from request context.** Services are long-lived dependencies; tenant and user IDs are per-call data that must come from trusted sources.
7. **Keep execution authority in the application.** Tool definitions tell the model how to request a call; services and security layers verify permissions and carry out business operations.

## Practice Exercise

Create a **CustomerTools** class with a read-only method to look up a customer's name and account status by customer ID.

Requirements:

- Define a **CustomerQueryService** interface with a lookup method.
- Create a service implementation and register it with **@Service**.
- Register **CustomerTools** with **@Component** and inject the service via constructor.
- Annotate the lookup method with **@Tool** and describe the customer ID with **@ToolParam**.
- Inject **CustomerTools** into an assistant service and pass it via **ChatClient.tools(...)**.
- Write a unit test with a mock service to verify output and a Spring context test to verify wiring.
- If customer data is partitioned by tenant, retrieve the tenant from authenticated context and check permissions in the service.

Once finished, check whether any class creates dependencies with **new**, whether the tool bean holds per-request state, and whether every data access path goes through authorization checks.

## Takeaways

A class containing **@Tool** remains a standard component of a Spring application. Register it as a bean with **@Component** or **@Bean**, inject services via constructor, and supply the bean to **ChatClient.tools(...)**. Spring manages dependencies and lifecycle; Spring AI exposes tools and dispatches callbacks; business services execute queries and verify permissions. Keep tool beans stateless so concurrent requests never accidentally share contextual data.

## References

- [Spring AI Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring Framework Reference — Dependency Injection](https://docs.spring.io/spring-framework/reference/core/beans/dependencies/factory-collaborators.html)
- [Spring Framework Reference — Component Scanning](https://docs.spring.io/spring-framework/reference/core/beans/classpath-scanning.html)

# Supported Instance, Static, and Access Modifier Methods

In Spring AI, a Java method can become a tool by annotating it with `@Tool`. That method does not have to be `public`, nor does it have to be an instance method. Spring AI supports `public`, `protected`, package-private, and `private` methods; methods can be instance or `static`.

What needs to be decided when designing a tool is whether the method requires an object's state and dependencies, how the application instantiates or retrieves that object, and where the enclosing class resides. The access modifiers supported by Spring AI do not bypass Java access rules when the application instantiates the class, nor do they automatically resolve reflection constraints in native image environments.

This lesson focuses on how Spring AI handles method types and access modifiers, how to register them with `ChatClient` or `MethodToolCallback`, and suitable choices when building business tools.

## After This Lesson, You Will Be Able To

- Distinguish tools declared on instance methods from `static` methods.
- Know the method visibility levels supported by Spring AI.
- Distinguish method visibility from the accessibility and instantiation of the enclosing class.
- Choose an appropriate tool registration approach: passing a tool object to `ChatClient` or building a `MethodToolCallback` directly.
- Recognize reflection requirements when packaging an application as a GraalVM native image.
- Design testable tools with clear dependencies that do not hold request state in shared fields.

## Which Method Forms Does Spring AI Support?

With the annotation-based approach, Spring AI can build a tool from a method annotated with `@Tool`. According to the Spring AI 1.0 documentation, that method can be:

- **Instance method:** requires an object to execute and can use instance dependencies or state.
- **Static method:** invoked on the class, requiring no enclosing object instance to execute.
- **Public, protected, package-private, or private:** Spring AI can discover and invoke the method via reflection.

The enclosing class can be a top-level class or a nested class. The class can also have varying access levels, as long as it is accessible where the application needs to instantiate or register the tool. In Java, a top-level class can only be `public` or package-private; `private` and `protected` apply only to nested classes.

| Attribute | Supported Forms | Things to Note |
|---|---|---|
| Method kind | Instance, `static` | Instance needs an object; static needs no object to invoke |
| Method visibility | `public`, `protected`, package-private, `private` | Spring AI uses reflection to execute the method |
| Enclosing class | Top-level or nested class | The class must be accessible where the tool is created or registered |
| Return type | `void` or serializable type | Return value is converted into a result sent to the model |
| Parameters | Many standard Java types | Parameters are mapped to JSON schema; certain special types are unsupported |

Thus, a private method can still be a tool. However, Spring AI's ability to invoke a private method does not mean every private class can be instantiated from anywhere in Java code. These two concerns must be evaluated separately.

## Instance Methods: Common Choice for Business Tools

Instance methods are appropriate when a tool needs Spring-managed dependencies such as repositories, services, HTTP clients, configuration, or other business components.

For example, an order status lookup tool needs to call `OrderQueryService`:

~~~java
@Component
public class OrderTools {

    private final OrderQueryService orderQueryService;

    public OrderTools(OrderQueryService orderQueryService) {
        this.orderQueryService = orderQueryService;
    }

    @Tool(description = "Look up the status of an order by order ID")
    public OrderStatus getOrderStatus(
            @ToolParam(description = "Order ID to look up") String orderId) {

        return orderQueryService.getStatus(orderId);
    }
}
~~~

Here:

- `OrderTools` is a Spring bean created through dependency injection.
- `getOrderStatus` is an instance method, so it can access the object's `orderQueryService` field.
- `@Tool` marks the method as a capability that the model can request to call.
- `@ToolParam` describes the meaning of the `orderId` parameter, helping Spring AI generate the input schema for the model.

When registering tools declaratively, pass the Spring-created object to `ChatClient`:

~~~java
String answer = chatClient.prompt()
        .user("Check the status of order DH-1024")
        .tools(orderTools)
        .call()
        .content();
~~~

Spring AI builds `ToolCallback` instances from the `@Tool`-annotated methods on the provided object. Therefore, when a tool needs a repository or service, pass the dependency-injected bean rather than instantiating the object with `new` in multiple places.

### Why Are Instance Methods Often Suited for Business Logic?

A business tool is usually a thin adapter between the model's request and an existing service. Instance methods allow the adapter to receive dependencies via constructor injection:

~~~java
@Component
public class CustomerTools {

    private final CustomerQueryService customerQueryService;
    private final AccessPolicy accessPolicy;

    public CustomerTools(
            CustomerQueryService customerQueryService,
            AccessPolicy accessPolicy) {
        this.customerQueryService = customerQueryService;
        this.accessPolicy = accessPolicy;
    }

    @Tool(description = "Look up customer details by customer ID")
    private CustomerSummary findCustomer(
            @ToolParam(description = "Customer ID") String customerId,
            ToolContext toolContext) {

        String userId = (String) toolContext.getContext().get("userId");

        accessPolicy.requireCanViewCustomer(userId, customerId);
        return customerQueryService.getSummary(customerId);
    }
}
~~~

The `findCustomer` method is `private`, yet Spring AI can still invoke it. It uses the instance's dependencies to enforce permissions and query data. `ToolContext` carries application-supplied context; it is not a parameter the model declares in JSON.

Note that Spring beans typically default to singleton scope. Having an instance method does not mean a new object is created for each tool call. Do not store per-user data or per-request state in mutable fields of a tool bean. Pass context through appropriate parameters such as `ToolContext`, and let business services verify permissions on the server side.

## Static Methods: Suited for Stateless Operations Without Instance Dependencies

Static methods are suitable when the operation is a standalone utility function that requires no injected dependencies and no object state.

Example of a reference code normalization function:

~~~java
public final class ReferenceCodeTools {

    private ReferenceCodeTools() {
    }

    @Tool(description = "Normalize a reference code to uppercase and trim extra whitespace")
    public static String normalizeReference(
            @ToolParam(description = "Reference code to normalize") String value) {

        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Reference code must not be blank");
        }

        return value.trim().toUpperCase(Locale.ROOT);
    }
}
~~~

The `normalizeReference` method reads no object fields and calls no external dependencies. Its output depends solely on its input parameters, so a static method can be a reasonable choice for simple data transformations.

However, do not turn every tool into a static method just to avoid creating a bean. If a tool needs a database, HTTP client, configuration, authorization checks, or business logic, an instance method with constructor injection is generally easier to manage and test.

### Registering a Static Method with MethodToolCallback

When you need to create a callback directly from a method, Spring AI provides `MethodToolCallback`. For a static method, you do not need to supply `toolObject`:

~~~java
Method method = ReflectionUtils.findMethod(
        ReferenceCodeTools.class,
        "normalizeReference",
        String.class
);

if (method == null) {
    throw new IllegalStateException("normalizeReference not found");
}

ToolCallback callback = MethodToolCallback.builder()
        .toolDefinition(
                ToolDefinitions.builder(method)
                        .description("Normalize a reference code")
                        .build()
        )
        .toolMethod(method)
        .build();
~~~

You can then pass the callback into a `ChatClient` request:

~~~java
String result = chatClient.prompt()
        .user("Normalize reference code ab- 1024")
        .toolCallbacks(callback)
        .call()
        .content();
~~~

In this example:

- `toolMethod(method)` specifies the Java method to execute.
- `toolDefinition(...)` defines the tool's name, description, and input schema.
- `toolObject(...)` is omitted because the method is static.

If the method is an instance method, the builder requires the object containing the method:

~~~java
ToolCallback callback = MethodToolCallback.builder()
        .toolDefinition(
                ToolDefinitions.builder(instanceMethod)
                        .description("Look up order status")
                        .build()
        )
        .toolMethod(instanceMethod)
        .toolObject(orderTools)
        .build();
~~~

`MethodToolCallback` is useful when creating callbacks dynamically, customizing tool definitions, or registering methods without relying entirely on declarative tool object passing. If you only need to use a stable group of `@Tool`-annotated methods, passing the bean to `ChatClient` is usually cleaner.

## Method Visibility: Public Is Not Mandatory

In Java, visibility determines where source code can access a member under language rules. Spring AI uses reflection to discover and invoke methods declared as tools, so methods do not have to be public.

### Public

A public method can be called from anywhere that has access to the class. This declaration is easy to spot when reading code and fits well if the method is also part of the class's public API.

~~~java
@Tool(description = "Get the exchange rate for a currency pair")
public ExchangeRate getExchangeRate(String currencyPair) {
    return exchangeRateService.find(currencyPair);
}
~~~

### Protected

A protected method can be accessed by classes in the same package and by subclasses under Java rules. Spring AI still supports this method as a tool.

~~~java
@Tool(description = "Look up a customer's transaction limit")
protected TransactionLimit getTransactionLimit(String customerId) {
    return limitService.getLimit(customerId);
}
~~~

### Package-private

When no modifier is declared, the method has package-private visibility. Code in the same package can access the method under Java rules.

~~~java
@Tool(description = "Check customer verification status")
CustomerVerificationStatus getVerificationStatus(String customerId) {
    return verificationService.getStatus(customerId);
}
~~~

Package-private can be fitting when a tool is an internal module implementation detail and does not need to be part of the class's public API.

### Private

A private method can only be accessed directly from inside its declaring class under Java rules. Spring AI can still invoke private methods via reflection.

~~~java
@Tool(description = "Check whether a reference code is valid")
private boolean isReferenceValid(String reference) {
    return reference != null && reference.matches("[A-Z]{2}-\\d{4}");
}
~~~

Private methods are useful when keeping implementation details encapsulated within the class. However, consider maintainability: a private tool can be harder to discover when readers only scan public APIs. Clear `@Tool` descriptions and tool registration tests help clarify intent.

| Visibility | Supported by Spring AI as `@Tool`? | Java Access Scope |
|---|---|---|
| `public` | Yes | Anywhere the class is accessible |
| `protected` | Yes | Same package and subclasses under Java rules |
| Package-private | Yes | Same package |
| `private` | Yes | Within the declaring class |

Choose visibility according to class design and usage scope in your application code. There is no need to make a method public solely so Spring AI can recognize it.

## Visibility of the Enclosing Tool Class

Method visibility and class visibility are two separate issues. Even though Spring AI supports private methods, application code must still have a way to obtain or instantiate an object if the method is an instance method.

Common class forms:

- **Top-level public class:** can be referenced from other packages if package and module rules allow.
- **Top-level package-private class:** can only be referenced directly within the same package.
- **Static nested class:** can be referenced without an outer class instance; nested class visibility follows its declared modifier.
- **Non-static inner class:** requires an outer class instance to instantiate the inner class.
- **Private nested class:** can only be accessed directly from permitted scopes inside the enclosing class; the tool registration site must be able to create or obtain a valid instance.

Example of a static nested class:

~~~java
public class SupportToolContainer {

    @Component
    public static class TicketTools {

        private final TicketQueryService ticketQueryService;

        public TicketTools(TicketQueryService ticketQueryService) {
            this.ticketQueryService = ticketQueryService;
        }

        @Tool(description = "Look up a support ticket by ID")
        private TicketSummary getTicket(String ticketId) {
            return ticketQueryService.getSummary(ticketId);
        }
    }
}
~~~

A static nested class does not require an instance of `SupportToolContainer` to be instantiated. If using a nested class as a Spring bean, ensure class structure and component scanning align with your application configuration. In most projects, a dedicated top-level class per tool group is easier to locate and manage.

For instance methods, the registration path needs an object:

~~~java
ChatClient chatClient = ChatClient.builder(chatModel)
        .build();

String answer = chatClient.prompt()
        .user("Look up support ticket TK-100")
        .tools(ticketTools)
        .call()
        .content();
~~~

If the class is inaccessible at the instantiation site, adjust the package/class structure or supply the bean from a configuration with appropriate access. Changing the method's modifier does not resolve an enclosing class that cannot be instantiated.

## Choosing Instance vs. Static in Practice

| Tool Requirement | Suitable Choice | Reason |
|---|---|---|
| Query database via repository | Instance method | Needs injected dependency |
| Call API via HTTP client | Instance method | Uses Spring-managed client, configuration, and timeouts |
| Check permissions or business policy | Instance method | Needs service and application context |
| Normalize string with fixed rules | Static method may fit | Requires no state or dependencies |
| Pure value transformation | Static method may fit | Output depends only on parameters |
| Build callback from method chosen at runtime | `MethodToolCallback` | Can specify method and object explicitly |

Quick questions to help choose:

1. Does the method need an injected repository, service, or client? If yes, use an instance method.
2. Does the result depend on object state? If yes, use an instance method and manage per-request state in the proper place.
3. Is the method genuinely a pure computation independent of configuration or services? If yes, a static method may fit.
4. Is the tool class created and managed by Spring? If yes, passing the bean to `ChatClient` keeps dependency injection working properly.
5. Do you need to construct tools dynamically from a `java.lang.reflect.Method`? If yes, consider `MethodToolCallback`.

Do not use static fields to store user IDs, tenant IDs, access tokens, or conversation data. Static state is shared across calls and can leak data between users. For singleton instance beans as well, never store request state in mutable fields. Both method styles must be designed to be safe under concurrent requests.

## Reflection and GraalVM Native Image

Invoking private methods or non-public methods typically relies on reflection. In applications running on a standard JVM, Spring AI supports methods declared as tools under the rules described above. When compiling Ahead-of-Time or building a GraalVM native image, reflection must be declared so the build tool knows which members will be accessed at runtime.

Spring AI provides AOT support for classes containing `@Tool` methods when the class is a Spring bean, such as one annotated with `@Component`. If the class is not a Spring bean, you must supply the corresponding reflection hint. The Spring AI 1.0 documentation illustrates this with `@RegisterReflection`:

~~~java
@RegisterReflection(
        memberCategories = MemberCategory.INVOKE_DECLARED_METHODS
)
public class UtilityTools {

    @Tool(description = "Normalize a reference code")
    private static String normalize(String value) {
        return value.trim().toUpperCase(Locale.ROOT);
    }
}
~~~

Specific imports include the annotation and member category from Spring AOT. Verify the exact API for the Spring Framework/Spring Boot version used by your project. Reflection hints should match the methods actually invoked; do not open reflection across the entire classpath when only a small group of methods needs it.

If the application runs only on the JVM, no extra native image configuration is needed merely because a method has private visibility. If the project deploys a native image, verify the AOT build and run tests on the native binary to catch missing reflection metadata.

## Method Signature Limitations

Spring AI supports many common parameter and return types such as primitives, POJOs, enums, lists, arrays, and maps. Return values must be serializable to be sent back to the model; a method can return `void` if it only performs an action.

However, the Spring AI 1.0 documentation lists several types not yet supported as parameters or return types of method-based tools:

- `Optional`;
- asynchronous types such as `CompletableFuture` and `Future`;
- reactive types such as `Mono`, `Flux`, and `Flow`;
- functional types such as `Function`, `Supplier`, and `Consumer`.

If you need tools based on `Function`, `Supplier`, or `Consumer`, use `FunctionToolCallback` instead of declaring them as parameters/return types of a method-based tool. For data that may be absent, use schema-supported types alongside `@ToolParam(required = false)` or `@Nullable` instead of `Optional`.

### `@ToolParam` Is Independent of Instance vs. Static

Whether a method is instance or static, parameters exposed to the model are described through the same schema mechanism. For example:

~~~java
@Tool(description = "Find a product by SKU and display language")
public ProductSummary findProduct(
        @ToolParam(description = "Exact SKU code") String sku,
        @ToolParam(description = "Language code, e.g., vi or en", required = false)
        String locale) {

    return productService.findSummary(sku, locale);
}
~~~

By default, parameters are required. You can mark a parameter optional with `@ToolParam(required = false)` or `@Nullable`. Descriptions should state format, value range, and usage conditions. The input schema is the contract with the model; business validation must still run in the application.

`ToolContext` can be passed to the method to provide internal data determined by the application. This data is not a JSON field for the model to supply. Thus, a method can use `ToolContext` alongside business parameters whether it is instance or static, provided the registration style and method signature match your Spring AI version.

## Testing Method-Based Tools

Tests should verify both method discovery and callback execution behavior.

- **Registration checks:** verify that `@Tool` methods become callbacks and tool names do not collide within the request's tool set.
- **Visibility checks:** verify that required public, protected, package-private, or private methods can be invoked by Spring AI in your project setup.
- **Instance checks:** verify that the callback uses the expected object and injected dependencies.
- **Static checks:** verify that the callback executes without supplying a `toolObject`.
- **Schema checks:** verify that parameter names, descriptions, data types, and required/optional status match expectations.
- **Concurrency checks:** verify that the tool does not use shared mutable state to hold per-request data.
- **AOT checks:** if shipping a native image, run tests on the native binary to detect missing reflection hints.

A focused test for an instance method can verify that the service is called once with the input ID:

~~~java
@Test
void shouldLookupOrderThroughInjectedService() {
    when(orderQueryService.getStatus("DH-1024"))
            .thenReturn(OrderStatus.SHIPPED);

    OrderStatus result = orderTools.getOrderStatus("DH-1024");

    assertThat(result).isEqualTo(OrderStatus.SHIPPED);
    verify(orderQueryService).getStatus("DH-1024");
}
~~~

Testing the service directly verifies business logic. In addition, write callback or integration tests to confirm Spring AI actually creates and invokes the tool per the schema. Do not treat a unit test calling the Java method directly as full proof that reflection, schema generation, and tool registration all work.

## Common Design Mistakes

**Assuming methods must be public.** Spring AI supports multiple access levels. Choose visibility to fit your class design, then test the actual registration path.

**Using static methods to access Spring-managed dependencies.** Static methods have no instance to receive constructor injection. Use instance methods and inject services via constructor.

**Using a private class and trying to instantiate it from another package.** Spring AI can invoke private methods, but Java still enforces class access rules. Ensure the class can be instantiated or the bean can be injected at the registration site.

**Passing a new object instead of an injected bean.** If a tool needs a repository or client, `new ToolClass()` bypasses dependency injection. Pass the Spring-managed bean.

**Storing user data in static fields or mutable singleton fields.** Multiple requests can share the same object. Pass context per request and keep tool beans stateless.

**Using unsupported method signatures.** Avoid `Optional`, `Mono`, or `CompletableFuture` as parameters/return types of method-based tools per Spring AI 1.0's limitation list. Choose serializable types or Function API callbacks.

**Forgetting reflection metadata when building a native image.** A method that works on the JVM may fail to invoke in a native image if hints are missing. Verify AOT builds and register reflection as required.

## Design Takeaways

Spring AI allows `@Tool` methods to be instance or static and supports `public`, `protected`, package-private, and `private` access levels. Instance methods fit business tools needing dependency injection; static methods fit standalone operations needing no object state. Private methods can still be called via reflection, but the enclosing class must remain accessible where the application instantiates or registers the tool.

Choose class structure, callback registration style, and visibility according to the tool's responsibility. For projects targeting native images, add and verify reflection metadata. For all method types, keep business logic in appropriate services, validate inputs and permissions on the application side, and test both the method and the callback the model uses.

## References

- [Spring AI 1.0 Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/1.0/api/tools.html)
- [Spring AI Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)

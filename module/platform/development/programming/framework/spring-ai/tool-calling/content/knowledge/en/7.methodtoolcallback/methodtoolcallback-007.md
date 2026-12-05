# MethodToolCallback

## Evaluating Reflection, Proxies, and AOT Compilation Capability

`MethodToolCallback` lets you turn a Java method into a `ToolCallback` by providing a `Method`, a `ToolDefinition`, and a target object. This approach is useful when you need to register tools programmatically, select methods from configuration, or construct tool definitions at application startup. In return, the application must understand how the method is discovered and invoked via reflection, whether the target object might be a Spring AOP proxy, and what metadata GraalVM native image needs to retain the method and proxy.

In the `SPRING_AI_TOOL_CALLING` module, the model only sees the tool name, description, and JSON Schema. Reflection, method invocation, authorization checks, and business processing all happen inside the application. This lesson focuses on three technical concerns that commonly arise when using `MethodToolCallback`: reflection, proxies, and Ahead-of-Time (AOT) compilation.

### 1. What Does `MethodToolCallback` Do?

Spring AI provides three common ways to define tools:

| Definition Approach | How It Works | When to Use |
| --- | --- | --- |
| `@Tool` | Annotate the method; Spring AI creates the callback and schema | The application owns the method and wants inline declarative registration |
| `MethodToolCallback` | Provide `Method`, target object, and tool definition via builder | Need to select methods programmatically, dynamically create tools from known methods, or customize metadata |
| `FunctionToolCallback` | Wraps `Function`, `Supplier`, `Consumer`, `BiFunction`, or a method reference | Already have a strongly typed function and do not need reflection-based method selection |

All three approaches produce a `ToolCallback` and participate in the same tool calling mechanism. `MethodToolCallback` is the lower-level option because the author explicitly specifies which method is exposed and which object executes it.

A `MethodToolCallback` requires these core components:

- `toolMethod`: the `java.lang.reflect.Method` object representing the method to invoke.
- `toolObject`: the instance containing that method. Required for instance methods and optional for static methods.
- `toolDefinition`: the tool name, description, and input JSON Schema seen by the model.
- `toolMetadata`: metadata controlling how the framework handles the tool, such as `returnDirect`.
- `toolCallResultConverter`: converts the method's return value into a string sent to the model; if not configured, Spring AI uses the default converter.

Minimal example:

```java
Method method = ReflectionUtils.findMethod(
    WeatherTools.class, "getWeather", String.class);

ToolCallback callback = MethodToolCallback.builder()
    .toolDefinition(ToolDefinitions.builder(method)
        .description("Look up the weather for a city.")
        .build())
    .toolMethod(method)
    .toolObject(new WeatherTools())
    .build();
```

`toolObject` is the instance that `Method.invoke(...)` calls. For instance methods, pass the exact object capable of receiving the selected method. For static methods, no target object is needed.

### 2. Reflection Happens at Two Points

Reflection typically occurs both when creating the callback and when the callback runs.

**At callback initialization time**, the application locates the method from the class and parameter signature. `ReflectionUtils.findMethod(...)` is a convenient way to look up a method by name and parameter types. Afterward, `ToolDefinitions.builder(method)` can use the method metadata to generate the tool definition and JSON Schema.

**At callback execution time**, Spring AI converts JSON input into Java arguments, then invokes the method through the `Method` object. The return value is converted into a string via `ToolCallResultConverter` for inclusion in the tool response.

```mermaid
flowchart TD
    A[Application startup] --> B[Find Method with ReflectionUtils]
    B --> C[Create ToolDefinition and JSON Schema]
    C --> D[MethodToolCallback holds Method and toolObject]
    D --> E[Model requests tool call]
    E --> F[Read JSON and convert to Java arguments]
    F --> G[Method.invoke on toolObject]
    G --> H[Convert result to String]
    H --> I[Tool response or return directly to caller]
```

Look up the method and create the callback once during Spring configuration, then reuse the callback as a bean. There is no need to scan classes or re-resolve methods on every conversation request.

#### Selecting a Method by Full Signature

Do not rely solely on method name if the class has overloads. For example, `findCustomer(String)` and `findCustomer(String, boolean)` share the same name yet differ in schema, argument count, and behavior. Always specify parameter types explicitly:

```java
Method method = ReflectionUtils.findMethod(
    CustomerQuery.class,
    "findCustomer",
    String.class);

if (method == null) {
    throw new IllegalStateException(
        "CustomerQuery.findCustomer(String) not found");
}
```

Checking for `null` helps the application fail fast at startup instead of waiting until the model calls the tool. If the method uses generic types, parameter annotations, or complex return types, inspect the generated JSON Schema and confirm it matches the method contract.

#### Reflection and Method Accessibility

Java reflection can represent public, protected, package-private, and private methods. Spring AI also supports these visibility levels in tool method definitions. However, just because reflection can find a method does not mean every method is suitable as a business entry point.

In Spring applications, prefer public methods on service interfaces or service beans. Private methods cannot be intercepted by Spring AOP proxies like external calls; package-private methods can face restrictions depending on package and proxy type. With Java modules, opening reflective access to a package can also be restricted by module boundaries. Therefore, public methods expressing a business contract are generally easier to govern and test.

### 3. Creating Callbacks from Spring Beans

When the method belongs to a Spring-managed service, inject that bean as `toolObject`. This ensures the callback invokes through the actual Spring-managed instance, including configured interceptors such as transactions, security, retries, or metrics.

Example account lookup service:

```java
public interface AccountQueryService {

    AccountView findAccount(
        @ToolParam(description = "Account ID to look up") String accountId);
}
```

```java
@Service
public class DefaultAccountQueryService implements AccountQueryService {

    private final AccountRepository accountRepository;

    public DefaultAccountQueryService(AccountRepository accountRepository) {
        this.accountRepository = accountRepository;
    }

    @Override
    @Transactional(readOnly = true)
    public AccountView findAccount(String accountId) {
        return accountRepository.findViewById(accountId)
            .orElseThrow(() -> new AccountNotFoundException(accountId));
    }
}
```

Creating the callback in Spring configuration:

```java
@Configuration(proxyBeanMethods = false)
public class AccountToolConfiguration {

    @Bean
    ToolCallback accountLookup(AccountQueryService accountQueryService) {
        Method method = ReflectionUtils.findMethod(
            AccountQueryService.class,
            "findAccount",
            String.class);

        if (method == null) {
            throw new IllegalStateException(
                "AccountQueryService.findAccount(String) not found");
        }

        ToolDefinition definition = ToolDefinitions.builder(method)
            .name("lookup_account")
            .description("Look up an account by an account ID the user is authorized to view.")
            .build();

        return MethodToolCallback.builder()
            .toolDefinition(definition)
            .toolMethod(method)
            .toolObject(accountQueryService)
            .build();
    }
}
```

`accountQueryService` is injected by interface. If Spring creates a JDK dynamic proxy, the callback can still invoke the method because `Method` was obtained from the exact interface the proxy implements. The call passes through the proxy so interceptors like transactions or security are applied.

Registering the callback for a request:

```java
String answer = chatClient.prompt()
    .user("Look up account ACC-2048")
    .tools(accountLookup)
    .call()
    .content();
```

In a real application, `AccountQueryService` must enforce access checks based on the authenticated identity. The model picking the right tool and supplying a valid account ID does not replace authorization.

### 4. Reflected Method and Spring AOP Proxy Must Match

Spring AOP typically creates one of two proxy types:

- **JDK dynamic proxy:** the proxy implements the target object's interfaces. The proxy can receive calls via methods declared on those interfaces.
- **CGLIB class proxy:** the proxy is a generated subclass of the target class. It can receive calls for overridable methods of that class.

Problems arise when `toolMethod` and `toolObject` are incompatible. For instance, `toolObject` is a JDK proxy of `AccountQueryService`, yet `toolMethod` was looked up on `DefaultAccountQueryService`. A JDK proxy is not an instance of the implementation class, so reflection cannot invoke that implementation method on the proxy. An error like `IllegalArgumentException: object is not an instance of declaring class` can occur.

| `toolMethod` Obtained From | `toolObject` | Outcome |
| --- | --- | --- |
| Interface `AccountQueryService` | JDK proxy implementing that interface | Compatible; call passes through `InvocationHandler` and Spring advice |
| Class `DefaultAccountQueryService` | CGLIB proxy subclassing that class | Can be compatible if the method is overridable and supported by the proxy |
| Class `DefaultAccountQueryService` | JDK proxy implementing only the interface | Incompatible; proxy is not an instance of the method's declaring class |
| Class `DefaultAccountQueryService` | Raw target object without proxy | Invocable, but Spring advice will not run |

The easiest rule to follow is to look up the method on the interface and pass the proxy bean injected by interface. This avoids depending on whether Spring uses a JDK proxy or a CGLIB proxy.

#### Why Should You Not Unwrap the Target Object Inside a Proxy?

Spring AOP commonly implements transactions, authorization, retries, or logging via interceptors attached to the proxy. If you use a utility to extract the inner target object from a proxy and pass that raw target to `MethodToolCallback`, the reflection call goes straight to the target and can bypass those interceptors.

For example, if `findAccount` requires `@Transactional`, having the callback call the raw target can prevent a transaction from opening as configured. If authorization checks live in an aspect or method interceptor, direct invocation can also bypass that protection layer.

Do not use `AopTestUtils` or target unwrapping in production configuration to work around incompatible methods. Pick a `Method` compatible with the proxy type and keep the Spring-managed bean intact. Accessing the underlying target should only be used for controlled testing or diagnostic purposes.

#### Limitations of CGLIB Proxies

CGLIB creates a subclass, so it must override methods to weave advice. Key limitations:

- A `final` class cannot be subclassed to create a CGLIB proxy.
- A `final` method cannot be overridden, so advice cannot intercept that method.
- A `private` method cannot be overridden.
- A package-private method may not be overridden if visibility or package boundaries disallow it.

Just because Spring AI permits tool methods with private visibility does not mean Spring AOP can apply transaction or security advice to that private method. The two mechanisms have different scopes: reflection can invoke the method, whereas a proxy only applies advice to calls the proxy can intercept.

### 5. What Do AOT and GraalVM Native Image Change?

In a standard JVM application, class loading and reflection can happen at runtime. GraalVM Native Image analyzes the application under a closed-world assumption at build time. Code not determined to be reachable may be pruned; reflection, serialization, resource loading, and dynamic proxy operations must be declared so the compiler preserves them.

Spring AOT processes the `ApplicationContext` at build time and generates additional runtime artifacts, typically including:

- Java source code generated from Spring configuration.
- Bytecode for certain dynamic proxies.
- `RuntimeHints` for reflection, serialization, resources, and JDK proxies.
- Native image configuration files under `META-INF/native-image`.

Consequently, an application that runs fine on the JVM is not guaranteed to run in a native image. If a method is only discovered via reflection or a proxy is created dynamically without corresponding hints, failures may appear only when the native image executes.

### 6. Hints for Method Tools

Spring AI provides AOT support for method tools when the class containing the method is a Spring bean, such as a `@Component` class. If the class containing the method is not a Spring bean, Spring AI documentation recommends registering reflection via `@RegisterReflection`.

Example of a class containing a tool method not managed as a Spring bean:

```java
@RegisterReflection(
    memberCategories = MemberCategory.INVOKE_DECLARED_METHODS)
public class LegacyAccountTools {

    public AccountView findAccount(String accountId) {
        // Illustrative lookup logic.
        return ...;
    }
}
```

`INVOKE_DECLARED_METHODS` permits declared methods of the class to be invoked via reflection. Only register the scope actually needed. If the application discovers methods dynamically, also verify introspection requirements for your lookup mechanism and Spring Framework version.

For more complex configurations, you can use `RuntimeHintsRegistrar` to register the exact method:

```java
public class AccountToolRuntimeHints implements RuntimeHintsRegistrar {

    @Override
    public void registerHints(RuntimeHints hints, ClassLoader classLoader) {
        Method method = ReflectionUtils.findMethod(
            AccountQueryService.class,
            "findAccount",
            String.class);

        if (method != null) {
            hints.reflection().registerMethod(method, ExecutableMode.INVOKE);
        }
    }
}
```

Register the registrar near the configuration that needs it:

```java
@Configuration(proxyBeanMethods = false)
@ImportRuntimeHints(AccountToolRuntimeHints.class)
public class AccountToolConfiguration {
    // @Bean definitions creating ToolCallbacks go here.
}
```

With Spring Framework 7, reflection hints for a type also cover introspection metadata under the current model. If your project uses Spring Framework 6.x, check the `MemberCategory` and `ExecutableMode` APIs for your exact minor version since some hint APIs changed between versions.

### 7. Hints for Proxies and Result Data Types

Reflection hints for the method do not automatically replace all other hints. A tool method may additionally require:

- **Proxy hints:** if the application manually creates JDK proxies via `Proxy.newProxyInstance(...)` or a similar mechanism, you must register the set of interfaces implemented by the proxy. Spring AOT can usually infer Spring bean proxies from bean definitions, while proxies created dynamically outside that model may need explicit hints.
- **Serialization/binding hints:** if the tool result is a DTO serialized by Jackson yet AOT cannot infer that type, register reflection for the DTO using `@RegisterReflectionForBinding`.
- **Resource hints:** if the tool reads files or resources by dynamically constructed names, those resources must be declared so native image packages them.

Example registering a manually created JDK proxy:

```java
public class AccountProxyRuntimeHints implements RuntimeHintsRegistrar {

    @Override
    public void registerHints(RuntimeHints hints, ClassLoader classLoader) {
        hints.proxies().registerJdkProxy(AccountQueryService.class);
    }
}
```

If the proxy is a Spring AOP proxy created from a bean definition, let Spring AOT handle it first; do not add manual proxy hints without a concrete reason. Redundant registrations with mismatched interface sets can obscure unclear bean or proxy configuration.

Registering reflection for a DTO used by Jackson:

```java
@Component
@RegisterReflectionForBinding(AccountView.class)
public class AccountResultConfiguration {
}
```

`@RegisterReflectionForBinding` registers the metadata needed for constructors, fields, properties, and record components so the framework can bind or serialize that type. If the DTO contains nested types, referenced types may also be registered via Spring's binding mechanism.

### 8. AOT and Dynamic Tool Registration

`MethodToolCallback` allows selecting methods programmatically, yet native image still needs to know in advance which classes and methods can be invoked. AOT works well with a finite tool set known at build time, even when the application decides per request which tools to include.

For example, an application might have 20 tools compiled and registered in the Spring context, then select 3 tools based on the user's role. The method set remains finite and analyzable by AOT.

Conversely, if the application loads new plugin classes externally or discovers arbitrary methods on the classpath at runtime, native image cannot add code that was pruned from the executable. Reflection hints also cannot make a class excluded from the native image loadable. When runtime tool extensibility is needed, consider:

- Pre-packaging valid implementations and methods, then toggling them via an allowlist.
- Using `FunctionToolCallback` or explicit `ToolCallback` implementations if the function contract can be defined upfront.
- Moving truly dynamic extensions to an external service or MCP server and calling them over a network protocol.

Never allow the model to choose arbitrary class or method names and execute reflection across the classpath. Doing so widens the attack surface, breaks AOT assumptions, and strips the application of control over valid operations.

### 9. Testing Reflection, Proxies, and AOT

Testing should isolate the three problem layers to pinpoint failures at the right tier.

**Reflection and schema tests:**

- Verify the method is located accurately by name and parameter types.
- Check that the callback rejects configurations missing `toolObject` for instance methods.
- Verify the generated schema has the right types, descriptions, and required/optional flags.
- Invoke the callback directly with valid JSON to confirm the method executes and the result serializes.
- Test overloaded methods to prevent picking the wrong signature.

**Proxy and advice tests:**

- Create tests with a service implementing an interface and enabling transaction/security advice.
- Pass the injected proxy bean into `toolObject`, then invoke the callback and verify the advice executes.
- Test both JDK proxy and class-based proxy configurations if the application supports both.
- Verify `toolMethod` obtained from the interface is compatible with the JDK proxy.
- Verify the call is not routed to a raw target bypassing transactions or security.
- Verify final/private methods are not used as entry points needing Spring AOP advice.

**AOT/native tests:**

- Use `RuntimeHintsPredicates` to verify reflection hints for the method.
- If creating JDK proxies manually, verify the proxy hint has the right interfaces in the right order.
- Verify DTOs used in tool results have binding/serialization hints when required.
- Run AOT processing to verify Spring generates bean definitions and proxy bytecode cleanly.
- Build the native image with the project's GraalVM configuration, then run a real request that invokes the tool.
- Test error paths, overloaded methods, proxy interceptors, and JSON serialization inside the native executable.

Example testing a reflection hint in Spring Framework 7:

```java
@Test
void registersAccountMethodInvocationHint() {
    RuntimeHints hints = new RuntimeHints();
    new AccountToolRuntimeHints().registerHints(
        hints, getClass().getClassLoader());

    Method method = ReflectionUtils.findMethod(
        AccountQueryService.class,
        "findAccount",
        String.class);

    assertThat(RuntimeHintsPredicates.reflection()
        .onMethodInvocation(method))
        .accepts(hints);
}
```

If the project uses Spring Framework 6.x, the predicate API may use `RuntimeHintsPredicates.reflection().onMethod(method).invoke()`; consult the Javadoc for your active version. Hint tests verify metadata configuration, but do not replace building and running the native image.

### 10. Choosing the Right Implementation Approach

| Case | Recommended Option | Reason |
| --- | --- | --- |
| Stable method owned by the application | `@Tool` on a Spring bean | Simple declaration; Spring AI supports schema generation and AOT for bean tool methods |
| Need to select methods via configuration from a known set | `MethodToolCallback` | Full control over `Method`, `ToolDefinition`, and target object |
| Service using Spring AOP and JDK proxies | Use method from interface and proxy bean | Ensures the method is invocable on the proxy and advice still runs |
| Service using CGLIB proxies | Use overridable public method on the proxied class | Avoids final/private methods and final classes |
| Tool is a function or method reference | `FunctionToolCallback` | No manual `Method` lookup or target object selection needed |
| Native image, tool method on a Spring bean | Use the Spring-managed bean and inspect AOT output | Spring AI provides AOT support for bean tool methods |
| Native image, method/class not a Spring bean | `@RegisterReflection` or `RuntimeHintsRegistrar` | Registers invocation hints for the method to be called |
| Native image, result DTO handled dynamically by Jackson | `@RegisterReflectionForBinding` when needed | Ensures serialization/binding metadata is retained |
| JDK proxy created manually at runtime | Register `RuntimeHints.proxies()` | GraalVM needs to know the proxy's interface set |

### 11. Common Issues and Troubleshooting

| Symptom | Common Cause | What to Check |
| --- | --- | --- |
| `findMethod(...)` returns `null` | Wrong name or parameter types, method not on searched class | Verify signature and use the right interface/class |
| `IllegalArgumentException: object is not an instance of declaring class` | `Method` obtained from implementation class while `toolObject` is a JDK proxy implementing only the interface | Obtain `Method` from the interface implemented by the proxy |
| Tool runs but transactions or security do not work | Callback holds raw target object rather than Spring proxy | Inject the proxy bean from `ApplicationContext` into `toolObject` |
| Advice does not run with CGLIB | Final/private method or final class | Use an overridable public method or switch to interface-based proxy |
| Native image reports missing reflection registration | Method only invoked reflectively without generated hints | Register `@RegisterReflection` or `RuntimeHintsRegistrar` |
| Native image reports missing proxy configuration | Dynamically created proxy whose interface set is unknown to AOT | Register JDK proxy hints or let Spring AOT handle bean proxies |
| Error serializing tool result in native image | DTO lacks required binding hints | Check Jackson hints and `@RegisterReflectionForBinding` |
| Method works on JVM but missing in native image | Class or method not in the build-time reachable set | Include implementation on classpath/bean graph at build time |

### 12. Pre-Production Checklist for `MethodToolCallback`

- Select the exact method by full signature and verify it exists at startup.
- Use a Spring bean proxy for `toolObject` when the method requires transaction, security, retry, or metrics advice.
- If using JDK proxies, look up the method on the interface implemented by the proxy.
- If using CGLIB, avoid final classes and final/private methods at points requiring advice.
- Keep `ToolDefinition` and JSON Schema synchronized with the method signature.
- Only register methods permitted for the request; never let the model pick arbitrary classes or methods.
- Verify the return DTO is serializable and contains no unnecessary sensitive data.
- For native images, verify reflection, serialization, and proxy hints.
- Run callback tests on JVM, AOT processing, and native integration tests.
- Monitor tool errors, execution duration, and request IDs for traceability.

`MethodToolCallback` fits when the application needs programmatic control over method selection. For reliable operation, `Method` must be compatible with `toolObject`, `toolObject` must preserve the right Spring proxy if AOP advice is needed, and native image must have sufficient hints for dynamic operations. When the method is fixed, `@Tool` is usually simpler; when the logic already fits a function, `FunctionToolCallback` removes the need for manual reflection.

### References

- [Spring AI 2.1 Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.0 Reference — Tool Calling and MethodToolCallback](https://docs.spring.io/spring-ai/reference/2.0/api/tools.html)
- [Spring Framework 7.1 Reference — Ahead of Time Optimizations](https://docs.spring.io/spring-framework/reference/core/aot.html)
- [Spring Framework Reference — Proxying Mechanisms](https://docs.spring.io/spring-framework/reference/core/aop/proxying.html)
- [Spring Boot 4.2 Reference — GraalVM Native Images](https://docs.spring.io/spring-boot/reference/packaging/native-image/introducing-graalvm-native-images.html)
- [Spring Boot 4.2 Reference — Advanced Native Images Topics](https://docs.spring.io/spring-boot/reference/packaging/native-image/advanced-topics.html)

The API examples in this lesson are based on Spring AI 2.1 and Spring Framework 7.x documentation. Cross-check Spring AI, Spring Boot, Spring Framework, and GraalVM against your project's dependency matrix before finalizing native image configuration; hint API names may differ between Spring Framework 6.x and 7.x.

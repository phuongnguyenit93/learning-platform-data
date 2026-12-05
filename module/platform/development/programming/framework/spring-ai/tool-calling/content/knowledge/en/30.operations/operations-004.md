# Checking Reflection, AOT, and Native Image by Version

> **Chapter:** Operations • **Module:** SPRING_AI_TOOL_CALLING • **Reference baseline:** Spring AI **2.1.0 GA** (Nov 20, 2026), Spring Boot **4.2.0**, Spring Framework 7, and GraalVM Native Image. Spring AI 1.x and 2.0.x have differences that must be checked against the exact version in use; do not apply newer guides verbatim to older versions.

## 1. Objectives and Operational Scenario

A Java application has a `ChatClient`, two `@Tool`-annotated methods, and an inventory lookup domain service. On the JVM, the model proposes calling `getStock("SP-42")` and returns the right answer. After packaging as a GraalVM native executable, the application starts up, yet fails when generating tool schemas, deserializing JSON into DTOs, or invoking methods via reflection. In another scenario, the native build stops registering a tool because the tool bean only appears when a property is toggled at runtime.

After this lesson, learners will be able to:

- Distinguish **JVM reflection**, **Spring Ahead-of-Time (AOT)**, and **GraalVM Native Image**; know at which phase failures appear.
- Verify how `@Tool`, `ToolCallback`, JSON schemas, input/output DTOs, and `ToolContext` are declared so they work in a native image.
- Know **when runtime hints must be added** (`@RegisterReflection`, `@RegisterReflectionForBinding`, `RuntimeHintsRegistrar`) and when Spring AOT already handles them automatically.
- Choose build commands, inspect artifacts, and execute tests for **the exact version combination** of Spring AI – Boot – GraalVM/JDK.
- Establish clear PASS criteria for tool discovery, access control, tool calling loops, error handling, and JVM-equivalent native behavior.

**Key principle:** a successful native build only proves the program *can produce an executable*; it does not yet prove every tool invocation path, JSON payload, and domain permission check works properly.

## 2. Why Can the JVM Succeed While Native Image Fails?

### 2.1. Reflection and the "Classes Visible at Runtime" Assumption

A `@Tool` is typically converted by Spring AI into a `MethodToolCallback`: Spring reads method metadata, parameters, descriptions/schemas, and invokes the method when the model requests it. Another path is `FunctionToolCallback`, where the application provides a function with an input type to generate the schema. DTOs may then be converted by Jackson from JSON to Java and from Java to a result string.

On the JVM, frameworks can discover classes, methods, constructors, and annotations via reflection at runtime. GraalVM Native Image uses a **closed-world** model: during compilation, reachability analysis retains only components determined to be necessary. Reflection, resource, proxy, and serialization accesses that static analysis cannot infer generally require **reachability metadata** / **runtime hints**. Therefore, "the app runs on the JVM" should never be treated as proof that the native image has sufficient metadata registered.

### 2.2. What Does Spring AOT Do?

Spring AOT inspects the `ApplicationContext` and configuration environment at **build time**, generating bean initialization code, required proxies, and GraalVM JSON hints. Native Image consumes those outputs to build the executable.

```mermaid
flowchart LR
    A["Source code and dependencies"] --> B["Spring AOT: analyze beans and environment"]
    B --> C["Initialization code / proxies / runtime hints"]
    C --> D["GraalVM native-image: closed-world analysis"]
    D --> E["Native executable"]
    E --> F["Startup, handle tool calls, JSON binding, call services"]
    B -. "Dynamic beans / DTOs unseen" .-> G["Missing metadata"]
    G -. "Surfaces at build or tool invocation" .-> F
```

Spring AOT and GraalVM are **two related but distinct steps**:

| Concept | When | What Happens | Common Risks |
| --- | --- | --- | --- |
| JVM Reflection | While application runs | Discovers/invokes methods, constructors, accesses fields | May work on the JVM while hiding missing native metadata |
| Spring AOT | At build time | Analyzes Spring beans, conditions, proxies; generates Java/classes and hints | Beans created conditionally by runtime properties/profiles are excluded from the AOT set |
| GraalVM Native Image | When compiling executable | Performs reachability analysis, links code and metadata into a binary | A class/method/resource only accessed dynamically may be unavailable |
| Native Runtime | While binary runs | Executes tools, deserializes JSON, calls services and providers | `MissingReflectionRegistrationError`, binding errors, missing resources or tools |

With AOT, **the classpath and bean set are decided at build time**. `@Profile` and `@ConditionalOnProperty` configurations that affect **bean presence** must be decided consistently between build time and runtime. Changing `apiKey`, endpoint URLs, or business values at runtime differs from changing conditions that *create or skip a bean*; check the exact type of configuration in use directly.

## 3. Locking Compatibility to the Exact Version

| Spring AI Line | Associated Platform | Impact on Tools/Native to Verify |
| --- | --- | --- |
| **1.x** | Spring Boot **3.x**, Jackson 2 (check per minor) | The tool-call loop lived in `ChatModel`. Read 1.x-matching docs/hints; legacy code may use `toolNames` or older resolver mechanisms. |
| **2.0.x** | Spring Boot **4.0/4.1**, Spring Framework 7, Jackson 3 | `ChatClient`'s `ToolCallingAdvisor` handles the loop; legacy `toolNames`/`SpringBeanToolCallbackResolver` were removed in favor of explicit `ToolCallback`. Re-test DTOs/schemas and AOT upon upgrading. |
| **2.1.0 GA** | Spring Boot **4.2**, Spring Framework 7, Jackson 3 | Follow the Spring AI 2.1 reference; supports new message parts and MCP upgrades. Release notes confirm **MCP annotations** work in GraalVM native image; verify `@McpTool` too if the app uses MCP. |
| **Future, milestone, snapshot releases** | Check exact version BOM/release notes | Do not extrapolate features from another GA release; lock build combinations, inspect AOT, Jackson, and provider SDK changes, and re-test native. |

**Note on 2.1.0:** the Nov 20, 2026 GA release builds on Boot 4.2; if using Spring AI 2.0.x or 1.x, do not mix freely with Boot 4.2 and assume a missing hint. On the other hand, a native image must be built with the matching toolchain: Spring Boot 4.2 guides for **Buildpacks** and **GraalVM Native Build Tools** use **JDK 25**; commands and OS requirements can differ between those two build paths. Lock the exact Boot version, Spring AI BOM, JDK/GraalVM, OS/architecture, and provider/model in bug reports.

**Distinguishing `@Tool` from `@McpTool`:** `@Tool` exposes capabilities to `ChatClient` inside the application; `@McpTool` exposes a method as an **MCP server** tool. Spring AI 2.1 announced native improvements for MCP annotations, but that alone does not prove every custom `ToolCallback` or external SDK library has sufficient hints. Always test along **the actual deployed execution path**.

## 4. Checkpoint One: Classes Containing `@Tool`

### 4.1. Putting Tool Classes into the Spring Context

Spring AI **2.1** documentation states explicitly: for AOT/GraalVM to work with `@Tool`, **the class containing `@Tool` methods should be a Spring bean** (e.g., `@Component`). Spring AOT can then see the bean during analysis and register the corresponding reflection metadata.

Example read-only lookup service (`InventoryService`/`StockView` types are application-defined):

```java
import org.springframework.ai.tool.ToolContext;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class InventoryTools {

    private final InventoryService inventoryService;

    public InventoryTools(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    @Tool(description = "Look up sellable quantity for an SKU")
    public StockView getStock(
            @ToolParam(description = "SKU code to look up") String sku,
            ToolContext toolContext) {

        String tenantId = (String) toolContext.getContext().get("tenantId");
        // Must validate sku, verify tenantId, and check SKU view permissions before reading DB.
        return inventoryService.findAvailable(tenantId, sku);
    }
}
```

And pass the injected bean to `ChatClient`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class ChatConfiguration {
    @Bean
    ChatClient stockChatClient(ChatModel chatModel, InventoryTools inventoryTools) {
        return ChatClient.builder(chatModel)
                .defaultTools(inventoryTools)
                .build();
    }
}

// In the request service (get tenantId from authenticated identity):
String answer = stockChatClient.prompt()
        .user("How many units of SKU SP-42 are left in stock?")
        .toolContext(java.util.Map.of("tenantId", tenantId))
        .call()
        .content();
```

`ToolContext` is application data passed **outside the model prompt**; this parameter is not part of the input JSON schema provided by the model. Native image does not replace authorization checks: the service must still authenticate tenant and data access rights on **every** call, even when the model produces valid JSON.

### 4.2. If Using a POJO Instantiated with `new` Outside the Spring Context

The pattern `.tools(new InventoryTools(...))` is valid on the JVM, but in a native image a tool class is not automatically discovered by Spring AOT merely because it is instantiated with `new` at runtime. Per the **Spring AI 2.1 Tool Calling Reference**, annotate the class containing `@Tool` with `@RegisterReflection(memberCategories = MemberCategory.INVOKE_DECLARED_METHODS)` if it is not a Spring bean.

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.aot.hint.MemberCategory;
import org.springframework.aot.hint.annotation.RegisterReflection;

@RegisterReflection(memberCategories = MemberCategory.INVOKE_DECLARED_METHODS)
public class StandaloneTools {

    @Tool(description = "Check system health")
    public String health() {
        return "UP";
    }
}
```

Ensure the annotation/hints are **discovered during the AOT phase** under your current configuration. If the class lies outside the scope Spring AOT scans, or methods are constructed completely dynamically, register `RuntimeHints` explicitly (see Section 5). Do not register broad reflection across an entire library when only specific methods are needed.

### 4.3. Programmatically Built Tool Callbacks

A `FunctionToolCallback` takes an `inputType` to construct a JSON schema, for instance:

```java
import org.springframework.ai.tool.function.FunctionToolCallback;

record StockRequest(String sku) {}

ToolCallback stockCallback = FunctionToolCallback
        .builder("getStock", (StockRequest req) ->
                inventoryService.findAvailable(tenantId, req.sku()))
        .description("Look up stock by SKU code")
        .inputType(StockRequest.class)
        .build();
```

In this pattern, `tenantId` is merely an illustrative variable in Java scope: **never** take the tenant value from model arguments, and never reuse a singleton callback if the lambda captures one user's data. When callbacks are registered or created dynamically at runtime, identify in advance which DTOs and methods will be accessed dynamically so Spring AOT/GraalVM can see them. For remote MCP providers, HTTP/SDK paths may have separate metadata requirements; do not assume `@Tool` hints suffice for SDKs.

## 5. JSON Binding, Schemas, and Runtime Hints

There are usually **two distinct kinds of reflection to verify independently**:

1. **Reflection to invoke Java methods**: `MethodToolCallback` needs to locate and invoke the `@Tool` method.
2. **Reflection/binding to build schemas, deserialize parameters, and serialize results**: DTOs have constructors/record components/getters/setters, nested types, or custom converters; Spring AI 2.x uses Jackson 3 on the JSON path. Method-only hints may not suffice for DTOs.

When AOT does not automatically recognize a DTO (e.g., a DTO only appears in `FunctionToolCallback.inputType` or is used inside a client/service), register binding hints for the required types:

```java
import org.springframework.aot.hint.annotation.RegisterReflectionForBinding;
import org.springframework.context.annotation.Configuration;

// Application-owned DTOs used in tool JSON.
record StockRequest(String sku) {}
record StockView(String sku, int available) {}

@Configuration(proxyBeanMethods = false)
@RegisterReflectionForBinding({ StockRequest.class, StockView.class })
class ToolBindingHints {
}
```

**Note:** `@RegisterReflectionForBinding` registers metadata suitable for JSON binding, including nested types recognized by the binder. It **does not authorize** tools, does not validate inputs, and does not automatically handle arbitrary custom JSON libraries. If AOT already detected the DTO, adding duplicate hints will not solve an unrelated failure cause.

Symptoms warranting deeper checks include: DTOs deserializing differently between JVM and native, Jackson reporting missing constructors/creators, missing schema fields, records with nested types, custom serializers/deserializers, reflection used inside an SDK, or resource file contents missing from packaging.

### 5.1. `RuntimeHintsRegistrar` for Resources, Methods, and Proxies

When a dynamic component is not auto-detected by AOT, the application can provide a `RuntimeHintsRegistrar`. The snippet below deliberately registers **one explicit resource** and **one explicit method** to avoid suggesting overly broad reflection permissions:

```java
import java.lang.reflect.Method;

import org.springframework.aot.hint.ExecutableMode;
import org.springframework.aot.hint.RuntimeHints;
import org.springframework.aot.hint.RuntimeHintsRegistrar;
import org.springframework.aot.hint.annotation.ImportRuntimeHints;
import org.springframework.context.annotation.Configuration;
import org.springframework.util.ReflectionUtils;

final class InventoryRuntimeHints implements RuntimeHintsRegistrar {

    @Override
    public void registerHints(RuntimeHints hints, ClassLoader classLoader) {
        Method method = ReflectionUtils.findMethod(StandaloneTools.class, "health");
        if (method == null) {
            throw new IllegalStateException("Method health not found");
        }
        hints.reflection().registerMethod(method, ExecutableMode.INVOKE);
        hints.resources().registerPattern("prompts/stock-system.txt");
        // Only register a JDK proxy if code actually uses the proxy interface:
        // hints.proxies().registerJdkProxy(ExampleClient.class);
    }
}

@Configuration(proxyBeanMethods = false)
@ImportRuntimeHints(InventoryRuntimeHints.class)
class NativeConfiguration {
}
```

Spring Boot also permits static JSON metadata in `src/main/resources/META-INF/native-image/<group>/<artifact>-additional-hints/`. Place custom hints in a directory that **does not conflict** with the Spring AOT-generated directory (`META-INF/native-image/<group>/<artifact>/`); prefer `RuntimeHintsRegistrar` or explicit annotations so they can be tested in Java.

**Avoid sloppy workarounds:** blindly adding all constructors/methods with wide reflection access, disabling security, or renaming DTOs until errors disappear can mask real missing metadata. Choose narrow hints guided by stack traces and reproducible behavior.

## 6. Build Verification Workflow for 2.1 / Boot 4.2

### 6.1. Record a Pre-Build Baseline

Before blaming native compilation, record a reproducible baseline:

| Component | What to Pin / Verify |
| --- | --- |
| Maven/Gradle | Build tool and plugin versions in use; Spring Boot plugin, GraalVM Native Build Tools |
| Spring AI | `spring-ai-bom`, starter/model integration, Spring AI 2.1.0 GA |
| Spring Boot / Framework | Boot 4.2.0 and Framework 7 managed by Boot |
| Java / GraalVM | Vendor, JDK/native-image version, architecture; Boot 4.2 guides use JDK 25 |
| Build OS | Linux/macOS/Windows, CPU architecture, and native toolchain; native-image does not cross-compile across OSes |
| AOT Configuration | Profiles, conditional bean properties, classpath, resources |
| Tool / provider | List of tool IDs/names/schemas, model/endpoint, SDK configuration variables |

On Windows, building a native executable directly requires the corresponding toolchain; Boot guides recommend using the **x64 Native Tools Command Prompt** when running native builds due to command-line length limits. For container builds, working Docker/Buildpacks and an appropriate JDK source are needed.

### 6.2. Maven: Version-Managed Baseline

Minimal configuration example for learners to recognize the components; real projects must add an HTTP starter, managed dependency versions, and appropriate model/API key configuration:

```xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>4.2.0</version>
</parent>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>2.1.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-maven-plugin</artifactId>
        </plugin>
        <plugin>
            <groupId>org.graalvm.buildtools</groupId>
            <artifactId>native-maven-plugin</artifactId>
        </plugin>
    </plugins>
</build>
```

With `spring-boot-starter-parent`, the `native` profile supplies the appropriate AOT/native configuration. If not inheriting from the parent, you must additionally configure Spring Boot's `process-aot` execution and Native Build Tools' reachability metadata per the documentation.

Illustrative steps for **operators to run on a real project**:

```bash
# Run on regular JVM to establish a baseline
mvn test
mvn package

# Build a jar with AOT assets, then run it on the JVM in AOT mode
mvn -Pnative package
java -Dspring.aot.enabled=true -jar target/my-app.jar

# Pick ONE native build path suitable for your environment:
mvn -Pnative native:compile
# Or a native container via Buildpacks (requires Docker):
mvn -Pnative spring-boot:build-image
```

The name `my-app.jar` is only an example; replace it with the actual built JAR path. For Boot 4.2, `native:compile` requires Native Build Tools + GraalVM installed; `spring-boot:build-image` uses Buildpacks and Docker. Both paths require runtime verification, though artifacts, OSes, and environment configuration differ.

### 6.3. Gradle: Check AOT Plugins Instead of Guessing Tasks

With Spring Boot 4.2, applying the `org.graalvm.buildtools.native` plugin automatically wires AOT tasks via the Spring Boot Gradle plugin; run `nativeCompile` to generate the executable or `bootBuildImage` to build a native container. If you only need to run AOT on the JVM, Boot 4.2 documentation points to the `org.springframework.boot.aot` plugin.

```bash
# Use the project's Gradle wrapper:
./gradlew nativeCompile
./gradlew bootBuildImage

# Typical build outputs:
# build/native/nativeCompile/...
# build/generated/aotResources/...
# build/generated/aotClasses/...
```

On Windows, `gradlew.bat` can be used. Do not take a regular `jar` and turn on `-Dspring.aot.enabled=true` without generating/packaging AOT assets; that does not test the actual configuration.

## 7. Reading Artifacts and Isolating the Failing Phase

Spring Boot writes AOT-generated code and reflection/resource metadata to the following locations (paths may vary by plugin/version):

- Maven: `target/spring-aot/main/resources/` (hints under `META-INF/native-image`), `target/spring-aot/main/classes/` (AOT-generated classes).
- Gradle: `build/generated/aotResources/` and `build/generated/aotClasses/`.
- Native executable: for Maven typically in `target/`; for Gradle in `build/native/nativeCompile/`.

**Find the exact class/method/DTO needed in the metadata, then test runtime behavior**—do not conclude things are fine merely because a class name string appears in JSON. For instance, a hint might only allow method **discovery** without **INVOKE** permission, or register a parent DTO while omitting a custom converter's type.

| Symptom | First Phase to Check | Resolution Path |
| --- | --- | --- |
| AOT reports missing bean/circular dependency/conditional mismatch | `process-aot` | Pin build-time properties/profiles; fix bean declaration conditions and dependency cycles |
| Missing tool schema or tool name absent from request | `ChatClient` init / callback creation | Check whether tool bean is created in AOT, schema/`@Tool`, `.tools()` wiring; do not assume reflection yet |
| `MissingReflectionRegistrationError` or `NoSuchMethodException` only in native | Method invocation | Verify the `@Tool` class is a bean, `@RegisterReflection`, or explicit method/constructor hints |
| Jackson cannot instantiate record/DTO or wrong parameter received | Tool JSON deserialization | Check schema, Jackson 3, creators, and `@RegisterReflectionForBinding` for missing DTOs |
| `FileNotFoundException` on prompt/template | Resource loading | Register the matching resource pattern with `RuntimeHintsRegistrar` |
| JDK proxy/dynamic proxy error | HTTP client/advisor/service init | Inspect Spring AOT-generated proxies and `hints.proxies().registerJdkProxy(...)` if genuinely needed |
| `403`, HTTP timeout, or model does not request tools | API/provider call | Check permissions, endpoints, model tool-calling support, and network; not an AOT bug |
| JVM works, AOT-on-JVM fails | `java -Dspring.aot.enabled=true ...` | Isolate Spring AOT beans/profiles/conditions before attempting native-image |
| Only fails inside packaged container | Container runtime | Check image, CPU architecture, CA certificates, DNS, env vars, and required volumes/resources |

## 8. When to Use the GraalVM Tracing Agent

Most Spring/Boot infrastructure and many native-ready libraries supply their own hints. If you confirm a library or dynamic code path **lacks reachability metadata**, use the **GraalVM tracing agent** to observe the JVM while exercising that business path:

```bash
# On a JVM with the GraalVM agent; jar must contain Spring AOT assets.
java -Dspring.aot.enabled=true \
     -agentlib:native-image-agent=config-output-dir=./captured-native-hints \
     -jar target/my-app.jar
```

This command uses Unix shell `\` line continuations; on Windows, write it on a single line or use PowerShell's line continuation syntax. While the app runs, actively send requests causing the model to invoke the target tool, deserialize DTOs, access resources, and call the HTTP client. Stop the app so the agent writes metadata. **Review** the captured hints, strip entries produced only by test tooling or secrets, then save the necessary parts under `META-INF/native-image/...-additional-hints/` or convert them into a `RuntimeHintsRegistrar`. The agent only records **executed paths**; it does not cover untriggered features.

This workflow helps pinpoint missing metadata, but does not replace testing the final binary: the native image may still differ in class initialization, native libraries, networking, and TLS configuration.

## 9. Testing AOT Hints and Native End-to-End

### 9.1. Unit-Testing Hints

For a custom `RuntimeHintsRegistrar`, you can run `RuntimeHintsPredicates` assertions without building a native image just to verify a resource was declared:

```java
import org.junit.jupiter.api.Test;
import org.springframework.aot.hint.RuntimeHints;
import org.springframework.aot.hint.predicate.RuntimeHintsPredicates;

import static org.assertj.core.api.Assertions.assertThat;

class InventoryRuntimeHintsTests {

    @Test
    void resourceHintIsRegistered() {
        RuntimeHints hints = new RuntimeHints();
        new InventoryRuntimeHints().registerHints(hints, getClass().getClassLoader());

        assertThat(RuntimeHintsPredicates.resource()
                .forResource("prompts/stock-system.txt"))
                .accepts(hints);
    }
}
```

Testing **one registrar** only proves that registrar produces the expected entries; you still must ensure it is imported into the application and AOT actually emits the corresponding metadata.

### 9.2. Repeatable Smoke Test Matrix

| Test | Standard JVM | JVM with AOT | Native binary/container |
| --- | --- | --- | --- |
| App starts up, tool beans appear | PASS | PASS | PASS |
| Model receives tool list and valid JSON schema | PASS | PASS | PASS |
| Model proposes calling `getStock`, callback is resolved and executed | PASS | PASS | PASS |
| JSON contains nested DTOs/records, deserialized and serialized accurately | PASS | PASS | PASS |
| `ToolContext` carries real tenant; cross-tenant access is blocked | PASS | PASS | PASS |
| Model calls two tools or multiple rounds; results keep matching call IDs | PASS | PASS | PASS |
| Method throws exception, callback translates error per policy | PASS | PASS | PASS |
| Prompt files/resources, HTTP client/SSL, and networking work | PASS | PASS | PASS |
| Side-effecting operations preserve idempotency/permissions | PASS | PASS | PASS |

**Do not force the model to always choose the exact same tool** on a live turn; verify outputs and permissions via a mock/stub model returning predetermined tool calls, then complement with a live provider test flow. For impactful actions such as placing orders, sending emails, or payments, test in an isolated environment and verify behavior against application policy.

### 9.3. Distinguishing Framework Bugs from Model Behavior

Calling `ChatClient` in Spring AI 2.1 uses `ToolCallingAdvisor` for automatic orchestration; calling `ChatModel` directly only returns tool requests for the application to execute itself. If a native binary "does not run tools", first check **which API path is used** and the model response payload:

- Model **emits no tool call**: check model capabilities, tool name/description/schema, and prompt.
- Model **emits a tool call** but no matching callback exists: check `ToolCallback` registration, resolver, name mismatch, and conditional beans.
- Callback **is found but throws**: inspect reflection/binding/permission/service behavior via the stack trace.
- Callback returned data but model answers wrongly: check result contents, call ID mapping, loop state, and context; AOT cannot fix reasoning errors.

Useful observability fields: runtime version, `toolName`, `toolCallId`, error type, and trace ID. Never log raw API keys, sensitive `ToolContext` entries, PII, or full arguments/results.

## 10. Checklist When Upgrading or Moving to Native

1. **Lock version combination**: Spring AI BOM – Boot – Framework – Jackson – JDK/GraalVM – provider SDK; verify GA releases and record the build environment.
2. **Audit registration**: `@Tool` resides in a Spring bean or carries `@RegisterReflection`; dynamic `ToolCallback` types/hints are known at build time; no leftover 1.x `toolNames` code in 2.x.
3. **Audit data**: input JSON schemas, `@ToolParam`, DTO/record types, and custom converters; add `@RegisterReflectionForBinding` when missing metadata is evidenced.
4. **Audit AOT conditions**: profiles/conditionals creating beans are consistent between build and deploy; resources and proxies have hints.
5. **Inspect artifacts**: Maven/Gradle AOT outputs, `META-INF/native-image`, native binary, CPU architecture, and base image.
6. **Run the same smoke test on JVM, AOT-on-JVM, and native**: at least one read-only tool, one error/unauthorized case, one complex DTO, and one multi-tool/multi-round flow.
7. **Triage before fixing**: classify as metadata/reflection, DTO/JSON, resource/proxy, provider/tool selection, network/TLS, or business logic.
8. **Observe and release**: keep version/build records, build timestamp, error categories, and trace/tool IDs; measure cold start, memory, and timeouts in a production-like environment.

When fixing hints, prefer narrow changes explainable by a stack trace or failing test. Even though a native runtime is small and starts fast, the application must still enforce **permissions, input filtering, service error handling, retries, tool loop limits, and behavioral testing**.

## 11. Operational Exercise

Build an application containing a Spring bean `InventoryTools` with `@Tool getStock(String sku, ToolContext context)`, a `StockView` DTO, and `ChatClient`. Use a mock model requesting `getStock` to verify tenant permissions and results. Next, switch the tool to a POJO instantiated with `new`, run the AOT/native build, and inspect reflection metadata; then apply `@RegisterReflection` (if needed) to confirm the root cause. Add a nested DTO and a prompt resource to verify `@RegisterReflectionForBinding` / `RuntimeHintsRegistrar`. Finally, compare JVM, JVM AOT, and native across outputs, errors, startup time, and memory usage.

**Submission evidence**: version and toolchain matrix; tool registration snippet; location of generated metadata; smoke test results across all three modes; one classified native failure along with its fix. No secrets or real user data should be exposed.

## 12. Versioned Reference Sources

1. [Spring AI 2.1.0 GA (Nov 20, 2026)](https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/) — Boot 4.2, tool calling changes, and MCP annotations support in GraalVM native image.
2. [Spring AI 2.0.0 GA (Jun 12, 2026)](https://spring.io/blog/2026/06/12/spring-ai-2-0-0-GA-available-now/) — Boot 4 foundation, moving the tool loop to `ToolCallingAdvisor`, Jackson 3.
3. [Spring AI 2.1 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html) — AOT requirements for `@Tool`, `@RegisterReflection`, `ToolCallback`, JSON schema, `ToolContext`, error handling.
4. [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html) — API changes and version-specific migrations.
5. [Spring Framework — AOT Optimizations](https://docs.spring.io/spring-framework/reference/core/aot.html) — `@RegisterReflection`, `@RegisterReflectionForBinding`, and Spring AOT limitations.
6. [Spring Boot 4.2 — Introducing Native Images](https://docs.spring.io/spring-boot/reference/packaging/native-image/introducing-graalvm-native-images.html) and [Advanced Native Images Topics](https://docs.spring.io/spring-boot/reference/packaging/native-image/advanced-topics.html) — AOT output, runtime hints, tracing agent, diagnostics.
7. [Spring Boot 4.2 — Developing Your First GraalVM Native Application](https://docs.spring.io/spring-boot/how-to/native-image/developing-your-first-application.html) — Maven/Gradle, buildpacks, native:compile, and environment prerequisites.
8. [Spring Boot 4.2 — AOT on JVM](https://docs.spring.io/spring-boot/reference/packaging/aot.html) — distinguishing standard JVM execution from JVM with Spring AOT.

**Remember:** always check the **version** before adding reflection hints. Spring AOT usually handles tool beans and many data types it sees at build time; the remainder needs intentional metadata. A single successful native build is not enough — the real test result is **tools advertised properly, invoked properly, JSON processed properly, and permissions enforced properly in the final binary**.

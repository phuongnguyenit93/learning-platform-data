# Reading Migration Guides and Cross-Checking APIs for the Exact Spring AI Version

Spring AI evolves rapidly across release lines: the same Tool Calling example might rely on `ChatModel` executing tools internally in 1.x, yet on 2.x require `ToolCallingAdvisor` or an application-managed orchestration loop. Legacy code using `toolNames(...)`, `ToolCallAdvisor`, `internalToolExecutionEnabled(...)`, or `tools(Consumer<ToolSpec>)` may no longer compile—or may compile while behaving differently than before. Therefore, **reading a migration guide must go hand in hand with verifying the API against the exact version locked in your dependency graph**.

This lesson belongs to the **Upgrades** chapter of the **SPRING_AI_TOOL_CALLING** module. The goal of the module is to help applications receive tool-call requests from the model using `@Tool`, `ToolCallback`, JSON Schema, and `ToolContext`, execute them across multiple rounds, enforce authorization, handle errors, and test safely. Consequently, upgrading is not just about renaming classes; you must verify *which tools are exposed, which tools can actually execute, who owns the loop, and what results are fed back to the model*.

The examples in this lesson use **Spring AI 2.1.0** as the target version for explanation. When your project is on 1.x, 2.0.x, a milestone, or another snapshot, you need to read the corresponding consecutive upgrade sections. Never assume that an API found in `main` docs, `SNAPSHOT` docs, or an older blog post is guaranteed to exist in the version you installed.

After this lesson, you will be able to:

- Identify the exact Spring AI/Boot versions and effective artifacts resolved in your build.
- Choose the right sequence of migration guides, reference docs, and Javadocs for your version.
- Cross-check Tool Calling changes across 1.x → 2.0 → 2.1.
- Fix how `@Tool`, `ToolCallback`, `ToolCallingAdvisor`, `ToolContext`, and tool configurations are registered.
- Recognize renamed, removed, and deprecated APIs as well as default behavior changes.
- Verify compatibility with memory, streaming, tool limits, exceptions, and providers.
- Write regression tests proving that tools are still selected, authorized, and executed properly.
- Create a verifiable rollout/rollback plan instead of upgrading everything at once and firefighting errors afterward.

## 1. Why Can the Same Tutorial Fail on Your Project?

In Spring AI, a code sample can be valid at the time the documentation was written yet fail on a different version.

| Symptom | Common Cause | How to Handle |
| --- | --- | --- |
| `ToolCallAdvisor` not found | 2.x API uses `ToolCallingAdvisor` | Read the rename section in the upgrade notes |
| Tool call returned by model, but callback never runs | 2.x `ChatModel.call(...)` does not auto-run the tool loop | Switch to `ChatClient` or orchestrate manually |
| `toolNames(...)` is gone | Name-based bare `Function` bean registration was removed | Define an explicit `ToolCallback` or `@Tool` POJO |
| `internalToolExecutionEnabled(...)` fails to compile | Option was removed in 2.0 | Move loop responsibility up to an advisor/manager |
| `.tools(spec -> ...)` does not compile | `ChatClient.ToolSpec` Consumer API was removed | Use `.tools(...)` and `.toolContext(...)` separately |
| Tool bean exists in context but does not run when called by name | Resolver fallback disabled by default since 2.0.1 | Attach callbacks per request instead of enabling broad fallback |
| Tool-call messages are missing from history | Memory advisor/repository does not retain tool traffic | Check advisor order and Session Memory |
| Streamed tool call treated as incomplete | 2.1 distinguishes partial `ToolCallPart` from complete calls | Only execute/evaluate complete calls |
| Token usage dashboard spikes after upgrade | 2.0.3 accumulates usage across the whole tool loop | Re-evaluate the metric definition |

An upgrade error can be either **compile-time** or **behavioral**. Passing compilation does not prove your security policy and tool loop remain intact. In particular, default behaviors can change without forcing you to edit a single line of Java.

## 2. Identify the Three Version Layers Before Reading Documentation

Do not ask generically, "How does the new version of Spring AI work?" Record the exact details:

1. **Source version**: which Spring AI version the project currently runs, including patch/milestone/RC.
2. **Target version**: the version you want to upgrade to, such as `2.1.0`.
3. **Runtime/build stack**: Spring Boot, Java, Maven/Gradle, provider SDKs, and MCP/vector/session modules.

Example migration ticket:

```yaml
migration:
  springAiFrom: "1.1.x"
  springAiTo: "2.1.0"
  sourceFramework: "Spring Boot version in current build"
  targetFramework: "Spring Boot version verified for target line"
  javaVersion: "Verified with target Spring Boot"
  toolCallingStyle: "ChatClient + @Tool and ToolCallback"
  memoryStyle: "MessageChatMemoryAdvisor"
  providers:
    - "OpenAI-compatible chat"
  acceptanceTests:
    - "Tool selection and arguments"
    - "Multi-round execution"
    - "Tenant authorization"
    - "Timeout and exception handling"
```

`1.1.x` in the example represents the source line, not a specific pinned artifact. During implementation, replace it with the actual resolved version.

Regarding the underlying platform, **the Spring AI 2.1 upgrade guide specifies using Spring Boot 4.2 with Spring AI 2.1; Spring AI 2.0 aligns with the Boot 4.1 line**. The Getting Started page also notes that Spring AI 2.0.x supports Boot 4.0.x and 4.1.x. For production systems, check the release/compatibility notes of your **target patch** and Spring Boot—do not copy a Boot version from an outdated article.

## 3. Choose the Right Documentation Set—Don't Read Just One Link

Each source answers a different question:

| Documentation | Use to Verify | May Miss |
| --- | --- | --- |
| **Upgrade Notes** | Breaking changes, deprecated, removed, changed defaults | Class-level API details |
| **Upgrading to 2.0 / 2.1** | Migration paths, processing order, and before–after examples | Patch changes introduced after the release |
| **Version-Matched Reference** | How components are used in the target version | API semantics in the source version |
| **Artifact-Matched Javadoc** | Method signatures, constructors, parameters, return types, deprecated markers | End-to-end system behavior |
| **Release tag/changelog** | Changes in the exact patch, M/RC/stable release | Complete application examples |
| **Resolved dependency tree** | Actual JARs present on the classpath | Intent written in pom or gradle files |
| **Integration/regression tests** | Whether your application still works | Any scenarios not covered by tests |

Official sources to start with:

- [Spring AI Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)
- [Spring AI 2.1.0 Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1.0 ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI Getting Started](https://docs.spring.io/spring-ai/reference/getting-started.html)
- [Spring AI API/Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/)

An important example of checking the **version number directly inside code blocks**: the Getting Started page at the time of writing displayed the Spring AI 2.1.0 header, yet its BOM snippet could still show `2.0.0`. Therefore, **a "2.1.0" page header does not automatically replace the version number inside a dependency snippet**. When targeting 2.1.0, explicitly specify `spring-ai-bom:2.1.0` and verify the artifact on Maven Central.

For `/2.1-SNAPSHOT/` links, understand that those belong to the active development branch and must not be used alone as proof that an API exists in **2.1.0 stable**. Prefer Upgrade Notes/reference docs labeled stable; if only snapshot guidance exists, cross-check Javadoc and the actual resolved library.

## 4. Step-by-Step Process for Reading Migration Guides

```mermaid
flowchart TD
    A[Inventory source/target versions] --> B[Select exact upgrade path]
    B --> C[Read Upgrade Notes in order]
    C --> D[Group removed/renamed/behavior changes]
    D --> E[Cross-check Javadoc + dependency BOM]
    E --> F[Write before/after using target API]
    F --> G[Compile + unit tests]
    G --> H[Integration tests with fake tools/providers]
    H --> I[Measure quality, latency, security]
    I --> J{Gates pass?}
    J -->|No| K[Diagnose/rollback]
    J -->|Yes| L[Canary + observe]
```

Step details:

1. Lock down one source release and one target release; never use "latest" as a version selector in your build.
2. Read **all intermediate upgrade sections** between them: moving from 1.1.x requires going through changes in 2.0.0, then 2.0.1/2.0.3, and 2.1.0.
3. Build a list of removed/renamed APIs and changed default behaviors.
4. Verify every claim against target-version Javadoc or actual resolved dependencies.
5. Fix the smallest call sites first rather than refactoring the entire system at once.
6. Verify tool schemas, loop behavior, security/context, memory, and failures.
7. Compare quality and performance against the baseline before approving rollout.

The riskiest tool changes are usually **behavioral** changes: a tool might stop executing where it previously ran, or a memory repository might stop persisting required messages.

## 5. Managing Dependencies with the BOM and Correct Spring Boot Line

Spring AI provides a Maven BOM to manage the versions of Spring AI modules belonging to the same release. The Spring Boot parent/BOM manages core Boot dependencies; the two layers must be compatible.

Maven example for **Spring AI 2.1.0**:

```xml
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
```

`spring-ai-starter-model-openai` is an example starter for OpenAI. If you use Anthropic/Ollama/Bedrock or another provider, substitute the starter listed in the target version's documentation. Do not pin individual versions on specific Spring AI modules when the BOM manages them, unless intentional and compatibility-tested.

Gradle example using native BOM support:

```groovy
dependencies {
    implementation platform("org.springframework.ai:spring-ai-bom:2.1.0")
    implementation "org.springframework.ai:spring-ai-starter-model-openai"
}
```

Commands to run in your **dedicated test project** to verify resolved versions (not actions of the author writing this article):

```bash
# Maven: check actually resolved dependencies
mvn dependency:tree -Dincludes=org.springframework.ai

# Maven: inspect effective POM after parent/BOM and profiles
mvn help:effective-pom

# Gradle: runtime dependency graph
./gradlew dependencies --configuration runtimeClasspath

# Gradle: why a module resolves to its current version
./gradlew dependencyInsight --dependency spring-ai-core \
  --configuration runtimeClasspath
```

Never guess the dependency tree from `pom.xml`: transitive dependencies, profiles, BOM import order, and overrides can alter the effective version from what you expect. When hitting `NoSuchMethodError` or `ClassNotFoundException` even though sources compile, check the runtime classpath before changing code.

## 6. Starter/Artifact IDs Changed Across Releases

Projects originating from Spring AI 0.x/1.x may still carry older artifact names:

| Old Pattern | New Pattern |
| --- | --- |
| `spring-ai-openai-spring-boot-starter` | `spring-ai-starter-model-openai` |
| `spring-ai-{model}-spring-boot-starter` | `spring-ai-starter-model-{model}` |
| `spring-ai-{store}-store-spring-boot-starter` | `spring-ai-starter-vector-store-{store}` |
| `spring-ai-mcp-{type}-spring-boot-starter` | `spring-ai-starter-mcp-{type}` |
| `spring-ai-spring-boot-autoconfigure` (monolithic) | Component-split auto-configuration artifacts |

After changing starters, beyond a successful build, confirm that Spring Boot actually creates the expected `ChatModel`, `ToolCallingManager`, `ChatClient.Builder`, `ToolCallbackResolver`, and required beans. If you configure custom `@Bean` instances, verify ordering and `@ConditionalOnMissingBean` conditions because auto-configuration may have changed.

Do not treat an artifact's presence on Maven Central as proof that it is compatible with every Spring Boot line or all remaining modules.

## 7. Key Milestone Matrix for Tool Calling

| Topic | Spring AI 1.x | Spring AI 2.0.x | Spring AI 2.1.0 |
| --- | --- | --- | --- |
| Tool-calling loop in `ChatModel` | Many providers had an internal loop | Internal loop removed | Retains non-internal-loop architecture |
| `ChatClient` tool loop | Earlier implementation | `ToolCallingAdvisor` in advisor chain | Continues to be supported |
| Advisor name | `ToolCallAdvisor` appeared in 1.x code | `ToolCallingAdvisor` | `ToolCallingAdvisor` |
| Callback API | Legacy `FunctionCallback` phase, later `ToolCallback` | Deprecated legacy `FunctionCallback` removed | `ToolCallback` |
| Named Function bean lookup | `SpringBeanToolCallbackResolver` / `toolNames` in older code | Removed | Attach `ToolCallback` explicitly |
| Tool context | Had older conversation history attributes | History no longer auto-populated in `ToolContext` | Use application-provided context |
| Resolve unattached tool beans | Depended on older mechanism | Fallback disabled by default since 2.0.1 | Disabled by default |
| Conversation memory | `ChatMemory` | Memory advisor repositioned | `ChatMemory` deprecated; Session Memory is the new direction |
| Ordered message parts | Previous Message API | Older Message API | Ordered `MessagePart` and streaming parts |
| Tool call limits | Varied across releases | 2.0.3 added defaults 40/150 | Limits retained in tool manager |
| Tool confirmation | App-implemented ad hoc | No equivalent confirmation API yet | `requiresConfirmation` and confirmation workflow |

This table is a **map showing what to look up**, not a replacement for inspecting individual patch/RC notes. Certain APIs such as `ToolCallback` were introduced during the 1.x line, so do not write that "2.0 was the first release with ToolCallback."

## 8. Core Change: ChatModel No Longer Auto-Executes Tools

In Spring AI 1.x, some applications called `ChatModel.call(prompt)` with tools and relied on the model implementation's internal tool loop. In 2.0+, this loop was removed: `ChatModel.call(prompt)` only returns the model response containing the tool-call request—**it does not automatically invoke callbacks**.

Behavioral model:

```mermaid
flowchart LR
    A[ChatModel.call] --> B[Model returns ToolCall]
    B --> C[App orchestrates manually if using ChatModel]
    D[ChatClient.call] --> E[ToolCallingAdvisor]
    E --> F[Model]
    F -->|Has tool call| G[ToolCallingManager]
    G --> H[ToolCallback]
    H --> E
    F -->|No tool call| I[Final response]
```

Standard upgrade path:

```java
// Recommended 2.x style: ChatClient orchestrates.
ChatClient client = ChatClient.create(chatModel);

String response = client.prompt()
        .user("Check status of order ORD-42")
        .tools(new OrderTools(orderService))
        .call()
        .content();
```

Where:

```java
public final class OrderTools {

    private final OrderService orderService;

    public OrderTools(OrderService orderService) {
        this.orderService = orderService;
    }

    @Tool(description = "Look up order status by order ID")
    public OrderSummary lookupOrder(String orderId) {
        return orderService.findAuthorizedSummary(orderId);
    }
}
```

The model only generates arguments; the application service still enforces principal/tenant/resource checks. This short example illustrates the target API and does not replace a full authorization pattern.

If you still use `ChatModel` directly because you need custom orchestration, you must invoke `ToolCallingManager.executeToolCalls(prompt, response)`, append `ToolResponseMessage` to history, and call the model again with a stop condition. Never call `chatModel.call(prompt)` once and expect callbacks to execute automatically.

## 9. Removing internalToolExecutionEnabled and Choosing an Orchestration Path

Some Spring AI 1.x code contains:

```java
// Legacy style, NO LONGER valid in Spring AI 2.0+.
ToolCallingChatOptions options = ToolCallingChatOptions.builder()
        .internalToolExecutionEnabled(false)
        .build();
```

`internalToolExecutionEnabled` was removed along with the internal loop mechanism. Do not replace it with a similar flag on a provider-specific `ChatOptions`.

Choose one of two strategies:

| Purpose | Strategy |
| --- | --- |
| Standard multi-turn tool calling | `ChatClient` + `ToolCallingAdvisor` (auto-registered) |
| Full control over the entire loop | Direct `ChatModel` + `ToolCallingManager` |
| Collect model tool calls without executing tools | Disable auto-registration per request |
| Tool requiring confirmation | Use 2.1 manager/advisor confirmation workflow |
| Custom recursive advisor development | Only one `ToolAdvisor` holds orchestration authority |

Example disabling automatic tool execution for a single request to inspect model intent:

```java
ChatResponse rawResponse = chatClient.prompt()
        .user("Look up order ORD-42")
        .tools(orderTool)
        .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
        .call()
        .chatResponse();

if (rawResponse != null && rawResponse.hasToolCalls()) {
    List<AssistantMessage.ToolCall> requested =
            rawResponse.getResult().getOutput().getToolCalls();
    // The application decides how to handle it; callbacks have not run automatically.
}
```

Do not disable the advisor as a quick "fix" and then forget to implement the tool-handling loop elsewhere. Doing so causes the application to receive tool-call requests without returning results to the user.

## 10. Renaming ToolCallAdvisor to ToolCallingAdvisor

For 1.x code that creates the advisor directly:

```java
// Old (1.x)
var advisor = ToolCallAdvisor.builder().build();
```

Becomes:

```java
// Target (2.x)
var advisor = ToolCallingAdvisor.builder().build();
```

However, in `ChatClient` 2.x, `ToolCallingAdvisor` is **auto-registered** via the standard mechanism. Therefore, typical applications do not need to add the advisor manually:

```java
ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultTools(new OrderTools(orderService))
        .build();
```

If you register a custom `ToolCallingAdvisor`, you must uphold the invariant that **only one** `ToolAdvisor` exists in the advisor chain. You can use the framework-supported builder/bean or disable auto-registration and attach your custom advisor. A custom advisor orchestrating the tool loop should implement the `ToolAdvisor` marker; an observation-only advisor should not carry this marker.

The default `ToolCallingAdvisor.DEFAULT_ORDER` is `Ordered.HIGHEST_PRECEDENCE + 300`. When changing advisor order, evaluate whether memory or observability components sit **inside or outside the loop**, rather than simply adjusting numbers to make compilation pass.

## 11. Legacy FunctionCallback to ToolCallback

If the project contains legacy code:

```java
// Legacy FunctionCallback form, not used in 2.x.
FunctionCallback callback = FunctionCallback
        .builder()
        .function("lookupOrder", function)
        .build();
```

In Spring AI 2.x, you can use `FunctionToolCallback`:

```java
public record LookupOrderRequest(String orderId) {}

FunctionToolCallback callback =
        FunctionToolCallback.builder("lookupOrder", orderService::lookup)
                .description("Look up order status by order ID")
                .inputType(LookupOrderRequest.class)
                .build();
```

Or use a `@Tool`-annotated method if you own the Java class:

```java
public class OrderTools {
    private final OrderService service;

    public OrderTools(OrderService service) {
        this.service = service;
    }

    @Tool(description = "Look up order status by order ID")
    public OrderSummary lookupOrder(
            @ToolParam(description = "Order ID") String orderId,
            ToolContext toolContext) {

        return service.lookupAuthorized(
                orderId, toolContext.getContext());
    }
}
```

`ToolContext` is an internal data channel and is excluded from the tool JSON Schema sent to the model; never treat a role or tenant generated by the model as authentication proof. Use a service policy that reads the actor/tenant from server-created and validated context.

Do not call `FunctionToolCallback.builder(...)` with a name that duplicates another callback. Tool names must be unique within the tool set sent to the model, and the JSON Schema must match the input DTO.

## 12. Removal of SpringBeanToolCallbackResolver and toolNames()

A 1.x example registering a bare `Function` bean and referencing it only by name:

```java
// Old: no longer supported in this form in 2.x.
@Bean
Function<LookupOrderRequest, OrderSummary> lookupOrder() {
    return request -> orderService.lookup(request.orderId());
}

// chatClient.prompt().toolNames("lookupOrder").call();
```

In 2.x, define an explicit `ToolCallback` bean:

```java
@Configuration(proxyBeanMethods = false)
class OrderToolConfiguration {

    @Bean
    ToolCallback lookupOrderTool(OrderService service) {
        return FunctionToolCallback.builder(
                "lookupOrder",
                (LookupOrderRequest request) ->
                        service.lookup(request.orderId()))
                .description("Look up order status")
                .inputType(LookupOrderRequest.class)
                .build();
    }
}
```

And inject/attach it in the request:

```java
String answer = chatClient.prompt()
        .user("Check order ORD-42")
        .tools(lookupOrderTool)
        .call()
        .content();
```

`ToolCallbackResolver` may be aware of `ToolCallback` beans in the application context, but **knowing a tool exists does not mean it is authorized to run on every request**. Since 2.0.1, fallback is disabled by default; bean existence neither auto-advertises nor grants execution permission.

## 13. Removal of the ChatClient.ToolSpec Consumer API

An older code pattern:

```java
// Old: ToolSpec Consumer is gone.
chatClient.prompt()
        .tools(spec -> spec.callbacks(myCallback)
                .context("tenantId", "acme"))
        .call()
        .content();
```

In 2.x, separate tool registration from context:

```java
String answer = chatClient.prompt()
        .user(question)
        .tools(myCallback)
        .toolContext(Map.of(
                "tenantId", trustedTenantId,
                "actorId", trustedActorId))
        .call()
        .content();
```

`ChatClient.Builder.defaultTools(...)` adds tools to every request created from the client, whereas `.tools(...)` on a request **appends to**—rather than replaces—the default tools. If the default set includes a tool with side effects, calling `.tools(readOnlyTool)` does not narrow permissions. During an upgrade, test both layers.

## 14. ChatModel Options vs. ChatClient Tools Precedence

In Spring AI 2.x, distinguish carefully between:

- `ChatClient`: `defaultTools(...)` merges additively with request `tools(...)`.
- Direct `ChatModel`: if `Prompt.options` is supplied, it **replaces** model default options; the application must merge tools/options if needed.
- Resolver fallback: a **separate** mechanism that can look up callbacks not included in the request when enabled.

Summary table:

| Configuration | Outcome to Verify |
| --- | --- |
| ChatClient default `lookupOrder` + request `shipping` | Both tool definitions are present |
| ChatClient default `deleteOrder` + request `lookupOrder` | `deleteOrder` remains on the request, high risk |
| ChatModel default options have tool A, prompt has options B | Prompt tool options replace defaults |
| Callback bean exists, unattached to request, fallback off | Not executed via resolver fallback |
| Callback bean exists, fallback on | May resolve and execute outside request; needs allowlist/security |

This is a behavioral difference that can break permission policies even when code compiles. Tests must verify both the tool definitions sent to the model and which tool callbacks can actually execute.

## 15. Resolution Fallback Disabled by Default Since 2.0.1

Before the default changed, `DefaultToolCallingManager` could resolve callbacks absent from the request via the application-wide `ToolCallbackResolver`. Since 2.0.1, only callbacks attached via `.tools(...)`, `.defaultTools(...)`, or `ToolCallingChatOptions.toolCallbacks(...)` are executed by default.

```properties
# Default in Spring AI 2.1.0
spring.ai.tools.resolution.fallback.enabled=false
```

It can be re-enabled for legacy compatibility:

```properties
spring.ai.tools.resolution.fallback.enabled=true
```

**Do not enable this globally just to make regression tests pass.** The default resolver may know about bean-registered tools that the current request is not permitted to invoke. The safe migration path is attaching callbacks explicitly per request according to actor/tenant/resource policy.

If fallback is genuinely required, restrict `ToolCallbackResolver` with an allowlist and re-verify authorization inside the callback/service. The model knowing a tool name is not evidence that the user has permission to call it.

## 16. ToolContext No Longer Auto-Carries Conversation History

In the 2.0 changes, `ToolContext.TOOL_CALL_HISTORY` and `ToolContext.getToolCallHistory()` were removed. Conversation history is no longer auto-populated into `ToolContext`.

Rationale: callbacks should process arguments and business context supplied by the application; maintaining history belongs to the advisor/session layer.

Replace reading history from `ToolContext` with:

- `ToolCallingAdvisor` or Session Memory to manage conversational turns.
- `ToolContext` holding only safe, authenticated actor/tenant/correlation/credential handles.
- If a callback needs business facts, passing them as schema-defined parameters or looking them up from server-owned state after authorization checks.

```java
String result = chatClient.prompt()
        .user(question)
        .tools(orderTool)
        .toolContext(Map.of(
                "actorId", authenticatedActor.id(),
                "tenantId", authenticatedActor.tenantId()))
        .call()
        .content();
```

Do not build a `Map` containing the entire chat history and stuff it into `ToolContext` to "restore the old behavior": doing so risks unbounded memory growth, data leakage, and broken responsibility boundaries.

## 17. Memory Advisor Order Changes and Session Memory in 2.1

Since 2.0, `MessageChatMemoryAdvisor` defaults to order `HIGHEST_PRECEDENCE + 200`, placing it **outside** `ToolCallingAdvisor` at order `+300`. As a result:

- The memory advisor reads history once before the tool loop begins.
- `ToolCallingAdvisor` maintains full history internally across model rounds inside the loop.
- The repository only receives the final user message and assistant final response; it does not see intermediate tool messages.

If you place a memory advisor **inside** the loop (order greater than `+300`), the repository must support persisting `AssistantMessage` containing tool calls and `ToolResponseMessage`. Not all `ChatMemoryRepository` implementations support this.

In **2.1.0**, `ChatMemory`, `MessageWindowChatMemory`, `ChatMemoryRepository`, and related adapters are marked **deprecated**, scheduled for removal in 3.0.0. The replacement direction is **Session Memory**, using an event log and turn-based views/compaction.

Example of the new approach:

```java
ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(
                SessionAdvisors.builder(sessionService).build())
        .build();
```

In the request, pass a server-managed session ID:

```java
String answer = chatClient.prompt()
        .user(question)
        .advisors(SessionAdvisors.session(sessionId))
        .tools(orderTool)
        .call()
        .content();
```

`SessionAdvisors` coordinates `SessionMemoryAdvisor` inside the loop and `SessionTurnAdvisor` outside, properly persisting tool messages and `returnDirect` cases. When migrating persisted history, plan data migration, verify tool-call/tool-response ordering, and enforce session access control—don't merely swap class names.

## 18. New MessageParts in Spring AI 2.1

`AssistantMessage` and `UserMessage` in 2.1 store content in an ordered list of `MessagePart` entries, such as `TextPart`, `ReasoningPart`, `ToolCallPart`, `ToolResultPart`, `MediaPart`, and `UnknownPart`.

Familiar getters like `getText()`, `getMedia()`, and `getToolCalls()` still exist, but act as views over ordered parts. Note:

- `getToolCalls()` and `getMedia()` return **unmodifiable lists**; use builders instead of calling `.add()` on getters.
- Message equality/hash includes parts; tests comparing messages containing media may change behavior.
- Streaming emits partial parts; `AssistantMessage.hasToolCalls()` and `getToolCalls()` ignore partial `ToolCallPart` entries.
- A custom model streaming tool arguments must emit the **complete tool-call part** at the right index, not just deltas.
- Persisting messages as plain text alone can discard reasoning/tool/media parts needed for replay.

Example of reading tool calls safely:

```java
ChatResponse response = chatClient.prompt()
        .user(question)
        .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
        .call()
        .chatResponse();

if (response != null && response.hasToolCalls()) {
    for (AssistantMessage.ToolCall call
            : response.getResult().getOutput().getToolCalls()) {
        audit.recordRequestedTool(call.id(), call.name());
    }
}
```

Never treat a partial delta as a new callback execution or attempt to reconstruct a call from an incomplete JSON string.

## 19. Tool Call Limits, Usage, and Behavior Changes in 2.0.3/2.1

Moving into version 2.0.3, `DefaultToolCallingManager` enforces default limits:

- **40 calls per tool name within a single turn**.
- **150 total tool calls within a single turn**.

These limits remain in the 2.1.0 line. They can be tuned via `ToolCallingManager.builder().maxCallsPerTool(...)`, `maxTotalToolCalls(...)`, and `spring.ai.tools.limits.*` properties once safety has been evaluated for your business case.

Additionally, `ToolCallingAdvisor` accumulates usage across **all model calls** in the tool loop rather than reflecting only the final call. After upgrading, token-counting dashboards or unit tests may show higher numbers even though the application performs no extra work. Review usage/metric definitions before reporting a cost increase.

```java
ToolCallingManager manager = ToolCallingManager.builder()
        .maxCallsPerTool(20)
        .maxTotalToolCalls(60)
        .build();
```

Not every `maxModelCalls` setting is a `ToolCallingManager` option; managing total model rounds is a separate orchestration budget. When setting limits, test failures, retries, tool batches, and termination conditions.

## 20. Tool Confirmation Is New in Spring AI 2.1

Spring AI 2.1 introduces `@Tool(requiresConfirmation = true)` and manager confirmation policies. For sensitive tools:

```java
public class OrderActionTools {

    private final OrderService orderService;

    public OrderActionTools(OrderService orderService) {
        this.orderService = orderService;
    }

    @Tool(
        description = "Cancel an order after confirmation",
        requiresConfirmation = true)
    public CancellationResult cancelOrder(String orderId) {
        return orderService.cancelAuthorized(orderId);
    }
}
```

When the model requests a tool requiring confirmation, `ToolCallingAdvisor` pauses before executing any call in that batch. The application reads the response (not just `content()`), presents the approval prompt, and processes decisions via `ToolCallingManager`.

The application must still:

- Authenticate the approver and check permissions on the target resource.
- Store the paused reply in a server-owned store rather than trusting a client-resubmitted version.
- Prevent replay/duplicate execution using idempotency keys.
- Handle mixed batches containing both sensitive tools and read-only tools.
- Consider Session Memory to preserve complete history before and after pausing.

If you are on 2.0.x, do not copy `requiresConfirmation` or 2.1 decision APIs without verifying they exist in your target artifact.

## 21. OpenAI Strict Mode Change in 2.0.3/2.1

According to the Upgrade Notes, `OpenAiChatModel` on the 2.0.3 branch no longer sends tool schemas with `strict(true)` by default; the default became **non-strict**. Reason: the JSON Schema generator with optional parameters did not satisfy the strict contract under the previous handling.

To re-enable strict mode explicitly:

```java
OpenAiChatOptions options = OpenAiChatOptions.builder()
        .strict(true)
        .build();
```

When enabled, Spring AI handles nullable/required fields for optional parameters to match OpenAI strict mode. Test all `@ToolParam(required = false)`, `@Nullable`, enums, and nested DTOs against the target provider/version. Do not treat strict mode as a substitute for server-side validation or authorization.

If legacy code relied on default strict mode without configuring it explicitly, argument selection behavior may change after upgrading even when tool names remain unchanged.

## 22. Changes Outside the Tool API That Still Affect Tool Calling

A real-world upgrade also touches surrounding areas:

| Area | Example Change | What to Check |
| --- | --- | --- |
| Chat options | `ChatModel#getDefaultOptions()` deprecated in favor of `getOptions()` | Custom model wrappers and unit tests |
| Properties | `.options.` prefix on model properties flattened in 2.0 | `application.yml` and property binding |
| Provider SDK | Anthropic 2.1 uses Java SDK 3.x; APIs/headers changed | Proxies, interceptors, authentication, HTTP logs |
| MCP SDK | Spring AI 2.0 uses MCP Java SDK 2.x; tool input validation changed | MCP tool schemas/handlers |
| Spring Boot | Boot line and dependency stack must match target | Auto-config, HTTP client, security |
| Media API | `Media.Builder.data(Object)` moved to typed overloads in 2.1 | Custom multimodal tools |
| Observability | Tool span names/attributes differ from prior releases | Dashboards/tracing queries |
| Streaming | Message aggregation and tool-call partial parts changed | Streaming UI, aggregators, memory |
| Session persistence | `ChatMemory` deprecated; new session stores | Conversation replay and migrations |

An application using only basic `@Tool` methods might need minimal Java edits, yet still fail if the provider SDK changes auth headers, strict schema handling, HTTP timeouts, or MCP server-side validation.

## 23. How to Verify APIs Using Javadoc and Official Sources

For example, when encountering advice to "use `ToolCallAdvisor`," verify along this sequence:

1. Open the Upgrade Notes and search for `ToolCallAdvisor` in the 1.x → 2.0 section.
2. Open Javadoc for the **exact target version** and look up `ToolCallingAdvisor`.
3. Check the package, builder methods, return types, and deprecated markers.
4. Compare with your current imports and code.
5. Confirm that the JAR resolved by your build actually contains that class.
6. Write a test exercising the advisor chain to ensure there is no duplicate `ToolAdvisor`.

On the JVM, compile and runtime errors fall into distinct patterns:

| Error | Priority Diagnosis |
| --- | --- |
| `cannot find symbol ToolCallAdvisor` | Class was renamed; check migration notes |
| `cannot find symbol internalToolExecutionEnabled` | Method was removed |
| `cannot find symbol toolNames` | Legacy name-based API no longer exists |
| `NoSuchMethodError` at runtime | Mixed JAR versions or binary incompatibility |
| `ClassNotFoundException` | Missing starter/module or dependency exclusion |
| `No qualifying bean of type ChatModel` | Provider starter/properties/auto-config misconfigured |
| `duplicate ToolAdvisor` | Manual tool advisor conflicts with auto-registration |
| Model returns tool call with no execution | Using `ChatModel` directly or opted out of advisor |
| Tool history incompatible with provider | Message parts dropped or memory placed outside loop |

Never resolve `NoSuchMethodError` by skipping tests or disabling tool calling. Inspect dependency resolution and target Javadoc first.

## 24. Build an API Migration Table During the Upgrade

A practical table can include these columns:

| Old API/Behavior | Direction in Target 2.x/2.1 | Evidence to Verify |
| --- | --- | --- |
| `ToolCallAdvisor` | `ToolCallingAdvisor` | Upgrade Notes + Javadoc |
| Legacy `FunctionCallback` | `ToolCallback` / `FunctionToolCallback` | Exact artifact API |
| `toolNames(...)` | `.tools(callback)` | Tool definition + dispatch test |
| `tools(Consumer<ToolSpec>)` | `.tools(...)` + `.toolContext(...)` | Compile + context test |
| `internalToolExecutionEnabled` | `ChatClient` advisor or custom manager loop | Multi-round integration test |
| `ChatModel.call` auto-loops | Raw model result only; app orchestrates | Test callback does not auto-run |
| Implicit resolver fallback | Request-attached tools; fallback off | Authorization/security test |
| `ToolContext` holds history | Advisor/Session Memory manages history | Conversation replay test |
| `MessageChatMemoryAdvisor` | Session Memory (recommended in 2.1) | Persistence round-trip |
| Streaming partial call execution | Execute only on complete tool call | Streaming test |
| Message tools with mutable getter list | Immutable view + builder parts | Serialization/equality tests |

Also record **source version / target version**, severity, owner, and test results. If an API is merely deprecated rather than removed, you do not have to refactor every occurrence in the same release, though you should avoid writing new code against APIs slated for removal in 3.0.

## 25. Unit Tests That Catch Tool Loop Issues After Upgrading

Using a fake model returning an `AssistantMessage` with a `lookup_order` tool call and a fake callback, tests should prove:

- When using `ChatClient` with auto tool advisor, the callback executes once and the model receives `ToolResponseMessage`.
- When using `ChatModel` directly, the callback does **not** run automatically.
- Tool name/arguments are accurate without fabricating missing facts.
- Authorization from `ToolContext` is checked before any side effect.
- A denied tool callback does not run even if the model requests its exact name.

Illustrative skeleton:

```java
@Test
void chatClientExecutesToolThroughAdvisor() {
    // fakeModel: round 1 requests lookup_order(call-1),
    // round 2 reads ToolResponseMessage and returns the conclusion.
    ChatClient client = ChatClient.builder(fakeModel)
            .defaultTools(fakeLookupOrderCallback)
            .build();

    String answer = client.prompt()
            .user("Status of order ORD-42")
            .call()
            .content();

    verify(fakeLookupOrderCallback, times(1))
            .call(anyString(), any(ToolContext.class));

    assertThat(answer).contains("SHIPPED");
}
```

`fakeModel` and `fakeLookupOrderCallback` are application-built test fixtures. You may need to adjust mocks if the tool runner calls a different overload; the main objective is verifying behavior, not copy-pasting this test verbatim into every project.

Complementary test for direct `ChatModel`:

```java
@Test
void directChatModelDoesNotAutoExecuteTools() {
    ChatResponse response = fakeModel.call(promptWithToolDefinition);

    assertThat(response.hasToolCalls()).isTrue();
    verifyNoInteractions(fakeBusinessService);
}
```

Never use production callbacks in tests with side effects. With fake models, always set a maximum number of model rounds so a broken orchestration loop cannot spin indefinitely.

## 26. Integration Tests: Verifying Loops, Memory, and Failures

Checklist of post-upgrade cases:

| Case | Assertion |
| --- | --- |
| No tool needed | Model responds directly, callback does not execute |
| Single tool call | Callback runs once and response is fed back to model |
| Multiple tool calls in same response | Execution count matches, tool call IDs are not mixed up |
| Multiple consecutive rounds | Model receives complete tool history before next round |
| Unattached tool | Fallback off blocks callbacks outside the request |
| Unauthorized tool | Service rejects before invoking business system |
| Missing required arguments | Clarification requested or validation rejects; no fabricated input |
| Tool error/timeout | No false success reported, no raw exception leaked |
| `returnDirect` tool | Returns result to caller, skips extra model round when conditions hold |
| Tool confirmation | Pauses before running batch, resumes only upon approval |
| Tool call limits | Correct behavior when exceeding per-tool/total limits |
| Streaming partial deltas | Does not invoke callback merely upon receiving partials |
| Session memory | Persists and reloads tool-call requests/results in order |
| Token usage | No double counting when reading cumulative usage |
| Restart | Session/tool history replays cleanly on target store |

All cases involving side effects must run against fake tools or sandboxes. When default behaviors change, test negative cases where a tool **must not** execute; testing only the happy path is insufficient.

## 27. Common Mistakes When Reading Migration Guides

- Looking at code on an unversioned blog post and copying it onto target 2.1.
- Taking an example from a `SNAPSHOT` page and assuming stable includes that API.
- Reading the target reference docs while skipping **Upgrade Notes** on old behavior changes.
- Overlooking patch changes such as fallback disabled and token usage accumulation.
- Relying on artifact names without checking the resolved dependency tree.
- Upgrading Spring AI alongside model/provider/SDK changes without isolating test variables.
- Enabling resolver fallback broadly to patch over an old tool name.
- Switching to `ChatClient` while leaving an outer custom loop in place, causing duplicate tool calls.
- Using `ChatModel` directly and being surprised when tools fail to execute.
- Assuming `ToolContext` still stores conversation history as before.
- Migrating memory repositories without testing tool-response round-trips.
- Stopping at compilation without evaluating post-upgrade tool selection and argument accuracy.
- Weakening security policies or disabling confirmation just to make regressions pass.
- Deploying without a rollback plan when the new version changes runtime behavior.

## 28. Safe Rollout and Rollback Process

```mermaid
sequenceDiagram
    participant D as Developer
    participant CI as CI / Integration tests
    participant ST as Staging
    participant PR as Production canary

    D->>D: Lock versions + migration matrix
    D->>CI: Compile + tests + dependency check
    CI-->>D: Build and regression results
    D->>ST: Deploy target version
    ST->>ST: Fake tools + provider + security tests
    ST-->>D: Quality/latency/cost comparison
    D->>PR: Small canary if PASS
    PR-->>D: Error, tool-call, cost, session metrics
    D->>D: Roll forward or rollback
```

Pre-rollout gates:

1. Build confirms effective Spring AI/Boot versions.
2. Tool definitions, argument schemas, and callback execution all pass.
3. No unauthorized tools execute.
4. No error responses leak sensitive data.
5. Tool-call limits, confirmation, and defaults are explicitly tested.
6. Session memory and persisted history are compatible or backed by a migration plan.
7. Task success, p95 latency, and cost do not regress beyond approved thresholds.
8. Rollback path is compatible with stored data or has a documented recovery strategy.

When migrating persistent chat memory to Session Memory, a **binary rollback** might not read the new data format; test the rollback path in staging and consider reversible migrations or controlled dual-reads. Never assume that changing the BOM version back is enough to revert everything cleanly.

## 29. Version-Exact API Verification Checklist

- [ ] Lock down exact source/target Spring AI releases; never just write "latest."
- [ ] Align target Spring Boot and Java versions per official guidance.
- [ ] Use the target Spring AI BOM; do not mix module versions.
- [ ] Inspect the dependency tree / effective POM or Gradle `dependencyInsight`.
- [ ] Read full Upgrade Notes for every step between the two versions.
- [ ] Cross-check target-version reference docs and Javadoc before changing methods.
- [ ] Do not treat SNAPSHOT-only APIs as proof of stable release availability.
- [ ] Migrate legacy `ToolCallAdvisor`/`FunctionCallback`/`toolNames`/`ToolSpec` where needed.
- [ ] Do not rely on `ChatModel` auto-running the tool loop on Spring AI 2.x.
- [ ] Understand `ChatClient` auto-registration of `ToolCallingAdvisor` and the single-`ToolAdvisor` invariant.
- [ ] Verify `defaultTools`, request `tools`, and fallback policy.
- [ ] Never copy actor/tenant/credentials from model arguments into `ToolContext`.
- [ ] Review `ChatMemory` advisor order and Session Memory plan when targeting 2.1.
- [ ] Test `MessagePart`/streaming complete calls and tool-response persistence.
- [ ] Verify default tool-call limits, cumulative usage, and OpenAI strict settings.
- [ ] Test no-tool, multi-tool, multi-round, timeout, authorization, and confirmation cases.
- [ ] Run quality/latency/cost baselines before and after upgrading.
- [ ] Establish canary, monitoring, and rollback plans; never disable security to make tests pass.

## Key Takeaways

- **Migration guides are change maps; Javadoc and the dependency tree are proof an API exists.**
- Spring AI 2.x moves tool-loop responsibility out of `ChatModel`; use `ChatClient` with `ToolCallingAdvisor` or orchestrate manually via `ToolCallingManager`.
- `ToolCallback` is the stable 2.x tool API; legacy `FunctionCallback` and bare `Function` `toolNames` are removed.
- `ChatClient.tools(...)` appends to defaults rather than narrowing the default set. Resolver fallback is disabled by default since 2.0.1.
- `ToolContext` holds application-provided context and no longer auto-carries conversation history.
- Spring AI 2.1.0 introduces ordered `MessagePart`, Session Memory, and confirmation; `ChatMemory` is deprecated.
- Partial streaming tool calls must not execute; only complete calls are valid.
- Verify default changes in limits, usage aggregation, and provider-specific strict/schema settings.
- Compiling is not enough: regression tests are needed for tool selection, arguments, authorization, memory, and error handling.
- A successful upgrade means **business behavior and security remain correct** on the new version—not merely eliminating import errors.

## References

- [Spring AI — Upgrade Notes (stable)](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)
- [Spring AI — Getting Started and BOM](https://docs.spring.io/spring-ai/reference/getting-started.html)
- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1.0 — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1.0 — ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html)
- [Spring AI 2.1.0 — Tool Call Confirmation](https://docs.spring.io/spring-ai/reference/api/tools/tool-call-confirmation.html)
- [Spring AI 2.1.0 — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html)
- [Spring AI 2.1.x — API/Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/)
- [Spring AI — Source releases/tags](https://github.com/spring-projects/spring-ai/releases)

The changes and examples are presented according to official Spring AI 2.1.0 documentation and Upgrade Notes at the time of writing. Snippets labeled **"Old"** are solely for identifying migration patterns and must not be used directly in 2.1.0 projects. When applying in practice, verify your Spring Boot version, provider SDK, dependency graph, and test results in your application environment; do not infer compatibility from an example targeting a different version.

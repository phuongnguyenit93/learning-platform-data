# Combination and Override Rules Between Defaults and Invocation-Time Configuration

Spring AI lets you register tools at multiple levels: default configuration on `ChatClient`, per-request configuration, and direct options on `ChatModel`. These levels do not follow the same combination rules. If you do not distinguish them clearly, you can accidentally omit needed tools, expose a sensitive tool to too many requests, or assume a tool with the same name will automatically replace another.

In the Spring AI 2.1.0 documentation, the primary rules are:

- With `ChatClient`, invocation-time `.tools(...)` is appended to the client's `.defaultTools(...)`.
- When calling `ChatModel` directly, the tool callback list in the request options replaces the list in the model's default options.
- With `ToolContext`, default context and request context are merged; the runtime value wins on key collisions.

One release-line-dependent detail: Spring AI 2.1.1-SNAPSHOT documentation states that `.tools(...)` replaces the callback list inside `.options(...)` when both are configured on the same request. The section below explicitly scopes this version note; verify it before relying on it for another release.

These are list- and map-combination rules. They do not mean a tool with the same name replaces another element-by-element. Tool names must still be unique in the final tool set.

## Distinguishing configuration layers

Before choosing how to register tools, identify which API you are using and where configuration is placed.

| Layer | Common API | Scope |
|---|---|---|
| `ChatClient` defaults | `ChatClient.builder(chatModel).defaultTools(...)` | Default tools for requests created from that client. |
| Per-request `ChatClient` | `chatClient.prompt().tools(...)` | Appends tools for the current request. |
| `ChatClient` request options | `chatClient.prompt().options(...)` with `ToolCallingChatOptions` | Tool callback options inside request options; has specific precedence rules when `.tools(...)` is also called. |
| `ChatModel` defaults | `ToolCallingChatOptions` set when creating the model | Tools in the default options of the model instance. |
| Per-request `ChatModel` | `Prompt` containing `ToolCallingChatOptions` | Tool callback list for a direct request to the model. |
| Default and runtime context | `defaultToolContext(...)`, `toolContext(...)` | Auxiliary data passed into tools at execution time, not the tool list. |

Do not lump these layers together into a single "default tools" concept. `ChatClient` also includes an advisor orchestrating the tool-calling loop; `ChatModel` is a lower-level API and does not automatically execute tool calls in Spring AI 2.x.

## ChatClient rule: runtime tools are appended

With `ChatClient`, `.defaultTools(...)` registers a shared tool set for requests created from the client. `.tools(...)` adds tools needed only for a single invocation.

```java
ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultTools(accountTools, orderQueryTools)
        .build();

String answer = chatClient.prompt()
        .user("Look up order DH-100 and my account information")
        .tools(shippingTools)
        .call()
        .content();
```

In this example, the request has a tool set consisting of:

- `accountTools` and `orderQueryTools` from the default configuration.
- `shippingTools` added specifically for the current request.

The next request using the same `chatClient` still has the two default groups, but does not automatically retain `shippingTools` from the previous call. This structure works well when some tools are always needed while specialized tools fit only a single business flow.

`defaultTools(...)` and `tools(...)` accept multiple object kinds: instances with `@Tool` methods, `ToolCallback`, `ToolCallbackProvider`, or arrays/collections of them. You can mix multiple declaration styles within the same set.

Another default source can sit on the underlying `ChatModel`: the model may have been configured with `ToolCallingChatOptions.toolCallbacks(...)`. When `ChatClient` sends a request-level tool list, this request-level list overrides the callback list in `ChatModel`'s default options. Therefore, do not assume `ChatClient.defaultTools(...)` automatically merges in a list set on `ChatModel` options. Pick one place to manage the tool catalog or merge the needed list yourself.

### Can runtime tools be used to remove default tools?

No. With `ChatClient` 2.1.0, `.tools(...)` is additive, not a replacement for `.defaultTools(...)`. If a client defaults to `accountTools` and `orderQueryTools`, calling `.tools(reportTool)` still keeps both default groups and adds `reportTool`.

If a request must have a restricted tool set, design the client or registration flow around that set. Common approaches:

- Create separate `ChatClient` instances per permission group or task type, each with appropriate default tools.
- Do not register filtered tools as defaults; select and pass the list per request.
- Build a `ToolCallbackProvider` or tool-selection layer based on authenticated permissions before sending the request.

Never try to "delete" a default tool by passing another tool with the same name. Duplicate names are treated as conflicts, not a safe override mechanism.

## Caveat when combining options(...) and tools(...)

A request can receive `ChatOptions` via `.options(...)`. If those options contain `ToolCallingChatOptions.toolCallbacks(...)` and the same request also calls `.tools(...)`, do not assume the two lists are concatenated. Spring AI 2.1.1-SNAPSHOT documentation notes that `.tools(...)` replaces the callback list in `.options(...)`. Because this detail is tied to a specific release line, check the documentation/Javadoc for your locked version before relying on it.

Example to avoid:

```java
ToolCallingChatOptions options = ToolCallingChatOptions.builder()
        .toolCallbacks(defaultCallbacks)
        .build();

chatClient.prompt()
        .user("Find order information")
        .options(options)
        .tools(shippingTool)
        .call()
        .content();
```

In the case described in the 2.1.1-SNAPSHOT documentation, do not assume the request has both `defaultCallbacks` and `shippingTool`. `.tools(shippingTool)` replaces the callback list in the request options. If you want explicit control over the callback set for this request, construct one complete list and pass it through one clear configuration path.

Example building an explicit merged list:

```java
List<ToolCallback> requestTools = new ArrayList<>(defaultCallbacks);
requestTools.add(shippingTool);

ToolCallingChatOptions options = ToolCallingChatOptions.builder()
        .toolCallbacks(requestTools)
        .build();

chatClient.prompt()
        .user("Find order and shipping information")
        .options(options)
        .call()
        .content();
```

Here, your application code explicitly determines the final tool set. Avoid passing one list via `.options(...)` and another via `.tools(...)` without a clear reason.

## ChatModel rule: runtime options replace default options

When calling `ChatModel` directly, tools are placed in `ToolCallingChatOptions.toolCallbacks(...)`. If the model instance already has a default list and the request also supplies a list, the request list completely replaces the default list.

```java
ToolCallback[] defaultTools = {
        accountTool,
        orderQueryTool,
        shippingTool
};

ChatModel chatModel = OllamaChatModel.builder()
        .ollamaApi(ollamaApi)
        .options(ToolCallingChatOptions.builder()
                .toolCallbacks(defaultTools)
                .build())
        .build();

ToolCallingChatOptions runtimeOptions = ToolCallingChatOptions.builder()
        .toolCallbacks(reportTool)
        .build();

ChatResponse response = chatModel.call(
        new Prompt("Generate order report", runtimeOptions)
);
```

In this example, the model receives `reportTool`; the three default tools are not appended automatically. If you want to keep the default tools and add a tool, the application must merge the lists before building the runtime options.

```java
List<ToolCallback> combined = new ArrayList<>(Arrays.asList(defaultTools));
combined.add(reportTool);

ToolCallingChatOptions runtimeOptions = ToolCallingChatOptions.builder()
        .toolCallbacks(combined)
        .build();
```

This rule applies to the direct `ChatModel` calling path. Do not extrapolate `ChatClient`'s append rule to assume `ChatModel` merges the two lists automatically.

### Direct ChatModel does not run the tool-calling loop automatically

In Spring AI 2.x, `ChatModel.call(prompt)` and `ChatModel.stream(prompt)` send tool definitions to the model and return a response containing tool calls if requested by the model. They do not execute callbacks and call the model back automatically. The caller must orchestrate the loop manually, or use `ChatClient` with `ToolCallingAdvisor` if you want the framework to manage that cycle.

Therefore, when using `ChatModel` directly, the application's responsibilities include:

1. Building the complete callback list for the request.
2. Sending the `Prompt` along with tool options.
3. Checking whether the response contains tool calls.
4. Calling `ToolCallingManager` to execute callbacks and construct the updated conversation history.
5. Sending the history along with the required options for the next turn.
6. Stopping when the model returns a final answer or when the loop limit is reached.

Do not confuse "tool definitions were sent to the model" with "callbacks were executed."

## ToolContext: default map merged with runtime map

`ToolContext` is auxiliary data passed into callbacks at execution time. It is not a tool list and is not sent to the model as JSON arguments.

`ChatClient.Builder` has `defaultToolContext(...)`; the request has `toolContext(...)`. If the same key appears in both maps, the runtime value takes precedence.

```java
ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultToolContext(Map.of(
                "application", "support-portal",
                "locale", "vi-VN"
        ))
        .defaultTools(orderQueryTool)
        .build();

String answer = chatClient.prompt()
        .user("Look up order DH-100")
        .toolContext(Map.of(
                "requestId", requestId,
                "locale", "en-US"
        ))
        .call()
        .content();
```

The final context contains `application=support-portal`, the current request's `requestId`, and `locale=en-US` because the runtime value overrides `vi-VN`.

Do not place `userId`, `tenantId`, or user permissions into the default context of a multi-user shared client. Derive identity values from the authenticated security context on each request and pass them via `toolContext(...)`. If you forget to pass a runtime key, an old default value could be used unintentionally in the wrong scope.

## Duplicate names are not overrides

The tool name is the key the model uses to request execution. Within a request's final tool set, every name must be unique.

With `ChatClient`, lists from defaults and runtime are merged and then validated. If two callbacks share the same name, the request fails with `IllegalStateException`. Spring AI does not pick the runtime callback to replace a default callback with the same name.

On the direct `ChatModel` path or a custom loop using a manually assembled callback list, `ChatClient`'s merged-list validation does not run automatically. A name-based resolver might select the first callback in the list without raising an error. This is especially dangerous when mixing internal callbacks with tools from MCP or remote sources.

Handle conflicts by:

- Giving distinct names per business domain, e.g., `orders_getStatus` and `shipping_getTracking`.
- Using prefixes for tools coming from different servers or providers.
- Filtering out unneeded callbacks before registration.
- Validating name uniqueness on the final list before sending to `ChatModel` or a custom loop.

Do not rely on registration order to override callbacks with the same name. Ordering is not a reliable override policy.

## ToolCallbackResolver and resolution fallback

Spring AI uses `ToolCallbackResolver` to find callbacks by name. In the default configuration, `StaticToolCallbackResolver` is built from eligible `ToolCallback` beans and `ToolCallbackProvider` beans in the application context. The fact that a callback exists in the resolver does not mean it is sent to the model on every request.

By default, `spring.ai.tools.resolution.fallback.enabled=false`: only callbacks attached to the request are executed. If fallback is enabled, a tool call whose name is not in the request's callback list can still be found in the resolver and executed.

```properties
# Default: execute only callbacks attached to the request
spring.ai.tools.resolution.fallback.enabled=false
```

Do not enable fallback merely for the convenience of looking up tools by name. When enabled, any callback the resolver can locate becomes executable even if the request did not intentionally attach it, including write or high-risk tools. If you need this mechanism, strictly control the resolver, constrain the catalog of callbacks it returns, and continue checking permissions inside each callback/service.

## Choosing default tools by permissions and risk level

Default tools are convenient, but they expand the set of tools always available to requests on that client. Classify tools before registering them:

| Group | Typical Registration Approach | Reason |
|---|---|---|
| Low-risk, frequently used read tools | Can be set as defaults if permissions are still checked at runtime | Reduces repetitive configuration on common requests. |
| Business-flow-specific tools | Add via `.tools(...)` on the request | Appears only when the task needs it. |
| Data-writing or high-impact tools | Provide only after checking permissions and preconditions per request | Prevents sensitive tools from always being present in every conversation. |
| Tools from MCP or external sources | Filter, namespace, and register intentionally | Avoids name collisions and limits the scope of sources not fully controlled by the app. |

Omitting a tool from a request is a surface-reduction layer, not a replacement for authorization inside the callback/service. Every execution must still verify permissions on the specific resource.

## Examples of choosing configuration by scenario

| Scenario | Configuration Approach |
|---|---|
| Every request supports looking up orders | Register `orderQueryTool` with `defaultTools(...)`. |
| Only report-generation requests need `reportTool` | Add `reportTool` via `.tools(...)` on the request. |
| Request needs an exact tool list without defaults | Use a client with an appropriate default set or build a filtered callback set before calling. |
| Calling `ChatModel` directly and need defaults plus another tool | Merge default callbacks with the runtime callback in code before building `ToolCallingChatOptions`. |
| Same request needs to pass a new `requestId` | Pass via `.toolContext(...)`; runtime values override default context keys. |
| Integrating local tools and MCP tools | Ensure unique names, namespace external sources, and validate the final list. |

## Testing combination and override rules

Do not test only the model's final text answer. Verify the exact set of tool definitions and context the request receives.

| Test Case | Expected Result |
|---|---|
| `ChatClient` has defaults A, B and runtime C | Model receives A, B, C. |
| `ChatClient` has defaults A, B and request omits `.tools(...)` | Model receives A, B. |
| `ChatClient` has defaults A, B; request adds a callback named A | Validation fails on duplicate name; does not replace A. |
| Request has `.options(...)` containing A, B and `.tools(C)` | Callback list from `.tools(C)` is used instead of the callback list in request options. |
| `ChatModel` defaults A, B and runtime C | Model receives only C. |
| `ChatModel` defaults A, B and application-merged runtime list A, B, C | Model receives A, B, C. |
| Default context has `locale=vi-VN`, runtime has `locale=en-US` | Callback receives `locale=en-US`. |
| Two concurrent requests with different `userId` values | Each callback receives its own request's context; no cross-request data leakage. |
| Local tool and MCP tool share a name via `ChatClient` | Request is rejected due to duplicate name; rename or filter the source. |
| Custom `ChatModel` loop has duplicate names | Validate the list manually; do not rely on `ChatClient`'s automatic validation. |

Extract callback-list construction into a unit-testable function. That function takes verified permissions/task and returns a filtered tool list, rather than taking arbitrary tool names from user input and registering them directly.

## Spring AI version notes

Combination rules have changed across release lines. Spring AI 1.0 documentation describes `ChatClient` default tools and runtime tools such that runtime tools completely replace default tools. Current Spring AI 2.1.0 documentation describes `ChatClient` `.tools(...)` as appending to `.defaultTools(...)`. Do not copy examples from 1.x docs without checking your project's release line.

In addition, configuration APIs changed across versions. In Spring AI 2.x, `ChatClient` uses `.tools(...)` and `.defaultTools(...)` for callbacks, providers, or `@Tool` objects; context is configured separately with `.toolContext(...)` and `.defaultToolContext(...)`. Check the Javadoc/documentation matching the exact version locked in your dependencies.

Official references:

- [Spring AI 2.1.0 – Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1.0 – Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI 2.1.0 – ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html)
- [Spring AI 1.0 – Tool Calling](https://docs.spring.io/spring-ai/reference/1.0/api/tools.html)
- [Spring AI 2.1.1-SNAPSHOT – Tool Specification Reference](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/tools/reference.html) (in development; use to cross-check `options(...)`/`.tools(...)` details and re-verify when upgrading)

## Practice exercise

Create a `ChatClient` for a customer support application:

1. Register `customerLookupTool` and `orderQueryTool` as default tools.
2. Add `shipmentTrackingTool` only on requests asking about delivery.
3. Try adding a callback with the same name as `orderQueryTool` and observe the duplicate-name error.
4. Build a request with separate `ToolCallingChatOptions`; inspect the difference when using `.options(...)` and `.tools(...)` together.
5. Use `defaultToolContext` for `application` and `locale`, then pass a new `locale` and `requestId` on the request.
6. Create an example calling `ChatModel` directly with default callbacks and runtime callbacks; prove that the runtime list replaces defaults.
7. Build an explicit merged list to preserve both defaults and additional tools.
8. Enforce authorization per tool in the service, even when the tool is registered as a default.

You are done when you can accurately predict each request's tool set and context, explain why `ChatClient` and `ChatModel` behave differently, and catch name conflicts before tools execute.

## Checklist

- [ ] Identified whether using `ChatClient` or calling `ChatModel` directly.
- [ ] Distinguished `defaultTools(...)`, `.tools(...)`, and callbacks in `ToolCallingChatOptions`.
- [ ] For `ChatClient`, accounted for runtime tools appending to defaults.
- [ ] For `ChatModel`, accounted for the runtime callback list replacing defaults.
- [ ] Avoided configuring callback lists in both `.options(...)` and `.tools(...)` without deliberately deciding precedence.
- [ ] Validated unique names across the final tool set.
- [ ] Did not use duplicate names as a way to override callbacks.
- [ ] Reviewed `ToolCallbackResolver` and kept resolution fallback disabled unless governed by an explicit policy.
- [ ] Built runtime context from trusted sources and relied on it to override matching keys in default context.
- [ ] Kept user/tenant identities out of shared multi-user default context.
- [ ] Provided sensitive tools only when needed and always enforced authorization at execution time.
- [ ] Tested the final list, context, and API differences on the project's Spring AI version.

Treat tool registration as a decision about the scope of permissions the model is allowed to request within a request. Understanding the exact combination rules helps the application provide the right tool set, avoid name collisions, and keep per-request data within its proper execution context.

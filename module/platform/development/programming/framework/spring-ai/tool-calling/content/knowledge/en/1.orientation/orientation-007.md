# Prerequisite Knowledge and Roadmap from First Tool to Production

Tool calling connects a language model with an application's data and capabilities. The user asks a question; the model may propose calling a tool with arguments; the application validates the request, executes business code, and returns the result to the model. The model uses that result to generate the subsequent response.

In Spring AI, `@Tool`, `@ToolParam`, `ToolCallback`, input schemas, and `ToolContext` help the application describe, register, and execute tools under a structured contract. These APIs do not hand application control over to the model. The application remains responsible for choosing which tools are exposed, authenticating users, checking permissions, calling business services, bounding execution, and handling errors.

This article helps you identify the foundational knowledge to prepare, understand responsibility boundaries in a tool call, and follow a roadmap from your first read-only tool to a testable and production-ready integration.

## What Should You Be Able to Do After This Lesson?

- Explain that the model only emits a tool-call request; the application's code is what actually executes.
- Read and design a tool contract covering name, description, parameters, schema, and return value.
- Choose between declaring with `@Tool` and creating a `ToolCallback` as appropriate.
- Distinguish model-generated arguments from trusted context passed by the application.
- Trace one or more tool-calling turns, including cases where no tool is called.
- Test access permissions, errors, execution limits, and output quality before taking the integration to production.

## Prerequisite Knowledge to Prepare

You do not need to be an AI specialist to get started. However, you do need solid knowledge of Java, Spring, and backend services to recognize which data is trustworthy and where business rules must be applied.

| Knowledge area | Topics to know | Why it is necessary |
|---|---|---|
| Java | Methods, parameters, return types, classes, records, enums, collections, generics, exceptions, and lambdas | Tools are typically represented as Java methods or functions; input and output data need clear types. |
| Spring and Spring Boot | Beans, dependency injection, configuration, profiles, services, and dependency management | Tools usually call existing application services and use environment-specific configuration. |
| HTTP and business services | REST APIs, timeouts, error codes, transactions, safe repeatability, and system integration | Tools may read data from other services or trigger a business operation. |
| JSON and data contracts | JSON objects, data types, required fields, optional fields, enums, and validation | The model sends structured arguments; the application must deserialize and validate them before execution. |
| Language models | Messages, assistant and tool roles, prompts, context windows, tokens, and non-determinism | You need to understand why a model may pick the wrong tool, generate invalid arguments, or skip calling a tool. |
| Application security | Authentication, authorization, user- or tenant-scoped permissions, data protection, and secret management | A model-generated request does not prove the user is authorized to perform that request. |
| Testing and operations | Unit tests, integration tests, logs, metrics, traces, timeouts, retries, and resource limits | A tool that works in an isolated example can still fail under slow services, concurrent load, or sensitive data constraints. |

If you are new to Spring, learn how to create beans and inject a service first. If you are new to JSON, practice deserializing a JSON object into a DTO and validating bad inputs. Those two skills cover most of the work behind a tool.

## Understanding the Flow and Responsibility Boundaries Properly

A tool call typically goes through the following steps:

```mermaid
flowchart TD
    U["User sends request"] --> A["Application builds ChatClient request"]
    A --> M["Model receives tool definitions"]
    M --> D{"Does model request a tool call?"}
    D -- "No" --> F["Application receives direct response"]
    D -- "Yes" --> V["Application checks name, arguments, and permissions"]
    V --> X["ToolCallback invokes application code and business service"]
    X --> R["Application sends result linked to tool call"]
    R --> M
```

The three components have distinct responsibilities:

| Component | Responsibility | Should NOT be assigned to this component |
|---|---|---|
| Model | Select from provided tools, generate arguments matching the schema, and interpret results | Authenticate identity, decide access permissions on its own, or execute application code directly |
| Spring AI | Help describe and expose tools, forward call requests, dispatch callbacks, and exchange results per the active API | Replace business rules or decide on its own whether a user is authorized to perform an operation |
| Application | Select the tool set, authenticate and authorize, validate inputs, execute business logic, bound resources, and record activity | Assume model-generated arguments are always accurate or always safe |

A tool-call request message is part of the assistant's exchange. It contains the tool name and structured arguments; the message itself is not yet an execution result. The application must execute the permitted tool and then send the corresponding result message. The tool call ID correlates the call request with its result, especially when multiple tools run in the same turn.

If the model does not request a tool call, the application may receive a direct answer. Therefore, never assume a model's answer proves data was queried. For tasks requiring fresh data, the application must verify the actual execution path and claim a lookup occurred only when a corresponding execution result exists.

## Learning Roadmap from First Tool to Production

### 1. Lock Down the Baseline and Test Environment

Before writing a tool, pick a compatible combination of Java, Spring Boot, and Spring AI. Manage dependencies according to the guide for your Spring AI version, such as via the matching BOM. Choose a model provider that supports tool calling and verify its endpoint, credentials, and provider limits.

Record the JDK, Spring Boot, Spring AI versions, and model name in your project. Put secrets into environment variables or your runtime secret manager; never place API keys in source code, prompts, or schemas sent to the model. Create a test profile using a mock model or test resources so tests do not depend on production systems.

**Target outcome:** the project starts cleanly, can send a simple chat request, and has a reproducible test configuration.

### 2. Build Your First Read-Only Tool with `@Tool`

Start with a small, easily verifiable operation that does not mutate state, such as looking up an order status or reading product details. Avoid starting with tools for payments, data deletion, or account updates.

The example below illustrates a lookup method. Type names and signatures may need adjustment depending on the project's Spring AI version:

```java
@Component
class OrderTools {

    private final OrderQueryService orderQueryService;

    OrderTools(OrderQueryService orderQueryService) {
        this.orderQueryService = orderQueryService;
    }

    @Tool(description = "Look up the status of an order that the current user is permitted to view")
    OrderStatusView getOrderStatus(
            @ToolParam(description = "Order ID to look up") String orderId,
            ToolContext toolContext) {

        String userId = (String) toolContext.getContext().get("userId");
        return orderQueryService.findStatusForUser(orderId, userId);
    }
}
```

This snippet illustrates two principles. `@Tool` describes a capability the model can request; `@ToolParam` helps the model understand the parameter. `userId` comes from context passed by the application, while `orderId` is the argument proposed by the model. The service must still verify whether the user has permission to view that order. Never put `userId` in a parameter that the model can choose freely.

After declaring the method, pass the tool-bearing object to the `ChatClient` request according to your version's API. Test at least three cases: a question suitable for calling the tool, a question that needs no tool, and an input where the tool finds no matching data. Inspect both the call request and the execution result rather than reading only the final answer.

**Target outcome:** you can explain when the model chooses to call the tool, which Java method runs, and what result is returned.

### 3. Design Names, Descriptions, and Input Schemas

The schema is the contract for the model to generate arguments. Give each tool a concise name that is unique within the provided tool set and clearly expresses the action or data to access. The description should answer three questions: what the tool does, when to use it, and what limitations apply.

For parameters, describe their meaning rather than merely repeating variable names. Distinguish required, optional, and nullable fields; use enums for finite value sets; use a DTO or record when inputs consist of multiple related fields. Units, date-time formats, time zones, and identifier rules should be stated clearly to prevent misunderstandings.

Schemas help the model produce data in the right shape, but they do not replace runtime validation. The application must still validate lengths, value ranges, formats, relationships across fields, resource existence, and access permissions. An argument with valid JSON types can still be invalid under business rules.

**Target outcome:** a reader can understand the tool contract without reading its implementation, and the application rejects malformed or invalid arguments.

### 4. Know When to Use `@Tool` and When to Use `ToolCallback`

`@Tool` works well when you want to turn a Java method into a tool with declarations close to your business code. When you need explicit control over function types, argument conversion, or integration mechanics, you can construct callbacks directly.

| Approach | When it fits |
|---|---|
| `@Tool` and `@ToolParam` | The tool belongs to a method on a Spring bean; you want to declare functionality and parameters right beside the implementation. |
| `MethodToolCallback` | You want to build a callback from a `Method` and target instance, or need finer control over constructing callbacks from methods. |
| `FunctionToolCallback` | You already have a `Function`, `Supplier`, `Consumer`, or `BiFunction` and want to wrap that function as a tool. |
| Custom `ToolCallback` | You need full control over tool definition, schema, argument conversion, execution, and result representation. |

You do not need to learn every variant at once. Start with `@Tool`, then try `FunctionToolCallback` or custom callbacks when a specific requirement calls for it. Whichever approach you pick, every callback still needs a clear name, description, schema, validation rules, and meaningful return data.

**Target outcome:** you choose how to build callbacks based on application structure rather than picking an API just because it looks shorter.

### 5. Register Tools and Pass `ToolContext`

Declaring a bean with tools does not mean every request is allowed to invoke those tools. The application must explicitly select the tool set per request or user group. Keep tool names unique within the provided set and avoid exposing the entire internal catalog to every conversation.

`ToolContext` is meant for application-supplied information at execution time, such as authenticated user ID, tenant, correlation ID, or resolved policy limits. This data must not be generated by the model as part of JSON arguments. When receiving context, the callback should still verify the data type, presence, and origin of each value before using it.

Permissions must be checked at execution time and on the specific resource. For instance, a user being allowed to call `getOrderStatus` does not mean they may view every order. For write tools, additionally evaluate user confirmation, safe repeatability, and recovery options when an operation fails.

**Target outcome:** each request receives only the necessary tools, and callbacks resolve user identity, tenant, and permissions from trusted sources.

### 6. Understand Single-Turn and Multi-Turn Orchestration

After a tool call occurs, the application or Spring AI's orchestration mechanism executes the callback, adds the result to conversation history, and resumes the exchange with the model. The model may request multiple tools in a single turn or request tools across consecutive turns.

With automatic loops, the framework handles most of recognizing requests, invoking tools, and continuing the dialogue according to your version's configuration. With manual orchestration, the application inspects `ChatResponse`, examines tool calls, invokes `ToolCallingManager` or callbacks using the corresponding API, updates message history, and decides whether to continue or stop. Manual orchestration is useful when you need to insert approval gates, policy checks, or custom state management.

Always preserve the link between tool call IDs, message ordering, and matching results. Set limits on model rounds, total tool calls, per-tool timeout, and total request timeout. Define stop conditions for when the model repeats the same call or exhausts its resource budget.

Orchestration behavior and APIs can vary across Spring AI versions. Read the documentation matching the exact version pinned in your dependencies and verify which component owns the loop. Avoid accidentally running both a manual loop and an automatic advisor for the same request.

**Target outcome:** you can trace the path of a tool call, monitor multiple calls, and accurately enforce termination conditions.

### 7. Design Results and Handle Errors

Tool results should contain exactly the data needed for the next step. Prefer structured DTOs with clear field names and source or read-timestamp metadata when freshness matters. Avoid returning raw database entities, unnecessary personal data, access tokens, credentials, or internal payloads.

Classify errors before deciding how to respond:

- Argument or schema errors: data does not conform to the contract.
- Authorization errors: user is not allowed to access the resource or perform the action.
- Business errors: resource does not exist, state forbids the action, or business preconditions are unmet.
- Infrastructure errors: timeouts, lost connections, rate limits, or unavailable downstream services.

Return to the model only controlled error messages sufficient for an appropriate response. Never include stack traces, internal queries, or system secrets in tool output. The application should keep separate technical logs with sensitive data masked. Retries are appropriate only when the operation is known to be safely repeatable; for write operations, use idempotency keys or duplicate-execution guards.

**Target outcome:** errors are classified, internal details are never leaked, and a business operation is never executed multiple times unintentionally.

### 8. Test and Move to Production

Test tools across multiple layers. Unit tests verify Java logic, validation, and business rules. Integration tests verify callbacks are registered, schemas are generated properly, and downstream services are called correctly. Conversation tests verify the model selects appropriate tools, handles results, and stops at the right time. When deterministic results are needed, use mock models or stubbed responses instead of relying solely on random generations from a live model.

At a minimum, test the following scenarios:

- The model picks the right tool and produces valid arguments.
- The model does not call any tool even though tools are provided.
- Arguments are missing, mistyped, out of bounds, or reference non-existent resources.
- An unauthorized user tries to invoke a tool or access another tenant's data.
- A tool times out, a downstream service fails, or a lookup returns empty results.
- Multiple tool calls occur in one turn; one tool fails while another completes.
- The model repeats calls, exceeds loop limits, or requests an action requiring confirmation.

In production, monitor call counts per tool name, success rates, error categories, latency, model turns, tokens, and cost. Use trace or correlation IDs to link user requests with tool calls and downstream service invocations. Log enough detail for investigation while masking personal data and secrets. Configure timeouts, rate limits, concurrency limits, and alerts for business-impacting failures.

Before releasing, test with the actual model and configuration, audit permissions on each tool, evaluate returned payloads, and prepare a kill switch or scope-reduction mechanism in case of incidents. When upgrading Spring AI or switching model providers, re-run contract and orchestration tests because tool-calling capabilities and schema interpretation can differ.

**Target outcome:** you have test evidence for both success and failure paths, and you can observe, bound, and investigate tool activity in production.

## Choosing Tool Calling or Another Capability?

Tool calling is one piece of an AI application design. Not every request requires calling a tool.

| Need | Typically suitable approach |
|---|---|
| Answer using general knowledge learned by the model | Standard chat request; verify carefully when accuracy or fresh data is required. |
| Find content inside internal documents or knowledge bases | RAG to retrieve relevant passages and supply them as context to the model. |
| Read live data or request an action in the system | Tool calling so the application executes a controlled business function. |
| Force the final response to follow a JSON or DTO structure | Structured output; the primary goal is output formatting, not executing business logic. |
| Standardize how an AI application discovers and calls tools from external systems | MCP can provide a tool-exchange protocol; the application still decides which tools are permitted. |
| Orchestrate multiple steps, multiple tools, and state-driven decisions | Build an agent or workflow; tool calling is one capability used within that process. |

Approaches can be combined. For example, a tool can query a document search service, and the model summarizes the results. What must be defined clearly is which part handles retrieval, which part executes business logic, and where access controls are enforced.

## Step-by-Step Practice Exercises

You can use a mock order-management application to practice in sequence:

1. Create a read-only `getOrderStatus` tool and verify a request calls the right tool.
2. Add parameter descriptions, a result DTO, and validation for invalid order IDs.
3. Pass user identity through `ToolContext`; prove a user cannot view another user's order.
4. Add a second tool to read shipping details and handle a turn with multiple tool calls.
5. Limit call counts, simulate a timeout, and verify the error message returned to the model.
6. Add a status-update tool in a test environment; require confirmation before execution and test duplicate-call prevention.
7. Add metrics, traces, and logs with sensitive data masked; re-test after changing the Spring AI version or model provider.

Complete each stage with concrete evidence: passing tests, logs of a verified flow, a validated schema, or an access-denied scenario handled properly. That moves you from a runnable example to a trustworthy integration.

## Checklist Before Taking Tools to Production

- [ ] Java, Spring Boot, Spring AI, and model provider versions are documented.
- [ ] Tools have unique names, clear purpose descriptions, and appropriate schemas.
- [ ] Arguments are re-validated inside the application.
- [ ] Tool sets are scoped per request and user permissions.
- [ ] Identity and tenant come from trusted context; permissions are checked per resource.
- [ ] Results contain only required data and expose no secrets or sensitive details.
- [ ] Error handling, timeouts, loop limits, rate limits, and deduplication controls are in place where needed.
- [ ] Tests cover success, failure, no-tool-call, and unauthorized access cases.
- [ ] Logs, metrics, or traces are sufficient for monitoring and investigation while protecting data.
- [ ] A mechanism exists to revoke or disable a tool if an incident is detected.

Once you have mastered these foundations and completed this roadmap, you can dive deep into each topic: input schemas, `ToolCallback` variants, `ToolContext`, automatic or manual orchestration, execution limits, error handling, security, and testing. Keep one principle constant throughout: the model proposes the call; the application decides and takes responsibility for execution.

# Setting Deadlines for Tools and the Entire Request

A tool may call a database, HTTP API, search system, or internal service. If a dependency responds slowly, a single tool call can hold resources longer than expected. A conversation can also call the model multiple times: the model proposes tools, the application executes them, sends the results back to the model, and continues the loop. Therefore, a timeout for a single tool and a deadline for the entire request are two distinct limits.

A tool timeout limits how long a specific operation is allowed to wait. A request-wide deadline limits the total time from when the application receives the request until it completes the answer, including model calls, tool executions, retries, and waiting between steps. For the system to respond on time, the application must combine both, propagate the remaining time to each step, and handle cancelling work when the deadline expires.

## After this lesson, you will be able to

- Distinguish between connect timeout, response timeout, tool timeout, single model call timeout, and request-wide deadline.
- Set timeouts on the HTTP client or service that a tool uses.
- Propagate a per-request deadline via `ToolContext`.
- Compute the effective timeout as the smaller of the tool's own limit and the remaining time for the request.
- Check the deadline before each model round and before executing each tool.
- Understand the limitations of cancellation, retries, and timeouts at the HTTP layer.
- Test tool timeouts, request-wide deadlines, and behavior under concurrent requests.

## Distinguishing the types of deadlines

Timeout terms are often used interchangeably, yet they bound different stages.

| Limit type | What does it bound? | Example |
|---|---|---|
| Connection timeout | Time to establish a connection to the server | HTTP connection must complete within 1 second |
| Connection-pool acquire timeout | Time spent waiting to borrow a connection from the pool | Do not wait more than 500 ms for a connection |
| Response/read timeout | Time waiting for a response or data according to client policy | Partner API must begin/continue responding within the limit |
| Tool timeout | Maximum time for a single callback execution | Order lookup tool at most 3 seconds |
| Model request timeout | Maximum time for a single HTTP request to the model provider | One chat model call at most 8 seconds |
| Request deadline | Total time for the entire user request | From receiving the request to returning the answer at most 20 seconds |

Connection timeout does not bound how long reading the response takes. Response timeout is not necessarily the overall deadline of the entire business flow either. Depending on the HTTP client, response timeout may bound time waiting for the initial response or idle gaps between data reads.

A tool that calls multiple dependencies sequentially can accumulate multiple small timeouts. If each service has a 3-second timeout and the tool calls three services in sequence, total time can approach 9 seconds. Therefore, besides timeouts for each dependency, there must be a limit for the entire callback.

## Where does a tool's timeout live?

Spring AI invokes tool logic through `ToolCallback`. With `@Tool` methods, the callback invokes the annotated method. With `FunctionToolCallback`, the callback invokes the registered function or method reference.

The `@Tool` annotation does not automatically enforce a universal timeout across all operations inside the method. Execution time limits must be placed where I/O happens or in a wrapper orchestrating the callback:

- The HTTP client sets connect, pool-acquire, and response/request timeouts.
- The database driver or transaction layer sets query/statement timeouts.
- The business service checks the deadline before starting work and before subsequent steps.
- A wrapper can bound an older blocking task using an executor, provided you understand how cancellation of that task behaves.

For example, a tool that looks up shipping information calls an HTTP API. If using JDK `HttpClient`, you can configure the connect timeout on the client and the request timeout on each request:

~~~java
@Bean
HttpClient shippingHttpClient() {
    return HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(1))
            .build();
}
~~~

When sending a request:

~~~java
HttpRequest request = HttpRequest.newBuilder(shippingUri)
        .timeout(Duration.ofSeconds(3))
        .GET()
        .build();

HttpResponse<String> response = shippingHttpClient.send(
        request,
        HttpResponse.BodyHandlers.ofString()
);
~~~

In this example, the connect timeout bounds establishing the connection; `HttpRequest.timeout` bounds the duration of the HTTP request. This is a transport-layer timeout. If the tool also performs data processing after receiving the response, account for that processing within the callback timeout or the overall request deadline.

If using Reactor Netty, you can configure timeouts at the HTTP client layer, for example:

~~~java
HttpClient httpClient = HttpClient.create()
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 1_000)
        .responseTimeout(Duration.ofSeconds(3));
~~~

Connection pool, connect, TLS, and response timeouts each serve a specific purpose. Choose them based on the service type and client in use. Do not use a single response timeout value to replace all other limits.

## Setting a timeout for a single model call

Each model response in a tool-calling loop is a separate request to the provider. In Spring AI, timeouts and retries are typically configured per model provider because each integration has its own HTTP client and properties.

Example with the OpenAI chat model:

~~~yaml
spring:
  ai:
    openai:
      timeout: 8s
      max-retries: 1
~~~

Property names and configuration capabilities can vary across providers or starter versions. Check the configuration reference for the model provider you are using. Do not assume `spring.ai.openai.timeout` applies to Anthropic, Azure OpenAI, or every `ChatModel`.

This timeout bounds a single model provider request. If the tool-calling loop calls the model three times, each call could consume nearly its full individual timeout. Thus, an 8-second timeout for one model call does not mean the entire conversation will finish within 8 seconds.

Retries in the model client also consume time. If one attempt has an 8-second timeout and the client is allowed to retry, total wait time can be substantially longer. Include retry counts and backoff in the overall request deadline.

## Request-wide deadline

A request-wide deadline is an absolute point in time that every step of the request must respect. It should be created at the request entry boundary, before calling the model or any business service.

A request may include:

1. Authentication and context preparation.
2. First model call.
3. One or more tool executions.
4. Subsequent model calls to interpret results.
5. Bounded retries and backoff.
6. Transforming the result and returning the response.

If you only set timeouts per step without sharing a deadline, each step can exhaust its full individual timeout and push the total time far past the SLA.

Example of a 20-second total budget:

| Stage | Individual limit | Illustrative elapsed time |
|---|---|---:|
| First model call | Max 8 seconds | 4 seconds |
| Lookup tool | Max 4 seconds | 2 seconds |
| Model call after tool | Max 8 seconds | 5 seconds |
| Buffer for processing and response | Remainder | 9 seconds remaining before final step |

These numbers are only illustrative. In practice, do not grant a full 8 seconds to a step if the request has only 3 seconds left. Each step must use the remaining time as its upper bound.

## Representing a deadline in Java

Within a single process, use `System.nanoTime()` to measure elapsed time. It is a monotonic clock suitable for computing deadlines and is unaffected if the system wall clock is adjusted.

You can create a small object to hold the deadline:

~~~java
public record RequestBudget(long deadlineNanos) {

    public static RequestBudget start(Duration totalBudget) {
        if (totalBudget.isZero() || totalBudget.isNegative()) {
            throw new IllegalArgumentException("totalBudget must be greater than 0");
        }

        return new RequestBudget(
                System.nanoTime() + totalBudget.toNanos()
        );
    }

    public Duration remaining() {
        long nanos = deadlineNanos - System.nanoTime();

        if (nanos <= 0) {
            throw new RequestDeadlineExceededException();
        }

        return Duration.ofNanos(nanos);
    }

    public Duration timeoutFor(Duration operationLimit) {
        Duration left = remaining();

        return left.compareTo(operationLimit) < 0
                ? left
                : operationLimit;
    }

    public void requireRemaining() {
        remaining();
    }
}
~~~

`RequestDeadlineExceededException` is an application exception used to signal that the request has exhausted its time budget. You can add constructors and error codes matching your project's conventions.

The `timeoutFor` method always returns the smaller of the operation's limit and the request's remaining time. For example, if a tool is allowed up to 4 seconds but the request only has 900 ms left, the tool is granted only 900 ms.

Do not pass raw `deadlineNanos` values directly to another process. `System.nanoTime()` is meaningful only within the current JVM/process. When calling another service, pass the remaining time as a duration or deadline according to an agreed protocol, such as an internal timeout header or gRPC metadata.

## Passing the deadline into ToolContext

When handling a request, the application creates a new `RequestBudget` and passes it into context. You can share the same object across both the advisor context and tool context:

~~~java
RequestBudget budget = RequestBudget.start(Duration.ofSeconds(20));

String answer = chatClient.prompt()
        .user(question)
        .tools(orderTools)
        .toolContext(Map.of(
                "requestBudget", budget,
                "requestId", requestId
        ))
        .advisors(advisors -> advisors.param("requestBudget", budget))
        .call()
        .content();
~~~

In this example:

- `toolContext(...)` passes the budget to the callback when the tool executes.
- `advisors(...)` places the budget in the advisor chain context so a custom advisor can check it before each model call.
- Each request creates its own `RequestBudget` rather than sharing a mutable deadline variable across all users.

This context is internal application data. Do not put deadlines, user IDs, or tenant IDs into the JSON Schema for the model to generate. The model does not need to know the internal deadline; callbacks and advisors read it from context.

## Enforcing the deadline inside a tool

A `@Tool` method receives `ToolContext`, retrieves the budget, and calculates the effective timeout before calling the service:

~~~java
@Component
public class ShippingTools {

    private final ShippingService shippingService;

    public ShippingTools(ShippingService shippingService) {
        this.shippingService = shippingService;
    }

    @Tool(description = "Look up shipping status by order ID")
    public ShippingStatus getShippingStatus(
            @ToolParam(description = "Order ID") String orderId,
            ToolContext toolContext) {

        RequestBudget budget = (RequestBudget) toolContext
                .getContext()
                .get("requestBudget");

        Duration timeout = budget.timeoutFor(Duration.ofSeconds(4));

        return shippingService.getStatus(orderId, timeout);
    }
}
~~~

The service must apply the passed timeout when calling its dependency:

~~~java
public ShippingStatus getStatus(String orderId, Duration timeout) {
    HttpRequest request = HttpRequest.newBuilder(
                    URI.create(baseUrl + "/orders/" + orderId + "/shipping"))
            .timeout(timeout)
            .GET()
            .build();

    try {
        HttpResponse<String> response = httpClient.send(
                request,
                HttpResponse.BodyHandlers.ofString()
        );

        return parseStatus(response.body());
    }
    catch (HttpTimeoutException ex) {
        throw new ToolExecutionTimeoutException("Shipping service timed out", ex);
    }
    catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        throw new ToolExecutionInterruptedException(ex);
    }
    catch (IOException ex) {
        throw new ShippingServiceException(ex);
    }
}
~~~

This is a simplified example; the application still needs to check HTTP status codes, validate responses, and map errors according to the service contract. The key point is that the effective timeout is passed to the HTTP request, instead of only checking elapsed time upfront and letting I/O wait indefinitely.

For tools that call multiple dependencies sequentially, recompute `budget.timeoutFor(...)` before each dependency. Do not reuse the timeout computed at the start of the method because remaining time decreases while the tool is running.

## Checking the deadline before each model round

In Spring AI 2.x, `ToolCallingAdvisor` manages the model call and tool execution loop. The advisor provides the `doBeforeCall` hook before each model call and `doBeforeStream` for streaming flows. You can use a custom subclass to check the request budget before starting a new iteration. The advisor builder does not replace an end-to-end deadline; the overall budget is still managed by the application and coordinated with each client's timeout.

Example hook for the blocking path:

~~~java
@Override
protected ChatClientRequest doBeforeCall(
        ChatClientRequest request,
        CallAdvisorChain chain) {

    RequestBudget budget = (RequestBudget) request.context()
            .get("requestBudget");

    if (budget != null) {
        budget.requireRemaining();
    }

    return request;
}
~~~

For streaming, implement the corresponding hook:

~~~java
@Override
protected ChatClientRequest doBeforeStream(
        ChatClientRequest request,
        StreamAdvisorChain chain) {

    RequestBudget budget = (RequestBudget) request.context()
            .get("requestBudget");

    if (budget != null) {
        budget.requireRemaining();
    }

    return request;
}
~~~

These are hooks of a custom `ToolCallingAdvisor`; subclass initialization and advisor registration must follow the application's advisor configuration. `DefaultChatClient` should have only one `ToolAdvisor` responsible for the tool lifecycle. If you use a custom subclass, it replaces the default advisor in the chain.

Checking in `doBeforeCall` prevents starting a new model iteration after the deadline has expired. It does not automatically cancel an already-running model request or tool. Therefore, you must still configure timeouts on both the model's HTTP client and the tool's client.

## Combining per-tool limits with the overall deadline

A request can invoke multiple tools in the same round or across multiple rounds. Each callback needs its own limit, but all callbacks must share the request's budget.

For example:

| Tool | Individual limit | Remaining request time at start | Effective timeout |
|---|---:|---:|---:|
| Look up customer | 3 seconds | 12 seconds | 3 seconds |
| Look up shipping | 4 seconds | 6 seconds | 4 seconds |
| Calculate refund fee | 5 seconds | 1 second | 1 second |

The third tool only has 1 second left because earlier steps consumed the budget. If the deadline expires before a tool begins, the callback must stop immediately rather than issuing a new request with a full timeout.

If a response contains multiple tool calls, the overall deadline still covers the entire group of calls. Under sequential execution, the durations of individual calls add up; under parallel execution, the request completes only when all required calls have finished or been cancelled. Measure the behavior of your actual configuration and never assume total duration equals one tool's timeout.

## Timeouts, cancellation, and work that keeps running

Timeout and cancellation are related but not synonymous:

- **Timeout** determines that wait time has exceeded the limit and the application stops waiting for the result per policy.
- **Cancellation** sends a signal requesting that running work stop.
- **Thread interruption** is a Java signal; the task must cooperate by checking it or the I/O library must react to it.

A timeout at the controller or gateway layer can return an error to the user while the background thread is still calling the model or tool. Similarly, completing a `CompletableFuture` with `orTimeout(...)` does not guarantee the underlying I/O task has stopped. `CompletableFuture.cancel(...)` also does not use interrupts to control underlying work.

If you need to wrap a blocking task with `Future`, `cancel(true)` only requests an interrupt; the invoked code and libraries must support cancellation. Do not spawn an unbounded new thread per tool call. Use an executor with bounded threads and queue size, track tasks that timed out without stopping, and prefer native timeouts on HTTP/database clients.

With reactive clients, cancellation when disposing a subscription can abort client-side I/O if the transport supports it. However, the remote server may continue processing after the client closes the connection. Do not treat the client stopping its wait as proof that the server did not execute the business action.

## Timeouts when tools perform write operations

If a tool creates an order, issues a refund, sends an email, or mutates data, a timeout can occur after the server committed the change but before the client receives the response. The application cannot be certain whether the operation succeeded.

In that case:

- Use an idempotency key or unique request ID to avoid duplicate execution on retry.
- Before resending, check operation status by request ID if the service supports it.
- Distinguish a timeout before sending the request from a timeout after sending the request.
- Record an `UNKNOWN` or `PENDING_RECONCILIATION` state if the outcome cannot yet be determined.
- Require confirmation or reconciliation before repeating an irreversible action.

A timeout is not a rollback. If you need atomicity across multiple services, use a workflow, saga, or appropriate compensation mechanism instead of expecting timeouts to undo committed effects.

## Retries must share the budget

Retries can recover from transient network failures, yet every attempt and backoff interval consumes the deadline. A retry policy unaware of remaining time can keep retrying after the user's wait time has already expired.

Rules to apply:

1. Retry only likely transient errors, such as certain connection errors or 5xx responses.
2. Do not retry validation errors, authorization errors, or invalid requests.
3. Retry write operations only when idempotency or prior status verification is in place.
4. Before each attempt, recompute remaining time.
5. Retry only if enough time remains for backoff and a meaningful attempt.
6. Cap retry counts and use exponential backoff with jitter.
7. Account for both model provider retries and application retries within the same budget.

Avoid configuring multiple independent retry layers without computing total attempts. For example, three HTTP client retries nested inside two service retries can generate far more requests than expected.

## Total deadline in ChatClient and streaming

`ToolCallingAdvisor` loops automatically until the model returns a response without tool calls. A single model call's timeout does not bound the entire loop. One request can call the model many times, so a shared deadline checked at each iteration is required.

With `ChatClient.call()`, the application usually runs on a blocking path. An HTTP server or proxy timeout may stop waiting on the client side, but does not automatically guarantee internal blocking operations have stopped. Combine advisor deadlines, provider timeouts, and per-tool timeouts.

With `ChatClient.stream()`, distinguish:

- **Idle timeout:** no new chunk arrives within a time window.
- **Absolute deadline:** total elapsed time since the request started, even when the stream continuously emits chunks.

A timeout operator on `Flux` can be used to detect silent gaps between signals; it does not replace an absolute deadline if the stream keeps emitting data continuously. Use a request-layer deadline timer/cancellation to terminate the entire stream when the budget runs out.

If the application controls the loop manually with `ChatModel` and `ToolCallingManager`, you can check the deadline before each model call and each callback execution. This approach gives clear control, though the application must manage conversation history, errors, observability, and cancellation itself.

## Handling timeout errors

Classify timeouts by where they occur so errors and observability are accurate:

| Error type | Example | How to handle |
|---|---|---|
| Connect timeout | Could not connect to host | Can retry with bounds if transient |
| Tool response timeout | Partner API responds slowly | Stop the tool, log dependency and duration |
| Tool exceeded request deadline | Little time left on request | Do not start or continue a new dependency call |
| Model request timeout | Provider did not respond in time | Apply provider retry within remaining budget |
| Request deadline exceeded | Total time exhausted | Stop loop and return timeout error at API layer |
| Cancellation | User closed connection or cancelled request | Propagate cancel signal to supporting tasks |

Never return stack traces, internal URLs, tokens, or configuration details to the model or user. You can return stable error codes like `TOOL_TIMEOUT` or `REQUEST_DEADLINE_EXCEEDED` with a safe message. If you want the model to explain a tool error, provide only sanitized messages and avoid prompting the model into infinite retries.

## Observing execution timing

To identify which step makes a request slow, record timing per stage:

- Total request duration and remaining deadline.
- Duration of each model call.
- Duration of each tool callback by tool name.
- Connect, connection-pool wait, and dependency response times.
- Retry count, backoff duration, and retry reason.
- Number of tool-calling rounds and tool calls per round.
- Count of timed-out tasks that are still running if observable.

Use a request ID or trace ID to correlate spans. Do not log full tool arguments, customer data, or sensitive context merely for timing diagnostics. Metrics such as `tool.execution.duration`, `tool.timeout.count`, and `request.deadline.remaining` help compare across tools and providers without storing payloads.

## Testing timeouts and deadlines

You do not need to call a real model to test deadline calculation logic. Test the budget object, tool service, advisor hooks, and full request independently.

Important test cases:

- Tool completes before its individual timeout.
- Tool is slower than its individual timeout and hits the client timeout.
- Request has less remaining time than the tool's individual limit.
- Deadline has already expired before the tool starts.
- Multiple tools or multiple model rounds consume a single shared deadline without resetting the budget.
- Retries occur only when enough time remains.
- User cancels the request and cancellation propagates to supporting operations.
- Two concurrent requests have separate budgets and do not affect each other.
- A write operation that times out after the server may have committed is handled with idempotency/reconciliation.

Example test for effective timeout calculation:

~~~java
@Test
void toolTimeoutMustNotExceedRemainingRequestBudget() {
    RequestBudget budget = RequestBudget.start(Duration.ofMillis(500));

    Duration effective = budget.timeoutFor(Duration.ofSeconds(3));

    assertThat(effective).isLessThanOrEqualTo(Duration.ofMillis(500));
}
~~~

For I/O timeout tests, use a mock server that can delay responses or drop connections deterministically. Verify the exact exception type, that completion stays within allowed bounds, and that no retries exceed the budget.

For tool-loop integration tests, use a mock model returning one or more tool calls. Verify that the advisor does not start a new iteration after the deadline, that tools do not start when the budget is exhausted, and that the final result reflects the timeout properly.

## Common pitfalls

- **Setting timeouts only on the tool's HTTP client:** a multi-round tool loop can still run longer than the user expects. Use an overall deadline.
- **Treating each step's timeout as the overall deadline:** each step can consume its full individual timeout, making total duration grow with the number of steps.
- **Resetting the deadline after each tool:** the budget will stretch indefinitely across iterations. Create the budget once at the request boundary.
- **Timing out only at the controller or gateway:** the caller receives an error while internal work may keep running. Combine cancellation with transport timeouts.
- **Relying on `CompletableFuture.orTimeout()` to stop I/O:** it bounds waiting on the future, not the underlying task.
- **Using `Future.cancel(true)` as a rollback:** interruption is a cooperative request, not an undo of committed effects.
- **Retrying every timeout:** a write operation may already have succeeded on the server. Use idempotency and status checks.
- **Passing `System.nanoTime()` to another service:** this value is only meaningful inside the current process. Pass remaining duration or protocol-level deadlines.
- **Using streaming idle timeout as an overall deadline:** a stream that emits chunks continuously can run longer than desired. Set a separate absolute deadline.
- **Using a mutable singleton deadline:** concurrent requests can overwrite each other's deadlines. Create a dedicated budget per request.

## Pre-release checklist

- [ ] Appropriate connect and response/request timeouts are configured for each dependency.
- [ ] Each tool type has its own timeout.
- [ ] Model provider has timeout and retry configured per its integration.
- [ ] Overall deadline is created at the start of the request and never reset between iterations.
- [ ] Remaining time is passed to tools via context.
- [ ] Custom advisor or orchestrator checks the deadline before each model iteration.
- [ ] Each tool computes its effective timeout from its own limit and the remaining time.
- [ ] Retries are bounded and share the same deadline.
- [ ] Write operations have idempotency or a reconciliation mechanism.
- [ ] Cancellation and blocking tasks are tested in a realistic environment.
- [ ] Metrics exist for tool, model, retry, and total request durations.
- [ ] Tests cover timeouts, deadlines, retries, cancellation, and concurrent requests.

## Design takeaways

A tool timeout limits a single callback execution or dependency call. A model timeout limits a single request to the provider. A request-wide deadline spans all model calls, tools, retries, and remaining processing. Every step must use the remaining time of that same deadline rather than starting a fresh clock.

Set timeouts at the HTTP/database layer performing I/O, pass a per-request budget through advisor context and `ToolContext`, check before each iteration and each tool, and combine with proper cancellation. Timeouts only stop waiting at the limit; they do not roll back committed operations. For write operations, always enforce idempotency or reconcile status before retrying.

## References

- [Spring AI — Tool Calling Loop](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI — ToolCallingAdvisor and hook methods](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI — OpenAI Chat Configuration](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html)
- [Reactor Netty — HTTP Client Timeout Configuration](https://projectreactor.io/docs/netty/release/reference/http-client.html)
- [Java SE — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java SE — Future.cancel](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Future.html)
- [Java SE — CompletableFuture](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CompletableFuture.html)

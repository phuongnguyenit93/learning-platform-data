# Streaming Hangs, Loses Context, or Blocks the Reactive Thread

In a system using Spring AI Tool Calling, the UI may stop receiving tokens even while the application is still working; a tool may see an empty `tenantId` after switching threads; or WebFlux may throw an error when a callback invokes `block()` on a non-blocking thread. These three symptoms look like "the stream hung," yet their fixes are completely different. This lesson walks through tracing from HTTP/SSE across Reactor, `ChatClient`, `ToolCallingAdvisor`, and `ToolCallback` to external services and conversation memory.

Assuming Spring AI **2.1.x**: `ChatClient.stream()` uses the model's streaming/reactive path, yet tool calling still involves **imperative** execution that can block. `ToolCallingAdvisor` manages the model → callback → model rounds, while preserving state across conversation turns belongs to session memory or the application orchestration layer. Do not treat "it returns a `Flux`" as proof that everything inside is non-blocking.

## 1. Pinpoint Which Exact Pipeline Stopped

A streaming request typically traverses these layers:

~~~mermaid
flowchart TD
    UI[Browser / SSE client] --> HTTP[WebFlux endpoint]
    HTTP --> RX[Reactor Flux]
    RX --> CLIENT[ChatClient + advisor chain]
    CLIENT --> MODEL[ChatModel streaming]
    MODEL --> LOOP{Complete tool call?}
    LOOP -->|No| TOKENS[Text chunks to subscriber]
    LOOP -->|Yes| MGR[ToolCallingManager]
    MGR --> TOOL[Synchronous ToolCallback]
    TOOL --> SERVICE[DB / HTTP / business logic]
    SERVICE --> MGR
    MGR --> CLIENT
    TOKENS --> UI
~~~

To investigate, collect `requestId`, `sessionId` (after verifying ownership), model name, `toolName`, start/end timestamps of each model round, callbacks, HTTP connections, and subscription state. Never log raw tool arguments, tool results, access tokens, or sensitive content.

| Observed Symptom | First Hypothesis | Distinguishing Clue |
| --- | --- | --- |
| Zero tokens received yet | Stream unsubscribed, slow provider, callback running, or proxy buffering | Is there a subscribe log? `tool.started`? Any bytes on the wire? |
| Received a few tokens then stalled | Model switched to a tool call, blocking tool, upstream drop, or downstream stopped reading | Is `tool.started` present without `tool.finished`? |
| Reply loses prior turn information | Missing session ID, memory advisor in wrong round, or incomplete tool history | What is in the next round's prompt and active history? |
| `block()` fails on `reactor-http-nio-*` | Blocking on the event loop | Stack trace and thread name at failure |
| No error, yet browser keeps loading forever | `Flux` never completes, side subscription undisposed, or SSE/proxy buffer | Is `doFinally` logged? Which events reached the client? |
| Two requests mix wrong history | Shared mutable session ID/cache, or two turns on one session ran concurrently | Do sessions overlap with interleaved messages? |

The very first step is **identifying the last layer that made progress**. Do not raise timeouts or swap models before knowing whether the callback, network, or SSE is holding the stream.

## 2. Understand Legitimate Pauses Inside a Tool-Calling Loop

`ChatClient.prompt().stream().content()` returns a `Flux<String>` containing **text content**. While the model generates a tool call, it may emit zero text; `ToolCallingAdvisor` collects the complete tool call, runs the callback, feeds the result back to the model, and waits for the model to resume. While the callback executes, `content()` will not emit any new tokens.

Timeline example:

~~~text
00.000s  Client subscribes
00.240s  Model round 1 starts
00.900s  Model returns tool call: lookup_delivery
00.910s  Callback starts
05.800s  Shipping service returns result
05.820s  Callback finishes
05.900s  Model round 2 starts with tool result
06.150s  First assistant.delta
06.700s  Assistant.completed
~~~

If you monitor only `assistant.delta`, the UI sees a nearly six-second pause even though the loop is working normally. Emit tool status events on a separate observation channel when the UI should show "looking up data"; never fabricate fake tokens to mask a slow callback.

### Tool-Call Argument Deltas vs. Complete Calls

Spring AI 2.1 exposes `ToolCallPart` for models/providers that stream arguments. Parts marked partial by `StreamingParts.isPartial(part)` are merely argument fragments being generated:

~~~java
Flux<ChatResponse> chunks = chatClient.prompt()
    .user(question)
    .tools(orderTools)
    .stream()
    .chatResponse();

return chunks.doOnNext(response ->
    response.getResults().forEach(generation -> {
        for (MessagePart part : generation.getOutput().getParts()) {
            if (part instanceof ToolCallPart toolPart
                    && StreamingParts.isPartial(part)) {
                var call = toolPart.toolCall();
                progress.showPreparingTool(call.id(), call.name());
            }
        }
    }));
~~~

This snippet illustrates chunk observation (import the Spring AI message/part classes). **A partial part is not a tool-execution request**: `AssistantMessage.hasToolCalls()` and `getToolCalls()` ignore them. JSON in an individual delta is usually incomplete; never parse or invoke callbacks from single fragments. The model later emits a complete tool call for the advisor to execute. Some providers do not stream arguments, so the UI may receive no preparing events.

Complete tool calls are handled and filtered from the outer stream by `ToolCallingAdvisor`; to observe tool requests per model round, observe **inside** the advisor loop.

## 3. Distinguish an Unsubscribed `Flux` From a Waiting `Flux`

A Reactor `Flux` is a pipeline description; it does nothing until subscribed. A controller that merely constructs a `Flux` without a subscriber never calls the model. In WebFlux, the framework subscribes automatically when the endpoint returns a reactive body. Inside services, never create a `Flux` and discard its return value, or attach `map` without returning the chained publisher.

Example lifecycle logging at the request boundary:

~~~java
Flux<String> tokens = chatClient.prompt()
    .user(question)
    .tools(orderTools)
    .stream()
    .content();

return tokens
    .doOnSubscribe(subscription -> log.info(
        "stream subscribed requestId={}", requestId))
    .doOnNext(token -> meterRegistry.counter("chat.stream.chunks").increment())
    .doOnError(ex -> log.warn(
        "stream failed requestId={} errorType={}",
        requestId, ex.getClass().getSimpleName()))
    .doOnCancel(() -> log.info(
        "stream cancelled requestId={}", requestId))
    .doFinally(signal -> log.info(
        "stream finalized requestId={} signal={}", requestId, signal));
~~~

Interpretation:

- Missing `doOnSubscribe`: the controller/client never subscribed, the route was not hit, or subscription was blocked earlier.
- Subscribed, no `doOnNext`: inspect provider, advisor/tool loop, and callback; do not immediately assume a hang.
- `doOnCancel` logged: browser or an intermediate layer cancelled, or a timeout operator triggered cancellation.
- `doFinally(CANCEL)` logged yet the tool's HTTP call keeps running: blocking callbacks do not necessarily abort immediately.
- `doOnComplete`/`doFinally(ON_COMPLETE)` on server yet browser still spinning: check buffering, SSE parsing, and browser lifecycle.

Never call `subscribe()` inside a service/controller to "kick off the stream" while also returning the same `Flux` to WebFlux. Two subscriptions can trigger two model requests and duplicate tool side effects. Each user request must have one clearly managed subscription path.

## 4. Streaming From WebFlux to SSE

Spring WebFlux supports `Flux<ServerSentEvent<T>>`; each event flushes as emitted. Standard browser `EventSource` requires GET URLs. If you submit prompts via POST and consume `text/event-stream`, use `fetch()` with an SSE stream reader, or split into a POST creating the request and a GET subscribing by request ID.

Example POST endpoint read via `fetch()` on the client:

~~~java
import java.security.Principal;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

record StreamRequest(String conversationId, String question) {}

@RestController
class AssistantStreamController {

    private static final Logger log =
        LoggerFactory.getLogger(AssistantStreamController.class);

    private final ChatClient chatClient;
    private final ConversationAccess access;
    private final OrderTools orderTools;

    AssistantStreamController(
            ChatClient chatClient,
            ConversationAccess access,
            OrderTools orderTools) {
        this.chatClient = chatClient;
        this.access = access;
        this.orderTools = orderTools;
    }

    @PostMapping(
        value = "/api/chat/stream",
        produces = MediaType.TEXT_EVENT_STREAM_VALUE
    )
    Flux<ServerSentEvent<String>> stream(
            @RequestBody StreamRequest request,
            Principal principal) {

        return Mono.fromCallable(() ->
                access.requireOwned(principal, request.conversationId()))
            .subscribeOn(Schedulers.boundedElastic())
            .flatMapMany(sessionId -> chatClient.prompt()
                .user(request.question())
                .tools(orderTools)
                .advisors(SessionAdvisors.session(sessionId))
                .stream()
                .content()
                .map(token -> ServerSentEvent.builder(token)
                    .event("assistant.delta")
                    .build()))
            .doOnError(ex -> log.warn(
                "chat stream failed errorType={}",
                ex.getClass().getSimpleName()))
            .doFinally(signal -> log.info(
                "chat stream finished signal={}", signal));
    }
}
~~~

This example combines two concerns: `access.requireOwned(...)` is a **potentially blocking** repository check, so it is wrapped in `Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())`; meanwhile, `ChatClient.stream()` emits deltas chunk by chunk. `SessionAdvisors.session(sessionId)` assumes `ChatClient` is configured with `SessionAdvisors`. In production, protect the endpoint with authentication and authorization, validate/bound inputs, emit structured error events, and avoid sharing a single stateful mutable tool instance across users.

**Limitation of this example:** offloading the authorization check to `boundedElastic` **does not mean** tool callbacks inside the chat loop automatically run on `boundedElastic`. Blocking callbacks need their own scheduler, timeout, and isolation strategy aligned with the actual execution path. Never downgrade `.stream()` to `.call()` just to silence event-loop errors when the UI needs streamed tokens.

### Test With an Unbuffered Client and Proxy Check

Test the endpoint in a test environment using an unbuffered client:

~~~bash
curl -N -i \
  -H "Accept: text/event-stream" \
  -H "Content-Type: application/json" \
  -d '{"conversationId":"conv-test","question":"Look up order ORD-100"}' \
  http://localhost:8080/api/chat/stream
~~~

- If `curl` receives events incrementally while the browser does not, inspect the frontend parser, `fetch` reader, buffering, or timeouts in a reverse proxy.
- If neither `curl` nor the browser receives events, inspect subscription, model, and tools.
- If the server sends events yet the proxy buffers them until the end, configure the proxy for SSE: disable buffering on that route, preserve `text/event-stream`, keep connections open past short idle timeouts; some proxies need explicit directives such as `proxy_buffering off`.
- Never pass sensitive data in GET query strings; if using `EventSource`, create the request via POST and subscribe with an authorization-checked request ID.

## 5. Blocking the Reactive Thread: Where Are Blocking APIs Called?

Reactor handles HTTP on a small pool of event-loop threads, e.g., `reactor-http-nio-3`. A synchronous callback invoking JDBC, `RestClient`, `Thread.sleep(...)`, or `block()` can hijack this thread if orchestration runs it on the event loop. Consequently, not only is that chat slow, other concurrent requests stall as well.

| Situation | Symptom | Action |
| --- | --- | --- |
| `Mono.block()` on a non-blocking thread | `IllegalStateException: block()/blockFirst()/blockLast() are blocking...` | Remove `block()` from reactive path; compose with `flatMap` |
| Sync JDBC or HTTP inside `map`/`doOnNext` | Thread dumps show `reactor-http-nio-*` pinned | Move blocking call to `boundedElastic` or an async service |
| `Thread.sleep(...)` in callback/adapter | Zero tokens, sluggish event loop | Use proper schedulers/timers; never sleep on event loop |
| `Flux.collectList()` before SSE | UI gets all tokens at the very end | Return `Flux` to stream event by event |
| `blockLast()` in controller | Controller thread blocks waiting for stream end | Return the reactive publisher directly |
| Coarse `synchronized` blocks | Multiple requests pile up on one monitor | Narrow lock scope; serialize per session or operation |

Reactor recommends wrapping the **blocking source** in `Mono.fromCallable` with `subscribeOn(Schedulers.boundedElastic())` right at the source:

~~~java
Mono<Order> loadOrder(String tenantId, String orderId) {
    return Mono.fromCallable(
            () -> jdbcOrderRepository.findForTenant(tenantId, orderId))
        .subscribeOn(Schedulers.boundedElastic());
}

Mono<String> summary(String tenantId, String orderId) {
    return loadOrder(tenantId, orderId)
        .map(order -> "Status: " + order.status());
}
~~~

`boundedElastic` uses a bounded thread pool for blocking work; it does not grant infinite capacity. If the database slows down or jobs exceed queue bounds, latency still climbs. Configure pool/database/HTTP timeouts and downstream concurrency limits.

**Do not misunderstand these operators:**

- `subscribeOn` sets the scheduler for upstream subscription, yet an async provider can still emit signals on another thread.
- `publishOn` switches execution for operators **after** it. Putting `publishOn(boundedElastic())` **after** `chatClient.stream().content()` does not mean upstream `ToolCallingManager`/callbacks ran on `boundedElastic`.
- `doOnNext` is for lightweight metrics/logging; never put blocking DB queries inside it.
- Returning `Mono<T>` from a synchronous `@Tool` method does not automatically make the callback non-blocking or guarantee the framework awaits it. Design per your exact `ToolCallback` contract and version.

If a workflow only needs a **one-shot** answer and deliberately uses blocking `ChatClient.call()`, offload the entire call to a scheduler:

~~~java
Mono<String> answer = Mono.fromCallable(() ->
        chatClient.prompt()
            .user(question)
            .tools(orderTools)
            .call()
            .content())
    .subscribeOn(Schedulers.boundedElastic());
~~~

This yields a `Mono` with the final answer; it is **not** a solution for preserving token streaming. For streaming tool calling, verify the scheduler of advisors/callbacks, apply bounded I/O timeouts, or orchestrate blocking segments on a dedicated scheduler deliberately.

## 6. Context Loss: At Least Three Distinct Kinds of "Context" Exist

In a reactive pipeline with tool calling, "context" can refer to very different objects:

| Context | Where Stored | Purpose | Follows Across Thread Hops? |
| --- | --- | --- | --- |
| Reactor `Context` | Per subscriber | Correlation ID, request-scoped metadata across reactive operators | Propagates with subscription when Reactor operators are used properly |
| `ChatClient` advisor context | Inside `ChatClientRequest` and advisor chain | Session ID, event filters, advisor-read data | Follows request/advisor; distinct from Reactor `Context` |
| `ToolContext` | Inside tool-calling options | Tenant/actor/request metadata passed to callbacks | Passed to callbacks by Spring AI; does not grant authority itself |
| `SecurityContextHolder`, MDC | ThreadLocal in many imperative setups | Auth, trace/log correlation | Can be lost across thread hops unless explicitly propagated |

Never assume a `requestId` placed in Reactor `Context` automatically appears in `ToolContext`; nor assume `SessionAdvisors.session(id)` establishes a security context for business services. Each boundary needs explicit mapping.

### Explicit Context Mapping Example

Suppose a `RequestScope` is built from an authenticated principal:

~~~java
record RequestScope(
    String requestId,
    String tenantId,
    String sessionId
) {}

Flux<String> startChat(ChatClient chatClient, String question) {
    return Flux.deferContextual(ctx -> {
        RequestScope scope = ctx.get(RequestScope.class);
        return chatClient.prompt()
            .user(question)
            .advisors(SessionAdvisors.session(scope.sessionId()))
            .toolContext(Map.of(
                "requestId", scope.requestId(),
                "tenantId", scope.tenantId()
            ))
            .stream()
            .content();
    });
}

// scope constructed by server-side auth/conversation management
Flux<String> tokens = startChat(chatClient, question)
    .contextWrite(context -> context.put(RequestScope.class, scope));
~~~

`Flux.deferContextual` reads the subscriber's metadata upon subscription without relying on ThreadLocal. `ToolContext` receives only vetted fields from `RequestScope`. This scope **must be built and authorized by the server**—never pull tenant/role from prompts or model-generated arguments.

For `SecurityContextHolder`/MDC in imperative code, if crossing schedulers, use proper Spring Security, Reactor, or Micrometer context propagation, or pass an explicit server-verified context. Never store the principal in a singleton `currentUser` field, as concurrent streams will overwrite one another.

## 7. Lost Conversation State From Missing Session Memory or Wrong Advisor Order

History inside one tool-calling turn and memory across multiple user turns have different scopes:

- `ToolCallingAdvisor` by default maintains model-round history **within a single turn**, carrying assistant tool calls + tool responses to the next round.
- Session Memory restores history across **multiple turns**, partitioned by session ID.
- `ToolExecutionResult.conversationHistory()` continues a manual loop; it does not persist history across new requests.

In Spring AI 2.1, `SessionAdvisors` combines `SessionMemoryAdvisor` (inside the tool loop, default order `HIGHEST_PRECEDENCE + 1000`) and `SessionTurnAdvisor` (outside the loop, `+200`). `ToolCallingAdvisor` sits at `+300`.

Configuration example:

~~~java
@Bean
ChatClient chatClient(ChatModel chatModel, SessionService sessionService) {
    return ChatClient.builder(chatModel)
        .defaultAdvisors(
            SessionAdvisors.builder(sessionService).build()
        )
        .build();
}

Flux<String> ask(ChatClient client, String sessionId, String question) {
    return client.prompt()
        .user(question)
        .advisors(SessionAdvisors.session(sessionId))
        .stream()
        .content();
}
~~~

`SessionAdvisors.session(sessionId)` must be passed on **every** request. If omitted, `SessionMemoryAdvisor` fails rather than falling back to a default session. Generating a brand-new session ID each turn prevents the model from seeing prior turns; sharing one ID across all users mixes conversations and leaks data.

### Verify Exactly What Was Stored

In Session Memory 2.1, distinguish:

- **Event log**: every appended message/event, including history hidden from prompts by compaction.
- **Active view**: the messages the memory advisor actually injects into the prompt.
- **Model-round prompt**: active view combined with the current turn's new messages.

Tool-call integrity is critical: an assistant message with tool calls must be followed by matching tool responses; splitting a pair can cause the provider to reject the prompt. Session Memory preserves turn windows and has a read guard emitting a `WARN` when a tool call/result pair is incomplete. If an `EventFilter` drops `TOOL` messages while keeping assistant tool calls, the read guard may strip the whole pair from the prompt, making users see "lost tool results."

If wiring `ToolCallingAdvisor` and memory advisors manually, check `conversationHistoryEnabled`/`disableInternalConversationHistory()`. With auto-registered advisors, Spring AI detects an inner `MemoryAdvisor` and disables internal history accordingly to prevent duplicate writes. A misordered custom advisor or custom memory adapter can duplicate or drop history.

### Two Concurrent Turns on the Same Session

Session Memory does not automatically serialize requests per session. If two tool loops write to the same session concurrently, messages can interleave or a later turn can close an earlier turn's still-running tool call. The application must **queue/serialize** per session ID or reject new requests while a turn is active. Never put `synchronized` across the whole `ChatClient`, which forces all users to wait on one another; lock or queue per session.

## 8. `ToolContext` Set Properly Yet Callback Still Sees `null`

If `@Tool` declares a `ToolContext` parameter:

~~~java
@Tool(name = "lookup_delivery", description = "Look up delivery")
public String lookupDelivery(
        @ToolParam(description = "Order ID") String orderId,
        ToolContext context) {

    String tenantId = (String) context.getContext().get("tenantId");
    if (tenantId == null) {
        throw new IllegalStateException("Missing trusted tenantId");
    }
    return deliveryService.findForTenant(tenantId, orderId);
}
~~~

Pass context on the request:

~~~java
chatClient.prompt()
    .user(question)
    .tools(deliveryTools)
    .toolContext(Map.of(
        "tenantId", authenticatedTenantId,
        "requestId", requestId
    ))
    .stream()
    .content();
~~~

If the callback sees `null`, check:

1. Whether `toolContext(...)` was attached to the **exact `ChatClient` prompt** invoked.
2. Whether the callback has the right `ToolContext` signature and forwards context when wrapping `ToolCallback`.
3. Whether manual code builds a new `Prompt`/`ToolCallingChatOptions` on a later model round and forgets to forward context.
4. Whether another nested `subscribe()` or scheduler launches a model/tool call with a fresh context.
5. Whether context values genuinely originate from an authenticated principal/tenant.

Never "fix" this by letting the model populate `tenantId` in the tool schema: that creates a cross-tenant access vulnerability. The service must still enforce authorization on actual resources.

## 9. Trace the Tool Loop With an Advisor at the Right Position

`ToolCallingAdvisor` defaults to `HIGHEST_PRECEDENCE + 300`. A `StreamAdvisor` at order `+400` sits **inside** the loop and observes chunks from every model iteration, including tool-call chunks filtered out of the outer stream.

Lightweight observer advisor example:

~~~java
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import org.springframework.core.Ordered;
import reactor.core.publisher.Flux;

public final class StreamDiagnosticsAdvisor implements StreamAdvisor {

    private final ChatProgressSink progress;

    public StreamDiagnosticsAdvisor(ChatProgressSink progress) {
        this.progress = progress;
    }

    @Override
    public String getName() {
        return "StreamDiagnosticsAdvisor";
    }

    @Override
    public int getOrder() {
        return Ordered.HIGHEST_PRECEDENCE + 400;
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request,
            StreamAdvisorChain chain) {
        return chain.nextStream(request)
            .doOnSubscribe(s -> progress.modelRoundStarted())
            .doOnNext(chunk -> progress.modelChunkObserved(chunk))
            .doOnError(progress::modelRoundFailed)
            .doFinally(progress::modelRoundFinished);
    }
}
~~~

`ChatProgressSink` is an application-defined interface; it should publish small, non-blocking events scoped to the specific request. Never use a single global mutable sink where user A receives user B's status. Never write full chunks/arguments into logs.

**An advisor does not prove callbacks ran.** Observing `tool.call.requested` only shows the model proposed a tool; execution may still wait on confirmation, be blocked by permissions, or fail resolution. To track `tool.started`/`tool.succeeded`/`tool.failed`, instrument inside `ToolCallback` or the business service.

If your application already has a custom `ToolAdvisor`, do not register a second tool advisor just for observation: `DefaultChatClient` allows only one tool advisor in the chain. Observers should implement standard `StreamAdvisor`.

## 10. Why Do Reactive Errors Happen Only When Tools Are Used?

On the no-tool branch, the model can stream non-blocking end to end. On the tool branch:

~~~text
model streaming
   -> complete tool call
   -> ToolCallingManager
   -> ToolCallback.call(...)
   -> repository/JDBC, RestClient, or other blocking code
   -> result
   -> next model streaming round
~~~

Thus the same endpoint can handle simple questions smoothly while stalling on business queries. In Spring AI 2.1, the tool-calling path remains imperative even though `ChatClient.stream()` is reactive. Use thread dumps, tracing, and timed callbacks to see which exact thread executes `ToolCallback.call(...)` in your Spring AI/provider version.

Mitigations:

- Where a provider offers a genuinely asynchronous client, prefer non-blocking APIs in application-owned orchestration.
- If a callback must use synchronous JDBC/REST, run it on a bounded executor/scheduler right at the blocking boundary, keeping it off the event loop; verify with thread names and load tests.
- Set deadlines/timeouts on specific HTTP/DB clients, not just on the SSE stream.
- Apply bulkheads or concurrency caps around slow external services.
- Monitor queue depth and waiting tasks on `boundedElastic`, since offloading blocking work to another pool does not eliminate overload.
- For long workflows, return a request ID and stream progress events from a job/service instead of holding an HTTP connection open indefinitely while a side effect runs for minutes.

Do not simply tack `publishOn(Schedulers.boundedElastic())` onto the end of a `Flux` and assume upstream tool callbacks are isolated. Observe scheduling at the **exact execution segment**.

## 11. Timeouts, Retries, and Cancellation Must Preserve Business Truth

An operator such as:

~~~java
Flux<String> limited = chatClient.prompt()
    .user(question)
    .tools(orderTools)
    .stream()
    .content()
    .timeout(Duration.ofSeconds(30));
~~~

`timeout(Duration)` on a `Flux` usually measures the **idle gap between `onNext` signals**. If a tool takes 35 seconds without emitting tokens, the stream can time out even while the callback is still running and may already have committed side effects. A UI-level timeout does not prove an external operation failed.

Distinguish:

- **Idle timeout**: no new signals for a period; can be tuned while tools run.
- **Total request deadline**: end-to-end cap for the whole workflow; manage separately and propagate to services/tools where supported.
- **HTTP connect/read timeout**: configured on the provider client.
- **Cancellation**: downstream stops listening; does not guarantee interrupting a blocking callback or rolling back external transactions.

When a data-mutating tool times out, record business state `UNKNOWN`, use a server-managed operation ID/idempotency key, and reconcile. Never attach `.retry()` to the entire `chatClient.prompt().stream()`: resubscribing can replay model calls, already-executed tools, and duplicate side effects.

If retries are required, retry only at the layer owning the operation with bounded attempts, backoff, and idempotency. Read-only tools can use a different policy from write tools. When the client cancels SSE, continue tracking server-side job/operation state if side effects may still be in flight; let the client reconnect and query status.

## 12. SSE, WebSockets, and Backpressure

With SSE or WebSockets, slow clients can cause buffering growth:

- Never buffer all tokens with `collectList()` before sending.
- If a dedicated event channel is needed for tool status, use a bounded per-request queue/broker.
- Separate droppable/coalescable events (tokens/progress) from must-not-lose events (operation succeeded/failed). Persist critical events or let clients query status.
- Never share one `Sinks.Many` across all users and broadcast sensitive data.
- Define full-queue behavior: drop/coalesce non-critical progress or terminate the stream with a clear error code.
- Track subscriber counts, emitted bytes/events, overflows, and cancelled streams.

`ServerSentEvent` supports `id` and `event`; if the app requires resuming after reconnects, persist per-request sequence numbers and support `Last-Event-ID`. An in-memory Reactor sink does not replay across restarts. WebSockets must handle client reconnect/resubscribe plus server authentication and destination authorization.

## 13. Outside-In Troubleshooting Procedure

Follow this order to isolate the failing boundary fast:

1. **Client:** inspect the Network tab or `curl -N`. Status 200 and `text/event-stream`? Do `data:` frames arrive incrementally or all at once? Is the client using GET `EventSource` or POST `fetch`?
2. **Controller:** are request logs and `doOnSubscribe` firing? More than one subscription? Any `block()`, `collectList()`, `last()`, or manual `subscribe()`?
3. **ChatClient:** calling `.stream()`? Is `ToolCallingAdvisor` auto-registered? Any custom `ToolAdvisor` or disabled auto-registration?
4. **Model:** which round started, when did the last chunk arrive, did the model emit a complete tool call or only partial arguments? Does the provider support streaming tool calls?
5. **Tool:** which callback started? What is the thread name? Did it finish? What are DB/HTTP provider timeouts? Is a worker pool saturated?
6. **Memory:** are session IDs consistent and ownership-verified across turns? Does active history contain tool results? Any `WARN` for incomplete tool-call pairs?
7. **Transport:** are responses flushing to the socket? Is a reverse proxy buffering, enforcing idle timeouts, or hitting connection limits?
8. **Cancellation/retry:** who cancelled the publisher? Are any side-effect operations `UNKNOWN`? Did an outer retry replay requests?

Record findings in a structured summary:

~~~text
requestId=req-44
sessionId=conv-12 (verified)
modelRound=2
lastModelChunkAt=10:00:02.100
toolName=lookup_delivery
toolStartedAt=10:00:02.120
toolFinishedAt=10:00:07.440
streamLastEmitAt=10:00:07.610
streamFinalSignal=ON_COMPLETE
threadAtTool=boundedElastic-3
diagnosis=5.32s provider latency; not a Reactor deadlock
~~~

In production, log only verified/sanitized request and tool IDs with timestamps—never raw credentials or order details. Wall-clock timestamps across instances can suffer clock skew; use monotonic durations for latency and trace IDs for cross-service correlation.

## 14. Common Failure Matrix

| Symptom | Likely Cause | Check / Fix |
| --- | --- | --- |
| SSE delivers zero tokens until the very end | `collectList`, `blockLast`, or proxy buffering | Return `Flux` directly; check flushing and proxy |
| UI goes quiet during lookup | `content()` emits text only while callback runs | Emit tool progress separately; measure callback latency |
| Model emits tool call, callback never runs | Auto `ToolCallingAdvisor` disabled or tool missing | Inspect advisor chain/registration |
| Partial tool-call JSON does not invoke callback | No complete `ToolCallPart` yet | Wait for complete call; do not parse deltas |
| `block()` fails on event loop | Synchronous operation on reactive thread | Compose non-blocking or offload right at source |
| Added `boundedElastic` yet still stalls | Only shifted downstream `publishOn`; upstream tool still blocks | Instrument thread inside callback; move execution boundary |
| Tokens exist yet browser stalls rendering | Frontend parser, `fetch` reader, or proxy | Compare `curl -N` against Network tab |
| `ToolContext` loses tenant | `toolContext` omitted in next round, wrapper dropped context | Propagate context explicitly and validate server-side |
| Turn 2 forgets results | Fresh session ID or memory unconfigured | `SessionAdvisors` + stable authorized ID |
| Prompt drops tool results | Broken call/result pair, `EventFilter` dropped `TOOL` | Inspect event log, active view, read guard `WARN` |
| Two chats interleave history | Two concurrent turns on one session | Serialize per session |
| Stream cancelled yet tool still runs | Blocking callback isn't interrupted immediately | Track operation and reconcile; no blind retry |
| Stream ends while tool awaits approval | Tool Call Confirmation paused intentionally | Inspect awaiting-decision metadata and resume flow |
| Multiple emails sent after failure | Retried entire `ChatClient` turn | Per-operation idempotency and scoped retry |

## 15. Tests to Reproduce and Verify Fixes

Tests should reproduce each failure mode using a fake model, fake callbacks, and an HTTP test client:

| Scenario | Verification |
| --- | --- |
| Text-only stream | Subscriber receives multiple tokens and `ON_COMPLETE` |
| Tool call then text | Callback runs once; next round receives tool result |
| Slow non-failing tool | Tool progress emits; stream is not marked failed solely due to token gap |
| Blocking callback on event loop | Test catches blocking thread or BlockHound detects it in test env |
| Callback timeout after side effect | Records `UNKNOWN`; never retries operation with a new key |
| Model sends partial tool calls only | Callback does not run; only complete call triggers execution |
| Session ID omitted | `SessionMemoryAdvisor` intentionally errors |
| Two consecutive turns same ID | Second turn receives accurate active view |
| Two concurrent turns same session | App serializes or rejects the second turn |
| `ToolContext` across scheduler/wrapper | Tenant/request ID preserved; callback rejects model-supplied actor IDs |
| SSE client disconnect | Emits `CANCEL`; cleans up subscription; operation state stays clear |
| Proxy buffering | Integration test confirms SSE events flush as emitted |
| Full queue | No critical business events lost; no unbounded memory growth |

With Reactor, use `StepVerifier` to assert chunk counts, completion, and errors; use `StepVerifier.withVirtualTime(...)` for timeouts/timers where applicable. With WebFlux, use `WebTestClient` to verify media types, SSE event names/IDs, cancellation, and delivery timing. To check which thread runs callbacks, a fake tool can record thread name and duration; small load tests catch event-loop starvation quickly.

### `StepVerifier` Illustration for a `Flux` With Timeout

~~~java
StepVerifier.withVirtualTime(() ->
        Flux.concat(
            Mono.just("first token"),
            Mono.delay(Duration.ofSeconds(10)).map(i -> "later token")
        )
        .timeout(Duration.ofSeconds(5)))
    .expectNext("first token")
    .thenAwait(Duration.ofSeconds(5))
    .expectError(TimeoutException.class)
    .verify();
~~~

This snippet demonstrates only a **Flux idle timeout**; it does not test Spring AI or tool callbacks. To test business behavior, add a fake `ChatModel` returning a tool call and a fake provider that commits before dropping the response, then assert the operation ledger shows zero duplicate side effects.

## Hands-On Exercise

Build an order-lookup assistant with `lookup_order` and `lookup_delivery`, using `ChatClient.stream()`, Spring WebFlux SSE, and Session Memory 2.1. Introduce three deliberate faults in a test environment:

1. Place a blocking repository call directly inside `doOnNext` to observe latency/thread pinning; then wrap the source properly with `Mono.fromCallable(...).subscribeOn(boundedElastic())` and compare.
2. Omit `SessionAdvisors.session(sessionId)` on the second turn; observe the failure and compare against passing a stable session ID. Next, simulate two concurrent turns on the same session and verify serialization.
3. Slow down the fake provider while the model returns a tool call and `.stream().content()` emits no text; add an observer advisor and callback events to distinguish a legitimate pause from a hung callback.

Write tests verifying model round count, tool execution count, tool result history, final Reactor signal, and client-side event stream. For a side-effecting tool, simulate a post-commit timeout and confirm the system reports an unverified state rather than retrying the whole chat.

After completing the exercise, explain: Why doesn't `.stream()` guarantee non-blocking callbacks? Why might putting `publishOn(boundedElastic())` at the end of a `Flux` fail to fix a blocked upstream thread? Why are a session ID and a Reactor `Context` not the same kind of state?

## Key Takeaways

A "hung" stream can be a legitimate tool wait, a model emitting no text yet, an unsubscribed publisher, proxy buffering, a blocking callback pinning the event loop, or a tool loop paused for confirmation. Measure clear boundaries from subscription through model rounds, callbacks, sessions, and transport. In Spring AI 2.1, `ToolCallingAdvisor` drives the tool loop, `.stream().content()` carries text only, Session Memory preserves multi-turn context, and `ToolContext` carries callback metadata. Offload **the actual blocking source**, propagate identity/context intentionally, serialize per session, separate timeouts from side-effect failures, and test both cancellation and tool-call integrity.

## References

- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1.0 — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1.0 — ChatClient streaming / Implementation Notes](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI 2.1.0 — Session Memory ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html)
- [Spring Framework — WebFlux Controller Return Values / SSE](https://docs.spring.io/spring-framework/reference/web/webflux/controller/ann-methods/return-types.html)
- [Spring Framework — WebClient Synchronous Use](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-synchronous.html)
- [Reactor — FAQ: Wrap a Synchronous Blocking Call](https://projectreactor.io/docs/core/release/reference/faq.html)
- [Reactor — Adding Context to a Reactive Sequence](https://projectreactor.io/docs/core/release/reference/advancedFeatures/context.html)

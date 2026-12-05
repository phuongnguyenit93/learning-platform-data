# Exposing Tool Status Over SSE or WebSocket

When an assistant calls a tool, users usually want to know what the system is doing: which tool the model is preparing to call, whether the tool has started running, whether it succeeded or failed, and whether the final answer is ready. Spring AI provides the tool calling loop and streaming APIs; the application can turn these states into events sent to the UI over **Server-Sent Events (SSE)** or **WebSocket**.

The key point is to distinguish **tool invocation intent** from **tool execution**. A chunk emitted by the model may contain only part of a tool's name or arguments. The callback runs only after the model sends a complete tool call and `ToolCallingManager` begins execution. Therefore, emit a `tool.call.delta` event when observing arguments being constructed, and emit `tool.started`, `tool.succeeded`, or `tool.failed` at the callback execution layer.

For most applications, you can keep `ChatClient`'s default loop and add an observing advisor inside `ToolCallingAdvisor`. Only orchestrate the entire loop manually when the workflow needs step-by-step control.

## 1. Event Stream to Send to the UI

A chat request can trigger multiple model iterations and multiple tool calls. The UI needs to receive events correlated by the same `requestId`:

| Event type | Meaning | Emitter |
| --- | --- | --- |
| `request.accepted` | Server received the chat request | Controller or orchestration service |
| `assistant.delta` | A portion of the answer content is being generated | `ChatClient.stream()` stream |
| `tool.call.delta` | Model is sending incremental tool call details | Chunk-observing advisor |
| `tool.call.requested` | Model has sent a complete tool call | Response-observing advisor |
| `tool.started` | Callback actually started running | Decorator around `ToolCallback` |
| `tool.succeeded` | Callback returned a result successfully | Decorator around `ToolCallback` |
| `tool.failed` | Callback raised an error | Decorator around `ToolCallback` |
| `assistant.completed` | Chat turn finished successfully | Orchestration service |
| `assistant.failed` | Chat request ended with an error | Orchestration service |

Overall flow:

~~~mermaid
sequenceDiagram
    participant UI as Browser
    participant API as SSE/WebSocket endpoint
    participant TC as ToolCallingAdvisor
    participant Model as Chat model
    participant Manager as ToolCallingManager
    participant Tool as ToolCallback

    UI->>API: Start chat
    API-->>UI: request.accepted
    API->>TC: ChatClient.stream()
    TC->>Model: Prompt + tool definitions
    Model-->>TC: ToolCallPart / tool call
    TC-->>API: tool.call.delta / tool.call.requested
    TC->>Manager: executeToolCalls(...)
    Manager->>Tool: call(arguments, context)
    Tool-->>API: tool.started
    Tool-->>API: tool.succeeded or tool.failed
    Tool-->>Manager: Tool result
    Manager-->>TC: Conversation history
    TC->>Model: Next prompt
    Model-->>TC: Text chunks
    TC-->>API: assistant.delta
    TC-->>API: assistant.completed
    API-->>UI: Events by requestId
~~~

The `tool.call.requested` event only indicates that the model requested a tool call. `tool.started` is what confirms the callback has been invoked. A tool call may be rejected by a confirmation policy, fail callback lookup, or be blocked before execution; in those cases, do not emit a fake `tool.started`.

## 2. Choosing SSE or WebSocket

| Criterion | SSE | WebSocket |
| --- | --- | --- |
| Direction | Server pushes events to client | Bidirectional |
| Protocol | HTTP, `text/event-stream` | Connection upgraded from HTTP |
| Best suited for | Streaming text, tool progress, processing status | Progress combined with cancel, approve, bidirectional interaction |
| Event structure | Event name, id, and data | Message protocol; can use STOMP |
| Reconnection | `EventSource` supports reconnect; replay must be designed by server | Client manages reconnect and re-subscription |

If the browser only needs to receive status updates and assistant content, SSE is usually simpler. If the client needs to send cancel commands, tool approvals, or multiple message types over the same connection, WebSocket is a better fit. Spring WebFlux supports returning `Flux<ServerSentEvent<T>>` from a controller; Spring WebSocket can use STOMP to route messages by destination.

## 3. Designing the Event Contract

Do not send internal Spring AI objects directly to the browser. Define a stable DTO for the UI protocol:

~~~java
import java.time.Instant;
import java.util.Map;

public record ToolUiEvent(
        String requestId,
        long sequence,
        String type,
        String toolName,
        String toolCallId,
        String executionId,
        Instant occurredAt,
        Map<String, Object> data) {
}
~~~

Field meanings:

- `requestId`: Server-generated ID to distinguish requests and isolate events across users.
- `sequence`: Monotonically increasing sequence number within a request, helping the client order or deduplicate events.
- `type`: Event type such as `tool.started` or `assistant.delta`.
- `toolName`: Name of the tool requested by the model.
- `toolCallId`: Tool call ID returned by the model/provider, if present.
- `executionId`: Application-generated ID for a single callback execution.
- `occurredAt`: Timestamp when the server emitted the event.
- `data`: Small payload containing only fields needed by the UI.

`toolCallId` and `executionId` serve different purposes. `ToolCallback.call(...)` receives JSON input and `ToolContext`, not the model's tool-call ID. Therefore, a decorator around the callback can generate its own `executionId`; to accurately link an execution with `toolCallId` in every scenario, pass a correlation ID through a custom orchestration layer. Do not match by tool name if the same response contains multiple calls with the same name.

Sample payload:

~~~json
{
  "requestId": "req-7c12",
  "sequence": 8,
  "type": "tool.started",
  "toolName": "lookup_inventory",
  "toolCallId": null,
  "executionId": "exec-91a4",
  "occurredAt": "2026-11-27T04:30:12Z",
  "data": {
    "status": "RUNNING"
  }
}
~~~

Do not include raw arguments, business results, or exception messages in default events. If the UI needs additional details, design an allowlist schema and mask sensitive data before publishing.

## 4. Creating a Dedicated Event Publisher per Request

Each request needs its own event channel. Do not store a mutable `currentRequestId` or `currentSink` field on a singleton service, because concurrent chats would leak or misroute status updates to one another.

Example of an event channel using Reactor `Sinks.Many`:

~~~java
import java.time.Instant;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.Map;
import java.util.concurrent.atomic.AtomicLong;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Sinks;

public final class RequestEventChannel {

    private final String requestId;
    private final AtomicLong sequence = new AtomicLong();
    private final Sinks.Many<ToolUiEvent> sink =
        Sinks.many().unicast().onBackpressureBuffer(
            new ArrayBlockingQueue<>(256));

    public RequestEventChannel(String requestId) {
        this.requestId = requestId;
    }

    public synchronized void publish(
            String type,
            String toolName,
            String toolCallId,
            String executionId,
            Map<String, Object> data) {

        ToolUiEvent event = new ToolUiEvent(
            requestId,
            sequence.incrementAndGet(),
            type,
            toolName,
            toolCallId,
            executionId,
            Instant.now(),
            data
        );

        Sinks.EmitResult result = sink.tryEmitNext(event);
        if (result.isFailure()) {
            // Record metric; do not fail business callbacks due to UI errors.
            // For critical lifecycle events, persist or terminate the stream
            // according to the application's overflow policy.
        }
    }

    public Flux<ToolUiEvent> events() {
        return sink.asFlux();
    }

    public synchronized void complete() {
        sink.tryEmitComplete();
    }
}
~~~

The example uses `unicast()` because an SSE request has a single subscriber. This sink retains events emitted before the subscriber subscribes; `ArrayBlockingQueue` bounds the buffer at 256 events and `tryEmitNext` reports failure if the buffer is full. Define an overflow policy so a slow client never stalls business callbacks. If multiple subscribers need to receive the same stream, pick a multicast-capable sink or event broker.

## 5. Observing Tool-Call Chunks with StreamAdvisor

In Spring AI 2.1, `ChatClient` auto-registers `ToolCallingAdvisor` with default order `Ordered.HIGHEST_PRECEDENCE + 300`. An advisor with a higher order sits inside the tool calling loop and is invoked on every iteration. You can add a `StreamAdvisor` with order `+400` to observe model chunks:

~~~java
import java.util.Map;

import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import org.springframework.ai.chat.messages.part.StreamingParts;
import org.springframework.ai.chat.messages.part.ToolCallPart;
import org.springframework.core.Ordered;

import reactor.core.publisher.Flux;

public class ToolCallProgressAdvisor implements StreamAdvisor {

    private final RequestEventChannel events;

    public ToolCallProgressAdvisor(RequestEventChannel events) {
        this.events = events;
    }

    @Override
    public String getName() {
        return "ToolCallProgressAdvisor";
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
            .doOnNext(this::publishToolCallParts);
    }

    private void publishToolCallParts(ChatClientResponse response) {
        if (response.chatResponse() == null) {
            return;
        }

        response.chatResponse().getResults().forEach(generation ->
            generation.getOutput().getParts().forEach(part -> {
                if (part instanceof ToolCallPart toolPart) {
                    var call = toolPart.toolCall();
                    boolean partial = StreamingParts.isPartial(part);

                    events.publish(
                        partial ? "tool.call.delta" : "tool.call.requested",
                        call.name(),
                        call.id(),
                        null,
                        Map.of("partial", partial)
                    );
                }
            })
        );
    }
}
~~~

This advisor only observes the model's response. It neither executes tools nor confirms that callbacks have started. In the example, `tool.call.delta` may appear multiple times while the model constructs arguments; `tool.call.requested` represents a complete `ToolCallPart` seen by the advisor.

Some providers stream arguments as partial `ToolCallPart` elements; others only send complete tool calls. A partial delta only contains an argument fragment, typically not yet valid JSON. `ToolCallingManager` ignores partial parts and executes only complete tool calls. Do not parse or invoke callbacks from `tool.call.delta`.

`ToolCallingAdvisor` filters tool-call chunks from the stream returned to the caller; a custom advisor inside the loop acts as a side channel so the UI can still observe them. The example advisor only implements `StreamAdvisor`, not the `ToolAdvisor` marker, so it does not create a second tool-calling loop. Only one `ToolAdvisor` should exist in an advisor chain.

## 6. Emitting Execution Status with a ToolCallback Decorator

The advisor knows the model requested a tool. To know when the callback actually starts, succeeds, or fails, wrap `ToolCallback` and publish events right around the delegate call.

~~~java
import java.util.Map;
import java.util.UUID;
import java.util.function.Supplier;

import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.definition.ToolDefinition;
import org.springframework.ai.tool.metadata.ToolMetadata;

public final class ReportingToolCallback implements ToolCallback {

    private final ToolCallback delegate;
    private final RequestEventChannel events;

    public ReportingToolCallback(
            ToolCallback delegate,
            RequestEventChannel events) {
        this.delegate = delegate;
        this.events = events;
    }

    @Override
    public ToolDefinition getToolDefinition() {
        return delegate.getToolDefinition();
    }

    @Override
    public ToolMetadata getToolMetadata() {
        return delegate.getToolMetadata();
    }

    @Override
    public String call(String toolInput) {
        return execute(() -> delegate.call(toolInput));
    }

    @Override
    public String call(String toolInput, ToolContext toolContext) {
        return execute(() -> delegate.call(toolInput, toolContext));
    }

    private String execute(Supplier<String> invocation) {
        String executionId = UUID.randomUUID().toString();
        String toolName = delegate.getToolDefinition().name();

        events.publish(
            "tool.started", toolName, null, executionId, Map.of()
        );

        try {
            String result = invocation.get();
            events.publish(
                "tool.succeeded", toolName, null, executionId, Map.of()
            );
            return result;
        }
        catch (RuntimeException ex) {
            events.publish(
                "tool.failed",
                toolName,
                null,
                executionId,
                Map.of("code", "TOOL_EXECUTION_FAILED")
            );
            throw ex;
        }
    }
}
~~~

The decorator preserves the original callback's `ToolDefinition` and `ToolMetadata`, and forwards both `call(...)` overloads so `ToolContext` is never lost. The `tool.failed` event only emits a stable error code; do not send `ex.getMessage()` to the browser.

Creating wrapped callbacks per request:

~~~java
import java.util.Arrays;

import org.springframework.ai.support.ToolCallbacks;
import org.springframework.ai.tool.ToolCallback;

ToolCallback[] callbacks = Arrays.stream(
        ToolCallbacks.from(new WeatherTools(weatherService)))
    .map(callback -> (ToolCallback)
        new ReportingToolCallback(callback, events))
    .toArray(ToolCallback[]::new);
~~~

The example assumes `WeatherTools` uses an application-managed `WeatherService`. Creating decorators per request ensures each callback holds that request's event channel. If callbacks are registered as shared singleton beans, never bind a mutable per-request event channel to a field of a shared bean.

## 7. Merging the Text Stream and Tool Events into SSE

With Spring WebFlux, a controller can return `Flux<ServerSentEvent<ToolUiEvent>>`. `ChatClient.stream().chatResponse()` supplies assistant chunks; the event channel receives status events from the advisor and callback decorator.

Example service orchestrating a request:

~~~java
import java.util.Arrays;
import java.util.Map;
import java.util.UUID;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.support.ToolCallbacks;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.util.StringUtils;

import reactor.core.publisher.Flux;

public class AssistantStreamService {

    private final ChatClient chatClient;
    private final WeatherService weatherService;

    public AssistantStreamService(
            ChatClient chatClient,
            WeatherService weatherService) {
        this.chatClient = chatClient;
        this.weatherService = weatherService;
    }

    public Flux<ToolUiEvent> stream(String question) {
        return Flux.defer(() -> {
            RequestEventChannel events =
                new RequestEventChannel(UUID.randomUUID().toString());
            events.publish(
                "request.accepted", null, null, null, Map.of()
            );

            ToolCallback[] callbacks = Arrays.stream(
                    ToolCallbacks.from(new WeatherTools(weatherService)))
                .map(callback -> (ToolCallback)
                    new ReportingToolCallback(callback, events))
                .toArray(ToolCallback[]::new);

            Flux<ToolUiEvent> modelRun = chatClient.prompt()
                .user(question)
                .tools(callbacks)
                .advisors(new ToolCallProgressAdvisor(events))
                .stream()
                .chatResponse()
                .doOnNext(response -> response.getResults().forEach(generation -> {
                    String text = generation.getOutput().getText();
                    if (StringUtils.hasText(text)) {
                        events.publish(
                            "assistant.delta", null, null, null,
                            Map.of("text", text)
                        );
                    }
                }))
                .thenMany(Flux.<ToolUiEvent>empty())
                .doOnComplete(() -> events.publish(
                    "assistant.completed", null, null, null, Map.of()))
                .onErrorResume(ex -> {
                    events.publish(
                        "assistant.failed", null, null, null,
                        Map.of("code", "CHAT_REQUEST_FAILED")
                    );
                    return Flux.empty();
                })
                .doFinally(signal -> events.complete());

            return Flux.merge(events.events(), modelRun);
        });
    }
}
~~~

In the example, `Flux.defer(...)` creates a fresh channel and callbacks for each subscription. `Flux.merge(...)` subscribes to tool events before starting the model stream; `doFinally(...)` closes the channel when the request finishes or is canceled. During implementation, the DTO/event classes and `WeatherTools` must be defined in the application.

Controller turning events into SSE:

~~~java
import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

import reactor.core.publisher.Flux;

@RestController
public class ChatStreamController {

    private final AssistantStreamService assistant;

    public ChatStreamController(AssistantStreamService assistant) {
        this.assistant = assistant;
    }

    @PostMapping(
        value = "/api/chat/stream",
        produces = MediaType.TEXT_EVENT_STREAM_VALUE
    )
    public Flux<ServerSentEvent<ToolUiEvent>> stream(
            @RequestBody ChatRequest request) {

        return assistant.stream(request.message())
            .map(event -> ServerSentEvent.builder(event)
                .id(Long.toString(event.sequence()))
                .event(event.type())
                .build());
    }
}
~~~

`Flux<ServerSentEvent<T>>` lets Spring WebFlux write each event in streaming mode. The example uses POST to accept a question and return an event stream; standard browser `EventSource` only opens GET requests. If you need `EventSource`, split it into two steps: POST creates the request and returns `requestId`, then GET `/api/chats/{requestId}/events` subscribes. With POST streaming, the client can use `fetch()` and read the response body chunk by chunk.

## 8. Sending the Same Event Contract Over WebSocket

WebSocket is suitable when the client needs to send additional commands such as cancel, approve, or continue. Using STOMP helps standardize destinations and subscriptions:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.messaging.simp.config.MessageBrokerRegistry;
import org.springframework.web.socket.config.annotation.EnableWebSocketMessageBroker;
import org.springframework.web.socket.config.annotation.StompEndpointRegistry;
import org.springframework.web.socket.config.annotation.WebSocketMessageBrokerConfigurer;

@Configuration
@EnableWebSocketMessageBroker
public class WebSocketConfiguration
        implements WebSocketMessageBrokerConfigurer {

    @Override
    public void registerStompEndpoints(StompEndpointRegistry registry) {
        registry.addEndpoint("/ws");
    }

    @Override
    public void configureMessageBroker(MessageBrokerRegistry registry) {
        registry.setApplicationDestinationPrefixes("/app");
        registry.enableSimpleBroker("/topic", "/queue");
    }
}
~~~

The client sends requests to `/app/chat.start` and subscribes to `/user/queue/tool-status`. The server sends events to the specific user:

~~~java
import java.security.Principal;

import org.springframework.stereotype.Controller;
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.messaging.simp.SimpMessagingTemplate;

@Controller
public class ChatSocketController {

    private final SimpMessagingTemplate messagingTemplate;
    private final AssistantStreamService assistantStreamService;

    public ChatSocketController(
            SimpMessagingTemplate messagingTemplate,
            AssistantStreamService assistantStreamService) {
        this.messagingTemplate = messagingTemplate;
        this.assistantStreamService = assistantStreamService;
    }

    @MessageMapping("/chat.start")
    public void start(ChatRequest request, Principal principal) {
        assistantStreamService.stream(request.message())
            .subscribe(event ->
                messagingTemplate.convertAndSendToUser(
                    principal.getName(),
                    "/queue/tool-status",
                    event
                )
            );
    }
}
~~~

The controller snippet illustrates how to emit events; a production application needs to track `Disposable` by `requestId`, handle errors, and dispose the subscription when the client sends a cancel command or the connection ends. If a user has multiple concurrent chats, the client filters by `requestId` or the server uses a per-request destination. Do not broadcast events containing private data to a shared `/topic`.

Spring STOMP routes messages prefixed with `/app` to `@MessageMapping`; `/topic` and `/queue` destinations are handled by the broker. `convertAndSendToUser(...)` sends events to the authenticated session's user destination.

## 9. Displaying Arguments Being Generated

Spring AI 2.1 represents assistant content as `MessagePart` elements, including `TextPart`, `ReasoningPart`, `ToolCallPart`, and `ToolResultPart`. Some models/providers send tool arguments across multiple deltas. `StreamingParts.isPartial(part)` indicates whether the current part is a delta:

~~~java
for (MessagePart part : assistantMessage.getParts()) {
    if (part instanceof ToolCallPart toolPart
            && StreamingParts.isPartial(part)) {
        var call = toolPart.toolCall();
        ui.showToolProgress(call.id(), call.name());
    }
}
~~~

Use deltas only to update UI indicators such as "preparing lookup". Do not parse JSON from individual fragments, do not call tools, and do not treat this as confirmation that the callback has run. Complete arguments will be sent by the model afterward; some providers do not stream arguments and only send complete tool calls.

## 10. Security and Request Isolation

Event streams can leak business information. Apply these principles:

- Authenticate the user when creating the request and when opening the SSE/WebSocket subscription.
- Verify the user is authorized to view that `requestId`; an unguessable ID does not replace authorization.
- Generate `requestId` on the server; do not trust an ID or tenant supplied by the model.
- Only emit tool name, status, and allowlisted error codes; by default, do not emit arguments, tool results, SQL, tokens, or stack traces.
- Do not emit data from `ToolContext` in events. Context may contain tenant ID, user ID, or internal details.
- Isolate event channels per request; do not store the active sink in a singleton bean.
- When operation approval is required, use Tool Call Confirmation and authenticate the approver on the server; events only notify that a decision is pending.

Spring AI lets you pass `ToolContext` to callbacks without sending that data to the model. That does not mean context data is safe to expose over SSE or WebSocket; the event publisher needs an independent allowlist.

## 11. Backpressure, Cancellation, and Reconnect

A single request can emit text tokens, tool statuses, and many other events. If a client reads slowly or loses connectivity:

- Bound the event queue size and choose a full-queue policy: drop older text deltas, coalesce progress, or terminate the stream with an error code.
- Never block business callbacks waiting for the UI to consume events.
- When the client cancels, dispose the subscription and halt subsequent steps where possible.
- Set timeouts for models and services. Tool calling may run synchronous callbacks; canceling a reactive stream does not guarantee an in-flight blocking call stops immediately.
- Use `sequence` so the client can detect duplicate or out-of-order events.
- If resume after reconnect is needed, store events by `requestId` and replay from SSE `Last-Event-ID` or the WebSocket client's last sequence.

An in-memory `Sinks.Many` only retains events for the lifetime of the process/request. It does not provide replay after a restart. Long-running or audited workflows must persist state and events to durable storage, or use a message broker.

## 12. Observing Tools with Micrometer

In addition to UI events, Spring AI emits Micrometer observations for tool calls under the name `spring.ai.tool`. The observation records tool name/metadata, execution duration, and tracing context when a tracer is present. Metrics/tracing can be used to analyze backend latency and errors.

Do not use metrics as a substitute for business status sent to the UI. Conversely, do not dump full arguments and results into events just for debugging. Spring AI does not export tool arguments and results as span attributes by default due to data sensitivity; only enable this after assessing risks and applying filtering policies.

## 13. Test Matrix

Test the advisor, callback decorator, and transport endpoint:

| Scenario | What to verify |
| --- | --- |
| Model calls no tools | Only assistant events and `assistant.completed` appear |
| Model calls one tool | `tool.call.requested`, `tool.started`, `tool.succeeded` appear in order |
| Provider streams arguments | Multiple `tool.call.delta` events may appear; no callback runs before the complete call |
| Provider does not stream arguments | `tool.started` and execution outcome are still emitted by the decorator |
| Callback throws RuntimeException | `tool.failed` is emitted; exception is still propagated for Spring AI to handle |
| Multiple tool calls in one response | Each execution has its own `executionId`; states are not mixed |
| Two concurrent requests | No events from request A appear in stream B |
| Client disconnects | Subscription is disposed; blocking callbacks are handled per timeout/cancellation policy |
| Queue full | Defined overflow behavior triggers without corrupting business transactions |
| SSE reconnect | Replays accurately from `Last-Event-ID` if persistence is enabled |
| Different WebSocket user | Cannot subscribe to or receive events for unauthorized requests |
| Payload contains sensitive data | Event serializer only emits allowlisted fields |

With Spring WebFlux, use `WebTestClient` to verify `Content-Type: text/event-stream`, event names, IDs, and payloads. With STOMP, test endpoints, subscribe destinations, user routing, and access permissions. Use a mock `ChatModel` to emit responses with deterministic tool calls; use a fake `ToolCallback` to verify started/succeeded/failed events without calling real services.

## 14. Common Pitfalls

| Symptom | Cause | Fix |
| --- | --- | --- |
| Only final text appears, no tool calls | Subscribed only outside `ToolCallingAdvisor` | Add an observing advisor inside the loop |
| Tool name appears but started does not | Observing model requests without instrumenting callbacks | Wrap `ToolCallback` or instrument the service |
| Tool started twice | Callback wrapped twice or multiple subscribers triggered the same request | Create one callback wrapper and one subscription per request |
| No argument deltas appear | Provider does not stream tool arguments | Rely on requested or callback started events |
| UI JSON parse errors | Parsing a partial `ToolCallPart` | Use deltas only for progress display; wait for the complete call |
| Another user's events appear | Using a global event sink or topic without authorization checks | Create per-request channels and route by principal |
| SSE disconnects but tool keeps running | Blocking callback does not stop immediately on reactive stream cancel | Use timeouts, cancellation tokens, and cancellable client APIs |
| Events lost on reconnect | Using only an in-memory sink with no replay store | Persist events and handle `Last-Event-ID`/sequence |

## Hands-On Exercise

Build an order lookup assistant with three tools: `lookup_order`, `lookup_delivery`, and `lookup_invoice`.

Requirements:

1. Emit `assistant.delta` so the UI displays the answer as it is generated.
2. Use `ToolCallProgressAdvisor` to observe tool call chunks in each iteration.
3. Wrap each `ToolCallback` to emit `tool.started`, `tool.succeeded`, and `tool.failed`.
4. Generate distinct `requestId`, `sequence`, and `executionId`; verify two concurrent requests do not mix events.
5. Create an SSE endpoint for the client to receive the event stream.
6. Create a STOMP endpoint so the client can send cancel commands and subscribe to user-scoped status updates.
7. Never emit raw arguments, invoice results, or exception messages to the client.
8. Write tests covering a provider with partial arguments, a provider returning only complete tool calls, callback errors, and client disconnects.

After finishing, explain why `tool.call.delta` does not mean the callback has run, and why the `ToolCallingAdvisor` observer and the `ToolCallback` decorator provide two distinct kinds of information.

## Key Takeaways

To expose tool status over SSE or WebSocket, separate model observation events from callback execution events. A `StreamAdvisor` with an order greater than `ToolCallingAdvisor.DEFAULT_ORDER` can observe chunks from each iteration; a decorator around `ToolCallback` emits started/succeeded/failed status at the exact moment of execution. Bind event channels per request, define a stable payload contract, protect subscriptions by user, and manage queues, cancellation, and replay. SSE fits server-to-client streams; WebSocket/STOMP fits when the client requires bidirectional interaction.

## References

- [Spring AI 2.1.0 — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1.0 — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI 2.1.x — ToolCallback API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/ToolCallback.html)
- [Spring AI — Tool Calling Observability](https://docs.spring.io/spring-ai/reference/observability/index.html)
- [Spring Framework — WebFlux Server-Sent Events](https://docs.spring.io/spring-framework/reference/web/webflux/controller/ann-methods/return-types.html)
- [Spring Framework — STOMP over WebSocket](https://docs.spring.io/spring-framework/reference/web/websocket/stomp/enable.html)
- [Reactor — Sinks and Backpressure](https://projectreactor.io/docs/core/release/reference/coreFeatures/sinks.html)

# Displaying Progress via Streaming and Handling Request Cancellation

A business assistant using Spring AI Tool Calling can take anywhere from a few seconds to tens of seconds to choose a tool, query external systems, and synthesize an answer. If the UI only displays a spinner, the user cannot tell whether the app is still working or has hung. Conversely, when the user clicks **Stop**, closing the window or cutting off the display stream **does not mean** callbacks, HTTP requests, or business operations have stopped.

This capstone practice builds an order-lookup support flow with **progress streaming**, **gradually displayed answer content**, **a cancel button**, and **run lifecycle management**. The model only decides to request `@Tool` or `ToolCallback`; the application is responsible for executing tools, protecting `ToolContext`, checking permissions, setting deadlines, emitting progress events, and defining what "cancelled" means.

The examples target Spring AI **2.1.0**, Spring WebFlux/Reactor, and Java 21. This is a capstone composed of building blocks you can assemble into a real application; interfaces like `ActorResolver`, `OrderQueryService`, and `RunRegistry` are business components you implement yourself. The focus of this lesson is **proper execution and cancellation contracts**, not merely building a demo with streaming text on screen.

## 1. Target Practice Outcomes

The user asks: "Tell me what status order ORD-42 is in." The UI must observe progress at meaningful milestones:

```text
[10:00:01] STARTED          Request accepted
[10:00:02] TOOL_STARTED     Looking up order
[10:00:03] TOOL_COMPLETED   Order data received
[10:00:04] ANSWER_DELTA     Order ORD-42 is currently...
[10:00:04] ANSWER_DELTA     ... in transit.
[10:00:04] COMPLETED        Completed
```

If the user clicks **Stop** while waiting, the UI must stop updating content and the server receives the cancellation signal. An accepted cancel request **is not enough to conclude that all server-side work has stopped or been rolled back**.

Acceptance criteria:

| Item | PASS condition |
| --- | --- |
| Streaming display | Emits start event, business milestones, text deltas, and a categorized terminal outcome |
| Per-run identity | Has a server-issued `runId`, never a model-generated ID |
| UI cancellation | Has a subscription cancellation mechanism and a cancel endpoint keyed by `runId` |
| Authorization | Users cannot cancel runs belonging to other users/tenants |
| Tool | Checks the cancellation flag before and after calling services |
| Outcome | After cancellation, never misreports a successful completion |
| Errors | Timeouts/denials/provider errors are normalized; no raw arguments, tokens, or stack traces leaked |
| Resources | Does not leak unbounded connections, registry entries, threads, or SSE buffers |
| Testing | Tests cover cancel–complete races, disconnects, slow tools, and authorization |

To minimize risk, this lesson uses **read-only tools**. Do not model canceling a payment, sending an email, or deleting data by assuming reactive cancellation rolls back transactions.

## 2. Distinguishing Text Streaming, Tool-Call Streaming, and Business Progress

Spring AI exposes different observable streams:

| Stream | Source | Suitable for UI display? |
| --- | --- | --- |
| Answer text | `chatClient.prompt().stream().content()` | Text chunks shown to the user |
| Full model chunks | `.stream().chatResponse()` | Metadata and message parts when needed |
| Partial tool-call deltas | Partial `ToolCallPart` in model response | Signals the model is *composing* a tool call; not execution |
| Tool start / end | Emitted by app from callback/service | Confirmed business progress |
| HTTP/DB progress | Instrumented business adapter | Emit only meaningful, non-sensitive milestones |

In Spring AI 2.1.0, a partial `ToolCallPart` only holds partial arguments as the model generates them; `AssistantMessage.hasToolCalls()` and `getToolCalls()` do **not** treat partials as complete tool calls. `ToolCallingManager` must not execute a call merely because a partial delta arrived. Some providers do not emit partials or emit them differently, so the UI **must not depend** on them to know whether a callback actually ran.

Important: `.stream().content()` provides text deltas only, without `TOOL_STARTED` or `TOOL_COMPLETED` events. If you want business progress, the application must emit it separately from callbacks, advisors, or services; do not infer "looking up" simply because the model emitted a fragment of a tool name.

## 3. Implementation Architecture

```mermaid
flowchart TD
    U[UI: submit question] --> P[POST /assistant/stream]
    P --> R[RunRegistry: runId + actor + tenant]
    R --> X[SSE Flux: STARTED + progress + answer chunks]
    P --> C[ChatClient.stream]
    C --> M[ToolCallingAdvisor: model rounds]
    M --> T[@Tool: lookup_order]
    T --> A[Authorization + cancellation token]
    A --> G[Order service / HTTP API]
    G --> T
    T --> E[ProgressReporter: TOOL_COMPLETED]
    E --> X
    M --> X
    X --> UI[UI: render progress/text]

    UI -->|Stop button| STOP[POST /assistant/runs/id/cancel]
    STOP --> R
    R --> Z[CancellationToken + Disposable]
    Z --> C
    Z --> T
```

Each component has a distinct responsibility:

- **Controller:** authenticates the user, receives the question, serves SSE, and exposes the cancel endpoint.
- **RunRegistry:** maps `runId` to actor/tenant, state, token, and subscription; manages lifetime.
- **CancellationToken:** cooperative cancellation signal for callbacks and services.
- **ProgressReporter:** emits safe progress milestones; never emits raw arguments or sensitive results.
- **ChatClient:** streams text and manages the tool loop via `ToolCallingAdvisor`.
- **Domain service:** checks resource permissions and enforces deadlines/timeouts.

Each run owns its own state. Never store `currentRun` or `currentCancellationToken` in a singleton `@Tool` bean because multiple users can call it concurrently.

## 4. Choosing the Protocol: SSE Plus a Cancel Endpoint

Spring WebFlux can return `Flux<ServerSentEvent<T>>` over a `text/event-stream` response. SSE fits **server → client** streams of text and short status events. The Stop button is a **client → server** action, so it uses an additional HTTP POST.

Endpoint design:

| Endpoint | Method | Purpose |
| --- | --- | --- |
| `/api/assistant/stream` | POST | Send question in body, receive SSE |
| `/api/assistant/runs/{runId}/cancel` | POST | Request cancellation of a run owned by the current user |
| `/api/assistant/runs/{runId}` | GET, optional | Inspect final state if SSE connection already closed |

Do not put question text, access tokens, or sensitive data into URL query strings to keep them out of proxy logs, browser history, and metrics. Native `EventSource` only supports HTTP GET cleanly; to POST a JSON body, use `fetch` with an SSE parser or an appropriate library.

### A structured SSE event

```json
{
  "runId": "53fd6c0b-2baf-4c03-a983-5bd22a253bc3",
  "type": "TOOL_STARTED",
  "message": "Looking up order"
}
```

Restrict the `type` set:

| Event type | When emitted | Displayed data |
| --- | --- | --- |
| `STARTED` | Server registers run, prepares model call | Run ID and generic description |
| `TOOL_STARTED` | Real callback starts and prepares to query | Controlled task label |
| `TOOL_COMPLETED` | Callback receives/validates result | "Data received" |
| `ANSWER_DELTA` | Text chunk arrives from model | Valid text for the user |
| `COMPLETED` | Whole run truly finished and was accepted | Excludes raw tool results |
| `CANCEL_REQUESTED` | Server accepted stop request | Not yet proof downstream stopped |
| `STREAM_STOPPED` | Reactive output stopped | Does not imply side effects rolled back |
| `ERROR` | Safe, categorized error | Error code, short notice |

Do not invent an arbitrary `percentComplete` value (like 80%) when you do not actually know how much work remains. When models/providers give no measurable progress, **stage-based indicators** are more honest than a fake percentage bar.

## 5. Initializing the Model and Tool Loop

Spring AI 2.1.0 automatically registers `ToolCallingAdvisor` with `ChatClient` under normal configuration. This advisor supports both `call()` and `stream()`, executing tools via `ToolCallingManager` and sending tool results back to the model for the next round.

Configuration example:

```java
@Configuration(proxyBeanMethods = false)
class AssistantConfiguration {

    @Bean
    ChatClient assistantChatClient(ChatModel chatModel) {
        return ChatClient.builder(chatModel).build();
    }
}
```

Do not add a second `ToolCallingAdvisor` just to "enable streaming"; the default configuration already includes the tool loop. If you need to observe model/tool-call chunks **inside** the loop, add a regular `StreamAdvisor` with an order higher than `ToolCallingAdvisor.DEFAULT_ORDER` (default `Ordered.HIGHEST_PRECEDENCE + 300`). For instance, `+400` sees each turn, but it must **not** become a second `ToolAdvisor`.

When streaming, never call `block()` on the Netty event loop to wait for models or services. Tool execution via Spring AI can still use imperative/blocking callbacks; schedule potentially blocking work on an appropriate scheduler and apply timeouts/deadlines.

## 6. DTOs for Requests and Events

```java
public record AskRequest(String question) {
}

public record RunEvent(
        UUID runId,
        String type,
        String message) {
}

public record CancelReceipt(
        UUID runId,
        String status) {
}

public record Actor(
        UUID actorId,
        UUID tenantId) {
}
```

This is an application-defined contract. Cap `question` size in the controller/service (e.g., character and token limits) before allocating a run. The server must resolve `Actor` from the authenticated principal; never allow the request body to supply `actorId`, `tenantId`, or `userConfirmed=true`.

`ANSWER_DELTA` events may carry real text returned to the user; unlike logs/metrics, SSE delivers content to the authenticated caller. Apply the same data/authorization policies as standard responses.

## 7. Run States and What "Cancel" Means

Pick a state machine that does not equate stream interruption with rollback:

```mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING: start
    QUEUED --> CANCEL_REQUESTED: cancelled before start
    RUNNING --> SUCCEEDED: model + tools completed
    RUNNING --> FAILED: error
    RUNNING --> CANCEL_REQUESTED: user cancelled
    CANCEL_REQUESTED --> STREAM_STOPPED: stream stopped
    CANCEL_REQUESTED --> FAILED: ended with verified error
    SUCCEEDED --> [*]
    FAILED --> [*]
    STREAM_STOPPED --> [*]
```

States:

- `QUEUED`: run created but not yet started.
- `RUNNING`: model/tool loop active.
- `CANCEL_REQUESTED`: server received cancel signal and is requesting shutdown.
- `STREAM_STOPPED`: subscription stopped; **blocking callbacks or external API calls may still be in flight**.
- `SUCCEEDED`: complete result obtained without being cancelled before completion.
- `FAILED`: classified technical or business failure.

If an application performs side effects, introduce a dedicated state like `OUTCOME_UNKNOWN` when cancelled or timed out after dispatching a write request. Never report `CANCELLED_AND_ROLLED_BACK` without verified proof that the transaction rolled back.

Race rule: if `SUCCEEDED` settles before the cancel request arrives, cancel returns `ALREADY_FINISHED`; if cancel wins the race, callbacks must never overwrite state to `SUCCEEDED` just because a result finished arriving.

## 8. Cooperative CancellationToken

A simple token:

```java
public final class CancellationToken {

    private final AtomicBoolean cancelled = new AtomicBoolean(false);

    public void requestCancel() {
        cancelled.set(true);
    }

    public boolean isCancelled() {
        return cancelled.get();
    }

    public void checkNotCancelled() {
        if (cancelled.get()) {
            throw new CancellationException("Run cancellation requested");
        }
    }
}
```

The token only tells application code to stop at **safe checkpoints**. It does not interrupt arbitrary threads, close active JDBC connections or HTTP calls on its own, or undo side effects.

Place `checkNotCancelled()` at these points:

1. Before calling the model or downstream services.
2. Before querying or mutating resources.
3. After an HTTP/DB call returns and before using its result.
4. Before writing output to session/memory or emitting completion.
5. Periodically inside loops processing multiple items.

Avoid busy-spinning or tight polling; place checks near meaningful work boundaries.

## 9. RunHandle Holding State, Token, and Subscription per Run

Below is a state machine skeleton handling cancel–complete races via CAS. The registry does not treat a run ID as proof of ownership; permissions are checked in the cancel method.

```java
public enum RunState {
    QUEUED,
    RUNNING,
    CANCEL_REQUESTED,
    STREAM_STOPPED,
    SUCCEEDED,
    FAILED
}

public final class RunHandle {

    private final UUID id = UUID.randomUUID();
    private final Actor owner;
    private final CancellationToken token = new CancellationToken();
    private final AtomicReference<RunState> state =
            new AtomicReference<>(RunState.QUEUED);
    private final AtomicReference<Disposable> subscription =
            new AtomicReference<>();

    public RunHandle(Actor owner) {
        this.owner = owner;
    }

    public UUID id() {
        return id;
    }

    public Actor owner() {
        return owner;
    }

    public CancellationToken token() {
        return token;
    }

    public RunState state() {
        return state.get();
    }

    public boolean start() {
        return state.compareAndSet(RunState.QUEUED, RunState.RUNNING);
    }

    public boolean complete() {
        return state.compareAndSet(RunState.RUNNING, RunState.SUCCEEDED);
    }

    public boolean fail() {
        return state.compareAndSet(RunState.RUNNING, RunState.FAILED);
    }

    public void markStreamStopped() {
        state.compareAndSet(
                RunState.CANCEL_REQUESTED, RunState.STREAM_STOPPED);
    }

    public RunState requestCancel() {
        for (;;) {
            RunState previous = state.get();

            if (previous == RunState.SUCCEEDED
                    || previous == RunState.FAILED
                    || previous == RunState.STREAM_STOPPED
                    || previous == RunState.CANCEL_REQUESTED) {
                return previous;
            }

            if (state.compareAndSet(
                    previous, RunState.CANCEL_REQUESTED)) {

                token.requestCancel();

                Disposable upstream = subscription.get();
                if (upstream != null) {
                    upstream.dispose();
                }
                return RunState.CANCEL_REQUESTED;
            }
        }
    }

    public void attachSubscription(Disposable upstream) {
        if (!subscription.compareAndSet(null, upstream)) {
            upstream.dispose();
            throw new IllegalStateException("Subscription already attached");
        }

        // Cancel may arrive before subscribe() returns Disposable.
        if (token.isCancelled()) {
            upstream.dispose();
        }
    }
}
```

Terminal states reflect the **run/stream** state, not a guarantee about external side effects. `AtomicReference` prevents reporting a false `SUCCEEDED` after `CANCEL_REQUESTED` was recorded, though you must still verify actual state in external systems whenever write operations were dispatched.

The registry can use `ConcurrentHashMap<UUID, RunHandle>` or an equivalent store, with one handle per request. In production, the registry needs **TTLs, active-run limits per user, subscription cleanup, and policies against parallel runs on the same session**. In multi-instance deployments, an in-memory map only sees runs on one instance: use sticky session routing or coordinate cancellation via a distributed store/message bus.

## 10. ToolContext Passes the Run Handle from Server to Callback

Never pass cancellation tokens, actors, or tenants via model arguments. `ToolContext` is attached by the application per request and excluded from the JSON Schema shown to the model.

```java
public interface ProgressReporter {
    void publish(String eventType, String safeMessage);
}

public final class RunContextKeys {
    public static final String RUN = "runHandle";
    public static final String REPORTER = "progressReporter";

    private RunContextKeys() {}
}
```

When starting the model stream:

```java
chatClient.prompt()
        .user(question)
        .tools(orderTools)
        .toolContext(Map.of(
                RunContextKeys.RUN, runHandle,
                RunContextKeys.REPORTER, reporter))
        .stream()
        .content();
```

Never log the entire `ToolContext`. The handle may contain internal state, actor IDs, or references; the reporter may hold SSE output handles. These objects are implementation details, not meant for the model or logs.

## 11. @Tool Emitting Events at Business Boundaries

Read-only order lookup tool:

```java
@Component
public class OrderTools {

    private final OrderQueryService queryService;
    private final OrderAccessPolicy accessPolicy;

    public OrderTools(
            OrderQueryService queryService,
            OrderAccessPolicy accessPolicy) {
        this.queryService = queryService;
        this.accessPolicy = accessPolicy;
    }

    @Tool(
        name = "lookup_order",
        description = "Looks up the status of an order by code. "
                + "Read-only and does not modify data."
    )
    public OrderSummary lookupOrder(
            @ToolParam(description = "User-provided order code")
            String orderId,
            ToolContext toolContext) {

        RunHandle run = (RunHandle) toolContext.getContext()
                .get(RunContextKeys.RUN);

        ProgressReporter reporter = (ProgressReporter) toolContext
                .getContext().get(RunContextKeys.REPORTER);

        if (run == null || reporter == null) {
            throw new IllegalStateException("Missing trusted tool context");
        }

        run.token().checkNotCancelled();

        // Check permissions before reading the order or calling external APIs.
        accessPolicy.requireCanReadOrder(run.owner(), orderId);
        run.token().checkNotCancelled();

        reporter.publish("TOOL_STARTED", "Looking up order");

        try {
            OrderSummary summary = queryService.findSummary(
                    run.owner().tenantId(), orderId);

            run.token().checkNotCancelled();
            reporter.publish("TOOL_COMPLETED", "Order data received");
            return summary;
        }
        catch (CancellationException cancelled) {
            // Never turn cancellation into a successful result.
            throw cancelled;
        }
        catch (RuntimeException failure) {
            reporter.publish("TOOL_FAILED", "Failed to look up order");
            throw failure;
        }
    }
}
```

`OrderSummary` is a minimal DTO produced by the service. The tool does not send `orderId`, emails, raw SQL, raw HTTP bodies, or access tokens in progress events. Error messages for SSE and the model must be normalized in the service layer; `TOOL_FAILED` does not automatically replace Spring AI's exception-handling mechanism.

If `queryService.findSummary(...)` is a **blocking** call, the cancellation flag is only checked before and after the call. To shorten stop latency, the adapter needs timeouts and ideally client-level cancellation support. Even after disposing the reactive subscription, an in-flight blocking call may continue running until it hits its timeout or completes.

## 12. Building SSE and Merging Callback Events into One Stream

One way to structure the practice is using `Flux.create(...)` to bridge **callback events + text deltas**. It lets asynchronous event emitters call `FluxSink.next(...)`, and WebFlux streams each event to the client.

Illustrative service skeleton (depending on application-defined `RunRegistry` and `SafeErrorClassifier`):

```java
@Service
public class AssistantRunService {

    private final ChatClient chatClient;
    private final OrderTools orderTools;
    private final RunRegistry registry;
    private final SafeErrorClassifier errorClassifier;

    public AssistantRunService(
            ChatClient chatClient,
            OrderTools orderTools,
            RunRegistry registry,
            SafeErrorClassifier errorClassifier) {
        this.chatClient = chatClient;
        this.orderTools = orderTools;
        this.registry = registry;
        this.errorClassifier = errorClassifier;
    }

    public Flux<RunEvent> stream(Actor actor, String question) {

        return Flux.create(sink -> {
            RunHandle run = registry.create(actor);

            // When caller disconnects/errors: request cancel if not yet terminal.
            sink.onDispose(run::requestCancel);

            if (!run.start()) {
                sink.complete();
                return;
            }

            sink.next(event(run, "STARTED", "Request accepted"));

            ProgressReporter reporter = (type, message) -> {
                if (!run.token().isCancelled() && !sink.isCancelled()) {
                    sink.next(event(run, type, message));
                }
            };

            Disposable upstream = chatClient.prompt()
                    .user(question)
                    .tools(orderTools)
                    .toolContext(Map.of(
                            RunContextKeys.RUN, run,
                            RunContextKeys.REPORTER, reporter))
                    .stream()
                    .content()
                    .subscribeOn(Schedulers.boundedElastic())
                    .doFinally(signal -> {
                        if (signal == SignalType.CANCEL) {
                            run.markStreamStopped();
                        }
                    })
                    .subscribe(
                            text -> {
                                if (!text.isBlank()
                                        && !run.token().isCancelled()
                                        && !sink.isCancelled()) {
                                    sink.next(event(
                                            run, "ANSWER_DELTA", text));
                                }
                            },
                            error -> {
                                if (run.token().isCancelled()) {
                                    run.markStreamStopped();
                                }
                                else if (run.fail()) {
                                    sink.next(event(
                                            run, "ERROR",
                                            errorClassifier.safeCode(error)));
                                }
                                sink.complete();
                            },
                            () -> {
                                if (run.complete()) {
                                    sink.next(event(
                                            run, "COMPLETED", "Completed"));
                                }
                                else {
                                    run.markStreamStopped();
                                }
                                sink.complete();
                            });

            run.attachSubscription(upstream);
        }, FluxSink.OverflowStrategy.ERROR);
    }

    private RunEvent event(
            RunHandle run, String type, String message) {

        return new RunEvent(run.id(), type, message);
    }

    public CancelReceipt cancel(UUID runId, Actor actor) {
        RunHandle run = registry.requireOwned(runId, actor);
        RunState state = run.requestCancel();
        return new CancelReceipt(runId, state.name());
    }
}
```

Notes on this illustrative skeleton:

- `Flux.create` bridges imperative callbacks and the reactive stream; `FluxSink.OverflowStrategy.ERROR` is chosen to **fail** when downstream falls behind rather than buffering unboundedly. Production needs caps on total events, text size, active runs, and overflow monitoring.
- `subscribeOn(Schedulers.boundedElastic())` keeps potentially blocking subscribe-time work off the Netty event loop. It does not magically turn blocking operations inside callbacks into non-blocking I/O.
- `onDispose` also runs when the stream completes or errors, not only on client disconnect. `RunHandle.requestCancel()` protects terminal states so calling it on `SUCCEEDED`/`FAILED` does not flip them to cancelled.
- `COMPLETED` is emitted only if `run.complete()` wins the race against cancellation. If cancellation wins, no false success is emitted.
- Model streaming, callbacks, and HTTP clients each have their own cancellation semantics. `upstream.dispose()` sends a cancel signal down the reactive chain; it **does not guarantee** all downstream blocking work has halted.
- When `FluxSink` closes due to overflow or error, cleanup must run; the application should store terminal outcomes and expire registry entries by TTL. Do not delete the run immediately before the client can query final status.
- Production code needs a **single terminal signal**, error classifier, limits, and retry-safe publisher so HTTP client reconnects do not spawn duplicate runs.

`RunRegistry.create` should reject run creation if the actor exceeds concurrency quotas. `requireOwned` must verify both the authenticated actor and tenant. `SafeErrorClassifier.safeCode` should return only finite codes like `UPSTREAM_TIMEOUT`, `TOOL_UNAVAILABLE`, or `INTERNAL_ERROR`, never raw exceptions.

## 13. WebFlux Controller Returning Server-Sent Events

```java
@RestController
@RequestMapping("/api/assistant")
public class AssistantController {

    private final AssistantRunService runs;
    private final ActorResolver actors;

    public AssistantController(
            AssistantRunService runs,
            ActorResolver actors) {
        this.runs = runs;
        this.actors = actors;
    }

    @PostMapping(
        path = "/stream",
        produces = MediaType.TEXT_EVENT_STREAM_VALUE
    )
    public Flux<ServerSentEvent<RunEvent>> stream(
            @RequestBody AskRequest request,
            Authentication authentication) {

        Actor actor = actors.requireAuthenticated(authentication);
        validateQuestion(request.question());

        return runs.stream(actor, request.question())
                .map(event -> ServerSentEvent.<RunEvent>builder(event)
                        .event(event.type())
                        .build());
    }

    @PostMapping(path = "/runs/{runId}/cancel")
    public CancelReceipt cancel(
            @PathVariable UUID runId,
            Authentication authentication) {

        Actor actor = actors.requireAuthenticated(authentication);
        return runs.cancel(runId, actor);
    }

    private void validateQuestion(String question) {
        if (question == null
                || question.isBlank()
                || question.length() > 4_000) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Invalid question");
        }
    }
}
```

In a pure WebFlux app, `RunRegistry` and `cancel` checks must be very fast and never run blocking JDBC/HTTP calls directly on the event loop. If a repository uses blocking JDBC or secret services, offload that work onto a suitable scheduler. Spring WebFlux supports reactive controllers returning `Flux<ServerSentEvent<?>>` and flushing events incrementally.

Ensure HTTPS, session/cookie or bearer authentication, and CSRF protection tailored to your client type and origin policy. The cancel endpoint must be idempotent: clicking Stop multiple times causes no extra effects; for runs not owned by the current actor, return 404/403 per your policy to avoid leaking ID existence.

## 14. Client Side: Reading SSE from POST and the Stop Button

Native `EventSource` uses GET; here we use a `fetch` POST with a streaming SSE parser. Example using `@microsoft/fetch-event-source` (installed via npm in the frontend project; this is not a Spring AI dependency):

```javascript
import { fetchEventSource } from "@microsoft/fetch-event-source";

let activeRunId = null;
let controller = null;

async function ask(question) {
  activeRunId = null;
  controller = new AbortController();

  await fetchEventSource("/api/assistant/stream", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question }),
    signal: controller.signal,

    async onopen(response) {
      if (!response.ok) {
        throw new Error("Could not open assistant stream");
      }
    },

    onmessage(message) {
      const event = JSON.parse(message.data);

      if (event.type === "STARTED") {
        activeRunId = event.runId;
        showStatus("Started");
      }
      else if (event.type === "TOOL_STARTED") {
        showStatus(event.message);
      }
      else if (event.type === "TOOL_COMPLETED") {
        showStatus(event.message);
      }
      else if (event.type === "ANSWER_DELTA") {
        appendAnswerText(event.message);
      }
      else if (event.type === "COMPLETED") {
        showStatus("Completed");
      }
      else if (event.type === "ERROR") {
        showStatus("Could not complete request");
      }
    },

    onerror(error) {
      // Do not automatically reconnect/replay POST to create a new run.
      throw error;
    }
  });
}

async function stop() {
  const runId = activeRunId;

  // Send cancellation request to the server if runId has been received.
  if (runId) {
    try {
      await fetch(
        "/api/assistant/runs/" + encodeURIComponent(runId) + "/cancel",
        { method: "POST" }
      );
    }
    catch (error) {
      // Server may not have received cancel yet; transport abort is still useful.
      showStatus("Display stopped; server state unconfirmed");
    }
  }

  // Abort the browser stream to avoid receiving further text.
  if (controller) {
    controller.abort();
  }
}
```

When the frontend uses cookie-based auth, configure CSRF tokens per policy; with bearer tokens, never embed tokens in event payloads or logs. SSE libraries often auto-reconnect on errors, so disable unintended replays on run-starting POST requests; throwing inside `onerror` stops automatic retries.

In real UX, the Stop button should prioritize halting UI rendering immediately and sending the cancel request asynchronously. If the `cancel` endpoint responds slowly, do not force the user to wait before stopping the UI; display **"Stop requested"** and optionally poll run status afterward. The snippet puts the two actions sequentially for clarity, not to mandate waiting for the cancel HTTP call before aborting.

## 15. How Browser, Flux, and Callback Cancellation Differ

These layers have distinct contracts:

| Layer | Action | Actual guarantee |
| --- | --- | --- |
| Browser | `AbortController.abort()` | Aborts client fetch/reader and stops receiving SSE from that request |
| Reactor subscription | `Disposable.dispose()` or downstream cancel | Sends cancellation signal up the publisher chain |
| Application callback | `CancellationToken.checkNotCancelled()` | Stops cooperatively at token check points |
| HTTP/DB adapter | Timeouts or client cancellation APIs | Attempts to terminate I/O if supported by the library |
| External service | Status APIs / idempotency / compensation | Required to verify the true outcome of external work |

You cannot assume `Flux.cancel()` immediately interrupts every running Java method. Spring AI's `ToolCallingManager` executes Java callbacks imperatively; blocking sections may not inspect the token. If a tool already sent a write command accepted by a partner system, stopping the caller's stream does not undo that command.

In this read-only capstone, you can cancel waiting and discard results once the token is cancelled. With write tools, you need **confirmation, idempotency keys, transaction status checks, and compensation policies**; when the outcome is unknown, display "Processing status unknown" rather than "Rolled back".

## 16. Reactor doFinally, doOnCancel, and Cleanup

Reactor provides `doFinally(SignalType)` to observe whether a stream ended via `ON_COMPLETE`, `ON_ERROR`, or `CANCEL`. Example:

```java
Flux<String> observed = chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .doOnCancel(token::requestCancel)
        .doFinally(signal -> {
            if (signal == SignalType.CANCEL) {
                meterRegistry.counter(
                        "app.ai.stream.terminations",
                        "outcome", "cancelled"
                ).increment();
            }
        });
```

Use only low-cardinality enum-style metric labels. Never use `runId`, actor ID, tenant ID, prompts, or raw tool arguments as metric tags.

`doFinally` must not contain blocking code or long I/O; use it to trigger safe cleanup and emit brief telemetry. For subscription-scoped resources, Reactor offers `Flux.using(...)`/`usingWhen(...)` to ensure cleanup even on cancel.

Note: cancellation from an endpoint can deliver `CANCEL` to the upstream publisher while the client-facing SSE output completes or closes at a different layer. Record **both the cancellation reason in the registry** and **pipeline signals**, rather than guessing execution state from a single signal alone.

## 17. "Model Selecting Tool" Progress and Loop-Observing Advisors

To show progress earlier than `TOOL_STARTED`, you can add a regular `StreamAdvisor` **inside** `ToolCallingAdvisor` with order `Ordered.HIGHEST_PRECEDENCE + 400`:

```java
public final class ToolPlanningObserver implements StreamAdvisor {

    private final ToolPlanAuditSink audit;

    public ToolPlanningObserver(ToolPlanAuditSink audit) {
        this.audit = audit;
    }

    @Override
    public String getName() {
        return "ToolPlanningObserver";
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
                .doOnNext(chunk -> audit.observeSafeParts(
                        request.context(), chunk));
    }
}
```

`ToolPlanAuditSink.observeSafeParts` is an application helper: it reads only complete/partial message parts exposed by the framework and emits only allowlisted tool names, **never** forwarding raw `ToolCallPart.arguments` to the UI. This advisor only observes and must not implement a second `ToolAdvisor` marker. Register it on `ChatClient` to preserve the standard loop.

Do not blindly forward raw model chunks as UI messages: that can expose reasoning parts, raw arguments, or unverified text. Progress stating "model is preparing a tool call" also **does not mean the callback ran**; only `TOOL_STARTED` emitted from the callback proves execution.

## 18. Backpressure and Preventing Out-of-Memory Issues

An SSE client may read slowly or drop off the network while the model and tools keep emitting events. Without bounds, buffers can grow without limit.

Minimum policy:

- Cap sizes of text deltas/events, total event counts, and total bytes per run.
- Cap concurrent active runs per actor and system-wide.
- Use bounded buffers; when exceeded, fail cleanly and trigger upstream cancellation.
- Never silently drop critical terminal events while assuming the client received everything.
- Never stuff raw tool results into the event queue "just for debugging."
- Coalesce repetitive status updates or unnecessary heartbeats.
- Enforce model/tool/HTTP deadlines and maximum tool-calling rounds.

`FluxSink.OverflowStrategy.ERROR` in the example prefers failing cleanly over unbounded memory growth. For production systems needing durable delivery, use bounded queues and an ACK/deduplicated store/replay design; **never** treat a transient SSE stream as a durable message queue.

## 19. Cancellation on Disconnect vs. User Stop Button

You must make an explicit policy choice:

**Option A — cancel-on-disconnect (this lesson):** when the browser closes the stream, `FluxSink.onDispose` requests cancellation. Fits fast, read-only tasks that can be safely abandoned.

**Option B — detached background job:** the UI closes the stream while the job keeps running on the server; the user can reopen the page and track it by run ID. In that case, **do not** use `onDispose` to cancel the job; build an independent lifecycle/queue and a `GET status/events` endpoint supporting replay/Last-Event-ID.

Do not mix the two options carelessly. If the user clicks Stop for a background job, the cancel endpoint must verify owner/tenant and trigger cancellation; closing SSE alone only disconnects one subscriber.

For this lesson, a disconnect is treated as a request to stop display and remaining read work, without guaranteeing rollback of any externally dispatched requests.

## 20. Duplicate Cancellations and Race Conditions

Scenarios to test:

| Scenario | Rule |
| --- | --- |
| Stop clicked twice | Second call receives current state, creates no second cancellation |
| Stop before subscription attaches | Token already cancelled; `attachSubscription` disposes new subscription |
| Stop races with model completion | CAS lets only one side win; never emit both COMPLETED and cancelled success |
| Stop after `SUCCEEDED` | Returns `SUCCEEDED`/`ALREADY_FINISHED`; never flips to cancelled |
| Tool finishes after token cancelled | Callback does not return result as success; does not emit COMPLETED |
| Server error coincides with cancel | State machine honors first settled outcome, never overwrites |
| Slow non-cooperative tool | Records `CANCEL_REQUESTED/STREAM_STOPPED`, warns that in-flight work may remain |
| Accidental client reconnect | Spawns no extra runs/side effects unless explicitly requested |
| Multiple UI tabs | Each run has its own owner and lifecycle; cancellation is authorized |

Even with CAS, **the order events arrive at the UI** may differ from execution order if multiple producers emit concurrently. For strict ordering/replay, assign a server-generated sequence ID **at the serialized event-write point** backed by a bounded store. Never let the frontend infer final status from timestamps or free-form text messages.

## 21. Session Memory and Mid-Tool Cancellation

In Spring AI 2.1.0, `ToolCallingAdvisor` maintains history across model rounds. When using session memory, inspect what gets persisted before a stream cancels.

A run can cancel after the model emits a tool call but before the callback returns a result. Left unmanaged, persisted history may hold an **unanswered tool call**, causing errors or misinterpretation on the next turn.

Rules:

1. Never mark `COMPLETED` in the session just because the model started streaming.
2. Mark the run cancelled and persist separate audit status.
3. Never fabricate a successful `ToolResponseMessage` for a callback that did not finish.
4. Handle unanswered tool calls using the session/tool-loop mechanism verified for your exact version.
5. Disallow concurrent turns in the same session if the session store lacks coordination.
6. For side-effecting tools, verify real service state before resuming or retrying after cancellation.

Spring AI 2.1 Session Memory handles open/unanswered tool calls when starting a new turn, yet the application must still serialize calls per session and never treat it as a rollback guarantee for work already dispatched externally.

## 22. Permissions, Privacy, and Prompt Injection in Progress Events

UI progress is also a data channel and must be protected:

- Never put raw `ToolContext`, credentials, emails, customer IDs, or full tool results into `TOOL_STARTED`.
- Never trust event names, message text, or "percentages" proposed by the model or external APIs.
- Emit only fixed, application-owned progress messages; if displaying external text, treat it as untrusted data.
- Never let the client pass `tenantId` or `actorId` in the cancel request to self-authorize.
- Never let the frontend send arbitrary tool names for the server to run.
- Prevent XSS: when rendering `ANSWER_DELTA`, use safe text rendering or sanitization, never raw `innerHTML`.
- Protect SSE with HTTPS and the same authorization controls as other APIs.
- Record metrics by tool category/outcome, never using run ID or order ID as labels.

Tool results may contain prompt injection, yet they must never turn into commands that trigger cancellation, spawn new tools, or escalate permissions. Both the Stop button and tool authorization belong to application policy, not model decisions.

## 23. Observing Latency and Cancellation Outcomes

Track:

| Suggested application metric | Meaning |
| --- | --- |
| `app.ai.run.started` | Runs started by category |
| `app.ai.run.completed` | Runs completed |
| `app.ai.run.cancel.requested` | Accepted cancellation requests |
| `app.ai.run.stream.stopped` | Reactive streams stopped after cancellation |
| `app.ai.run.failed` | Failed runs |
| `app.ai.run.duration` | End-to-end duration by outcome |
| `app.ai.tool.duration` | Callback duration and tool category |
| `app.ai.cancel.latency` | Time from cancel request to stream stop |
| `app.ai.run.active` | Currently active runs |
| `app.ai.sse.overflow` | Slow-client buffer overflows |

These are **application-defined** metric names, not Spring AI built-ins. Spring AI provides `spring.ai.chat.client`, `gen_ai.client.operation`, and `spring.ai.tool` observations for tracing model rounds and tool executions.

Never use `runId`, `actorId`, prompts, or raw results as metric labels. In ACL-protected audit logs, retain run IDs and policy outcomes for investigating races. A run whose cancellation was requested while its pipeline is still executing should appear in **both** `cancel.requested` and `active` until it reaches a terminal state.

## 24. Testing with Reactor StepVerifier

You do not need a live model to test Reactor cancellation contracts.

```java
@Test
void downstreamCancellationTriggersCleanup() {
    AtomicBoolean cancelled = new AtomicBoolean(false);

    Flux<String> stream = Flux.create(sink -> {
        sink.onCancel(() -> cancelled.set(true));
        sink.next("STARTED");
        // Not completed yet; wait for client cancel.
    });

    StepVerifier.create(stream)
            .expectNext("STARTED")
            .thenCancel()
            .verify();

    assertThat(cancelled).isTrue();
}
```

This test verifies the **Reactor cancel signal**, not that an HTTP request or business callback stopped. Therefore, add integration tests as well.

State-machine test:

```java
@Test
void completionCannotWinAfterCancellationWasAccepted() {
    Actor actor = new Actor(
            UUID.fromString("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"),
            UUID.fromString("bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"));

    RunHandle run = new RunHandle(actor);

    assertThat(run.start()).isTrue();
    assertThat(run.requestCancel())
            .isEqualTo(RunState.CANCEL_REQUESTED);

    assertThat(run.complete()).isFalse();
    assertThat(run.state())
            .isEqualTo(RunState.CANCEL_REQUESTED);
}
```

And a test after run completion:

```java
@Test
void cancellingFinishedRunDoesNotChangeSuccess() {
    RunHandle run = new RunHandle(testActor());

    assertThat(run.start()).isTrue();
    assertThat(run.complete()).isTrue();

    assertThat(run.requestCancel()).isEqualTo(RunState.SUCCEEDED);
    assertThat(run.state()).isEqualTo(RunState.SUCCEEDED);
}
```

`testActor()` is a test fixture. For `AssistantRunService`, wire a fake `ChatModel` and fake `OrderTools` (with no side effects) to build a pipeline controllable with latches/schedulers, then test mid-step cancellation.

## 25. Integration Test Matrix for the Capstone

| Scenario | Expectation |
| --- | --- |
| Model emits text without calling tools | `STARTED → ANSWER_DELTA → COMPLETED` |
| Model calls one read-only tool | Emits `TOOL_STARTED`, `TOOL_COMPLETED`, then answer |
| Model calls multiple tools | Keeps run IDs straight and preserves key event order |
| Model emits partial `ToolCallPart` | Does not run callback while arguments are incomplete |
| User cancels right after STARTED | No false success emitted; token/Disposable signaled |
| User cancels while HTTP is waiting | Stream stops; downstream cooperates/times out; no false rollback claim |
| User cancels after completed | Receives "already finished"; state unchanged |
| User clicks Stop twice | Idempotent, no secondary errors |
| Tenant B user cancels tenant A run | Rejected, run A unchanged |
| Browser disconnects abruptly | `onDispose` triggers cancel-on-disconnect |
| Slow SSE client | Buffer bounded; no OOM |
| Provider timeout or 429 | `ERROR` with safe code, no raw body leaked |
| Tool returns sensitive data | Progress events contain no PII/tokens |
| Prompt injection in tool result | Permissions unchanged, no forged control events |
| Duplicate POST due to reconnect | Does not auto-repeat actions |
| Two concurrent runs | No mixing of tokens/progress across users |
| Session has unanswered tool calls | Next turn uses no fake data or corrupted state |

Disconnect tests should use `WebTestClient` or a test HTTP server to actually open SSE, read `STARTED`, disconnect the client, and assert registry state. Blocking-callback tests should use latches and bounded timeouts rather than relying solely on long sleeps.

## 26. Step-by-Step Implementation Exercise

1. Create `ChatClient` with standard tool calling and one read-only order-lookup `@Tool`.
2. Write `AskRequest`, `RunEvent`, and `CancelReceipt`; initially emit only `STARTED`, `ANSWER_DELTA`, and `COMPLETED`.
3. Build the POST SSE endpoint and a fetch-based SSE parser in the UI.
4. Add `CancellationToken` and the CAS-backed state machine.
5. Build the registry with ownership/tenant checks and the cancel endpoint.
6. Pass `RunHandle` and `ProgressReporter` via `ToolContext`.
7. Emit `TOOL_STARTED`/`TOOL_COMPLETED` from validated callbacks after checking data.
8. Cancel the reactive subscription via `Disposable` and check the token before/after service calls.
9. Normalize `ERROR`, timeouts, and prevent emitting `COMPLETED` when cancel wins.
10. Bound buffering, run lifetime, active requests, and event sizes.
11. Add metrics/tracing and safe auditing.
12. Run the test matrix, fix races, and deploy to production only after meeting quality and security bars.

### Extension scenarios

- Add a `get_shipping_status` tool to test two independent callbacks.
- Add `ToolPlanningObserver` inside the loop to display "model is preparing lookup" without exposing arguments.
- Add a status endpoint so the UI can verify server state after aborting.
- Try a detached background job and explain why `onDispose` must not cancel the job in that mode.
- With side-effecting tools, implement confirmation/idempotency and `OUTCOME_UNKNOWN` rather than treating cancel as rollback.

## 27. Final Acceptance Checklist

- [ ] SSE protocol defines stable event types distinguishing STARTED/TOOL/ANSWER/ERROR/COMPLETED.
- [ ] Every run has a server-issued ID; the cancel endpoint checks actor and tenant.
- [ ] UI never renders raw tool-call arguments or sensitive results as progress.
- [ ] `.stream().content()` handles text; business progress is emitted separately.
- [ ] Partial tool-call deltas are never executed or treated as completed callbacks.
- [ ] Cancellation tokens are per-run, never stored in shared mutable singleton state.
- [ ] `Disposable.dispose()` and `onDispose` are properly wired to cancel-on-disconnect.
- [ ] Callbacks check the token before and after service calls; HTTP/DB calls have independent timeouts.
- [ ] Cancel–complete races never produce two terminal outcomes.
- [ ] Stop after completion and repeated Stop clicks are idempotent.
- [ ] Stream cancellation is never described as rolling back side effects.
- [ ] SSE enforces backpressure, time, and resource limits.
- [ ] Session/memory never records fake successful tool results when a run is cancelled.
- [ ] Provider errors, tenant isolation, prompt injection, and zero data leakage are tested.
- [ ] Metrics cover latency, cancel requested, stream stopped, and active runs.
- [ ] Plans exist for TTL cleanup, multi-instance routing, and restart behavior.

## Key Takeaways

- **Answer streaming** and **tool progress streaming** are two separate event sources.
- `ChatClient.stream().content()` returns text deltas; `ToolCallingAdvisor` handles the tool loop, while callbacks/services must emit business progress milestones.
- A partial `ToolCallPart` in Spring AI 2.1.0 is not a complete tool call and must not be executed.
- A Stop button must manage both **client subscription** and **server-owned run/cancellation tokens**.
- `Flux cancel`/`Disposable.dispose()` does not mean blocking Java callbacks have stopped or external operations rolled back.
- Use CAS/state machines to prevent emitting `COMPLETED` after cancellation was accepted.
- Cancellation permission must rest on principal/tenant checks, not simply knowing a run ID.
- Progress events must not leak arguments, `ToolContext`, or raw API outputs; logs and metrics also require redaction.
- A transient SSE stream is not a resumable background-job queue; background work requires a separate design.
- Testing races, disconnects, timeouts, and authorization matters just as much as seeing streaming text in the UI.

## References

- [Spring AI 2.1.0 — Tool Calling and streaming tool-call arguments](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1.0 — ToolCallingAdvisor and observing the tool loop](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1.0 — ChatClient streaming API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI 2.1.0 — Session Memory/ChatClient integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html)
- [Spring WebFlux — Controller return types/SSE](https://docs.spring.io/spring-framework/reference/web/webflux/controller/ann-methods/return-types.html)
- [Project Reactor — doFinally, cancellation, and resource cleanup](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html)
- [Project Reactor — Reference Guide](https://projectreactor.io/docs/core/release/)
- [Spring AI 2.1.0 — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html)

This practice uses standard Spring AI 2.1.0 and Reactor/WebFlux APIs; classes like `RunHandle`, `RunRegistry`, `ActorResolver`, `ProgressReporter`, and `SafeErrorClassifier` are illustrative application designs. In production implementations, verify dependency versions, thread/provider mechanics, authentication/session security, and downstream client cancellation support. **Never claim an external operation stopped or rolled back merely because the user closed the stream.**

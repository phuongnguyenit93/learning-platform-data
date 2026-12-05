# Propagating Errors Before and After Starting the Response

In a streaming endpoint, errors can occur while building the prompt, calling the provider, after the model has emitted several chunks, or when the client disconnects. How you handle them depends on when the error occurs in the HTTP response lifecycle.

The critical dividing point is when the response is **committed**. Before commit, the server can still choose an HTTP status and return a standard error response. After the response is committed, the status and headers have already been sent; the server cannot change them to `4xx` or `5xx`. If using Server-Sent Events (SSE), the application can emit a protocol-defined error event and terminate the stream. If the connection is already broken or the client has disconnected, the server may not be able to send that event.

Spring AI returns streaming results via Reactor `Flux`. Errors from the provider are typically propagated as `onError` signals in the stream. Because the call may execute only upon subscription, a `try/catch` around the statement creating the `Flux` usually cannot catch asynchronous errors. You must handle them using Reactor operators and coordinate with Spring WebFlux's response lifecycle.

After this lesson, you will be able to:

- Distinguish pre-commit errors, post-commit errors, and client disconnect errors.
- Understand how errors propagate through Spring AI's `Flux`.
- Map pre-commit errors to appropriate HTTP statuses.
- Emit a terminal error event over SSE when the response is already committed.
- Distinguish upstream errors from cancellation.
- Design safe retries, timeouts, logging, and result statuses.
- Test both errors before the first chunk and errors after data has already been emitted.

## 1. Lifecycle of a Streaming Response

A streaming request typically goes through these stages:

1. The server receives the request and validates inputs.
2. The application builds the prompt and configures the Spring AI call.
3. Upon subscription, Spring AI calls the provider.
4. The server starts sending the HTTP response and chunks/events.
5. The stream completes, emits an error, or is cancelled.

These stages do not necessarily happen synchronously. With Reactor, the provider call is usually executed upon subscription. Therefore, the code returning `Flux` may finish executing before the request to the provider actually starts.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant W as WebFlux
    participant A as Application
    participant S as Spring AI
    participant P as Provider
    C->>W: HTTP request
    W->>A: Invoke controller
    A->>A: Validate and build prompt
    A->>S: Create Flux
    W->>S: Subscribe
    S->>P: Send model request
    alt Error before response commit
        P-->>S: Error
        S-->>W: onError
        W-->>C: HTTP error status/body
    else Response is committed
        P-->>S: Chunk 1
        S-->>W: onNext
        W-->>C: HTTP headers + chunk
        P-->>S: Later error
        S-->>W: onError
        W-->>C: SSE stream-error event, then close
    end
~~~

The diagram illustrates two typical branches. In practice, the server may commit headers before the first chunk is written, such as when the transport begins flushing the response. Hence, “haven't seen the first chunk” does not mean “response is not committed.”

## 2. Distinguishing Pre-Commit and Post-Commit Errors

`ServerHttpResponse.isCommitted()` indicates whether the response has been committed. This is the proper boundary for deciding how to map errors.

| Timing | HTTP Status/Headers | Appropriate Response Strategy |
|---|---|---|
| Error before creating response | Not committed | Return standard status and error body. |
| Error while calling provider before response commit | Not committed | Translate error into an appropriate exception/status for WebFlux to handle. |
| Error after response is committed | Already sent | Cannot change status; use a streaming protocol error event or close the connection. |
| Client disconnect/cancel | Client connection already closed | Stop processing and release resources; usually cannot send an error event. |

For example, if authenticating the application's API key fails before returning a response, the server can return `401`. If the provider returns a quota error before response commit, the server can map it to `429` or a gateway error per API policy. However, if the SSE response has already committed with status `200` and sent several events, the server cannot change the status to `502`; it must emit an error event if the connection is still active.

Do not use whether the first chunk has been emitted as the sole condition. A response may already be committed due to headers/flushing even without model content; conversely, the framework may buffer data before writing to the network. Rely on the commit state of the response.

## 3. How Errors Propagate Through Reactor Flux

Spring AI `stream().content()` returns `Flux<String>`; `stream().chatResponse()` returns `Flux<ChatResponse>`. When upstream fails, Reactor emits an `onError` signal and terminates the stream unless the application replaces the error with another stream.

Commonly used operators:

| Operator | Role | Notes |
|---|---|---|
| `doOnError(...)` | Observe/log errors. | Does not handle or replace the error. |
| `onErrorMap(...)` | Convert errors to application-domain exceptions. | The error still continues propagating downstream. |
| `onErrorResume(...)` | Switch to a fallback publisher on error. | Can replace the error with data or a different error. |
| `timeout(...)` | Emit an error if the stream exceeds the allowed time. | Distinguish timeouts from provider-returned errors. |
| `doFinally(...)` | Observe complete, error, or cancel. | Suitable for recording subscription lifecycle and releasing resources. |

Example converting a provider error into an application exception:

~~~java
public Flux<String> streamAnswer(String question) {
    return chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .doOnError(error ->
            log.warn("AI stream failed", error)
        )
        .onErrorMap(error ->
            new ChatUpstreamException("AI provider request failed", error)
        );
}
~~~

`doOnError` only observes the error; `onErrorMap` preserves the error signal while changing the exception type. The controller or HTTP-layer exception handler decides how to translate that exception into an appropriate response.

### 3.1. Why try/catch Is Usually Not Enough

The following code cannot catch errors arising after the subscription begins:

~~~java
try {
    return chatClient.prompt()
        .user(question)
        .stream()
        .content();
} catch (Exception ex) {
    // Only catches synchronous errors thrown while building the pipeline.
    throw ex;
}
~~~

`stream().content()` typically only constructs the pipeline. Network or provider errors occurring afterward are delivered via `onError`, not thrown directly at the line that creates the `Flux`. Use `onErrorMap`, `onErrorResume`, or an exception handler to handle asynchronous signals.

`try/catch` remains useful for synchronous errors when validating parameters, building prompts, or creating configurations. Distinguish the two categories rather than discarding `try/catch` altogether.

## 4. Handling Errors Before the Response Is Committed

If an error occurs while the response is not yet committed, let it map to a standard HTTP status and error body. You can convert provider exceptions into `ResponseStatusException` or a custom domain exception and handle it in `@RestControllerAdvice`/a WebFlux exception handler.

Example:

~~~java
@RestController
@RequestMapping("/api/chat")
public class ChatController {

    private final ChatClient chatClient;

    public ChatController(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    @GetMapping(
        value = "/stream",
        produces = MediaType.TEXT_EVENT_STREAM_VALUE
    )
    public Flux<String> stream(@RequestParam String message) {
        return chatClient.prompt()
            .user(message)
            .stream()
            .content()
            .onErrorMap(ProviderRateLimitException.class, error ->
                new ResponseStatusException(
                    HttpStatus.TOO_MANY_REQUESTS,
                    "AI service is temporarily rate limited",
                    error
                )
            );
    }
}
~~~

This example assumes the application can recognize `ProviderRateLimitException`; actual exception names depend on the provider integration. If the error occurs before commit, WebFlux can turn `ResponseStatusException` into HTTP `429`. If the response has already committed, the exception handler cannot change the sent status; the error will terminate the current response unless the controller converts it into a streaming event.

For non-streaming APIs, mapping exceptions to statuses is usually simpler because the response is only sent after having the complete result. For streaming, you must account for errors occurring after part of the response has already been sent.

### 4.1. Mapping Errors with an Exception Handler

Pre-commit errors can be standardized into an error body:

~~~java
public record ApiError(
    String code,
    String message,
    String requestId
) {}

@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(ResponseStatusException.class)
    public ResponseEntity<ApiError> handleStatus(
            ResponseStatusException ex) {

        HttpStatusCode status = ex.getStatusCode();
        ApiError body = new ApiError(
            "AI_REQUEST_FAILED",
            "Unable to process the AI request right now.",
            currentRequestId()
        );
        return ResponseEntity.status(status).body(body);
    }
}
~~~

This is an example of a pre-commit HTTP error response. Adjust status types and how `requestId` is retrieved according to your project's Spring Boot/WebFlux version. Do not return raw provider exception messages to clients because they may expose endpoints, account info, or internal details.

## 5. Handling Errors After the Response Is Committed

After commit, HTTP status and headers cannot be changed. If the endpoint uses SSE, you can define dedicated events to signal errors:

- `chunk`: a segment of model content.
- `complete`: the model stream ended normally and the application confirms completion.
- `stream-error`: the stream failed after the response was committed.

The payload should have a stable schema, for example:

~~~json
{
  "code": "AI_UPSTREAM_FAILURE",
  "message": "Unable to complete the answer.",
  "requestId": "req-123"
}
~~~

Never send stack traces, raw provider messages, API keys, or sensitive prompts. The client must understand that already-received content is only partial if a `stream-error` event arrives.

### 5.1. Example SSE Endpoint Checking Commit State

~~~java
public record ChatStreamEvent(
    String type,
    String content,
    String code,
    String requestId
) {}

@RestController
@RequestMapping("/api/chat")
public class ChatStreamController {

    private final ChatClient chatClient;

    public ChatStreamController(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    @GetMapping(
        value = "/events",
        produces = MediaType.TEXT_EVENT_STREAM_VALUE
    )
    public Flux<ServerSentEvent<ChatStreamEvent>> stream(
            @RequestParam String message,
            ServerHttpResponse response) {

        Flux<ServerSentEvent<ChatStreamEvent>> chunks =
            chatClient.prompt()
                .user(message)
                .stream()
                .content()
                .map(chunk -> event(
                    "chunk",
                    new ChatStreamEvent("chunk", chunk, null, requestId())
                ));

        return chunks
            .concatWith(Mono.just(event(
                "complete",
                new ChatStreamEvent("complete", null, null, requestId())
            )))
            .onErrorResume(error -> {
                if (!response.isCommitted()) {
                    return Flux.error(mapToHttpException(error));
                }

                log.warn("Committed chat stream failed", error);
                return Flux.just(event(
                    "stream-error",
                    new ChatStreamEvent(
                        "error",
                        null,
                        safeErrorCode(error),
                        requestId()
                    )
                ));
            });
    }

    private ServerSentEvent<ChatStreamEvent> event(
            String name, ChatStreamEvent data) {
        return ServerSentEvent.<ChatStreamEvent>builder(data)
            .event(name)
            .build();
    }
}
~~~

`mapToHttpException`, `safeErrorCode`, and `requestId` are application-defined functions/services. The example demonstrates the principle: errors when the response is uncommitted become HTTP exceptions; errors after commit become `stream-error` events. The endpoint requires Spring WebFlux and an SSE response type matching your Spring Framework version.

Checking `response.isCommitted()` at error-handling time selects the right branch. However, if the network connection is already broken or the client has disconnected, emitting another event may still fail; there is no guarantee the client receives the error notification.

### 5.2. Why Not Return Errors as Plain Text Chunks?

If `Flux<String>` uses `onErrorResume(error -> Flux.just("An error occurred"))`, the client cannot reliably distinguish the model's answer from a server-generated error message. That text could get appended to an unfinished answer and saved as a normal result.

SSE named events or a typed protocol help the client distinguish:

- Model content.
- Normal completion.
- Post-commit errors.
- Other states such as warnings or confirmation requests.

For endpoints returning only a plain text stream, if an error occurs after commit, you typically have to close the connection. If explicit error status reporting is needed, design a protocol with event types from the start.

## 6. Client Handling of Terminal Events

An SSE client should handle `chunk`, `complete`, and `stream-error` events separately. Do not name a business event `error`, because `EventSource` already has its own built-in `error` event for connection state.

Example:

~~~javascript
const source = new EventSource("/api/chat/events?message=" +
  encodeURIComponent("Explain Spring AI"));

source.addEventListener("chunk", (event) => {
  appendTextSafely(event.data);
});

source.addEventListener("complete", () => {
  markAnswerComplete();
  source.close();
});

source.addEventListener("stream-error", (event) => {
  markAnswerIncomplete();
  showStreamError(event.data);
  source.close();
});

source.onerror = () => {
  // Connection/transport error; terminal event might not be received.
  markConnectionInterrupted();
  source.close();
};
~~~

`appendTextSafely` must render escaped text and never inject model data directly into `innerHTML`. If the connection drops without receiving `complete`, the client should treat the content as unconfirmed and incomplete.

In applications needing a POST body or custom auth headers, default `EventSource` has method and header limitations. You can use `fetch()` to read the response stream or an SSE library supporting request configuration.

## 7. Classifying Errors Before Choosing a Response

Not every error should become the same status or event:

| Error Category | Example | Typical Handling |
|---|---|---|
| Input validation | Missing question, malformed parameters. | HTTP `400` before commit. |
| Authentication/authorization | Unauthenticated user or lacking permission. | HTTP `401`/`403` before commit. |
| Rate limit/quota | Provider or application throttles requests. | HTTP `429` if uncommitted; error event if committed. |
| Provider unavailable | Provider error or unavailability. | HTTP `502`/`503` before commit; error event if committed. |
| Timeout | Provider fails to respond in time. | HTTP `504` before commit; error event if committed. |
| Internal error | Bug in mapping or stream processing. | HTTP `500` before commit; generic error event after commit. |
| Cancellation | Client closes connection or cancels request. | Stop pipeline and release resources; do not attempt to send events. |

Exact statuses must follow your application's API contract. Never expose raw exception messages; use stable error codes and a request ID for clients or operations teams to look up.

## 8. Cancellation vs. onError

When a client disconnects or the user clicks stop, Reactor may receive a `CANCEL` signal. This is not a regular upstream error and does not necessarily trigger `onErrorResume`.

You can observe subscription lifecycle with `doFinally`:

~~~java
return chatClient.prompt()
    .user(message)
    .stream()
    .content()
    .doFinally(signal -> {
        switch (signal) {
            case ON_COMPLETE ->
                log.debug("Chat stream completed");
            case ON_ERROR ->
                log.warn("Chat stream failed");
            case CANCEL ->
                log.info("Chat stream cancelled by subscriber");
            default ->
                log.debug("Chat stream terminated: {}", signal);
        }
    });
~~~

When receiving cancellation:

- Do not try to send terminal events over a closed connection.
- Stop downstream tasks and release request resources.
- Record `CANCELLED` status separately from `FAILED`.
- Verify whether the integration propagates cancellation to the provider or only stops consuming the response.

Whether the provider-side request is cancelled depends on the HTTP client and integration. A cancelled subscription does not prove the provider stopped billing or stopped generating immediately.

## 9. Retries and Recovery When a Stream Fails

Retries must account for data already sent to the client:

| Situation | Retry Policy |
|---|---|
| Error before commit, no content emitted | Bounded retries with backoff may be used if the error is transient and the request is safe to repeat. |
| Response committed, no chunk emitted yet | Cannot change status; if protocol allows, can emit a retryable or error event. |
| Partial answer already emitted | Do not blindly retry and append new output onto old output. |
| Client cancellation | Do not auto-retry; the user stopped or lost connection. |
| Validation/policy error | Do not retry the same request if retrying cannot fix the root cause. |

If retrying after partial emission is necessary, the protocol needs an `attemptId` or sequence so the client replaces the old attempt, or the application must resume generation from a controlled checkpoint. For many tasks, the safer approach is marking content partial and having the client initiate a new request.

Do not place `.retryWhen(...)` generically on every stream without knowing whether data has already been emitted. Retrying can call the model again, emit duplicate content, increase costs, and produce two divergent outputs.

## 10. Timeouts and Time-Based Failures

You can set a timeout on the stream:

~~~java
return chatClient.prompt()
    .user(message)
    .stream()
    .content()
    .timeout(Duration.ofSeconds(60))
    .onErrorMap(TimeoutException.class, error ->
        new ChatStreamTimeoutException(
            "AI stream exceeded the allowed duration", error
        )
    );
~~~

A timeout is an error proactively emitted by the application when a chosen threshold is exceeded. Distinguish between:

- Connection establishment timeout to the provider.
- Timeout waiting for the first response.
- Inter-chunk timeout (idle timeout).
- Overall timeout for the entire stream.
- Proxy/load balancer or client timeouts.

A 60-second overall timeout might not suit long tasks, whereas an idle timeout can detect a hung provider before total time expires. Choose thresholds based on SLAs and user experience; avoid setting timeouts shorter than valid task execution times.

If a timeout happens before commit, it can be mapped to HTTP `504`. If after commit, emit a `stream-error` event if the connection is still alive or close the stream.

## 11. Never Swallow Errors or Turn Errors into Success

Several handling patterns cause semantic bugs:

~~~java
// Don't: turn an error into a string that looks like assistant content.
return stream.onErrorResume(error ->
    Flux.just("An error occurred, but here is the answer.")
);
~~~

~~~java
// Don't: swallow the error and report normal completion.
return stream.onErrorComplete();
~~~

These approaches make it hard for callers to tell whether an answer is complete. Instead:

- Use `doOnError` to observe.
- Use `onErrorMap` to standardize exceptions.
- Use `onErrorResume` only when there is an explicit fallback protocol.
- For SSE, emit a separate `stream-error` event and do not emit `complete`.
- Save `FAILED` or `PARTIAL` status—never mark `COMPLETED`.

Do not use `onErrorContinue` for stream-wide error handling unless you thoroughly understand downstream operators and pipeline semantics; it can silently drop failing items while continuing the stream unpredictably.

## 12. Persisting Stream State and Results Consistently

If the application saves conversations, manage state for each generation turn:

| Status | Meaning |
|---|---|
| `PENDING` | Request received, generation not yet started. |
| `STREAMING` | Receiving chunks. |
| `COMPLETED` | Stream ended normally and content passed required checks. |
| `FAILED` | Error occurred before any usable result was produced. |
| `PARTIAL` | Partial content received, but ended due to an error. |
| `CANCELLED` | Subscription was cancelled or client stopped. |

Only record `COMPLETED` when the stream completes and required business checks pass. If an error occurs after several chunks, save partial content with its status so subsequent conversation turns do not treat it as a complete answer.

When clients retry requests, use a request ID/idempotency key to avoid saving the same assistant message twice. Persisting chunk by chunk also requires a sequence number or ordered concatenation mechanism.

## 13. Testing Pre-Commit and Post-Commit Errors

Test these timings separately:

| Case | Expected Outcome |
|---|---|
| Validation error before calling model | HTTP `400`, no provider subscription created. |
| Provider error before response commit | HTTP status/error body per mapping. |
| Provider error after chunks were emitted | Status remains unchanged; SSE emits `stream-error` if connection remains open. |
| Client disconnect | Cancellation is recorded; no attempt to send events. |
| Stream completes | `complete` event present and status is `COMPLETED`. |
| Timeout | Classified accurately by commit timing. |
| Retry after partial output | Does not duplicate-append content and does not mark old attempt complete. |

Example unit test with `StepVerifier`:

~~~java
StepVerifier.create(service.streamAnswer("Question"))
    .expectNext("First part ")
    .expectError(ChatUpstreamException.class)
    .verify();
~~~

This test verifies a stream emitting one chunk and then failing. To test HTTP commit and SSE, use `WebTestClient` with a fake service that emits a chunk then errors. Verify the response committed with the initial status, the `chunk` event appears before `stream-error`, and no `complete` event is emitted.

For pre-commit errors, verify the endpoint returns the expected status and error body per contract. For cancellation, use a subscriber that cancels after one chunk and verify the pipeline receives the cancel signal and releases resources.

Do not depend on a real model to test exact error emission timing. Use fake `Flux` instances for unit tests; integration tests with a real provider only verify configuration, transport, and observable real behavior.

## 14. Observability and Operations

For diagnostics, record these attributes:

- Request ID, protected conversation ID, and model/provider.
- Response commit timestamp if observable.
- First chunk timestamp and count of sent chunks.
- Finish state: complete, error, or cancel.
- Internal exception type and public error code.
- Initial HTTP status.
- Retry count and attempt ID.
- Time to first chunk, total duration, and idle duration.

Do not log API keys, access tokens, raw prompts, or sensitive content by default. Log provider errors on the server with a request ID for operations teams; clients receive only safe error codes and messages.

Metrics to monitor:

| Metric | Meaning |
|---|---|
| Stream completion rate | Percentage of streams completing normally. |
| Pre-commit error rate | Percentage of errors mappable to HTTP error statuses. |
| Post-commit error rate | Percentage of streams failing after response commit. |
| Cancellation rate | Percentage of cancelled streams. |
| Time to first chunk | Time until first content arrives. |
| Partial response rate | Percentage of outcomes ending with partial content. |
| Retry rate | Percentage of requests requiring retry. |

If the post-commit error rate is high, inspect the provider, network, timeouts, and stream limits. If the cancellation rate is high, users may be waiting too long or frequently leaving the page; analyze alongside time to first chunk and inter-chunk latency.

## 15. Common Pitfalls and Solutions

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Exception handler fails to change status to `5xx` | Response is already committed. | Use a terminal SSE event or close the connection. |
| `try/catch` misses provider error | Error happens after subscription. | Use Reactor operators and exception handlers. |
| Client sees error as part of the answer | Server emits fallback as a regular text chunk. | Use a dedicated event type like `stream-error`. |
| Client receives no error event | Connection disconnected or transport failed. | Record cancellation/transport failure; client treats stream missing `complete` as partial. |
| Retry duplicates content | Retried entire stream after emitting chunks. | Retry only before sending data or use explicit attempt/checkpoint handling. |
| Stream cancelled yet provider keeps running | Integration does not propagate cancellation upstream or provider processes asynchronously. | Check cancellation support and request limits. |
| Stream fails yet DB marks complete | Saved status does not distinguish complete from error. | Use `PARTIAL`, `FAILED`, `CANCELLED` and only mark complete after validation. |

## 16. Hands-On Exercise

Build an SSE endpoint using Spring AI:

1. Create a service returning `Flux<String>` from `ChatClient.stream().content()`.
2. Create an SSE endpoint emitting a `chunk` event for each text segment.
3. Map validation and provider errors occurring before commit to appropriate HTTP statuses.
4. When an error occurs after commit, emit a `stream-error` event with a safe error code.
5. Emit the `complete` event only when the stream terminates normally.
6. Add `doFinally` to log complete, error, and cancel.
7. Test timeouts before the first chunk and after several chunks.
8. Test client disconnect and verify cancellation status.
9. Use `StepVerifier` and `WebTestClient` to test both sides of the commit boundary.
10. Persist `COMPLETED`, `PARTIAL`, `FAILED`, or `CANCELLED` statuses matching the signal.

The expected outcome is that clients can distinguish complete answers from unfinished ones, while the server returns proper HTTP statuses whenever possible and uses the event protocol after the response is committed.

## 17. Key Takeaways

- Streaming errors propagate through Reactor's `onError`; provider calls may start only upon subscription.
- The boundary deciding whether the HTTP status can change is whether the response is **committed**, not merely whether the first chunk has been seen.
- Before commit, map exceptions to HTTP statuses/error bodies per API contract.
- After commit, status/headers cannot change; SSE can emit a `stream-error` event if the connection stays active.
- Client disconnect produces cancellation, not necessarily `onError`, and usually prevents sending additional events.
- Do not turn errors into regular text chunks or swallow errors and report completion.
- Retrying after partial output can produce duplicate content; require explicit attempt IDs or checkpoints.
- Only mark `COMPLETED` when the stream ends normally and content passes necessary checks.
- Test pre-commit errors, post-commit errors, timeouts, and cancellation using fake streams and `WebTestClient`.

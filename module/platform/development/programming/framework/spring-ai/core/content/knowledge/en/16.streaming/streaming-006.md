# Streaming

## Converting Result Streams into Server-Sent Events

Streaming allows an application to send content to the browser as soon as the model is generating the answer. With Spring AI, `ChatClient.stream().content()` returns a `Flux<String>` containing text segments emitted over time. A controller can return this stream over HTTP with content type `text/event-stream`; Spring WebFlux or Spring MVC's streaming mechanism converts the elements into Server-Sent Events (SSE).

SSE is well suited when data only needs to flow one way from server to client: the server pushes answer segments, completion status, or error notifications. The browser can receive each event without continuously polling. Each emitted segment is not necessarily a token, word, or complete sentence; the client should concatenate segments in exact order.

```mermaid
sequenceDiagram
    participant B as Browser
    participant C as Spring Controller
    participant A as ChatClient
    participant P as Provider API
    participant M as Model

    B->>C: GET /api/chat/stream
    C->>A: prompt().stream().content()
    A->>P: Streaming request
    P->>M: Send prompt
    M-->>P: Delta / content chunk
    P-->>A: Stream event
    A-->>C: Flux<String>
    C-->>B: SSE event: delta
    M-->>P: Complete
    P-->>A: End stream
    A-->>C: Flux complete
    C-->>B: SSE event: complete
```

### 1. What Is SSE and When Should You Use It?

Server-Sent Events is a standard browser mechanism for receiving an event stream over HTTP. The server opens a response with `Content-Type: text/event-stream` and sends consecutive events. The connection stays open until the server finishes or the client closes the connection.

SSE fits cases such as:

- Displaying AI answers incrementally in a chat interface.
- Sending in-progress, completion, or error statuses of a long-running task.
- Pushing one-way notifications from the server to the browser.
- Updating progress for document processing or background tasks.

SSE is not a bidirectional channel. The client sends the initial request over HTTP; the server pushes events on the response. If continuous two-way communication is needed, consider WebSocket. If the client only needs the final result, a standard HTTP request/response is simpler.

### 2. Format of an SSE Event

An SSE event consists of UTF-8 lines terminated by a blank line. Common fields:

| Field | Meaning | Example |
| --- | --- | --- |
| `data` | Event payload; there can be multiple `data` lines | `data: Hello` |
| `event` | Event type name so clients can register separate handlers | `event: delta` |
| `id` | Event ID, stored by the browser to resend via `Last-Event-ID` on reconnect | `id: 12` |
| `retry` | Suggested reconnection interval, in milliseconds | `retry: 3000` |
| `:` | Comment, often used as a heartbeat and not dispatched as a message event | `: keep-alive` |

Example response stream:

```text
event: delta
data: Hello

event: delta
data: , how can I help?

event: complete
data: done

```

Two blank lines separate events. If `data` content spans multiple lines, each line must be represented by a separate `data:` field. When using Spring's `ServerSentEvent`, the framework handles encoding fields and delimiters; do not manually concatenate SSE strings without a specific reason.

### 3. Preparing ChatClient for Streaming

`ChatClient` is created from `ChatClient.Builder` supplied by the provider starter and Spring Boot auto-configuration:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AiConfiguration {

    @Bean
    ChatClient chatClient(ChatClient.Builder builder) {
        return builder.build();
    }
}
```

This client uses the default model configured for the provider. If the application has multiple models or providers, inject the corresponding client with qualifiers so streaming requests go to the right model. A model supporting chat does not guarantee it supports streaming; verify the capabilities of the deployed provider and model.

### 4. Creating an SSE Endpoint from ChatClient

In Spring WebFlux, a controller can return `Flux<ServerSentEvent<String>>`. The example below emits three event types: `delta` for each content part, `complete` upon completion, and `error` if the stream fails after the response has started.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;

@RestController
@RequestMapping("/api/chat")
public class ChatStreamController {

    private final ChatClient chatClient;

    public ChatStreamController(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    @GetMapping(value = "/stream", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public Flux<ServerSentEvent<String>> stream(@RequestParam String question) {
        Flux<ServerSentEvent<String>> deltas = chatClient.prompt()
            .system("Answer in English. If data is missing, state it clearly.")
            .user(question)
            .stream()
            .content()
            .map(chunk -> ServerSentEvent.<String>builder()
                .event("delta")
                .data(chunk)
                .build());

        return deltas
            .concatWithValues(ServerSentEvent.<String>builder()
                .event("complete")
                .data("done")
                .build())
            .onErrorResume(error -> Flux.just(
                ServerSentEvent.<String>builder()
                    .event("error")
                    .data("Unable to complete the AI request. Please try again.")
                    .build()
            ));
    }
}
```

`MediaType.TEXT_EVENT_STREAM_VALUE` tells Spring to return the response as SSE. `.stream().content()` creates the text stream; each piece is mapped into a `delta` event. When upstream completes, `concatWithValues(...)` appends a `complete` event. If the provider emits an error after the response has already sent headers or the first event, the controller cannot change the HTTP status to a new error code; the example converts the error into an `error` event with a safe message for the client.

In a real application, log the error on the server with a correlation ID and necessary provider/model info, without logging prompts, personal data, or credentials. Messages sent to the client should be concise and never expose stack traces or internal details.

### 5. Using Flux<String> When Event Names Are Not Needed

If the UI only needs to concatenate text parts, you can return `Flux<String>` directly:

```java
@GetMapping(value = "/text-stream", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
public Flux<String> streamText(@RequestParam String question) {
    return chatClient.prompt()
        .user(question)
        .stream()
        .content();
}
```

Spring converts each element into the data of an SSE event. This approach is simple and works well when the client only cares about content. Use `ServerSentEvent<T>` when you need to categorize events, attach IDs, set retry intervals, or include custom metadata.

Do not use `.call().content()` for a streaming endpoint because `.call()` waits for the entire response to finish before returning content. To push parts incrementally, you must use `.stream()` and preserve a reactive return type throughout the controller.

### 6. Using ServerSentEvent to Categorize Events

`ServerSentEvent<T>` allows setting event names and payloads. The client can handle `delta`, `complete`, and `error` separately:

```java
import java.time.Duration;

ServerSentEvent<String> event = ServerSentEvent.<String>builder()
    .id("12")
    .event("delta")
    .data("Newly generated content")
    .retry(Duration.ofSeconds(3))
    .build();
```

In a real stream, IDs must be meaningful and stable according to application policy. Sequential IDs within a single connection only reference events on that connection; they do not automatically enable resuming model generation. Browsers may send `Last-Event-ID` on reconnect, but the server can only resume from an old event if the application stores and replays the stream. An LLM generation generally cannot resume from the exact midpoint unless the provider supports resuming.

`retry` is a reconnect interval hint for the client, not a retry of the model request. Do not let browser reconnects accidentally re-trigger a costly AI task without a request ID or idempotency mechanism.

### 7. Receiving SSE in the Browser with EventSource

For simple GET endpoints, the browser can use `EventSource`:

```javascript
const question = "Explain Spring AI ChatClient";
const url = `/api/chat/stream?question=${encodeURIComponent(question)}`;
const source = new EventSource(url);

source.addEventListener("delta", (event) => {
  appendText(event.data);
});

source.addEventListener("complete", () => {
  source.close();
});

source.addEventListener("error", (event) => {
  showStreamError(event.data || "Streaming connection interrupted.");
  source.close();
});
```

`EventSource` manages the connection automatically and may reconnect on disconnect. Upon receiving `complete`, the client calls `close()` to finish. `appendText` and `showStreamError` are UI functions defined by the application.

Native `EventSource` only opens GET connections and cannot add arbitrary headers such as `Authorization`. If you need to send a JSON body, use POST with `fetch()` and read `ReadableStream`, or use an SSE library that supports POST. When using GET, avoid putting sensitive content, tokens, or personal data in the query string because URLs can appear in access logs, browser history, and observability systems.

### 8. Choosing GET EventSource or POST fetch

| Call Approach | Best When | Caveats |
| --- | --- | --- |
| GET + `EventSource` | Short, non-sensitive questions; cookie/session auth is possible | Cannot send a JSON body or custom Authorization headers with the native API |
| POST + `fetch()` | Requests with a JSON body, large payloads, or custom headers/tokens | Client must read and parse the stream; fetch does not provide the EventSource API |
| POST + fetch-capable SSE library | Need event parsing alongside POST/custom headers | Choose a maintained library and configure request cancellation properly |

SSE is a response format, so the server can still return `text/event-stream` for POST. The GET limitation above belongs to the browser's `EventSource` API, not the SSE protocol itself.

### 9. Distinguishing Errors Before and After the Stream Starts

Errors occurring before the response is committed can be handled like normal HTTP errors—for example, an empty question, an unauthenticated user, or lack of permission to access a resource. Once the SSE response has started, the server typically cannot change the status code or content type; at that point, emit an error event according to a defined contract or close the connection.

| Timing | Example | Handling |
| --- | --- | --- |
| Before subscribing | Malformed request, insufficient permissions | Return appropriate HTTP 400/401/403 before opening the stream |
| When creating the stream | Missing model configuration or request build failure | Map error safely; log on the server |
| After events have been sent | Timeout, provider disconnect, upstream error | Send an `error` event if the stream is still active, then terminate |
| Client disconnects | User closes tab or calls `EventSource.close()` | Cancel the subscription and stop work when upstream supports cancellation |

Never send stack traces, API keys, internal URLs, or raw provider error messages in events. Return an application error code or generic message, and log a correlation ID for operations teams to inspect.

### 10. Connection Termination and Subscription Lifecycle

An SSE stream can terminate in several ways: model completion, provider error, client closing the connection, or timeout. When the client disconnects, the server must cancel the Reactor subscription to release resources. You can use `doFinally` to observe termination signals:

```java
return chatClient.prompt()
    .user(question)
    .stream()
    .content()
    .doFinally(signal -> {
        // Record COMPLETE, ERROR, or CANCEL with request ID.
    });
```

Do not call `block()`, `collectList()`, or convert the stream into a complete string before returning from the controller; those operations defeat progressive delivery and can hold resources longer. If heavy synchronous processing is needed, offload it to an appropriate executor instead of blocking the WebFlux event loop.

Cancellation only stops upstream if the connector/provider supports request cancellation. Verify the actual behavior of your starter and HTTP client; do not assume every provider immediately stops generating and billing when the browser closes the connection.

### 11. Backpressure, Timeouts, and Resource Limits

Reactor supports backpressure between reactive components, but browser reading speed, proxies, and provider throttling capabilities may differ. Some providers or HTTP clients may continue receiving data and buffering while the client reads slowly.

The application should:

- Limit concurrent streams based on server capacity and provider quotas.
- Set timeouts for connection wait, generation duration, and idle intervals without events.
- Limit prompt length and output tokens.
- Monitor time to first event and total completion time.
- Cancel the stream when the client leaves if supported upstream.
- Avoid buffering the entire answer if the UI needs progressive display.
- Enforce rate-limiting policies per user or tenant.

Do not set timeouts so short that the model is cancelled before completing; nor keep streams open indefinitely when the provider stops emitting events. Test with realistic models, networks, and prompt sizes.

### 12. Network and Proxy Configuration for SSE

An endpoint may work locally yet get buffered when passing through a reverse proxy, ingress, or load balancer. When that happens, the client receives many events together at the end of the request instead of progressively.

Check the following:

- The response has `Content-Type: text/event-stream` and is not compressed/buffered by inappropriate configuration.
- The proxy disables response buffering for the SSE endpoint if required by the platform.
- Proxy/load balancer idle timeouts are long enough for expected generation times.
- Heartbeats are sent when needed to keep connections alive through proxies with idle timeouts.
- CORS allows the frontend origin and credentials according to policy.
- TLS is used in transit and cookies/tokens are protected.

With Nginx, some deployments use the `X-Accel-Buffering: no` header or configure `proxy_buffering off` for the SSE location. This is proxy configuration, not a guarantee applied automatically by Spring. Add it only when the environment actually uses Nginx, and verify with end-to-end tests.

Heartbeats can be sent as SSE comments, such as `: keep-alive` terminated by a blank line. Comments do not trigger message events for JavaScript listeners, yet help some proxies recognize that the connection is still active. Choose a heartbeat interval shorter than the infrastructure's idle timeout and avoid sending them too frequently.

### 13. Securing Streaming Endpoints

An SSE endpoint is still an application API and must follow the same security rules:

- Authenticate users before starting the stream.
- Authorize before retrieving history, documents, or data placed into prompts.
- Rate-limit request frequency and connection counts per user/tenant.
- Never place provider API keys in the frontend; only the server calls the model.
- Never put auth tokens or sensitive prompts in GET URLs.
- Configure CORS and `SameSite`, `Secure`, and `HttpOnly` cookies appropriately if using sessions.
- Never emit another tenant's data into the same stream.
- Avoid logging full event contents if they contain personal data or business secrets.

If `EventSource` uses cross-origin cookies, CORS configuration must allow the specific origin and credentials as required; never combine a wildcard origin with credentials. For bearer tokens needing custom headers, use fetch streaming or an appropriate authentication mechanism.

### 14. Testing SSE Endpoints

Testing must verify more than HTTP 200. Verify content type, event order, incremental contents, and behavior upon completion or error.

| Scenario | What to Verify |
| --- | --- |
| Valid request | Response has `text/event-stream` and `delta` events are emitted before completion |
| Model completes | `complete` event is sent or stream terminates per contract |
| Provider fails after partial output | Client receives a safe `error` event or recognizable connection closure |
| Invalid request | HTTP error occurs before opening the stream |
| Client cancels connection | Subscription is cancelled and resources are released |
| Events contain newlines or Unicode | Content is encoded and reassembled accurately |
| Proxy buffering | Events reach the browser incrementally, not held until the end |
| Long-lived connection | Timeouts and heartbeats behave according to configuration |

With WebFlux, you can use `WebTestClient` to test the endpoint and `StepVerifier` to verify the Reactor stream at the service layer. Unit tests should mock `ChatClient` or the layer providing `Flux<String>` to verify event mapping without calling a real provider. Integration tests with a real model should cap prompts, duration, and cost.

Do not assert that each event corresponds to one token or one word. Verify that content order is preserved after joining parts and that control events appear according to the contract.

### 15. Pre-Release Checklist for SSE

- [ ] Endpoint returns `MediaType.TEXT_EVENT_STREAM_VALUE`.
- [ ] Uses `.stream()` instead of `.call()` for incremental responses.
- [ ] Decided between `Flux<String>` and `Flux<ServerSentEvent<T>>`.
- [ ] `delta`, `complete`, and `error` events have a clear contract.
- [ ] Requests are validated and authorized before opening the stream.
- [ ] Client closes the stream upon completion and can cancel when the user leaves.
- [ ] Errors after response start are handled via a safe event or connection closure.
- [ ] Timeouts, rate limits, concurrency limits, and output token caps are in place.
- [ ] Proxies do not buffer events unintentionally; heartbeats are configured if needed.
- [ ] CORS, cookies, and authentication match how the client connects.
- [ ] Tested connection cancellation, Unicode, newlines, errors, and long streams.

### Summary

To turn Spring AI results into SSE, build a request with `ChatClient.prompt()`, use `.stream().content()` to receive text segments, and return `Flux<String>` or map to `Flux<ServerSentEvent<T>>` from an endpoint with `produces = MediaType.TEXT_EVENT_STREAM_VALUE`. SSE lets the server push one-way events with explicit names and payloads. Applications must handle errors before and after response start, cancel subscriptions when clients leave, enforce timeouts and concurrency controls, and configure proxies, CORS, and authentication so streams operate reliably in deployment environments.

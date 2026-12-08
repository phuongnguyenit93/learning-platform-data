# Building a WebFlux API Streaming Data via Server-Sent Events

## Context

A dashboard needs to receive updated server status as soon as data becomes available, such as monitoring metrics, processing progress, or system notifications. With HTTP polling, the browser must send repeated requests even when no new data exists. With Server-Sent Events (SSE), the server keeps an HTTP connection open and pushes sequential events to the browser.

In this exercise, you build a Spring WebFlux endpoint. The endpoint returns `Flux<ServerSentEvent<StreamEvent>>`, emits one event per second, and allows the browser to receive data continuously. The exercise focuses on stream creation, event formatting, subscription lifecycle, and connection testing.

## Objectives

After completing this exercise, you will be able to:

- Explain how SSE streams data unidirectionally from server to client over HTTP.
- Create a WebFlux endpoint returning `Flux<ServerSentEvent<T>>` with the proper `text/event-stream` media type.
- Send `id`, `event`, `retry`, and `data` in each event.
- Observe client connection, data receipt, and subscription cancellation upon disconnect.
- Distinguish the browser's automatic reconnection mechanism from event replay, which the application must implement itself.
- Choose an appropriate backpressure strategy for the type of data emitted.

## Prerequisites

Use Java 17 or later and a Spring Boot 3.x project with the WebFlux dependency. For Maven, add the following dependency to `pom.xml` (the version is managed by the Spring Boot parent or project BOM):

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-webflux</artifactId>
</dependency>
```

The snippets below use the sample package `com.example.reactive.sse`. Adjust the package to match your project. The example uses a Java record to represent the payload.

## Designing the Event Stream

The endpoint `GET /api/events` will emit one event per second. Each event includes:

| SSE Field | Role |
| --- | --- |
| `id` | Event identifier; the browser can send the last received value via the `Last-Event-ID` header on reconnect. |
| `event` | Event type name so clients can register corresponding listeners. |
| `retry` | Reconnection wait interval for the client before attempting to reconnect, in milliseconds per the SSE protocol. |
| `data` | Event payload; Spring serializes the object into transmitted data. |

SSE fits when the client only needs to receive data from the server. If the client and server need continuous bidirectional exchange over the same connection, consider WebSocket.

## Step 1: Create the Payload

Create `StreamEvent.java`:

```java
package com.example.reactive.sse;

import java.time.Instant;

public record StreamEvent(
        long sequence,
        Instant occurredAt,
        String message
) {
}
```

The payload holds the sequence number, emission timestamp, and message. `sequence` is also used as the SSE event ID so the client knows which event it has read up to.

## Step 2: Create the Event-Streaming Service

Create `EventStreamService.java`:

```java
package com.example.reactive.sse;

import java.time.Duration;
import java.time.Instant;
import java.util.concurrent.atomic.AtomicLong;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.stereotype.Service;

import reactor.core.publisher.Flux;

@Service
public class EventStreamService {

    private static final Logger log =
            LoggerFactory.getLogger(EventStreamService.class);

    private final AtomicLong sequence = new AtomicLong();

    public Flux<ServerSentEvent<StreamEvent>> stream() {
        return Flux.interval(Duration.ofSeconds(1))
                .map(tick -> {
                    long id = sequence.incrementAndGet();
                    StreamEvent payload = new StreamEvent(
                            id,
                            Instant.now(),
                            "Reactive event #" + id
                    );

                    return ServerSentEvent.<StreamEvent>builder()
                            .id(Long.toString(id))
                            .event("stream-update")
                            .retry(Duration.ofSeconds(3))
                            .data(payload)
                            .build();
                })
                .doOnSubscribe(subscription ->
                        log.info("Client subscribed to SSE stream"))
                .doFinally(signal ->
                        log.info("SSE stream ended with signal: {}", signal));
    }
}
```

`Flux.interval` creates a `Publisher` emitting sequential ticks periodically. The `map` operator turns each tick into a `ServerSentEvent`. `AtomicLong` generates incrementing IDs safely when multiple subscriptions emit events within one application instance.

`doOnSubscribe` and `doFinally` only observe the stream lifecycle. When a client closes the tab or loses connection, the subscription is typically cancelled and `doFinally` receives `CANCEL`. In production, use this signal to release client-bound resources if the service holds any dedicated resources.

## Step 3: Create the WebFlux Controller

Create `EventStreamController.java`:

```java
package com.example.reactive.sse;

import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import reactor.core.publisher.Flux;

@RestController
@RequestMapping("/api/events")
public class EventStreamController {

    private final EventStreamService eventStreamService;

    public EventStreamController(EventStreamService eventStreamService) {
        this.eventStreamService = eventStreamService;
    }

    @GetMapping(produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public Flux<ServerSentEvent<StreamEvent>> stream() {
        return eventStreamService.stream();
    }
}
```

The key point is that the controller returns the `Flux` directly to WebFlux. Do not call `subscribe()` or `block()` in the controller: the framework manages the subscription and writes each element to the HTTP response. `MediaType.TEXT_EVENT_STREAM_VALUE` declares the `text/event-stream` response format so clients handle it as an SSE stream.

## Step 4: Run and Observe the API

Start the Spring Boot application, then open a terminal and run:

```bash
curl -N -H "Accept: text/event-stream" http://localhost:8080/api/events
```

On Windows PowerShell, use `curl.exe` if `curl` is mapped to a PowerShell alias:

```powershell
curl.exe -N -H "Accept: text/event-stream" http://localhost:8080/api/events
```

Depending on timing and the JSON serializer, the output looks similar to:

```text
id:1
event:stream-update
retry:3000
data:{"sequence":1,"occurredAt":"2026-01-01T10:00:00Z","message":"Reactive event #1"}

id:2
event:stream-update
retry:3000
data:{"sequence":2,"occurredAt":"2026-01-01T10:00:01Z","message":"Reactive event #2"}
```

The `-N` option disables buffering in `curl`, letting you see each event immediately as it arrives. Press `Ctrl+C` to close the connection and observe the subscription-termination log on the server.

You can also test from a browser on the same origin:

```javascript
const source = new EventSource("/api/events");

source.addEventListener("stream-update", (message) => {
  const event = JSON.parse(message.data);
  console.log(event.sequence, event.message, event.occurredAt);
});

source.onerror = (error) => {
  console.warn("SSE connection encountered an error", error);
};

// Call when you no longer need events:
// source.close();
```

`EventSource` automatically attempts to reconnect when the connection is interrupted. The browser sends the last received ID in the `Last-Event-ID` header during eligible reconnects. However, the server in this exercise only generates new ticks; it does not read that header or persist history. Therefore, the ID currently illustrates event identification rather than guaranteeing replay of missed events.

## Step 5: Verify Backpressure and Lifecycle

Each client creates its own subscription to `Flux.interval`; the sample service emits periodic data per subscription. With multiple clients, active streams and generated work scale with connection count. Watch the logs while opening two terminals calling the endpoint concurrently, then stopping each client to see each subscription end independently.

WebFlux writes data reactively and can throttle writes based on downstream demand. However, a fixed-pace source still needs a policy when a client reads slowly. Do not add an unbounded buffer because a slow client can cause memory to grow endlessly.

If the data represents state snapshots where only the newest value matters, consider `onBackpressureLatest()`. If using a bounded buffer and dropping old events is acceptable, explicitly configure the limit and overflow strategy:

```java
import reactor.core.publisher.BufferOverflowStrategy;

Flux.interval(Duration.ofSeconds(1))
        .onBackpressureBuffer(
                256,
                () -> log.warn("SSE buffer is full"),
                BufferOverflowStrategy.DROP_OLDEST
        );
```

This is only suitable for droppable data such as monitoring snapshots. Do not use `DROP_OLDEST` for audit logs, transactions, or business events that must all be processed. For those cases, you need a persistent event source, rate limiting, and a consumption mechanism capable of resuming from an acknowledged position.

## Error Handling and Reconnection

When the `Publisher` emits an error, the current SSE stream terminates. You can use `doOnError` to log and `retryWhen` when upstream errors are recoverable. If you want to deliver structured error notifications to the client, map errors to a dedicated named SSE event without exposing stack traces or internal details in `data`. After sending the notification, the server can close the stream so the client applies its reconnection policy.

Automatic reconnection in `EventSource` only restores the HTTP connection. To replay missed data, the application must implement event storage and querying. One approach is reading `Last-Event-ID` from the request, fetching events with higher IDs from an event store, and concatenating the live event stream afterward. In a multi-instance deployment, IDs and event history must be shared via a persistent store or message broker; an in-memory `AtomicLong` on one instance does not meet that requirement.

## Completion Criteria

- [ ] The application starts successfully with `spring-boot-starter-webflux`.
- [ ] `GET /api/events` returns an HTTP response with media type `text/event-stream`.
- [ ] Clients receive periodic events, each containing `id`, `event`, `retry`, and `data`.
- [ ] Multiple concurrent clients can connect and each client's independent subscription is observable.
- [ ] When a client disconnects, the server observes the termination or cancellation signal.
- [ ] The controller does not call `subscribe()` or `block()`.
- [ ] Limitations regarding event replay and strategies for handling slow clients are clearly explained.

## Extension Exercises

1. Replace tick data with progress updates from a long-running job. Each event should include `jobId`, `sequence`, `status`, and `occurredAt`.
2. Persist events in a database or message broker. Read `Last-Event-ID` when a client reconnects and replay missing events before switching to the live stream.
3. Write a `StepVerifier` test for a finite `Publisher` verifying ID ordering and payload. You can extract event generation into a method accepting a data source so tests do not wait on an infinite stream.
4. Measure concurrent connections, emission rate, latency, and memory when a client reads slowly. Choose a buffer or storage strategy based on business data-loss requirements.

Once finished, you have a running WebFlux SSE API and understand the additional design decisions needed before using this event stream for critical business data.

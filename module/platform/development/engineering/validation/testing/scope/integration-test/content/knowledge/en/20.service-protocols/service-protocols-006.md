# SSE, Long-Lived Data Streams, and Connection Termination Timing

## 1. Why Is Testing SSE Harder Than a Regular HTTP Request?

In a learning platform, a learner starts a document processing job. The UI wants to show progress `15% → 45% → 100%` without repeatedly polling. The application exposes:

```http
GET /api/jobs/22222222-2222-4222-8222-222222222222/events HTTP/1.1
Accept: text/event-stream
```

Instead of returning a single JSON object and immediately closing the response, the server keeps the connection open and emits multiple events over time. A client may receive the first event, wait several minutes, and then close its browser tab; meanwhile PostgreSQL, Kafka, thread pools, proxies, and load balancers can all affect latency or connection state.

The following checks are **insufficient**:

- Asserting only HTTP `200`: the response might never emit a single event.
- Reading only the first event and finishing the test: misses bugs where the server keeps sending after client cancellation.
- Calling the method returning `Flux` directly: proves publisher logic, but not `Content-Type` or framing over HTTP.
- Waiting on an infinite stream with `collectList().block()`: the test hangs forever.
- Using `Thread.sleep` and then counting events: flaky under schedulers, CI machines, and network jitter.
- Server emitting the last event and calling `complete`: browser `EventSource` can **automatically reconnect**, because stream completion does not mean the client permanently stops reconnecting.

**Core challenge:** separately verify **the SSE protocol**, **event ordering/meaning**, **stream lifecycle**, **connection termination points**, **resumption**, and **resource release** at the exact right boundaries.

This lesson belongs to the **Service Protocols** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. The module teaches how to design integration tests across APIs, services, databases, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation for stable CI suites.

### Learning Objectives

After this lesson, you will be able to:

1. Read and produce valid `text/event-stream` frames, distinguishing `data`, `event`, `id`, `retry`, and comment heartbeats.
2. Distinguish **normal server completion**, **client cancel/close**, **idle timeout**, **network drop**, **HTTP 204**, and reconnect.
3. Implement SSE endpoints using Spring WebFlux or Spring MVC `SseEmitter` and explain the limits of each.
4. Test real streaming HTTP connections using `WebClient`, `WebTestClient`/Reactor Test, JUnit, and finite timeouts.
5. Test `Last-Event-ID` consumers, replay, duplicate delivery, and retention boundaries.
6. Detect leaked subscriptions, threads, connections, queues, and listeners after client disconnect.
7. Combine SSE with PostgreSQL Testcontainers, Kafka, transactions, and async processing when required.
8. Design fixtures, clocks, observability, and CI tests without arbitrary sleeps.

## 2. What Is SSE and How Does It Differ from JSON Responses or WebSockets?

**Server-Sent Events (SSE)** is a **unidirectional server-to-client** streaming mechanism over an HTTP response with media type `text/event-stream`. The client opens the request; the server keeps the response open and writes text frames over time.

| Protocol / Approach | Direction | Lifecycle | Best Fit |
| --- | --- | --- | --- |
| Standard HTTP JSON | Request then finite response | Ends after body | CRUD, one-off queries |
| HTTP Polling | Client repeatedly requests | Many independent requests | Infrequently changing data or fallback |
| **SSE** | Primarily server → client | One long-lived streaming response | Progress, notifications, timelines, one-way realtime updates |
| WebSocket | Bidirectional message frames | Upgraded dedicated connection | Chat, collaboration, two-way realtime control |
| gRPC streaming | Streams over HTTP/2 and protobuf/gRPC | gRPC streaming semantics | Service-to-service using gRPC contracts |

SSE runs over plain HTTP; browsers provide the `EventSource` API with built-in event parsing and automatic reconnection. SSE has no client-to-server channel on the same stream; if the client needs to send new commands, it uses separate HTTP requests or chooses a bidirectional protocol.

### Interaction Flow

```mermaid
sequenceDiagram
    participant Browser as EventSource / WebClient
    participant Server as Spring SSE endpoint
    participant Source as Event source
    Browser->>Server: GET /api/jobs/{id}/events
    Server-->>Browser: 200 Content-Type: text/event-stream
    Source-->>Server: Progress 15%
    Server-->>Browser: id: 101 / event: progress / data: ...
    Source-->>Server: Progress 45%
    Server-->>Browser: id: 102 / event: progress / data: ...
    Server-->>Browser: : heartbeat
    Source-->>Server: Progress 100%
    Server-->>Browser: id: 103 / event: completed / data: ...
    Note over Browser,Server: Client close, server complete, or network drop
```

**Important:** not every HTTP response containing multiple JSON lines is SSE. If a server sends NDJSON `{"id":1}\n{"id":2}\n` with `application/x-ndjson`, that is a different streaming format and will not work with the `EventSource` SSE parser.

## 3. SSE Data Frames: `text/event-stream` on the Wire

An illustrative stream might contain:

```text
: connected

retry: 3000

id: 101
event: progress
data: {"jobId":"22222222-2222-4222-8222-222222222222","percent":15}

id: 102
event: progress
data: {"jobId":"22222222-2222-4222-8222-222222222222","percent":45}

id: 103
event: completed
data: {"jobId":"22222222-2222-4222-8222-222222222222","percent":100}

```

A **blank line** terminates an event frame and instructs the parser to dispatch accumulated data. Content is UTF-8 encoded; the examples use `LF`, and compliant parsers must handle line endings per the SSE specification.

| Field | Meaning | What Tests Should Verify |
| --- | --- | --- |
| `data:` | Event payload; multiple `data:` lines join with newlines | Value and encoding, no truncation/bad buffering |
| `event:` | Application-defined event type | `progress`, `completed`, `error` per contract |
| `id:` | Last event ID used on reconnect | Accurate ID, consistent with replay source |
| `retry:` | Reconnect delay hint for `EventSource` (milliseconds) | Valid value; do not assume all HTTP clients honor it |
| `: comment` | Comment line; commonly used for heartbeats | Must not turn into a business event |
| Blank line | Ends one frame for dispatch | Two events must not merge into one |

### 3.1. Multi-Line Data

```text
event: note
data: First line
data: Second line

```

The `EventSource` parser produces `event.data` containing two lines separated by a newline character. If a test runs `split("\n")` across raw text and treats each line as an event, it parses wrongly. Use a compliant SSE decoder or verified parser, never a naive regex parser in production.

### 3.2. Comment Heartbeats

```text
: keep-alive

```

This is a **comment**, not a `message` event carrying `"keep-alive"`. It helps keep proxies from treating the connection as idle and helps the sender detect socket write errors. However, heartbeats do not guarantee gateways keep connections open indefinitely and do not replace explicit ping/timeout policies.

### 3.3. ID Does Not Mean Exactly-Once

`id` lets clients report their position on reconnect. It does not turn TCP/HTTP into exactly-once delivery. Connections can drop after the client receives an event yet before the app finishes processing it; replay can redeliver the event. Consumers should deduplicate by `id` or design idempotent actions when required.

### 3.4. JSON Inside SSE Is an Independent Contract

`data:` may hold JSON, plain text, or an application-defined format. For JSON, verify DTO schemas, field names, enums, timestamps, IDs, and Unicode with an independent oracle. A structurally valid frame with `courseId` swapped for `userId` still breaks the business contract.

## 4. Five Ways a Stream Can Stop and How They Differ

This is the core of the lesson.

| Case | Trigger | What Typically Happens | Does Browser `EventSource` Auto-Reconnect? |
| --- | --- | --- | --- |
| **Normal server completion** | Publisher emits `onComplete` or MVC `SseEmitter.complete()` | HTTP response ends | **Potentially yes**; `EventSource` usually tries reconnecting unless closed explicitly |
| **Client close/cancel** | Browser `eventSource.close()`, WebClient subscription `cancel`, tab closed | Client stops reading, server receives cancel/disconnect notice | No if `EventSource.close()` was called |
| **Network drop/reset** | Network failure, proxy, process crash | Connection stops transferring data | Usually reconnects per browser/client policy |
| **Idle/request timeout** | Server/proxy/client timeouts | Connection may terminate | Depends on client/response type |
| **HTTP 204 No Content** | Server decides to stop SSE | Response has status 204, not an event stream | Standard `EventSource` is instructed to **stop reconnecting** |

**Do not use** "server stream complete" as sufficient proof that browsers will never reconnect. To end a job and halt auto-reconnection, emit a `completed` business event and have the client call `eventSource.close()` after handling it, or return `204` if a client reconnects for an already-finished job.

### Conceptual State Machine

```mermaid
stateDiagram-v2
    [*] --> CONNECTING
    CONNECTING --> OPEN: 200 text/event-stream
    OPEN --> OPEN: data/comment frames
    OPEN --> RECONNECTING: Network drop / stream closed
    RECONNECTING --> CONNECTING: Retry delay elapsed
    CONNECTING --> CLOSED: HTTP 204 or explicit close
    OPEN --> CLOSED: eventSource.close()
    RECONNECTING --> CLOSED: eventSource.close()
    CLOSED --> [*]
```

The diagram describes Browser `EventSource` conceptually; not every HTTP client implements this state machine. `WebClient` reading a `Flux` finishes when the server completes and **does not auto-reconnect** unless developers add retry/reconnect logic.

## 5. Choosing SSE Testing Boundaries

| Test Level | Entry Point | Evidence Gained | Limitations |
| --- | --- | --- | --- |
| Event mapper unit test | Domain event → DTO | Accurate ID, event type, JSON fields | HTTP framing and sockets |
| Reactor component test | `Flux`/`Sink` directly with `StepVerifier` | Ordering, completion, cancellation inside JVM | HTTP codecs, proxies, client reconnect |
| `@WebFluxTest`/`WebTestClient.bindToController` | HTTP handling without real sockets | Routing, media type, codecs in test setup | Network/embedded server semantics |
| **HTTP integration over `RANDOM_PORT`** | Real HTTP client → real server | Headers, SSE framing/decoding, close/cancel over socket | Production gateways/load balancers |
| WebMVC `SseEmitter` test | Servlet/MVC async + HTTP client | Async lifecycle, send/complete/timeout | Separate WebFlux reactive demand |
| Database/Kafka SSE integration | DB/broker → event publisher → HTTP client | Real events, commit/publish/replay | Parts mocked/stubbed outside boundary |
| Browser/client E2E | Browser `EventSource` → deployment | Reconnect/CORS/credentials/UI close | Slow, browser resource management |

**Rule:** serializer tests do not need PostgreSQL, network cancellation tests should use a real server, and tests proving events never emit before commit need real sources/transactions. Never cram everything into one infinite streaming test.

## 6. Example Contract: Document Processing Progress

Suppose a job has `jobId`. After sending `POST /api/jobs`, the client receives the ID and opens:

```http
GET /api/jobs/{jobId}/events HTTP/1.1
Accept: text/event-stream
Last-Event-ID: 100
```

Illustrative contract:

- HTTP `200 OK`, `Content-Type: text/event-stream` for streamable jobs.
- `progress` events carry monotonically increasing `id` scoped to the job, with JSON `data` containing `jobId`, `percent`, and `occurredAt`.
- `completed` marks `100%`, carrying the final ID and sufficient payload for the UI to switch to finished state.
- Heartbeat comments are sent during quiet periods to reduce idle timeout risk.
- On reconnect, clients may send `Last-Event-ID`; the server emits **events with IDs greater than the cursor** if still within retention.
- If the job does not exist or is unauthorized, return the proper HTTP error **before committing the streaming response**.
- Once the job completes and the protocol requires stopping reconnects, the client closes after `completed` or the server returns `204` on new reconnects.

This is a **hypothetical learning contract**, not a real contract of a provided application. ID policies, retention, `404/410` errors, and heartbeat intervals must fit your actual product.

### Record DTOs

```java
import java.time.Instant;
import java.util.UUID;

public record JobProgress(
    UUID jobId,
    int percent,
    Instant occurredAt
) {}

public record ProgressChange(
    String eventId,
    String eventType,
    JobProgress payload
) {}
```

SSE `id` lives in frame metadata, while `JobProgress` is the JSON data. Never expect an `eventId` field inside JSON alone to trigger the browser's `Last-Event-ID` mechanism: you must populate **`id:` on the SSE frame**.

## 7. WebFlux: Implementing SSE with Flux<ServerSentEvent<T>>

Spring WebFlux uses reactive streams. An endpoint can return `Flux<ServerSentEvent<JobProgress>>` to control id, event type, retry hints, comments, and JSON data.

### 7.1. Source Interface

```java
import java.util.UUID;
import reactor.core.publisher.Flux;

public interface JobProgressSource {
    // null lastEventId means the client opened for the first time.
    Flux<ProgressChange> eventsFor(UUID jobId, String lastEventId);
}
```

Production implementations may tail committed event logs, subscribe to a broker, or receive events from a bounded publisher. `Flux.never()` is only a test fixture for non-terminating streams, never a production implementation.

### 7.2. Controller

```java
import java.time.Duration;
import java.util.UUID;

import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import reactor.core.publisher.Flux;

@RestController
@RequestMapping("/api/jobs")
class JobProgressController {

    private final JobProgressSource source;

    JobProgressController(JobProgressSource source) {
        this.source = source;
    }

    @GetMapping(
        path = "/{jobId}/events",
        produces = MediaType.TEXT_EVENT_STREAM_VALUE
    )
    Flux<ServerSentEvent<JobProgress>> events(
            @PathVariable UUID jobId,
            @RequestHeader(
                value = "Last-Event-ID",
                required = false
            ) String lastEventId) {

        return source.eventsFor(jobId, lastEventId)
            .map(change -> ServerSentEvent
                .<JobProgress>builder()
                .id(change.eventId())
                .event(change.eventType())
                .retry(Duration.ofSeconds(3))
                .data(change.payload())
                .build());
    }
}
```

**Applicability note:** this example assumes Java records, Spring WebFlux/Project Reactor/JSON codecs, and a `JobProgressSource` bean in the Spring context. A `@GetMapping` returning `Flux` does not wait for the whole stream to complete before starting the HTTP response; the streaming runtime flushes items incrementally according to demand and buffer flushing.

`retry(Duration.ofSeconds(3))` emits a reconnect hint; it **does not make server-side `WebClient` auto-retry**. Browser `EventSource` parsers use this hint per browser reconnect behavior.

### 7.3. Comment Heartbeats Are Not Business Events

Heartbeats can be built with:

```java
Flux<ServerSentEvent<JobProgress>> heartbeats =
    Flux.interval(Duration.ofSeconds(15))
        .map(tick -> ServerSentEvent
            .<JobProgress>builder()
            .comment("keep-alive")
            .build());
```

Use comment heartbeats rather than emitting fake business events. You can merge heartbeats with the data stream, but account for **ordering, cancellation, schedulers, and event sources**: comments carry no event ID, while business event IDs must still reflect true ordering and replay cursors.

Example:

```java
Flux<ServerSentEvent<JobProgress>> outbound =
    Flux.merge(businessStream, heartbeats);
```

This is a **stream-merging snippet for explanation**, not a complete solution for finite streams: `heartbeats` uses an infinite `Flux.interval`, so `outbound` **will not auto-complete when only `businessStream` ends**. Production code must stop/dispose heartbeats when the job reaches a terminal state or the subscriber cancels, and preserve business event ordering at the source. `Flux.merge` interleaves signals as they arrive without guaranteeing ordering between two independent publishers. Avoid blocking operations on event-loop schedulers.

### 7.4. Do Not Block the Event Loop with Blocking JDBC

Spring WebFlux uses a non-blocking model. If `JobProgressSource.eventsFor` calls blocking `JdbcTemplate` or `Thread.sleep` on the Netty event loop, concurrent SSE connections can stall the server. For PostgreSQL, choose R2DBC or isolate blocking JDBC onto a boundedElastic/worker pool where appropriate. **Normal functional tests do not prove non-blocking behavior**; load/observability tests are needed.

## 8. Subscription Lifecycle: Server Completion vs. Client Cancellation

Reactive Streams distinguishes three terminations:

- `onComplete`: publisher signals normal source completion.
- `onError`: publisher terminates with an error.
- `cancel`: subscriber/client stops wanting further events.

`Flux.doFinally(signal -> ...)` is a convenient hook for measuring cleanup across all three, receiving `ON_COMPLETE`, `ON_ERROR`, or `CANCEL`.

```java
return source.eventsFor(jobId, lastEventId)
    .doOnSubscribe(s -> activeStreams.incrementAndGet())
    .doFinally(signal -> {
        activeStreams.decrementAndGet();
        streamMetrics.recordClosed(jobId, signal);
    })
    .map(this::toServerSentEvent);
```

This pattern belongs in an implementation that actually owns `activeStreams` and `streamMetrics`, not as static fields inside Section 7's controller. When `source.eventsFor` is a cold Flux, each subscription creates its own stream; close callbacks must target **that exact subscription**. Never share an unreset static `AtomicInteger` across an entire test suite, where test ordering can skew metrics.

### Why Does `doFinally(CANCEL)` Matter?

When a user closes a tab or a client unsubscribes, the source does not necessarily trigger `onComplete`. If cleanup only runs in `doOnComplete`, listeners, DB cursors, or queues can keep running with zero clients listening. `doFinally` handles `CANCEL` as well, yet **actual resource release still requires concrete cleanup code** such as unregistering listeners, disposing subscriptions, closing cursors/connections, and removing emitters from registries.

**Do not assume the server detects disconnects instantaneously.** Over TCP, disconnects may only be noticed on the next write or when runtime/keepalive timeouts trigger, depending on network and server.

## 9. JUnit + Real HTTP Server: Testing a Finite Stream

A simple, reliable starting test uses a **deterministic finite source**. It proves Spring routing, HTTP media types, SSE codecs, metadata, and completion **over a real socket** without needing PostgreSQL or Kafka yet.

### 9.1. Building a Test Source Independent of the Business Publisher

```java
import java.time.Instant;
import java.util.UUID;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;
import reactor.core.publisher.Flux;

@TestConfiguration
class DeterministicStreamConfig {
    @Bean
    @Primary
    JobProgressSource deterministicSource() {
        return (jobId, lastEventId) -> Flux.just(
            new ProgressChange(
                "101", "progress",
                new JobProgress(jobId, 15,
                    Instant.parse("2027-03-01T08:00:00Z"))
            ),
            new ProgressChange(
                "102", "progress",
                new JobProgress(jobId, 45,
                    Instant.parse("2027-03-01T08:01:00Z"))
            ),
            new ProgressChange(
                "103", "completed",
                new JobProgress(jobId, 100,
                    Instant.parse("2027-03-01T08:02:00Z"))
            )
        );
    }
}
```

This test replaces the **event source boundary** with a deterministic source while keeping the real controller, HTTP server, and SSE codec. Consequently, **never** use it to claim Kafka or PostgreSQL was tested. When a production source bean already exists, `@Primary` selects the test bean when injecting the interface.

### 9.2. HTTP Integration Test Using WebClient + StepVerifier

```java
import java.time.Duration;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.context.annotation.Import;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.web.reactive.function.client.WebClient;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@Import(DeterministicStreamConfig.class)
class JobProgressSseProtocolIT {

    @LocalServerPort int port;

    @Autowired WebClient.Builder builder;

    @Test
    void streamsThreeEventsThenCompletes() {
        UUID jobId = UUID.randomUUID();

        WebClient client = builder.clone()
            .baseUrl("http://localhost:" + port)
            .build();

        ParameterizedTypeReference<ServerSentEvent<JobProgress>> type =
            new ParameterizedTypeReference<>() {};

        Flux<ServerSentEvent<JobProgress>> events = client.get()
            .uri("/api/jobs/{id}/events", jobId)
            .accept(MediaType.TEXT_EVENT_STREAM)
            .retrieve()
            .bodyToFlux(type);

        StepVerifier.create(events)
            .expectNextMatches(e ->
                "101".equals(e.id())
                && "progress".equals(e.event())
                && e.data() != null
                && e.data().jobId().equals(jobId)
                && e.data().percent() == 15
            )
            .expectNextMatches(e ->
                "102".equals(e.id())
                && e.data() != null
                && e.data().percent() == 45
            )
            .expectNextMatches(e ->
                "103".equals(e.id())
                && "completed".equals(e.event())
                && e.data() != null
                && e.data().percent() == 100
            )
            .expectComplete()
            .verify(Duration.ofSeconds(10));
    }
}
```

**Prerequisites:** the test requires `reactor-test`, `spring-boot-starter-webflux` alongside application dependencies, and matching JSON codecs. If the application is Spring MVC with `SseEmitter`, WebClient can still serve as an independent test client; Spring Boot picks the server type based on classpath/web-application-type. Never reuse a `WebClient.Builder` preconfigured with an unexpected base URL without checking.

For finite streams, `expectComplete().verify(Duration.ofSeconds(10))` proves: the client received three business frames and the HTTP response closed per publisher **within a bounded duration**. It **does not prove** browser `EventSource` stops reconnecting. Avoid unbounded `.verify()` calls when production bugs could accidentally turn a finite stream into an infinite one.

### 9.3. Guarding Tests with Finite Timeouts

```java
StepVerifier.create(events)
    .expectNextCount(3)
    .expectComplete()
    .verify(Duration.ofSeconds(10));
```

Never call `collectList().block()` or `blockLast()` on streams **without a termination condition**. For finite-stream tests, a timeout bound is an essential CI safeguard.

## 10. Verifying HTTP Status and Content-Type Before Reading Data

Tests reading DTOs via `bodyToFlux` alone can overlook HTTP header conditions. With `WebTestClient` or `WebClient.exchangeToFlux`, verify status and media type before consuming the stream:

```java
Flux<ServerSentEvent<JobProgress>> events = client.get()
    .uri("/api/jobs/{id}/events", jobId)
    .accept(MediaType.TEXT_EVENT_STREAM)
    .exchangeToFlux(response -> {
        if (!response.statusCode().is2xxSuccessful()) {
            return response.createException()
                .flatMapMany(Flux::error);
        }

        MediaType type = response.headers()
            .contentType()
            .orElseThrow();
        if (!MediaType.TEXT_EVENT_STREAM.isCompatibleWith(type)) {
            return Flux.error(
                new AssertionError("Unexpected content type: " + type));
        }

        return response.bodyToFlux(
            new ParameterizedTypeReference<
                ServerSentEvent<JobProgress>>() {}
        );
    });
```

The code above illustrates checking **headers before consuming the body**. When `exchangeToFlux` receives a callback returning a `Flux`, consuming the body is the callback's responsibility; do not call `releaseBody` before reading or leak response bodies when managing low-level clients directly.

### When Should You Inspect Raw Bytes?

Typed/DTO tests prove codec SSE parsing, yet can hide framing discrepancies if both ends share the same buggy codec. When compatibility with **browser `EventSource` or a specific proxy** is critical, add a test inspecting raw HTTP responses (via a text-chunk client) and assert `text/event-stream`, frames with `id:`, `event:`, `data:`, and blank lines. Never assume each network chunk maps 1:1 to an event; TCP may split or coalesce bytes arbitrarily.

## 11. Long-Lived Non-Terminating Connections: Cancelling Subscriptions Properly

For continuous event streams, tests should **receive a few events and then explicitly cancel**. Afterward, verify the server observed cancellation and released resources.

### 11.1. Take N Events Then Cancel

```java
StepVerifier.create(liveEvents)
    .expectNextCount(2)
    .thenCancel()
    .verify(Duration.ofSeconds(10));
```

`thenCancel()` sends cancellation from the test subscriber. It is not a server `onComplete`. If the source performs cleanup side effects in `doFinally(CANCEL)`, observe a separate server-side signal after `verify(...)` returns.

### 11.2. Test Source Observing Subscription and Cancellation

```java
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Sinks;
import reactor.core.publisher.SignalType;

class ControllableProgressSource implements JobProgressSource {

    final Sinks.Many<ProgressChange> sink =
        Sinks.many().multicast().onBackpressureBuffer();

    final CountDownLatch subscriberReady = new CountDownLatch(1);
    final AtomicReference<SignalType> terminalSignal =
        new AtomicReference<>();

    @Override
    public Flux<ProgressChange> eventsFor(
            UUID jobId, String lastEventId) {
        return sink.asFlux()
            .doOnSubscribe(s -> subscriberReady.countDown())
            .doFinally(terminalSignal::set);
    }
}
```

This fixture intentionally uses a sink owned by **one test**. `multicast().onBackpressureBuffer()` buffers when downstream demand is absent; **never use an unbounded sink as a production solution for thousands of SSE connections**. If multiple tests share a class, instantiate per test or reset all state cleanly to avoid parallel interference.

### 11.3. HTTP Cancellation Test with a Server-Side Oracle

```java
@Test
void cancellingHttpSubscriptionReleasesServerStream()
        throws Exception {
    UUID jobId = UUID.randomUUID();

    Flux<ServerSentEvent<JobProgress>> liveEvents =
        client.get()
            .uri("/api/jobs/{id}/events", jobId)
            .accept(MediaType.TEXT_EVENT_STREAM)
            .retrieve()
            .bodyToFlux(new ParameterizedTypeReference<
                ServerSentEvent<JobProgress>>() {});

    StepVerifier.create(liveEvents)
        .then(() -> {
            assertThat(source.subscriberReady.await(
                5, TimeUnit.SECONDS)).isTrue();

            source.sink.tryEmitNext(new ProgressChange(
                "501", "progress",
                new JobProgress(jobId, 10, Instant.now())
            ));
        })
        .expectNextMatches(e ->
            "501".equals(e.id())
            && e.data() != null
            && e.data().percent() == 10)
        .thenCancel()
        .verify(Duration.ofSeconds(10));

    await()
        .atMost(Duration.ofSeconds(5))
        .untilAsserted(() ->
            assertThat(source.terminalSignal.get())
                .isEqualTo(SignalType.CANCEL));
}
```

This sample method belongs inside a **dedicated test class** injecting `ControllableProgressSource source` as the controller's `JobProgressSource` bean, along with `WebClient client` and AssertJ/Awaitility dependencies. Ensure the test source is active via `@TestConfiguration/@Primary` and not mixed with `DeterministicStreamConfig` from finite-stream tests. `Instant.now()` merely generates a sample timestamp; never assert absolute wall-clock times.

**Two reasons bounded waiting is required:** the server subscription is established asynchronously, and the client cancel signal takes a brief moment to propagate to the server. Never assert `terminalSignal` synchronously right after `thenCancel` before the runtime notifies the publisher.

### 11.4. Distinguishing "Cancel Arrived" from "Resources Released"

Receiving `SignalType.CANCEL` proves the signal reached the reactive publisher wrapped by `doFinally`. To prove nothing leaked, add further oracles:

- Listener removed from registry for `jobId`/subscription ID.
- Active stream counter returns to baseline.
- Database cursor/connection returned to pool.
- Scheduled heartbeat task disposed.
- Client queue discarded or bounded so it does not keep accumulating events.

With HTTP clients, cancelling does not automatically mirror browser `EventSource.close()`; they are distinct client APIs. When testing browser UI behavior, invoke real `eventSource.close()` and observe reconnect logic.

## 12. Server Completion: Should Reconnection Be Prevented?

For finite jobs, the server may emit:

```text
id: 103
event: completed
data: {"jobId":"22222222-2222-4222-8222-222222222222","percent":100}

```

Then the publisher calls `onComplete` and the HTTP response closes. `WebClient.bodyToFlux` receives `onComplete`. Yet browser `EventSource`, per SSE mechanics, usually attempts to reconnect whenever a stream closes without `close()` being called.

### Browser Client Design

```javascript
const source = new EventSource("/api/jobs/" + jobId + "/events", {
  withCredentials: true
});

source.addEventListener("progress", event => {
  const payload = JSON.parse(event.data);
  updateProgressBar(payload.percent);
});

source.addEventListener("completed", event => {
  const payload = JSON.parse(event.data);
  renderFinishedJob(payload);
  source.close(); // Stop auto-reconnect and release client resources.
});

source.onerror = () => {
  // Do not always treat error as job failure:
  // the browser may be auto-reconnecting after a network drop.
};
```

`withCredentials` and CORS/cookie policies must be configured properly when frontend and backend use different origins; this client snippet illustrates only closing behavior. Standard `EventSource` has no API to send arbitrary request headers; if the system requires bearer tokens in `Authorization`, choose a compatible auth strategy (cookies/sessions, proxy, custom header-capable client, etc.), and **never default to putting access tokens in query strings**.

### When Is HTTP 204 Useful?

If a client still reconnects with the last `Last-Event-ID` of an already-finished job, the server can recognize there is no remaining stream and return `204 No Content` to tell browser `EventSource` **to stop trying to reconnect**. This is an endpoint policy to test, not an automatic side effect of emitting `event: completed`.

### Contract-Compliant Server/Client State Transitions

| Job State | Server on GET | What Client Should Do |
| --- | --- | --- |
| Processing | `200 text/event-stream`, events/heartbeats | Keep stream open, auto-reconnect on drop |
| Just finished and emitted completed | `completed` event, then stream may close | Call `EventSource.close()` after handling |
| Client reconnects after job finished | `204` or replay completed per policy | Stop reconnecting on 204, or close after completed |
| Unauthorized job | Auth error before streaming | Do not treat as progress; handle auth error |
| Cursor too old | Snapshot/resync/`410` per contract | Load snapshot, reopen from new cursor |

**Do not treat** `event: done` or `[DONE]` as universal SSE rules: they are **application conventions**, not special built-in commands that browsers automatically recognize to close connections.

## 13. Reconnect, Last-Event-ID, and Event Replay

When browser `EventSource` loses an open stream, it automatically opens a new request. If it previously received:

```text
id: 101
event: progress
data: {"percent":15}

id: 102
event: progress
data: {"percent":45}

```

the reconnect request includes:

```http
GET /api/jobs/22222222-2222-4222-8222-222222222222/events HTTP/1.1
Accept: text/event-stream
Last-Event-ID: 102
```

**Contract to define:** the server should replay events **strictly after ID 102** (such as 103), without requiring clients to track a hidden `offset`. Still, `Last-Event-ID` is client-supplied input: verify the ID belongs to an authorized job/tenant/user, falls within retention, and cannot be forged to skip critical events.

### 13.1. Querying from a Durable Event Log

A simple design stores each event with a per-job increasing sequence:

```sql
-- Illustrative schema; real migrations belong to the app.
CREATE TABLE jobs (
    id UUID PRIMARY KEY,
    status TEXT NOT NULL
);

CREATE TABLE job_events (
    job_id UUID NOT NULL REFERENCES jobs(id),
    sequence BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    percent INTEGER NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (job_id, sequence)
);

CREATE INDEX idx_job_events_recent
    ON job_events (job_id, sequence);
```

Example query for a numeric cursor:

```sql
SELECT sequence, event_type, percent, occurred_at
FROM job_events
WHERE job_id = :jobId
  AND sequence > :lastSequence
ORDER BY sequence ASC;
```

If the server emits `id: <sequence>`, tests must verify that sequences increase **per job** and queries filter by `job_id`; missing that filter leaks data across jobs. Do not assume a global system sequence is gap-free if DB transactions roll back; monotonic ordering per policy suffices.

### 13.2. Race Between Replay and Live Subscription

A subtle bug:

1. Server queries events `>102` in PostgreSQL, currently returning 103.
2. Event 104 commits.
3. Server **then** subscribes to Kafka/live source.
4. Event 104 was missed by the old query and never delivered to the new subscriber → **lost event**.

```mermaid
sequenceDiagram
    participant Client as Reconnect client
    participant API as SSE server
    participant DB as PostgreSQL
    participant Live as Live event source
    Client->>API: Last-Event-ID: 102
    API->>DB: SELECT sequence > 102
    DB-->>API: event 103
    Note over API,Live: Event 104 emitted during handoff
    API->>Live: Subscribe live
    Live-->>API: event 105
    API-->>Client: 103, 105 (missed 104)
```

**Design an explicit solution:** use a continuously readable log/offset, subscribe live first and then read backlog with sequence deduplication, or use a source supporting consumer offset/replay. Tests must inject an event right at the handoff boundary to prove **event 104 is never lost and duplicates never violate policy**.

### 13.3. Old Events Beyond Retention

If event 102 has been purged:

- The API can send a current-state snapshot and start streaming from the new cursor.
- Or return `410 Gone`/a specified error code telling the client to reload a snapshot.
- Or emit a `resync-required` event carrying actionable instructions for the client.

Never silently return `200` with an empty stream leaving the user stuck at 45% with no hint to reload. Pick one policy, put it in the contract, and test it.

### 13.4. Testing `Last-Event-ID`

```java
Flux<ServerSentEvent<JobProgress>> resumed = client.get()
    .uri("/api/jobs/{id}/events", jobId)
    .header("Last-Event-ID", "102")
    .accept(MediaType.TEXT_EVENT_STREAM)
    .retrieve()
    .bodyToFlux(new ParameterizedTypeReference<
        ServerSentEvent<JobProgress>>() {});

StepVerifier.create(resumed)
    .expectNextMatches(e -> "103".equals(e.id()))
    .thenCancel()
    .verify(Duration.ofSeconds(10));
```

This test requires a real test source/storage holding event `103` after cursor `102`; never use Section 9's deterministic source if it ignores `lastEventId` and then claim replay was verified.

### 13.5. Duplicate Events and Idempotent Clients

SSE reconnects can replay the last event if the cursor wasn't updated yet or the backend uses an at-least-once source. For progress updates, "ignore sequences older than or equal to the latest seen" works well; for events triggering business actions like charging money, never rely solely on UI event handling for exactly-once guarantees. Server/business consumers need idempotency at the source of truth.

## 14. Heartbeats and Idle Timeouts: When Does the Connection Close?

An SSE connection can sit quiet for several minutes. Even while the server is healthy, a gateway may treat an HTTP response with zero bytes as idle and drop the connection. Heartbeat comments prevent some **idle timeouts**, yet multiple layers are involved:

| Layer | Timeout / Limit | What Tests Should Watch For |
| --- | --- | --- |
| Browser/HTTP client | Network/response read timeout | Does it auto-reconnect? Is backoff bounded? |
| Reverse proxy/gateway | Idle timeout, response buffering | Do heartbeats actually reach the client? |
| Web server | Async request timeout, connection idle timeout | How long before connections are terminated? |
| Load balancer | Idle connection timeout | Heartbeat interval must be below threshold with margin |
| Application | Job TTL, subscription timeout | When does business logic close the stream? |
| Kafka/DB source | Lag, consumer timeout, retention | Do not confuse lost events with HTTP timeouts |

### 14.1. Measure Behavior, Not Exact Milliseconds

A 15-second heartbeat does not guarantee bytes arrive across a proxy at every exact 15,000 ms mark: scheduler jitter, buffering, and congestion occur. Tests should verify **acceptable bounds and end conditions**, rather than asserting exact timestamps.

Example oracle:

```text
Given: SSE connection is open while job has no new progress yet.
When: more than one configured heartbeat period elapses.
Then: the network client receives comment/bytes or
      the proxy does not drop the connection under test conditions.
And: no fake business event is emitted and Last-Event-ID is unchanged.
```

If a `WebClient` decoder only yields `ServerSentEvent` items containing data, heartbeat comments may not surface as business items; when verifying raw heartbeat bytes, inspect the raw stream or add server instrumentation.

### 14.2. Do Not Mistake Heartbeats for Proof of Liveness

A heartbeat comment only proves the server *attempted* to write bytes. A link can be half-open; the server might not detect the disconnect until a subsequent write or timeout. Clean up whenever the runtime reports cancel/error/timeout, and enforce subscription duration limits and resource quotas.

### 14.3. Controlled Network Failure Tests

When testing TCP/proxy boundaries rather than just Reactor cancellation:

1. Start an embedded server on an ephemeral port.
2. Place a test fault proxy (only if genuinely needed) between `WebClient` and server.
3. Open the stream and read the first event.
4. Cut the network at the proxy or close the HTTP response on the client.
5. Verify client reconnect/failure behavior per policy and confirm the server decrements active subscriptions without leaks.

Never conclude `StepVerifier.thenCancel()` tests TLS, DNS, gateway, or network partition failures. Those belong in dedicated integration/soak tests.

## 15. Spring MVC SseEmitter: Same Contract, Different Lifecycle from WebFlux

A Spring MVC/Servlet application can use `SseEmitter` instead of `Flux`:

```java
import java.io.IOException;
import java.util.UUID;

import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;

@RestController
@RequestMapping("/api/jobs")
class MvcJobEventsController {

    private final JobEmitterRegistry registry;

    MvcJobEventsController(JobEmitterRegistry registry) {
        this.registry = registry;
    }

    @GetMapping(
        path = "/{jobId}/events",
        produces = MediaType.TEXT_EVENT_STREAM_VALUE
    )
    SseEmitter events(@PathVariable UUID jobId) {
        SseEmitter emitter = new SseEmitter(30_000L);

        registry.add(jobId, emitter);

        emitter.onCompletion(
            () -> registry.remove(jobId, emitter));

        emitter.onTimeout(() -> {
            registry.remove(jobId, emitter);
            emitter.complete();
        });

        emitter.onError(error ->
            registry.remove(jobId, emitter));

        return emitter;
    }
}
```

`JobEmitterRegistry` is a **hypothetical** application-designed component storing emitters per job with thread-safe `add/remove`. The code above does not emit events by itself; a worker/registry sender pushes like this:

```java
try {
    emitter.send(
        SseEmitter.event()
            .id("103")
            .name("progress")
            .data(
                new JobProgress(jobId, 45, Instant.now()),
                MediaType.APPLICATION_JSON
            )
    );
} catch (IOException | IllegalStateException ex) {
    registry.remove(jobId, emitter);
    emitter.completeWithError(ex);
}
```

This sender snippet also assumes `emitter`, `registry`, and `jobId` live in a real service. Ensure you never send concurrently to the same emitter unsafely and never retain emitters belonging to closed clients in the registry.

### 15.1. Callbacks Are Not Equivalent

| Callback / Call | Meaning | What Tests Must Remember |
| --- | --- | --- |
| `emitter.send(...)` | Sends an event or comment to the response | I/O errors can reveal client disconnects |
| `emitter.complete()` | Requests completion of the async response | Browser `EventSource` may still reconnect |
| `emitter.completeWithError(...)` | Terminates with error | Response may already be committed; status often cannot change |
| `onCompletion(...)` | Async request finished | Registry cleanup |
| `onTimeout(...)` | Container signals async request timeout | Do not measure exact milliseconds; clean up |
| `onError(...)` | Async request failed | Cleanup; callbacks arrive per container lifecycle |

Cleanup callbacks should be **idempotent** because timeout, error, and completion can fire for the same request. Registries must be thread-safe. Under Servlet MVC, `SseEmitter` lacks Reactive Streams backpressure like `Flux`; load tests and bounded queues/emitter limits are even more critical.

### 15.2. MVC Timeout Is Not Business Completion

`new SseEmitter(30_000L)` configures an async timeout (subject to container/config). When it expires, never send a fake `completed` event if the real job is still running. Clients may reconnect with `Last-Event-ID`. Distinguish "HTTP stream timed out" from "job failed/finished".

### 15.3. Testing MVC Async

`MockMvc` offers `asyncStarted()` and `asyncDispatch(...)`, which work well for **finite** MVC async endpoints. However, a long-lived SSE stream may never complete its dispatch; if a test always calls `asyncDispatch` and waits for completion, it can hang. For lifecycle and disconnects, a real HTTP client against `RANDOM_PORT` is usually clearer.

```java
MvcResult result = mvc.perform(
        get("/api/jobs/{id}/events", jobId)
            .accept(MediaType.TEXT_EVENT_STREAM))
    .andExpect(request().asyncStarted())
    .andReturn();

// Only call asyncDispatch if the controller/fixture is actually
// designed to complete; never use it on an infinite stream.
```

## 16. Backpressure and Slow Clients: Do Not Let Streams Exhaust RAM

Browser `EventSource` provides no application-level API to signal per-event demand to the server. Reactive Streams enforces backpressure inside the server pipeline, yet **does not automatically guarantee** bounded memory end-to-end from Kafka → DB → HTTP → browser.

Risks:

- Source produces 10,000 events/s while a client reads 10 events/s.
- Application buffers unboundedly per connection → OOM.
- A slow client holds large pending byte buffers in Netty/Servlet queues.
- Broadcasting job events to 2,000 clients leaves 2,000 uncleaned queues/schedulers.
- Client disconnects yet the event source stays subscribed to Kafka/listeners.

### Choosing an Explicit Strategy

| Data Kind | Suitable Strategy | Characteristic Test |
| --- | --- | --- |
| Continuously updating progress | Keep latest snapshot only or `onBackpressureLatest` | Slow client gets latest state without unbounded RAM growth |
| Audit/events requiring every record | Durable event log + cursor/replay | Zero lost events, explicit retention |
| Coalesceable notifications | Coalesce by key/time window | Preserves business semantics |
| Lossless streaming | Bounded buffer and error/reconnect signal | Overload triggers clear backpressure/failure |
| MVC `SseEmitter` registry | Cap emitters, queues, and cleanup | Client closes, registry shrinks properly |

Illustrative Reactor snippet:

```java
Flux<ProgressChange> bounded = source.eventsFor(jobId, cursor)
    .onBackpressureBuffer(
        128,
        dropped -> metrics.recordOverflow(jobId),
        BufferOverflowStrategy.ERROR
    )
    .doFinally(signal -> subscriptions.remove(jobId));
```

This is a **strategy template**, requiring `BufferOverflowStrategy` imports and real `metrics`/`subscriptions` definitions. `onBackpressureBuffer` does not solve TCP/proxy buffering and cannot restrain a source that ignores demand. Load/soak tests should monitor heap, connection counts, queue sizes, and CPU under slow subscribers.

### What Must Slow-Client Tests Assert?

1. Create a fast source emitting many progress events while a client intentionally reads slowly.
2. Measure pending items or lag/queue depth via application metrics.
3. Under a latest-only policy, assert the final event reflects the latest state without demanding every intermediate step.
4. Under a lossless policy, assert no sequence gaps; verify overflow triggers reconnect/replay or an explicit error.
5. Cancel the client and assert queues/subscriptions are released.

Never force `onBackpressureLatest` onto critical audit logs if dropping events is forbidden.

## 17. Data and Transactions: SSE Must Reflect Committed State

An anti-pattern: the service calls `sink.tryEmitNext(...)` **before PostgreSQL commits**. The SSE client receives `completed`, yet the transaction rolls back afterward. The UI reports false success.

```mermaid
sequenceDiagram
    participant S as Application service
    participant DB as PostgreSQL
    participant SSE as SSE subscriber
    S->>DB: BEGIN; UPDATE job=COMPLETED
    S-->>SSE: Emit completed (too early)
    DB-->>S: Constraint failure
    S->>DB: ROLLBACK
    Note over SSE,DB: Client saw completed, yet DB is not completed
```

### Recommended Consistency Contract

- Job status and corresponding events are saved inside the same PostgreSQL transaction when atomicity is required.
- Subscribers observe events **only after commit**, or else have explicit rules for tentative/provisional events.
- On reconnect, clients can query the durable event log or snapshot.
- Kafka/outbox publishers run post-commit; never treat an in-memory sink push as durable.

### Transactional Outbox

```text
BEGIN PostgreSQL transaction
  UPDATE jobs SET status='COMPLETED' WHERE id=...
  INSERT job_events(..., sequence=103, event_type='completed')
  INSERT outbox_events(..., event_id=...)
COMMIT
  ↓
Publisher reads committed outbox
  ↓
Kafka listener / local fan-out
  ↓
SSE client receives completed
```

A repository-only test proves a row was written/flushed; an API-to-DB test must verify committed data. An SSE integration test can verify **clients never receive `completed` before commit**, provided it controls transaction/worker progression deterministically rather than guessing with `sleep`.

### Limitations of `@TransactionalEventListener(AFTER_COMMIT)`

Spring can fire listeners post-commit via `@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)`. That prevents emitting events prior to rollback, yet in-memory events can still be lost if the process crashes right after DB commit and before publishing. For durable delivery or cross-instance fan-out, use an outbox/Kafka/event log by design.

**Test-specific caveat:** `@Transactional` on a JUnit test can cause `REQUIRED` application services to join the test's transaction, which rolls back by default; `AFTER_COMMIT` listeners never run. Therefore, when testing streams driven by post-commit events, **do not wrap the entire API/SSE test in a test-managed transaction**.

## 18. PostgreSQL Testcontainers: Verifying Replay After Commit

When the SSE contract uses `Last-Event-ID` backed by a DB event log, a real PostgreSQL container tests schemas, cursors, transactions, and replay data.

### 18.1. JUnit / Spring Boot Setup

```java
import org.junit.jupiter.api.Tag;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Tag("integration")
@Tag("sse")
@Tag("database")
@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@ActiveProfiles("test")
class JobSseReplayIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
            postgres::getUsername);
        registry.add("spring.datasource.password",
            postgres::getPassword);
    }

    // @Autowired JdbcTemplate, @LocalServerPort, WebClient
    // and fixture methods in the snippets below.
}
```

Assumes Spring Boot/Spring JDBC/PostgreSQL driver, Testcontainers JUnit/PostgreSQL, Docker, and application Flyway/Liquibase migrations are ready. `@DynamicPropertySource` binds the container's dynamic host/port instead of hardcoding `localhost:5432`.

### 18.2. Seeding Committed Fixtures

```java
UUID jobId = UUID.randomUUID();

jdbc.update(
    "INSERT INTO jobs(id, status) VALUES (?, 'RUNNING')",
    jobId
);

jdbc.update(
    """
    INSERT INTO job_events(
        job_id, sequence, event_type, percent, occurred_at
    ) VALUES (?, 101, 'progress', 15, ?),
             (?, 102, 'progress', 45, ?),
             (?, 103, 'completed', 100, ?)
    """,
    jobId, Timestamp.from(Instant.parse("2027-03-01T08:00:00Z")),
    jobId, Timestamp.from(Instant.parse("2027-03-01T08:01:00Z")),
    jobId, Timestamp.from(Instant.parse("2027-03-01T08:02:00Z"))
);
```

This fixture code belongs inside a test with `JdbcTemplate jdbc` and imports available. When the test method has **no `@Transactional`**, standard JDBC updates commit under project auto-commit/transaction defaults. If your project configures transactions differently, commit fixtures explicitly before another thread hits the HTTP endpoint.

### 18.3. Replay Test Over HTTP

```java
Flux<ServerSentEvent<JobProgress>> resumed = client.get()
    .uri("/api/jobs/{id}/events", jobId)
    .header("Last-Event-ID", "102")
    .accept(MediaType.TEXT_EVENT_STREAM)
    .retrieve()
    .bodyToFlux(new ParameterizedTypeReference<
        ServerSentEvent<JobProgress>>() {});

StepVerifier.create(resumed)
    .expectNextMatches(e ->
        "103".equals(e.id())
        && "completed".equals(e.event())
        && e.data() != null
        && e.data().jobId().equals(jobId)
        && e.data().percent() == 100)
    .thenCancel()
    .verify(Duration.ofSeconds(10));
```

**Scope note:** this is a valid replay test only if `JobProgressSource` **actually reads `job_events` from PostgreSQL** and filters `sequence > last`. It does not test live Kafka fan-out unless that path is active. If a finite stream auto-completes right after event 103, use `expectComplete()` instead of `thenCancel()` per policy.

### 18.4. Testing Rollbacks and Preventing False Events

An independent test can:

1. Create a committed job, open SSE, and wait for subscriber readiness.
2. Use the real application bean to start a transaction updating the job.
3. After inserting the event yet **before commit**, trigger a controlled failure to force rollback.
4. Verify `job_events` contains no bogus event after rollback.
5. Verify the subscriber never received a `completed` event from the failed transaction.

**Do not** assert "no event" immediately after triggering the error if publishers/workers may still be running. Synchronize on the transaction/job's terminal signal first, then check. For events that never arrive, negative assertions prove absence only **within a known window and condition**, never across infinite time.

## 19. Kafka and SSE: Fan-Out Topologies Need Extra Boundaries

When multiple Spring Boot instances serve SSE clients, events may flow as follows:

```mermaid
flowchart LR
    Worker["Progress worker"] --> PG[("PostgreSQL job_events + outbox")]
    PG --> Pub["Outbox publisher"]
    Pub --> Kafka[("Kafka Testcontainer")]
    Kafka --> C1["Application instance A"]
    Kafka --> C2["Application instance B"]
    C1 --> SSE1["SSE client A"]
    C2 --> SSE2["SSE client B"]
    Replay["Reconnect client"] --> PG
```

**Crucial note on Kafka consumer groups:** if two app instances share **the same consumer group**, each partition's record goes to only one consumer in that group; **do not assume every instance receives every event to fan out to its local SSE subscribers**. When every node needs relevant events, design a pub/sub topology (unique group per node, shared broker/cache, sticky routing, or another fan-out design) matching requirements.

### Testing by Layer

| Scenario | Real Boundary | Oracle |
| --- | --- | --- |
| Event saved after commit | Service → PostgreSQL/outbox | Row and event payload accurate |
| Kafka publish | Outbox publisher → Kafka container | Record key, topic, event ID |
| Kafka → SSE | Kafka listener → controller → WebClient | SSE frame with right event ID/type/data |
| Reconnect after drop | `Last-Event-ID` → DB log → SSE | Replay without drops or cross-tenant leaks |
| Two instances | Broker/fan-out and two server contexts | Subscribers on both nodes receive per topology |

With Kafka, isolate `eventId`/`jobId`, correlation IDs, consumer groups, and topics. Wait for results with Awaitility/StepVerifier under finite timeouts. When asserting a record **did not** emit an event, verify the listener already processed/acked or sent it to a DLQ before concluding.

### Client Lag and Retention

If a client disconnects for too long, Kafka and DB event retention may no longer cover replay. SSE cursors cannot recover purged history. Contracts must specify when clients must fetch a fresh snapshot and how truncated events are handled.

## 20. Authentication, CORS, and Security on Long-Lived Streams

An HTTP GET stream can stay open for tens of minutes, outliving short-lived access tokens or user permissions.

### Decisions to State Explicitly

- **Initial authentication:** cookies/sessions, tokens, or another mechanism supported by browsers and HTTP clients.
- **Job/tenant authorization:** never let clients supply another user's `jobId`.
- **CORS:** when frontend and backend differ in origin, configure `Access-Control-Allow-Origin`/credentials appropriately per environment; never combine wildcards with credentials carelessly.
- **Mid-stream permission changes:** decide whether active streams must be revoked/closed when permissions are revoked.
- **Reconnect:** re-verify permissions on the new request rather than relying on checks from the old connection.
- **DoS/quotas:** cap SSE connections per user/IP/tenant, buffer sizes, and timeouts.
- **Logs:** never print raw access tokens, PII, or signed URLs in event logs or metrics.

Standard browser `EventSource` **has no native API to attach arbitrary headers**. If the backend requires `Authorization: Bearer ...` and clients use native `EventSource`, pick another auth mechanism or use a transport library that supports headers. Avoid passing long-lived tokens in URL query strings where they leak into logs, history, and proxies.

### Data Safety Test

```text
Given: User A owns job A; User B has no access.
When: User B sends GET /api/jobs/{jobA}/events.
Then: Server rejects before opening any data-bearing stream.
And: Zero progress events for job A are sent to B.
When: User A reconnects with an old Last-Event-ID.
Then: Server re-validates authorization on reconnect.
```

With Spring Security, tests must provide valid principals/tokens and run the real filter chain when verifying security boundaries. A `@WebFluxTest` stripping security filters or mocking authorization may be valid for other slice goals, yet never proves the stream is secure.

## 21. Proxies, HTTP/1.1, HTTP/2, and Response Buffering

A WebFlux controller might emit events immediately while browsers behind a gateway see nothing. The cause is often **proxy buffering** or timeouts.

### Practical Risks

- Reverse proxies may buffer response chunks until a byte threshold before flushing.
- Gzip/compression/filters can delay byte delivery.
- HTTP/1.1 limits concurrent connections per browser/origin; multiple `EventSource` tabs on the same origin compete for connection slots.
- HTTP/2 multiplexing changes practical limits, though exact behavior depends on server/proxy configuration.
- Gateways/servers may enforce idle timeouts shorter than the heartbeat interval.
- A server might commit `200` headers before discovering an authorization/source failure, after which changing the HTTP status is no longer straightforward.

### Choosing Test Layers

1. **Local `RANDOM_PORT`:** proves controllers, codecs, and socket streaming inside Spring Boot.
2. **Staging through real proxy:** proves proxies do not buffer indefinitely, and heartbeats/timeouts/HTTP/2 behave properly.
3. **Browser E2E:** verifies `EventSource` reconnect, `close()`, credentials/CORS, and UI rendering.

Never run a single `MockMvc` test and claim production ingress handles streaming cleanly. When proxies/gateways represent a real risk boundary, include them in the test path.

## 22. When Can We Say a Connection Is "Closed"?

A common mistake is seeing a test call `cancel()` and immediately declaring "the server freed all resources". In reality there are at least five milestones:

```text
T0  Client calls EventSource.close() / cancels subscription / closes tab
    ↓
T1  HTTP transport receives FIN/RST or aborts response reading
    ↓
T2  Spring/Servlet/Netty runtime signals cancel, completion, timeout, or error
    ↓
T3  Application removes listener/emitter, disposes timers, frees queues
    ↓
T4  Background job processing proceeds according to its own policy
```

**Do not equate T3 with T4:** a user closing a progress page does not necessarily have intent or permission to cancel the server's **document-processing job**. The job may keep running and writing to the event log so the user can reconnect later. If the product requires "closing SSE cancels the job", that is a **separate business contract** requiring authentication, cancellation permissions, and dedicated tests.

### 22.1. Right Oracles for Termination Timing

| To Prove | Where to Observe? | Limitation |
| --- | --- | --- |
| Client stopped consuming | `Disposable.isDisposed()`, `EventSource` readyState/close, `StepVerifier` cancel | Does not prove server noticed yet |
| Server runtime received cancel | WebFlux `doFinally(CANCEL)` or servlet callbacks | Does not prove every resource was freed |
| Emitter/listener removed | Registry count scoped by subscription ID | Must verify other subscribers weren't removed |
| Heartbeat scheduler stopped | Disposable/active timer count | Does not stop background job unless specified by policy |
| No leaked connections | Before/after metrics/pool/socket counts within bounds | Must allow bounded cleanup, not instant assertion |
| Job finished | PostgreSQL committed status / terminal event | Does not mean HTTP socket closed |
| Browser stopped reconnecting | Observe zero reconnect requests after `close()` or HTTP 204 | Requires observation window and real browser client test |

### 22.2. Two-Subscriber Test: Closing A Must Not Affect B

A valuable integration test opens **two SSE connections** to the same `jobId`:

1. Clients A and B both subscribe; use readiness signals to confirm the server registered both.
2. Emit event 101; both A and B receive it.
3. Client A cancels; wait for registry count to drop from 2 to 1.
4. Emit event 102; B still receives it, while A receives nothing more on the cancelled subscription.
5. Client B cancels; wait for registry count to reach 0.

If a registry stores only one `SseEmitter` per `jobId` and A's cleanup deletes B as well, this test catches the bug. With WebFlux, track counts/subscription IDs per connection; avoid sharing a single `AtomicReference` oracle across two subscribers because B's cancel signal can overwrite A's.

### 22.3. Do Not Assert "No More Sends" Too Early

When A calls `cancel`, a frame already in the socket buffer before T0 may still be in flight; tests cannot demand clawing back bytes already written to the wire. What you verify is that **the server stops enqueueing/sending new events to the cancelled subscriber once cancellation is observed** and frees resources. Use event IDs/correlation to distinguish events emitted **after** T2 from previously buffered bytes.

### 22.4. Measuring Cleanup Latency with a Bound

```java
clientSubscription.dispose();

await()
    .atMost(Duration.ofSeconds(5))
    .pollInterval(Duration.ofMillis(50))
    .untilAsserted(() ->
        assertThat(subscriptionRegistry.activeFor(jobId))
            .isZero());
```

This snippet is a skeleton: `clientSubscription` and `subscriptionRegistry` come from your app/test. The 5-second timeout is an **illustrative bound**, not an unmeasured production SLA. Asserting the **job-specific subscription count** is safer than asserting the server-wide active stream total when parallel tests open connections concurrently.

## 23. Testing Errors While a Stream Is Open

Ordinary endpoints return HTTP 500 if an exception occurs before sending a response. With long-lived SSE, errors can occur **after the server already sent 200 headers and several events**. You can no longer simply rewrite the HTTP status to 500.

### Error Timings to Distinguish

| Timing | Example | Behavior and Oracle |
| --- | --- | --- |
| Before opening/committing stream | Job missing, unauthorized | Return HTTP 404/403/401 appropriately, leak zero events |
| Right at stream startup | Backend source fails initialization | Framework status/error while uncommitted; do not assume 500 JSON for all errors |
| After event 101 was sent | Kafka source disconnects | SSE error event if contract allows, or HTTP stream error/close and reconnect |
| On client disconnect | `IOException` in `SseEmitter.send` or reactive cancel | Clean up listener/queue; do not log endlessly as business failures |
| On heartbeat write failure | Socket/proxy closed | Detect error and release resources |
| After terminal event | Stream not closed / keeps reconnecting | Verify `completed`/`close()`/204 policy |

### Do Not Confuse `event: error` with HTTP Status

```text
event: error
data: {"code":"SOURCE_UNAVAILABLE","retryable":true}

```

This is **an SSE business/application event** inside an HTTP response that may still carry status `200`, not an HTTP 500. Clients handle the payload and close or reconnect per contract. Never put stack traces or sensitive database details inside SSE `data`.

### Testing Failure After Emitting One Event

A mock test source:

```java
Flux<ProgressChange> failingStream = Flux.concat(
    Flux.just(new ProgressChange(
        "101", "progress",
        new JobProgress(jobId, 10, fixedInstant)
    )),
    Flux.error(new IllegalStateException("source unavailable"))
);
```

When run over real HTTP, tests should assert:

1. First event `101` can arrive.
2. Stream then stops/errors according to the implementation's design.
3. Server cleaned up the subscription.
4. No fake `completed` event was emitted.
5. Browser/consumer reconnects or reports failure per policy.

Never assert a new `500` status **after HTTP 200/headers have committed**. Separate early-error tests from mid-stream-error tests.

## 24. Designing Fixtures, Clocks, and Timeouts for Stable CI

### 24.1. Never Use Sleeps as Ordering Evidence

Anti-pattern:

```java
Thread.sleep(2000);
assertThat(receivedEvents).hasSize(2);
```

Loaded CI runners may run slowly; conversely, fast runs can hide races before assertions execute. Use readiness latches, test-controlled sources, `StepVerifier`, Awaitility, and finite timeouts.

### 24.2. Virtual Time vs. Network Time

`StepVerifier.withVirtualTime(...)` works well for testing `Flux.interval`, timers, and retry backoff **inside Reactor components built to accept virtual schedulers**. It **does not fast-forward clocks in Netty sockets, browsers, gateways, or PostgreSQL containers**. For HTTP streaming integration, use realistic bounded timeouts and deterministic sources. Keep timing-heavy scheduling logic in fast component tests using virtual time.

### 24.3. Controllable Data and Clocks

- Use unique `UUID.randomUUID()` per test for `jobId`, `requestId`, and `eventId` to avoid collisions across classes.
- Use `Clock.fixed(...)` or fixed `Instant` values when asserting timestamps in DTOs/golden JSON.
- Use explicit sequences `101,102,103` for ordering rather than relying on millisecond timestamp resolution.
- Use test publishers that emit events after receiving readiness signals.
- Never let an async source from test A keep emitting into test B's server or consumer.

### 24.4. Do Not Let Test Transactions Mask Commits

With `@SpringBootTest(webEnvironment=RANDOM_PORT)`, the HTTP server typically processes requests on another thread; uncommitted fixtures inside a test-managed `@Transactional` are invisible. When SSE tests read `jobs`/`job_events` from the DB, seed and commit before the request. Clean up afterward by test-specific job ID or isolated database/schema.

With synchronous Spring MVC `MockMvc`, a `@Transactional(REQUIRED)` service method can join the test transaction; an assertion on the same thread reads uncommitted data before the test rolls back. Never use that setup to claim "SSE emits only after application commit".

### 24.5. Context Caching and Container Lifecycles

Spring TestContext caches `ApplicationContext` across test classes; Testcontainers `@Container static` fields are normally stopped after the class finishes. A cached context holding an old datasource/connection can point to a stopped container. Align container lifecycles with context caching or use `@DirtiesContext` intentionally—never as a substitute for cleaning up SSE event sources.

### 24.6. Clean Up Subscriptions Before Ending the Test

Every streaming test must have a clean exit:

- Finite sources finish with `onComplete`.
- Tests cancel open subscriptions via `thenCancel()`/`dispose()`.
- Browser E2E tests call `EventSource.close()`.
- HTTP server/emitter registries are verified clean.

**Never leave an infinite stream running in the JVM** when moving to the next test; it can hang the suite, leak threads/connections, and emit stray events.

## 25. Complete SSE Testing Matrix

| # | Scenario | Minimum Scope | Required Evidence |
| --- | --- | --- | --- |
| 1 | HTTP 200 + right media type | Real HTTP server / WebTestClient | `text/event-stream` |
| 2 | `id/event/data` framing & UTF-8 | HTTP/codec | 3 frames parsed properly, not merged |
| 3 | Multi-line `data` | SSE parser/HTTP | Result preserves newlines accurately |
| 4 | Heartbeat comment | HTTP/raw/codec | Bytes/comment present; not a business event |
| 5 | 3 events then server complete | WebClient + StepVerifier | Ordered events, `onComplete`, cleanup |
| 6 | Long-lived stream, client cancel | HTTP integration | `CANCEL` reaches server, listener released |
| 7 | Two subscribers, one closes | HTTP integration | Remaining subscriber keeps receiving |
| 8 | Browser closes after `completed` | Browser/client E2E | Stops reconnecting |
| 9 | Server returns 204 on reconnect | Browser/HTTP | `EventSource` halts reconnects |
| 10 | Network drop then reconnect | Browser/network test | `Last-Event-ID` sent/read per policy |
| 11 | Replay from cursor 102 | Source + PostgreSQL + HTTP | Receives only events > 102 |
| 12 | Event right at replay/live handoff | Concurrency integration | Zero events dropped between sources |
| 13 | Cursor older than retention | API/source | Snapshot/resync/410 per contract |
| 14 | Source errors after first event | HTTP lifecycle | No fake `completed`; cleanup runs |
| 15 | Idle timeout / gateway buffering | Staging/proxy test | Heartbeats pass through without illicit buffering |
| 16 | Unauthorized client | Security + HTTP | Blocked before any events leak |
| 17 | DB transaction rollback | PostgreSQL + source | Rolled-back terminal event never emitted |
| 18 | Kafka fan-out | Real Kafka + SSE | Accurate topic/consumer topology, payload/cursor |
| 19 | Slow consumer | Performance/concurrency | Bounded buffer, overflow handled per policy |
| 20 | CI cleanup/isolation | Suite | No leaked threads, subscriptions, containers, fixtures |

**Not every test needs every layer.** Keep many small tests for sources/parsers/handlers, targeted live-socket integration tests for key lifecycles, and staging/soak tests for proxies/networks where risk warrants.

## 26. Anti-Patterns Producing "False-Positive" SSE Integration Tests

| Anti-pattern | Evidence Gap | Fix |
| --- | --- | --- |
| Asserting only HTTP 200 | Unknown whether any event arrives | Verify media type, id/type/data, and order |
| Using `collectList().block()` on infinite `Flux` | Test hangs | Deliberate `take(n)` or `StepVerifier.thenCancel` |
| Calling `controller.events()` directly and calling it an HTTP test | Skips sockets and HTTP codecs | Use `RANDOM_PORT` when network matters |
| Faking business events with `Flux.just` and claiming DB/Kafka tested | Source is fake | Write separate tests with real PostgreSQL/Kafka |
| Putting `@Transactional` on MockMvc test and asserting post-commit events | Test rolls back, after-commit never runs | Use real application transactions |
| Equating server `onComplete` with permanent client close | Browser can reconnect | Client `EventSource.close()` or 204 policy |
| Cleaning up only in `doOnComplete` | Client cancel skips it | `doFinally` cleaning up CANCEL/ERROR |
| Assuming client cancel frees server resources instantaneously | Signal propagation has latency | Poll registry/metrics with bounded timeout |
| Testing `Last-Event-ID` with fixed source ignoring cursor | Replay is fake | DB-backed source, assert events after cursor |
| Skipping tests for events during replay/live handoff | Events can silently disappear | Test the handoff race explicitly |
| Fixed sleep then asserting zero events | Source might just be slow | Terminal processing signal + bound |
| Storing one emitter/registry entry per job | Closing A drops B | Two-subscriber test |
| Unbounded `Flux` buffers | OOM under load | Bounded policy and slow-consumer tests |
| Treating heartbeats as business data | UI processes fake events | Comment heartbeats and compliant parser |
| Expecting HTTP 500 after HTTP 200 committed | Cannot change status after commit | Test SSE error/close/reconnect policy |
| Emitting events before DB commit | UI shows rolled-back state | Emit post-commit/outbox and test atomicity |
| Putting two instances in one Kafka consumer group expecting broadcast | Kafka load-balances within group | Design proper fan-out topology |
| Cleanup via `TRUNCATE` in shared DB | Deletes other tests' fixtures | Unique UUIDs and selective cleanup |
| Running tests manually only | CI misses regressions | Tag/task/test counts enforced in pipeline |

## 27. Diagnostic Flowchart When SSE Breaks or Fails to Close

```mermaid
flowchart TD
    A["SSE client missing events / stream hangs"] --> B{"HTTP status & media type right?"}
    B -->|No| C["Routing, security, Content-Type, codec"]
    B -->|Yes| D{"Is source emitting data?"}
    D -->|No| E["Subscription readiness, DB commit, Kafka, backpressure"]
    D -->|Yes| F{"Do bytes reach client on time?"}
    F -->|No| G["Proxy buffering, compression, heartbeat, flush"]
    F -->|Yes| H{"Client parser/cursor right?"}
    H -->|No| I["Frame, id, event, data, Last-Event-ID"]
    H -->|Yes| J{"Stream cleaned up on close?"}
    J -->|No| K["doFinally/CANCEL, SseEmitter callbacks, registry"]
    J -->|Yes| L["Review test timing and assertions"]
```

### Symptom Table

| Symptom | Possible Cause | Priority Evidence |
| --- | --- | --- |
| `200` yet zero events arrive | Source not subscribed, proxy buffering, missing flush | Server emit metrics and raw HTTP bytes |
| UI sees duplicate events after reconnect | At-least-once replay, stale cursor | `Last-Event-ID`, event IDs, dedup policy |
| Event lost right on reconnect | Race between replay query and live subscribe | Event log sequence, handoff trace |
| Browser keeps reconnecting after completed | Client omitted `close()`, server only completed | Browser network requests, terminal handler |
| Heartbeats not seen | Filtered by decoder, scheduler inactive, proxy buffer | Raw bytes/server logs |
| Stream closes after 60 seconds | Gateway/server async/idle timeout | Timeout config across every hop |
| Browser runs out of connections | Too many HTTP/1.1 `EventSource` tabs on same origin | Network tab, connection pooling |
| Active subscriptions never drop | Cleanup only on complete, missing CANCEL | `doFinally`/registry metrics |
| Job cancelled unexpectedly when user closes tab | Conflating stream lifecycle with business job | Domain cancellation policy |
| Passes alone, fails in suite | Shared source, static counters, context cache, fixtures | Correlation ID, per-test ownership |
| CI hangs | Waiting on infinite Flux or missing test timeout | Thread dump, `StepVerifier` timeout |
| DB says RUNNING while UI shows completed | Emitted before commit/rollback | Transaction logs and event source |
| Only node A receives events | Kafka consumer topology or local fan-out | Topic/group/offset and per-node subscribers |
| Security test sees another job's data | Missing tenant/job filter on replay | Auth principal, query constraints |

### Operational Observability

Useful metrics: active SSE connection count, events sent, completion/cancel/error rates, durations, queue depth, subscriber lag, reconnect attempts, out-of-retention cursors, source/Kafka errors, and gateway-terminated streams. Avoid unbounded-cardinality metric labels like `jobId` or `userId`; keep trace/correlation IDs in controlled logs.

When logging, never print raw tokens, PII, or full user `data` payloads. Logging subscribe/cancel timestamps and sequence IDs enables race analysis without leaking secrets into reports.

## 28. Practice Exercise: "Disconnect Viewer Without Killing the Job"

### Context

An application exposes `GET /api/jobs/{jobId}/events`, with a source reading a PostgreSQL event log and Kafka fan-out. A job runs for one minute, emitting progress 10%, 30%, 70%, and completed 100%. The UI opens `EventSource`, and users sometimes close the tab and later return.

### Tasks

1. Define the SSE `id/event/data/retry` contract with ID ordering and JSON schema.
2. Write an HTTP integration test using a finite 3-event source verifying media type, type/data/ID, and completion.
3. Write a client `thenCancel()` test after one event and assert server registry cleanup.
4. Open two subscribers; disconnect A and assert B still receives the next event.
5. Design a replay query `sequence > Last-Event-ID` and verify ID 102 yields only 103/104.
6. Create a race test where event 104 lands between the replay query and live subscribe.
7. Trigger a transaction rollback before emitting `completed`; client must never see a false `completed`.
8. Test HTTP server completion with browser `EventSource`: to stop reconnects, UI calls `close()` or the server returns 204 on reconnect per policy.
9. Add comment heartbeats and verify they are not treated as business events.
10. Build a slow subscriber with a bounded buffer and observe overflow/cleanup.

### Recommended Minimum Test Suite

| Test Name | Given | When | Then |
| --- | --- | --- | --- |
| `streamsFiniteEvents` | Deterministic source 101,102,103 | `WebClient` subscribes | Three accurate frames, `onComplete` |
| `clientCancelReleasesRegistry` | Live source with subscriber | Receive 101 then cancel | Registry count returns to 0 |
| `otherSubscriberContinues` | A and B on same job | A disconnects, emit 102 | B gets 102, A cleaned up |
| `replaysAfterCursor` | PostgreSQL holds events 101..103 | Request `Last-Event-ID: 102` | Receives only 103 per contract |
| `doesNotEmitRolledBackCompletion` | Job RUNNING, transaction fails | Attempt update completed then roll back | DB RUNNING, no completed event |
| `stopsReconnectingAfterCompleted` | Browser `EventSource` | Receives terminal event | Client calls close, no extra GETs |
| `releasesTimedOutEmitter` | MVC `SseEmitter` sends no data | Async timeout | Cleanup callbacks run, emitter removed |
| `handlesExpiredCursor` | Retention purged 101 | Reconnect with 101 | Snapshot/resync/410 per policy |

### Fault-Detection Drill

Deliberately introduce these bugs one at a time on an experimental branch:

- Omit `id` from SSE frames.
- Use `Flux.never()` while the test still waits on `verifyComplete()`.
- Clean up the registry only inside `doOnComplete`.
- Forget `eventSource.close()` inside the `completed` handler.
- Replay from `sequence >= last` instead of `>` without deduplication.
- Omit `jobId` or tenant filtering in the replay query.
- Emit `completed` before transaction commit.
- Put two app instances in the same Kafka consumer group while expecting every node to get every record.

Each bug should break a test **on the assertion guarding that invariant**, rather than merely timing out because the test lacked an exit path. Revert changes after practicing.

### Self-Assessment Questions

1. How does SSE differ from HTTP polling and WebSocket?
2. Which fields make up an SSE frame, and what role does the blank line play?
3. Why is a comment heartbeat not a business event?
4. How does `id:` differ from an `eventId` field inside JSON `data`?
5. Does server `onComplete` automatically stop browser `EventSource` from reconnecting?
6. What does HTTP `204` mean to `EventSource` reconnection?
7. How do `doOnComplete` and `doFinally(CANCEL)` behave differently when a client closes a tab?
8. Which server-side oracles can an HTTP test use to prove resource cleanup?
9. Why is calling `collectList()` on an infinite stream dangerous?
10. Which event can be lost between querying replay history and subscribing live?
11. When a client sends an expired `Last-Event-ID`, what should the server do?
12. Which cleanup callbacks must be registered when using `SseEmitter`?
13. Does browser `EventSource` apply application-level backpressure to the server?
14. Why can `@Transactional` on a test hide bugs around emitting events before/after commit?
15. Why does sharing one Kafka consumer group fail to fan out to all application instances?
16. Is `MockMvc` sufficient to test gateway buffering and idle timeouts?
17. How does an SSE error event differ from HTTP status 500?
18. Why does client stream cancellation not automatically require cancelling the business job?

## 29. Checklist Before Adding SSE Integration Tests to CI

- [ ] Explicit contract for `text/event-stream`, event types, JSON schemas, cursors, retention, and termination policy.
- [ ] HTTP status and `Content-Type` verified before consuming the stream.
- [ ] Frame tests distinguish `id`, `event`, `data`, `retry`, comments, and blank lines.
- [ ] Fixtures use isolated UUIDs/job IDs and sequences without cross-test coupling.
- [ ] Finite tests include `expectComplete` and a total bounded timeout.
- [ ] Long-lived stream tests cancel/close cleanly without hanging.
- [ ] Server-side oracle verifies cancellation and resource cleanup; never cancel on client alone and conclude.
- [ ] Two subscribers on the same job: closing one never closes the other.
- [ ] HTTP stream completion distinguished from browser auto-reconnect.
- [ ] Where clients must stop reconnecting, `EventSource.close()` or HTTP 204 policy is tested.
- [ ] Reconnect tests pass `Last-Event-ID` and verify cursor replay accuracy.
- [ ] Expired cursors, duplicate delivery, and replay/live handoff races are handled.
- [ ] Heartbeats never create fake business events or alter event IDs.
- [ ] Timeouts and proxy buffering are tested at the real boundary when needed.
- [ ] With MVC `SseEmitter`, completion/timeout/error callbacks and idempotent cleanup are tested.
- [ ] With WebFlux, sources do not block the event loop and enforce buffer/overflow policies.
- [ ] Slow clients, connection quotas, and active subscription metrics are covered.
- [ ] Events reflect real DB commits; rollbacks never emit false `completed` events.
- [ ] Test-managed transactions are never substituted for application commits in API tests.
- [ ] PostgreSQL Testcontainers runs real migrations when testing event logs/replay.
- [ ] Kafka listeners/producers run against a real broker when proving event delivery.
- [ ] With multiple app instances, fan-out topology is tested accurately across Kafka consumer groups.
- [ ] Security/CORS enforces job/tenant authorization on connect and reconnect without leaking bearer tokens in URLs/logs.
- [ ] Tests introduce zero leaks: all subscriptions/emitters/executors are stopped and cleaned up.
- [ ] Spring TestContext cache and Testcontainers lifecycles stay compatible across classes.
- [ ] CI discovers and runs the right test groups, retaining test counts and sanitized logs/metrics.

## 30. Summary

**SSE is a long-lived HTTP response, so test validation cannot stop at HTTP 200 or the first few JSON objects.** A strong integration test clarifies **who owns the stream**, **which frames emit in what order and with which IDs**, **what happens when browsers reconnect**, **when the server may close**, and **which resources must be freed after cancel, error, or timeout**.

Separate evidence across matching levels: unit/component tests for event mapping and Reactive Streams, HTTP integration tests for `text/event-stream`/codecs and cancellation, PostgreSQL/Kafka Testcontainers for post-commit events, cursors/replay, and fan-out, and browser/proxy tests for `EventSource.close()`, CORS, timeouts, and buffering. Never confuse server `onComplete` with stopping browser reconnects, never confuse stream cancellation with cancelling a business job, and never confuse pre-commit emissions with durable events.

Combining JUnit, Spring TestContext, WebClient/StepVerifier, Spring MVC `SseEmitter` or WebFlux, Testcontainers, isolated fixtures, bounded waits, and resource-cleanup oracles lets your suite verify **both stream contents and exact connection termination timing** reliably in CI.

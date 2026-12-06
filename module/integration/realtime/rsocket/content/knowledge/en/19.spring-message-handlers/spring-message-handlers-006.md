# Handling Request-Response with Mono and Fire-and-Forget with Mono<Void>

In Spring Messaging for RSocket, the reactive type returned by an @MessageMapping method represents the result produced by the handler. For request-response, the handler typically returns Mono<T> to emit exactly one response object. For fire-and-forget, the handler returns Mono<Void> to represent asynchronous processing without producing a response payload.

These two types look similar because both use Mono, but their protocol semantics differ. Request-response lets the requester receive the result or error of the interaction. Fire-and-forget sends only a one-way request; the requester receives no response payload confirming that business processing completed. This lesson walks through implementing both sides using Spring Boot, @MessageMapping, and RSocketRequester.

## Learning Objectives

After this lesson, learners will be able to:

- Explain how Spring maps an RSocket route to an @MessageMapping method.
- Write a request-response handler returning Mono<T>.
- Write a fire-and-forget handler returning Mono<Void>.
- Invoke request-response with RSocketRequester.retrieveMono(...).
- Send fire-and-forget with RSocketRequester.send().
- Handle validation, empty results, errors, and timeouts.
- Distinguish completion of the send operation from server-side business acknowledgement.
- Design idempotency, testing, and observability for one-way interactions.

## 1. How Does Spring Map Requests to Handlers?

The client sends an RSocket request with routing metadata. Spring uses the route to find the method annotated with @MessageMapping. The frame interaction type determines how the request is executed; the method signature tells Spring how the handler will emit results.

| Interaction | Server-side handler | Client-side API | Protocol outcome |
|---|---|---|---|
| Request-response | Mono<T> | retrieveMono(T.class) | One response payload |
| Fire-and-forget | Mono<Void> | send() | No response payload |
| Request-stream | Flux<T> | retrieveFlux(T.class) | Multiple response payloads |
| Request-channel | Flux<T> input and/or output | requestChannel(...) | Exchange of payload streams |

@MessageMapping binds a route to a method. For example, the route devices.status can handle status queries, while the route devices.events accepts one-way events.

~~~mermaid
flowchart LR
    C[Client RSocketRequester] --> ROUTE[Routing metadata]
    ROUTE --> M[Spring @MessageMapping]
    M --> TYPE{Interaction type}
    TYPE -->|REQUEST_RESPONSE| RR[Handler Mono<T>]
    RR --> RESP[Response payload]
    RESP --> C
    TYPE -->|REQUEST_FNF| FNF[Handler Mono<Void>]
    FNF --> DONE[Server-side processing completes]
    DONE -. no response payload .-> C
~~~

Key point to remember: both Mono<T> and Mono<Void> describe a reactive result that can complete asynchronously. However, only Mono<T> emits a value to create a response payload. Mono<Void> completes without emitting a value.

## 2. Creating DTOs for Requests and Responses

Using clear DTOs helps client and server agree on a schema. For example, a client queries device status by deviceId and receives the current status:

~~~java
import jakarta.validation.constraints.NotBlank;

public record DeviceStatusQuery(
        @NotBlank String deviceId
) {}

public record DeviceStatus(
        String deviceId,
        String state,
        long updatedAt
) {}
~~~

For one-way events, include an event ID to support deduplication when the producer has to resend after a failure:

~~~java
import jakarta.validation.constraints.NotBlank;

public record DeviceEvent(
        @NotBlank String eventId,
        @NotBlank String deviceId,
        @NotBlank String eventType,
        long occurredAt
) {}
~~~

eventId is an application-generated business identifier. It is not an RSocket stream ID. A stream ID is scoped to a connection; an event ID must remain stable across retries or resends so the consumer can recognize an event that has already been processed.

## 3. Request-response: Handler Returns Mono<T>

Request-response fits when the requester needs to receive a result from the server. The handler returns Mono<T> to emit a response object after asynchronous work completes.

Example service:

~~~java
public interface DeviceStatusService {
    Mono<DeviceStatus> findStatus(String deviceId);
}
~~~

Spring handler:

~~~java
import jakarta.validation.Valid;
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.messaging.handler.annotation.Payload;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Mono;

@Controller
public class DeviceStatusController {

    private final DeviceStatusService statusService;

    public DeviceStatusController(DeviceStatusService statusService) {
        this.statusService = statusService;
    }

    @MessageMapping("devices.status")
    public Mono<DeviceStatus> status(
            @Valid @Payload DeviceStatusQuery query) {

        return statusService.findStatus(query.deviceId())
                .switchIfEmpty(Mono.error(
                        new DeviceNotFoundException(query.deviceId())));
    }
}
~~~

The handler does not block a thread to query the database. It returns the publisher from the service; Spring subscribes and converts the emitted value into a response payload. When the publisher emits an error, request-response can terminate with an error for the requester to handle.

### Why Should the Not-Found Case Be Explicitly Defined?

A request-response interaction is designed to return a response payload. If the service can return Mono.empty(), decide clearly how the API should represent that case:

- Return a DTO with status NOT_FOUND if that is a normal business outcome.
- Emit a domain error such as DeviceNotFoundException if the requester should handle an error branch.
- Do not let Mono.empty() accidentally become an ambiguous contract that the client does not know how to interpret.

Another option is returning a DTO containing found, data, and message fields so every business outcome shares the same schema.

## 4. Calling Request-response with RSocketRequester

RSocketRequester is Spring's high-level API for sending requests. route(...) selects the route; data(...) supplies the payload; retrieveMono(...) declares the response type the client wants to receive.

~~~java
import org.springframework.messaging.rsocket.RSocketRequester;
import reactor.core.publisher.Mono;

import java.time.Duration;

public class DeviceStatusClient {

    private final RSocketRequester requester;

    public DeviceStatusClient(RSocketRequester requester) {
        this.requester = requester;
    }

    public Mono<DeviceStatus> findStatus(String deviceId) {
        DeviceStatusQuery query = new DeviceStatusQuery(deviceId);

        return requester
                .route("devices.status")
                .data(query)
                .retrieveMono(DeviceStatus.class)
                .timeout(Duration.ofSeconds(3));
    }
}
~~~

retrieveMono(DeviceStatus.class) decodes the response payload into DeviceStatus. timeout(...) bounds how long the client waits for the result at the application level; this timeout does not prove the server did not process the request. If a timeout occurs after the server has already performed a side effect, retrying may duplicate the operation.

You can use onErrorResume to turn a technical error into an intentional fallback, or onErrorMap to standardize exceptions. Avoid turning every error into default data because that can mask connection issues or server errors.

### Configuring Requester in Spring Boot

A requester can be created from the builder configured by Spring Boot:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.messaging.rsocket.RSocketRequester;

@Configuration
public class RSocketClientConfiguration {

    @Bean
    RSocketRequester deviceRequester(
            RSocketRequester.Builder builder) {

        return builder.tcp("localhost", 7000);
    }
}
~~~

The application can inject this bean into client services. In a real environment, endpoints, transport, authentication, and TLS should be configured per deployment profile. Do not create a new requester for every message when a long-lived connection can be reused.

## 5. Fire-and-forget: Handler Returns Mono<Void>

Fire-and-forget fits when the client sends an event or message without needing a response payload. The handler can perform asynchronous work such as persisting an event, pushing to a queue, or updating a server-side processor.

Example service:

~~~java
public interface DeviceEventService {
    Mono<Void> accept(DeviceEvent event);
}
~~~

Spring handler:

~~~java
import jakarta.validation.Valid;
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.messaging.handler.annotation.Payload;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Mono;

@Controller
public class DeviceEventController {

    private final DeviceEventService eventService;

    public DeviceEventController(DeviceEventService eventService) {
        this.eventService = eventService;
    }

    @MessageMapping("devices.events")
    public Mono<Void> receive(
            @Valid @Payload DeviceEvent event) {

        return eventService.accept(event);
    }
}
~~~

Mono<Void> represents the handler's processing. If the service returns Mono<EventRecord> after saving, then() can be used to discard the record value and keep only the completion signal:

~~~java
@MessageMapping("devices.events")
public Mono<Void> receive(@Payload DeviceEvent event) {
    return eventRepository.save(toEntity(event)).then();
}
~~~

Do not return Mono<EventRecord> if this route is called with fire-and-forget and the application does not intend to send a response. An FNF request has no response payload; Mono<Void> makes that clear in the method signature.

### Why Not Use void?

A Java method returning void can perform synchronous work, but it cannot describe an incomplete reactive task. Mono<Void> allows Spring to track the asynchronous processing lifecycle, chain database or queue operations, and propagate complete/error signals in the server-side pipeline.

Do not call subscribe() yourself inside the handler. Return Mono<Void> to Spring so the framework manages the subscription and request lifecycle.

## 6. Sending Fire-and-forget with RSocketRequester.send()

On the client side, use send() when no response payload is needed:

~~~java
public class DeviceEventClient {

    private final RSocketRequester requester;

    public DeviceEventClient(RSocketRequester requester) {
        this.requester = requester;
    }

    public Mono<Void> publish(DeviceEvent event) {
        return requester
                .route("devices.events")
                .data(event)
                .send();
    }
}
~~~

send() returns Mono<Void> because the client receives no response object. When the publisher completes, the send operation on the requester side has completed per the API's semantics. It does not confirm that the server-side service committed to the database or finished side effects.

Distinguish three milestones:

| Milestone | Knowable from FNF client? |
|---|---|
| Client called the API and send completed | Yes, via the signal from send() |
| Server received and dispatched the request | No business response for the client to verify |
| Server completed processing and committed data | Cannot be inferred from send() completion |

If the client needs to know whether the server accepted or succeeded in processing, use request-response with an acknowledgement DTO or build a separate confirmation channel.

## 7. Comparing the Two Mono Signatures

| Criterion | Request-response | Fire-and-forget |
|---|---|---|
| Handler signature | Mono<Response> | Mono<Void> |
| Client API | retrieveMono(Response.class) | send() |
| Has response payload | Yes, one payload | No |
| Client receives request error from server | Can receive error signal | No response channel to return business errors |
| Purpose | Query or command requiring a result | One-way event/command |
| Can await async processing on server | Yes | Yes on server side, but client does not wait for business ACK |
| Retry | Requires considering idempotency and result state | Requires event ID/deduplication since server progress is unknown |

Do not pick an interaction model just because you want a method returning Mono. Start by asking: does the client need a result from the server, or does it only need to send a one-way message?

## 8. Error Handling in Request-response

With request-response, errors from the handler can be propagated to the requester as error signals. Classify domain errors and technical errors:

~~~java
@MessageMapping("devices.status")
public Mono<DeviceStatus> status(@Payload DeviceStatusQuery query) {
    return statusService.findStatus(query.deviceId())
            .switchIfEmpty(Mono.error(
                    new DeviceNotFoundException(query.deviceId())))
            .onErrorMap(DatabaseException.class,
                    error -> new DeviceServiceUnavailableException(error));
}
~~~

On the client side:

~~~java
public Mono<DeviceStatus> findStatus(String deviceId) {
    return requester.route("devices.status")
            .data(new DeviceStatusQuery(deviceId))
            .retrieveMono(DeviceStatus.class)
            .timeout(Duration.ofSeconds(3))
            .onErrorMap(
                    TimeoutException.class,
                    error -> new DeviceQueryTimeoutException(deviceId, error));
}
~~~

Do not send stack traces, SQL, or internal information in error messages. Use stable error codes or domain error types so the client can decide whether to display a message, retry, or ask the user to try again.

## 9. Error Handling in Fire-and-forget

Because FNF has no response payload, server-side processing errors cannot become a business error response sent back to the requester through that same interaction. The handler should still handle the error signal on the server to log, increment metrics, or move the event to a dead-letter queue:

~~~java
@MessageMapping("devices.events")
public Mono<Void> receive(@Payload DeviceEvent event) {
    return eventService.accept(event)
            .doOnError(error ->
                    log.error("Cannot process eventId={}", event.eventId(), error));
}
~~~

doOnError only observes the error; it does not turn an error into success. If the application intentionally uses onErrorResume to write a dead-letter entry and then complete, ensure the dead-letter write actually completes and metrics reflect that outcome.

On the client side, send() can still emit an error if the request cannot be sent due to connection, serialization, or protocol conditions. Handle these send errors:

~~~java
public Mono<Void> publish(DeviceEvent event) {
    return requester.route("devices.events")
            .data(event)
            .send()
            .doOnError(error ->
                    log.warn("FNF send failed eventId={}", event.eventId(), error));
}
~~~

An error from send() indicates a problem with the send operation; completion of send() is likewise not an acknowledgement that server-side business processing finished.

## 10. Retry, Idempotency, and Reliability

Request-response can time out even if the server already processed the request. Fire-and-forget is even harder to reconcile because there is no response indicating how far the request got. Blind retries can cause duplicate side effects in both models.

For events that may be resent, design:

1. **Stable event ID:** generate the ID once at the producer and keep it unchanged across resends.
2. **Receiver-side deduplication:** store processed IDs or use unique constraints to avoid applying side effects a second time.
3. **Idempotent handler:** processing the same event multiple times yields the same final state.
4. **Clear checkpoints:** only mark an event complete after business work has committed.
5. **Bounded retries:** exponential backoff, jitter, and classification of retryable vs. non-retryable errors.
6. **Dead-letter queue:** retain unprocessable events for investigation or controlled replay.

Example of a client retrying an event with a fixed event ID:

~~~java
public Mono<Void> publishWithRetry(DeviceEvent event) {
    return requester.route("devices.events")
            .data(event)
            .send()
            .retryWhen(
                    Retry.backoff(3, Duration.ofMillis(200))
                            .maxBackoff(Duration.ofSeconds(2)));
}
~~~

This example only illustrates bounded retries. Before using it, the consumer must support deduplication by eventId; otherwise, retries could store or execute the event multiple times. Do not retry serialization, validation, or permanent rejection errors as if they were transient network errors.

## 11. Load Throttling When Sending Many FNF Requests

FNF does not create a response stream and does not use REQUEST_N to regulate response payloads. Therefore, a producer can emit many consecutive requests if there is no separate limit. TCP flow control only regulates bytes on the transport; it does not replace bounded queues or business quotas.

When sending from a Flux, concurrency can be bounded:

~~~java
public Mono<Void> publishAll(Flux<DeviceEvent> events) {
    return events
            .flatMap(this::publish, 32)
            .then();
}
~~~

The value 32 is an example. Adjust it based on server capacity, payload size, and queue limits. If event ordering must be preserved, use concatMap or partition by device/key for sequential processing.

When the system enables RSocket LEASE, the requester must also respect the request quota granted by the peer. A lease limits the number of requests initiated within an allowed time window; it does not confirm that each event has been processed at the business layer.

## 12. Security and Validation

Both request-response and FNF are application requests, so the same security principles apply:

- Authenticate peers at the transport or application layer per deployment architecture.
- Authorize by route and resource; do not trust deviceId or tenant ID merely because the client sent them in the payload.
- Use @Valid and Bean Validation for input DTOs.
- Limit payload sizes and requests per connection.
- Do not write tokens, credentials, or sensitive payloads to logs.
- Use TLS when data needs protection in transit.
- Bound concurrency and queues to mitigate event floods.

Validation errors in request-response can be converted into error signals for the requester. With FNF, the server must record and handle errors on the receiving side; the client does not receive an error response per event.

## 13. Testing Request-response

You can verify that the client receives exactly one DTO and the publisher completes:

~~~java
StepVerifier.create(client.findStatus("sensor-17"))
        .expectNextMatches(status ->
                status.deviceId().equals("sensor-17"))
        .verifyComplete();
~~~

Additional cases to include:

- Valid route returns a DTO matching the schema.
- Non-existent device returns a result or error per the chosen contract.
- Payload missing required fields is rejected by validation.
- Service errors are mapped to appropriate error signals.
- Client timeout triggers when the server responds too slowly.
- Client and server use compatible MIME types/codecs.

## 14. Testing Fire-and-forget

Testing FNF requires verifying both sides separately. On the client side, verify that send() completes or emits a send error. On the server side, verify that the service actually receives the event and completes processing.

Example of verifying the send operation:

~~~java
StepVerifier.create(client.publish(event))
        .verifyComplete();
~~~

Server-side verification should await a signal from the service or a test sink/spy to confirm the event was dispatched. Do not use the completion of client.publish(event) alone as proof that the server-side database write has finished.

Test cases to include:

- Valid event is dispatched to the right route.
- Duplicate event IDs are deduplicated according to policy.
- Server-side service emits an error and metrics/dead-letter handling are updated.
- If the connection closes before sending, the client receives an appropriate send error.
- Event bursts do not cause queues to exceed bounds.
- Retries do not produce duplicate side effects.

## 15. Common Pitfalls

| Symptom | Possible cause | How to fix |
|---|---|---|
| Request-response client does not receive a DTO | Handler returns Mono<Void> or route is wrong | Return Mono<T> and check the route |
| Client uses send() but expects a response | Chose FNF when acknowledgement is needed | Use retrieveMono() and an acknowledgement DTO |
| FNF send completes but database lacks the event | Send completion is not a business ACK; server may still be processing | Monitor receiver metrics or use request-response |
| FNF handler returns Mono<Event> | Signature does not reflect one-way semantics | Use Mono<Void> and then() if discarding a value is needed |
| Handler calls subscribe() internally | Detaches processing from request lifecycle, making errors hard to observe | Return the publisher to Spring |
| Retries cause events to appear multiple times | Missing idempotency/deduplication | Keep event ID stable and deduplicate |
| Request-response times out but server already performed side effects | Timeout does not reliably cancel business execution | Use an idempotency key and check state |
| FNF handler errors but client sees no error | FNF has no response channel | Log/metric/dead-letter on the server or use a separate ACK |

## 16. Pre-Production Checklist

- [ ] Routes are clearly named and agreed upon between client and server.
- [ ] Request-response handlers return Mono<T> with a stable response schema.
- [ ] Fire-and-forget handlers return Mono<Void> and emit no response objects.
- [ ] Client uses retrieveMono() for request-response and send() for FNF.
- [ ] Not-found cases are explicitly defined.
- [ ] Timeouts and retries match the idempotency of the operation.
- [ ] One-way events have event IDs, deduplication, and dead-letter policies if needed.
- [ ] Rate/concurrency limits and payload size limits are enforced.
- [ ] Separate metrics track requests sent, events processed by server, and failed events.
- [ ] Transport errors, validation errors, service errors, and shutdown behavior are tested.

## Conclusion

In Spring RSocket, request-response typically uses a handler returning Mono<T> and a client calling retrieveMono(...) to receive one response payload. Fire-and-forget uses a handler returning Mono<Void> and a client calling send() for one-way delivery. Mono<Void> lets the server perform asynchronous work without producing a response; completion of send() on the client only reflects the send operation, not business acknowledgement that the server committed. Choose the interaction model based on response requirements, handle errors on the appropriate side, and use event IDs along with idempotency when retries are needed.

## References

- [Spring Framework Reference – RSocket Messaging](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Spring Framework Javadoc – RSocketRequester](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/messaging/rsocket/RSocketRequester.html)
- [RSocket Protocol – Request-response and Fire-and-forget](https://rsocket.io/about/protocol/)

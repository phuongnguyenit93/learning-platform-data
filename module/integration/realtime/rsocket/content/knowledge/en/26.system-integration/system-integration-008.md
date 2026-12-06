# Preserving Deadlines, Identity, and Correlation IDs Across Protocols

A request in a distributed system may travel from a browser to an API gateway, over HTTP to one service, onward via RSocket to another service, and then emit a message onto a broker. Each leg has its own protocol, scheduler, and authentication mechanism. If context is kept only in local variables, critical information can disappear when the request crosses those boundaries.

The three types of context that must be preserved serve distinct purposes:

- **Deadline:** the latest point in time when the overall work is still meaningful. Each service must use the remaining time budget rather than granting itself a full fresh timeout.
- **Identity:** the user or service performing the action, along with delegated permissions. Identity must be authenticated and preserve the true principal across every hop.
- **Correlation and trace context:** information linking logs, spans, and events belonging to the same processing flow. Correlation ID supports business traceability; trace context supports distributed tracing.

Reactor Context preserves context within a reactive pipeline inside a single process. When calling HTTP, RSocket, or a message broker, the application must map propagated values into the target protocol's headers, metadata, or message envelope, and then restore them on the receiving side.

## 1. Viewing a Request as a Flow Across Multiple Protocols

Consider a user initiating a funds transfer. The API gateway receives an HTTP request, calls Account Service via RSocket to check balances, and sends a processing request to Payment Service via a message broker.

~~~mermaid
flowchart LR
    U[Browser] -->|HTTP + bearer token + traceparent| G[API gateway]
    G -->|RSocket metadata| A[Account Service]
    A -->|Message headers / envelope| B[Message broker]
    B --> P[Payment Service]
    G -.->|One end-to-end deadline| D[Deadline]
    G -.->|One delegated principal| I[Identity]
    G -.->|One continuous trace| T[Trace context]
~~~

At every boundary, the system must answer three questions:

1. How much time remains before the request's deadline?
2. Who is the principal performing the action, and what is the current service allowed to do on their behalf?
3. How do we connect logs and traces of the current hop with previous hops?

Without a context propagation contract, each service might invent a new timeout, substitute a service account for the end user, or generate a different correlation ID. The request then loses a unified time bound, identity, and trace.

## 2. End-to-End Deadline vs. Per-Hop Timeout

A call timeout limits that single call. A deadline is the shared finish line for the whole request. Suppose a request has a 2-second deadline; the gateway uses 300 ms, service A uses 500 ms, and service B uses 700 ms. Service B has only about 500 ms left and must not start a fresh 2-second timeout.

| Concept | Scope | Example |
|---|---|---|
| End-to-end deadline | Entire request across services | Must finish before 14:30:02 UTC |
| Per-hop timeout | One specific HTTP/RSocket call | Wait at most 400 ms for Account Service |
| Local execution timeout | One operation inside a service | Database query capped at 150 ms |
| Queue expiration | Point when a message is no longer processed | Discard expired message when consumer reads it |

A deadline should be transmitted as an absolute UTC timestamp or a well-defined timeout budget contract. Upon receiving an absolute deadline, a service computes remaining time against its own clock and uses that duration as its local timeout.

Never serialize `System.nanoTime()` to another service. It is a monotonic clock meaningful only inside the current process. Use it to measure elapsed time on one machine; use Instant/epoch deadlines or a protocol timeout budget for cross-machine communication.

## 3. Creating the Deadline at Ingress and Computing Remaining Time

The gateway is the right place to assign a deadline if the client does not supply a trustworthy one. If accepting a deadline from the client, validate format, maximum cap, and clock skew policy. Never allow clients to request infinite time.

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

public record RequestDeadline(Instant expiresAt) {

    public Duration remaining(Clock clock) {
        return Duration.between(clock.instant(), expiresAt);
    }

    public boolean isExpired(Clock clock) {
        return !expiresAt.isAfter(clock.instant());
    }
}
~~~

Keys used in the example can be declared centrally:

~~~java
public final class ContextKeys {

    private ContextKeys() {
    }

    public static final Object DEADLINE = new Object();
    public static final Object CORRELATION_ID = new Object();
}
~~~

The gateway can apply a default deadline and cap client-requested deadlines:

~~~java
Instant now = clock.instant();
Duration serviceMaximum = Duration.ofSeconds(3);

Instant deadline = requestedDeadline
    .map(value -> value.isBefore(now.plus(serviceMaximum))
        ? value
        : now.plus(serviceMaximum))
    .orElse(now.plus(serviceMaximum));

RequestDeadline requestDeadline = new RequestDeadline(deadline);
~~~

requestedDeadline is already parsed and validated from the request. If the client sends an already-expired deadline, the gateway should reject early or return a deadline-exceeded error per API contract.

In each service, recompute remaining time right before calling a dependency:

~~~java
Duration remaining = requestDeadline.remaining(clock);

if (remaining.isZero() || remaining.isNegative()) {
    return Mono.error(new DeadlineExceededException());
}

return downstreamCall()
    .timeout(remaining);
~~~

Reactor timeout uses a relative duration for the current subscription. Elapsed wait time is measured by the internal scheduler/clock; there is no need to send monotonic timestamps over the network. Compute remaining at subscription execution time rather than far earlier when constructing the publisher.

~~~java
public Mono<AccountResult> checkAccount(String accountId) {
    return Mono.deferContextual(context -> {
        RequestDeadline deadline =
            context.get(ContextKeys.DEADLINE);
        Duration remaining = deadline.remaining(clock);

        if (remaining.isZero() || remaining.isNegative()) {
            return Mono.error(new DeadlineExceededException());
        }

        return accountClient.check(accountId)
            .timeout(remaining);
    });
}
~~~

If a dependency has its own smaller timeout, use the smaller bound. A per-hop timeout must never exceed the remaining request time.

## 4. Clocks, Clock Skew, and Time on the Network

Absolute deadlines tell downstream services the shared finish time, yet clocks across machines can drift apart. If a consumer's clock lags behind, it may think the request still has time even after the true deadline passed. If its clock runs ahead, requests may terminate prematurely.

Practical guidelines:

- Synchronize server clocks via NTP or the platform's standard time service.
- Tolerate minor skew under a defined policy; do not arbitrarily add large buffers.
- Cap maximum deadlines at ingress and at receiving services.
- Compute remaining duration at the start of each hop instead of reusing the original timeout.
- Use a monotonic clock to measure elapsed time within the same process.

You may also pass a timeout budget so systems without synchronized clocks can exchange relative durations. However, a transmitted budget does not automatically subtract network transit time if the receiver only starts counting upon receipt. Therefore, for strict deadlines, use absolute deadlines with synchronized clocks or a standard deadline protocol whose calculation and error bounds are explicitly defined.

Do not manually add guessed network latency at every hop without reliable measurement; doing so can double-subtract timeouts or distort deadlines.

## 5. Propagating Deadlines Over HTTP

HTTP does not define a universal deadline header for all applications. Internal services can standardize on a dedicated header, such as X-Request-Deadline carrying an ISO-8601 UTC timestamp. If using gRPC, use gRPC's built-in deadline/timeout mechanism instead of inventing an HTTP header.

Example WebClient reading the deadline from Reactor Context, placing it into headers, and setting timeout to the remaining time:

~~~java
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public Mono<InventoryResult> checkInventory(
    String sku,
    String delegatedAccessToken
) {
    return Mono.deferContextual(context -> {
        RequestDeadline deadline =
            context.get(ContextKeys.DEADLINE);
        String correlationId =
            context.get(ContextKeys.CORRELATION_ID);
        Duration remaining = deadline.remaining(clock);

        if (remaining.isZero() || remaining.isNegative()) {
            return Mono.error(new DeadlineExceededException());
        }

        return webClient.get()
            .uri("/inventory/{sku}", sku)
            .header("X-Request-Deadline", deadline.expiresAt().toString())
            .header("X-Correlation-ID", correlationId)
            .headers(headers -> headers.setBearerAuth(delegatedAccessToken))
            .retrieve()
            .bodyToMono(InventoryResult.class)
            .timeout(remaining);
    });
}
~~~

In this example, traceparent should be injected by the active tracing instrumentation rather than manually forged. X-Correlation-ID is an internal application header; it does not replace W3C Trace Context.

An HTTP-receiving service must parse the deadline, validate maximum bounds, and rebuild RequestDeadline in its pipeline. Never trust deadline headers arriving from the Internet without bounding and authenticating their source.

## 6. Propagating Deadlines and Identity Over RSocket

RSocket carries application data in payload and metadata. Composite metadata lets you send route, authentication metadata, deadline, and correlation ID in the same request. Each metadata entry requires a matching MIME type and codec configured on both sides.

Example Spring client sending deadline and correlation ID as custom metadata, and the access token via the Bearer Authentication Metadata Extension:

~~~java
import org.springframework.messaging.rsocket.RSocketRequester;
import java.time.Duration;
import reactor.core.publisher.Mono;

public Mono<OrderView> lookupOrder(
    RSocketRequester requester,
    String orderId,
    RequestDeadline deadline,
    String correlationId,
    String delegatedAccessToken
) {
    return Mono.defer(() -> {
        Duration remaining = deadline.remaining(clock);
        if (remaining.isZero() || remaining.isNegative()) {
            return Mono.error(new DeadlineExceededException());
        }

        return requester.route("orders.lookup")
            .metadata(deadline.expiresAt().toString(), DEADLINE_MIME_TYPE)
            .metadata(correlationId, CORRELATION_MIME_TYPE)
            .metadata(delegatedAccessToken, AUTHENTICATION_MIME_TYPE)
            .data(new OrderLookupRequest(orderId))
            .retrieveMono(OrderView.class)
            .timeout(remaining);
    });
}
~~~

DEADLINE_MIME_TYPE and CORRELATION_MIME_TYPE are custom MIME types defined by the application and must have corresponding metadata encoders/extractors. AUTHENTICATION_MIME_TYPE must use the RSocket Bearer Token Authentication MIME type configured by Spring Security. Never pack tokens into custom correlation metadata.

Example declaring MIME types and mapping custom metadata to message headers on the server:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.codec.CharSequenceEncoder;
import org.springframework.core.codec.StringDecoder;
import org.springframework.messaging.rsocket.RSocketStrategies;
import org.springframework.util.MimeType;
import org.springframework.util.MimeTypeUtils;
import io.rsocket.metadata.WellKnownMimeType;

@Configuration
public class RSocketMetadataConfig {

    public static final MimeType DEADLINE_MIME_TYPE =
        MimeTypeUtils.parseMimeType("message/x.acme.deadline.v1");
    public static final MimeType CORRELATION_MIME_TYPE =
        MimeTypeUtils.parseMimeType("message/x.acme.correlation.v1");
    public static final MimeType AUTHENTICATION_MIME_TYPE =
        MimeTypeUtils.parseMimeType(
            WellKnownMimeType.MESSAGE_RSOCKET_AUTHENTICATION.getString()
        );

    @Bean
    RSocketStrategies rSocketStrategies() {
        return RSocketStrategies.builder()
            .encoder(CharSequenceEncoder.allMimeTypes())
            .decoder(StringDecoder.allMimeTypes())
            .metadataExtractorRegistry(registry -> {
                registry.metadataToExtract(
                    DEADLINE_MIME_TYPE, String.class, "requestDeadline");
                registry.metadataToExtract(
                    CORRELATION_MIME_TYPE, String.class, "correlationId");
            })
            .build();
    }
}
~~~

In a real application, place the constants in a shared class and register compatible encoders/decoders on both client and server. If the project already registers suitable String encoders/decoders, avoid duplicate registrations. Authentication metadata is handled separately by Spring Security and should not be re-registered as a regular custom header.

Requester and handler examples can statically import the three public constants from RSocketMetadataConfig to keep MIME types consistent.

On the server side, the metadata extractor maps custom metadata into message headers. An adapter reads the deadline and correlation ID from headers, checks the deadline, and uses contextWrite to place values into the reactive pipeline. Spring Security validates authentication metadata and supplies the authenticated principal to the handler.

~~~java
import java.security.Principal;
import java.time.Duration;
import java.time.Instant;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.messaging.handler.annotation.MessageMapping;
import reactor.core.publisher.Mono;

@MessageMapping("orders.lookup")
public Mono<OrderView> lookup(
    OrderLookupRequest request,
    @Header("requestDeadline") String deadlineValue,
    @Header("correlationId") String correlationId,
    Principal principal
) {
    RequestDeadline deadline =
        new RequestDeadline(Instant.parse(deadlineValue));

    return Mono.defer(() -> {
        Duration remaining = deadline.remaining(clock);
        if (remaining.isZero() || remaining.isNegative()) {
            return Mono.error(new DeadlineExceededException());
        }

        return orderService.findForSubject(
                request.orderId(),
                principal.getName()
            )
            .timeout(remaining);
    }).contextWrite(context -> context
        .put(ContextKeys.DEADLINE, deadline)
        .put(ContextKeys.CORRELATION_ID, correlationId)
    );
}
~~~

Header names requestDeadline and correlationId must match the names registered in MetadataExtractor. The example shows the handler after metadata has been extracted; extractor and codec setup depend on the application's Spring RSocket version.

## 7. Preserving Identity: Authentication, Authorization, and Delegation

Identity answers who is performing an action. Authorization answers whether that principal is permitted to perform the action. When a gateway calls a service on a user's behalf, both end-user identity and the calling service's identity must be preserved.

Three common patterns exist:

| Pattern | Credential sent downstream | Meaning |
|---|---|---|
| Service-to-service | Calling service's client credentials | Service acts under its own permissions |
| On-behalf-of / token exchange | Token issued to the service with the user as subject | Service acts on the user's behalf within delegated audience/scopes |
| Trusted identity assertion | Signed internal assertion or one protected by trusted infrastructure | Carries subject/actor where the system has a clear assertion verification contract |

Never just pass a plain userId string in a header and treat it as an authenticated identity. Headers can be spoofed without trust boundaries and proper signatures/authentication.

When forwarding access tokens, validate audience, issuer, expiry, and scope. Never forward tokens minted for a different API. If the Identity Provider supports OAuth 2.0 Token Exchange or on-behalf-of flows, obtain a least-privilege token scoped to the target service.

Service tokens and user tokens serve different roles. A service token identifies the calling workload; a delegated user token identifies the subject that workload is authorized to represent. Downstream services should record both subject and actor/client identity when audit policies require it.

## 8. Propagating Identity Across HTTP and RSocket

Over HTTP, user tokens are typically sent in Authorization: Bearer. Over RSocket, Spring Security uses the Bearer Token Authentication Metadata Extension. When a gateway translates a request from HTTP to RSocket, retrieve the verified token from the security context or perform token exchange, then attach it to the authentication metadata of that specific request.

~~~java
Mono<OrderView> callRSocketAsCurrentUser(
    RSocketRequester requester,
    String orderId,
    String delegatedToken
) {
    return requester.route("orders.lookup")
        .metadata(
            delegatedToken,
            AUTHENTICATION_MIME_TYPE
        )
        .data(new OrderLookupRequest(orderId))
        .retrieveMono(OrderView.class);
}
~~~

If one RSocket connection is shared across multiple users, do not put a user-specific token into SETUP metadata and share it across all requests. Attach user tokens to per-interaction request metadata so each stream carries its own identity. SETUP can authenticate the service/gateway owning the connection.

On the receiving side, use Spring Security to verify the token and obtain the authenticated Principal/Authentication. Never read userId from the payload to authorize data access.

## 9. Correlation ID and Distributed Trace Are Two Separate Concepts

A Correlation ID is an application identifier used to group logs or events belonging to one business flow. W3C Trace Context defines traceparent and tracestate to propagate trace/span context across systems. They are related, yet not interchangeable.

| Value | Purpose | Example |
|---|---|---|
| Correlation ID | Find all logs belonging to one business flow/request | order-flow-8f21 |
| traceparent | Link traces and parent spans across services | 00-{trace-id}-{parent-id}-01 |
| tracestate | Carry vendor-specific tracing state | vendor=value |
| Span ID | Identify a specific operation inside a trace | 16-byte identifier |

A request can keep the same correlation ID across many services, while each service creates its own spans and tracing instrumentation updates parent/span context per standard. Never manually copy an old traceparent onto every outbound request if the tracing library already handles propagation; doing so corrupts the span graph.

Client-supplied correlation IDs must be validated for length and allowed characters. If missing, the gateway generates a new ID. Never log unbounded arbitrary strings as structured fields, as that enables log injection or explodes metric cardinality.

## 10. Propagating Correlation and Traces Over HTTP, RSocket, and Brokers

Protocols carry metadata differently:

| Protocol | Deadline | Identity | Correlation/trace |
|---|---|---|---|
| HTTP | Internal deadline header or protocol timeout | Authorization Bearer / mTLS identity | traceparent, tracestate, X-Correlation-ID |
| RSocket | Custom composite metadata or request envelope | Authentication metadata extension | Custom metadata; tracing instrumentation where supported |
| Kafka/message broker | Event envelope with expiresAt or broker TTL | Service identity; verified actor/subject in event if needed | Message headers traceparent and correlation ID |
| Reactor pipeline | RequestDeadline in Reactor Context | Spring Security reactive SecurityContext | Correlation ID and tracing context in Reactor Context |

Reactor Context does not automatically serialize across the network. Outbound adapters read values from Context and write them into protocol metadata. Inbound adapters validate and parse metadata and construct a fresh Context for the local pipeline.

Example helper attaching correlation ID and deadline:

~~~java
public static <T> Mono<T> withRequestContext(
    Mono<T> pipeline,
    RequestDeadline deadline,
    String correlationId
) {
    return pipeline.contextWrite(context -> context
        .put(ContextKeys.DEADLINE, deadline)
        .put(ContextKeys.CORRELATION_ID, correlationId)
    );
}
~~~

Never use a static mutable map keyed by request ID to hold context. Every concurrent request must have its own per-subscription Context.

## 11. Propagating Context Through Message Brokers and Async Processing

A message broker introduces a different time boundary than synchronous calls. A producer can send a message and complete the HTTP request before a consumer starts processing. Decide whether the deadline still makes sense when the consumer receives the message.

For time-bounded commands, an event envelope can carry:

~~~java
public record PaymentCommand(
    String commandId,
    String accountId,
    long amountInMinorUnits,
    Instant expiresAt,
    String correlationId,
    String subject
) {
}
~~~

Do not blindly reuse a short HTTP request deadline as the lifetime of an asynchronous job. If HTTP only acknowledges command acceptance while consumers run later, define expiresAt according to a separate business SLA. Only forward the synchronous end-to-end deadline to the consumer if the command must complete within that same synchronous SLA.

Producers put subject into the envelope only after authenticating identity and per audit policy. Consumers still authenticate the producer/broker service and verify message integrity and provenance. A bare subject field is not a credential and does not grant permissions by itself.

When a consumer receives the message:

~~~java
public Mono<PaymentResult> handle(PaymentCommand command) {
    RequestDeadline deadline =
        new RequestDeadline(command.expiresAt());

    Duration remaining = deadline.remaining(clock);
    if (remaining.isZero() || remaining.isNegative()) {
        return Mono.error(new CommandExpiredException());
    }

    return paymentService.execute(command)
        .timeout(remaining)
        .contextWrite(context -> context
            .put(ContextKeys.DEADLINE, deadline)
            .put(ContextKeys.CORRELATION_ID, command.correlationId())
        );
}
~~~

In asynchronous systems, consumers may pick up a message after queue wait time. If the deadline has already passed, drop the message, send it to a dead-letter queue, or mark it expired per policy. Never start a fresh timeout just because the consumer pulled the message.

Broker TTL generally governs how long a message stays in a queue; it does not necessarily guarantee handlers stop at the business deadline. Consumers must still check expiresAt before performing side effects.

Never place raw bearer tokens into long-lived messages. If work must proceed on a user's behalf after the HTTP request ends, store the verified audit subject and checked permissions, or use a delegation/token-exchange mechanism with an appropriate lifetime. Consumers re-enforce authorization according to business policy.

## 12. Retries, Cancellation, and Time Budgets

Retries consume time from the same request's budget. If each retry grants the initial timeout again, total elapsed time can far exceed the deadline the client tolerates.

~~~java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

public Mono<InventoryResult> checkWithRetry(String sku) {
    return Mono.deferContextual(context -> {
        RequestDeadline deadline =
            context.get(ContextKeys.DEADLINE);

        Duration overallRemaining = deadline.remaining(clock);
        if (overallRemaining.isZero() || overallRemaining.isNegative()) {
            return Mono.error(new DeadlineExceededException());
        }

        return Mono.defer(() -> {
            Duration remaining = deadline.remaining(clock);
            if (remaining.isZero() || remaining.isNegative()) {
                return Mono.error(new DeadlineExceededException());
            }

            return inventoryClient.check(sku)
                .timeout(remaining);
        })
        .retryWhen(
            Retry.backoff(2, Duration.ofMillis(50))
                .filter(this::isTransientFailure)
        )
        .timeout(overallRemaining);
    });
}
~~~

On each resubscription, remaining is recomputed from the shared deadline. The inner timeout caps each attempt; the outer timeout caps total duration including backoff. Bound retry counts and retry only transient failures—never authentication or validation errors.

On timeout or client cancellation, cancellation should propagate to outbound HTTP/RSocket publishers to release streams and resources where the transport supports it. A timeout does not guarantee rolling back an already-committed transaction in a downstream service. For write commands, use idempotency keys and transaction status checks to resolve ambiguous outcomes.

## 13. Keeping Correlation and Identity in Logs

Logs should help operators answer which services a request traversed, on whose behalf it ran, and where it expired. A log record can contain:

- correlationId: end-to-end business identifier.
- traceId and spanId: managed by tracing instrumentation.
- subject: authenticated principal, if logging policy allows.
- actor/clientId: service or workload executing the call.
- deadline and remainingMillis: absolute deadline or remaining time at that hop.
- route/operation and outcome: operation name and result.

Never log access tokens, refresh tokens, passwords, or full authentication metadata. Subject and tenant can also constitute personal data; apply masking, retention, and access controls to logs.

For metrics, avoid high-cardinality labels like correlation ID, user ID, or order ID. Emit metrics by route, outcome, and error type; keep specific IDs in logs or traces.

## 14. Testing Context Preservation Across Multiple Hops

Unit-testing individual adapters is not enough to prove context survives end-to-end. Write integration tests simulating a gateway calling a service over HTTP/RSocket and then publishing a message to a consumer.

Cases to verify:

1. Initial deadline is preserved and remaining shrinks across hops.
2. A service receiving an expired deadline rejects before calling dependencies.
3. Outbound timeouts never exceed remaining.
4. Retries do not reset the deadline or exceed permitted attempts.
5. User tokens are forwarded or exchanged with the right audience and scope.
6. Service identity and end-user subject are recorded separately.
7. Concurrent requests from two different users never mix principals.
8. Correlation ID remains intact across HTTP, RSocket, and message headers.
9. traceparent is properly injected/extracted by tracing instrumentation.
10. Messages arriving at consumers past expiresAt are dropped or handled per expiry policy.
11. Cancellation/timeouts stop downstream streams when the transport supports it.
12. Logs contain no raw tokens or sensitive data outside policy.

Example verifying remaining calculation:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

StepVerifier.withVirtualTime(() ->
        Mono.deferContextual(context -> {
            RequestDeadline deadline =
                context.get(ContextKeys.DEADLINE);
            Clock testClock = Clock.fixed(
                Instant.parse("2026-01-01T00:00:00Z"),
                ZoneOffset.UTC
            );
            return Mono.delay(deadline.remaining(testClock))
                .thenReturn("completed");
        })
        .contextWrite(context -> context.put(
            ContextKeys.DEADLINE,
            new RequestDeadline(
                Instant.parse("2026-01-01T00:00:02Z")
            )
        ))
    )
    .thenAwait(Duration.ofSeconds(2))
    .expectNext("completed")
    .verifyComplete();
~~~

The example uses a fixed Clock so remaining yields deterministic results while StepVerifier advances virtual time for Mono.delay. For tests checking multiple deadline recomputations or multi-hop timeouts, use a controllable test Clock paired with a virtual scheduler so both advance in sync.

## 15. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Each service sets a fresh timeout equal to the initial timeout | Total time exceeds client deadline | Propagate shared deadline and compute remaining at every hop |
| Sending System.nanoTime() over the network | Value is meaningless in another process | Use UTC deadlines or an explicit budget contract |
| Trusting a client-supplied userId header | Identity spoofing | Verify tokens/assertions and use the authenticated principal |
| Replacing user identity with a service token | Loses user authorization context | Use token exchange/on-behalf-of or trusted assertions |
| Using correlation ID instead of traceparent | Corrupted trace graph | Use W3C Trace Context alongside a separate correlation ID |
| Assuming Reactor Context crosses RSocket automatically | Target service lacks context | Serialize metadata/payload and rebuild Context in inbound adapters |
| Sending raw tokens inside broker messages | Long-lived credentials risk exposure | Avoid forwarding tokens; use appropriate delegation/audit context |
| Retrying after the deadline expired | Wastes load and responds too late | Check remaining before every attempt |
| Logging all headers/metadata | Leaks tokens and personal data | Allowlist logged fields and apply masking |

## 16. Context Contract Design Checklist

Before connecting two services over another protocol, agree on:

- Name, format, and bounds of the deadline.
- Clock source, clock skew tolerance, and behavior when deadlines are missing/expired.
- How remaining and maximum per-hop timeouts are computed.
- Which credential represents the service and which represents the user.
- Audience, scopes, and token exchange/delegation workflow.
- Where correlation IDs are generated, how they are validated, and how they propagate across hops.
- Tracing via W3C traceparent/tracestate and which instrumentation handles it.
- Which metadata MIME types or HTTP/message headers carry each value.
- Rules for expired messages, retries, cancellation, and idempotency.
- Which fields may appear in logs, traces, and metrics.

Contracts should be versioned when shared across multiple services or teams. Header name, MIME type, or envelope schema changes must remain backward-compatible during migration windows.

## 17. Conclusion

Preserving deadlines, identity, and correlation across multiple protocols requires an end-to-end context contract. Deadlines are passed as a shared finish time and converted into remaining timeouts at each hop. Identity is authenticated and authorized for the proper principal, keeping service identity distinct from end-user identity. Correlation IDs link business logs, while W3C Trace Context links spans in distributed traces.

Reactor Context holds values inside a reactive pipeline within a single process. When calling HTTP, RSocket, or message brokers, adapters must serialize needed values into headers, metadata, or envelopes, and then validate and reconstruct Context on the receiving side. Defining every boundary clearly ensures requests neither overrun their deadlines, lose identity, nor lose traceability as they traverse multiple services.
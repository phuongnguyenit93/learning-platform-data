# Passing Correlation IDs and Actor Context Without Depending on Framework Types

## Learning Objectives

After this lesson, you can:

- Distinguish correlation ID, trace ID, actor ID, and idempotency key.
- Build request context from a verified principal at the inbound adapter.
- Pass correlation ID and actor context through use cases using framework-independent data types.
- Forward correlation ID to HTTP gateways, messages, and logs without bringing Spring, servlet, or SDK types into the application layer.
- Test context preservation across boundaries and prevent sensitive data leakage.

In Clean Architecture, observability helps trace an operation across controllers, use cases, databases, gateways, and message consumers. Actor context identifies which identity performed the action; correlation ID links logs and events belonging to the same business operation. Both pieces of information must cross boundaries intentionally, yet the application does not need to know which framework transports them.

## 1. Distinguishing Identifier Types

The following IDs serve different purposes and should not be used interchangeably:

| Value | Answers Question | Scope and Lifecycle |
|---|---|---|
| Correlation ID | Which logs/events belong to the same business operation? | Can remain constant across multiple services and steps of a workflow |
| Trace ID | Which spans belong to the same distributed trace? | Managed by the tracing system; a new trace may be created during async processing |
| Span ID | Which specific step is being observed? | One span within a trace |
| Actor ID | Who initiated or performed the action? | Verified user, service, or system actor identity |
| Idempotency key | Which submissions represent the same write intent? | Stable across retries of an operation with side effects |

A correlation ID is not proof of authentication and must not be used for authorization. Likewise, an actor ID is not an idempotency key. For example, the same user can create multiple orders; each operation needs its own correlation ID and operation key.

W3C Trace Context defines headers such as `traceparent` to carry tracing context. OpenTelemetry can automatically inject/extract this context in HTTP client, server, and message instrumentation. Correlation ID is separate business metadata, commonly stored alongside logs and message envelopes. Do not assign the correlation ID directly as the trace ID if the system needs to keep the two lifecycles distinct.

## 2. Defining Framework-Independent Context Types

Place context types in the application layer. They hold only the data needed by use cases, without `HttpServletRequest`, `SecurityContext`, `Jwt`, `ServerWebExchange`, request SDKs, or tokens.

Example value object for correlation ID:

~~~java
package com.acme.shop.shared.application.context;

public record CorrelationId(String value) {
    public CorrelationId {
        if (value == null || !value.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("Invalid correlation ID");
        }
    }
}
~~~

Actor context holds the verified identity and tenant scope needed by the use case:

~~~java
package com.acme.shop.shared.application.context;

import com.acme.shop.shared.domain.ActorId;
import com.acme.shop.shared.domain.TenantId;
import java.util.Objects;

public record ActorContext(
    ActorId actorId,
    TenantId tenantId,
    ActorType type
) {
    public ActorContext {
        Objects.requireNonNull(actorId);
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(type);
    }

    public enum ActorType {
        USER, SERVICE, SYSTEM
    }
}
~~~

Request context combines both pieces of information:

~~~java
package com.acme.shop.shared.application.context;

import java.util.Objects;

public record RequestContext(
    CorrelationId correlationId,
    ActorContext actor
) {
    public RequestContext {
        Objects.requireNonNull(correlationId);
        Objects.requireNonNull(actor);
    }
}
~~~

`ActorId` and `TenantId` are internal domain identifier types; this example assumes they are already defined in the shared domain. For public use cases that allow anonymous callers, use a separate context type or an optional actor per an explicit contract. Do not fabricate a dummy user to fill the gap.

Actor context is provenance and input context data. It does not by itself prove the caller has permission on a resource. The use case must still invoke the appropriate authorization policy when deciding whether to allow an action.

## 3. Creating Context in the Inbound Adapter

The inbound adapter knows the authentication framework and HTTP protocol. It extracts the actor from the verified principal, obtains or generates a correlation ID, and maps them to `RequestContext`.

Example factory for a REST API using Spring Security Resource Server:

~~~java
package com.acme.shop.order.adapter.in.web;

import com.acme.shop.shared.application.context.*;
import com.acme.shop.shared.domain.ActorId;
import com.acme.shop.shared.domain.TenantId;
import java.util.UUID;
import org.springframework.security.oauth2.jwt.Jwt;

final class WebRequestContextFactory {
    RequestContext create(Jwt verifiedPrincipal, String correlationHeader) {
        String subject = verifiedPrincipal.getSubject();
        String tenant = verifiedPrincipal.getClaimAsString("tenant_id");

        if (subject == null || subject.isBlank()
                || tenant == null || tenant.isBlank()) {
            throw new InvalidPrincipalException();
        }

        CorrelationId correlationId =
            correlationHeader == null || correlationHeader.isBlank()
                ? new CorrelationId(UUID.randomUUID().toString())
                : new CorrelationId(correlationHeader);

        ActorContext actor = new ActorContext(
            new ActorId(subject),
            new TenantId(tenant),
            ActorContext.ActorType.USER
        );

        return new RequestContext(correlationId, actor);
    }
}
~~~

The adapter maps a principal with missing claims to a protocol-specific error instead of leaking Spring exceptions into the application:

~~~java
package com.acme.shop.order.adapter.in.web;

final class InvalidPrincipalException extends RuntimeException {
    InvalidPrincipalException() {
        super("Verified principal is missing required claims");
    }
}
~~~

`verifiedPrincipal` must be a principal whose signature, issuer, audience, and expiration have already been verified by the resource server. The factory only maps verified claims; it does not decode the payload on its own and blindly trust the data. The client-supplied correlation header is untrusted input: the constructor restricts allowed length and characters. A malformed header can be mapped by the adapter to HTTP 400. If the header is absent, the adapter generates a new ID.

If users can select an active tenant, a tenant claim alone does not prove they are still a member of that tenant. The adapter or use case must check membership according to current policy before executing the action. Do not take a tenant ID from the request body and write it directly into `ActorContext`.

The controller passes only application types through the input port:

~~~java
@PostMapping("/orders/{id}/confirm")
void confirm(
    @PathVariable String id,
    @AuthenticationPrincipal Jwt verifiedPrincipal,
    @RequestHeader(name = "X-Correlation-ID", required = false)
        String correlationHeader
) {
    RequestContext context =
        contextFactory.create(verifiedPrincipal, correlationHeader);

    confirmOrder.execute(
        new ConfirmOrderCommand(new OrderId(id)),
        context
    );
}
~~~

`Jwt` exists only in the adapter. The input port accepts `RequestContext`, so the use case can be invoked from REST, GraphQL, CLI, or a message consumer without changing its signature per framework.

The input port contract uses only application types:

~~~java
package com.acme.shop.order.application.port.in;

import com.acme.shop.order.application.PlaceOrderCommand;
import com.acme.shop.shared.application.context.RequestContext;

public interface PlaceOrderUseCase {
    void execute(PlaceOrderCommand command, RequestContext context);
}
~~~

## 4. Passing Context Through Use Cases and Output Ports

Pass context explicitly across the use case boundary. Do not hide the actor or correlation ID in static mutable fields or a hand-rolled `ThreadLocal`.

For example, a use case needs the correlation ID for a gateway and actor metadata for auditing:

~~~java
package com.acme.shop.order.application.port.out;

import com.acme.shop.order.domain.OrderId;
import com.acme.shop.order.domain.Money;
import com.acme.shop.shared.application.context.CorrelationId;

public interface PaymentPort {
    void authorize(
        OrderId orderId,
        Money amount,
        CorrelationId correlationId
    );
}
~~~

~~~java
package com.acme.shop.order.application.port.out;

import com.acme.shop.order.domain.OrderId;
import com.acme.shop.shared.domain.ActorId;
import com.acme.shop.shared.domain.TenantId;
import com.acme.shop.shared.application.context.CorrelationId;

public interface OrderAuditPort {
    void recordPlaced(
        OrderId orderId,
        ActorId actorId,
        TenantId tenantId,
        CorrelationId correlationId
    );
}
~~~

The use case coordinates ports using internal types:

~~~java
package com.acme.shop.order.application.service;

import com.acme.shop.order.application.PlaceOrderCommand;
import com.acme.shop.order.application.port.in.PlaceOrderUseCase;
import com.acme.shop.order.application.port.out.OrderAuditPort;
import com.acme.shop.order.application.port.out.OrderRepository;
import com.acme.shop.order.application.port.out.PaymentPort;
import com.acme.shop.order.domain.Order;
import com.acme.shop.shared.application.context.RequestContext;

public final class PlaceOrderService implements PlaceOrderUseCase {
    private final OrderRepository orders;
    private final PaymentPort payments;
    private final OrderAuditPort audit;

    public PlaceOrderService(
        OrderRepository orders,
        PaymentPort payments,
        OrderAuditPort audit
    ) {
        this.orders = orders;
        this.payments = payments;
        this.audit = audit;
    }

    @Override
    public void execute(PlaceOrderCommand command, RequestContext context) {
        Order order = Order.create(command.customerId(), command.lines());

        payments.authorize(
            order.id(),
            order.total(),
            context.correlationId()
        );

        orders.save(order);

        audit.recordPlaced(
            order.id(),
            context.actor().actorId(),
            context.actor().tenantId(),
            context.correlationId()
        );
    }
}
~~~

Pass only the slice of context that each port genuinely needs. A payment gateway typically needs the correlation ID to match requests; the audit port needs the actor and tenant to record who performed the action. Do not pass the full `RequestContext` to every dependency if that dependency does not need the actor.

If the actor affects a business decision, the use case uses the actor to call a policy or check permissions. If the actor is only for auditing, keep it at the application boundary and audit port. Do not push the correlation ID into domain entities or value objects merely for logging; that is not business data of the aggregate.

## 5. Forwarding Correlation IDs Through Outbound Adapters

The HTTP adapter translates the internal correlation ID into a header according to the target system's contract:

~~~java
package com.acme.shop.order.adapter.out.payment;

import com.acme.shop.order.application.port.out.PaymentPort;
import com.acme.shop.order.domain.Money;
import com.acme.shop.order.domain.OrderId;
import com.acme.shop.shared.application.context.CorrelationId;
import org.springframework.web.client.RestClient;

final class HttpPaymentAdapter implements PaymentPort {
    private final RestClient client;

    HttpPaymentAdapter(RestClient client) {
        this.client = client;
    }

    @Override
    public void authorize(
        OrderId orderId,
        Money amount,
        CorrelationId correlationId
    ) {
        client.post()
            .uri("/v1/authorizations")
            .header("X-Correlation-ID", correlationId.value())
            .body(new AuthorizeRequest(orderId.value(), amount.amount()))
            .retrieve()
            .toBodilessEntity();
    }
}
~~~

The DTO sent to the provider belongs to the same adapter package:

~~~java
package com.acme.shop.order.adapter.out.payment;

import java.math.BigDecimal;

record AuthorizeRequest(String orderId, BigDecimal amount) {}
~~~

The header name must follow the internal contract between services; do not assume every external provider supports `X-Correlation-ID`. If a provider does not support it, still log/record the correlation ID in adapter logs/spans and save the provider request ID when a response is returned.

An adapter test with WireMock should verify that the header is actually sent. Assume `provider` is a started `WireMockServer` and the adapter is configured with the server's base URL:

~~~java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import org.junit.jupiter.api.Test;

@Test
void forwardsCorrelationIdToPaymentProvider() {
    provider.stubFor(post(urlEqualTo("/v1/authorizations"))
        .willReturn(aResponse().withStatus(204)));
    var correlationId = new CorrelationId("corr-8f21");

    adapter.authorize(ORDER_ID, AMOUNT, correlationId);

    provider.verify(postRequestedFor(urlEqualTo("/v1/authorizations"))
        .withHeader("X-Correlation-ID", equalTo("corr-8f21")));
}
~~~

Do not forward the user's `Jwt` or access token to a provider just to preserve actor context. If the target system needs user identity, design a separate delegation/token-exchange mechanism and restrict audience and scope. A correlation ID does not grant access rights.

With OpenTelemetry, let HTTP instrumentation inject `traceparent` and allowed baggage. Do not manually copy the `traceparent` string from the incoming request into every outbound call; instrumentation must establish proper parent-child relationships and manage span lifecycles.

## 6. Preserving Context Across Messages and Async Tasks

When a use case publishes a message, include the correlation ID in an agreed envelope or metadata:

~~~java
public record OrderPlacedEnvelope(
    OrderPlaced payload,
    String correlationId,
    String initiatedByActorId,
    String tenantId
) {}
~~~

The consumer reads the correlation ID from an envelope whose origin has been verified, then builds the appropriate context for its use case. The correlation ID is preserved to link logs across the workflow. Trace context can be injected/extracted separately via message headers using W3C Trace Context; the consumer can start a new span linked to the previous trace.

`initiatedByActorId` is provenance for auditing, not automatically the consumer's authenticated identity. The consumer authenticates its own service identity and applies that service's permissions. Only use the original actor for business decisions when the message contract, origin, and metadata integrity are explicitly trusted.

For retries or dead-letter queues:

- Keep the original business correlation ID to trace across attempts.
- Create a new span for each processing attempt or retry; do not reuse old span IDs.
- Record the attempt number and message ID as separate metadata.
- Use an idempotency key to prevent duplicate side effects; do not use the correlation ID in place of this key.
- Do not put actor ID or tenant ID in a message if the consumer does not need them.

Do not rely on `ThreadLocal` to carry context across executors, coroutines, or message listeners. Context must be passed explicitly in the application contract; tracing context can be propagated by instrumentation libraries via supported context-propagation mechanisms.

## 7. Logging, Tracing, and Metrics Without Leaking Sensitive Data

A structured business event log might look like:

~~~json
{
  "event": "order.placed",
  "correlation_id": "corr-8f21",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "actor_id": "user-42",
  "tenant_id": "tenant-7",
  "operation": "PlaceOrder",
  "outcome": "success"
}
~~~

The values above are examples only. Prefer structured logging to avoid arbitrary string concatenation. Log the correlation ID, a pseudonymized actor ID if needed, the operation, the outcome, and the provider request ID. Do not log access tokens, cookies, passwords, card data, sensitive request content, or full JWTs.

Do not use correlation ID, actor ID, or tenant ID as metric labels because they have very high cardinality. Use bounded dimensions such as operation, adapter, provider, outcome, and status class. Correlation ID belongs in logs/traces for investigating a specific request; metrics are for viewing trends and rates.

## 8. Testing Context Propagation

### Use Case Unit Test

The test verifies that context is passed accurately to the ports that need it. No Spring, servlet, or OpenTelemetry SDK is needed in application unit tests:

~~~java
import com.acme.shop.order.application.PlaceOrderCommand;
import com.acme.shop.order.domain.Money;
import com.acme.shop.order.domain.OrderId;
import com.acme.shop.shared.application.context.*;
import com.acme.shop.shared.domain.ActorId;
import com.acme.shop.shared.domain.TenantId;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verify;

@Test
void forwardsCorrelationAndActorToTheRequiredPorts() {
    var actor = new ActorContext(
        new ActorId("user-42"),
        new TenantId("tenant-7"),
        ActorContext.ActorType.USER
    );
    var correlationId = new CorrelationId("corr-8f21");
    var context = new RequestContext(correlationId, actor);
    var command = PlaceOrderFixtures.validCommand();

    service.execute(command, context);

    var orderId = ArgumentCaptor.forClass(OrderId.class);
    verify(payments).authorize(
        orderId.capture(),
        any(Money.class),
        eq(correlationId)
    );
    verify(audit).recordPlaced(
        eq(orderId.getValue()),
        eq(actor.actorId()),
        eq(actor.tenantId()),
        eq(correlationId)
    );
}
~~~

This test protects the contract between the application and output ports: correlation ID flows to the gateway; actor and tenant flow to audit. If the use case accidentally generates a new correlation ID or drops actor metadata, the test will catch it.

### Inbound Adapter Factory Test

Verify three key cases:

- A verified principal maps the subject and tenant correctly.
- When the header is absent, the adapter generates a valid new correlation ID.
- Malformed headers or principals missing required claims are rejected; no default actor is fabricated.

Format validation example:

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void rejectsMalformedCorrelationHeader() {
    assertThrows(
        IllegalArgumentException.class,
        () -> new CorrelationId("bad value with spaces")
    );
}
~~~

Factory tests can verify claim mapping and ID generation when the header is missing. These are data-mapping tests only; signature/issuer/audience verification still belongs in security filter integration tests:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.jwt.Jwt;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

@Test
void mapsVerifiedPrincipalAndCreatesCorrelationIdWhenHeaderIsMissing() {
    var jwt = Jwt.withTokenValue("test-token")
        .header("alg", "RS256")
        .claim("sub", "user-42")
        .claim("tenant_id", "tenant-7")
        .build();

    var context = factory.create(jwt, null);

    assertEquals("user-42", context.actor().actorId().value());
    assertEquals("tenant-7", context.actor().tenantId().value());
    assertNotNull(context.correlationId().value());
}
~~~

An adapter integration test can send a request through the security filter and verify that the controller receives the verified principal and passes the correlation ID to the use case. This test verifies framework wiring; it complements unit tests rather than replacing them.

### Message Propagation Test

Use a fake publisher and consumer to verify that the correlation ID in the envelope is preserved after receiving the message. Check that actor provenance is not treated as the service identity, and that retries keep the same business correlation ID while creating a new attempt/span per instrumentation.

## 9. Common Design Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Passing `HttpServletRequest` or `Jwt` into a use case | Application depends on framework and protocol | Map to `RequestContext` in the inbound adapter |
| Reading actor ID from the request body | Client can spoof the actor | Read from the verified principal |
| Using correlation ID as authorization | Metadata is mistaken for a credential | Authorize based on verified actor and policy |
| Using one ID for correlation, trace, and idempotency | Loses lifecycle boundaries and semantics | Use each ID type for its own purpose |
| Using a custom `ThreadLocal` | Context is easily lost in async execution or thread reuse | Pass explicitly; use instrumentation for trace context |
| Forwarding access tokens to every gateway | Leaks credentials and exceeds audience scope | Use service credentials or separate delegation |
| Logging the full principal/token | Leaks sensitive data | Log only minimal, filtered metadata |
| Putting correlation ID in metric labels | Unbounded cardinality growth | Use correlation ID in logs/traces; metrics use bounded dimensions |

## 10. Review Checklist

- [ ] Correlation ID is validated or generated at the inbound adapter.
- [ ] Actor context is built from a verified principal/service identity.
- [ ] Application accepts only internal context types, never framework types.
- [ ] Use case forwards correlation ID and actor only to output ports that need them.
- [ ] Outbound adapters transmit correlation ID per the provider's contract.
- [ ] Messages preserve correlation ID and tracing context via two separate mechanisms.
- [ ] Actor provenance is not treated as the consumer's credential.
- [ ] Idempotency key is not replaced by correlation ID.
- [ ] Logs contain no tokens or sensitive data; metrics have no high-cardinality labels.
- [ ] Unit tests, adapter tests, and message tests verify context propagation.

## 11. Practice Exercise

A REST API receives an order confirmation command. The request flows through a use case, calls a Payment service, saves an audit record, and publishes a message to the shipping system. Currently the controller passes `HttpServletRequest` into the use case; each adapter generates its own request ID, making it impossible to find all logs for a single confirmation.

Refactor this design according to Clean Architecture.

In your solution:

1. Design `CorrelationId`, `ActorContext`, and `RequestContext` using internal types.
2. Show how the inbound adapter extracts the actor from the verified principal and generates a correlation ID when the header is missing.
3. Update the input port/use case signature to accept the context without Spring types.
4. Indicate which output ports need correlation ID and which need actor/tenant for auditing.
5. Describe how the HTTP adapter and message publisher forward the correlation ID; explain the separate role of `traceparent`.
6. Propose unit tests, adapter tests, and message tests to prove context is preserved.
7. List data that must not be logged and explain why correlation ID must not be used as a metric label or idempotency key.

A good design must trace a single business operation across multiple adapters, keep actor provenance trustworthy, and allow the application to be tested independently of the framework transporting the request.

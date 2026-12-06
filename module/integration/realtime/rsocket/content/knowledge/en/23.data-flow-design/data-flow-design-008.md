# Propagating Context with Reactor Context Across Asynchronous Boundaries

In a reactive application, a request can pass through many services, repositories, schedulers, and callbacks before completing. Those components often need to share cross-cutting data throughout processing, such as a correlation ID, tenant, locale, or tracing fields. Passing all of these values as parameters to every method bloats function signatures and forces unrelated classes to know about request context.

Reactor provides Context to attach data to a subscription rather than to a thread. Context travels along the reactive chain when publishers are composed properly, even when the pipeline switches threads via publishOn or subscribeOn. This is important with RSocket and Spring because a single interaction can execute asynchronously across multiple threads.

However, Reactor Context exists only within the current process and subscription. It does not automatically cross the RSocket network, does not automatically appear inside an independent CompletableFuture, and does not automatically turn into a ThreadLocal. To cross those boundaries, the application must propagate or restore context explicitly.

## 1. Why Is Reactor Context Needed?

Suppose an order lookup request traverses an RSocket handler, service, repository, and audit service. Each component needs a correlation ID for logging and a tenant ID to scope data. Without context, every method must accept these extra parameters:

~~~java
findOrder(orderId, tenantId, correlationId)
loadItems(orderId, tenantId, correlationId)
writeAudit(orderId, tenantId, correlationId)
~~~

As the amount of cross-cutting information grows, repetitive parameter passing reduces readability and couples intermediate layers to data they do not directly use.

Reactor Context solves this by associating key-value pairs with the subscriber:

~~~java
Mono<OrderView> result = orderService.findOrder("ORD-42")
    .contextWrite(context -> context
        .put(ContextKeys.CORRELATION_ID, "req-8f21")
        .put(ContextKeys.TENANT_ID, "tenant-17")
    );
~~~

Upstream publishers can read those values when the subscription runs. Services do not need correlation ID or tenant ID added to every method signature.

## 2. Context Belongs to the Subscription, Not the Thread

Context is an immutable data structure tied to the subscriber. When a subscriber subscribes to a publisher, Reactor supplies the Context to operators in the chain. Each subscription has its own Context; two concurrent subscriptions can carry two different sets of values even while using the same singleton service.

| Characteristic | Reactor Context | ThreadLocal |
|---|---|---|
| Scope | Subscriber/subscription | Thread |
| Across thread switches | Propagated along the reactive chain | Does not follow automatically |
| Updates | Immutable, produces a new Context | Mutates the value attached to the thread |
| Reading | deferContextual, ContextView | ThreadLocal.get() |
| Concurrent request isolation | Per subscription | Prone to mix-ups when threads are reused |

Context is not a global mutable map. Each call to contextWrite produces a new Context for its corresponding subscription scope. Therefore, never store Context in a singleton controller field or keep a shared currentTenant variable across requests.

## 3. Declaring Context Keys

Centralize shared keys in one class to avoid typos and name collisions across modules. You can use objects as keys instead of generic strings:

~~~java
public final class ContextKeys {

    private ContextKeys() {
    }

    public static final Object CORRELATION_ID = new Object();
    public static final Object TENANT_ID = new Object();
    public static final Object LOCALE = new Object();
}
~~~

The key is a shared object, while the value belongs to each subscription. If using Strings as keys, use a clear namespace such as com.example.orders.correlationId to avoid collisions with libraries or other modules.

Do not put access tokens, passwords, or secrets into Context merely for convenience. Context can be observed by operators, hooks, and code within the same pipeline; include only truly necessary values and handle them as sensitive data if applicable.

## 4. Writing Context with contextWrite

contextWrite adds or replaces values in the Context that a subscriber supplies to upstream operators. Example:

~~~java
Mono<OrderView> result = orderService.findOrder("ORD-42")
    .contextWrite(context -> context
        .put(ContextKeys.CORRELATION_ID, "req-8f21")
        .put(ContextKeys.TENANT_ID, "tenant-17")
    );
~~~

Context is applied when the publisher is subscribed to, not when the result variable is constructed. This fits Reactor's lazy publishers: you can build the pipeline first, then attach context at the execution boundary.

You can write a helper to attach context to a request:

~~~java
public static <T> Mono<T> withRequestContext(
    Mono<T> pipeline,
    String correlationId,
    String tenantId
) {
    return pipeline.contextWrite(context -> context
        .put(ContextKeys.CORRELATION_ID, correlationId)
        .put(ContextKeys.TENANT_ID, tenantId)
    );
}
~~~

With Flux, usage is similar:

~~~java
Flux<OrderEvent> events = orderService.watch("ORD-42")
    .contextWrite(context -> context
        .put(ContextKeys.CORRELATION_ID, "stream-91")
        .put(ContextKeys.TENANT_ID, "tenant-17")
    );
~~~

## 5. Reading Context with deferContextual

To read Context while a subscription runs, use Mono.deferContextual or Flux.deferContextual. They receive a ContextView, a read-only view of the current Context:

~~~java
import reactor.core.publisher.Mono;

public Mono<OrderView> findOrder(String orderId) {
    return Mono.deferContextual(context -> {
        String correlationId = context.get(ContextKeys.CORRELATION_ID);
        String tenantId = context.get(ContextKeys.TENANT_ID);

        return orderRepository.findByTenantAndId(tenantId, orderId)
            .map(order -> OrderView.from(order))
            .doOnNext(order ->
                log.debug("Loaded order; correlationId={}", correlationId)
            );
    });
}
~~~

deferContextual defers reading until a subscriber joins and provides that specific subscriber's Context. This is a safe way to read per-request data inside singleton services.

If a value is optional, use getOrDefault or getOrEmpty instead of calling get and letting a missing key throw an error:

~~~java
Mono<String> currentCorrelationId = Mono.deferContextual(context ->
    Mono.just(context.getOrDefault(
        ContextKeys.CORRELATION_ID,
        "no-correlation-id"
    ))
);
~~~

Only use a default value when permitted by business rules. For tenants or security identities, missing context should generally be treated as a configuration or authentication error rather than silently assigning a default tenant.

## 6. Understanding Propagation Direction and contextWrite Placement

A common point of confusion is that contextWrite propagates Context from downstream toward upstream. It provides Context to publishers preceding it in the reactive chain.

~~~java
Mono<String> source = Mono.deferContextual(context ->
    Mono.just(context.get("region"))
);

Mono<String> result = source
    .map(region -> "Region: " + region)
    .contextWrite(context -> context.put("region", "ap-southeast-1"));
~~~

When a subscriber subscribes to result, Context flows backward through the operators. deferContextual at the source sees the region provided by contextWrite.

Conversely, if you place contextWrite inside an upstream branch expecting downstream operators to read that new value, the outcome may differ from expectations. Remember the rule: contextWrite modifies the Context visible to the portion of the pipeline upstream of that operator itself.

Context is not data emitted through onNext. It does not alter DTOs or payloads. If a function needs a value to construct output data, read Context with deferContextual and pass that value into the transformation.

## 7. Context Across flatMap and Nested Publishers

When composing publishers with Reactor operators such as flatMap, concatMap, map, or then, the subscriber's Context is preserved through the chain. Inner publishers are subscribed to as part of that pipeline.

~~~java
public Mono<OrderView> loadOrderWithAudit(String orderId) {
    return Mono.deferContextual(context -> {
        String correlationId = context.get(ContextKeys.CORRELATION_ID);
        String tenantId = context.get(ContextKeys.TENANT_ID);

        return orderRepository.findByTenantAndId(tenantId, orderId)
            .flatMap(order ->
                auditService.recordRead(order)
                    .thenReturn(OrderView.from(order))
            );
    });
}
~~~

flatMap links asynchronous steps into the same pipeline. auditService.recordRead(order) can use Mono.deferContextual to read the correlation ID from the active subscription's Context. That avoids passing correlation ID through every callback.

You can place deferContextual deeper inside a nested publisher:

~~~java
public Mono<Void> recordRead(Order order) {
    return Mono.deferContextual(context -> {
        String correlationId = context.get(ContextKeys.CORRELATION_ID);
        return auditRepository.insert(
            new AuditRecord(order.id(), correlationId)
        );
    });
}
~~~

This works because the publisher is returned and composed within the same subscription. If you create an independent subscription via subscribe() inside a service, it no longer automatically shares the parent pipeline's lifecycle and Context.

## 8. Context Across publishOn and subscribeOn

publishOn switches processing of downstream operators to another scheduler. subscribeOn affects where subscription and the upstream source execute. Both can switch threads, yet Reactor Context is preserved across standard reactive operators:

~~~java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<String> result = Mono.deferContextual(context ->
        Mono.just(context.get(ContextKeys.CORRELATION_ID))
    )
    .publishOn(Schedulers.parallel())
    .map(id -> "processed-" + id)
    .subscribeOn(Schedulers.boundedElastic())
    .contextWrite(context ->
        context.put(ContextKeys.CORRELATION_ID, "req-8f21")
    );
~~~

There is no need to manually copy Context into a ThreadLocal variable just because the pipeline switches schedulers. Standard Reactor operators propagate subscriber Context with the subscription, independent of the running thread.

This does not mean every external library understands Reactor Context. A callback calling ThreadLocal.get() or an imperative API will not automatically see data in Context. When crossing such boundaries, pass required values explicitly or use a compatible context propagation mechanism.

## 9. Crossing CompletableFuture and Executor Boundaries

CompletableFuture is not a Reactor publisher. When calling a library that returns a future, do not assume callbacks inside the future can read Reactor Context. Extract the needed values inside deferContextual and pass them into the imperative API:

~~~java
import java.util.concurrent.CompletableFuture;
import reactor.core.publisher.Mono;

public Mono<LegacyResult> callLegacy(
    String orderId
) {
    return Mono.deferContextual(context -> {
        String correlationId =
            context.get(ContextKeys.CORRELATION_ID);

        CompletableFuture<LegacyResult> future =
            legacyClient.fetchAsync(orderId, correlationId);

        return Mono.fromFuture(future);
    });
}
~~~

Similarly, when running a blocking call on an executor, capture values before switching schedulers:

~~~java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

public Mono<LegacyResult> callBlocking(
    String orderId
) {
    return Mono.deferContextual(context -> {
        String correlationId =
            context.get(ContextKeys.CORRELATION_ID);

        return Mono.fromCallable(() ->
                legacyClient.fetch(orderId, correlationId)
            )
            .subscribeOn(Schedulers.boundedElastic());
    });
}
~~~

In both examples, the callback does not need to read Reactor Context directly. The value is read at the reactive boundary and passed as an explicit parameter to the external API. This is usually the simplest, easiest-to-test, and least configuration-dependent approach.

If you need to bridge multiple values into a legacy library's ThreadLocal, you can use Micrometer Context Propagation with registered and configured accessors. Reactor's contextCapture() or automatic propagation mode can assist with this integration depending on version and configuration. Do not enable or rely on automatic mechanisms without verifying dependencies, accessors, and runtime behavior upon subscription.

## 10. Avoiding Detached Subscriptions Inside Pipelines

A common mistake is calling subscribe() inside a service to launch side work and then returning a different publisher:

~~~java
// Do not do this: audit subscription is detached from the request pipeline.
public Mono<Order> findOrder(String orderId) {
    auditService.recordRead(orderId).subscribe();
    return orderRepository.findById(orderId);
}
~~~

A detached audit subscription may miss the parent request's Context, will not be cancelled together with the parent request, and its errors will not propagate to the caller. It can also keep running after the client has cancelled the RSocket interaction.

Compose side work using then, flatMap, or when:

~~~java
public Mono<Order> findOrder(String orderId) {
    return orderRepository.findById(orderId)
        .flatMap(order ->
            auditService.recordRead(order)
                .thenReturn(order)
        );
}
~~~

When auditService.recordRead reads Context via deferContextual, it sees the same request's Context. Errors and cancellation are also managed within the same pipeline.

## 11. Reactor Context Does Not Cross the RSocket Network Automatically

Context is tied only to a subscription within a single process. When a client sends RSocket frames to a server, Reactor Context is not automatically serialized into metadata or payloads. If a correlation ID, tenant, or trace context must cross the network, the application must place that information into the transport protocol.

A simple approach is placing the correlation ID in a request envelope:

~~~java
public record OrderLookupRequest(
    String orderId,
    String correlationId
) {
}
~~~

The client reads Context and constructs the RSocket payload:

~~~java
public Mono<OrderView> lookupRemotely(String orderId) {
    return Mono.deferContextual(context -> {
        String correlationId =
            context.get(ContextKeys.CORRELATION_ID);

        return requester.route("orders.lookup")
            .data(new OrderLookupRequest(orderId, correlationId))
            .retrieveMono(OrderView.class);
    });
}
~~~

On the server, the handler extracts the value from the envelope and populates Context for the local processing pipeline:

~~~java
@MessageMapping("orders.lookup")
public Mono<OrderView> lookup(OrderLookupRequest request) {
    return orderService.findOrder(request.orderId())
        .contextWrite(context -> context.put(
            ContextKeys.CORRELATION_ID,
            request.correlationId()
        ));
}
~~~

If using RSocket metadata instead of a request envelope, serialize correlation ID or tracing fields as a metadata entry with an appropriate MIME type, then parse them at the receiving adapter. Route metadata, authentication metadata, and custom tracing metadata can coexist in composite metadata, provided each has an explicit MIME type and handling rule.

Do not place bearer tokens in correlation fields or logs. Security identities must use authentication metadata and corresponding Spring Security mechanisms; correlation IDs are strictly for correlating logs and traces.

## 12. Combining with Spring Security

In reactive applications, Spring Security stores SecurityContext in Reactor Context. Therefore, never retrieve the user identity from a custom ThreadLocal in a reactive service. Read Authentication via ReactiveSecurityContextHolder:

~~~java
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;

public Mono<AccountView> currentAccount() {
    return ReactiveSecurityContextHolder.getContext()
        .map(SecurityContext::getAuthentication)
        .flatMap(authentication ->
            accountService.findForSubject(authentication.getName())
        );
}
~~~

Spring Security provides mechanisms to populate and propagate the security context along the reactive chain. When a handler is invoked via RSocket Security, interceptors authenticate the interaction's credentials and place Authentication into the reactive context appropriately. Applications should use ReactiveSecurityContextHolder or Spring integrations instead of copying the principal into a shared field.

If a request needs both a correlation ID and a security context, they can coexist in Reactor Context for separate purposes. Never use a correlation ID to authorize permissions, and never treat a client-supplied tenant value as an authenticated tenant.

## 13. Testing Context with StepVerifier

You can test reading and writing Context without opening a network connection:

~~~java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class RequestContextTest {

    @Test
    void shouldReadCorrelationIdFromContext() {
        Mono<String> pipeline = Mono.deferContextual(context ->
            Mono.just(context.get(ContextKeys.CORRELATION_ID))
        );

        StepVerifier.create(
                pipeline.contextWrite(context ->
                    context.put(ContextKeys.CORRELATION_ID, "test-123")
                )
            )
            .expectNext("test-123")
            .verifyComplete();
    }
}
~~~

Also verify that two concurrent subscriptions do not share tenants:

~~~java
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

Mono<String> tenant = Mono.deferContextual(context ->
    Mono.just(context.get(ContextKeys.TENANT_ID))
);

StepVerifier.create(Mono.zip(
        tenant.contextWrite(context ->
            context.put(ContextKeys.TENANT_ID, "tenant-A")
        ),
        tenant.contextWrite(context ->
            context.put(ContextKeys.TENANT_ID, "tenant-B")
        )
    ))
    .expectNextMatches(pair ->
        "tenant-A".equals(pair.getT1())
            && "tenant-B".equals(pair.getT2())
    )
    .verifyComplete();
~~~

The zip result must preserve tenant-A on the first subscription and tenant-B on the second subscription. This is an important test for singleton services called concurrently by many RSocket requests.

For CompletableFuture or Executor boundaries, test that values are captured and passed to callbacks. For RSocket client/server, integration tests should verify that correlation IDs are serialized via metadata or payload and reconstructed into Context on the receiving side; internal Context unit tests do not prove data crossed the network.

## 14. Common Mistakes

| Symptom | Cause | Fix |
|---|---|---|
| deferContextual reports missing key | Missing downstream contextWrite or mismatched key | Check Context write placement and standardize keys |
| Context exists in service but disappears in legacy library callback | Callback does not execute inside the reactive subscription | Capture values and pass explicitly or use configured context propagation |
| Context lost after manual subscribe() | Created a detached subscription | Compose the publisher into the parent pipeline |
| Tenant data leaks across requests | Stored tenant in a shared mutable field | Put tenant in per-subscription Context and authenticate its source |
| Expected Context to cross RSocket automatically but server sees nothing | Context is not serialized over the network | Send tracing/custom metadata or an envelope and rebuild Context on the server |
| ThreadLocal returns null after publishOn | Thread changed without a bridge | Use Reactor Context; bridge ThreadLocal only when a library truly requires it |
| Context has stale values | contextWrite placed incorrectly or key overwritten | Check downstream-to-upstream direction and write order |

## 15. Design Rules

When designing a reactive data flow, clarify:

1. Which values belong to the request/subscription, such as correlation ID or authenticated tenant?
2. Which component produces the value and at which boundary must contextWrite be called?
3. Which components need to read the value, and can they use deferContextual or ReactiveSecurityContextHolder?
4. Does the pipeline cross nested publishers, schedulers, Futures, or imperative APIs?
5. If crossing the RSocket network, which values must be serialized into metadata or payloads?
6. Which values are security data that must be handled by security mechanisms rather than custom context?

Keep Context small, use namespaced keys, never store per-user mutable state in singletons, and compose publishers instead of subscribing manually. These principles keep context aligned with the right request even when many interactions run concurrently over the same RSocket connection.

## 16. Conclusion

Reactor Context stores subscription-scoped context inside a reactive pipeline. contextWrite provides values to upstream stages, while deferContextual reads values when the subscription runs. Context is preserved across Reactor operators and scheduler switches, yet it does not automatically enter ThreadLocals, detached subscriptions, CompletableFutures, or RSocket frames.

When crossing imperative APIs, capture and pass required values explicitly or use configured Micrometer Context Propagation. When crossing the RSocket network, send tracing/custom metadata or request envelopes and reconstruct Context on the receiving side. For security identities, use the Spring Security reactive context. Respecting these boundaries cleanly keeps correlation, tenant, and principal accurate per request without leaking data across concurrent interactions.

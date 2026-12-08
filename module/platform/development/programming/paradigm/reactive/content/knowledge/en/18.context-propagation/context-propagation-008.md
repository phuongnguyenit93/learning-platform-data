# Avoiding context leakage across requests sharing streams

## Why can sharing streams mix up context?

In a reactive application, multiple requests may traverse the same pipeline or listen to the same event stream. Each request typically carries its own metadata such as `requestId`, `tenantId`, current user, access permissions, locale, or tracing information. If this metadata is stored in a shared mutable variable, an improperly managed `ThreadLocal`, or a publisher that shares a single request-dependent execution, data from one request can appear inside another request.

Project Reactor provides `Context` to attach metadata to a subscription. `Context` propagates upstream from the subscriber and can be read via `deferContextual`. Each subscription has its own context, even when multiple subscribers share the same cold publisher. However, when a pipeline uses `share()`, `publish().refCount(...)`, or another multicast mechanism, multiple subscribers may share a single upstream subscription. That upstream subscription uses the context of the subscriber that initiated the connection; contexts of subscribers joining later do not automatically replace the context already bound to that upstream.

This requires special attention when a shared source reads `tenantId` or authentication info before the sharing boundary. If a subscriber for tenant A initiates the connection, the source may be created with context A; a subscriber for tenant B joining afterward still receives signals from that same upstream source. With multi-tenant data, this bug can become a cross-request data leak.

## Context belongs to a subscription

`Context` is an immutable key-value structure attached by Reactor to the subscriber. The `contextWrite` operator creates a new context for upstream; `deferContextual` reads `ContextView` at subscription time. Context travels with the subscription across scheduler boundaries, so it does not depend on the current thread like `ThreadLocal`.

```java
import reactor.core.publisher.Mono;

Mono<String> currentRequest = Mono.deferContextual(context ->
    Mono.just("request=" + context.get("requestId"))
);

Mono<String> requestA = currentRequest
    .contextWrite(context -> context.put("requestId", "req-A"));

Mono<String> requestB = currentRequest
    .contextWrite(context -> context.put("requestId", "req-B"));
```

Both publishers derive from the same `currentRequest`, yet each subscription gets its own context. Subscribing to `requestA` makes `deferContextual` read `req-A`; subscribing to `requestB` makes it read `req-B`. There is no need to create a global `currentRequestId` variable and mutate it before each request.

### contextWrite acts upstream

Context propagates from the subscriber backward toward the source. Therefore, the placement of `contextWrite` in the operator chain matters:

```java
Mono<String> result = Mono.deferContextual(context ->
        Mono.just(context.get("tenantId")))
    .map(tenantId -> "Processing tenant " + tenantId)
    .contextWrite(context -> context.put("tenantId", "tenant-A"));
```

`contextWrite` sits downstream of `deferContextual`, so the value is added to the context before subscription travels up to the source. Conversely, placing `contextWrite` upstream of a context-reading operator leaves that operator unable to see values written after it. When debugging, trace context propagation from subscriber up to publisher rather than reading code downward along the data flow.

Context is immutable structurally, yet values stored inside can still be mutable objects. Avoid putting mutable `Map`s, collections, or mutable request objects into Context and modifying them from multiple branches. Store immutable metadata values such as ID strings, enums, immutable principals, or read-only context objects.

## The share boundary: one upstream cannot carry multiple request contexts

`share()` allows multiple active subscribers to receive signals from a single upstream subscription. This avoids re-running a cold source for every subscriber, but it also means upstream is subscribed to only once during the lifetime of the shared connection. The context of the subscriber triggering the connection is used when subscribing upstream; later subscribers cannot cause the running source to re-execute with a different context.

```mermaid
flowchart TD
    A["Subscriber A<br/>Context: tenant-A"] --> S["share / refCount"]
    B["Subscriber B<br/>Context: tenant-B"] --> S
    S --> U["Single upstream subscription"]
    U --> C["Upstream deferContextual<br/>reads connection-initiating context"]
    C --> P["Event source"]
```

The following example carries risk if `eventClient.eventsForCurrentTenant()` reads tenant from Reactor Context inside the source:

```java
Flux<Event> sharedTenantEvents = Flux.deferContextual(context ->
        eventClient.eventsForTenant(context.get("tenantId")))
    .share();
```

Suppose subscriber A with context `tenant-A` is the first to trigger connection to the source. `deferContextual` creates a publisher for tenant A. When subscriber B with context `tenant-B` joins the same `sharedTenantEvents`, B still receives signals from the upstream running for tenant A. Context B does not cause `share()` to spin up a separate upstream source.

For sources containing tenant data or access permissions, do not place tenant selection upstream of a publisher shared across multiple tenants. Choose one of two approaches: create separate sources per subscription context, or share a request-neutral source and apply subscriber-dependent logic downstream. If partitioned sources must be shared, each tenant must have its own publisher/connection managed by tenant key.

## Safe approach 1: create separate sources per subscription

If each request needs a data source filtered or authenticated for a specific tenant, create the source inside `deferContextual` and do not share an upstream subscription across tenants:

```java
import reactor.core.publisher.Flux;

Flux<Event> eventsForCurrentTenant = Flux.deferContextual(context -> {
    String tenantId = context.get("tenantId");
    return eventClient.eventsForTenant(tenantId);
});

Flux<Event> tenantA = eventsForCurrentTenant
    .contextWrite(context -> context.put("tenantId", "tenant-A"));

Flux<Event> tenantB = eventsForCurrentTenant
    .contextWrite(context -> context.put("tenantId", "tenant-B"));
```

Each subscription invokes the `deferContextual` supplier and builds a source publisher based on that specific subscription's context. Tenant A and tenant B have separate upstream sources. This fits when the client requires the tenant for authentication, routing, or querying data.

If the source is a long-lived stream, manage cancellation and cleanup separately for each subscription. When a request ends or a subscriber cancels, the adapter must stop the corresponding listener or request. Do not hold one tenant's subscription in a singleton and mutate the current tenant to serve subsequent requests.

## Safe approach 2: share a neutral source, apply context after share

Sometimes an application has a shared event stream that does not depend on individual requests, such as public system events or an internal stream already authorized at the infrastructure layer. You can share that source first, then apply per-subscriber Context filtering or transformations:

```java
import reactor.core.publisher.Flux;

Flux<Event> sharedEvents = eventClient.allAuthorizedEvents().share();

Flux<Event> eventsForSubscriber = sharedEvents
    .transformDeferredContextual((events, context) -> {
        String tenantId = context.get("tenantId");
        return events.filter(event -> event.tenantId().equals(tenantId));
    });

Flux<Event> tenantAEvents = eventsForSubscriber
    .contextWrite(context -> context.put("tenantId", "tenant-A"));

Flux<Event> tenantBEvents = eventsForSubscriber
    .contextWrite(context -> context.put("tenantId", "tenant-B"));
```

`transformDeferredContextual` applies a transformation at subscribe time and supplies the subscriber's context to that transformation. Because the filter lies after `share()`, each subscriber can filter by its own tenant while listening to the neutral source. Contexts A and B do not need to travel upstream into the shared subscription.

This pattern is appropriate only when every subscriber is permitted to consume the neutral source and downstream authorization is a controlled security boundary. If events contain confidential data that a subscriber is not permitted to see, do not emit all those events into a shared stream and rely solely on an application-level filter. Filter or partition at an authoritative source, such as separate broker topics, queries, or per-tenant connections. Observation operators, logs, and side effects placed before the downstream filter can also see every event; place them after the authorization step or ensure they do not expose data.

## Do not cache Context-dependent results globally

Another subtle bug occurs when caching a publisher that reads Context. `Mono.cache()` shares and stores computed signals. If a globally cached publisher depends on `tenantId`, the first subscription may determine what data gets loaded and that result is replayed to other subscribers:

```java
// Risk: one shared cache across multiple tenants.
Mono<TenantConfig> sharedConfig = Mono.deferContextual(context ->
        configClient.loadForTenant(context.get("tenantId")))
    .cache();
```

If tenant A subscribes first, the publisher may load and cache configuration A. Tenant B subscribing later may receive the cached signal without calling `loadForTenant("tenant-B")`. This is a data leak even though `deferContextual` itself correctly read the first subscription's context.

There are three safer ways to organize this:

- Do not cache Context-dependent publishers in a shared scope; let each subscription load data according to its own context.
- Cache by an explicit business key, such as `tenantId`, using a cache with a key-based retrieval API and proper TTL/eviction.
- Create cached publishers within a scope already partitioned by tenant, ensuring a publisher cannot be reused by the wrong tenant.

For example, caching by tenant key can be managed by a dedicated service:

```java
Mono<TenantConfig> configFor(String tenantId) {
    return tenantConfigCache.get(tenantId,
        key -> configClient.loadForTenant(key));
}

Mono<TenantConfig> currentConfig = Mono.deferContextual(context ->
    configFor(context.get("tenantId")));
```

Here, `tenantConfigCache` is an application cache with a key-based lookup API; it must partition keys by tenant, configure TTL/eviction, and never use a single cached value across all tenants. `deferContextual` simply retrieves the key from Context and queries the proper cache partition.

## ThreadLocal and MDC are not reliable sources of context

In traditional imperative code, `ThreadLocal` is commonly used to store request ID, current user, or tenant. This relies on the assumption that a request continues executing on the same thread. Reactive pipelines can switch threads via `publishOn`, `subscribeOn`, asynchronous clients, or event-loop callbacks; a thread pool is also reused across different requests.

If a request sets `ThreadLocal` and fails to remove it on every completion path, the thread may be reused by another request carrying stale values. Even when `remove()` is always called, thread switching still prevents the value from automatically following the subscription. This can cause logs to attach the wrong request ID or authorization code to read the wrong tenant.

Prefer Reactor `Context` for per-subscription metadata:

```java
Mono<Response> execute(Request request) {
    return Mono.deferContextual(context -> {
        String requestId = context.get("requestId");
        return service.execute(requestId);
    }).contextWrite(context -> context
        .put("requestId", request.id())
        .put("tenantId", request.tenantId()));
}
```

If logging or imperative libraries only read MDC/ThreadLocal, use a context propagation bridge compatible with your installed Reactor and library versions. Automatic or global hook configuration should be enabled deliberately and tested across thread boundaries. Do not copy metadata into a static `ThreadLocal` without restore-and-remove rules inside `finally`.

## Set context at the request boundary

In reactive web applications, place metadata into Context at the request ingress boundary before invoking downstream services. That way, services can read the same keys without passing tenant or request ID through every method signature:

```java
Mono<Receipt> handle(CreateOrderRequest request) {
    return orderService.create(request)
        .contextWrite(context -> context
            .put("requestId", request.requestId())
            .put("tenantId", request.tenantId())
            .put("principal", request.principal()));
}

Mono<Order> createOrder(CreateOrderRequest request) {
    return Mono.deferContextual(context -> {
        String tenantId = context.get("tenantId");
        Principal principal = context.get("principal");
        return orderRepository.insertForTenant(tenantId, principal, request);
    });
}
```

The example assumes `CreateOrderRequest` carries metadata already verified at the request ingress layer. Do not take `tenantId` from an arbitrary client-supplied field and treat it as a verified identity; the security layer must verify the principal and access permissions before writing Context. Context helps carry metadata through the pipeline; it does not replace authentication or permission checks at the data layer.

Keep Context keys consistent using constants or wrapper types instead of scattering raw strings. In large applications, create helpers to read Context and return clear errors when a key is missing, avoiding `get` on a nonexistent key that triggers obscure errors deep inside the pipeline.

## Testing Context isolation between subscriptions

A cold publisher using `deferContextual` must read each subscription's own context:

```java
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

Mono<String> tenantName = Mono.deferContextual(context ->
    Mono.just(context.get("tenantId")));

StepVerifier.create(tenantName.contextWrite(context ->
        context.put("tenantId", "tenant-A")))
    .expectNext("tenant-A")
    .verifyComplete();

StepVerifier.create(tenantName.contextWrite(context ->
        context.put("tenantId", "tenant-B")))
    .expectNext("tenant-B")
    .verifyComplete();
```

Both test runs subscribe to the same publisher, yet each receives its corresponding tenant. This is a basic check to catch request or tenant variables captured at assembly time.

You can test Context-based transformations separately with a finite source, then add integration tests with a shared source and two concurrently active subscribers:

```java
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

Flux<Event> allEvents = Flux.just(eventA, eventB);

Flux<Event> visible = allEvents.transformDeferredContextual((events, context) -> {
    String tenantId = context.get("tenantId");
    return events.filter(event -> event.tenantId().equals(tenantId));
});

StepVerifier.create(visible.contextWrite(context ->
        context.put("tenantId", "tenant-A")))
    .expectNextMatches(event -> event.tenantId().equals("tenant-A"))
    .verifyComplete();

StepVerifier.create(visible.contextWrite(context ->
        context.put("tenantId", "tenant-B")))
    .expectNextMatches(event -> event.tenantId().equals("tenant-B"))
    .verifyComplete();
```

`eventA` and `eventB` in the snippet are two sample events with matching tenants. In integration tests, replace `Flux.just` with the shared event source and keep two subscribers active concurrently; emit events for different tenants and confirm A receives only A events and B receives only B events. Also test late-joining subscribers, one subscriber cancelling while upstream continues serving the remaining subscriber.

For caches, test reversed subscription orders: A before B and B before A. If the first subscriber's outcome affects the second subscriber, the cached publisher may be holding Context-dependent data in too broad a scope. For tenant data, tests should verify return values as well as repository/client invocation counts and cache keys used.

## Context leakage prevention checklist

- Put `requestId`, `tenantId`, and the authenticated principal into Reactor `Context` at the request boundary.
- Use `deferContextual` or `transformDeferredContextual` to read Context inside the pipeline.
- Identify where sharing operators sit; any source reading Context upstream of `share` receives only the context of the subscription that initiated the connection.
- Do not share a source already scoped to a specific tenant or principal across multiple tenants.
- If sharing a neutral source, place per-subscriber logic downstream and verify security boundaries before emitting data.
- Do not use a global cache for Context-dependent publishers; cache by tenant/request key with clear TTL.
- Do not use `ThreadLocal` or MDC as a source of business data in pipelines switching threads; use a compatible bridge if integrating imperative libraries.
- Do not place shared mutable objects in Context; store only immutable metadata or read-only objects.
- Test multiple subscriptions, subscriber ordering, cancellation, cache hits/misses, and concurrent access.

## Safe shared-stream design workflow

Before sharing a `Flux`, determine whether the source depends on request, tenant, or access permissions. If it does, create the source per subscription or partition sources by security key. If the source is genuinely neutral, you can share upstream and then apply Context-based transformations downstream. Never let the first subscriber dictate data context for all subsequent subscribers.

Next, check caching operators and captured mutable state. Caches need proper partition keys; request state must be created per subscription; metadata must travel via Reactor Context rather than the current thread. Finally, test two requests from different tenants running concurrently and reverse subscription order to uncover hard-to-reproduce leaks.

Proper Context management allows the same pipeline to serve many requests while preserving each subscription's identity and data. When combining Context with clear sharing boundaries, partitioned caches, and isolation tests, Reactor applications can leverage shared streams without mixing context between requests.

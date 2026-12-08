# Integrating legacy systems using ThreadLocal within a controlled scope

Many Java libraries written for synchronous execution store per-thread information using `ThreadLocal`. Common examples include tenant IDs, correlation IDs, current user information, or MDC used to attach data to logs. In a reactive application, a pipeline can switch across multiple threads when using schedulers or waiting for I/O. `ThreadLocal` is bound to the current thread, so a value set on the request-receiving thread does not automatically follow signals when the pipeline resumes on another thread.

Reactor provides `Context` to carry data per subscription, independent of the executing thread. When calling a legacy library that still reads `ThreadLocal`, a controlled bridge between Reactor Context and ThreadLocal can be built using Micrometer Context Propagation. A safe integration pattern keeps Reactor Context as the data-transport mechanism within the pipeline, restores ThreadLocal only at the boundary calling the legacy library, and guarantees the thread's value is cleaned up after the callback.

## 1. Why does ThreadLocal not automatically follow a reactive pipeline?

`ThreadLocal<T>` stores a separate value for each thread. When thread A calls `set`, thread B does not see that value. In the reactive model, a request may start on event-loop thread A, continue after I/O on thread B, and execute the next callback on thread C. Therefore, you cannot assume a ThreadLocal set at the start of a request remains present in every operator.

```java
static final ThreadLocal<String> TENANT_ID = new ThreadLocal<>();

Mono<Customer> loadCustomer(String customerId) {
    return Mono.fromCallable(() -> {
        // May run on a worker thread different from the request-receiving thread.
        String tenantId = TENANT_ID.get();
        return legacyCustomerDao.find(tenantId, customerId);
    }).subscribeOn(Schedulers.boundedElastic());
}
```

If `TENANT_ID` was set on the request-receiving thread, the `boundedElastic` worker thread usually does not have that value. The result can be `null`, querying the wrong tenant, or a subtle security bug. Switching `subscribeOn` or `publishOn` does not automatically copy ThreadLocal.

Reactor Context has a different lifecycle:

- `ThreadLocal` belongs to a thread and is read via the current thread.
- `Context` belongs to a subscription and propagates along the signal chain regardless of which thread executes the callbacks.
- `Context` is an immutable structure; to add or modify a value, an operator creates a new Context.

For new reactive code, prefer reading data from Reactor Context using `deferContextual`. ThreadLocal should only be maintained at the integration boundary with libraries that do not yet support explicit context passing.

## 2. Registering ThreadLocalAccessor

Micrometer Context Propagation needs to know how to read, set, and remove each ThreadLocal. Register an accessor for each legacy value the application wants to propagate:

```java
private static final ThreadLocal<String> LEGACY_TENANT = new ThreadLocal<>();

static void registerLegacyAccessors() {
    ContextRegistry.getInstance().registerThreadLocalAccessor(
        "legacyTenant",
        LEGACY_TENANT::get,
        LEGACY_TENANT::set,
        LEGACY_TENANT::remove
    );
}
```

The accessor declares a key (`legacyTenant`) to link the value in Reactor Context with the corresponding ThreadLocal. The getter, setter, and resetter functions respectively read, set, and delete the value on the current thread. Using `remove()` as the resetter ensures worker threads do not retain data from a previous request after the callback completes.

Register accessors once during application initialization, before pipelines requiring them are subscribed to. Do not re-register the same accessor on every request or every service call. If integrating MDC or a library that already provides an accessor, use the provided accessor and avoid registering two accessors managing the same ThreadLocal.

Key names must be consistent between the accessor and values placed in Reactor Context. Do not store unrelated data under the same key, and do not share one ThreadLocal for tenant, security principal, and correlation ID since they have different lifecycles and security policies.

## 3. Putting data into Reactor Context at the request boundary

At the start of the pipeline, place request data into Reactor Context using `contextWrite`:

```java
Mono<Customer> customer = customerService.load(customerId)
    .contextWrite(context -> context.put("legacyTenant", tenantId));
```

Context is attached to the subscription and can be read by upstream operators via `deferContextual`. This does not depend on which thread executes the pipeline afterward.

A new reactive service can read Context directly without ThreadLocal:

```java
Mono<Customer> load(String customerId) {
    return Mono.deferContextual(context -> {
        String tenantId = context.get("legacyTenant");
        return customerRepository.findByTenantAndId(tenantId, customerId);
    });
}
```

`contextWrite` affects the Context seen by upstream operators. Placing it at the request boundary allows services called inside the pipeline to read the same key. If an operator creates an independent subscription via an inner `subscribe()`, the new subscription does not automatically belong to the same Context chain; compose publishers with `flatMap`, `then`, or an appropriate operator.

## 4. Restoring ThreadLocal for legacy libraries

When a legacy library only offers an API such as `legacyDao.findForCurrentTenant(id)` and reads ThreadLocal itself, the value must be restored from Reactor Context around the exact callback invoking the library. Micrometer Context Propagation together with Reactor supports two main modes: default mode and automatic mode.

### Default mode

In default mode, Reactor restores ThreadLocal from Context at certain supported operator boundaries, notably `handle` and `tap` callbacks. You can place the legacy call inside `handle`:

```java
Mono<Customer> customer = Mono.deferContextual(context ->
    Mono.just(customerId)
        .<Customer>handle((id, sink) -> {
            // The accessor restores LEGACY_TENANT from Context
            // within the scope of the handle callback.
            Customer value = legacyCustomerDao.findForCurrentTenant(id);
            sink.next(value);
        })
).contextWrite(context -> context.put("legacyTenant", tenantId));
```

In this example, the accessor with key `legacyTenant` is already registered. The `handle` callback receives the restored ThreadLocal during execution, so the legacy library can read the current tenant. After the callback, the ThreadLocal value is restored to its previous state or removed according to the accessor.

Default mode does not mean every callback automatically sees ThreadLocal. If the legacy call resides inside `fromCallable`, `map`, or another callback outside supported boundaries, do not assume ThreadLocal will be restored. Use a supported operator or switch to automatic mode when a broader restoration scope is needed.

### Automatic mode

If the application needs ThreadLocal restored across all Reactor-managed operator callbacks, automatic context propagation can be enabled at startup:

```java
@PostConstruct
void configureContextPropagation() {
    registerLegacyAccessors();
    Hooks.enableAutomaticContextPropagation();
}
```

In this mode, Reactor restores registered ThreadLocals from Context around operator callbacks, including calls shifted to another scheduler. Hook configuration is global to Reactor within the process; enable it once during bootstrap before creating subscriptions to which it should apply. The hook applies to subscriptions created after enabling it.

When using automatic mode, the pipeline can wrap blocking calls as follows:

```java
Mono<Customer> customer = Mono.fromCallable(
        () -> legacyCustomerDao.findForCurrentTenant(customerId)
    )
    .subscribeOn(Schedulers.boundedElastic())
    .contextWrite(context -> context.put("legacyTenant", tenantId));
```

When the callable runs on a worker thread, Reactor restores `LEGACY_TENANT` from Context so the legacy library can read it. After the callback, the ThreadLocal value is reset so the worker thread can safely serve another request.

Automatic mode is convenient but incurs the cost of restoring ThreadLocals at more callback boundaries. Enable it when the application genuinely needs broad compatibility with legacy libraries; if there are only a few integration points, default mode or an explicit bridge right at the boundary may be easier to control.

## 5. contextCapture is used when existing values reside in ThreadLocal

Sometimes an application receives requests from a synchronous framework that has already set tenant or correlation ID in ThreadLocal. If subscription happens right within the scope where ThreadLocal still holds the value, `contextCapture()` can capture registered ThreadLocals and place them into Reactor Context:

```java
Mono<Response> response = Mono.fromCallable(
        () -> legacyApi.callCurrentContext()
    )
    .subscribeOn(Schedulers.boundedElastic())
    .contextCapture();
```

`contextCapture()` snapshots ThreadLocal state at subscription time, not at publisher assembly time. Hence, it is only useful if ThreadLocal is still set on the thread performing the subscribe. If the publisher is returned and the framework subscribes on another thread after the original ThreadLocal has been cleared, the needed value will not be captured.

In an end-to-end reactive application, a clearer approach is usually reading request data at the ingress boundary and placing it into Context with `contextWrite`. Use `contextCapture()` as an adapter for a specific synchronous boundary rather than relying on it to propagate state across a request when subscription timing is not controlled.

When automatic mode is enabled, Reactor automatically captures registered ThreadLocals into Context upon subscription; in that case there is no need to add `contextCapture()` just to repeat the same capture step. Avoid stacking multiple capture/restore mechanisms without a clear reason.

## 6. ThreadLocal scope must be short and include cleanup

A ThreadLocal set on a worker thread can remain there when the thread returns to the pool. If the value is not deleted or restored after the callback, the next request may read the wrong tenant, user, or correlation ID from the previous request. This is a cross-request data leak risk, not merely a logging glitch.

An accessor must supply a proper resetter:

```java
ContextRegistry.getInstance().registerThreadLocalAccessor(
    "legacyTenant",
    LEGACY_TENANT::get,
    LEGACY_TENANT::set,
    LEGACY_TENANT::remove
);
```

Context Propagation manages setting the value before the callback and restoring state afterward. If setting ThreadLocal manually, always use `try/finally` to restore the previous value:

```java
String previous = LEGACY_TENANT.get();
try {
    LEGACY_TENANT.set(tenantId);
    return legacyCustomerDao.findForCurrentTenant(customerId);
} finally {
    if (previous == null) {
        LEGACY_TENANT.remove();
    } else {
        LEGACY_TENANT.set(previous);
    }
}
```

Manual code is suitable when a synchronous adapter controls the entire callback itself. Do not set ThreadLocal at the start of a pipeline expecting it to survive across `publishOn` or `subscribeOn`. Nor should you arbitrarily clear a caller thread's ThreadLocal if that value belongs to the framework or an outer scope; restore the prior state cleanly before returning control.

## 7. Keep the legacy boundary as narrow as possible

A good adapter isolates the legacy API inside a small method, takes explicit business arguments, and returns a publisher to the caller:

```java
final class LegacyCustomerAdapter {
    Mono<Customer> find(String tenantId, String customerId) {
        return Mono.fromCallable(() -> {
                String previous = LEGACY_TENANT.get();
                try {
                    LEGACY_TENANT.set(tenantId);
                    return legacyCustomerDao.findForCurrentTenant(customerId);
                } finally {
                    if (previous == null) {
                        LEGACY_TENANT.remove();
                    } else {
                        LEGACY_TENANT.set(previous);
                    }
                }
            })
            .subscribeOn(Schedulers.boundedElastic());
    }
}
```

This adapter uses a manual scope because the callback itself owns setting and restoring the ThreadLocal completely. It does not require the rest of the application to know ThreadLocal names or depend on how the legacy library retrieves context. If many ThreadLocals must be propagated, accessors and Context Propagation help avoid repeating manual boilerplate for each field.

Do not let `ThreadLocal` leak into domain models or new reactive repositories. New classes should accept tenant ID or principal via parameters, or read from Reactor Context at the appropriate boundary. Only the legacy adapter needs to know how to transfer values into ThreadLocal.

## 8. The case of MDC and security information

Some logging frameworks store MDC data via ThreadLocal. When logging in callbacks running on another thread, MDC may be empty or contain leftover data from prior work. You can use an MDC-compatible accessor to transfer selected keys between Reactor Context and MDC. Forward only required fields such as trace ID or request ID; avoid copying the entire MDC if it holds sensitive data or values unrelated to the current request.

For authentication information and principals, prefer the reactive context mechanism of your security framework. For example, in a reactive Spring Security application, use `ReactiveSecurityContextHolder` and reactive security APIs instead of creating a custom principal ThreadLocal. A ThreadLocal bridge should only serve a specific legacy library that lacks an API accepting an explicit principal.

Do not treat ThreadLocal restoration as an authorization mechanism. Propagated values must be authenticated and authorized at the security layer. Context propagation only transports data; it does not verify that the data is valid, unexpired, or belongs to the current request.

## 9. Errors and cancellation at the legacy boundary

When a legacy call throws an exception, `Mono.fromCallable` converts the exception into an `onError` signal. Context is restored only for the scope of the callback; after the callback finishes, ThreadLocal is reset whether the call succeeds or fails. If an exception needs to be translated into a business domain error, use `onErrorMap` outside the adapter:

```java
Mono<Customer> customer = legacyAdapter.find(tenantId, customerId)
    .onErrorMap(LegacyStoreException.class,
        error -> new CustomerLookupException(customerId, error));
```

If the subscriber cancels while a blocking call is running, cancellation does not guarantee the legacy library stops immediately. The worker thread may remain occupied until the call returns, unless the API supports interrupts or dedicated timeouts. Configure timeouts on the underlying client/database driver itself and use bounded elastic solely to isolate wait time.

Do not call `subscribe()` inside the adapter to run work on its own. Return the `Mono` to the caller so errors and cancellation belong to the same subscription. If the adapter subscribes itself, the caller cannot compose subsequent steps or manage work lifecycles per request.

## 10. Testing context propagation and restoration

Tests should verify three things: the value is placed into Context properly, the legacy library sees that value inside the callback, and ThreadLocal is cleaned up after the callback. For automatic mode, you can write a small integration test using a cross-thread scheduler:

```java
private static final ThreadLocal<String> TENANT = new ThreadLocal<>();

@Test
void restoresThreadLocalForLegacyCallback() {
    ContextRegistry.getInstance().registerThreadLocalAccessor(
        "tenant", TENANT::get, TENANT::set, TENANT::remove
    );
    Hooks.enableAutomaticContextPropagation();

    Mono<String> result = Mono.fromCallable(TENANT::get)
        .subscribeOn(Schedulers.boundedElastic())
        .contextWrite(context -> context.put("tenant", "tenant-42"));

    StepVerifier.create(result)
        .expectNext("tenant-42")
        .verifyComplete();
}
```

The example above illustrates Context being restored as ThreadLocal for a callable running on bounded elastic. In a real test suite, register accessors and enable global hooks once in an appropriate fixture; avoid having multiple tests race to mutate global hooks or register duplicate accessors. You can use an isolated scheduler/test fixture and clean up configuration after tests using the corresponding Reactor APIs.

To verify cleanup, have a callback record ThreadLocal after the scope finishes or run a subsequent callback on the same worker thread and verify it does not see the stale tenant. Do not check only the publisher's output; verify that values do not leak across subsequent executions.

Cases that should be covered in tests:

1. Context contains the value: the legacy callback reads the right value on another thread.
2. Context lacks the key: ThreadLocal is reset and does not pick up a value from a previous request.
3. Both succeeding and throwing callbacks: both clean up ThreadLocal.
4. Cancelled subscription: verify source behavior and blocking API limitations.
5. Two subscriptions with different tenants: each callback sees only its corresponding subscription's tenant.

## 11. Common integration pitfalls

- Reading ThreadLocal in a callback after `publishOn` or `subscribeOn` without a propagation mechanism.
- Setting ThreadLocal on the request-receiving thread and assuming it is copied to worker threads.
- Using `contextCapture()` when actual subscription happens after ThreadLocal has already been cleared.
- Assuming default mode restores ThreadLocal in every operator callback.
- Enabling automatic mode after subscriptions have started and expecting them to retroactively apply the new hook.
- Registering an accessor with a different key than the one used in Reactor Context.
- Failing to provide a resetter or restore prior values, leaking tenant/MDC between tasks on a thread pool.
- Using ThreadLocal to carry the security principal across the entire reactive application instead of the framework's reactive APIs.

When troubleshooting, identify the thread executing the callback, where Context was set, when subscription occurred, which accessor is in use, and which propagation mode is enabled. Then inspect the resetter and subscription lifecycle. That information is usually enough to distinguish missing capture, mis-scoped restoration, and ThreadLocal leakage.

## 12. Design rules when legacy compatibility is required

Keep Reactor Context as the pipeline's transport medium. Place tenant, trace ID, or request metadata into Context at ingress using `contextWrite`; register accessors for ThreadLocals required by legacy libraries; choose default mode with controlled `handle`/`tap` points or automatic mode when broader restoration is required. If values exist only in a synchronous framework's ThreadLocal prior to subscription, use `contextCapture()` at a boundary where subscription timing is guaranteed.

Place legacy calls in narrow adapters, isolate blocking I/O with `fromCallable` and `boundedElastic` when needed, guarantee ThreadLocal is reset after callbacks, and return publishers so callers manage errors and cancellation. Do not let ThreadLocal become the main communication state of a reactive application. This bridge is a clearly scoped compatibility layer allowing legacy systems to keep working while new components use Reactor Context and asynchronous APIs consistently.

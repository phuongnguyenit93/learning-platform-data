# Restoring and Clearing Context to Prevent Data Mixing Between Requests

Java applications commonly use `ThreadLocal` to hold current context such as observation, trace/span, tenant, or correlation ID. This is convenient when a call traverses multiple synchronous layers on the same thread. However, servers and executors frequently reuse threads across multiple requests. If the previous request's context is not restored or cleared at the right time, the next request can see another user's trace, tenant, or data.

Micrometer Observation manages the current context via `Observation.Scope`. When a scope closes, the previous observation is restored. For other `ThreadLocal`s, use `try/finally` or a scoped context propagation mechanism to restore prior state and clear values that are no longer valid. In asynchronous tasks, context must be propagated intentionally to the target thread and the scope closed on that thread.

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, proper context management prevents traces from being linked across unrelated requests, prevents logs from carrying wrong correlation IDs, and prevents observation tags from leaking data across tenants. The core rule is that every time context is attached to a thread, there must be a corresponding point that returns state to normal.

## 1. Why Does Thread Reuse Easily Cause Context Leaks?

Servlet containers, web servers, and thread pools usually use a finite number of threads. After finishing a request, a thread is not destroyed; it returns to the pool to handle the next request.

If code puts data into a `ThreadLocal` without clearing or restoring it on every execution path, the value can remain on the thread:

```java
private static final ThreadLocal<String> TENANT = new ThreadLocal<>();

void handleRequest(String tenantId) {
    TENANT.set(tenantId);
    processRequest();
    // If processRequest throws an exception, the cleanup line may never run.
    TENANT.remove();
}
```

In this example, `remove()` runs only when `processRequest()` completes normally. If an exception escapes, the thread can retain the old `tenantId`. A subsequent request running on the same thread then reads the wrong tenant.

Even when placing `remove()` in `finally`, unconditional removal can still break nested context. If a nested helper temporarily changes the tenant context while the outer caller still needs the old value, when the helper finishes it must restore the caller's value rather than clearing everything.

## 2. Distinguishing Restore and Clear

These two operations have different goals:

| Operation | When to use | Result |
| --- | --- | --- |
| Restore | A context may already exist before entering the current scope | Returns the thread to its exact previous value |
| Clear/remove | No prior context existed or the current value is no longer valid | Removes the value so the thread does not carry it to the next task |

A safe helper typically saves the previous value, sets the new value, and restores in `finally`:

```java
private static final ThreadLocal<String> TENANT = new ThreadLocal<>();

void withTenant(String tenantId, Runnable work) {
    String previous = TENANT.get();
    try {
        TENANT.set(tenantId);
        work.run();
    } finally {
        if (previous == null) {
            TENANT.remove();
        } else {
            TENANT.set(previous);
        }
    }
}
```

If the thread had no tenant before, the helper removes the value after running. If it was already inside another tenant scope, the helper restores the previous tenant. This supports nested scopes and still cleans up when code throws an exception.

Do not simply call `ThreadLocal.set(null)` as a way to clean up. `remove()` deletes the thread-local entry from the thread's internal map; `set(null)` can still leave an entry with a null value and make code harder to distinguish between unset and explicitly set to null.

## 3. Observation.Scope Automatically Restores the Previous Observation

Micrometer provides `Observation.Scope` to set an observation as current within an execution block. When the scope closes, the previous current observation is restored. This mechanism is essential when observations are nested.

```java
Observation parent = Observation.start("orders.process", observationRegistry);
try (Observation.Scope parentScope = parent.openScope()) {
    validateOrder();

    Observation child = Observation.start("inventory.reserve", observationRegistry);
    try (Observation.Scope childScope = child.openScope()) {
        reserveInventory();
    } catch (RuntimeException ex) {
        child.error(ex);
        throw ex;
    } finally {
        child.stop();
    }

    // After childScope closes, the parent observation is restored as current.
    saveOrder();
} catch (RuntimeException ex) {
    parent.error(ex);
    throw ex;
} finally {
    parent.stop();
}
```

When `childScope.close()` runs, Micrometer returns the current observation to `parent`. When `parentScope.close()` runs, the current observation from before entering the parent scope is restored. Thus, inner code does not need to manually save and reassign the observation ThreadLocal.

`Scope.close()` does not stop the observation. `child.stop()` and `parent.stop()` still must be called exactly once. The pattern above closes the scope before stopping, while reporting exceptions to the corresponding observation.

In normal code, `Observation.observe(...)` manages start, scope, error, and stop automatically. Use the manual lifecycle only when explicit control over start/end points or multiple nested scopes is needed.

## 4. Always Close Scopes with try-with-resources

Do not leave a scope open by calling `openScope()` and hoping a `close()` line at the end of the method will run. Exceptions, early returns, or cancellation can skip the context cleanup line.

Recommended pattern:

```java
observation.start();
try {
    try (Observation.Scope scope = observation.openScope()) {
        performWork();
    }
} catch (RuntimeException ex) {
    observation.error(ex);
    throw ex;
} finally {
    observation.stop();
}
```

Try-with-resources ensures `close()` is invoked on normal completion, returns, or thrown exceptions. The scope closes before the outer `catch` and `finally` blocks run. As a result, the parent observation's context is restored before handling errors or stopping the child observation.

If a method simply performs synchronous work inside an observation, a shorter form is:

```java
Observation.createNotStarted("orders.process", observationRegistry)
        .observe(() -> performWork());
```

Do not open a scope manually outside and also call `observe()` on the same observation; choose one lifecycle management style to avoid closing or stopping twice.

## 5. Restoring Custom ThreadLocals in a Filter or Interceptor

Some applications have custom context such as tenant, locale, or correlation ID. If you must keep these values in a `ThreadLocal`, encapsulate setting and restoring in a helper or an auto-closeable scope.

Example with a servlet filter:

```java
public final class TenantContextFilter extends OncePerRequestFilter {
    private final TenantResolver tenantResolver;

    public TenantContextFilter(TenantResolver tenantResolver) {
        this.tenantResolver = tenantResolver;
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain) throws ServletException, IOException {

        String previous = TenantContext.get();
        try {
            TenantContext.set(tenantResolver.resolve(request));
            filterChain.doFilter(request, response);
        } finally {
            if (previous == null) {
                TenantContext.clear();
            } else {
                TenantContext.set(previous);
            }
        }
    }
}
```

`TenantContext` here is a holder backed by `ThreadLocal`. The filter saves the previous state and restores it in `finally`, thereby handling exceptions and nested scopes. If the filter is the outermost boundary of a request and the contract guarantees no parent context exists, calling `clear()` in `finally` may suffice; the general save/restore approach is safer when the filter can be invoked nested inside another execution context.

Do not read a tenant from a stale `ThreadLocal` before authenticating the request. Context must be constructed from authenticated information and exist only for the corresponding processing scope.

## 6. ThreadLocalAccessor Declares How to Read, Set, and Reset Context

The Micrometer Context Propagation library provides `ThreadLocalAccessor` to describe a ThreadLocal that can be captured and propagated across execution boundaries. An accessor must provide:

- A unique key to identify the context type.
- `getValue()` to read the current value on the thread.
- `setValue(value)` to apply the captured value on the target thread.
- No-arg `setValue()` to reset/remove the value when the snapshot has no corresponding value.

Example registering an accessor for correlation ID:

```groovy
dependencies {
    implementation 'io.micrometer:context-propagation'
}
```

With Spring Boot, let the BOM manage compatible versions. If this dependency is already brought in by another starter, there is no need to declare it again.

```java
import io.micrometer.context.ContextRegistry;
import io.micrometer.context.ThreadLocalAccessor;

public final class CorrelationContext {
    private static final ThreadLocal<String> CORRELATION_ID = new ThreadLocal<>();

    private CorrelationContext() {
    }

    public static String get() {
        return CORRELATION_ID.get();
    }

    public static void set(String value) {
        CORRELATION_ID.set(value);
    }

    public static void clear() {
        CORRELATION_ID.remove();
    }

    public static void registerAccessor() {
        ContextRegistry.getInstance().registerThreadLocalAccessor(
                new ThreadLocalAccessor<String>() {
                    @Override
                    public Object key() {
                        return "correlationId";
                    }

                    @Override
                    public String getValue() {
                        return CORRELATION_ID.get();
                    }

                    @Override
                    public void setValue(String value) {
                        CORRELATION_ID.set(value);
                    }

                    @Override
                    public void setValue() {
                        CORRELATION_ID.remove();
                    }
                });
    }
}
```

Register the accessor once during application initialization, not on every request. Keys must be unique within `ContextRegistry`; if multiple libraries register the same key, context propagation can overwrite the wrong accessor.

An accessor only declares how to transfer a value. It does not automatically propagate the ThreadLocal across every executor. You need `ContextSnapshot` or a matching integration to capture on the source thread, set on the target thread, and reset when the scope closes.

## 7. Using ContextSnapshot to Propagate and Then Restore Context

`ContextSnapshot` captures values from registered accessors and can temporarily apply them on another thread. When the snapshot's scope closes, the previous values on the target thread are restored.

```java
import io.micrometer.context.ContextRegistry;
import io.micrometer.context.ContextSnapshot;
import io.micrometer.context.ContextSnapshotFactory;

ContextSnapshotFactory snapshotFactory = ContextSnapshotFactory.builder()
        .contextRegistry(ContextRegistry.getInstance())
        .clearMissing(true)
        .build();

// On the request-receiving thread; accessors already hold current values.
ContextSnapshot snapshot = snapshotFactory.captureAll();

executor.execute(() -> {
    try (ContextSnapshot.Scope scope = snapshot.setThreadLocals()) {
        processAsyncWork();
    }
    // When the scope closes, ThreadLocals on the worker return to their previous state.
});
```

`captureAll()` captures only contexts registered via accessors. It does not automatically copy arbitrary ThreadLocals in the JVM. `clearMissing(true)` instructs the snapshot scope to reset accessors absent from the snapshot, preventing stale worker values from persisting during execution of the new task.

When `snapshot.setThreadLocals()` is called, Micrometer saves the target thread's current state, applies the snapshot's values, and returns a scope. Closing the scope restores the saved state. Thus, if the worker happened to hold context from an outer nested task, it is restored instead of being unconditionally wiped.

Do not capture a snapshot on the worker thread after the task has started; doing so risks capturing stale worker context. Capture on the source thread before submitting the task and pass the immutable snapshot into the task.

## 8. Using ContextPropagatingTaskDecorator with Spring Executors

Spring Framework provides `ContextPropagatingTaskDecorator` to integrate context propagation for tasks executed by an executor. When using `ThreadPoolTaskExecutor`, attach the decorator to the specific executor:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskDecorator;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration(proxyBeanMethods = false)
public class AsyncExecutorConfiguration {
    @Bean
    TaskDecorator contextPropagatingTaskDecorator() {
        return new ContextPropagatingTaskDecorator();
    }

    @Bean
    ThreadPoolTaskExecutor applicationTaskExecutor(TaskDecorator decorator) {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(32);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("application-");
        executor.setTaskDecorator(decorator);
        executor.initialize();
        return executor;
    }
}
```

The decorator captures context when the task is wrapped and restores context while the task runs. When the task finishes, the scope closes to clear or restore ThreadLocals on the worker. Context propagation applies only to executors configured with the decorator; another manually created executor does not automatically inherit this setting.

Context Propagation transfers only values with registered accessors. For Observation/Tracing, use compatible Spring Boot and Micrometer versions so the corresponding accessors are configured. For custom ThreadLocals, register a `ThreadLocalAccessor` as shown earlier.

## 9. Reactor Context Differs from ThreadLocal

Reactor uses a subscription-bound `Context` to pass data through operators. This data does not depend on a fixed thread because a pipeline can execute across multiple schedulers. Therefore, never assume a `ThreadLocal` set at the beginning of a pipeline will remain present in every operator.

With Spring Boot supporting Reactor context propagation, you can enable automatic mode:

```yaml
spring:
  reactor:
    context-propagation: auto
```

This mode bridges Reactor Context with ThreadLocal accessors during appropriate execution segments. When using `contextWrite`, write data into Reactor Context; when ThreadLocal access is needed in a callback, the propagation mechanism restores the value for the callback's duration and clears it upon exit.

In standalone Reactor, Context Propagation provides integration via `Hooks.enableAutomaticContextPropagation()` on supported versions. Enable the hook once at application startup and understand the overhead of restoring ThreadLocals at each operator. Do not mix manual ThreadLocal setting with automatic propagation without clear ownership rules.

## 10. Why clearMissing Is Needed When Switching Snapshots

Suppose a worker thread processed request A and held `tenant=A`. After task A ends, task B is submitted, but B's snapshot contains no tenant. If propagation only writes values present in the snapshot without resetting absent values, the worker could retain `tenant=A` while running B.

With `clearMissing(true)`, accessors without values in the snapshot are reset when the snapshot is applied. When the scope closes, the previous value from before applying the snapshot is restored. On a worker thread with empty baseline context, the prior value is typically absent; therefore, after the task, the worker returns to a clean state.

| Worker state before task | New task snapshot | While task runs | When scope closes |
| --- | --- | --- | --- |
| `tenant=A` | `tenant=B` | `tenant=B` | Restores `tenant=A` |
| `tenant=A` | No tenant, `clearMissing=true` | Tenant is reset/absent | Restores pre-scope state (`tenant=A`) |
| No tenant | `tenant=B` | `tenant=B` | Clears tenant from worker |
| No tenant | No tenant | No tenant | Still no tenant |

In a thread pool, it is vital that a new task never sees stale worker context. `clearMissing` guarantees this within the snapshot scope. However, the scope still restores the baseline state from before the snapshot was applied. If the worker was left with `tenant=A` because a previous task cleaned up improperly, when task B's scope closes, value A gets restored as shown in the table above. Therefore, `clearMissing` is a protective layer while applying a snapshot; it does not replace fixing the earlier task so that it always closes its scope and cleans up context properly. Never let code outside managed scopes read leaked baseline ThreadLocals.

## 11. Preventing Context Leaks During Exceptions and Cancellation

Every exit path from a scope must run cleanup:

- Normal completion.
- Throwing checked or unchecked exceptions.
- Early return.
- Task cancellation or interruption if code reacts to interruption.
- Async callback completing exceptionally.

For `Observation`, use `observe()` or try-with-resources for scopes and `finally` for `stop()`. For custom ThreadLocals, save the old state and restore it in `finally`. For `ContextSnapshot`, place `setThreadLocals()` inside try-with-resources.

Do not rely on `ThreadPoolExecutor.afterExecute()` to wipe all ThreadLocals globally. An executor may be shared by multiple libraries; wiping indiscriminately can break context that another layer is still using. Let each accessor/scope remain responsible for the values it owns.

If a task is cancelled before starting, the wrapper must ensure the snapshot is not left half-applied. If a task has started and is interrupted, `finally` inside the task must still close the scope. Avoid catching `Throwable` solely to swallow errors; cleanup must run, while exceptions/errors still propagate according to the executor's contract.

## 12. Testing Context Restoration and Cleanup

Tests must prove not only the value inside the current task, but also the state after the scope closes. Example testing nested ThreadLocal scopes:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

class TenantContextTest {
    @Test
    void nestedScopeRestoresPreviousTenant() {
        TenantContext.set("tenant-parent");
        try {
            withTenant("tenant-child", () ->
                    assertThat(TenantContext.get()).isEqualTo("tenant-child"));

            assertThat(TenantContext.get()).isEqualTo("tenant-parent");
        } finally {
            TenantContext.clear();
        }

        assertThat(TenantContext.get()).isNull();
    }
}
```

The test proves the child scope restores the parent and cleans up its initial state so it does not affect other tests.

Testing nested Observation scopes:

```java
@Test
void closingChildScopeRestoresParentObservation() {
    ObservationRegistry registry = ObservationRegistry.create();
    Observation parent = Observation.start("parent", registry);
    Observation child = Observation.createNotStarted("child", registry);

    try (Observation.Scope parentScope = parent.openScope()) {
        assertThat(Observation.currentObservation()).isSameAs(parent);

        child.start();
        try (Observation.Scope childScope = child.openScope()) {
            assertThat(Observation.currentObservation()).isSameAs(child);
        }

        assertThat(Observation.currentObservation()).isSameAs(parent);
    } finally {
        child.stop();
        parent.stop();
    }

    assertThat(Observation.currentObservation()).isNull();
}
```

Testing propagation with an executor should use a single-worker thread pool so the same thread is easily reused:

1. Submit task A with `tenant=A`; assert the task sees A.
2. Complete task A and close the snapshot scope.
3. Submit task B without a tenant; assert task B does not see A.
4. Submit task C with `tenant=C`; assert the task sees C.
5. After each task, verify the worker has returned to its previous context.

To keep tests independent of random scheduling, use a single-thread executor, `Future.get()` to wait for each task, and an accessor capable of observing the value. Add a case where a task throws an exception to verify cleanup still runs.

## 13. Common Pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling `ThreadLocal.set()` without `finally` | Next request may read stale values | Restore or remove in `finally` |
| Always calling `remove()` in nested scopes | Loses the caller's context | Save and restore the previous value |
| Using `set(null)` for cleanup | ThreadLocal entry may remain and obscure state | Use `remove()` when no prior value existed |
| Forgetting to close `Observation.Scope` | Current observation/trace context leaks to subsequent code | Use try-with-resources |
| Thinking `Scope.close()` stops the observation | Timer/span is never completed | Call `stop()` separately or use `observe()` |
| Propagating context to worker without resetting missing keys | Worker may see the previous task's stale value | Use accessor reset and `clearMissing(true)` |
| Capturing snapshot on the worker instead of the source thread | May capture a previous task's context | Capture before submitting the task |
| Assuming all ThreadLocals propagate automatically | Custom context gets lost or is never cleared | Register `ThreadLocalAccessor` and use propagation integration |
| Attaching decorator to one executor while submitting to another | Context is not propagated | Configure the decorator on the actual executing executor |
| Using ThreadLocal directly in a Reactor pipeline | Context disappears across scheduler or operator switches | Use Reactor Context and context propagation |
| Wiping all ThreadLocals in `afterExecute` | Can break other libraries' context | Each scope/accessor cleans up only the context it owns |

## 14. Safe Context Management Workflow

When adding a context type to an application, follow this sequence:

1. Identify whether the context belongs to a request, observation, trace, tenant, or async task.
2. Prefer `Observation.Scope`, Reactor Context, or built-in context abstractions instead of creating a new ThreadLocal.
3. If a custom ThreadLocal is required, define an accessor with a unique key and explicit reset method.
4. On entering a scope, save the previous state; on exiting, restore that state or remove if none existed.
5. Use try-with-resources for `Observation.Scope` and `ContextSnapshot.Scope`.
6. When submitting tasks, capture snapshots on the source thread and apply them on the target thread.
7. Enable clearing missing values so tasks do not receive stale worker context.
8. Configure context propagation for the actual executors and Reactor pipelines in use.
9. Test nested scopes, exceptions, cancellation, and thread reuse.
10. Verify trace IDs, tenants, and correlation IDs do not appear on the next request if that request does not carry those values.

Safe context management requires both steps: placing the right data into the execution context and returning the thread to its previous state when the scope ends. `Observation.Scope` automatically restores the parent observation; `ThreadLocalAccessor` with `ContextSnapshot` propagates and resets custom values; `try/finally` ensures cleanup when exceptions occur. When these rules are applied consistently, thread pools can be reused without mixing trace, tenant, or correlation data across requests.

## References

- [Micrometer Context Propagation](https://docs.micrometer.io/context-propagation/reference/)
- [Micrometer Context Propagation: Usage](https://docs.micrometer.io/context-propagation/reference/usage.html)
- [Micrometer Observation: Scope and Context](https://docs.micrometer.io/micrometer/reference/observation/introduction.html)
- [Spring Framework: ContextPropagatingTaskDecorator](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/task/support/ContextPropagatingTaskDecorator.html)

# Scope Cache Invalidation and Bean Recreation Timing

## 1. What Problem Does RefreshScope Solve?

When a Config Client loads configuration from Spring Cloud Config Server, some values may change while the application is running. However, many Spring beans are initialized only once when the `ApplicationContext` creates singletons. If a bean reads properties in its constructor or during initialization, updating the `Environment` will not necessarily cause the existing instance to update itself.

Spring Cloud Context provides `@RefreshScope` to manage the lifecycle of beans that need to be recreated after configuration changes. The bean is placed into a proxied scope. The proxy remains stable inside dependent objects, while the target object is created and stored in the scope's cache.

When the scope is refreshed, Spring invalidates the cached target. The old target is destroyed via lifecycle callbacks; the new target is typically created only when the next call goes through the proxy. Thus, refresh scope involves two distinct moments:

1. **Invalidate**: remove the old target from the cache and execute destruction callbacks.
2. **Recreate**: create a new target when the proxy needs it on the next access.

RefreshScope does not automatically modify every object in the application. It only manages beans declared in this scope and calls routed through their corresponding proxies.

## 2. How Are the Proxy and Target Stored?

Suppose the application has a `paymentGateway` bean annotated with `@RefreshScope`.

- Other beans are injected with a proxy representing `paymentGateway`.
- When a method is invoked on the proxy, the proxy looks up the current target in `RefreshScope`.
- If the target already exists in the cache, the scope reuses that target.
- If no target exists yet, the scope creates a new instance, caches it, and forwards the call to the new instance.
- When the scope is refreshed, the target is evicted from the cache. The proxy remains alive and remains injected everywhere the bean is used.

```mermaid
flowchart TD
    A[Dependent service] --> P[paymentGateway proxy]
    P --> C{Target in scope cache?}
    C -->|Yes| T1[Current target]
    C -->|No| N[Create new target]
    N --> S[Store new target in cache]
    S --> T2[New target]
    R[RefreshScope refresh] --> I[Evict target from cache]
    I --> D[Run destruction callbacks]
    D --> P
```

The proxy is the object that stays around; the target is the object whose lifecycle is managed by the scope. Distinguishing these two objects explains why a service that injected the bean earlier can still use a new target after a refresh.

## 3. Lifecycle from First Access to Refresh

Typical lifecycle of a refresh-scoped bean:

1. Spring creates a proxy for the bean during `ApplicationContext` initialization.
2. On the first call through the proxy, `RefreshScope` finds no target in the cache and creates the target.
3. The target is initialized with the current properties; callbacks such as `@PostConstruct` are executed for this instance.
4. Subsequent calls through the proxy reuse the same target.
5. When the scope is refreshed, the target is removed from the cache and destruction callbacks such as `@PreDestroy` or `DisposableBean.destroy()` are invoked if supported by the bean.
6. The proxy continues to exist, but currently holds no target.
7. The next call through the proxy creates a new target with the current configuration; the new target is stored in the cache.

Important point: step 5 does not mean step 7 happens immediately. Recreation is typically lazy, meaning it only occurs when the bean is used again.

## 4. Declaring a Bean with `@RefreshScope`

You can annotate a component:

```java
@Component
@RefreshScope
public class PaymentGatewaySettings {
    @Value("${payment.timeout:5s}")
    private Duration timeout;

    @Value("${payment.endpoint:https://sandbox.example.internal}")
    private String endpoint;

    public Duration timeout() {
        return timeout;
    }

    public String endpoint() {
        return endpoint;
    }
}
```

Or annotate a bean declared via `@Bean`:

```java
@Configuration
public class PaymentClientConfiguration {
    @Bean
    @RefreshScope
    public PaymentGateway paymentGateway(PaymentGatewaySettings settings) {
        return new PaymentGateway(
                settings.endpoint(),
                settings.timeout());
    }
}
```

When `paymentGateway` is injected into a service, the service receives the scoped proxy. After the target is invalidated, the next call creates a new `PaymentGateway` with the current endpoint and timeout.

If `@RefreshScope` is placed on a `@Configuration` class, do not assume that all `@Bean` methods inside it automatically become refresh-scoped. Annotate each scoped bean explicitly or design a dedicated configuration class so the lifecycle boundary is clear.

## 5. Invalidating the Cache via the Refresh Endpoint

With Spring Boot Actuator and Spring Cloud Context, the refresh endpoint is typically exposed as follows:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,refresh
```

Once Config Server has the new configuration, call the endpoint on the **Config Client**:

```bash
curl -X POST http://payment-service:8080/actuator/refresh
```

The client refresh workflow typically consists of:

1. Re-fetching property sources from the declared configuration sources.
2. Updating the `Environment` with the new values.
3. Rebinding configuration beans managed by Spring Cloud according to the corresponding mechanism.
4. Refreshing `RefreshScope`, evicting currently cached targets.
5. Returning the refresh result to the caller.

The endpoint may return a list of changed keys. This indicates that the refresh process detected changes in the Environment; it does not prove every new target was successfully created, since target creation may occur only on a subsequent call.

If Config Server still returns old values, refreshing the client only reloads the old values. Check Git fetch/cache and the server endpoint before calling refresh.

## 6. Invalidating the Whole Scope or Just One Bean?

RefreshScope supports refreshing all managed targets or refreshing a specific bean.

| Approach | Effect | When Appropriate |
|---|---|---|
| `POST /actuator/refresh` | Refreshes the Environment and invalidates targets in the client's RefreshScope. | Configuration changes may affect multiple beans. |
| `RefreshScope.refreshAll()` | Clears all cached targets in the scope. | Internal management code needs to proactively invalidate the entire scope. |
| `RefreshScope.refresh("beanName")` | Invalidates the target with the corresponding bean name if it currently exists. | Only one bean needs recreation and the system has its own management mechanism. |

Example of calling the RefreshScope API from an internal management component:

```java
@Component
public class ScopedBeanRefresher {
    private final RefreshScope refreshScope;

    public ScopedBeanRefresher(RefreshScope refreshScope) {
        this.refreshScope = refreshScope;
    }

    public boolean refreshPaymentGateway() {
        return refreshScope.refresh("paymentGateway");
    }
}
```

The name passed to `refresh(...)` is the bean name in the Spring container, usually the `@Bean` method name unless another name is specified. Verify the exact name and use targeted refreshes only when you understand the related dependencies.

Do not confuse `RefreshScope.refreshAll()` with clearing business caches, HTTP caches, Redis, or third-party library caches. It only invalidates targets belonging to RefreshScope.

## 7. When Is the New Target Created?

This is the most important aspect of RefreshScope.

Suppose `paymentGateway` already has a target in the cache. After `POST /actuator/refresh`:

- The old target is evicted from the cache.
- Destruction callbacks for the old target are invoked.
- The proxy is retained.
- If there are no new calls yet, the new target does not need to be created yet.
- When a service next invokes a method through the proxy, the scope creates the target and caches that instance.

Example timeline:

```mermaid
sequenceDiagram
    participant App as Service
    participant Proxy as Refresh proxy
    participant Scope as RefreshScope
    participant Bean as Target bean

    App->>Proxy: call paymentGateway.charge()
    Proxy->>Scope: get target
    Scope->>Bean: create target A (cache miss)
    Bean-->>App: execute with target A
    Note over Scope,Bean: Target A is cached for subsequent calls
    App->>Scope: POST /actuator/refresh
    Scope->>Bean: destroy target A and clear cache
    Note over Proxy,Scope: Proxy still exists, no target yet
    App->>Proxy: call paymentGateway.charge()
    Proxy->>Scope: get target
    Scope->>Bean: create target B with updated Environment
    Bean-->>App: execute with target B
```

If the bean was never used before the refresh, the scope has no old target to destroy. The first access afterward creates a target with the latest configuration.

Because target creation is lazy, an error in the constructor or `@PostConstruct` may only surface on the next call after refresh. The refresh endpoint may have completed, yet a subsequent business request fails because the new target cannot be created. Monitor both refresh outcomes and subsequent target initialization.

## 8. Destruction Callbacks and Bean-Owned Resources

When a target is invalidated, the scope invokes the destruction callbacks Spring registered for that bean. You can use `@PreDestroy`, `DisposableBean`, or `@Bean`'s destroy method mechanism to release resources.

Example:

```java
@Component
@RefreshScope
public class PartnerConnection implements AutoCloseable {
    private final PartnerClient client;

    public PartnerConnection(PartnerSettings settings) {
        this.client = new PartnerClient(
                settings.baseUrl(),
                settings.timeout());
    }

    public PartnerResponse call(PartnerRequest request) {
        return client.send(request);
    }

    @Override
    public void close() {
        client.close();
    }
}
```

If Spring recognizes `close()` as the bean's destroy method, it is called when the target is destroyed. With `@Bean`, you can explicitly declare `destroyMethod` when needed.

When a bean owns connection pools, threads, schedulers, or socket-backed clients, ensure the callback closes resources properly. Otherwise, each refresh can leave old target resources behind while creating new ones, leading to thread, socket, or connection leaks.

Destruction callbacks should be safe when called in production lifecycles: close resources idempotently (once), handle timeouts, avoid blocking refresh indefinitely, and log enough detail to detect release failures.

## 9. Distinguishing RefreshScope from ConfigurationProperties Rebinding

These two mechanisms are often used together, yet they solve different problems:

| Mechanism | What Gets Updated | Object Lifecycle |
|---|---|---|
| `@ConfigurationProperties` rebind | Properties bound from the updated Environment. | The bean can receive updated field values; it does not automatically recreate all resources owned by the bean. |
| `@RefreshScope` | Target bean is invalidated from the scope cache. | Old target is destroyed; new target is lazily created on next access. |

For example, a `PaymentProperties` bean can be rebound to pick up a new timeout. However, a `PaymentGateway` that already built a connection pool from the old timeout may still keep the old pool. Placing the gateway in RefreshScope allows recreating the gateway after the scope is invalidated, provided dependent configuration is already updated and resource lifecycles are handled properly.

You do not need to put every `@ConfigurationProperties` bean into RefreshScope. Choose the mechanism based on whether you only need updated values or need to replace the entire target bean and the resources it owns.

## 10. Other Dependencies Can Retain Old Values

A proxy only helps calls routed through the proxy retrieve the active target. A dependent singleton bean can inadvertently store a copy of an old value.

Undesired example:

```java
@Component
public class PaymentService {
    private final Duration timeout;

    public PaymentService(PaymentGatewaySettings settings) {
        // Stores current value in a field; does not keep the proxy to re-read.
        this.timeout = settings.timeout();
    }
}
```

`PaymentService` only reads `settings.timeout()` when the constructor runs. If it keeps `Duration` in a field, that value will not automatically change when `PaymentGatewaySettings`'s target is recreated.

An alternative is keeping the proxy dependency and reading the value when needed:

```java
@Component
public class PaymentService {
    private final PaymentGatewaySettings settings;

    public PaymentService(PaymentGatewaySettings settings) {
        this.settings = settings;
    }

    public Duration currentTimeout() {
        return settings.timeout();
    }
}
```

When `settings.timeout()` goes through the proxy, the proxy can obtain the new target after refresh. If `PaymentService` caches the returned result itself or constructs its own resources from that value, those caches/resources still need their own update mechanism.

## 11. RefreshScope and Concurrency

A refresh can happen while the application is actively processing requests. Scope invalidation should not be treated as an atomic transaction spanning the entire application.

- A call that has already started on the old target can continue until that call finishes.
- New calls routed through the proxy after cache invalidation will obtain the new target.
- Different beans may be recreated at different times because each target is created only when needed.
- If multiple concurrent requests access the bean after invalidation, the scope manages target creation/caching; however, the bean's initialization logic must still be safe under concurrency.

Therefore, avoid configuration changes that require all beans in the system to switch state at an exact simultaneous instant. For changes affecting multiple linked resources, you may need a rollout process, request draining, grouped restarts, or a two-phase transition mechanism.

## 12. Cases RefreshScope Cannot Solve

RefreshScope is not a drop-in replacement for restarts. Consider the following cases:

- The bean is not annotated with `@RefreshScope`, so its target is not managed by the scope.
- A dependency holds a previously copied primitive/object value instead of calling through the proxy.
- The bean maintains an internal cache that the refresh callback does not clear.
- Resources outside the JVM—such as database schemas, network configuration, or partner services—require their own change workflow.
- Configuration is read too early, before refresh scope can participate.
- Creating the new target depends on a component that is currently unavailable.
- The bean has initialization side effects that are unsafe to run multiple times.

Properties affecting server sockets, HTTP ports, `ApplicationContext` structure, or auto-configuration generally require a restart. For datasources, connection pools, and SDK clients, check the library's reconfigure/recreate capabilities before choosing RefreshScope.

## 13. Testing Invalidation and Recreation Timing

A useful test should prove all three events: the old target is created, the old target is destroyed, and the new target is created only upon the next access.

Example bean recording an instance ID:

```java
@Component
@RefreshScope
public class ScopedProbe {
    private final String instanceId = UUID.randomUUID().toString();

    public String instanceId() {
        return instanceId;
    }
}
```

In an integration test:

1. Call `instanceId()` for the first time and save ID A.
2. Call again before refresh; verify ID A is still returned.
3. Trigger refresh scope or the refresh endpoint.
4. Do not call the bean immediately; verify the refresh invalidated the old target.
5. Call `instanceId()` next; verify you receive ID B, different from ID A.
6. Call once more; verify ID B is still returned.

You can add counters for the constructor and destruction callback to verify creation/destruction counts. Tests should also cover the case where a new target's constructor throws an exception, ensuring the failure is observed on the access after refresh.

## 14. Securing and Operating the Refresh Endpoint

The `/actuator/refresh` endpoint can alter the behavior of a running application. Do not expose this endpoint publicly merely for operational convenience.

- Only expose the refresh endpoint on clients that truly need to support it.
- Protect it with authentication and authorization; only authorized service accounts or operators may call it.
- Restrict access within an administrative network or through a gateway with appropriate policies.
- Track refresh timestamps, caller identity, instance, list of changed keys, and post-refresh target initialization failures.
- Do not log secrets or full sensitive configuration.
- With Bus, secure the broker and event-publishing endpoints; restrict destination scope.

Because refresh recreates targets lazily on access, observing HTTP 200 from the endpoint is not enough to conclude that the service is operating with the new configuration. You need a business health check or test of an actual call going through the refreshed bean.

## 15. Recommended Operational Workflow

1. Identify which beans genuinely need to be recreated when configuration changes.
2. Annotate the right beans or `@Bean` methods with `@RefreshScope`.
3. Identify which dependencies hold the proxy and which are copying values into private fields/caches.
4. Design destruction callbacks to safely release old resources.
5. Verify Config Server serves the new configuration and Config Client loaded the new Environment.
6. Trigger refresh scope via the endpoint or Bus.
7. Make a test call to the bean to trigger lazy recreation.
8. Verify the new target, configuration values, resources, and business behavior.
9. If creating the new target fails or the change does not support refresh, roll back configuration or perform a planned restart.
10. Record the outcome and update the list of refreshable properties in operational documentation.

## 16. Hands-on Exercise

### Step 1: Create a refresh-scoped bean

Create `PaymentGatewaySettings` with `@RefreshScope`, reading `payment.endpoint` and `payment.timeout`. Inject the bean into a service and call a method to create the first target.

**Expected outcome:** understand that a proxy is injected and the target is only created when used.

### Step 2: Observe the target cache

Add an instance ID and bean creation counter. Call the service multiple times to verify the proxy reuses the cached target.

**Expected outcome:** distinguish the stable proxy from the cached target.

### Step 3: Change configuration and invalidate

Update `payment.timeout` in Git, verify Config Server returns the new value, and call `POST /actuator/refresh` on the client.

**Expected outcome:** confirm the old target is invalidated and the destruction callback is invoked.

### Step 4: Trigger lazy recreation

After refresh, call the service for the first time and verify the new target is created with the new configuration. Call again to confirm the new target is cached.

**Expected outcome:** distinguish invalidation timing from recreation timing.

### Step 5: Check dependencies and resources

Create a singleton that stores the timeout value in its constructor and compare it with a singleton that calls through the proxy every time. Add a client with `close()` to confirm the destruction callback runs.

**Expected outcome:** identify stale retained values and manage old target resources.

### Step 6: Test initialization failure

Change the endpoint to an invalid value, refresh, then call the bean. Observe that the error appears during new target creation. Restore the configuration and verify the bean can be recreated successfully.

**Expected outcome:** understand that completion of the refresh endpoint does not mean the new target has already been created successfully.

## 17. Self-Check

1. Does RefreshScope keep the proxy or the target inside dependent beans?
2. What happens to cached targets when `refreshAll()` is called?
3. Why is the new target usually created only on the next access?
4. At which stage is the `@PreDestroy` callback invoked?
5. How does `RefreshScope.refresh(name)` differ from `refreshAll()`?
6. How does RefreshScope differ from `@ConfigurationProperties` rebinding?
7. Why can a singleton storing values read in its constructor continue using old values?
8. What can happen if the new target's constructor fails after the scope has invalidated the old target?
9. Why is refresh not an atomic operation across the entire application?
10. When should you restart instead of using RefreshScope?

Upon completing the exercise, learners can accurately explain how the RefreshScope cache works, distinguish when the old target is destroyed from when the new target is created, and design beans with lifecycles, dependencies, and resources that are safe during refresh.

## References

- [Spring Cloud Commons – Refresh Scope](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html#refresh-scope): proxy, cache invalidation, `refreshAll()`, and when targets are recreated.
- [Spring Cloud Commons – Refresh Endpoint](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html#refresh-scope): refreshing the Environment and refresh scope via Actuator.
- [Spring Boot – Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): exposing and securing management endpoints.

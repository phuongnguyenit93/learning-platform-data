# Placing `@RefreshScope` on `@Bean` vs. on a Configuration Class

When remote configuration changes, Spring Cloud can refresh an application's `Environment`. However, already-created singleton beans usually keep the state and values they received at initialization time. `@RefreshScope` partially solves this by placing the bean into a scope whose cached target can be evicted so the bean is recreated when needed.

Where you place the annotation determines which object actually belongs to the refresh scope. If you want a bean produced by a `@Bean` method to be recreated after a refresh, place `@RefreshScope` directly on that method. Placing the annotation on a `@Configuration` class applies the scope only to the configuration bean itself; it does not automatically make every bean declared in the class a refresh-scoped bean.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain how `@RefreshScope` works through a scoped proxy and target bean cache.
- Distinguish placing `@RefreshScope` on a `@Bean` method, on a `@Configuration` class, and on a component bean.
- Choose the right annotation placement to recreate beans holding changed configuration.
- Describe the bean lifecycle before and after a refresh command.
- Understand why other singletons can still hold a proxy and receive a new target after a refresh.
- Recognize limitations with direct references, non-Spring-managed beans, resources, and non-refreshable bean types.
- Design tests and safely operate refresh in a Spring Cloud Config application.

## 2. Why Is `@RefreshScope` Needed?

Suppose `order-service` reads the inventory service address from Config Server:

```yaml
inventory:
  client:
    base-url: https://inventory.internal
    read-timeout: 3s
```

The application creates an HTTP client at startup and uses that client throughout the singleton service's lifetime. After the operations team changes `base-url` in Git and the application receives the new configuration, the following can happen:

- The `Environment` already contains the new `base-url` value.
- The previously created HTTP client bean still holds the old URL.
- The singleton service is still using the old HTTP client bean.

Reloading property sources does not automatically recreate every already-initialized object. If a bean must be recreated to apply new values, you can place that bean in `@RefreshScope`.

`@RefreshScope` is typically suitable for beans whose configuration is read at initialization, such as HTTP clients, routers, or integration components that can be safely rebuilt. It is not a mechanism that automatically updates every variable in the application, nor does it replace proper configuration management design.

## 3. How Does `@RefreshScope` Work?

`@RefreshScope` is a Spring Cloud scope implemented via a scoped proxy. Instead of letting other beans hold the target object directly, Spring provides a proxy representing the refresh-scoped bean.

Basic lifecycle:

1. Spring registers the bean definition in the refresh scope and creates a proxy for other beans to inject.
2. When the proxy is called for the first time, the scope creates the real target bean and caches it.
3. Subsequent calls route through the proxy to the cached target.
4. When a refresh event is processed, the scope evicts the cached target.
5. The target is not necessarily recreated immediately at refresh time. On the next call through the proxy, the scope creates a new target using the current `Environment`.
6. The proxy held by other beans can remain unchanged; it forwards calls to the new target.

```mermaid
sequenceDiagram
    participant Caller as Singleton using the bean
    participant Proxy as Refresh-scoped proxy
    participant Scope as RefreshScope
    participant Target as Target bean
    Caller->>Proxy: Invoke method
    Proxy->>Scope: Get current target
    Scope->>Target: Create target on first call (if absent)
    Target-->>Proxy: Target instance
    Proxy->>Target: Forward call
    Target-->>Caller: Result
    Note over Scope,Target: On refresh, scope evicts target from cache
    Caller->>Proxy: Invoke next method
    Proxy->>Scope: Get current target
    Scope->>Target: Create new target from updated Environment
    Proxy->>Target: Forward call
```

Refresh primarily invalidates the cached target. This is why a refresh-scoped bean can pick up new values without the singleton injecting it having to be recreated.

## 4. Placing `@RefreshScope` on a `@Bean` Method

This is the clearest approach when the goal is to refresh a specific bean created inside a configuration class.

Example:

```java
import java.net.URI;
import java.time.Duration;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.cloud.context.config.annotation.RefreshScope;

@Configuration(proxyBeanMethods = false)
public class InventoryClientConfiguration {

    @Bean
    @RefreshScope
    public InventoryClient inventoryClient(
            @Value("${inventory.client.base-url}") URI baseUrl,
            @Value("${inventory.client.read-timeout:3s}") Duration readTimeout) {
        return new InventoryClient(baseUrl, readTimeout);
    }
}
```

In this example:

- `InventoryClientConfiguration` is a regular configuration class.
- `inventoryClient()` produces a bean named `inventoryClient`.
- `@RefreshScope` is placed on the `@Bean` method, so the `InventoryClient` bean produced by the method is the one to be refreshed.
- The `@Value` parameters are resolved when the target bean is created. After a refresh, the next target creation uses values from the updated `Environment`.

A singleton service can inject that bean:

```java
@Service
public class StockReservationService {

    private final InventoryClient inventoryClient;

    public StockReservationService(InventoryClient inventoryClient) {
        this.inventoryClient = inventoryClient;
    }

    public Stock reserve(String sku, int quantity) {
        return inventoryClient.reserve(sku, quantity);
    }
}
```

Spring injects a scoped proxy for `InventoryClient`. `StockReservationService` remains a singleton; when calling `inventoryClient.reserve(...)`, the proxy looks up the current target. After the old target is evicted from the refresh scope, the next call triggers creation of a new target.

### Why Use `@Bean` Method Parameters?

Placing configuration in method parameters makes it explicit that values are read when the target bean is created. It also avoids having the configuration class hold a field bound once and pass the same old object into subsequent bean creations.

For a configuration class using `proxyBeanMethods = false`, declare dependencies via `@Bean` method parameters instead of directly calling another `@Bean` method. This keeps dependency relationships explicit and does not rely on `@Configuration` method interception.

## 5. Placing `@RefreshScope` on a `@Configuration` Class

You might see an example like this:

```java
@Configuration
@RefreshScope
public class InventoryClientConfiguration {

    @Bean
    public InventoryClient inventoryClient(
            @Value("${inventory.client.base-url}") URI baseUrl) {
        return new InventoryClient(baseUrl);
    }

    @Bean
    public InventoryHealthIndicator inventoryHealthIndicator(
            InventoryClient inventoryClient) {
        return new InventoryHealthIndicator(inventoryClient);
    }
}
```

Important point: the annotation here applies to the `InventoryClientConfiguration` bean (the bean representing the configuration class). It does not automatically apply the `refresh` scope to beans declared by `@Bean` methods inside it.

Therefore, if `InventoryClient` is the bean that needs to be recreated after refresh, place `@RefreshScope` on the `inventoryClient()` method itself. If `InventoryHealthIndicator` also holds state or resources created from old configuration and needs recreation, evaluate that bean separately and annotate its corresponding method.

```java
@Configuration(proxyBeanMethods = false)
public class InventoryClientConfiguration {

    @Bean
    @RefreshScope
    public InventoryClient inventoryClient(
            @Value("${inventory.client.base-url}") URI baseUrl) {
        return new InventoryClient(baseUrl);
    }

    @Bean
    public InventoryHealthIndicator inventoryHealthIndicator(
            InventoryClient inventoryClient) {
        return new InventoryHealthIndicator(inventoryClient);
    }
}
```

In the second example, only `InventoryClient` is refresh-scoped. `InventoryHealthIndicator` remains a singleton, yet holds a reference to the `InventoryClient` proxy, so it can invoke the new target through the proxy. If the health indicator itself stores a URL or other state from configuration at startup, it may also need to be refreshed separately.

### When Should It Be Placed on the Configuration Class?

Consider this only when the configuration bean itself holds state or dependencies that need to be recreated and the team clearly understands the configuration bean's lifecycle. It is not a shorthand for refreshing all beans produced by the class.

In most cases, placing the annotation on each `@Bean` method that needs refreshing expresses intent more accurately and avoids creating the expectation that every child bean is refreshed.

## 6. Placing `@RefreshScope` on a Component Class

If a bean is created via component scanning rather than a `@Bean` method, you can place the annotation directly on the component class.

Example:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.stereotype.Component;

@Component
@RefreshScope
public class CheckoutPolicy {

    private final boolean newCheckoutEnabled;

    public CheckoutPolicy(
            @Value("${checkout.new-flow.enabled:false}") boolean newCheckoutEnabled) {
        this.newCheckoutEnabled = newCheckoutEnabled;
    }

    public boolean isNewCheckoutEnabled() {
        return newCheckoutEnabled;
    }
}
```

Here `CheckoutPolicy` is a component bean and that bean itself belongs to the refresh scope. When the target is evicted from the cache, the next call creates a new `CheckoutPolicy` and reads `checkout.new-flow.enabled` from the current `Environment`.

A component class should have `@RefreshScope` only if recreating the object is safe. Avoid placing this scope on beans whose constructors cause non-idempotent side effects, such as sending transactions, registering listeners without a deregistration mechanism, or initializing external resources without proper release.

## 7. Comparing Annotation Placements

| `@RefreshScope` Placement | Bean Receiving Scope | Beans Produced by `@Bean` Methods | When to Use |
| --- | --- | --- | --- |
| On `@Bean` method | The bean defined by that method | Only the annotated bean is subject to refresh scope | When one or a few specific beans need recreation |
| On `@Configuration` class | The configuration bean itself | Does not automatically move produced beans into refresh scope | When the configuration bean itself needs refreshing and the impact is understood |
| On `@Component` or stereotype bean class | The component bean itself | Does not affect other beans | When that component needs to re-read configuration by creating a new target |

A simple rule of thumb: annotate the exact bean that needs to be recreated. If the bean is declared with `@Bean`, annotate the `@Bean` method; if the bean is discovered via component scan, annotate the component class. Do not annotate a `@Configuration` class expecting all of its `@Bean` methods to be refreshed automatically.

## 8. What Happens to Singleton Beans Using the Proxy?

Suppose `StockReservationService` is a singleton and injects an `@RefreshScope` `InventoryClient`. At runtime:

- `StockReservationService` is created once.
- The `inventoryClient` field holds the scoped proxy.
- The proxy looks up the current target in the refresh scope whenever it needs to forward a call.
- When a refresh removes the old target, the proxy does not need to be re-injected into `StockReservationService`.
- The next call creates a new target and forwards to the new object.

This only works as long as calls continue going through the proxy. If a bean extracts the real target and stores a direct reference bypassing the proxy, that reference is not automatically replaced. Similarly, if code instantiates objects manually with `new InventoryClient(...)` instead of letting Spring manage them, refresh scope does not control those objects.

Avoid calling `AopTestUtils.getTargetObject`, unwrapping the proxy, or storing the inner target in a static variable. Such practices undermine the benefits of the scope.

## 9. Refresh Scope Does Not Mean Immediate Recreation

A common misconception concerns when the target is recreated. When a refresh is triggered, Spring Cloud updates configuration and refresh scope evicts the cached target. The new target is usually instantiated only on the next access.

Example:

1. `inventoryClient` is using `https://inventory-v1.internal`.
2. Git is updated to `https://inventory-v2.internal`.
3. Config Client receives the new configuration and processes the refresh.
4. Refresh scope evicts the old `InventoryClient` target.
5. If no calls hit the proxy during this interval, the new target does not need to be created yet.
6. The next request calls `inventoryClient` through the proxy, and a new target is created with the v2 URL.

Lazy recreation avoids recreating every bean even when nothing uses it. However, if the new bean's constructor fails, the error may only surface on the first access after refresh. Therefore, for critical beans, include health checks or post-refresh tests to catch failures early.

## 10. Triggering Refresh in an Application

Config Server can read new commits from Git, but running clients do not automatically update every bean by default. You need a mechanism to send a refresh request to the client.

With Spring Boot Actuator and Spring Cloud Context, a common approach is calling the refresh endpoint:

```bash
curl -X POST http://localhost:8080/actuator/refresh
```

This endpoint instructs the application to refresh refreshable configuration sources and publish an event for components such as `RefreshScope` to handle. Check exact endpoint names and behavior against your Spring Cloud version.

To expose the endpoint in Actuator configuration:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,refresh
```

Expose only necessary endpoints. The refresh endpoint can alter the behavior of a running application, so it must be protected with authentication, authorization, and network restrictions. Never leave management endpoints open to the public.

In multi-instance systems, Spring Cloud Bus can broadcast refresh events to multiple clients. Each instance then handles the refresh and its local refresh scope evicts cached targets. Bus distributes the event; it does not by itself guarantee that every bean is recreated successfully or that every instance received the same configuration. Inspect the outcome on each instance.

## 11. Cases Unsuitable for `@RefreshScope`

Not every bean should be placed in refresh scope.

### Beans with Creation Side Effects

If a constructor or factory method sends emails, creates transactions, registers external resources, or runs a task that cannot be safely repeated, recreating the target may repeat those side effects. Move side effects to a separately controlled lifecycle or service.

### Resources Requiring Closing and Release

HTTP clients, connection pools, thread pools, or file watchers may need to be closed before replacement. Ensure the bean implements appropriate lifecycle callbacks such as `close()` or `@PreDestroy` so old resources are released when the target is destroyed.

### Beans Held by Direct Reference

If code stores the real target instead of the proxy, evicting the target from the scope does not replace the stored reference. Dependency design should inject the proxy and invoke through it.

### Beans Not Managed by Spring

Objects created with `new`, self-managed static singletons, or objects created by external libraries do not automatically participate in refresh scope. Delegate object creation to Spring or build a dedicated update mechanism.

### Non-Refreshable Beans or Resource Types

Some bean types have lifecycle constraints or are marked non-refreshable by Spring Cloud. For instance, `HikariDataSource` is in Spring Cloud Context's default non-refreshable list. Do not assume that merely adding an annotation lets any connection pool or infrastructure resource be replaced safely.

For datasources, separately evaluate URL/credential rotation, closing existing connections, in-flight transactions, and creating a new pool. You may need an application rollout or a specialized connection-rotation mechanism instead of refresh scope.

## 12. `@RefreshScope` and `@ConfigurationProperties`

`@ConfigurationProperties` groups structured properties into a bean. Spring Cloud provides a mechanism to rebind certain configuration beans on refresh. However, rebinding values and recreating a bean are two distinct behaviors.

- If a properties bean is rebound, its fields/properties are updated from the new `Environment` according to the binding mechanism.
- If another bean already used those property values to construct a client or resource, rebinding the properties bean does not automatically recreate that resource.
- If configuration-dependent resources must be recreated, place those resources in refresh scope or design a dedicated factory/reconfiguration mechanism.

For example, `InventoryClientProperties` might be rebound, yet an `InventoryClient` constructed with the old `baseUrl` could still hold the old value if it is not refreshed. That is why you must distinguish which bean holds configuration data and which bean holds resources built from that data.

Do not add `@RefreshScope` to every `@ConfigurationProperties` class out of habit. Choose the mechanism that matches how the application uses the values and verify behavior with your specific Spring Cloud version.

## 13. Testing Annotation Placement

A good test should prove that the target bean is recreated and receives the new configuration while the singleton bean using the proxy continues working.

You can test with these steps:

1. Start the context with `inventory.client.base-url=https://inventory-v1.internal`.
2. Obtain `StockReservationService` and invoke the method using `InventoryClient`.
3. Verify the initial target received the v1 URL.
4. Update the property in `Environment` or use an appropriate test refresh mechanism.
5. Publish a refresh event or call `RefreshScope.refreshAll()` in the test.
6. Call the singleton service again.
7. Verify the proxy creates a new target and the new target receives the v2 URL.
8. Verify old target resources are released if the bean has lifecycle cleanup.

Consider adding a control test: place `@RefreshScope` only on the `@Configuration` class to prove the produced bean does not automatically become refresh-scoped. This helps prevent regressions if someone later moves the annotation from the `@Bean` method up to the configuration class.

Conceptual test example:

```java
@SpringBootTest
class InventoryClientRefreshTest {

    @Autowired
    StockReservationService service;

    @Autowired
    ConfigurableEnvironment environment;

    @Autowired
    RefreshScope refreshScope;

    @Test
    void recreatesClientAfterRefresh() {
        // Set initial property and call service to create v1 target.
        // Update property in the test Environment.
        // Call refreshScope.refresh("inventoryClient") or refreshAll().
        // Call service again and verify target is created with the new value.
    }
}
```

This snippet is an illustrative skeleton, not a complete runnable test. How `Environment` is mutated, `RefreshScope` is registered, and refresh events are published depends on your test setup and Spring Cloud version. In integration tests, prefer exercising the application's real refresh mechanism to verify the full path from configuration update to the new target.

## 14. Common Pitfalls

| Symptom | Possible Cause | How to Resolve |
| --- | --- | --- |
| Configuration changed, but bean still uses old value | Bean is not in refresh scope or refresh was not triggered | Check annotation placement and refresh events |
| Placed `@RefreshScope` on `@Configuration`, but `@Bean` bean did not change | Annotation only applies to the configuration bean | Place the annotation on each `@Bean` method that needs refreshing |
| Singleton service still operates on the old target | It holds a direct reference to the target instead of the scoped proxy | Inject the proxy and do not unwrap/retain the real target |
| New target fails when called | Invalid new configuration or constructor/factory failure | Check property sources, validation, and target creation logs |
| Old resources remain active | Bean does not close resources on lifecycle destruction or library manages resources itself | Add cleanup callbacks and test resource release |
| Some beans update, others do not | Only some beans are refresh-scoped or rebound | Inventory config-dependent beans and choose the right mechanism for each |
| Datasource does not change after refresh | Datasource type is non-refreshable or pool has a special lifecycle | Check `never-refreshable`, datasource policy, and consider a rollout |
| Refresh endpoint returns an error or is unreachable | Endpoint not exposed, missing dependency, or blocked by security/network | Check Actuator exposure, security, and logs |
| Multiple instances have inconsistent state | Only one instance received refresh or Bus event did not reach all clients | Check Bus, instance IDs, logs, and per-instance state |

## 15. Guide to Choosing Annotation Placement

| Scenario | Recommended Placement | Reason |
| --- | --- | --- |
| An HTTP client created from a `@Bean` method needs to re-read URL and timeout | `@RefreshScope` on the `@Bean` method | Only the client target needs to be recreated |
| A component holding feature flags injected via constructor | `@RefreshScope` on the component class | The component itself is the bean to recreate |
| A `@Configuration` class declares multiple beans, only one client changes | `@RefreshScope` on the client's factory method | Avoids mis-scoping or assuming all beans are scoped |
| Multiple beans in the same configuration need independent refresh | Annotate each required `@Bean` method | Clear scope and lifecycle per bean |
| A properties bean only needs updated config fields | Use appropriate rebind mechanism; do not add scope unless recreation is needed | Rebinding and recreating are different requirements |
| A pool or resource marked non-refreshable | Use rollout or a dedicated resource-management mechanism | The annotation does not bypass resource-type lifecycle limits |

Start with the question: which object must be recreated to apply the new configuration? Then place the annotation on the corresponding bean. This keeps the refresh blast radius small, reduces disruption, and avoids recreating unrelated components.

## 16. Checklist Before Using `@RefreshScope`

- [ ] Identified the specific bean that needs to be recreated after refresh.
- [ ] If created via `@Bean`, placed the annotation on the exact `@Bean` method.
- [ ] Do not expect an annotation on `@Configuration` to automatically apply to all produced beans.
- [ ] If the bean is a component, placed the annotation on the exact component class.
- [ ] Bean is Spring-managed and consumers use the scoped proxy.
- [ ] Configuration values are re-read when the new target is created.
- [ ] Constructor/factory can safely re-run without repeating unintended side effects.
- [ ] Old resources have appropriate lifecycle cleanup.
- [ ] Checked whether the bean/resource belongs to a non-refreshable group.
- [ ] Configured and secured the refresh endpoint or corresponding event broadcast mechanism.
- [ ] Tested that the old target is evicted and the new target receives expected values.
- [ ] Verified behavior across all instances if running multiple replicas.

## 17. References

- [Spring Cloud Context — Refresh Scope](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html#refresh-scope)
- [Spring Cloud Config Client](https://docs.spring.io/spring-cloud-config/reference/client.html)
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)

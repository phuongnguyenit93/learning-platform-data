# Dependent Beans Holding Stale References and How to Verify

Spring Cloud Config can update the `Environment` of a running application, yet that does not mean every object created from old configuration automatically updates itself. A singleton bean may hold onto a URL, timeout, collection, or HTTP client created from old values. After a refresh, the configuration bean may have received new values while the derived object living inside a dependent bean continues using old state.

To handle this properly, you need to understand the difference between a **proxy reference**, the **target inside the proxy**, and **values or resources captured by a dependent bean**. `@RefreshScope` refreshes the target of the annotated bean; it does not automatically locate and rebuild every object that other beans previously created from that target.

## Learning Objectives

After this lesson, you will be able to:

- Describe how `@RefreshScope` uses a proxy and target cache.
- Distinguish a still-valid proxy reference from a derived object holding stale values.
- Identify singleton beans that cache configuration or resources in constructors and `@PostConstruct`.
- Choose how to refresh dependent beans: dynamic proxy reads, placing the dependent bean in refresh scope, or controlled resource reconstruction.
- Verify values before and after refresh using logs, Actuator, and automated tests.
- Avoid common mistakes when placing `@RefreshScope` on configuration classes or non-refreshable beans.

## What Does Refresh Actually Do?

When an application receives configuration changes, the refresh process typically has two parts:

1. Updating the `Environment` from the current configuration source, such as Config Server.
2. Refreshing beans in `RefreshScope` by evicting cached targets. The new target is lazily initialized on the next method call and receives values from the updated `Environment`.

`@RefreshScope` creates a proxy with a stable lifecycle so other beans can inject it. The proxy holds an initialized target inside the scope. When refresh evicts the target from the cache, the proxy reference in dependent beans remains intact, and the next call routed through the proxy creates or retrieves the new target.

```mermaid
flowchart TD
    A[Config Server has new configuration] --> B[Client refreshes Environment]
    B --> C[RefreshScope evicts cached target]
    C --> D[Dependent bean still holds proxy]
    D --> E[Next method invocation]
    E --> F[Proxy creates new target]
    F --> G[Target reads new configuration values]
```

Therefore, a dependent bean holding a reference to a proxy does not cause a bug by itself. The problem arises when that bean calls the proxy once and stores the result in a field, or constructs an independent resource that the proxy does not manage.

## Distinguishing Proxy, Target, and Snapshot

| Component | Meaning | After Refresh |
|---|---|---|
| Proxy injected into singleton | Intermediary object held by the dependent bean | Usually remains the same reference; routes to the new target when called |
| Target of `@RefreshScope` bean | Instance executing logic and holding bound configuration | Evicted from cache; recreated when the proxy is next used |
| Value read once and stored in a field | Snapshot such as `URI`, `Duration`, `Map`, or string | Does not change automatically |
| Resource built from old configuration | `WebClient`, HTTP client, connection pool, or SDK client | Does not rebuild automatically just because the source bean refreshed |
| Singleton bean outside refresh scope | Object created once in the context | Not recreated automatically; changes only if it reads a dynamic dependency or has its own update logic |

Example: `PartnerEndpoint` is annotated with `@RefreshScope`, while `PartnerAdapter` is a singleton. `PartnerAdapter` injects the `PartnerEndpoint` proxy and calls `baseUrl()` in its constructor to save `capturedBaseUrl`. After refresh, the proxy can return the new URL via `currentBaseUrl()`, yet the `capturedBaseUrl` field remains the old value because it is an independent `URI` created and saved earlier.

## Example of a Dependent Bean Holding Stale Values

Suppose the application needs to call a partner service. The URL is managed in Config Server:

```yaml
partner:
  base-url: https://partner-v1.example.com
```

The endpoint configuration bean is placed in refresh scope:

```java
public class PartnerEndpoint {
    private final URI baseUrl;

    public PartnerEndpoint(URI baseUrl) {
        this.baseUrl = baseUrl;
    }

    public URI baseUrl() {
        return baseUrl;
    }
}
```

```java
@Configuration(proxyBeanMethods = false)
public class PartnerConfiguration {

    @Bean
    @RefreshScope
    PartnerEndpoint partnerEndpoint(
            @Value("${partner.base-url}") URI baseUrl) {
        return new PartnerEndpoint(baseUrl);
    }
}
```

A dependent singleton holds the proxy, yet also captures the URL into a field:

```java
@Component
public class PartnerAdapter {
    private final PartnerEndpoint endpoint;
    private final URI capturedBaseUrl;

    public PartnerAdapter(PartnerEndpoint endpoint) {
        this.endpoint = endpoint; // Proxy reference
        this.capturedBaseUrl = endpoint.baseUrl(); // Snapshot at initialization
    }

    public URI currentBaseUrl() {
        return endpoint.baseUrl();
    }

    public URI capturedBaseUrl() {
        return capturedBaseUrl;
    }
}
```

Initially, both methods return `https://partner-v1.example.com`. After the `Environment` is updated to `https://partner-v2.example.com` and the refresh scope is refreshed:

- `currentBaseUrl()` calls through the proxy, so the new target returns the v2 URL.
- `capturedBaseUrl()` returns the field assigned in the constructor, so it stays the v1 URL.

This is a common failure mode when a singleton constructs a `WebClient`, `RestClient`, `HttpClient`, routing table, or cache from a refresh-scoped bean's value and holds that resource for the application's entire lifetime.

## Designing Dependent Beans to Receive New Configuration

### Reading Through the Proxy When Current Values Are Needed

If an operation only needs a simple value, invoke the refresh-scoped bean's method at usage time and avoid storing the result long-term:

```java
@Component
public class PartnerAdapter {
    private final PartnerEndpoint endpoint;

    public PartnerAdapter(PartnerEndpoint endpoint) {
        this.endpoint = endpoint;
    }

    public URI currentBaseUrl() {
        return endpoint.baseUrl();
    }
}
```

Here `endpoint` is the Spring-injected proxy. Every time `baseUrl()` is called, the proxy resolves the current target. This approach works well for values read frequently that do not require building expensive resources from them.

### Placing the Dependent Bean in `@RefreshScope`

If the dependent bean builds resources from configuration in its constructor or `@PostConstruct`, you can place that bean itself in refresh scope so it is recreated in the same refresh cycle:

```java
@Component
@RefreshScope
public class PartnerAdapter {
    private final WebClient webClient;

    public PartnerAdapter(PartnerEndpoint endpoint) {
        this.webClient = WebClient.builder()
                .baseUrl(endpoint.baseUrl().toString())
                .build();
    }

    public Mono<String> fetchStatus() {
        return webClient.get()
                .uri("/status")
                .retrieve()
                .bodyToMono(String.class);
    }
}
```

When refresh scope is refreshed, `PartnerAdapter`'s target is also evicted. The next call through the `PartnerAdapter` proxy creates a new target; the constructor reads `PartnerEndpoint` through its proxy and receives the new URL. This fits when the adapter and its resources have a lifecycle tightly coupled to configuration.

Only place beans that truly need recreation into refresh scope. Recreating connection pools, clients, or heavy resources can be expensive and disrupt in-flight requests. Check old-resource closing mechanisms, timeouts, retries, and graceful completion of ongoing operations.

### Using a Factory to Build Resources by Configuration Version

If a resource only needs to be created on demand or can be cached by configuration, use a factory that reads the current proxy:

```java
@Component
public class PartnerClientFactory {
    private final PartnerEndpoint endpoint;

    public PartnerClientFactory(PartnerEndpoint endpoint) {
        this.endpoint = endpoint;
    }

    public WebClient createClient() {
        return WebClient.builder()
                .baseUrl(endpoint.baseUrl().toString())
                .build();
    }
}
```

Each time the factory is called, it reads the current URL from the proxy and builds a new client. Do not create a new client for every request if the client manages a connection pool; in that case, the factory can cache the client by version/config key and swap the cache entry when configuration changes. Replacement must include a policy for closing old resources and avoiding duplicate client creation.

### Recreating Beans with Snapshots via Refresh Scope

A dependent bean can be placed in `@RefreshScope` if its snapshot must be recomputed on refresh. Both the source bean and dependent bean then have proxies; refresh evicts both targets. On the next call, the dependent target is recreated and acquires the dependency's new target during initialization.

If the dependent bean cannot be placed in refresh scope, provide an explicit update mechanism—such as a listener receiving configuration change events to swap caches or resources. The listener must synchronize reads/writes, prevent requests from observing half-old/half-new state, and handle failures when the new resource cannot be created.

## Placing `@RefreshScope` on the Right Bean

`@RefreshScope` should be placed on the bean with state that needs recreation, typically a specific `@Bean` method or component:

```java
@Configuration(proxyBeanMethods = false)
public class PartnerConfiguration {

    @Bean
    @RefreshScope
    PartnerEndpoint partnerEndpoint(
            @Value("${partner.base-url}") URI baseUrl) {
        return new PartnerEndpoint(baseUrl);
    }
}
```

Do not assume that annotating an entire `@Configuration` class automatically places all beans declared inside it into refresh scope. Spring Cloud notes that `@Bean` methods inside such a configuration class are not automatically refreshed; beans depending on them are not automatically rebuilt either. Explicitly annotate the `@Bean` method to refresh or the dependent bean that needs recreation.

For `@ConfigurationProperties` beans, understand the binding behavior of your Spring Cloud version. Mutable beans can be rebound by the refresh mechanism; if a bean or its internal structure holds immutable state and requires instance replacement, evaluate refresh scope or `spring.cloud.refresh.extra-refreshable` per your version's documentation. Not every bean type is refreshable: `HikariDataSource` is in Spring Cloud's default `never-refreshable` list. For such resources, use a separate replacement strategy or application restart.

## Refreshing Configuration from Config Server

A new commit in Git does not automatically change the `Environment` of a running client. You need a workflow to update configuration and trigger a refresh, such as calling an Actuator endpoint or broadcasting an event via Spring Cloud Bus.

To use the refresh endpoint in a test environment:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,refresh
```

Once Config Client fetches the new configuration, call:

```bash
curl -X POST http://localhost:8080/actuator/refresh
```

The response typically lists changed keys in the `Environment`. Refresh scope then evicts cached targets; new targets are created only when a subsequent call reaches the proxy. Thus, right after the POST, bean initialization logs may not appear yet if no request has used the bean.

The refresh endpoint can alter application behavior, so it must be protected with authentication, authorization, and network access controls. Never expose it publicly merely for testing convenience. In multi-instance environments, refresh each instance or use Spring Cloud Bus to notify the appropriate instances.

## How to Verify Whether Dependent Beans Still Hold Old Values

Inspect both the proxy and the dependent bean's snapshot instead of relying solely on refresh logs. You can write a Spring Boot test with an initial configuration:

```yaml
partner:
  base-url: https://partner-v1.example.com
```

Illustrative test example:

```java
@SpringBootTest(properties = "partner.base-url=https://partner-v1.example.com")
class RefreshReferenceTests {

    @Autowired
    PartnerAdapter adapter;

    @Autowired
    ConfigurableEnvironment environment;

    @Autowired
    RefreshScope refreshScope;

    @Test
    void proxyUsesNewTargetButDependentSnapshotStaysOld() {
        URI oldUri = URI.create("https://partner-v1.example.com");
        URI newUri = URI.create("https://partner-v2.example.com");

        assertThat(adapter.currentBaseUrl()).isEqualTo(oldUri);
        assertThat(adapter.capturedBaseUrl()).isEqualTo(oldUri);

        environment.getPropertySources().addFirst(
                new MapPropertySource("test-update",
                        Map.of("partner.base-url", newUri.toString())));

        refreshScope.refresh("partnerEndpoint");

        assertThat(adapter.currentBaseUrl()).isEqualTo(newUri);
        assertThat(adapter.capturedBaseUrl()).isEqualTo(oldUri);
    }
}
```

This test assumes `PartnerEndpoint` is registered via an `@Bean` method named `partnerEndpoint` annotated with `@RefreshScope`, `PartnerAdapter` is a singleton as in the earlier example, and the project includes JUnit, Spring Boot Test, and AssertJ. `refreshScope.refresh("partnerEndpoint")` evicts the target of that exact bean. The subsequent `currentBaseUrl()` call creates a new target; the `capturedBaseUrl` field on the singleton is not reassigned.

In an integration test with a real Config Server, replace adding a `MapPropertySource` with updating configuration in the backend and triggering refresh via the application workflow. You can use `/actuator/refresh` or Bus; then assert both values to verify the proxy target changed while the snapshot stayed old.

## Runtime Verification Workflow

When troubleshooting an issue, follow this sequence:

1. Record the effective configuration value before the change, such as URL or timeout; do not write secrets to logs.
2. Confirm Config Server serves the right new application, profile, and label.
3. Trigger refresh on the client and inspect the list of changed keys.
4. Invoke a method on the refresh-scoped bean to force creation of the new target.
5. Record the value returned via the proxy and the snapshot value held by the dependent bean.
6. Verify whether derived resources such as HTTP clients, pools, routing tables, or caches were replaced.
7. Inspect bean creation/destruction logs and metrics to detect stale targets or leaked resources.
8. Repeat across at least two refresh cycles to catch caches updated only once or unstable listener handling.

Actuator `env` can help inspect property sources and key origins in test environments. This endpoint can reveal sensitive details; enable it only temporarily with proper authentication/authorization and disable it after troubleshooting. Application logs should record bean names, config versions, or non-sensitive values—never print entire configuration objects.

## Common Pitfalls

| Symptom | Possible Cause | How to Resolve |
|---|---|---|
| Value through proxy is new, yet requests still call old URL | Dependent bean cached `WebClient`, URI, or route beforehand | Refresh the dependent bean, or build resources from the current proxy |
| `@RefreshScope` placed on `@Configuration` class, but bean did not change | `@Bean` methods are not automatically placed in refresh scope | Place the annotation on each `@Bean` method needing refresh |
| Called `/actuator/refresh`, but no new target creation logged yet | Target is lazily initialized; no call has arrived after refresh | Call a method through the proxy and check target creation logs |
| Git updated, but client still uses old values | Client has not fetched new config or refresh was not triggered | Check Config Server response, refresh endpoint/Bus, and changed keys |
| Bean cannot refresh or does not change | Bean is in `never-refreshable`, e.g., `HikariDataSource`, or unsupported bean type | Choose a resource replacement strategy or controlled restart |
| First refresh succeeds, subsequent refresh fails | Cache/factory/listener mismanages lifecycle | Check cache keys, replacement synchronization, and old resource cleanup |
| Environment has new values, yet object keeps old config | Object was constructed from a snapshot in constructor or `@PostConstruct` | Read through the proxy on demand or recreate the dependent object |

## Refreshable Bean Design Checklist

- [ ] Identify which beans read configuration directly and which build resources from that configuration.
- [ ] Place `@RefreshScope` on the exact `@Bean` method or component that needs recreation.
- [ ] Do not store configuration snapshots in singletons if they are expected to update automatically.
- [ ] If a singleton builds clients/pools from configuration, place it in refresh scope or use a dedicated factory/listener for updates.
- [ ] Verify the proxy is injected instead of retaining the target or child objects extracted from the target.
- [ ] Define how old resources are closed and how in-flight requests are handled.
- [ ] Check whether beans belong to `never-refreshable` or require a restart.
- [ ] Actually trigger refresh after Config Client receives new configuration.
- [ ] Test both proxy values and snapshots/resources inside dependent beans.
- [ ] Secure Actuator endpoints and never log secrets.

## Conclusion

`@RefreshScope` maintains a stable proxy and manages lazily created targets inside the scope. On refresh, the cached target is evicted; the next call through the proxy creates a new target with the current configuration. Thus, a singleton bean injecting the proxy can observe new values if it calls the proxy at usage time.

Values or resources that a dependent bean read and saved in its constructor, `@PostConstruct`, or a private cache will not update automatically. Avoid long-lived snapshots, or refresh the dependent bean/derived resources using refresh scope, a factory, or a controlled listener. Testing both the value returned via the proxy and the value retained by the dependent bean is a clear way to detect stale references after refresh.

## References

- [Spring Cloud Commons – Application Context Services and Refresh Scope](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html)
- [Spring Cloud Commons – Configuration Properties](https://docs.spring.io/spring-cloud-commons/reference/configprops.html)
